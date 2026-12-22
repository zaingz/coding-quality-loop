#!/usr/bin/env bash
# Build a Git repo whose package imports a version module made at build time
# (like setuptools-scm). vpkg/_version.py is ignored by Git, so a plain
# checkout of an old commit cannot import vpkg.
#   commit "start": double() has a bug
#   commit "fix":   fixes double() and adds a test that fails on "start"
# Usage: make_version_fixture.sh <empty-dir>
set -euo pipefail
dir="$1"
mkdir -p "$dir/vpkg" "$dir/tests"
cd "$dir"
git init -q -b main
git config user.name fixture
git config user.email fixture@example.invalid
echo "vpkg/_version.py" > .gitignore
cat > pyproject.toml <<'TOML'
[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"
TOML
cat > setup.py <<'PY'
from pathlib import Path

from setuptools import setup

Path(__file__).parent.joinpath("vpkg", "_version.py").write_text('__version__ = "1.0"\n')
setup(name="vpkg", version="1.0", packages=["vpkg"])
PY
cat > vpkg/__init__.py <<'PY'
from ._version import __version__


def double(x):
    return x * 3
PY
cat > tests/test_vpkg.py <<'PY'
from vpkg import __version__


def test_version():
    assert __version__
PY
git add -A && git commit -qm start && git tag start
sed -i.bak 's/x \* 3/x * 2/' vpkg/__init__.py && rm vpkg/__init__.py.bak
cat >> tests/test_vpkg.py <<'PY'


def test_double():
    from vpkg import double

    assert double(4) == 8
PY
git commit -qam fix && git tag fix
