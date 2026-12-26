# Contributing

The most useful contribution is a small example where a sensible fix passed
the tests and a person still had a problem. [Share a missed case](https://github.com/zaingz/coding-quality-loop/issues/new?template=missed-case.md).
A short description is enough. Please invent the data and leave out private
code, logs and conversations. Report security concerns [privately](SECURITY.md).

> We asked for Undo. Six tests passed. The recipient still got a preview.
> Send a second message normally to check that delivery works.

## For a pull request

Small fixes and examples can go straight to a pull request. For larger work,
discuss the missed behavior first. Say what should change, what must keep
working and which simpler option you tried.

- Keep the prompt easy to paste. Change [the plain text](assets/prompts/drop-in-prompt.md)
  and match it on all the surfaces checked by `Delivery.test_same_prompt_everywhere`.
- For changes to checks, include a plausible wrong result that fails for the right
  reason and a correct one that passes. Preserve existing expectations.
- Keep the Python runtime standard-library only and the CLI dependency-free.
  Edit templates under `hosts/`. A source clone has no active host hooks.
- Ask a fresh reviewer to check the original request and reproduce the important
  result before merging. Follow the [registered protocol](bench/PROTOCOL.md)
  for benchmark changes.

## Local development

Use Python 3.10+, Git and Node.js 22+. No project installation is required.
Run the checks for the part you changed. The delivery tests use disposable
repositories on macOS and Linux.

```sh
python3 -B examples/rounding.py
python3 evals/run_delivery_evals.py
npm test --prefix packages/npm
```

While iterating, start with the case that would catch the mistake. Each
command below runs one existing test from the repository root.

| What changed | First check |
| --- | --- |
| Wording or wrapping of the shared prompt | `python3 evals/run_delivery_evals.py Delivery.test_same_prompt_everywhere` |
| Offline package contents or installation | `python3 evals/run_delivery_evals.py Delivery.test_offline_package` |
| Invoice comparison and reported amounts | `python3 evals/run_compare_evals.py Comparisons.test_invoice` |

For example, a stale prompt in the npm README fails the first check without
building a tarball. Run the affected suites once the edit settles. When
several agents share the work, give the reviewer the revision, commands
and results so they can independently challenge the important behavior
without repeating unrelated checks. Recheck after relevant changes.

The [evaluation index](evals/) explains the other checks. Before release,
run [the full suite](.github/workflows/evals.yml) and [npm smoke tests](.github/workflows/npm-smoke.yml)
on the exact revision. Review changes to release workflows and hook templates carefully.

[Package CI](.github/workflows/npm-changes.yml) checks the full Git diff.
It skips the platform jobs only for known unrelated paths, such as the root
README and study files. Changes to the npm README or a vendored file still
run every combination. Missing base commits also run the full set.
A new push to a PR cancels its older checks. Main runs stay independent.

Before publishing, confirm all combinations ran on the release commit. If
the automatic run skipped them, dispatch `gh workflow run npm-smoke.yml --ref main`
and check that its commit matches the intended release. The manual workflow
always runs the full matrix and cannot publish.

## Publishing to npm

Pack from a clean Git checkout. The prepack script copies only tracked paths
from its runtime list. Stage new runtime files before testing the package.
Run `npm pack --dry-run` in `packages/npm` and inspect the file list.

The [release workflow](.github/workflows/publish-npm.yml) installs and tests a
single tarball. A separate GitHub-hosted job checks its SHA-256 checksum,
package name, repository and version before publishing those same bytes with
provenance. Only this job can request a short-lived identity using OpenID
Connect (OIDC). There is no stored npm publishing token to rotate.

The [trusted publisher](https://docs.npmjs.com/trusted-publishers/) for
`coding-quality-loop` must match `zaingz/coding-quality-loop`, workflow filename
`publish-npm.yml` and environment `npm-publish`. Allow direct `npm publish`.
Separate dist-tag management is unnecessary. Keep the GitHub environment
restricted to the `main` branch and version tags matching `v*.*.*`. Anyone
who can change the workflow on those refs can affect publication.

Rehearse on main before a release or after changing Node, npm or the trust
settings. Run this command from the repository.

```sh
gh workflow run publish-npm.yml --ref main -f dry_run=true
```

Check that the installed comparison passes, npm accepts the GitHub identity
and the upload step is skipped. npm can exit zero without authenticating, so
the rehearsal requires the pinned CLI's successful exchange message. An
already published version is expected to fail npm's duplicate check after
authentication. The rehearsal neither uploads a version nor signs provenance.

Follow the [release checklist](docs/guide.md#release--pinning) for an approved release. Publishing
a GitHub release at the matching `vX.Y.Z` tag triggers the real upload. For
recovery, first check the registry and rerun the failed job only if the
version is absent. If the artifact has expired, rerun all jobs on the same
tag. A manual upload also requires that exact tag and `dry_run=false`.
Verify the new version, provenance and a clean install from npm afterwards.

## License

By contributing you agree your work is licensed under the MIT license, same as the rest
of the repo.

## Code of conduct

Be kind, be direct, assume good faith. Do not attack contributors. If a discussion is
going sideways, step away and come back.
