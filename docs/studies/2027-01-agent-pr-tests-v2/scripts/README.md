# Scripts

Python 3.12, `git`, `uv` and an authenticated `gh` (read-only API use). Run from this `scripts/` folder unless noted. All GitHub access is reads.

## Environment variables

| Variable | Used by | Meaning |
|---|---|---|
| `STUDY_DIR` | batch, run_pr, aggregate, stats | study folder (default: the parent of `scripts/`) |
| `WORK_DIR` | batch, run_pr | where clones and venvs go (default `/tmp`); each repo's are deleted when it is done |
| `CQL_DIR` | run_pr, select | a coding-quality-loop checkout; the checker and the Action script are taken from it unmodified |
| `CAND_CACHE` | batch, run_pr, aggregate | PR metadata (default `scripts/candidates_run.json`, the 617 PRs that were run) |
| `CHECKER_RUNS` | run_pr | how many times to run the checker per PR; v2 used 1 |
| `JOBS` | batch | repos in parallel (default 3; I used 2 to 3, the machine has 4 cores and 7 GB) |
| `ONLY_REPOS` | batch | JSON file listing repos to (re)run, used for the src-layout rerun (`rerun_src_layout.json`) |
| `N_CLAUDE`, `N_CLAUDE_EXTRA` | sample | Claude Code repos in stage 1 (120) and stage 2 (90) |
| `PER_AGENT` | select | newest eligible agent PRs kept per repo and agent (3) |
| `MAXPAGES` | list_prs | pages of 40 PRs per repo with an agent signal (5) |

## Order

1. `python3 repos_universe.py <v1 batch.py>` writes `repo_universe.json`. Non-archived, non-fork names are in `universe.txt`.
2. `python3 list_prs.py universe.txt` writes `prs/<owner>__<repo>.json` (501 MB, not committed; GitHub data can change after 15 December 2026, so a fresh listing may differ a little).
3. `CQL_DIR=... python3 select_v2.py` writes `selected_v2.json` and `candidates_v2.json` (18 MB, not committed) and prints `select_v2.out.txt`.
4. `python3 repo_precheck.py` writes `repo_precheck.json`.
5. `python3 sample_v2.py` (stage 1), then `N_CLAUDE_EXTRA=90 python3 sample_v2.py` (stage 2: the same stage 1 picks plus 90 more Claude Code repos) write `run_v2.json` and `sample_stats.json`. The committed `run_v2.json` keeps, in each human pool, only the human PRs that were run, so that it matches `candidates_run.json`.
6. `STUDY_DIR=$PWD/.. WORK_DIR=/tmp/w2 CQL_DIR=/path/to/coding-quality-loop CHECKER_RUNS=1 python3 batch_v2.py` runs every agent PR and the human matches through `run_pr.py`, writing `logs/<owner>__<repo>__<n>/` and `logs/<owner>__<repo>__pairs.json`. A PR with a `summary.json` is not rerun unless `--force` is given.
7. `python3 aggregate_v2.py` writes `results.csv`, `per_test.csv`, `per_function.csv` and `summary.json`.
8. `python3 stats_v2.py` writes `stats.json`.
9. `python3 compare_v1.py <v1 results.csv> <v1 rerun folder>` compares v1 with the v1 rerun and writes `v1_rerun_comparison.csv`. It needs the rerun's logs, which are not committed; the output is in `../v1_rerun/`.

Helpers called by `run_pr.py`: `carry_config.py` (pytest config and conftest changes into the old tree), `isocheck.py` (where each changed module was imported from), `runtime_change.py` (whether runtime code changed, by AST). `repo_cfg.json` holds per-repo install and path fixes.

## Rerunning only the aggregation

The full logs are 65 MB. `../logs_aggregation.tar.xz` (2.6 MB) holds the files the aggregation reads. From the study folder:

```
mkdir /tmp/agg && cp -r scripts /tmp/agg && tar -xJf logs_aggregation.tar.xz -C /tmp/agg
cd /tmp/agg && STUDY_DIR=$PWD python3 scripts/aggregate_v2.py >/dev/null && STUDY_DIR=$PWD python3 scripts/stats_v2.py >/dev/null
for f in results.csv per_test.csv per_function.csv summary.json stats.json; do cmp $f <study folder>/$f && echo same $f; done
```

On my machine this prints `same` for all five files.
