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


def undo(path, *, show_gap=False):
    repo = fixture(path, "undo")
    if show_gap:
        # Start with the same agreement and a blind spot in every receiver
        # probe. Ordinary delivery and the chat receiver are still tested.
        test = repo / "test_messages.py"
        complete = test.read_text()
        partial = complete.replace('self.receiver("push", 9_999, "push")',
                                   'self.assertTrue(journey(9_999)[0])')
        loop = "for channel, events in log.items():"
        gap = '\n                    if allow and channel == "push":\n                        continue'
        test.write_text(partial.replace(loop, loop + gap))
        commit(repo, "gap_base", OLD)
        commit(repo, "missed", LEAK)
        git(repo, "switch", "-qc", "with-receiver", "gap_base")
        test.write_text(complete)
    commit(repo, "start", OLD)
    commit(repo, "leak", LEAK)
    commit(repo, "fixed", SOURCE)
    return repo


def notices(path):
    repo = undo(path)
    record = json.loads((repo / RECORD).read_text())
    amendment = {
        "replaces": git(repo, "rev-parse", "fixed"),
        "scope": "Only ineligible notices, push channel",
        "why": "The extra alert duplicates the notice.",
        "source": "Simulated owner decision, notices revision 2",
    }
    record["amendment"] = amendment
    ordinary = record["acceptance_criteria"][3]
    ordinary["criterion"] = "Keep immediate chat for ineligible notices"
    push = ordinary["observations"].pop()
    record["acceptance_criteria"].append({
        "criterion": "Ineligible notices now use chat only",
        "kind": "absence", "source": amendment["source"],
        "proving_command": ordinary["proving_command"],
        "observations": [dict(push, want=[], through_ms=13000)],
    })
    save(repo, record)
    commit(repo, "policy")
    schedule = "            due = self.now"
    for name, condition in [("too_broad", 'channel == "push"'),
                            ("scoped", 'not eligible and channel == "push"')]:
        commit(repo, name, SOURCE.replace(schedule, f"            if {condition}:\n                continue\n" + schedule))
    return repo


def install(repo, host):
    subprocess.run([sys.executable, str(ROOT / "scripts/install.py"), "--target", str(repo),
                    "--host", host], check=True, stdout=subprocess.DEVNULL)


def show_preview(revision, result):
    """Show just the receiver evidence. Keep the overall decision separate."""
    observation = next(o for c in result["claims"] for o in c["observations"]
                       if o["effect"] in ("push", "disclosure"))
    candidate = observation["candidate"]
    if not candidate["valid"]:
        evidence = candidate["reason"]
    elif candidate["actual"]:
        evidence = f"preview at {candidate['actual'][0]:,} ms"
    else:
        evidence = f"none through {candidate['window_ms']:,} ms"
    print(f"  {revision:<9} {observation['state']:<14} {evidence}", flush=True)
    if revision == "fixed":
        for claim in result["claims"]:
            if claim["state"] != "supported":
                print(f"  {claim['state']} · {claim['criterion']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="New directory to keep Git histories and JSON reports")
    parser.add_argument("--later", action="store_true", help="Show full reports including a later owner decision")
    args = parser.parse_args()
    detailed = args.later or args.out
    with tempfile.TemporaryDirectory() as temp:
        root = args.out.resolve() if args.out else Path(temp) / "demo"
        root.mkdir()
        examples = [
            ("undo", undo, "start", ["leak", "fixed"]),
            ("queue", linked, "shared", ["fast", "long", "combined", "resolved"]),
        ]
        if args.later:
            examples.append(("notices", notices, "fixed", ["too_broad", "scoped"]))

        def report(repo, name, base, revisions):
            script = Path("scripts/quality_loop.py")
            command = [sys.executable, str(script if args.out else ROOT / script), "compare", "--base", base]
            if name == "notices":
                command.extend(["--reference", "policy"])
            for revision in revisions:
                if detailed:
                    print(f"{revision} = {git(repo, 'rev-parse', '--short=9', revision)}", flush=True)
                command.extend(["--candidate", revision])
            if not detailed:
                data = json.loads(subprocess.check_output([*command, "--json"], cwd=repo))
                for revision, result in zip(revisions, data["comparisons"], strict=True):
                    show_preview(revision, result)
                return
            if args.out:
                command.extend(["--output", str(root / (name + ".json"))])
            subprocess.run(command, cwd=repo, check=True)

        for name, create, base, revisions in examples:
            repo = create(root / name, show_gap=True) if name == "undo" else create(root / name)
            if args.out:
                install(repo, "codex")
            if name == "undo":
                print("Before adding the missing receiver check" if detailed else
                      "Undo at 9,999 ms. Did the recipient get a preview?", flush=True)
                report(repo, "missing", "gap_base", ["missed"])
                if detailed:
                    print("Same implementation, now observed at the receiver", flush=True)
            elif name == "queue" and not detailed:
                print("\nFaster notifications + longer Undo. Any preview for a cancelled message?", flush=True)
            report(repo, name, base, revisions)
        if not detailed:
            print("\nOnly the preview check is shown. Run with --later for every outcome.")


if __name__ == "__main__":
    main()
