"""Build real, disposable example histories. Never edit an existing project."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RECORD = Path(".quality-loop/expectations.json")
SOURCE = (HERE / "undo/outbox.py").read_text()
LEAK = SOURCE.replace("if key in self.cancelled:", 'if key in self.cancelled and channel == "chat":')
OLD = SOURCE.replace("if self.now < self.deadlines[key]:", "if False:")


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="Example", GIT_AUTHOR_EMAIL="example@example.invalid",
               GIT_COMMITTER_NAME="Example", GIT_COMMITTER_EMAIL="example@example.invalid",
               GIT_AUTHOR_DATE="2026-01-01T00:00:00Z", GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")
    return subprocess.check_output(["git", *args], cwd=repo, env=env, text=True).strip()


def fixture(path, name):
    shutil.copytree(HERE / name, path, ignore=shutil.ignore_patterns("__pycache__"))
    git(path, "init", "-q")
    return path


def commit(path, name, program=None):
    if program is not None:
        (path / "outbox.py").write_text(program)
    git(path, "add", "--", ".")
    git(path, "commit", "-qm", name)
    git(path, "tag", name)
    return git(path, "rev-parse", "HEAD")


def save(repo, data):
    (repo / RECORD).write_text(json.dumps(data, indent=2) + "\n")


def linked(path):
    repo = fixture(path, "queue")
    (repo / "push_delay.py").write_text("PUSH_MS = 12000\n")
    original = SOURCE.replace("PUSH_MS = 10_000", "from push_delay import PUSH_MS")
    commit(repo, "shared", original.replace("UNDO_MS = 10_000", "UNDO_MS = 1_000"))
    (repo / "push_delay.py").write_text("PUSH_MS = 2000\n")
    commit(repo, "fast")
    git(repo, "switch", "-qc", "longer", "shared")
    commit(repo, "long", original)
    git(repo, "merge", "--no-ff", "--no-edit", "-q", "fast")
    git(repo, "tag", "combined")
    (repo / "push_delay.py").write_text("PUSH_MS = 10000\n")
    commit(repo, "resolved")
    return repo


def undo(path):
    repo = fixture(path, "undo")
    commit(repo, "start", OLD)
    commit(repo, "leak", LEAK)
    commit(repo, "fixed", SOURCE)
    return repo


def install(repo, host):
    subprocess.run([sys.executable, str(ROOT / "scripts/install.py"), "--target", str(repo),
                    "--host", host], check=True, stdout=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="New directory to keep both Git histories and JSON reports")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        root = args.out.resolve() if args.out else Path(temp) / "demo"
        root.mkdir()
        for name, create, base, revisions in (
            ("undo", undo, "start", ["leak", "fixed"]),
            ("queue", linked, "shared", ["fast", "long", "combined", "resolved"]),
        ):
            repo = create(root / name)
            install(repo, "codex")
            command = [sys.executable, "scripts/quality_loop.py", "compare", "--base", base]
            for revision in revisions:
                print(f"{revision} = {git(repo, 'rev-parse', '--short=9', revision)}", flush=True)
                command.extend(["--candidate", revision])
            if args.out:
                command.extend(["--output", str(root / (name + ".json"))])
            subprocess.run(command, cwd=repo, check=True)


if __name__ == "__main__":
    main()
