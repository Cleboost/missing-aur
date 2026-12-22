# CI workflows & CLI tools

## Local commands

```bash
python3 scripts/manage.py generate packages/<app>          # generate one app
python3 scripts/manage.py generate-all --force             # regenerate everything
python3 scripts/manage.py check-updates                    # check + regenerate if newer
python3 scripts/manage.py clean                            # remove all generated files
python3 scripts/lint_manifest.py check --base origin/main  # lint changed manifests
python3 scripts/fix_icon.py check [app...]                 # verify icon.png is 64x64
python3 scripts/fix_icon.py fix [app...]                   # resize icon.png to 64x64
python3 scripts/generate-readme.py check                   # verify README table
python3 scripts/generate-readme.py fix                     # regenerate README table
```

## GitHub Actions workflows

| Workflow | Trigger | Role |
|---|---|---|
| `pr-welcome.yml` | PR opened | Posts the initial sticky status comment (`<!-- missing-aur-pr-status -->`) |
| `pr-check.yml` | PR opened / sync / reopened | Runs `package-check` and Arch Linux `build-test` (cancels obsolete runs via `concurrency`) |
| `pr-recap.yml` | `PR Check` completed | Updates the same sticky status comment with results and real `build-test` outcome |
| `pr-merged.yml` | PR merged | Notifies when the next nightly AUR publish will run |
| `update-readme.yml` | Push to `main` (`packages/**`) | Regenerates the `README.md` package table |
| `aur-updater.yml` | Nightly schedule | Checks upstream versions and pushes updates to the AUR |

In `pr-check.yml`, `build-test` installs **and then removes** each variant one by one (`pacman -R --noconfirm "$pkgname"`), so mutually-conflicting sibling variants (e.g. `aurora-bin` and `aurora-rc-bin`) can all be tested in the same job.
