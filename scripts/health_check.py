#!/usr/bin/env python3
"""Check every non-git manifest's versionChecker / github: block."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.git_pkgver import is_git_pkg
from lib.paths import PACKAGES_DIR
from lib.variant_relations import load_packages
from manage import _build_github_version_checker, _is_valid_pkgver, _prepare_version_checker


def check_all() -> tuple[int, list[dict]]:
    checked = 0
    failures: list[dict] = []

    for manifest in sorted(PACKAGES_DIR.glob("*/manifest.yaml")):
        app_dir = manifest.parent
        for _key, pkg in load_packages(manifest):
            pkgname = pkg.get("pkgname", app_dir.name)
            if is_git_pkg(pkg):
                continue
            checker = pkg.get("versionChecker")
            if not checker and (gh := pkg.get("github")):
                checker = _build_github_version_checker(gh)
            if not checker:
                failures.append({
                    "app": app_dir.name,
                    "pkgname": pkgname,
                    "reason": "missing versionChecker or github: block",
                })
                continue

            checked += 1
            cmd = _prepare_version_checker(checker)
            res = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=app_dir, timeout=30)
            ver = res.stdout.strip()
            if res.returncode != 0:
                err = (res.stderr or "").strip().splitlines()
                detail = err[-1] if err else f"exit {res.returncode}"
                failures.append({"app": app_dir.name, "pkgname": pkgname, "reason": detail})
            elif not _is_valid_pkgver(ver):
                failures.append({
                    "app": app_dir.name,
                    "pkgname": pkgname,
                    "reason": f"invalid version output: {ver!r}",
                })

    return checked, failures


def format_report(checked: int, failures: list[dict]) -> str:
    lines = [
        "<!-- missing-aur-health-report -->",
        "## Package health report",
        "",
        f"Checked **{checked}** non-git package(s): **{len(failures)}** issue(s) found.",
        "",
    ]
    if failures:
        lines.append("| App | Package | Problem |")
        lines.append("|---|---|---|")
        for f in failures:
            reason = f["reason"].replace("|", "\\|")
            lines.append(f"| `{f['app']}` | `{f['pkgname']}` | {reason} |")
    else:
        lines.append("All `versionChecker` / `github:` blocks returned a valid version.")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description="Health check all manifest version checkers")
    ap.add_argument("--output", help="Write markdown report to file")
    ap.add_argument("--ci", action="store_true", help="Emit GitHub Actions outputs")
    args = ap.parse_args()

    checked, failures = check_all()
    report = format_report(checked, failures)

    if args.output:
        Path(args.output).write_text(report)
    else:
        print(report)

    if args.ci and (gh_out := os.environ.get("GITHUB_OUTPUT")):
        with open(gh_out, "a") as f:
            f.write(f"checked={checked}\n")
            f.write(f"failures={len(failures)}\n")
            f.write(f"has_issues={'true' if failures else 'false'}\n")


if __name__ == "__main__":
    main()
