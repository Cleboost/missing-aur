# AGENTS.md

Instructions for AI assistants working in **missing-aur**. See [CONTRIBUTING.md](CONTRIBUTING.md) for the full schema reference.

## Scope & permissions

- **This repository (`missing-aur`)**: you may create/edit manifests, add icons, run checks, commit, push, and open PRs without asking permission for every step (unless the user specifies otherwise).
- **Upstream repositories**: **never** fork an upstream project, edit its README, or open a PR there unless the user **explicitly** asks you to.

## Package layout

```
packages/
  <app>/
    manifest.yaml   # single source of truth
    icon.png        # optional, MUST be 64x64px
```

- **Never** edit or commit generated directories `packages/<app>/<pkgname>/` (`PKGBUILD`, `.SRCINFO`). They are gitignored and generated on demand by `scripts/manage.py generate` and CI.
- You do **not** need to edit `README.md` manually; CI regenerates the package table on merge.

## Common pitfalls (checked by CI)

1. **Icon size (`icon.png`)**: Must be **exactly 64×64px** (PNG). If you download a larger icon (e.g. 256×256), resize it to 64×64 before committing (e.g. `magick icon.png -resize 64x64 icon.png` or `scripts/fix_icon.py`).
2. **New packages must use `pkgver: "0"`**: Set `pkgver: "0"` on every new non-`-git` variant so the nightly updater detects and publishes the initial version.
3. **Prefer `github:` and `desktop:` shortcuts**:
   - Use `github: { repo: owner/repo, prerelease: false }` (or `github: owner/repo`) instead of writing raw `curl | jq` `versionChecker` commands when tracking standard GitHub releases.
   - Use the top-level `desktop:` YAML block instead of writing `.desktop` entries manually in `package:`.
4. **Avoid heredocs in `package:`**: The generator indents every line inside `package() { ... }`, which shifts closing heredoc delimiters (e.g. `DESKTOP`) and causes a bash syntax error. Use `desktop:` or `printf '%s\n' ... | install -Dm644 /dev/stdin ...` instead.
5. **Hyphens in `pkgver` / GitHub tags**: Arch `pkgver` cannot contain `-`. Use `gsub("-"; "_")` in `versionChecker` (jq), and `${pkgver//_/-}` (global replacement, not `${pkgver/_/-}`) in `source` when tags contain multiple hyphens (e.g. `v1.0.0-rc7-test.185`).
6. **Hoist shared fields**: Put fields shared by all variants (`url`, `license`, `pkgdesc`, `depends`, `optdepends`, `options`, `source`, `package`, `desktop`) at the top level of `manifest.yaml`.
7. **Variant conflicts**: By default, sibling variants automatically get `provides` and `conflicts` injected for the base `name` and siblings. Set `providesBase: false` only for independent products.

## Useful local commands (when available)

```bash
python3 scripts/lint_manifest.py packages/<app>/manifest.yaml
python3 scripts/manage.py generate packages/<app>
```

Note: `pr-check.yml` runs `package-check` and an Arch Linux `build-test` (which installs and then removes each variant one by one so mutually-conflicting variants can all be tested).
