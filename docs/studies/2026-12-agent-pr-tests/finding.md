This study was run by an AI agent working for me, using CQL's test-integrity-gate checker unmodified. I maintain Coding Quality Loop.

# Most agent-written tests do fail on the old code. In 4 of 48 PRs they did not, and none of those 4 changed behaviour

**Correction, 21 December 2026.** The first version said 5 of 48 PRs, and that two of them (starlette#3628, marimo#12189) changed runtime behaviour without a test that catches it. Both claims were wrong. starlette#3628 guards its fix through a pytest config change in `pyproject.toml`, which the checker did not copy to the old code. With that change applied, its tests fail on the old code. marimo#12189 changed only a docstring. The numbers and examples below are corrected. The per-test figure did not change.

**Headline: in 4 of 48 merged coding-agent PRs (8%), the PR's test changes pass on the code from before the PR.** In all 4, the PR changed nothing a runtime test could catch.

48 PRs ran cleanly, from 26 public Python repos, all opened and merged in 2026. Each one changed source code and added or changed pytest tests, and carried a Claude Code or Copilot coding-agent signal in the PR. In each case I took the PR's test files, ran them against the merge base, then ran them at the PR head, using CQL's `test_integrity.py` unmodified.

| Verdict (48 PRs that ran cleanly) | PRs |
|---|---|
| Discriminating: the PR's tests fail on old code, pass at the head | 44 (38 by assertion failures, 5 only because the old code lacked a new module or symbol, 1 only once the PR's pytest config change is applied) |
| Non-discriminating: the PR's tests pass on both | 4 |

77 PRs were selected. The other 29 failed at the head in my environment (17) or could not be installed or run (12). They are left out of the denominator, and `results.csv` gives the reason for each.

Per test, the picture is similar but spread wider. Of 195 newly added test functions that pass at the PR head, **19 (10%) also pass on the old code**. They come from 14 of the 38 PRs that added test functions, so in a third of those PRs at least one new test checks nothing the PR changed.

None of the 4 non-discriminating PRs looks like a mistake. Each changed nothing a runtime test could catch: a docstring fix (fastapi#15116), a type annotation (urllib3#3769), a docs config change with a loosened flaky assertion (dowhy#1536) and a docstring (marimo#12189). This study found no merged agent PR that changed behaviour without a test that fails on the old code.

## Three examples

1. **Discriminating, through config: [starlette#3628](https://github.com/Kludex/starlette/pull/3628), "Close `Request.stream()` generators with `aclosing`"** (Generated with Claude Code). The PR changes `starlette/requests.py` and `starlette/middleware/base.py`, rewrites four tests in `tests/middleware/test_base.py`, and removes a `filterwarnings` ignore for the `ResourceWarning` that the leak produces. With only the new test file, the old code gives `63 passed, 2 xfailed`, the same as the head. With the PR's `pyproject.toml` as well, the old code gives `6 failed, 57 passed, 2 xfailed` for that file and `21 failed, 1324 passed, 2 xfailed` for the full suite, which matches the 21 failures the PR description reports. The first version of this study called it non-discriminating. That was a gap in the method, not in the PR.
2. **Mostly discriminating, with one passenger: [pytest-mock#642](https://github.com/pytest-dev/pytest-mock/pull/642), "Only show introspection for failures about the call arguments"** (Generated with Claude Code). On old code: `9 failed, 160 passed, 1 skipped`. At the head: `169 passed, 1 skipped`. The PR works and is tested. Still, 1 of its 4 new test functions, `TestAssertWrappers::test_no_introspection_without_assert_rewrite`, passes on the old code too. Logs: `logs/pytest-dev__pytest-mock__642/`, rows in `per_test.csv`.
3. **Fully discriminating: [BittyTax#508](https://github.com/BittyTax/BittyTax/pull/508), "Fix empty audit balance filtering after staking support"** (Copilot coding agent). On old code: `10 failed, 2 passed`. At the head: `12 passed`. Both new test functions fail on the old code in at least one case. Logs: `logs/BittyTax__BittyTax__508/`.

## Limits

- The sample is small and skewed. 48 PRs, at most 3 per repo, from a hand-made list of popular pure-Python repos with plain pytest setups. Merged PRs only.
- It is mostly Claude Code: 45 of 48 PRs carry a Claude Code signal, and 3 are Copilot coding-agent PRs. The Devin PRs (all litellm) would not build, and no Codex PR met the rule that the signal must be in the PR author or body.
- "Agent PR" means the PR author or body carries the agent's signal. A human may have edited the tests.
- The checker copies changed test-path files to the old code, not changed test config (`pyproject.toml`, `setup.cfg`, `pytest.ini`, `tox.ini`). A PR that guards its change through config can be misread as non-discriminating. starlette#3628 was. None of the other 4 non-discriminating PRs changed test config. A discriminating verdict is not affected.
- Python 3.12, pytest, one Linux sandbox. 29 of 77 selected PRs did not run cleanly, mostly because of my environment (missing optional deps, build toolchains, path-dependent fixtures). If those PRs behave differently, the rate could move.
- Flakiness: every PR that reached the test stage ran twice, and all 66 got the same verdict both times. That limits flakiness but does not rule it out.
- A new test passing on old code is sometimes deliberate: a guard that pins behaviour the PR must not change. The headline measures "says nothing about this change", not test quality.
- The first pass had an isolation bug. With editable installs, head-only modules leaked into the old-code run. I found it, fixed it and reran everything, as described in `method.md`. The first-pass numbers are not published.

## Reproduce one example in under a minute

Requires `git`, `uv` and network access. This takes about 9 seconds with a warm uv cache, and longer on a cold one.

```bash
mkdir /tmp/try && cd /tmp/try
bash <path to this folder>/repro/repro_starlette_3628.sh
# expected last three lines:
# 63 passed, 2 xfailed            <- old code (merge base 7cb2f09) + the PR's test file
# 63 passed, 2 xfailed            <- PR head 1a7a23f
# 6 failed, 57 passed, 2 xfailed  <- old code + the PR's test file + the PR's pyproject.toml
```

The script clones starlette, checks out the PR head, installs the locked dev dependencies, and reinstalls starlette non-editable. It then copies `tests/middleware/test_base.py` into a worktree at the merge base and runs it there and at the head. Finally it also copies the PR's `pyproject.toml`, which turns the leaked-generator `ResourceWarning` into an error, and runs the old code again. That last run is the one that shows the PR's tests do catch the change. My own output is in `repro/repro_starlette_3628.output.txt`. To run the same check through CQL, use the commented `test_integrity.py` line at the end of the script. It reports `"status": "fail"` with reason `command did not fail against old source with proposed tests`. That is the method gap described under Limits: the gate copies changed test files, not changed config, so it misses this PR's guard.

## Files

- `results.csv` has one row per selected PR (77): verdict, old and head result, both runs, the exact command, the isolation check and the reason when a PR could not run. The command strings contain sandbox paths from the original run (`/tmp/...`, `/home/user/workspace/study/logs/...`).
- `per_test.csv` has each added test case that passes at the head, with its result on old code.
- The raw logs (about 133 MB: checker JSON for both runs, JUnit XML for old and head, setup and install logs, each PR's test diff, the diffstat and the import-isolation check) are not committed. The scripts in `scripts/` regenerate them in `logs/<owner>__<repo>__<pr>/`. See `scripts/README.md`.
- `method.md` covers selection queries, exclusions, the harness and the corrections made during the study. `scripts/` holds everything needed to rerun it.
