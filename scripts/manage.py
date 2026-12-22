#!/usr/bin/env python3
"""missing-aur - generates PKGBUILDs from simple YAML manifests.

A manifest declares a `name` (the app) and one or more `variants`. The variant
key is appended to the name to form the pkgname (psst + bin -> psst-bin).
Fields declared at the top level are shared by all variants; a variant can
override any of them. There is no template magic: YAML keys map 1:1 to PKGBUILD
fields, and the build functions are written as plain bash.

Variant keys listed in BASE_VARIANT_KEYS are treated as the "base" package:
no suffix is appended, so `name: foo` + variant `base` → pkgname `foo`.

Unless `providesBase: false`, each variant automatically provides `name` and
conflicts with `name`, sibling variants, and `docs.externalAur` packages.
"""

import sys
import re
import os
import subprocess
import shutil
import argparse
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import yaml
except ImportError:
    print("PyYAML required: pacman -S python-yaml", file=sys.stderr)
    sys.exit(1)

from lib.git_pkgver import aur_pkgver, is_git_pkg, resolve_git_pkgver
from lib.paths import PACKAGES_DIR, REPO_ROOT
from lib.variant_relations import load_packages

MAINTAINER  = "Cleboost <clement.balarot@gmail.com>"
CONTRIBUTOR = "missing-aur project <https://github.com/Cleboost/missing-aur>"

# Suffix automatically appended to pkgdesc based on the pkgname ending.
DESC_SUFFIX = {
    "-bin":      "(precompiled binary)",
    "-git":      "(git version)",
    "-appimage": "(AppImage)",
}


def find_manifests() -> list[Path]:
    return sorted(PACKAGES_DIR.glob("*/manifest.yaml"))


# ── PKGBUILD generation ───────────────────────────────────────────────────────

SCALAR_UNQUOTED = ["pkgname", "pkgver", "pkgrel", "epoch"]
SCALAR_QUOTED   = ["pkgdesc", "url"]
ARRAY_FIELDS    = [
    "arch", "depends", "makedepends", "optdepends",
    "provides", "conflicts", "replaces", "options", "backup", "groups",
]


def _fmt_array(values) -> str:
    if isinstance(values, str):
        values = [values]
    return "(" + " ".join(f'"{v}"' for v in values) + ")"


def _write_func(body, name: str) -> str:
    lines = body.strip().splitlines() if isinstance(body, str) else [l for l in body if l is not None]
    result = []
    for line in lines:
        # Heredoc terminators must not be indented
        if line.strip() in ("EOF", "'EOF'", '"EOF"'):
            result.append(line.strip())
        else:
            result.append(f"  {line}")
    return f"{name}() {{\n" + "\n".join(result) + "\n}\n"


def _inject_desc_suffix(pkg: dict) -> None:
    desc = pkg.get("pkgdesc", "")
    if not desc or desc.endswith(")"):
        return
    pkgname = pkg.get("pkgname", "")
    for ending, suffix in DESC_SUFFIX.items():
        if pkgname.endswith(ending):
            pkg["pkgdesc"] = f"{desc} {suffix}"
            return


def _inject_patches(pkg: dict, app_dir: Path) -> None:
    if not app_dir.is_dir():
        return
    patches = sorted(p.name for p in app_dir.iterdir() if p.is_file() and p.suffix == ".patch")
    if not patches:
        return

    src = pkg.get("source")
    if src is None:
        pkg["source"] = list(patches)
    elif isinstance(src, list):
        pkg["source"] = src + [p for p in patches if p not in src]
    elif isinstance(src, dict):
        pkg["source"] = {
            arch: srcs + [p for p in patches if p not in srcs]
            for arch, srcs in src.items()
        }

    patch_cmds = "\n".join(f'patch -Np1 -i "${{srcdir}}/{name}"' for name in patches)
    existing_prepare = (pkg.get("prepare") or "").rstrip()
    pkg["prepare"] = f"{patch_cmds}\n{existing_prepare}" if existing_prepare else patch_cmds


def _inject_desktop(pkg: dict) -> None:
    desktop = pkg.get("desktop")
    if not isinstance(desktop, dict):
        return
    base = pkg.get("pkgname", "app")
    for suffix in ("-rc-bin", "-bin", "-git", "-appimage"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
            break
    filename = desktop.get("filename") or f"{base}.desktop"
    lines = ["[Desktop Entry]"]
    for key, val in desktop.items():
        if key == "filename":
            continue
        if isinstance(val, bool):
            val = "true" if val else "false"
        elif isinstance(val, list):
            val = ";".join(str(x) for x in val) + ";"
        lines.append(f"{key}={val}")
    quoted = " \\\n  ".join("'" + line.replace("'", "'\"'\"'") + "'" for line in lines)
    cmd = (
        f"printf '%s\\n' \\\n"
        f"  {quoted} \\\n"
        f'  | install -Dm644 /dev/stdin "${{pkgdir}}/usr/share/applications/{filename}"'
    )
    existing = (pkg.get("package") or "").rstrip()
    pkg["package"] = f"{existing}\n\n{cmd}" if existing else cmd


def generate_pkgbuild(pkg: dict, output_dir: Path) -> None:
    pkg = dict(pkg)
    _inject_desc_suffix(pkg)
    _inject_patches(pkg, output_dir.parent)
    _inject_desktop(pkg)
    pkg.setdefault("pkgrel", 1)
    pkg.setdefault("pkgver", "0")
    pkg.setdefault("arch", ["x86_64"])

    lines = [
        f"# Maintainer: {MAINTAINER}",
        f"# Contributor: {CONTRIBUTOR}",
        "",
    ]

    for f in SCALAR_UNQUOTED:
        if (v := pkg.get(f)) is not None:
            lines.append(f"{f}={v}")
    for f in SCALAR_QUOTED:
        if v := pkg.get(f):
            lines.append(f'{f}="{v}"')
    for f in ARRAY_FIELDS:
        if v := pkg.get(f):
            lines.append(f"{f}={_fmt_array(v)}")
    if lic := pkg.get("license"):
        lines.append(f"license={_fmt_array(lic)}")

    lines.append("")

    src = pkg.get("source")
    if isinstance(src, dict):  # per-arch sources
        for arch, srcs in src.items():
            lines.append(f"source_{arch}={_fmt_array(srcs)}")
        for arch, srcs in src.items():
            sums = pkg.get("sha256sums", {}).get(arch, ["SKIP"] * len(srcs))
            lines.append(f"sha256sums_{arch}={_fmt_array(sums)}")
    elif isinstance(src, list):
        lines.append(f"source={_fmt_array(src)}")
        sums = pkg.get("sha256sums", ["SKIP"] * len(src))
        lines.append(f"sha256sums={_fmt_array(sums)}")

    lines.append("")

    for func_name, key in [
        ("pkgver",  "pkgver_func"),
        ("prepare", "prepare"),
        ("build",   "build"),
        ("package", "package"),
    ]:
        if body := pkg.get(key):
            lines.append(_write_func(body, func_name))

    (output_dir / "PKGBUILD").write_text("\n".join(lines) + "\n")


# ── Version checking & update ─────────────────────────────────────────────────

_INVALID_VERSIONS = frozenset({"null", "none", "n/a", "undefined", "error"})


class UpdateFailed(Exception):
    pass


def _is_valid_pkgver(ver: str) -> bool:
    if not ver or ver.lower() in _INVALID_VERSIONS:
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", ver))


def _prepare_version_checker(checker: str) -> str:
    token = os.environ.get("GITHUB_TOKEN", "")
    auth = f'-H "Authorization: Bearer {token}" ' if (token and "api.github.com" in checker) else ""
    replacement = f"curl -sfL {auth}".rstrip()
    return re.sub(r"\bcurl\b(?:\s+-[sSfL]+)*", lambda _: replacement, checker, count=1)


def _build_github_version_checker(cfg: dict | str) -> str:
    if isinstance(cfg, str):
        cfg = {"repo": cfg}
    repo = cfg["repo"]
    prerelease = bool(cfg.get("prerelease", False))
    prefix = cfg.get("tagPrefix", "v")
    filters = [
        f".prerelease == {'true' if prerelease else 'false'}",
        ".draft == false",
    ]
    if prefix:
        filters.append(f'(.tag_name | startswith("{prefix}"))')
    expr = f'[.[] | select({" and ".join(filters)})][0].tag_name'
    if prefix:
        expr += f' | ltrimstr("{prefix}")'
    expr += ' | gsub("-"; "_")'
    return f"curl -s https://api.github.com/repos/{repo}/releases | jq -r '{expr}'"


def check_version(pkg: dict, cwd: Path) -> str | None:
    checker = pkg.get("versionChecker")
    if not checker and (gh := pkg.get("github")):
        checker = _build_github_version_checker(gh)
    if not checker:
        return None
    checker = _prepare_version_checker(checker)
    result = subprocess.run(checker, shell=True, capture_output=True, text=True, cwd=cwd)
    pkgname = pkg.get("pkgname", "?")
    if result.returncode != 0:
        print(f"  Warning: versionChecker failed for {pkgname} (exit {result.returncode})", file=sys.stderr)
        return None
    ver = result.stdout.strip()
    if not _is_valid_pkgver(ver):
        print(f"  Warning: invalid version {ver!r} for {pkgname}", file=sys.stderr)
        return None
    return ver if ver != str(pkg.get("pkgver", "")) else None


def update_manifest_version(manifest_path: Path, variant_key: str | None, new_ver: str) -> None:
    """Update pkgver/pkgrel in-place using line-level regex - never reformats the file."""
    lines = manifest_path.read_text().splitlines(keepends=True)
    result = []
    in_target = variant_key is None  # flat manifest: always in target
    variant_indent: int | None = None

    for line in lines:
        stripped = line.lstrip()
        indent = len(line) - len(stripped)

        if variant_key and not in_target:
            # Detect entry into the right variant block
            if re.match(rf'\s*{re.escape(variant_key)}:\s*$', line):
                in_target = True
                variant_indent = indent
                result.append(line)
                continue
        elif variant_key and in_target and variant_indent is not None:
            # Detect exit from the variant block (non-empty line at same/lower indent)
            if stripped and not stripped.startswith('#') and indent <= variant_indent:
                in_target = False

        if in_target:
            if re.match(r'\s*pkgver:\s*', line):
                line = re.sub(r'^(\s*pkgver:\s*).*$', f'\\g<1>{new_ver}', line)
            elif re.match(r'\s*pkgrel:\s*', line):
                line = re.sub(r'^(\s*pkgrel:\s*).*$', '\\g<1>1', line)

        result.append(line)

    manifest_path.write_text(''.join(result))


# ── Processing ────────────────────────────────────────────────────────────────

def _copy_assets(app_dir: Path, out_dir: Path) -> None:
    for asset in app_dir.iterdir():
        if asset.is_file() and asset.name != "manifest.yaml":
            shutil.copy2(asset, out_dir / asset.name)


def _fetch_sources(out_dir: Path, pkgname: str) -> None:
    if shutil.which("updpkgsums"):
        if subprocess.run(["updpkgsums"], cwd=out_dir, check=False).returncode != 0:
            raise UpdateFailed(f"updpkgsums failed for {pkgname}")
        return
    print("  Warning: updpkgsums not found, skipping checksum update.")


def _write_srcinfo(out_dir: Path, pkgname: str) -> None:
    if not shutil.which("makepkg"):
        print("  Warning: makepkg not found, skipping .SRCINFO generation.")
        return
    with open(out_dir / ".SRCINFO", "w") as f:
        if subprocess.run(["makepkg", "--printsrcinfo"], cwd=out_dir, stdout=f, check=False).returncode != 0:
            raise UpdateFailed(f"makepkg --printsrcinfo failed for {pkgname}")


def process_package(manifest_path: Path, variant_key: str | None, pkg: dict, force: bool, version_only: bool = False) -> dict | None:
    app_dir = manifest_path.parent
    pkgname = pkg["pkgname"]
    out_dir = app_dir / pkgname
    out_dir.mkdir(exist_ok=True)

    if is_git_pkg(pkg):
        return _process_git_package(app_dir, out_dir, pkg, force, version_only)

    new_ver = check_version(pkg, app_dir)
    if version_only:
        if new_ver is None:
            print(f"  {pkgname}: up to date ({pkg.get('pkgver', 'N/A')})")
            return None
    elif not force and new_ver is None and (out_dir / "PKGBUILD").exists():
        print(f"  {pkgname}: up to date ({pkg.get('pkgver', 'N/A')})")
        return None

    manifest_pkg = pkg
    if new_ver:
        print(f"  {pkgname}: {pkg.get('pkgver')} → {new_ver}")
        pkg = {**pkg, "pkgver": new_ver, "pkgrel": 1}
    else:
        print(f"  {pkgname}: generating PKGBUILD...")

    generate_pkgbuild(pkg, out_dir)
    _copy_assets(app_dir, out_dir)
    try:
        _fetch_sources(out_dir, pkgname)
        _write_srcinfo(out_dir, pkgname)
    except UpdateFailed:
        if new_ver:
            generate_pkgbuild(manifest_pkg, out_dir)
            _copy_assets(app_dir, out_dir)
        raise

    if new_ver:
        update_manifest_version(manifest_path, variant_key, new_ver)

    return {"dir": str(out_dir), "pkgname": pkgname, "pkgver": str(pkg.get("pkgver", ""))}


def _process_git_package(
    app_dir: Path,
    out_dir: Path,
    pkg: dict,
    force: bool,
    version_only: bool,
) -> dict | None:
    pkgname = pkg["pkgname"]

    if version_only and not force:
        print(f"  {pkgname}: checking git version...")
    elif not force and not version_only and (out_dir / "PKGBUILD").exists():
        print(f"  {pkgname}: up to date (git)")
        return None
    else:
        print(f"  {pkgname}: generating PKGBUILD...")

    generate_pkgbuild(pkg, out_dir)
    _copy_assets(app_dir, out_dir)
    _fetch_sources(out_dir, pkgname)

    resolved = resolve_git_pkgver(out_dir)
    if not resolved:
        raise UpdateFailed(f"pkgver() failed for {pkgname}")

    if version_only and not force:
        published = aur_pkgver(pkgname)
        if published == resolved:
            print(f"  {pkgname}: up to date ({resolved})")
            return None
        print(f"  {pkgname}: {published or 'new'} → {resolved}")
    else:
        print(f"  {pkgname}: resolved pkgver {resolved}")

    _write_srcinfo(out_dir, pkgname)
    return {"dir": str(out_dir), "pkgname": pkgname, "pkgver": resolved}


# ── Commands ──────────────────────────────────────────────────────────────────

def cmd_generate(args):
    path = Path(args.path)
    if not path.is_absolute():
        path = REPO_ROOT / path
    manifest = path / "manifest.yaml"
    filter_pkg = None
    if not manifest.exists():               # a variant dir was passed
        manifest = path.parent / "manifest.yaml"
        filter_pkg = path.name
    if not manifest.exists():
        print(f"No manifest.yaml found from {args.path}", file=sys.stderr)
        sys.exit(1)

    for key, pkg in load_packages(manifest):
        if filter_pkg and pkg["pkgname"] != filter_pkg:
            continue
        process_package(manifest, key, pkg, force=True)


def cmd_generate_all(args):
    for manifest in find_manifests():
        print(f"[{manifest.parent.name}]")
        for key, pkg in load_packages(manifest):
            process_package(manifest, key, pkg, force=args.force)


def cmd_check_updates(args):
    updated = []
    skipped = []
    for manifest in find_manifests():
        for key, pkg in load_packages(manifest):
            if is_git_pkg(pkg):
                print(f"  {pkg['pkgname']}: skipped (git variant)")
                continue
            try:
                if result := process_package(manifest, key, pkg, force=False, version_only=True):
                    updated.append(result)
            except UpdateFailed as exc:
                pkgname = pkg["pkgname"]
                print(f"  {pkgname}: skipped ({exc})", file=sys.stderr)
                skipped.append(pkgname)

    if skipped:
        print(
            f"Warning: {len(skipped)} package(s) skipped due to errors: {', '.join(skipped)}",
            file=sys.stderr,
        )

    if args.ci:
        print(f"packages={json.dumps(updated)}")
        if skipped:
            print(f"skipped={json.dumps(skipped)}")


def cmd_clean(args):
    for app_dir in PACKAGES_DIR.iterdir():
        if not app_dir.is_dir():
            continue
        for variant_dir in app_dir.iterdir():
            if variant_dir.is_dir():        # variant dirs are 100% generated
                shutil.rmtree(variant_dir)
    print("Cleaned.")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    ap  = argparse.ArgumentParser(description="missing-aur package manager")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("generate", help="Generate PKGBUILD(s) for one app or variant")
    p.add_argument("path", help="App dir (packages/foo) or variant dir (packages/foo/foo-bin)")
    p.set_defaults(func=cmd_generate)

    p = sub.add_parser("generate-all", help="Generate all PKGBUILDs")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_generate_all)

    p = sub.add_parser("check-updates", help="Check for new versions and regenerate")
    p.add_argument("--ci", action="store_true", help="Emit GitHub Actions output")
    p.set_defaults(func=cmd_check_updates)

    p = sub.add_parser("clean", help="Remove all generated files")
    p.set_defaults(func=cmd_clean)

    args = ap.parse_args()
    try:
        args.func(args)
    except UpdateFailed as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
