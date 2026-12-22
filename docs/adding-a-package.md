# Adding a package

Adding a package only requires a single `manifest.yaml` (and an optional `icon.png`).

## 1. Create the directory

```text
packages/
  <app>/
    manifest.yaml   # single source of truth
    icon.png        # optional, MUST be 64x64px PNG
```

> Do **not** create or commit `packages/<app>/<pkgname>/` (`PKGBUILD`, `.SRCINFO`). Those directories are gitignored and generated automatically.

## 2. Write `manifest.yaml`

Minimal example tracking GitHub releases (stable + prerelease):

```yaml
name: aurora
url: https://github.com/mollie2999/Aurora
license: MIT
pkgdesc: "Lightweight native Steam desktop client written in Rust"
depends:
  - glibc
  - gcc-libs
options:
  - "!strip"
  - "!debug"
source:
  - "Aurora-Linux-x86_64-${pkgver}.tar.gz::https://github.com/mollie2999/Aurora/releases/download/v${pkgver//_/-}/Aurora-Linux-x86_64.tar.gz"
package: |
  install -Dm755 "${srcdir}/aurora" "${pkgdir}/usr/bin/aurora"
desktop:
  Type: Application
  Name: Aurora
  Exec: aurora
  Icon: aurora
  Terminal: false
  Categories: [Game]

variants:
  bin:
    pkgver: "0"
    github:
      repo: mollie2999/Aurora
  rc-bin:
    pkgver: "0"
    github:
      repo: mollie2999/Aurora
      prerelease: true
```

## 3. Add an icon (optional)

If you include `packages/<app>/icon.png`, it **must** be exactly **64×64px** (PNG).

```bash
magick icon.png -resize 64x64 icon.png
# or
python3 scripts/fix_icon.py fix <app>
```

## 4. Set `pkgver: "0"` for new packages

Every new non-`-git` variant must start with `pkgver: "0"` so the nightly updater detects the initial upstream version and pushes it to the AUR.

## 5. Open a PR

- One package per PR.
- Title format: `feat: add <app>`.
- Use the **📦 Add package** PR template when opening the PR.
- You do **not** need to edit `README.md`; CI updates the package table on merge.
