#!/usr/bin/env python3
"""Run a pull request's changed tests against the pre-change code.

Python and pytest only. The script copies the PR's test-file changes onto
the base commit, runs the changed test files there and at the PR head, and
reports each changed test:

- fails on base: the test can tell the old code from the new code.
- passes on base: the test does not prove the change.

Standard library only. Exit code is 0 unless --fail-on-non-discriminating
is set and at least one changed test passes on base.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path

# Resolve relative to the Action, never the pull request's working tree.
_OUTPUT = Path(__file__).resolve().parents[3] / "skills/test-integrity-gate/scripts/command_output.py"
capture = runpy.run_path(str(_OUTPUT))["capture"]

TEST_TOKENS = {"test", "tests", "spec", "specs", "testdata"}


def is_test_path(path: str) -> bool:
    # Same rule as skills/test-integrity-gate/scripts/test_integrity.py.
    parts = path.replace("\\", "/").lower().split("/")
    return any(
        {t for t in re.split(r"[._-]+", part) if t}.intersection(TEST_TOKENS)
        for part in parts
    )


CONFIG_SECTIONS = {
    # file name -> section header prefixes that hold pytest settings
    "pyproject.toml": ("[tool.pytest",),
    "setup.cfg": ("[tool:pytest]",),
    "tox.ini": ("[pytest]",),
}
WHOLE_CONFIG_FILES = {"pytest.ini", ".pytest.ini", "conftest.py"}


def is_config_path(path: str) -> bool:
    name = Path(path).name
    return name in WHOLE_CONFIG_FILES or name in CONFIG_SECTIONS


def pytest_sections(text: str, prefixes: tuple[str, ...]) -> tuple[str, str]:
    """Split a TOML/INI file into (pytest sections, everything else)."""
    keep, rest, inside = [], [], False
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("[") and not stripped.startswith("[["):
            inside = stripped.startswith(prefixes)
        (keep if inside else rest).append(line)
    return "".join(keep), "".join(rest)


def carry_config(name: str, base_text: str | None, head_text: str | None) -> str | None:
    """Base file with the head's pytest settings. None means delete the file."""
    if name in WHOLE_CONFIG_FILES:
        return head_text
    prefixes = CONFIG_SECTIONS[name]
    head_cfg = pytest_sections(head_text or "", prefixes)[0]
    base_rest = pytest_sections(base_text or "", prefixes)[1]
    if not base_text and not head_cfg:
        return None
    if base_rest and not base_rest.endswith("\n"):
        base_rest += "\n"
    return base_rest + ("\n" if base_rest.strip() and head_cfg else "") + head_cfg


def is_test_module(path: str) -> bool:
    name = Path(path).name
    return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))


def git(repo: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=repo, text=True, errors="replace",
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def resolve(repo: Path, ref: str) -> str:
    for candidate in (ref, f"origin/{ref}"):
        out = git(repo, "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}", check=False)
        if out.strip():
            return out.strip()
    # Shallow checkouts often lack the base. Fetch just that commit.
    git(repo, "fetch", "--no-tags", "--depth=1", "origin", ref)
    return git(repo, "rev-parse", "--verify", "FETCH_HEAD^{commit}").strip()


def changed_files(repo: Path, base: str, head: str) -> list[tuple[str, str]]:
    out = git(repo, "diff", "--name-status", "--no-renames", base, head)
    rows = []
    for line in out.splitlines():
        status, _, path = line.partition("\t")
        if path:
            rows.append((status[:1], path))
    return rows


def touched_lines(repo: Path, base: str, head: str, path: str) -> set[int]:
    out = git(repo, "diff", "-U0", "--no-renames", base, head, "--", path)
    lines: set[int] = set()
    for match in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", out, re.M):
        start, count = int(match.group(1)), int(match.group(2) or "1")
        if count == 0:
            lines.update({start, start + 1})  # pure deletion after line `start`
        else:
            lines.update(range(start, start + count))
    return lines


def test_ranges(source: str) -> list[tuple[str, int, int]]:
    """(qualified name, first line, last line) for test functions and methods."""
    tree = ast.parse(source)
    found = []

    def span(node: ast.AST) -> tuple[int, int]:
        first = min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))])
        return first, node.end_lineno or node.lineno

    def is_testcase(node: ast.ClassDef) -> bool:
        # pytest collects unittest.TestCase subclasses whatever their name,
        # e.g. `class SequenceViewTests(TestCase)` in more-itertools.
        for base in node.bases:
            name = base.attr if isinstance(base, ast.Attribute) else getattr(base, "id", "")
            if name.endswith("TestCase"):
                return True
        return False

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            found.append((node.name, *span(node)))
        elif isinstance(node, ast.ClassDef) and (node.name.startswith("Test") or is_testcase(node)):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test"):
                    found.append((f"{node.name}.{item.name}", *span(item)))
    return found


def module_names(paths: list[str], tree: Path) -> list[str]:
    names = []
    for path in paths:
        if not path.endswith(".py") or not (tree / path).is_file():
            continue
        rel = path[4:] if path.startswith("src/") else path
        name = rel[:-3].replace("/", ".")
        name = name[: -len(".__init__")] if name.endswith(".__init__") else name
        if name and all(p.isidentifier() for p in name.split(".")) and name not in names:
            names.append(name)
    return names


ISOLATION_PROBE = r"""
import importlib, json, os, sys
root = os.path.realpath(sys.argv[1]) + os.sep
out = {}
for name in sys.argv[2:]:
    try:
        f = getattr(importlib.import_module(name), "__file__", None) or ""
        out[name] = "inside" if os.path.realpath(f).startswith(root) else "outside: " + f
    except Exception as exc:
        out[name] = "import failed: " + type(exc).__name__
print(json.dumps(out))
"""


def tree_env(tree: Path) -> dict[str, str]:
    env = dict(os.environ)
    paths = [str(tree / "src")] if (tree / "src").is_dir() else []
    paths.append(str(tree))
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(paths)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


MISSING_MODULE = re.compile(r"No module named '([\w.]+)'")

INSTALLED_PROBE = r"""
import importlib.util, sys
try:
    spec = importlib.util.find_spec(sys.argv[1])
    print(spec.origin if spec and spec.origin else "")
except Exception:
    print("")
"""


def package_dir(tree: Path, package: str) -> Path | None:
    rel = Path(*package.split("."))
    for root in (tree / "src", tree):
        if (root / rel).is_dir():
            return root / rel
    return None


def copy_generated_modules(repo: Path, trees: dict[str, Path], missing: list[str],
                           python: str, neutral: Path) -> list[dict[str, str]]:
    """Fill in build-generated Python modules (like pkg/_version.py) that
    neither tree has. Source: the installed package, else the checkout's
    untracked copy. Only plain .py files inside a package that exists in
    the tree are copied."""
    copied = []
    for name in missing:
        package, _, leaf = name.rpartition(".")
        if not package or not leaf.isidentifier():
            continue
        targets = {side: package_dir(tree, package) for side, tree in trees.items()}
        if not all(targets.values()) or any((d / f"{leaf}.py").exists() or (d / leaf).is_dir() for d in targets.values()):
            continue
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        origin = subprocess.run([python, "-c", INSTALLED_PROBE, name], cwd=neutral, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False).stdout.strip()
        source = Path(origin) if origin.endswith(".py") and Path(origin).is_file() else None
        where = "installed package"
        if source is None:
            local = package_dir(repo, package)
            if local and (local / f"{leaf}.py").is_file():
                source, where = local / f"{leaf}.py", "untracked file in the checkout"
        if source is None:
            continue
        for side, target in targets.items():
            shutil.copy2(source, target / f"{leaf}.py")
        rel = (targets["head"] / f"{leaf}.py").relative_to(trees["head"])
        copied.append({"module": name, "path": str(rel), "from": where})
    return copied


def _read_output(stream):
    # A missing import can be far outside the final report tail.
    last_line, tail, missing = "", "", {}
    for line in stream:
        for name in MISSING_MODULE.findall(line):
            missing[name] = None
        if summary := line.rstrip("\n").strip("= "):
            last_line = summary
        tail += line
        if len(tail) > 8192:
            tail = tail[-4000:]
    return last_line, tail[-4000:], list(missing)


def run_tests(command: str, tree: Path, files: list[str], xml: Path, timeout: int) -> dict:
    xml.unlink(missing_ok=True)
    full = f"{command} -p no:cacheprovider --junitxml={shlex.quote(str(xml))} " + " ".join(
        shlex.quote(f) for f in files
    )
    code, output, _ = capture(full, tree, timeout, _read_output, env=tree_env(tree), merge=True)
    last_line, tail, missing = output or ("", "", [])
    return {
        "missing_modules": missing,
        "command": full,
        "exit_code": code,
        "last_line": last_line,
        "output_tail": tail,
        "cases": parse_junit(xml),
    }


def parse_junit(xml: Path) -> dict[str, str]:
    """junit key -> pass | fail | error | skipped. Key: classname.name."""
    cases: dict[str, str] = {}
    if not xml.exists():
        return cases
    for case in ET.parse(xml).getroot().iter("testcase"):
        key = f"{case.get('classname', '')}.{case.get('name', '')}".strip(".")
        state = "pass"
        for child in case:
            if child.tag in ("failure", "error"):
                state = "fail" if child.tag == "failure" else "error"
                break
            if child.tag == "skipped":
                state = "skipped"
        cases[key] = state
    return cases


def junit_prefix(path: str) -> str:
    return path[:-3].replace("/", ".")


def matches(key: str, file_prefix: str, qualname: str | None) -> bool:
    bare = key.split("[", 1)[0]
    target = f"{file_prefix}.{qualname}" if qualname else file_prefix
    # pytest's classname is relative to its rootdir, which can sit below the repo root.
    suffixes = [target]
    parts = target.split(".")
    suffixes += [".".join(parts[i:]) for i in range(1, len(parts) - (1 if qualname else 0))]
    if qualname:
        return any(bare == s or bare.endswith("." + s) for s in suffixes) or bare == qualname
    return any(bare.startswith(s + ".") or bare == s for s in suffixes)


def target_cases(targets: list[tuple[str, str | None]],
                 cases: dict[str, str]) -> Iterator[tuple[str, str, list[str]]]:
    """Group matching JUnit keys in changed-target order, then test-run order."""
    # Class and module prefixes vary with pytest's rootdir. Only the final
    # name before any [parameters] must agree. Keep matches() authoritative.
    by_name = {name.rpartition(".")[2]: [] for _, name in targets if name}
    if by_name:
        for key in cases:
            name = key.partition("[")[0].rpartition(".")[2]
            if name in by_name:
                by_name[name].append(key)

    for path, qualname in targets:
        prefix = junit_prefix(path)
        candidates = by_name[qualname.rpartition(".")[2]] if qualname else cases
        keys = [k for k in candidates if matches(k, prefix, qualname)]
        if not keys and qualname:
            keys = [f"{prefix}.{qualname}"]
        yield path, prefix, keys


def display_name(path: str, prefix: str, key: str) -> str:
    bare, bracket, params = key.partition("[")
    rest = bare.split(".")
    tail = [p for p in rest if p not in prefix.split(".")] if not bare.startswith(prefix + ".") else bare[len(prefix) + 1:].split(".")
    return f"{path}::{'::'.join(tail)}{bracket}{params}"


def classify(base: str | None, head: str | None) -> str:
    if head is None:
        return "not run at head"
    if head == "skipped" or base == "skipped":
        return "skipped"
    if head in ("fail", "error"):
        return "fails at head"
    if base is None:
        return "did not load on base"
    if base in ("fail", "error"):
        return "fails on base"
    return "passes on base"


LABELS = {
    "fails on base": "Fails on the old code. Good: this test shows the change matters.",
    "did not load on base": "Did not load on the old code (often a new import). Counts as failing, but check the reason.",
    "passes on base": "Passes on the old code. It does not prove the change.",
    "fails at head": "Fails on the PR itself. No verdict.",
    "skipped": "Skipped or xfail. No verdict.",
    "not run at head": "Not found in the head run. No verdict.",
}


def build_report(args: argparse.Namespace) -> dict:
    repo = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").strip()).resolve()
    base = resolve(repo, args.base)
    head = resolve(repo, args.head)
    if base == head:
        raise RuntimeError("base and head are the same commit")
    changed = changed_files(repo, base, head)
    test_changes = [(s, p) for s, p in changed if is_test_path(p)]
    config_changes = [p for s, p in changed if not is_test_path(p) and is_config_path(p)]
    source_changes = [p for s, p in changed if not is_test_path(p) and s != "D"]
    run_files = [p for s, p in test_changes if s != "D" and is_test_module(p)]
    report = {
        "scope": "python_pytest_only",
        "base": base,
        "head": head,
        "test_files_copied_onto_base": [p for _, p in test_changes],
        "test_files_run": run_files,
        "pytest_config_copied_onto_base": [],
        "source_files_changed": source_changes,
        "tests": [],
        "notes": [],
    }
    if not run_files:
        report["notes"].append("No changed pytest files (test_*.py or *_test.py) in this PR.")
        return report

    targets: list[tuple[str, str | None]] = []
    for path in run_files:
        source = git(repo, "show", f"{head}:{path}")
        try:
            ranges = test_ranges(source)
        except SyntaxError:
            ranges = []
        lines = touched_lines(repo, base, head, path)
        hit = [name for name, lo, hi in ranges if lines.intersection(range(lo, hi + 1))]
        if hit:
            targets += [(path, name) for name in hit]
        else:
            # Only fixtures or helpers changed. Every test in the file may be affected.
            targets.append((path, None))
            report["notes"].append(f"{path}: no test function changed directly, so all its tests are reported.")

    work = Path(tempfile.mkdtemp(prefix="cql-test-integrity-"))
    trees = {"base": work / "base", "head": work / "head"}
    try:
        git(repo, "worktree", "add", "--detach", "--quiet", str(trees["base"]), base)
        git(repo, "worktree", "add", "--detach", "--quiet", str(trees["head"]), head)
        for status, rel in test_changes:
            dest = trees["base"] / rel
            if status == "D":
                dest.unlink(missing_ok=True)
                continue
            blob = subprocess.run(["git", "show", f"{head}:{rel}"], cwd=repo, stdout=subprocess.PIPE, check=True).stdout
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(blob)
        for rel in config_changes:
            def read(rev: str) -> str | None:
                proc = subprocess.run(["git", "show", f"{rev}:{rel}"], cwd=repo, text=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
                return proc.stdout if proc.returncode == 0 else None
            base_text, head_text = read(base), read(head)
            name = Path(rel).name
            if name in CONFIG_SECTIONS and (
                pytest_sections(base_text or "", CONFIG_SECTIONS[name])[0]
                == pytest_sections(head_text or "", CONFIG_SECTIONS[name])[0]
            ):
                continue  # the PR changed other parts of the file, not the pytest settings
            merged = carry_config(Path(rel).name, base_text, head_text)
            if merged == base_text:
                continue
            dest = trees["base"] / rel
            if merged is None:
                dest.unlink(missing_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(merged)
            report["pytest_config_copied_onto_base"].append(rel)
        runs = {side: run_tests(args.command, tree, run_files, work / f"{side}.xml", args.timeout)
                for side, tree in trees.items()}
        missing = list(dict.fromkeys(runs["base"]["missing_modules"] + runs["head"]["missing_modules"]))
        copied = copy_generated_modules(repo, trees, missing, args.python, work) if missing else []
        report["generated_files_copied"] = copied
        if copied:
            runs = {side: run_tests(args.command, tree, run_files, work / f"{side}.xml", args.timeout)
                    for side, tree in trees.items()}
        # A module the PR adds is expected to be missing on the old code.
        added = {
            (p[4:] if p.startswith("src/") else p)[:-3].replace("/", ".").removesuffix(".__init__")
            for st, p in changed if st == "A" and p.endswith(".py")
        }
        report["missing_modules"] = {
            side: names for side, r in runs.items()
            # On the old code a missing module is often the bug the test exposes,
            # so only name modules that look like build-time version files there.
            if (names := [m for m in r["missing_modules"]
                          if side == "head" or (m not in added and "version" in m.rpartition(".")[2].lower())])
        }
        mods = module_names(source_changes, trees["head"])
        for side, tree in trees.items():
            if mods:
                probe = subprocess.run(
                    [args.python, "-c", ISOLATION_PROBE, str(tree), *mods], cwd=tree, env=tree_env(tree),
                    text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
                )
                try:
                    runs[side]["imports"] = json.loads(probe.stdout.strip().splitlines()[-1])
                except (ValueError, IndexError):
                    runs[side]["imports"] = {}
                outside = {m: v for m, v in runs[side]["imports"].items() if v.startswith("outside")}
                if outside:
                    report["notes"].append(
                        f"{side}: changed modules loaded from outside the {side} tree, so this run may not test the {side} code: "
                        + ", ".join(f"{m} ({v})" for m, v in outside.items())
                    )
    finally:
        for tree in trees.values():
            git(repo, "worktree", "remove", "--force", str(tree), check=False)
        shutil.rmtree(work, ignore_errors=True)

    report["runs"] = {side: {k: v for k, v in r.items() if k != "cases"} for side, r in runs.items()}
    seen = set()
    for path, prefix, keys in target_cases(targets, runs["head"]["cases"]):
        for key in keys:
            if key in seen:
                continue
            seen.add(key)
            base_state = runs["base"]["cases"].get(key)
            report["tests"].append({
                "test": display_name(path, prefix, key),
                "file": path,
                "base": base_state or "missing",
                "head": runs["head"]["cases"].get(key, "missing"),
                "verdict": classify(base_state, runs["head"]["cases"].get(key)),
            })
    # Failures on base outside the changed tests. Changed pytest settings or
    # fixtures can make any test in the file catch the old behavior.
    others = []
    for key, state in runs["base"]["cases"].items():
        if key in seen or state not in ("fail", "error") or runs["head"]["cases"].get(key) != "pass":
            continue
        path = next((p for p in run_files if matches(key, junit_prefix(p), None)), None)
        if path:
            others.append(display_name(path, junit_prefix(path), key))
    report["other_tests_failing_on_base"] = others
    base_code, head_code = runs["base"]["exit_code"], runs["head"]["exit_code"]
    head_missing = report["missing_modules"].get("head")
    if head_code != 0:
        report["overall"] = "no verdict"
        report["no_verdict_reason"] = (
            f"the PR's own run could not import {', '.join(f'`{m}`' for m in head_missing)}" if head_missing
            else "the test files do not pass on the PR itself"
        )
    elif not any(t["head"] == "pass" for t in report["tests"]):
        # Skipped or xfail at head proves nothing, whatever the old code did.
        report["overall"] = "no verdict"
        report["no_verdict_reason"] = "no changed test passed on the PR (they were skipped, xfailed or not found)"
    elif base_code == 0:
        report["overall"] = "passes on base"
    else:
        report["overall"] = "fails on base"
    return report


def counts(report: dict) -> dict[str, int]:
    out = {k: 0 for k in LABELS}
    for t in report["tests"]:
        out[t["verdict"]] += 1
    return out


def summary(report: dict) -> str:
    c = counts(report)
    good = c["fails on base"] + c["did not load on base"]
    weak = c["passes on base"]
    total = len(report["tests"])
    lines = ["## Do the PR's tests fail on the old code?", ""]
    if not report["test_files_run"]:
        lines += ["This PR changes no pytest files, so there is nothing to check.", ""]
    else:
        overall = report["overall"]
        base_line = report["runs"]["base"]["last_line"] or "no output"
        if overall == "fails on base":
            lines += [f"Overall: the PR's test files fail on the old code (`{base_line}`) and pass on the PR. Good.", ""]
        elif overall == "passes on base":
            lines += [f"Overall: the PR's test files also pass on the old code (`{base_line}`). They do not prove the change.", ""]
        else:
            lines += [f"Overall: no verdict, because {report.get('no_verdict_reason', 'the PR run did not pass')}.", ""]
        lines += [
            f"Checked {total} changed test{'s' if total != 1 else ''} from "
            f"{len(report['test_files_run'])} file{'s' if len(report['test_files_run']) != 1 else ''}.",
            "",
            f"- {good} fail on the old code. These tests show the change matters.",
            f"- {weak} pass on the old code. They do not prove the change.",
        ]
        other = total - good - weak
        if other:
            lines.append(f"- {other} gave no verdict (skipped, failing at head or not found).")
        lines.append("")
        others = report.get("other_tests_failing_on_base", [])
        if others:
            lines += [f"{len(others)} other test{'s' if len(others) != 1 else ''} in these files also fail on the old code: "
                      + ", ".join(f"`{t}`" for t in others[:10]) + (" and more." if len(others) > 10 else "."), ""]
        if total and weak == total and overall != "fails on base":
            lines += ["None of the changed tests would have caught the old behavior. Ask for a test that fails without the change.", ""]
        lines += ["| Test | Old code | PR | Meaning |", "| --- | --- | --- | --- |"]
        for t in report["tests"]:
            lines.append(f"| `{t['test']}` | {t['base']} | {t['head']} | {LABELS[t['verdict']]} |")
        lines.append("")
        for side, label in (("base", "Old code"), ("head", "PR")):
            run = report["runs"][side]
            lines.append(f"{label}: `{run['last_line'] or 'no output'}` (exit {run['exit_code']})")
            lines.append("")
    for item in report.get("generated_files_copied", []):
        lines += [f"Generated file: neither tree had `{item['path']}` (module `{item['module']}`), which is usually "
                  f"written at build time. Copied it from the {item['from']} into both trees and ran again.", ""]
    for side, names in report.get("missing_modules", {}).items():
        label = "old code" if side == "base" else "PR"
        lines += [f"Missing module on the {label}: {', '.join(f'`{m}`' for m in names)}. If it is a version file made at "
                  "build time, install the package in `install-command` (for example `pip install .`) so the action can copy it.", ""]
    if report.get("pytest_config_copied_onto_base"):
        lines += ["PR pytest settings used on the old code: " + ", ".join(f"`{p}`" for p in report["pytest_config_copied_onto_base"]) + ".", ""]
    for note in report["notes"]:
        lines += [f"Note: {note}", ""]
    lines += [
        "How this works: the PR's test files and pytest settings (conftest.py, pytest.ini, and the pytest sections of "
        "pyproject.toml, setup.cfg and tox.ini) are copied onto the base commit and run there, then run at the PR head. "
        f"Base `{report['base'][:12]}`, head `{report['head'][:12]}`.",
        "",
        "Limits: Python and pytest only. A test that fails on the old code for the wrong reason (a typo, a missing fixture) "
        "still counts as failing here, so read the failure. Each tree runs with its own source first on PYTHONPATH; "
        "generated .py modules missing from both trees are copied from the installed package, but compiled extensions are not.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True, help="Pre-change commit or ref")
    parser.add_argument("--head", default="HEAD", help="PR commit (default HEAD)")
    parser.add_argument("--command", default="python -m pytest", help="pytest command; files and --junitxml are appended")
    parser.add_argument("--python", default=sys.executable, help="Interpreter for the import check")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--json", help="Write the full report here")
    parser.add_argument("--summary", help="Append the plain-words summary here (e.g. $GITHUB_STEP_SUMMARY)")
    parser.add_argument("--fail-on-non-discriminating", action="store_true")
    args = parser.parse_args()

    try:
        report = build_report(args)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print(f"::error::test integrity check could not run: {exc}")
        return 2
    text = summary(report)
    print(text)
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n")
    if args.summary:
        with open(args.summary, "a") as fh:
            fh.write(text + "\n")
    c = counts(report)
    good = c["fails on base"] + c["did not load on base"]
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"discriminating={good}\nnon-discriminating={c['passes on base']}\n")
            fh.write(f"checked={len(report['tests'])}\n")
            fh.write(f"overall={report.get('overall', 'no verdict')}\n")
    if c["passes on base"]:
        msg = f"{c['passes on base']} changed test(s) pass on the pre-change code and do not prove the change."
        print(f"::{'error' if args.fail_on_non_discriminating else 'warning'}::{msg}")
        if args.fail_on_non_discriminating:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
