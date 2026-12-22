#!/usr/bin/env bash
# Build a tiny Git repo for checking the test-integrity action.
#   commit "start":    add() has a bug (subtracts)
#   commit "fix":      fixes add() and adds a test that fails on "start"
#   commit "refactor": rewrites add() and adds a test that also passes on "fix"
#   commit "quiet":    stops a warning and turns warnings into errors in
#                      pyproject.toml. The changed test fails on "refactor"
#                      only when the PR's pytest settings come along.
#   commit "skipped":  adds mul() and a test that imports it but is skipped.
#                      The old code fails to import it, but a skipped test
#                      proves nothing, so the verdict must be "no verdict".
# Usage: make_fixture.sh <empty-dir>
set -euo pipefail
dir="$1"
mkdir -p "$dir"
cd "$dir"
git init -q -b main
git config user.name fixture
git config user.email fixture@example.invalid
mkdir -p tests
cat > calc.py <<'PY'
def add(a, b):
    return a - b
PY
cat > tests/test_calc.py <<'PY'
from calc import add


def test_add_zero():
    assert add(0, 0) == 0
PY
git add -A && git commit -q -m start && git tag start

cat > calc.py <<'PY'
def add(a, b):
    return a + b
PY
cat >> tests/test_calc.py <<'PY'


def test_add_positive():
    assert add(2, 3) == 5
PY
git commit -qam fix && git tag fix

cat > calc.py <<'PY'
import warnings


def add(a, b):
    warnings.warn("add() is slow", DeprecationWarning)
    return sum((a, b))
PY
cat >> tests/test_calc.py <<'PY'


def test_add_negative():
    assert add(-2, -3) == -5
PY
git commit -qam refactor && git tag refactor

cat > calc.py <<'PY'
def add(a, b):
    return sum((a, b))
PY
cat > pyproject.toml <<'TOML'
[tool.pytest.ini_options]
filterwarnings = ["error"]
TOML
sed -i.bak 's/assert add(0, 0) == 0/assert add(0, 0) == 0  # and no warning/' tests/test_calc.py
rm tests/test_calc.py.bak
git add -A && git commit -qm quiet && git tag quiet

cat >> calc.py <<'PY'


def mul(a, b):
    return a * b
PY
cat > tests/test_mul.py <<'PY'
import pytest

from calc import mul

pytestmark = pytest.mark.skip  # skip the whole module, as hardware tests do


def test_mul():
    assert mul(2, 3) == 6
PY
git add -A && git commit -qm skipped && git tag skipped
