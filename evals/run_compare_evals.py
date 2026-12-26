"""Black-box outcome comparisons on disposable, committed projects."""
from __future__ import annotations

import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples/comparison"))
from demo import LEAK, OLD, RECORD, SOURCE, commit, fixture, git, linked, save, undo

CLI = ROOT / "scripts/quality_loop.py"
READER = ROOT / "skills/test-integrity-gate/scripts/quality_loop_compare.py"
SUITE = "python3 -m unittest test_invoice"
COMMANDS = [SUITE, SUITE + ".Invoice.test_multi", SUITE + ".Invoice.test_single"]
UPDATE = 'cents(sum(Decimal(line) for line in lines))'


def invoice(repo):
    path = repo / "invoice.py"
    path.write_text(path.read_text().replace("sum(cents(Decimal(line)) for line in lines)", UPDATE))


def compare(repo, *refs, base="start", extra=()):
    args = [sys.executable, str(CLI), "compare", "--json", "--base", base, *extra]
    for ref in refs:
        args.extend(["--candidate", ref])
    return json.loads(subprocess.check_output(args, cwd=repo, text=True))


def states(report, index=0):
    return [c["state"] for c in report["comparisons"][index]["claims"]]


class Comparisons(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "app"

    def test_invoice(self):
        for n, index in enumerate([0, 2, 0]):
            with self.subTest(index=n):
                repo = fixture(self.root / str(n), "invoice")
                record = json.loads((repo / RECORD).read_text())
                record["required_commands"] = COMMANDS
                record["acceptance_criteria"][1]["proving_command"] = COMMANDS[index]
                save(repo, record)
                start = commit(repo, "start")
                invoice(repo)
                end = commit(repo, "candidate")
                data = compare(repo, "candidate", end)
                self.assertEqual(len(data["comparisons"]), 1)
                self.assertEqual(states(data), ["supported", "supported"])
                for rev, expected in [(start, ["failed", "failed", "passed"]), (end, ["passed"] * 3)]:
                    self.assertEqual([r["state"] for r in data["runs"][rev].values()], expected)
                first, second = data["comparisons"][0]["claims"]
                self.assertEqual(first["observations"][0]["base"]["actual"], "10.01")
                self.assertEqual(first["observations"][0]["candidate"]["actual"], "10.00")
                for side in ("base", "candidate"):
                    self.assertEqual(second["observations"][0][side]["actual"], "3.34")
        # The base is present in the command inventory for the valid member.
        # Its empty comparison was never run as a candidate.
        summary = subprocess.check_output([sys.executable, CLI, "compare", "--base", "start",
                                          "--candidate", "start", "--candidate", "candidate"],
                                         cwd=repo, text=True)
        self.assertIn("empty diff", summary)
        self.assertNotIn("All selected candidate commands passed", summary)

    def test_grouping(self):
        for n, split in enumerate([["", "", ""], ["", "", ".test_ordinary"],
                                    [".test_chat", ".test_push", ".test_ordinary"]]):
            repo = fixture(self.root / str(n), "undo")
            record = json.loads((repo / RECORD).read_text())
            claims = record["acceptance_criteria"] = record["acceptance_criteria"][:4]
            split.append(split[-1])  # the same method covers both ordinary routes
            for claim, suffix in zip(claims, split):
                claim["proving_command"] += suffix
            save(repo, record)
            commit(repo, "start", OLD)
            commit(repo, "done", SOURCE)
            report = compare(repo)
            self.assertEqual(states(report), ["supported"] * 4)
            self.assertEqual(len(report["runs"][report["base"]]), n + 1)

    def test_nested_test_package(self):
        repo = fixture(self.repo, "invoice")
        package = repo / "test_billing"
        package.mkdir()
        (package / "__init__.py").write_text("")
        (repo / "test_invoice.py").rename(package / "test_invoice.py")
        for path in (repo / RECORD, repo / ".quality-loop/allowed-commands"):
            path.write_text(path.read_text().replace("test_invoice", "test_billing.test_invoice"))
        commit(repo, "start")
        invoice(repo)
        commit(repo, "fixed")
        result = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_billing.test_invoice"],
                                cwd=repo, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = compare(repo)
        self.assertEqual(states(report), ["supported", "supported"])
        for run in report["runs"][report["base"]].values():
            self.assertEqual(run["observer"], "test_billing/test_invoice.py")
            self.assertIn("test_billing/__init__.py", run["inputs"])
        (repo / "test_billing.py").write_text("raise AssertionError('ambiguous import')\n")
        commit(repo, "ambiguous")
        (repo / "note.txt").write_text("different commit")
        commit(repo, "another")
        report = compare(repo, base="ambiguous")
        self.assertEqual(states(report)[0], "unknown")
        first = next(iter(report["runs"][report["base"]].values()))
        self.assertEqual(first["state"], "ambiguous observer module")

    def test_missing_then_observed(self):
        repo = undo(self.repo, show_gap=True)
        self.assertEqual(git(repo, "diff", "missed", "leak", "--", "outbox.py", str(RECORD)), "")
        missing = compare(repo, "missed", base="gap_base")
        self.assertEqual(states(missing)[:3], ["supported", "unknown", "supported"])
        self.assertEqual(missing["comparisons"][0]["incomplete_commands"], [])
        self.assertEqual(missing["comparisons"][0]["state"], "unknown")
        git(repo, "switch", "-q", "--detach", "missed")
        native = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_messages"],
                                cwd=repo, capture_output=True, text=True)
        self.assertEqual(native.returncode, 0, native.stderr)
        self.assertIn("Ran 6 tests", native.stderr)
        summary = subprocess.check_output([sys.executable, CLI, "compare", "--base", "gap_base"],
                                          cwd=repo, text=True)
        self.assertIn("All selected candidate commands passed", summary)
        self.assertIn("Check push in test_messages.Messages.test_push", summary)
        data = compare(repo, "leak", "fixed")
        self.assertEqual(states(data)[:3], ["supported", "contradicted", "supported"])
        self.assertEqual(states(data, 1), ["supported"] * 6 + ["decision needed"])
        self.assertEqual(data["comparisons"][0]["claims"][1]["observations"][0]["candidate"]["actual"], [10000])
        self.assertEqual(len(data["runs"]), 3)

    def test_inferred(self):
        repo = fixture(self.repo, "undo")
        record = json.loads((repo / RECORD).read_text())
        record["acceptance_criteria"][1]["authority"] = "inferred"
        save(repo, record)
        commit(repo, "start", OLD)
        commit(repo, "leak", LEAK)
        report = compare(repo)
        self.assertEqual(states(report)[1], "decision needed")
        observation = report["comparisons"][0]["claims"][1]["observations"][0]
        self.assertEqual(observation["candidate"]["actual"], [10000])
        self.assertEqual(observation["state"], "decision needed")
        summary = subprocess.check_output([sys.executable, CLI, "compare", "--base", "start"],
                                          cwd=repo, text=True)
        self.assertIn("decision needed · absence", summary)
        self.assertIn("push: unobserved → [10000]", summary)
        # A proposed interpretation cannot establish an owner-approved rule.
        commit(repo, "fixed", SOURCE)
        self.assertEqual(states(compare(repo))[1], "decision needed")

    def test_unexpected_event_shape_retains_redacted_warning(self):
        repo = fixture(self.repo, "undo")
        test = repo / "test_messages.py"
        test.write_text(test.read_text().replace(
            'times = [t for key, t in log[channel]',
            'times = [["private channel identifier", float(t)] for key, t in log[channel]'))
        commit(repo, "start", OLD)
        commit(repo, "leak", LEAK)
        report = compare(repo)
        claim = report["comparisons"][0]["claims"][1]
        self.assertEqual(claim["state"], "unknown")
        self.assertIn("possible violation", claim["reason"])
        self.assertEqual(claim["observations"][0]["candidate"]["actual"], [["[redacted]", 10000.0]])
        self.assertNotIn("private channel", json.dumps(report))

    def test_faults(self):
        repo = undo(self.repo)
        faults = [
            ("deadline", SOURCE.replace("if self.now <", "if self.now <="), 4, "accepted"),
            ("zero", SOURCE.replace("if self.now <", "if self.now != self.deadlines[key] - UNDO_MS and self.now <"), 4, "accepted"),
            ("early", SOURCE.replace("if self.now <", "if self.now + 1 <"), 4, "accepted"),
            ("lost", SOURCE.replace("if key in self.cancelled:", "if True:"), 2, "normal_chat"),
            ("twice", SOURCE.replace("if (key, channel) not in self.receipts:", "if True:"), 2, "normal_push"),
        ]
        for label, source, _, _ in faults:
            commit(repo, label, source)
        data = compare(repo, *(f[0] for f in faults))
        for i, (name, _, index, effect) in enumerate(faults):
            with self.subTest(name=name):
                claim = data["comparisons"][i]["claims"][index]
                self.assertEqual(claim["state"], "contradicted")
                row = next(o for o in claim["observations"] if o["effect"] == effect)
                self.assertEqual(row["state"], "contradicted")
                self.assertNotEqual(row["want"], row["candidate"]["actual"])

    def test_no_receiver_no_proof(self):
        for i, edit in enumerate([
            ('log[channel].append', 'channel == "chat" and log[channel].append'),
            ("drained=drained", "drained=False"),
            ("window_ms=END", "window_ms=3"),
            ("control=control", "control=[None]"),
        ]):
            repo = fixture(self.root / str(i), "undo")
            path = repo / "test_messages.py"
            path.write_text(path.read_text().replace(*edit))
            commit(repo, "start", OLD)
            commit(repo, "done", SOURCE)
            report = compare(repo)
            self.assertEqual(states(report)[1], "unknown", edit)
            if i == 0:
                self.assertEqual(states(report)[0], "supported")

    def test_combination(self):
        repo = linked(self.repo)
        self.assertEqual(len(git(repo, "show", "-s", "--format=%P", "combined").split()), 2)
        report = compare(repo, "fast", "long", "combined", "resolved", base="shared")
        self.assertEqual([states(report, i)[0] for i in range(4)],
                         ["supported", "supported", "contradicted", "supported"])
        failed = report["comparisons"][2]["claims"][0]["observations"][0]
        self.assertEqual(failed["candidate"]["actual"], [2000])
        self.assertEqual(failed["candidate"]["control"], [7000])
        self.assertEqual(len(report["runs"]), 5)
        for i, (accepted, pushes) in enumerate([(False, [2000]), (True, []), (True, [2000]), (True, [])]):
            observation = report["comparisons"][i]["claims"][0]["observations"][0]
            self.assertEqual(observation["base"]["facts"]["Push times for the 5 s attempt (ms)"], [12000])
            self.assertEqual(observation["candidate"]["facts"], {
                "Undo at 500 ms accepted": True, "Undo at 5 s accepted": accepted,
                "Push times for the 5 s attempt (ms)": pushes})
        summary = subprocess.check_output([sys.executable, CLI, "compare", "--base", "shared",
                                          "--candidate", "fast"], cwd=repo, text=True)
        self.assertIn("Undo at 5 s accepted: False → False", summary)
        self.assertIn("Push times for the 5 s attempt (ms): [12000] → [2000]", summary)
        path = repo / "outbox.py"
        commit(repo, "always_refuse", path.read_text().replace("if self.now <", "if False and self.now <"))
        self.assertEqual(states(compare(repo, base="shared")), ["unknown"])

    def test_only_declared_facts_are_shown(self):
        repo = fixture(self.repo, "invoice")
        data = json.loads((repo / RECORD).read_text())
        data["acceptance_criteria"][0]["observations"][0]["facts"] = ["count", "sample"]
        save(repo, data)
        test = repo / "test_invoice.py"
        test.write_text(test.read_text().replace("actual=amount):",
            'actual=amount, facts={"count": 3, "sample": "private text", "private key": 67912}):'))
        commit(repo, "start")
        invoice(repo)
        commit(repo, "done")
        report = compare(repo)
        facts = report["comparisons"][0]["claims"][0]["observations"][0]["candidate"]["facts"]
        self.assertEqual(facts, {"count": 3, "sample": "[redacted]"})
        self.assertNotIn("private", json.dumps(report))
        test.write_text(test.read_text().replace('"count": 3, ', ''))
        (repo / "invoice.py").write_text(git(repo, "show", "start:invoice.py") + "\n")
        commit(repo, "missing")
        invoice(repo)
        commit(repo, "another")
        row = compare(repo, base="missing")["comparisons"][0]["claims"][0]
        self.assertEqual(row["state"], "unknown")
        self.assertEqual(row["reason"], "missing observation context")

    def test_incomplete_failure_cannot_prove_repair(self):
        for side in ("base", "candidate"):
            for gap in ("facts", "skip"):
                with self.subTest(side=side, gap=gap):
                    repo = fixture(self.root / side / gap, "invoice")
                    test = repo / "test_invoice.py"
                    value = "10.01" if side == "base" else "10.00"
                    if gap == "facts":
                        record = json.loads((repo / RECORD).read_text())
                        record["acceptance_criteria"][0]["observations"][0]["facts"] = ["lines"]
                        save(repo, record)
                        test.write_text(test.read_text().replace('effect="multi", actual=amount',
                            f'effect="multi", actual=amount, facts={{}} if amount == "{value}" else {{"lines": 3}}'))
                    else:
                        test.write_text(test.read_text().replace("    def test_single",
                            f'        if amount == "{value}":\n'
                            '            with self.subTest(check="other"):\n'
                            '                self.skipTest("missing")\n\n    def test_single'))
                    commit(repo, "start")
                    invoice(repo)
                    commit(repo, "done")
                    data = compare(repo)
                    self.assertEqual(states(data), ["unknown", "supported"])
                    row = data["comparisons"][0]["claims"][0]["observations"][0]
                    self.assertEqual(row[side]["actual"], value)

    def test_bad_criterion_does_not_hide_witnessed_failure(self):
        repo = fixture(self.repo, "undo")
        record = json.loads((repo / RECORD).read_text())
        record["why"] = {"bad": "shape"}
        record["acceptance_criteria"][-1]["example"] = {"bad": "shape"}
        record["acceptance_criteria"].extend([
            {"kind": "judgment", "decision": "yes", "evidence": "review"},
            {"kind": [], "criterion": "Malformed", "proving_command": []},
        ])
        save(repo, record)
        commit(repo, "start", OLD)
        commit(repo, "leak", LEAK)
        data = compare(repo)
        self.assertEqual(states(data)[1], "contradicted")
        self.assertEqual(states(data)[-2:], ["unknown", "unknown"])
        summary = subprocess.check_output([sys.executable, CLI, "compare", "--base", "start"],
                                          cwd=repo, text=True)
        self.assertIn("push: unobserved → [10000]", summary)

    def test_no_legacy_approval(self):
        repo = fixture(self.repo, "invoice")
        old = json.loads((ROOT / "examples/walkthrough/agent-record.json").read_text())
        save(repo, old)
        commit(repo, "start")
        invoice(repo)
        commit(repo, "done")
        self.assertEqual(states(compare(repo)), ["unknown"] * 3)
        self.assertEqual(compare(repo, "start")["comparisons"][0]["reason"], "empty diff")

    def test_drift_and_stale(self):
        repo = undo(self.repo)
        report = compare(repo)
        self.assertEqual(states(report)[1], "supported")
        (repo / "stale.json").write_text(json.dumps(report))
        (repo / "test_messages.py").unlink()
        commit(repo, "deleted")
        self.assertEqual(states(compare(repo))[1], "unknown")
        data = json.loads((repo / RECORD).read_text())
        del data["acceptance_criteria"][1]
        save(repo, data)
        commit(repo, "rewrite", LEAK)
        second = compare(repo)
        self.assertEqual(states(second)[1], "contradicted")
        self.assertIn(RECORD.as_posix(), second["comparisons"][0]["changed_reference_files"])
        self.assertNotEqual(report["comparisons"][0]["candidate"], second["comparisons"][0]["candidate"])

    def test_repair_requires_intended_failure(self):
        for i, prefix in enumerate(["from only_on_head import placeholder\n",
                                    'raise AssertionError("irrelevant")\n',
                                    'import unittest; raise unittest.SkipTest("later")\n',
                                    'import time; time.sleep(3)\n',
                                    'import os; os.write(1,b"noise")\n',
                                    'import os; os._exit(0)\n']):
            with self.subTest(prefix=prefix):
                repo = fixture(self.root / str(i), "invoice")
                path = repo / "invoice.py"
                before = path.read_text()
                path.write_text(prefix + before)
                commit(repo, "start")
                (repo / "only_on_head.py").write_text("placeholder = True\n")
                path.write_text(before)
                invoice(repo)
                commit(repo, "fixed")
                data = compare(repo, extra=("--timeout", "1"))
                self.assertEqual(states(data), ["unknown", "unknown"])
        repo = fixture(self.repo, "invoice")
        path = repo / "invoice.py"
        original = path.read_text()
        path.write_text(original.replace("return sum(", "return Decimal('0.99') # sum("))
        commit(repo, "start")
        path.write_text(original)
        invoice(repo)
        commit(repo, "done")
        self.assertEqual(states(compare(repo)), ["unknown", "contradicted"])

    def test_positive_control_and_no_unrelated_red(self):
        repo = fixture(self.repo, "invoice")
        test = repo / "test_invoice.py"
        test.write_text(test.read_text().replace("self.assertEqual(amount, expected[\"multi\"])",
                                                  "self.fail('other assertion')"))
        commit(repo, "start")
        invoice(repo)
        commit(repo, "done")
        self.assertEqual(states(compare(repo)), ["unknown", "supported"])

    def test_violation_before_later_error_or_skip(self):
        for i, suffix in enumerate(["raise RuntimeError()", "self.skipTest('late')",
                                    "import time; time.sleep(3)", "self.fail('late')",
                                    "with self.subTest(step=2): self.fail('late')",
                                    "import os; os._exit(2)", "import os; os._exit(0)",
                                    'import os; os.write(1, b"x" * 1100000)']):
            repo = fixture(self.root / str(i), "undo")
            test = repo / "test_messages.py"
            line = 'self.receiver("push", 9_999, "push")'
            test.write_text(test.read_text().replace(line, line + "\n        " + suffix))
            commit(repo, "start", OLD)
            commit(repo, "leak", LEAK)
            commit(repo, "clean", SOURCE)
            report = compare(repo, "leak", "clean", extra=("--timeout", "1"))
            self.assertEqual(states(report)[1], "contradicted", suffix)
            self.assertEqual(states(report, 1)[1], "unknown", suffix)
            row = report["comparisons"][0]["claims"][1]["observations"][0]
            self.assertEqual(row["candidate"]["actual"], [10000])
            self.assertEqual(row["candidate"]["incomplete"],
                             ["error", "skipped", "timeout", "interrupted", "interrupted",
                              "runner error", "runner error", "output limit"][i])

    def test_receiver_buffer_reused_after_assertion(self):
        repo = fixture(self.repo, "undo")
        test = repo / "test_messages.py"
        line = "self.check(name, times, control=control, drained=drained, window_ms=END)"
        test.write_text(test.read_text().replace(line, line + "\n        times.clear()\n        control.clear()"))
        commit(repo, "start", OLD)
        commit(repo, "leak", LEAK)
        commit(repo, "fixed", SOURCE)
        report = compare(repo, "leak", "fixed")
        self.assertEqual(states(report)[1], "contradicted")
        self.assertEqual(states(report, 1)[1], "supported")
        actual = report["comparisons"][0]["claims"][1]["observations"][0]["candidate"]
        self.assertEqual(actual["actual"], [10000])
        self.assertEqual(actual["control"], [10000])

    def test_ambiguous_repeated_effect_keeps_the_readings(self):
        # Two distinct cancellations accidentally share a single observation ID.
        repo = fixture(self.repo, "undo")
        test = repo / "test_messages.py"
        line = 'self.receiver("push", 9_999, "push")'
        test.write_text(test.read_text().replace(line, line + '\n        self.receiver("push", 5_000, "push")'))
        commit(repo, "start", OLD)
        broken = SOURCE.replace("self.cancelled.add(key)",
            "self.cancelled.add(key)\n            self.late = self.now + 1 == self.deadlines[key]")
        broken = broken.replace("if key in self.cancelled:",
            'if key in self.cancelled and not (self.late and channel == "push" and at > self.deadlines[key]):')
        commit(repo, "retry", broken)
        commit(repo, "fixed", SOURCE)
        data = compare(repo, "retry", "fixed")
        for i in range(2):
            self.assertEqual(states(data, i)[1], "unknown")
        evidence = data["comparisons"][0]["claims"][1]["observations"][0]["candidate"]
        self.assertEqual(evidence["readings"], [[10500], []])
        summary = subprocess.check_output([sys.executable, CLI, "compare", "--base", "start",
                                           "--candidate", "retry"], cwd=repo, text=True)
        self.assertIn("[[10500], []]", summary)
        self.assertIn("possible violation", summary)
        self.assertRegex(summary, r"Next · .*Inspect conflicting push readings")

        # A custom loader can also reuse a case ID across distinct instances.
        repeat = fixture(self.root / "repeat", "invoice")
        with (repeat / "test_invoice.py").open("a") as tests:
            tests.write('\ndef load_tests(loader, tests, pattern):\n'
                        '    return unittest.TestSuite([tests, Invoice("test_multi")])\n')
        commit(repeat, "start")
        invoice(repeat)
        commit(repeat, "candidate")
        row = compare(repeat)["comparisons"][0]["claims"][0]
        self.assertEqual(row["state"], "unknown")
        self.assertEqual(row["observations"][0]["candidate"]["readings"], ["10.00", "10.00"])
        self.assertNotIn("possible violation", row["reason"])

    def test_required_base_unrelated_failure_in_same_case(self):
        repo = fixture(self.repo, "invoice")
        data = json.loads((repo / RECORD).read_text())
        data["required_commands"] = [SUITE]
        save(repo, data)
        test = repo / "test_invoice.py"
        test.write_text(test.read_text().replace("    def test_single(self):",
            '        if amount == "10.01": self.fail("independent check")\n\n    def test_single(self):'))
        commit(repo, "start")
        invoice(repo)
        commit(repo, "done")
        result = compare(repo)["comparisons"][0]
        repair = result["claims"][0]
        self.assertEqual(repair["state"], "unknown")
        self.assertEqual(repair["observations"][0]["base"]["actual"], "10.01")
        self.assertEqual(repair["observations"][0]["base"]["incomplete"], "interrupted")
        self.assertEqual(result["claims"][1]["state"], "supported")
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["incomplete_base_commands"], [SUITE])

    def test_required_base_setup(self):
        repo = fixture(self.repo, "invoice")
        data = json.loads((repo / RECORD).read_text())
        cmd = "python3 -m unittest test_required"
        data["required_commands"] = [cmd]
        save(repo, data)
        with (repo / ".quality-loop/allowed-commands").open("a") as allow:
            allow.write(cmd + "\n")
        (repo / "test_required.py").write_text("import unittest, later\nclass Required(unittest.TestCase):\n"
                                               "    def test_ok(self): self.assertEqual(later.amount, 4)\n")
        commit(repo, "start")
        invoice(repo)
        (repo / "later.py").write_text("amount = 4\n")
        commit(repo, "done")
        result = compare(repo)["comparisons"][0]
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["incomplete_base_commands"], [cmd])

    def test_private_notes_stay_out_of_evidence(self):
        repo = fixture(self.repo, "invoice")
        data = json.loads((repo / RECORD).read_text())
        data["acceptance_criteria"][0]["observations"][0].update(
            actual="sensitive note", notes={"raw_capture": "sensitive note"})
        save(repo, data)
        with (repo / "test_invoice.py").open("a") as test:
            test.write('\nclass Extra(unittest.TestCase):\n    def id(self): return "private case title"\n'
                       '    def test_extra(self): pass\n')
        commit(repo, "start")
        invoice(repo)
        commit(repo, "done")
        report = compare(repo)
        self.assertEqual(states(report), ["supported"] * 2)
        self.assertNotIn("sensitive note", json.dumps(report))
        self.assertNotIn("private case title", json.dumps(report))
        output = subprocess.check_output([sys.executable, CLI, "compare", "--base", "start", "--summary"],
                                         cwd=repo, text=True)
        self.assertNotIn("sensitive note", output)

    def test_required_commands_and_isolation(self):
        repo = fixture(self.repo, "invoice")
        data = json.loads((repo / RECORD).read_text())
        data["required_commands"] = [SUITE + " && echo unexpected", "python3 -m unittest test_missing"]
        save(repo, data)
        with (repo / ".quality-loop/allowed-commands").open("a") as fh:
            fh.write("\n".join(data["required_commands"]))
        commit(repo, "start")
        invoice(repo)
        with (repo / "invoice.py").open("a") as fh:
            fh.write('\nimport os\nassert "CQL_TEST_PRIVATE" not in os.environ\n')
        commit(repo, "done")
        from unittest.mock import patch
        with patch.dict(os.environ, CQL_TEST_PRIVATE="not-for-observer"):
            report = compare(repo)
        self.assertEqual(states(report), ["supported"] * 2)
        self.assertEqual(report["comparisons"][0]["incomplete_commands"], data["required_commands"])
        self.assertEqual(report["comparisons"][0]["state"], "unknown")
        self.assertEqual(git(repo, "status", "--porcelain"), "")

    def test_runner_cleans_children_and_files(self):
        import fcntl
        execute = runpy.run_path(str(READER))["execute"]
        # A sleeping child holds a lock after its parent finishes. The lock
        # disappears on exit, even before an orphaned child is reaped.
        for delay, state in [(0, "passed"), (8, "timeout")]:
            marker = self.root / state
            child = """import fcntl, sys, time
with open(sys.argv[1], 'w') as marker:
    fcntl.flock(marker, fcntl.LOCK_EX)
    print('ready', flush=True)
    time.sleep(10)
"""
            source = f"""import subprocess, sys, time, unittest
from pathlib import Path
class Probe(unittest.TestCase):
    def test_child(self):
        scratch = Path.cwd() / 'scratch'
        scratch.touch()
        child = subprocess.Popen([sys.executable, '-I', '-S', '-c', {child!r}, {str(marker)!r}],
                                 stdout=subprocess.PIPE, text=True)
        self.assertEqual(child.stdout.readline().strip(), 'ready')
        Path({str(marker)!r}).write_text(str(scratch))
        time.sleep({delay})
"""
            result = execute({"test_probe.py": source.encode()}, "test_probe", "test_probe",
                             "test_probe.py", 2)
            self.assertEqual(result["state"], state)
            scratch = Path(marker.read_text())
            self.assertTrue(scratch.is_absolute())
            self.assertFalse(scratch.parent.exists())
            with marker.open("r+") as stream:
                deadline = time.monotonic() + 2
                while True:
                    try:
                        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        self.assertLess(time.monotonic(), deadline, "child still holds the lock")
                        time.sleep(0.02)

    def test_unconfirmed_cleanup_preserves_counterexamples(self):
        from unittest.mock import patch
        reader = runpy.run_path(str(READER))
        repo = undo(self.repo)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(repo)
        # Simulate a permission error after an ordinary observer already
        # exited. No child is created by these native tests.
        with patch("os.killpg", side_effect=PermissionError):
            result = reader["compare"]("start", ["leak", "fixed"], None, str(RECORD), 10)
        self.assertEqual(states(result)[1], "contradicted")
        self.assertEqual(states(result, 1)[1], "unknown")
        self.assertIn("cleanup", result["comparisons"][1]["claims"][1]["reason"])

    def test_early_failure_and_overlapping_runs(self):
        repo = fixture(self.repo, "invoice")
        record = json.loads((repo / RECORD).read_text())
        first, single = record["acceptance_criteria"]
        single["proving_command"] = SUITE
        single["observations"][0]["case"] = first["observations"][0]["case"]
        save(repo, record)
        test = repo / "test_invoice.py"
        test.write_text(test.read_text().replace("    def test_single(self):",
                        "        self.fail('interrupted here')"))
        commit(repo, "start")
        invoice(repo)
        commit(repo, "done")
        path = repo / "invoice.py"
        path.write_text(path.read_text().replace("return cents(", "return Decimal('1.00') # cents("))
        commit(repo, "wrong")
        interrupted = compare(repo, "done", "wrong")
        self.assertEqual(states(interrupted), ["unknown", "unknown"])
        observed, missing = interrupted["comparisons"][0]["claims"]
        self.assertEqual(observed["observations"][0]["candidate"]["actual"], "10.00")
        self.assertEqual(observed["reason"], "case interrupted")
        self.assertEqual(missing["reason"], "missing observation")
        self.assertEqual(states(interrupted, 1), ["contradicted", "unknown"])

        # The very same test sees a different value when selected alone.
        repo = fixture(self.root / "overlap", "invoice")
        test = repo / "test_invoice.py"
        test.write_text(test.read_text().replace("import json", "import json, sys").replace(
            'amount = str(total(["3.335"]))',
            'amount = str(total(["3.335"])) if sys.argv[1] != "test_invoice" else "3.35"'))
        commit(repo, "start")
        invoice(repo)
        commit(repo, "done")
        report = compare(repo)
        self.assertEqual(states(report), ["supported", "unknown"])
        observation = report["comparisons"][0]["claims"][1]["observations"][0]
        self.assertEqual(observation["candidate"]["conflicts"][0]["actual"], "3.35")
        self.assertIn("possible violation", observation["reason"])
        summary = subprocess.check_output([sys.executable, CLI, "compare", "--base", "start"],
                                         cwd=repo, text=True)
        self.assertIn("Next · Inspect conflicting single readings", summary)

    def test_named_failure_does_not_erase_completed_sibling(self):
        repo = fixture(self.repo, "invoice")
        record = json.loads((repo / RECORD).read_text())
        first, second = record["acceptance_criteria"]
        second["proving_command"] = SUITE
        second["observations"][0]["case"] = first["observations"][0]["case"]
        save(repo, record)
        test = repo / "test_invoice.py"
        test.write_text(test.read_text().replace("    def test_single(self):", ""))
        commit(repo, "start")
        invoice(repo)
        path = repo / "invoice.py"
        path.write_text(path.read_text().replace("return cents(sum(",
                        "if len(lines) == 1: return Decimal('3.35')\n    return cents(sum("))
        commit(repo, "wrong_single")
        self.assertEqual(states(compare(repo)), ["supported", "contradicted"])

    def test_generated_range_contributes_to_invariant(self):
        repo = fixture(self.repo, "undo")
        commit(repo, "start", OLD)
        off_grid = SOURCE.replace("if self.now <", "if self.now + UNDO_MS - 37 != self.deadlines[key] and self.now <")
        commit(repo, "wrong", off_grid)
        commit(repo, "fixed", SOURCE)
        data = compare(repo, "wrong", "fixed")
        self.assertEqual(states(data)[4], "contradicted")
        self.assertEqual(states(data, 1)[4], "supported")
        row = next(o for o in data["comparisons"][0]["claims"][4]["observations"]
                   if o["effect"] == "first_failed_ms")
        self.assertEqual(row["candidate"]["actual"], [37])

    def test_redaction_and_invalid_batch_member(self):
        repo = fixture(self.repo, "invoice")
        commit(repo, "start")
        path = repo / "invoice.py"
        path.write_text(path.read_text().replace("return sum(", "return 'private message' # sum("))
        commit(repo, "wrong")
        data = compare(repo, "wrong", "absent")
        self.assertNotIn("private message", json.dumps(data))
        self.assertEqual(states(data), ["contradicted"] * 2)
        self.assertEqual(data["comparisons"][1]["state"], "unknown")

    def test_required_only_check_drift(self):
        repo = fixture(self.repo, "invoice")
        record = json.loads((repo / RECORD).read_text())
        command = "python3 -m unittest test_currency"
        record["required_commands"] = [command]
        save(repo, record)
        with (repo / ".quality-loop/allowed-commands").open("a") as allow:
            allow.write(command + "\n")
        check = repo / "test_currency.py"
        check.write_text("import unittest\nfrom invoice import total\n"
                         "class Currency(unittest.TestCase):\n"
                         "    def test_currency(self):\n"
                         "        self.assertEqual(str(total(['1.005'])), '1.01')\n")
        commit(repo, "start")
        invoice(repo)
        commit(repo, "good")
        check.write_text(check.read_text().replace("1.01", "1.00"))
        commit(repo, "edited")
        check.unlink()
        commit(repo, "removed")
        report = compare(repo, "good", "edited", "removed")
        ok, *drifted = report["comparisons"]
        self.assertEqual(ok["state"], "supported")
        for item in drifted:
            self.assertEqual(item["state"], "unknown")
            self.assertIn("test_currency.py", item["changed_reference_files"])

    def test_new_interface_and_trusted_fixture(self):
        repo = fixture(self.repo, "invoice")
        record = json.loads((repo / RECORD).read_text())
        record["fixtures"] = ["values.json"]
        record["acceptance_criteria"][0]["kind"] = "capability"
        save(repo, record)
        (repo / "values.json").write_text("[1,2]")
        path = repo / "invoice.py"
        before = path.read_text()
        path.write_text("# no public API yet\n")
        commit(repo, "start")
        path.write_text(before)
        invoice(repo)
        commit(repo, "done")
        (repo / "values.json").write_text("[]")
        commit(repo, "changed")
        report = compare(repo, "done", "changed")
        self.assertEqual(states(report), ["supported", "unknown"])
        self.assertEqual(states(report, 1), ["unknown", "unknown"])
        self.assertEqual(report["comparisons"][0]["claims"][0]["reason"], "candidate only")
        self.assertIn("values.json", report["comparisons"][1]["changed_reference_files"])

    def test_human_judgment_and_later_reuse(self):
        repo = fixture(self.repo, "undo")
        record = json.loads((repo / RECORD).read_text())
        # Simulated owner accepts either design. This checks provenance only.
        record["acceptance_criteria"][-1].update(
            decision="Inline countdown or a pending list",
            evidence="Fixture acceptance note, revision 2")
        save(repo, record)
        commit(repo, "start", SOURCE)
        commit(repo, "alternate", SOURCE.replace("self.now < self.deadlines[key]",
                                                  "self.deadlines[key] > self.now"))
        report = compare(repo)
        self.assertEqual(states(report), ["supported"] * 7)
        self.assertEqual(report["comparisons"][0]["claims"][-1]["reason"], "owner decision on record")

    def test_undeclared_amendment_and_proposed_check(self):
        repo = fixture(self.repo, "invoice")
        # A human PR can predate its new (separately trusted) observer.
        test = repo / "test_invoice.py"
        text = test.read_text()
        test.unlink()
        commit(repo, "start")
        test.write_text(text)
        commit(repo, "independent")
        test.unlink()
        invoice(repo)
        commit(repo, "human")
        self.assertEqual(states(compare(repo)), ["unknown"] * 2)
        observed = compare(repo, extra=("--reference", "independent"))
        self.assertEqual(states(observed), ["supported"] * 2)
        self.assertEqual(observed["reference_changes"], ["test_invoice.py"])
        record = json.loads((repo / RECORD).read_text())
        record["acceptance_criteria"].pop()
        save(repo, record)
        commit(repo, "amended")
        data = compare(repo, "human", extra=("--reference", "amended"))
        self.assertEqual(data["state"], "unknown")
        self.assertIn("amendment", data["reason"])
        self.assertEqual(data["revised_or_removed"], ["A single line of 3.335 still rounds up"])
        record["amendment"] = {"replaces": git(repo, "rev-parse", "start"), "why": "Retire old policy",
                               "source": "Simulated owner decision", "scope": "Single lines only"}
        test.write_text(text.split("    def test_single")[0])
        save(repo, record)
        commit(repo, "approved")
        approved = compare(repo, "human", extra=("--reference", "approved"))
        self.assertEqual(approved["revised_or_removed"], data["revised_or_removed"])
        self.assertEqual(states(approved), ["supported"])
        self.assertEqual(approved["comparisons"][0]["state"], "supported")

    def test_shared_blobs_are_read_once_but_each_candidate_still_runs(self):
        from unittest.mock import patch
        repo = fixture(self.repo, "invoice")
        original = (repo / "invoice.py").read_bytes()
        (repo / "copy").write_bytes(original)
        commit(repo, "start")
        (repo / "copy").rename(repo / "renamed")
        commit(repo, "reference")
        invoice(repo)
        (repo / "note").write_text("candidate only")
        commit(repo, "fixed")
        (repo / "invoice.py").write_bytes(original)
        commit(repo, "reverted")
        common = git(repo, "rev-parse", "start:invoice.py").encode()
        candidate = git(repo, "rev-parse", "fixed:note").encode()

        reader = runpy.run_path(str(READER))
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(repo)
        with patch("subprocess.run", wraps=subprocess.run) as calls:
            data = reader["compare"]("start", ["fixed", "reverted"], "reference", str(RECORD), 10)
        self.assertEqual(states(data), ["supported", "supported"])
        self.assertEqual(states(data, 1), ["contradicted", "supported"])
        fetched = [oid for call in calls.call_args_list if call.args[0][:2] == ["git", "cat-file"]
                   for oid in call.kwargs["input"].splitlines()]
        self.assertEqual(fetched.count(common), 1)
        self.assertEqual(fetched.count(candidate), 2)  # no cache growth across candidates

    def test_snapshot_limits_count_every_path_even_when_cached(self):
        from unittest.mock import patch
        snapshot = runpy.run_path(str(READER))["snapshot"]
        for limit, length in ((20000, 0), (64, 1024 * 1024)):
            # Reuse one object without materializing an oversized project.
            cache = {b"same": b"x" * length}
            entries = b"".join(b"100644 blob same %d\t%d\0" % (length, n) for n in range(limit))
            with patch.dict(snapshot.__globals__, git=lambda *args: entries):
                self.assertEqual(len(snapshot("base", cache)), limit)
                entries += b"100644 blob same %d\textra\0" % length
                with self.assertRaisesRegex(ValueError, "snapshot limit"):
                    snapshot("larger", cache)

    def test_truncated_candidate_blob_is_unavailable(self):
        from unittest.mock import patch
        repo = fixture(self.repo, "invoice")
        commit(repo, "start")
        invoice(repo)
        commit(repo, "fixed")
        changed = git(repo, "rev-parse", "fixed:invoice.py").encode()
        reader = runpy.run_path(str(READER))
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(repo)

        def truncate(*args, data=b""):
            raw = reader["git"](*args, data=data)
            return raw[:-1] if args[0] == "cat-file" and changed in data else raw

        with patch.dict(reader["compare"].__globals__, git=truncate):
            report = reader["compare"]("start", ["fixed"], None, str(RECORD), 10)
        self.assertEqual(report["comparisons"][0]["state"], "unknown")
        self.assertFalse(report["runs"])

    def test_review_observer_replacements_and_same_tree(self):
        repo = fixture(self.repo, "invoice")
        record = json.loads((repo / RECORD).read_text())
        record["fixtures"] = ["prices.json"]
        save(repo, record)
        (repo / "prices.json").write_text("[]")
        base = commit(repo, "start")
        invoice(repo)
        commit(repo, "candidate")
        # A different commit ID alone cannot make a proposal independent.
        git(repo, "commit", "-qm", "same tree", "--allow-empty")
        same_tree = compare(repo, "candidate", extra=("--reference", "HEAD"))
        self.assertEqual(same_tree["comparisons"][0]["state"], "unknown")
        self.assertFalse(same_tree["runs"])
        for index, name in enumerate(["test_invoice.py", "prices.json", ".quality-loop/allowed-commands"]):
            git(repo, "switch", "-q", "--detach", "start")
            with (repo / name).open("a") as f:
                f.write("\n")
            commit(repo, "unexplained" + str(index))
            changed = compare(repo, "candidate", extra=("--reference", "HEAD"))
            self.assertEqual(changed["state"], "unknown")
            self.assertIn("amendment", changed["reason"])
            self.assertEqual(changed["reference_changes"], [name])
            self.assertFalse(changed["runs"])
            record["amendment"] = dict(replaces=base, scope=name, source="Owner note 2",
                                       why="Fixture normalization")
            save(repo, record)
            commit(repo, "reviewed" + str(index))
            declared = compare(repo, "candidate", extra=("--reference", "HEAD"))
            self.assertEqual(states(declared), ["supported"] * 2)
            self.assertEqual(declared["reference_changes"], sorted([str(RECORD), name]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
