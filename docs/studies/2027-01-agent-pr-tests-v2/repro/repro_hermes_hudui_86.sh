#!/usr/bin/env bash
# Reproduce: hermes-hudui PR #86 (Devin). The PR's new test passes on the pre-change code
# as well as at the PR head. The PR rewrites how the top 10 sessions are picked (heapq) for speed.
# Needs: git, uv, python3. Run from an empty directory. Set CQL to a checkout of coding-quality-loop
# to also run the check through CQL's gate.
set -euo pipefail
BASE=237d1745c9e444e4f0690cecd889776e2375a078   # merge base
HEAD=fd94d5abf7948f243d2926ba26c6f897525ca457   # PR head
T=tests/test_token_costs.py
git clone -q --filter=blob:none https://github.com/joeynyc/hermes-hudui hermes-hudui && cd hermes-hudui
git fetch -q origin pull/86/head && git checkout -q --detach "$HEAD"
uv venv -q -p 3.12 .venv
VIRTUAL_ENV=.venv uv pip install -q "pytest<9" .
PY=$PWD/.venv/bin/python
# 1) old code + the PR's test file
git worktree add -q --detach ../old "$BASE"
cp "$T" "../old/$T"
(cd ../old && PYTHONPATH=$PWD $PY -m pytest -q -p no:cacheprovider "$T" | tail -1) || true
# 2) PR head
PYTHONPATH=$PWD $PY -m pytest -q -p no:cacheprovider "$T" | tail -1
# 3) the same check through CQL's gate (JSON; "status": "fail" here means the tests did not fail on old code)
if [ -n "${CQL:-}" ]; then
  python3 "$CQL/skills/test-integrity-gate/scripts/test_integrity.py" --base "$BASE" \
    --command "PYTHONPATH=\$PWD $PY -m pytest -q -p no:cacheprovider $T" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["status"], "old:", r["old_code_with_proposed_tests"]["state"], "head:", r["current_code"]["state"], r["reason"])'
fi
