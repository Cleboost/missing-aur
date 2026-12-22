# Contributing

Thanks for contributing to **missing-aur**!

Adding a package only requires a single `packages/<app>/manifest.yaml` (and an optional 64×64px `icon.png`).

## Documentation

- [Adding a package](docs/adding-a-package.md) — step-by-step guide
- [Manifest reference](docs/manifest-reference.md) — schema, variants, `provides`/`conflicts`, `docs:`
- [Declarative shortcuts](docs/shortcuts.md) — `github:` and `desktop:` blocks
- [Best practices & pitfalls](docs/best-practices.md) — common rules checked by CI
- [CI workflows & CLI tools](docs/ci-and-cli.md) — local commands and GitHub Actions

## Quick PR rules

- **One package per PR.**
- Title format: `feat: add <app>`.
- Use the **📦 Add package** PR template (`.github/PULL_REQUEST_TEMPLATE/add-package.md`).
- Set `pkgver: "0"` on new non-`-git` variants and omit `pkgrel`.
- Do not commit generated `packages/<app>/<pkgname>/` directories (`PKGBUILD`, `.SRCINFO`).
- Do not edit `README.md` manually; CI updates the package table automatically.
