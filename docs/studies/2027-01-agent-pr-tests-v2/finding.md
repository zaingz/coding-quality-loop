This study was run by an AI agent working for me, using CQL's test-integrity-gate checker unmodified. I maintain Coding Quality Loop.

# Agent PRs and human PRs do about the same: in 4% of each, the PR's tests also pass on the old code

**Headline: 7 of 170 merged coding-agent PRs (4.1%, 95% interval 2.0% to 8.3%) have test changes that pass on the code from before the PR. For merged human PRs from the same repos and period, it is 6 of 154 (3.9%, 1.8% to 8.2%).** The two rates are the same within the noise (Fisher exact p = 1.0). In 152 matched pairs (each agent PR with the human PR from the same repo merged closest in time), 5 pairs have only the agent PR non-discriminating and 4 have only the human PR (exact McNemar p = 1.0).

This is v2 of [the December study](../2026-12-agent-pr-tests/finding.md). It is bigger (170 agent PRs from 124 repos, against 49 from 26), covers five agents instead of two, and adds the human baseline. The method is the same: take the PR's test changes, run them on the merge base, then at the PR head. Two harness fixes from the v1 rerun are in from the start: changed test config is carried to the old code, and each tree runs with an absolute `PYTHONPATH`. Every number here comes from my own run in December 2026.

## Results

PR level, PRs that ran cleanly (the PR's changed tests pass at the head in my sandbox):

| Group | Ran cleanly | Discriminating | Non-discriminating | Rate (95% Wilson interval) |
|---|---|---|---|---|
| Agent, all | 170 | 163 | 7 | 4.1% (2.0 to 8.3) |
| Human, same repos | 154 | 148 | 6 | 3.9% (1.8 to 8.2) |
| Claude Code | 85 | 82 | 3 | 3.5% (1.2 to 9.9) |
| Cursor | 39 | 39 | 0 | 0% (0 to 9.0) |
| Copilot coding agent | 25 | 23 | 2 | 8.0% (2.2 to 25.0) |
| OpenAI Codex | 12 | 11 | 1 | 8.3% (1.5 to 35.4) |
| Devin | 9 | 8 | 1 | 11.1% (2.0 to 43.5) |

The per-agent counts are too small to compare agents with each other. The intervals overlap almost entirely, and one PR more or less moves a small group by several points.

"Discriminating" includes PRs whose tests fail on the old code only because a new module or symbol is missing there (import or collection error): 39 agent PRs and 30 human PRs. That is a weaker signal than an assertion failure, but it does show the tests need the PR's code.

Per test function (new or edited test functions that pass at the head, in PRs that ran cleanly; a parametrized function counts as passing on old code only if every case does):

| | Agent | Human |
|---|---|---|
| Functions | 1,668 in 147 PRs | 1,051 in 132 PRs |
| Also pass on old code, pooled | 100 (6.0%) | 178 (16.9%) |
| Pooled share, 95% interval resampling PRs | 3.0% to 11.5% | 11.0% to 24.6% |
| PRs with at least one such function | 48 of 147 (33%) | 55 of 132 (42%) |
| Share per PR, median | 0% | 0% |
| Share per PR, mean | 14.0% | 18.4% |
| Share of all pass-on-old functions from the top 5 PRs | 35% | 39% |
| Pooled share without the top 5 PRs | 4.1% | 11.5% |

The pooled per-function gap (6.0% against 16.9%) is large, but a few PRs drive much of it. The human top 5 includes theHarvester#2687 (26 of 28 functions pass on old code), bpython#1059 (11 of 17), pip-tools#2505 (10 of 10) and two bulk test additions in HKUDS/AutoSwarm#27 and MaiBot#2120. Counted per PR, the difference is small and not clear: the mean per-PR share differs by 4.4 points (95% interval -1.7 to +10.3), and the share of PRs with at least one such function differs by 9 points (Fisher p = 0.14). The median PR in both groups has none. So humans in this sample add more new tests that also pass on the old code, but mostly in a handful of PRs, not as a general pattern. A test that passes on old code is often deliberate: a guard that pins behaviour the PR must not change.

CQL's GitHub Action script ran as a second, independent check on 309 of the 324 clean PRs. Where it gave a verdict (154 agent, 139 human) it agreed with the checker every time. It gave no verdict on 16 PRs (8 agent, 8 human, in 6 repos: fg-data-profiling, leptonai, locust, kopf, pytest, zarr-python). In all 16 the test files fail to import in both trees because the package's generated version module (`_version.py` and similar, written at build time) is missing from a plain checkout. That is a known limit of running from source, and the Action says so in its output.

## What the 13 non-discriminating PRs do

None of these is a finding about the PR or its author. It describes what the PR's tests do and do not show in my run.

| PR | Group | What changed | What the tests show |
|---|---|---|---|
| [Flexget#5361](https://github.com/Flexget/Flexget/pull/5361) | Claude Code | Rewrites the task-status query for speed and adds an index | The edited test checks the latest-execution values, which the old query also returns. A speed change with the same result. |
| [presidio#2009](https://github.com/data-privacy-stack/presidio/pull/2009) | Copilot | Fixes a region code in the phone recognizer defaults (`FE` to `FR`) | The new case uses an international `+33` number. The old defaults also find it and label it FR, so the case passes there too. |
| [jupytext#1526](https://github.com/jupytext/jupytext/pull/1526) | Copilot | Passes the logger so `--quiet` also silences a warning | The new test asserts that captured stdout and stderr are empty. It passes on the old code too. I did not establish whether the old warning reaches the captured streams in this setup. |
| [claude-code-tools#298](https://github.com/pchalasani/claude-code-tools/pull/298) | Claude Code | Reads the macOS keyboard layout only on the main thread | 2 of the 3 changed test functions skip here (they need `pynput` and a display). The third passes on both. |
| [graphtage#201](https://github.com/trailofbits/graphtage/pull/201) | Claude Code | Swaps tqdm's multiprocessing lock for a threading lock | The new test runs a probe in a subprocess and checks that no resource-tracker helper starts. It passes on old code in my sandbox. I did not establish why. |
| [OpenMontage#908](https://github.com/OpenMontageInc/OpenMontage/pull/908) | Codex | README translations, a `certifi` minimum in `setup.py`, small tool changes | The test checks the installed `certifi` bundle. Both trees share one environment, so it cannot differ between them. |
| [hermes-hudui#86](https://github.com/joeynyc/hermes-hudui/pull/86) | Devin | Picks the top 10 sessions with `heapq` instead of sorting all of them | The new test pins ordering and tie-breaking that the old code already produced. A speed change with the same result. Repro below. |
| [subliminal#1383](https://github.com/Diaoul/subliminal/pull/1383) | Human | Uses the provider's own hash name in two providers | The edited test calls `query` with the hash directly, so it does not go through the changed lookup. |
| [OpenMontage#831](https://github.com/OpenMontageInc/OpenMontage/pull/831) | Human | Raises the `certifi` minimum in `setup.py` | Same test as #908: it checks the installed bundle, shared by both trees. |
| [browser-use#6418](https://github.com/browser-use/browser-use/pull/6418) | Human | Rewrites the judge prompt text | A test that checked the old prompt wording is removed. The remaining tests pass on both. |
| [hermes-hudui#62](https://github.com/joeynyc/hermes-hudui/pull/62) | Human | Removes unused imports and variables | The test change is a removed unused import. Behaviour is meant to stay the same. |
| [pip-tools#2505](https://github.com/pypa/pip-tools/pull/2505) | Human | Raises the minimum pip version and drops compatibility branches | The tests drop old-pip branches. With a current pip installed in both trees, they pass on both. |
| [visidata#3140](https://github.com/saulpw/visidata/pull/3140) | Human | Adds a command to change float precision | The PR adds an input for the new command to the shared command test table. That file passes on the old code too. |

In 11 of the 13, the PR changed runtime code in the package. In 2 (OpenMontage#908 and #831) the code change is only outside the package (`setup.py` and tool scripts). Two patterns cover 6 of them: speed or cleanup changes that are meant to keep behaviour the same (Flexget#5361, hermes-hudui#86, hermes-hudui#62), and changes whose effect lives in the installed environment rather than the repo (OpenMontage#908 and #831, pip-tools#2505), which one shared environment cannot show.

## Exclusions

| Reason | Agent | Human |
|---|---|---|
| Run | 422 | 190 |
| The PR's changed tests fail at the head in my sandbox | 124 | 26 |
| Install or build failed | 60 | 0 |
| Not attempted: an earlier PR in the same repo failed to install or timed out | 41 | 0 |
| Could not fetch or check out the PR | 8 | 0 |
| Every changed test skipped at the head (hardware, display or optional package missing) | 5 | 4 |
| No changed test files relative to the merge base | 5 | 2 |
| Test run timed out (600 s) | 4 | 1 |
| Environment too large (venv over 3,000 MB) | 3 | 1 |
| No tests collected | 2 | 2 |
| **Ran cleanly** | **170** | **154** |

Human PRs were only run in repos where an agent PR had run cleanly, which is why they fail to install far less often. The "every changed test skipped" PRs pass on both trees, and the checker calls them non-discriminating. I count them as not run, because nothing in the PR's tests executed: presidio#2409 (GLiNER not installed), tchMaterial-parser#104 (Tk needs a display), bleak#1991, #1977, #1983 and #1973 (Bluetooth integration tests), pydicom#2326 and #2355 (optional pixel-data packages), cibuildwheel#2878 (container tests). Counted the checker's way, the rates are 12 of 175 (6.9%) for agents and 10 of 158 (6.3%) for humans, so the comparison does not change.

`results.csv` has one row per PR with the reason.

## Limits

- "Agent PR" means the PR carries a verifiable agent signal: the PR author account, a fixed marker in the PR body, or a co-author trailer or bot author on its commits. A human may have written or edited the tests. "Human PR" means none of those signals, no mention of an AI tool in the title, body or commits, and a user (not bot) author. Some human PRs will have had AI help that left no trace.
- The sample is Python repos on GitHub with over 1,000 stars, pushed to in November or December 2026 (plus the v1 repos), with a plain pytest setup that installs in one Linux sandbox (Python 3.12). 128 agent PRs could not run, mostly install failures. If those behave differently, the rates could move.
- Claude Code PRs outnumber the others about 9 to 1 among eligible PRs (12,521 of 13,855), so the sample caps them at one per repo. Cursor, Codex, Copilot and Devin are capped at two per repo. The agent rate is a sample rate, not a population estimate.
- Each PR's tests ran once through the checker and once through the Action (where it ran). Where both gave a verdict they agreed, which limits flakiness but does not rule it out.
- Both trees share one environment, installed from the PR head. A PR whose effect is a dependency change cannot be discriminating here.
- The renamed repos `567-labs/instructor` and `jazzband/pip-tools` appeared under both their old and new names. Their PRs are counted once, under the new names.
- Merged PRs only.

## Reproduce two cases

Both scripts need `git`, `uv` and network access, and take under 10 seconds with a warm uv cache. Set `CQL` to a checkout of this repo to also run the check through CQL's gate.

1. **Discriminating: [PyMySQL#1237](https://github.com/PyMySQL/PyMySQL/pull/1237), "Reject non-finite `decimal.Decimal` query parameters"** (Copilot coding agent: PR author `copilot-swe-agent`). The new `test_decimal_special_values` fails on the old code with `AssertionError: ProgrammingError not raised`.

   ```bash
   mkdir /tmp/try1 && cd /tmp/try1
   CQL=/path/to/coding-quality-loop bash <path to this folder>/repro/repro_pymysql_1237.sh
   ```

   My output (`repro/repro_pymysql_1237.output.txt`):

   ```
   1 failed, 7 passed in 0.05s      <- old code (merge base 097fad6) + the PR's test file
   8 passed in 0.04s                <- PR head 5331d4b
   pass old: fail head: pass        <- CQL's test_integrity.py
   ```

2. **Non-discriminating: [hermes-hudui#86](https://github.com/joeynyc/hermes-hudui/pull/86), "Reduce token-costs latency with bounded top-session selection"** (Devin: devin.ai link in the body and a `devin-ai-integration` co-author trailer). The new test pins the top-10 ordering, which the old code also produces.

   ```bash
   mkdir /tmp/try2 && cd /tmp/try2
   CQL=/path/to/coding-quality-loop bash <path to this folder>/repro/repro_hermes_hudui_86.sh
   ```

   My output (`repro/repro_hermes_hudui_86.output.txt`):

   ```
   14 passed in 0.61s               <- old code (merge base 237d174) + the PR's test file
   14 passed in 0.31s               <- PR head fd94d5a
   fail old: pass head: pass command did not fail against old source with proposed tests
   ```

## v1 rerun

Before v2, I reran v1 end to end with the same fixes. It reproduces, with small changes: 4 of 49 PRs non-discriminating (the same 4 as before), up from a denominator of 48 because browser-use#6623 now runs cleanly, and 18 of 195 new test functions passing on old code instead of 19. The correction is in the v1 `finding.md`, and the rerun output is in `v1_rerun/`.

## Files

- `results.csv`: one row per PR run (612): group, agent and signal, verdict, old and head result, reason, runtime-change class, config carried, the Action's result and agreement, the paired PR, the exact command and the log folder. Command strings contain sandbox paths (`/tmp/w2/...`, `/home/user/workspace/v2/study/...`).
- `per_test.csv`: each changed test case from the Action's per-test report, old and head result. `per_function.csv`: the same, grouped by test function.
- `summary.json`: counts by group and agent. `stats.json`: intervals, tests and the per-PR spread.
- `method.md`: how the sample was built and run, step by step. `scripts/`: everything needed to rerun it (see `scripts/README.md`).
- `logs_aggregation.tar.xz` (2.6 MB): the log files the aggregation reads. Rerunning `aggregate_v2.py` and `stats_v2.py` on it gives the committed CSV and JSON files byte for byte. The full logs (65 MB, with install output and diffs) are not committed; `batch_v2.py` regenerates them in `logs/<owner>__<repo>__<pr>/`.
