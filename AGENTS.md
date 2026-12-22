# AGENTS.md

Instructions for AI assistants working in **missing-aur**.

Before editing anything, read the relevant guide in [`docs/`](docs/README.md):

- [Adding a package](docs/adding-a-package.md) — step-by-step workflow
- [Manifest reference](docs/manifest-reference.md) — schema, variants, `provides`/`conflicts`, `docs:`
- [Declarative shortcuts](docs/shortcuts.md) — `github:` and `desktop:` blocks
- [Best practices & pitfalls](docs/best-practices.md) — rules checked by CI
- [CI workflows & CLI tools](docs/ci-and-cli.md) — local commands and GitHub Actions

## Scope & permissions

- **This repository (`missing-aur`)**: you may create/edit manifests, add icons, run checks, commit, push, and open PRs without asking permission for every step (unless the user specifies otherwise).
- **Upstream repositories**: **never** fork an upstream project, edit its README, or open a PR there unless the user **explicitly** asks you to.

## Key reminders

- Never edit or commit generated `packages/<app>/<pkgname>/` directories (`PKGBUILD`, `.SRCINFO`).
- Do not edit `README.md` manually; CI updates the package table on merge.
- Prefer the `github:` and `desktop:` declarative shortcuts instead of raw `curl | jq` or manual `.desktop` heredocs.
- Always resize `icon.png` to **64×64px** and set `pkgver: "0"` on new non-`-git` variants.
