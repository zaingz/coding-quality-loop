#!/usr/bin/env bash
# Reproduce: starlette PR #3628's test file passes on the pre-change code,
# but fails there once the PR's pyproject.toml (stricter filterwarnings) is applied too.
# Needs: git, uv, python3. Run from any empty directory.
set -euo pipefail
BASE=7cb2f09c1858ea1400afbd355a900ce14d720533   # merge base
HEAD=1a7a23ffe4aaf7c0ccac10e9ea7c67785ff95810   # PR head
git clone -q --filter=blob:none https://github.com/Kludex/starlette starlette && cd starlette
git fetch -q origin pull/3628/head && git checkout -q --detach "$HEAD"
# install the repo's locked dev dependencies, then a NON-editable copy of the package
# (an editable install can leak head-only modules into the old-code run)
UV_PROJECT_ENVIRONMENT=.venv uv sync -q --frozen --all-groups -p 3.12
VIRTUAL_ENV=.venv uv pip install -q --no-deps --reinstall .
# 1) old code + PR's test file
git worktree add -q --detach ../old "$BASE"
cp tests/middleware/test_base.py ../old/tests/middleware/test_base.py
(cd ../old && PYTHONPATH=. ../starlette/.venv/bin/python -m pytest -q -p no:cacheprovider tests/middleware/test_base.py | tail -1)
# 2) PR head
PYTHONPATH=. .venv/bin/python -m pytest -q -p no:cacheprovider tests/middleware/test_base.py | tail -1
# 3) old code + PR's test file + PR's pyproject.toml (removes the ResourceWarning ignore)
cp pyproject.toml ../old/pyproject.toml
(cd ../old && PYTHONPATH=. ../starlette/.venv/bin/python -m pytest -q -p no:cacheprovider tests/middleware/test_base.py | tail -1) || true
# Optional: the same check through CQL's gate (prints JSON; status "fail" = tests did not fail on old code)
# python3 /path/to/coding-quality-loop/skills/test-integrity-gate/scripts/test_integrity.py --base $BASE \
#   --command "PYTHONPATH=. $PWD/.venv/bin/python -m pytest -q -p no:cacheprovider tests/middleware/test_base.py"
