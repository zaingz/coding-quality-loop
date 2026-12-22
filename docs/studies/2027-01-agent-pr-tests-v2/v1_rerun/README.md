# v1 rerun, 22 December 2026

The v1 pipeline (`docs/studies/2026-12-agent-pr-tests/`) run again end to end on the same 77 PRs, with two fixes:

1. Changed test config is copied to the old code before the old-code run (`scripts/carry_config.py`): the pytest sections of `pyproject.toml`, `setup.cfg` and `tox.ini`, plus `pytest.ini` and any `conftest.py` the PR changed.
2. Each tree runs with an absolute `PYTHONPATH` (`$PWD/...`), so tests that change directory or start subprocesses still import the tree under test.

It also records, for each PR, whether the non-test Python change touches runtime code (`scripts/runtime_change.py`: AST compare with docstrings removed; annotation-only changes are reported separately), and runs CQL's GitHub Action script as a second check.

## Result

| | First run (published) | Rerun |
|---|---|---|
| Ran cleanly | 48 | 49 |
| Non-discriminating | 4 | 4 (same 4 PRs) |
| New test functions passing on old code | 19 of 195 | 18 of 195 on the same PRs, 18 of 197 with browser-use#6623 |

What moved:

- browser-use#6623: "fails on both" to discriminating. Its 2 new tests pass at the head (`214 passed, 9 skipped`) and fail on the old code (`2 failed, 212 passed, 9 skipped`).
- pytest-mock#642 `TestAssertWrappers::test_no_introspection_without_assert_rewrite`: passed on old code in the first run, fails there now. The file gives `10 failed, 159 passed, 1 skipped` on old code. The test uses pytester, which changes directory; with the relative `PYTHONPATH=src` of the first run, the import fell back to the head copy installed in site-packages.
- ibis#12147 and #12164: "could not run" (timed out) to "fails on both" (they finish and fail at the head).

Every PR that reached the test stage (68) got the same verdict in both checker runs. The 3 litellm PRs still could not be installed. In the rerun, litellm#60022's install hit a full disk in my sandbox; the first-run reason (a build failure) stands, and #59901 and #60112 failed to build again.

## Files

- `v1_rerun_comparison.csv`: per PR, published verdict, rerun verdict, run 1 vs run 2, the Action's overall result, the runtime-change class and the config files carried.
- `results.csv`, `per_test.csv`: the rerun's output, same columns as v1.
- `scripts/`: the changed v1 scripts (`run_pr.py`, `batch.py`) and the new helpers. Use them in place of the files of the same name in the v1 `scripts/` folder.

Rerun (from a copy of the v1 `scripts/` folder with these files dropped in):

```bash
export STUDY_DIR=$PWD WORK_DIR=/tmp/w1 CQL_DIR=/path/to/coding-quality-loop PIP_NO_CACHE_DIR=1
python3 scripts/batch.py scripts/selected.txt
python3 scripts/aggregate_v1.py
python3 ../2027-01-agent-pr-tests-v2/scripts/compare_v1.py ../2026-12-agent-pr-tests/results.csv $STUDY_DIR
```
