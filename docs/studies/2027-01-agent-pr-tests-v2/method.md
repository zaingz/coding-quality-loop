# Method

The question is the same as in v1: when a merged PR changes source code and adds or changes pytest tests, do those tests fail on the code from before the PR? v2 asks it for five coding agents and for human PRs from the same repos and period.

All GitHub access was read-only (search, GraphQL and REST reads, clones). No issues, PRs or comments were made in any repo outside CQL.

## 1. Repos

`scripts/repos_universe.py` builds the repo list from the 101 v1 repos plus two GitHub repository searches, sorted by stars: `language:python stars:>3000 pushed:>2026-11-01` and `language:python stars:1000..3000 pushed:>2026-11-01`. The search API returns at most 1,000 results per query, so this is the top of each band, not all of it. After dropping archived repos and forks, 2,023 repos remain (`scripts/universe.txt`).

## 2. PRs and agent signals

`scripts/list_prs.py` lists merged PRs created from 1 January to 15 December 2026, newest first, through GraphQL: title, body, author, commit messages and commit authors (first 60 commits), and changed files (first 100). Every repo gets one page of 40. Repos where that page had an agent signal get up to 5 pages (the first 80 or so repos listed got up to 8, before I lowered the cap to save API calls). This listed 125,601 PRs. 17 repos failed to list and are left out.

`scripts/signals.py` decides the group. Only verifiable signals count, and each one found is recorded in `agent_signal`:

| Agent | Signals |
|---|---|
| Claude Code | body "Generated with Claude Code", body or commit `Co-Authored-By: Claude` (commit trailer must carry an anthropic.com address), a claude.ai/code session link, PR or commit author `claude` |
| OpenAI Codex | a chatgpt.com/codex task link, a Codex co-author trailer, PR or commit author `chatgpt-codex-connector` |
| Copilot coding agent | PR or commit author `Copilot` / `copilot-swe-agent` |
| Cursor | a cursor.com agent link, a `cursoragent@cursor.com` co-author trailer, PR or commit author `cursor` / `cursoragent` |
| Devin | a devin.ai session or review link, a `devin-ai-integration` co-author trailer, PR or commit author `devin-ai-integration` |

A `Co-authored-by: Copilot` trailer does not count, because GitHub adds it for accepted review suggestions too. A PR with such a trailer, or with any AI word in its title, body or commits (Claude, Copilot, Codex, ChatGPT, GPT-n, Gemini, Cursor agent, Devin, Aider, "AI-generated" and similar), goes to neither group. A PR naming more than one agent is dropped.

A human PR has no agent signal, no such word, and a user (not bot) author.

## 3. Eligibility

`scripts/select_v2.py`, same file rule as v1: at most 100 files and 60 commits (so the lists are complete), at least one changed non-test `.py` file, and at least one added or changed test module (`test_*.py` or `*_test.py` under a test path, by CQL's `is_test_path`). Only each repo's 200 newest PRs are considered. Output (`scripts/select_v2.out.txt`):

- 13,855 eligible agent PRs: Claude Code 12,521, Cursor 593, Devin 400, OpenAI Codex 183, Copilot coding agent 158.
- 26,611 eligible human PRs.
- Dropped: 9,273 with an AI mention but no verifiable signal, 176 naming several agents, 2 with a bot author.

Per repo and agent, the 3 newest eligible agent PRs are kept: 2,313 PRs in 763 repos.

## 4. Repo precheck

`scripts/repo_precheck.py` drops repos that this sandbox (4 cores, 7 GB RAM, 25 GB disk, no GPU) cannot build, judged from the default branch before any PR runs: native builds (`Cargo.toml`, `CMakeLists.txt` or `meson.build` at the root, or `ext_modules` in `setup.py`), heavy ML dependencies (torch, tensorflow, jax, vllm, CUDA packages and similar), no `pyproject.toml`/`setup.py`/`setup.cfg` at the root, and the repos v1 could not build or excluded. 415 of 763 repos pass (`scripts/repo_precheck.json`, counts in `scripts/sample_stats.json`).

## 5. Sample

`scripts/sample_v2.py`, seed 20270101:

- Cursor, Codex, Copilot and Devin: up to 2 newest eligible PRs per repo and agent.
- Claude Code: 1 newest eligible PR per repo, in a random sample of repos. Stage 1 took 120 repos. It gave 131 clean agent PRs, under the target of 150, so stage 2 added 90 more Claude Code repos drawn with seed 20270102 from the ones stage 1 did not pick. Stage 1's picks are unchanged.

Run list (`scripts/run_v2.json`): 426 agent PRs in 279 repos. 4 of them sit in two repos listed under old names (`567-labs/instructor`, `jazzband/pip-tools`) whose PRs also appear under the new names. Those two are dropped in aggregation, leaving 422.

## 6. Running one PR

`scripts/run_pr.py`, as in v1, with the v1 rerun fixes:

1. Clone with `--filter=blob:none`, fetch the PR head, take the merge base of the head and the merge commit's first parent.
2. Make a Python 3.12 venv with uv at the PR head and install the project with its test extras or dependency groups (`scripts/repo_cfg.json` holds per-repo fixes), then reinstall it non-editable so head-only modules cannot leak into the old-code run. `PIP_NO_CACHE_DIR=1`. A venv over 3,000 MB is abandoned ("environment too large").
3. Run CQL's `skills/test-integrity-gate/scripts/test_integrity.py` unmodified, with `--base <merge base>` and a pytest command for just the PR's changed test files. The checker copies the changed test-path files into a worktree at the base and runs the command there and at the head. Timeout 600 s per run.
4. The command first runs `scripts/carry_config.py`, which in the old-code tree applies the PR's changes to the pytest sections of `pyproject.toml`, `setup.cfg` and `tox.ini`, and copies `pytest.ini` and every changed `conftest.py`. At the head it does nothing.
5. `PYTHONPATH` is absolute (`$PWD/...`), with `src` first for src layouts. `scripts/isocheck.py` logs where each changed module was imported from, to confirm it is the tree under test.
6. Then CQL's Action script (`.github/actions/test-integrity/check_pr_tests.py`) runs as a second, independent check with per-test results. It is skipped for repos that need a custom working directory or paths.
7. `scripts/runtime_change.py` compares each changed non-test `.py` file at base and head after `ast` parsing with docstrings removed, and says whether runtime code changed, only annotations changed, or nothing did. The aggregator marks a PR whose code changes are all in `docs/`, `examples/`, `scripts/`, `tools/`, `benchmarks/`, `.github/`, `setup.py`, `noxfile.py` or a root `conftest.py` as "only outside the package".

After each repo, its clone and venv are deleted. Only logs are kept.

## 7. Human baseline

`scripts/batch_v2.py` processes each repo's agent PRs newest first. For each agent PR that runs cleanly, it runs the eligible human PRs from the same repo, nearest merge date first, until one runs cleanly, at most 3 tries. Each human PR is used once. Pairs are in `logs/<repo>__pairs.json` and in the `paired_human` / `paired_agent` columns. 152 of 170 clean agent PRs got a clean human match. If a repo fails to install or times out, its remaining PRs are skipped.

## 8. Verdicts

From the checker's run:

- **Discriminating**: old code fails (exit 1, or 2/4 for a collection or import error), head passes.
- **Non-discriminating**: both pass.
- **Fails at head**: the changed tests fail at the head in my sandbox.
- **Could not run**: install, checkout, timeout, no tests collected (exit 5), or no changed test files relative to the base.

One rule on top: a PR that passes on both but whose changed tests were all skipped at the head is counted as "could not run". The Action's per-test report decides this; where the Action did not run, the head JUnit file does, limited to the test functions the PR's diff adds or edits. This moved 5 agent and 4 human PRs out of the non-discriminating count. Counted without the rule, the rates are 12 of 175 and 10 of 158.

Per test: from the Action's report, every changed test case that passes at the head, with its old-code result. A file where the Action notes that no test function changed directly (only fixtures or helpers did) is left out. A parametrized function counts as passing on old code only if all its cases do (`per_function.csv`).

## 9. Statistics

`scripts/stats_v2.py`: Wilson 95% intervals for rates, two-sided Fisher exact test for agent against human, exact McNemar test on the matched pairs. For per-function shares, a 2,000-sample bootstrap that resamples PRs (test functions in one PR are not independent), seed 20270101.

## 10. Corrections during the study

- **src-layout import path.** For a src layout with `src/__init__.py`, the first version of `run_pr.py` put the repo root on `PYTHONPATH` instead of `src`, so the package was imported from the head copy in site-packages in both runs. The Action, which sets its own path, disagreed with the checker on HKUDS/OpenHarness#27 and #33. I fixed the path and reran all 7 affected repos (`scripts/rerun_src_layout.json`) from scratch. In the rerun both OpenHarness PRs are discriminating (`6 failed, 7 passed` and `9 failed, 14 passed` on old code), and the checker and the Action agree. Only the rerun is reported.
- **Renamed repos.** Found during aggregation (same PR numbers and head SHAs under two names). Dropped the old names.
- **All-skipped PRs.** Found while reading the non-discriminating PRs. Added the rule in section 8.
- **Out-of-memory kill.** One test process (7 GB resident) was killed by the kernel during stage 2, at the moment music21#2183 (human) ended with a timeout. It is counted as "could not run", and the batch went on to the next human candidate for that agent PR.

## 11. Rerun

See `scripts/README.md`.
