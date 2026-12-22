#!/usr/bin/env bash
# Reproduce: PyMySQL PR #1237 (Copilot coding agent). The PR's changed test file fails on the
# pre-change code and passes at the PR head.
# Needs: git, uv, python3. Run from an empty directory. Set CQL to a checkout of coding-quality-loop
# to also run the check through CQL's gate.
set -euo pipefail
BASE=097fad68b6b4b911c7949a9407678d2b4fbb4adf   # merge base
HEAD=5331d4b9e8e80fb3b345b685a3c0d4362bdd69fa   # PR head
T=pymysql/tests/test_converters.py
git clone -q --filter=blob:none https://github.com/PyMySQL/PyMySQL pymysql && cd pymysql
git fetch -q origin pull/1237/head && git checkout -q --detach "$HEAD"
uv venv -q -p 3.12 .venv
VIRTUAL_ENV=.venv uv pip install -q "pytest<9" .
PY=$PWD/.venv/bin/python
# 1) old code + the PR's test file
git worktree add -q --detach ../old "$BASE"
cp "$T" "../old/$T"
(cd ../old && PYTHONPATH=$PWD $PY -m pytest -q -p no:cacheprovider "$T" | tail -1) || true
# 2) PR head
PYTHONPATH=$PWD $PY -m pytest -q -p no:cacheprovider "$T" | tail -1
# 3) the same check through CQL's gate (JSON; "status": "pass" means the tests fail on old code and pass at head)
if [ -n "${CQL:-}" ]; then
  python3 "$CQL/skills/test-integrity-gate/scripts/test_integrity.py" --base "$BASE" \
    --command "PYTHONPATH=\$PWD $PY -m pytest -q -p no:cacheprovider $T" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["status"], "old:", r["old_code_with_proposed_tests"]["state"], "head:", r["current_code"]["state"], r["reason"])'
fi
