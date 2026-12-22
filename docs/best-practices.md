# Best practices & common pitfalls

These rules are checked by CI or prevent subtle `makepkg` failures.

## 1. Resize `icon.png` to 64×64px

`package-check` rejects any icon that is not exactly **64×64px** (PNG).

```bash
magick packages/<app>/icon.png -resize 64x64 packages/<app>/icon.png
```

## 2. Avoid heredocs in `package:`

`scripts/manage.py` indents every line inside `package() { ... }`, which shifts closing heredoc delimiters (e.g. `DESKTOP`) and causes a bash syntax error.

- **Preferred**: use the declarative [`desktop:`](shortcuts.md#desktop-auto-generated-desktop-entry) block.
- **Alternative**: use `printf '%s\n' ... | install -Dm644 /dev/stdin ...`.

## 3. Handle multiple hyphens in `pkgver` / tags

Arch `pkgver` cannot contain `-`.

- In `versionChecker` (`jq`): use `gsub("-"; "_")` (or use the [`github:`](shortcuts.md#github-auto-generated-versionchecker) shortcut).
- In `source`: use **`${pkgver//_/-}`** (global replacement), **not** `${pkgver/_/-}` (which only replaces the first `_` and breaks tags like `v1.0.0-rc7-test.185`).

## 4. Hoist shared fields

Put fields shared across all variants (`url`, `license`, `pkgdesc`, `depends`, `optdepends`, `options`, `source`, `package`, `desktop`) at the top level of `manifest.yaml`.

## 5. Do not set `pkgrel`

Leave `pkgrel` out of `manifest.yaml`; generated `PKGBUILD`s default to `pkgrel=1`.

## 6. Never commit generated directories

`packages/<app>/<pkgname>/` (`PKGBUILD`, `.SRCINFO`) are gitignored and regenerated on demand.

## 7. Upstream repositories

Never fork an upstream project, edit its README, or open a PR there unless explicitly requested.
