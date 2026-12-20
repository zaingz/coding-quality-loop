# coding-quality-loop

[![npm](https://img.shields.io/npm/v/coding-quality-loop?style=flat-square&color=111111&label=npm)](https://www.npmjs.com/package/coding-quality-loop)
[![signed provenance](https://img.shields.io/badge/provenance-signed-111111?style=flat-square&logo=sigstore&logoColor=white)](https://registry.npmjs.org/-/npm/v1/attestations/coding-quality-loop@7.0.0)
[![zero deps](https://img.shields.io/badge/runtime%20deps-none-111111?style=flat-square)](package.json)

Agree on an outcome with your coding agent, check it on real builds and review
the evidence before merging. Works with Claude Code and Codex. The installer
uses Node.js 22+, Python 3.10+ and Git. No runtime packages to install.

## Get started

For an existing 6.x project, [follow the upgrade steps](https://github.com/zaingz/coding-quality-loop/blob/v7.0.0/CHANGELOG.md#700)
to clear old presets and migrate your configuration first.

```sh
npx coding-quality-loop init --dry-run
npx coding-quality-loop init
npx coding-quality-loop check
```

Review the changes and commit the installation separately. Ask your agent to
use Coding Quality Loop on a small fix. For a review by a different model
family, follow the installed `assets/routing/README.md` and confirm the
models your hosts actually use.

## Compare outcomes

In a disposable Linux or macOS project with a
[pinned agreement](https://github.com/zaingz/coding-quality-loop/blob/v7.0.0/docs/outcomes.md),
compare a committed change to its trusted base. This executes project code.
Use reviewed code, synthetic inputs and no credentials.

```sh
npx coding-quality-loop@7.0.0 compare --base origin/main --output ../review.json
npx coding-quality-loop@7.0.0 dashboard
```

Open the printed loopback address to inspect local project activity and load
the report in **Outcomes**. The dashboard indexes local session metadata
under `.quality-loop/control/`. Stop it with Ctrl+C. The comparison is advisory.

## Manage an installation

```sh
npx coding-quality-loop init --host codex
npx coding-quality-loop add claude-code
npx coding-quality-loop add git
npx coding-quality-loop remove --dry-run
npx coding-quality-loop remove
```

`check` uses the installation manifest to check files and hook wiring.
The installer stops before writing if a required `.bak` name is already taken.
It records the backups it creates. Keep them until removal.
Removal preserves changes outside the managed instructions and hook groups.
Review edits to installed scripts first. Removing those files restores any
pre-install backups and can replace later edits.

[All hosts and commands](https://github.com/zaingz/coding-quality-loop/blob/v7.0.0/docs/guide.md)
· [MIT license](https://github.com/zaingz/coding-quality-loop/blob/main/LICENSE)
