# Study scripts

These are the scripts that produced `results.csv` and `per_test.csv`, with the sandbox paths turned into settings. Each repo is cloned and given its own venv under `WORK_DIR` (default `/tmp`). Raw logs go to `logs/` next to this folder.

| Setting | Default | Meaning |
|---|---|---|
| `STUDY_DIR` | the parent of this folder | where `logs/`, `results.csv` and `per_test.csv` are written |
| `WORK_DIR` | `/tmp` | where repos are cloned (`repos/`) and venvs are made (`venvs/`) |
| `CQL_DIR` | `$WORK_DIR/cql` | a checkout of this repo, used for `skills/test-integrity-gate/scripts/test_integrity.py` |
| `CAND_CACHE` | `candidates_checked.json` | PR metadata (head, merge commit, changed files, agent signal) |

The order to run them in:

1. `search.py` and `search2.py`: GitHub issue search. This writes `search_raw.json` and `search_targeted.json` in the current directory.
2. `candidates.py <url list>`: PR metadata and the file and agent-signal filter. The committed `candidates_checked.json` is that output, with PR bodies and author logins removed.
3. `batch.py selected.txt`: runs `run_pr.py` for each PR, three repos at a time. Add `--force` to rerun PRs that already have logs. Each repo's clone and venv are deleted when its PRs are done.
4. `aggregate.py`: reads `logs/` and writes `results.csv` and `per_test.csv`.

`run_pr.py` needs `git`, `uv` and `python3`, and uses Python 3.12 venvs. Per-repo install fixes are in `repo_cfg.json`. `backfill.py` was a one-off helper. During the first pass it saved the test diffs before the clones were deleted to free disk space.

The `command` strings in `results.csv` contain the sandbox paths from the original run (`/tmp/venvs/...`, `/tmp/repos/...` and `/home/user/workspace/study/logs/...`). They show exactly what ran, and the paths are not needed to rerun anything.

Note: after the 21 December run, the hard-coded paths in these scripts were replaced with environment variables. The scripts compile, but the full pipeline has not been run again since that change. `repro/repro_starlette_3628.sh` was rerun on 21 December and gave the result reported in `finding.md`.

Update, 22 December 2026: the full pipeline was rerun from these scripts, with two fixes (changed test config copied to the old code, absolute `PYTHONPATH` for each tree). The fixed copies and the rerun output are in `docs/studies/2027-01-agent-pr-tests-v2/v1_rerun/`. The `rerun_*` columns in `results.csv` come from that run.
