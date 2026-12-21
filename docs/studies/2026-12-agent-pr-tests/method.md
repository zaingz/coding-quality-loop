# Method: do agent-written tests fail on the old code?

Study run on 21 December 2026 by an AI agent working for Zain Zafar, who maintains CQL. Every number in `finding.md` comes from `results.csv` and `per_test.csv`. Those files are produced by `scripts/aggregate.py` from the raw logs in `logs/`. The raw logs are not committed, but the scripts regenerate them (see `scripts/README.md`).

## Question

When a coding agent opens a PR that changes source code and adds or changes tests, do those tests fail on the code as it was before the PR? A test that passes both before and after the change does not show that the change did anything.

## Selection

All GitHub access was read-only (`gh api` GET requests and `git clone`/`git fetch`). Nothing was posted, starred or opened anywhere.

1. Search. I ran GitHub issue search (`search/issues`) once per agent signal, restricted to a hand-picked list of 101 public, mostly pure-Python repos. Up to 8 repos went in each query (`repo:a repo:b ...`), up to 3 pages of 100 results each. The exact script is `scripts/search2.py` and the repo list is inside it. The signals were:
   - `author:app/copilot-swe-agent is:pr is:merged created:>=2026-01-01`
   - `"Claude Code" is:pr is:merged created:>=2026-01-01`
   - `"Co-Authored-By: Claude" is:pr is:merged created:>=2026-01-01`
   - `author:app/devin-ai-integration is:pr is:merged created:>=2026-01-01`
   - `codex is:pr is:merged created:>=2026-01-01`

   An earlier GitHub-wide search (`scripts/search.py`, 1,000 results per signal) turned up mostly toy or personal repos. I only used it to add a few repos to the targeted list.
2. Agent signal required in the PR itself. I kept a PR only if the PR author was the Copilot coding agent or the Devin bot, or if the PR body contained `Generated with Claude Code`, `Co-Authored-By: Claude`, a `chatgpt.com/codex` task link or a `devin.ai` link (`signal()` in `scripts/candidates.py`). PRs where the signal appeared only in commit messages or comments were dropped. This is conservative, and it removed many PRs from big repos (fastmcp, pydantic-ai, the MCP python-sdk) whose agent signal sits in commit trailers.
3. File filter, using the GitHub PR files API. The PR must change at least one non-test `.py` file, and it must add or modify at least one `.py` test module (`test_*.py` or `*_test.py` under a test path). "Test path" uses CQL's own `is_test_path()`.
4. Excluded up front: repos with heavy native builds or non-pytest harnesses (pyca/cryptography, Pillow, borg, django, saltstack, wagtail, celery), a Frappe app, a Home Assistant integration, and one heavy Microsoft notebook library.
5. Sampling. I checked 500 candidate PRs (at most the 15 most recent per repo per signal). 146 PRs from 35 repos passed steps 2 and 3. From each repo I took the 3 most recently merged, giving 77 PRs from 35 repos (`scripts/selected.txt`). Nothing was picked by hand after that point.

## Running each PR

`scripts/run_pr.py` does the following for each PR:

1. Clone with `--filter=blob:none` into a work directory (`/tmp/repos` in the original run). Fetch `pull/N/head` and the merge commit.
2. Old code = `git merge-base <PR head> <merge commit>^1`. New code = the PR head commit, which is what the agent pushed.
3. Environment: a fresh `uv` venv on Python 3.12. If the repo has `uv.lock`, run `uv sync --frozen --all-groups`. Otherwise run `uv pip install -e .[test/tests/testing/dev extras]` plus dependency groups, `requirements*test*.txt` and `pytest<9`. A few repos needed small per-repo settings, all listed in `scripts/repo_cfg.json`. Examples: ansible needs `-r test/units/requirements.txt`. Some repos needed one missing test dependency (pytz, flaky, aiohttp, python-dotenv, mike). urllib3 and pipx needed their gitignored generated `_version.py`/`version.py` copied into the old checkout.
4. Isolation. After installing, the project itself is reinstalled non-editable, and each run puts the checkout under test first on `PYTHONPATH`. Before every run, `scripts/isocheck.py` imports each changed source module and records where it was loaded from. In all 48 PRs that ran cleanly, every changed module loaded from the tree under test. Modules that do not exist at the base raised `ModuleNotFoundError` there, as they should.
5. The check itself is CQL's checker, used unmodified: `python3 skills/test-integrity-gate/scripts/test_integrity.py --base <merge-base> --command "<focused pytest command>"`, run from the PR head checkout. The checker makes a git worktree at the base, copies every changed test-path file from the head into it (test modules, plus any conftest or fixture files the PR changed), runs the command there, then runs it at the head. The command only runs the PR's changed test modules: `python -m pytest -q -p no:cacheprovider --junitxml=... <changed test files>`. The exact command for each PR is in `results.csv`, column `command`. It does not copy changed test config such as `pyproject.toml`. That misread starlette#3628 in the first version; see the correction in `finding.md`.
6. Each PR was run through the checker twice (`checker_run1.json` and `checker_run2.json`).

## Verdicts (PR level, from run 1)

| Verdict | Rule |
|---|---|
| discriminating | the test command fails on old code + PR tests, and passes (exit 0) at the PR head |
| non-discriminating | the command passes on both |
| fails on both | the command fails at the head in our environment. For almost every case in this sample that is a gap in our environment, not a property of the PR (see `reason`) |
| could not run | install or build failed, the run timed out, or the PR's tests were all skipped |

`old_failure_kind` separates two cases. "test failures" (pytest exit 1) means the tests ran and assertions failed. "collection/import error" (exit 2 or 4) means the old code could not even import what the tests need, usually a new module or symbol. Both count as discriminating, but the second is a weaker signal.

## Per-test analysis (`per_test.csv`)

I parsed both runs' JUnit XML. A test function counts as "added" if its `def test_...` line is a `+` line in the PR's test diff. The enclosing class comes from the hunk header or a preceding `class` line, so `TestZhCn::test_phone_number` is not confused with `TestArAe::test_phone_number`. For each added test that passes at the head, I recorded its result on the old code. A parametrized function counts as passing on old only if every one of its cases passed on old. This rule matters: one faker PR has a test parametrized over about 200 locales, where only the buggy locales fail on old code.

## Corrections made during the study (kept for transparency)

- First pass, superseded. It used editable installs. In datasette#3195 the old-code run imported `datasette.cors`, a module that does not exist at the base. setuptools' editable finder had resolved it from the head checkout. A missing-at-base module could therefore leak into the old run and make tests look non-discriminating. I switched to non-editable installs plus the import check and reran all 77 PRs. The first-pass CSVs are not published. That pass also used a name-only per-test match that over-counted. Do not use those numbers.
- urllib3#3769 and pipx#2035 first failed on old code only because a generated version file was missing from the clean worktree. Those were harness failures, not discrimination. I fixed this by copying the file and reran both.
- dspy#10730 first looked non-discriminating, but its changed test was skipped because an optional docs dependency (`mike`) was missing. After installing it and rerunning, it is discriminating.

## Limits (read before quoting the number)

- Sample bias. 48 runnable PRs from 26 repos, at most 3 per repo, and only repos I listed by hand: popular, pure-Python, plain pytest. Repos with heavy builds, monorepos and big-install projects (litellm, ibis, speakeasy, opensanctions, langgraph) dropped out at the install step. Merged PRs only, so maintainers had already accepted these.
- Agent mix. 45 of the 48 runnable PRs carry a Claude Code signal (37 "Generated with Claude Code", 8 "Co-Authored-By: Claude") and 3 are Copilot coding-agent PRs. None of the Devin PRs (all litellm) could be built, and no Codex PR met the PR-body signal rule. This is mostly a Claude Code result.
- Agent attribution comes from the PR author or body. A human may have written or edited some of the tests. The signal says an agent was involved, not that it wrote every line.
- Python only, pytest only, Python 3.12 only, one Linux sandbox.
- Flakiness. Every PR that got as far as running tests (66 of 77) ran twice, and all 66 got the same verdict both times. Earlier runs at higher parallelism showed one inspect_ai PR flipping, and its final runs were stable. Two runs cannot rule out rarer flakes.
- "Fails on both" and "could not run" (29 of 77) are mostly our environment: missing optional deps, network-dependent fixtures, path-dependent tests, unsupported build toolchains. They are left out of the denominator, not counted as agent failures.
- Non-discriminating is not the same as worthless. Some changes have no runtime effect: a docstring fix, a type hint, or tightening a flaky assertion. A test can't fail on the old code for those. Some new tests that pass on old code are deliberate guards that pin down behaviour the PR must not change. The number measures "proves nothing about this change", not test quality in general.
- The added-test detection is syntactic. Renamed or moved tests count as added, and changes to existing tests are not counted per test (they are covered by the PR-level verdict).
