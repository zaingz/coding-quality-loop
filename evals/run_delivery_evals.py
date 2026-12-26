"""Installed comparison, real hook command strings and local composite step scripts."""
from __future__ import annotations

import html
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

from run_compare_evals import ROOT, compare, states
from demo import git, install, linked, notices, undo

STANDALONE = ROOT / "skills/test-integrity-gate"


def invoke(repo, *args, **kwargs):
    return subprocess.check_output(args, cwd=repo, text=True, timeout=45, **kwargs)


def hook(repo, file, event, **extra):
    hooks = json.loads((repo / file).read_text())["hooks"]
    definition = hooks[event][0]["hooks"][0]
    command = definition["command"]
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(repo))
    if "args" in definition:
        args = [command, *(arg.replace("\u0024{CLAUDE_PROJECT_DIR}", str(repo)) for arg in definition["args"])]
    else:
        args = ["bash", "-c", command]
    payload = {"hook_event_name": event, "cwd": str(repo), **extra}
    return invoke(repo, *args, input=json.dumps(payload), env=env)


def normalize(data):
    data.pop("reproduce", None)
    for runs in data["runs"].values():
        for result in runs.values():
            result.pop("duration_ms", None)
    return data


def external_replay(repo, data, root):
    # Only run the generated command on these synthetic, reviewed examples.
    # An external runner must not expose its host location or silently
    # select a script from the candidate checkout.
    command = data["reproduce"]
    assert "CQL_ROOT" in command and ".." not in command
    return json.loads(invoke(repo, "sh", "-c", command, env=dict(os.environ, CQL_ROOT=str(root))))


def action(repo, base, record=".quality-loop/expectations.json", task=".quality-loop/agent-record.json"):
    source = (ROOT / "action.yml").read_text()
    blocks = re.findall(r"^      run: \|\n((?:        .*(?:\n|$))+)", source, re.M)
    assert len(blocks) == 2, "execute the real composite verify and comparison scripts"
    summary = repo.parent / "job-summary"
    summary.write_text("")
    env = dict(os.environ, GITHUB_ACTION_PATH=str(ROOT), GITHUB_STEP_SUMMARY=str(summary),
               QL_RED_GREEN="false", QL_RECORD=task, QL_BASE=base,
               QL_COMPARE_RECORD=record)
    statuses = []
    for script in blocks:
        statuses.append(subprocess.run(["bash", "-eo", "pipefail", "-c", textwrap.dedent(script)],
                                       env=env, cwd=repo, text=True, capture_output=True, timeout=30))
    assert statuses[1].returncode == 0, statuses[1].stderr
    body = summary.read_text()
    details = re.findall("<pre>(.*?)</pre>", body, re.S)
    return statuses[0], html.unescape(details[0]), json.loads(html.unescape(details[1]))


def terminal_fixture(repo):
    """A separate, tiny project for testing the actual composite Action."""
    from run_reality_evals import _low_risk_done_record
    git(repo, "init", "-q")
    git(repo, "commit", "--allow-empty", "-qm", "Base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "helper.py").write_text("def describe(): return 'demo'\n")
    task = repo / ".quality-loop" / "agent-record.json"
    task.parent.mkdir()
    task.write_text(json.dumps(_low_risk_done_record()))
    git(repo, "add", "helper.py", ".quality-loop")
    git(repo, "commit", "-qm", "Name the local helper")
    return base


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_same_prompt_everywhere(self):
        prompt = (ROOT / "assets/prompts/drop-in-prompt.md").read_text()
        for name in ("README.md", "packages/npm/README.md", "SKILL.md",
                     "examples/codex/AGENTS.md", "examples/claude-code/CLAUDE.md",
                     "examples/cursor/.cursor/rules/coding-quality-loop.mdc"):
            with self.subTest(name=name):
                body = (ROOT / name).read_text()
                if name.endswith("README.md"):
                    body = body.split("```text\n", 1)[1].split("```", 1)[0]
                elif body.startswith("---\n"):
                    body = body.split("\n---\n\n", 1)[1]
                self.assertEqual(body, prompt)
        self.assertIn(f"{len(prompt.split())}-word prompt", (ROOT / "README.md").read_text())
        # GitHub leaves 159 px for the text beside its copy button at a 320 px viewport.
        self.assertLessEqual(max(map(len, prompt.splitlines())), 19)

    def test_clone_has_no_active_host_setup(self):
        # Keep local opt-ins out of the source users clone, even on a maintainer's machine.
        tracked = invoke(ROOT, "git", "ls-files", "--", ".claude/settings.json",
                         ".claude/agents", ".claude/skills", ".codex/hooks.json")
        self.assertEqual(tracked, "")

    def test_readme_examples(self):
        rounding = invoke(self.root, sys.executable, "-B", ROOT / "examples/rounding.py")
        # Both sets accept the intended rule. The second distinguishes all alternatives.
        rows = [line.split()[-3:] for line in rounding.splitlines() if line.endswith(("pass", "fail"))]
        self.assertEqual(rows, [
            ["10.01", "3.34", "fail"], ["10.00", "3.34", "pass"],
            ["10.00", "3.34", "pass"], ["10.00", "3.34", "pass"],
            ["10.01", "3.33", "fail"], ["10.00", "3.32", "fail"],
            ["10.01", "3.33", "fail"], ["10.00", "3.33", "pass"],
        ])
        output = invoke(self.root, sys.executable, "-B", ROOT / "examples/comparison/demo.py")
        for pattern in (r"missed\s+unknown\s+missing observation",
                        r"leak\s+contradicted\s+preview at 10,000 ms",
                        r"fixed\s+supported\s+none through 13,000 ms",
                        r"decision needed .*Can people find", r"combined\s+contradicted\s+preview at 2,000 ms",
                        r"resolved\s+supported\s+none through 18,000 ms"):
            self.assertRegex(output, pattern)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_hosts(self):
        for host, file, entry in [
                ("claude-code", ".claude/settings.json", ".claude/skills/coding-quality-loop/SKILL.md"),
                ("codex", ".codex/hooks.json", "AGENTS.md")]:
            with self.subTest(host=host):
                repo = undo(self.root / ("project " + host))
                install(repo, host)
                self.assertIn("assets/prompts/outcomes.md", (repo / entry).read_text())
                self.assertEqual((repo / "assets/prompts/outcomes.md").read_bytes(),
                                 (ROOT / "assets/prompts/outcomes.md").read_bytes())
                context = json.loads(hook(repo, file, "SessionStart"))
                self.assertIn(".quality-loop/expectations.json", context["hookSpecificOutput"]["additionalContext"])
                verdict = hook(repo, file, "PreToolUse", tool_name="Edit",
                               tool_input={"file_path": str(repo / "scripts/quality_loop_compare.py")})
                self.assertEqual(json.loads(verdict)["hookSpecificOutput"]["permissionDecision"], "deny")
                self.assertEqual(hook(repo, file, "Stop", stop_hook_active=False), "")
                actual = invoke(repo, sys.executable, "scripts/quality_loop.py", "compare",
                                "--base", "start", "--candidate", "leak", "--json")
                report = json.loads(actual)
                self.assertEqual(states(report)[1], "contradicted")
                self.assertEqual(normalize(report), normalize(compare(repo, "leak")))
                (repo / ".quality-loop/agent-record.json").write_text("{invalid")
                self.assertEqual(json.loads(hook(repo, file, "Stop", stop_hook_active=False))["decision"], "block")

    def test_human_pr_and_merge_queue(self):
        repo = linked(self.root / "queue")
        base = git(repo, "rev-parse", "shared")
        source = (ROOT / "action.yml").read_text()
        self.assertIn("always() && inputs.compare-record != ''", source)
        self.assertIn('default: ""', source.split("  compare-record:")[1].split("runs:")[0])
        example = (ROOT / "hosts/github/quality-loop-example.yml").read_text()
        for token in ("merge_group:", "github.event.merge_group.base_sha", "contents: read", "persist-credentials: false"):
            self.assertIn(token, example)
        for build, expected in [("fast", "supported"), ("combined", "contradicted"), ("resolved", "supported")]:
            git(repo, "switch", "-q", "--detach", build)
            self.assertTrue(git(repo, "diff", "--stat", base, "HEAD"))
            gate, summary, report = action(repo, base)
            self.assertNotEqual(gate.returncode, 0)
            self.assertIn("Required task record missing", gate.stdout)
            self.assertEqual(states(report), [expected])
            self.assertEqual(normalize(report), normalize(compare(repo, base=base)))
            if build == "combined":
                self.assertIn("[2000]", summary)
        # Both default and custom paths are binding even when another
        # file looks like the record. Comparison cannot turn failure green.
        (repo / "agent-record.json").write_text("{}")
        gate, _, report = action(repo, base, task="absent.json")
        self.assertNotEqual(gate.returncode, 0)
        self.assertIn("missing at absent.json", gate.stdout)
        self.assertEqual(states(report), ["supported"])
        same, summary, report = action(repo, "HEAD")
        self.assertNotEqual(same.returncode, 0)
        self.assertIn("distinct from HEAD", same.stdout)
        self.assertIn("empty diff", summary)
        self.assertEqual(report["comparisons"][0]["state"], "unknown")

    def test_integrity_action_case_matching(self):
        import runpy

        action = runpy.run_path(str(ROOT / ".github/actions/test-integrity/check_pr_tests.py"))

        class Cases(dict):
            scans = 0

            def __iter__(self):
                self.scans += 1
                return super().__iter__()

        cases = Cases.fromkeys([
            "test_cart.TestCart.test_price[usd.2]",
            "test_other.TestOther.test_price",
            "test_tax",
            "app.tests.test_cart.TestCart.test_price[usd.1]",
            "app.tests.test_other.test_tax",
            "TestCart.test_price",
        ], "pass")
        cart, other = "app/tests/test_cart.py", "app/tests/test_other.py"
        targets = [(cart, "test_tax"), (cart, "TestCart.test_price"), (cart, "test_absent"), (other, None)]
        groups = list(action["target_cases"](targets, cases))
        self.assertEqual([keys for _, _, keys in groups], [
            ["test_tax"],
            ["test_cart.TestCart.test_price[usd.2]", "app.tests.test_cart.TestCart.test_price[usd.1]",
             "TestCart.test_price"],
            ["app.tests.test_cart.test_absent"],
            ["test_other.TestOther.test_price", "app.tests.test_other.test_tax"],
        ])
        # One index pass for all named targets, plus the file-wide change.
        self.assertLessEqual(cases.scans, 2)

    def test_action_accepts_a_real_terminal_record(self):
        repo = self.root
        base = terminal_fixture(repo)
        result, _, _ = action(repo, base)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Overall: PASS", result.stdout)
        result, _, _ = action(repo, base, task="missing-record.json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing at missing-record.json", result.stdout)

    def test_empty_commit_does_not_close_a_task(self):
        repo = self.root
        terminal_fixture(repo)
        task = repo / ".quality-loop/agent-record.json"
        record = json.loads(task.read_text())
        record["status"] = "implement"
        task.write_text(json.dumps(record))
        git(repo, "commit", "-qam", "Work in progress")
        base = git(repo, "rev-parse", "HEAD")
        git(repo, "commit", "--allow-empty", "-qm", "No changes")
        self.assertEqual(git(repo, "diff", "--stat", base), "")
        result, _, _ = action(repo, base)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("work shipped without closing the loop", result.stdout)

    def test_later_session_and_reversal(self):
        repo = notices(self.root / "later")
        unapproved = compare(repo, "scoped", base="fixed")
        self.assertIn("contradicted", states(unapproved))
        report = compare(repo, "too_broad", "scoped", base="fixed", extra=("--reference", "policy"))
        self.assertEqual(report["amendment"]["replaces"], report["base"])
        self.assertEqual(states(report)[2], "contradicted")
        self.assertEqual(states(report, 1), ["supported"] * 6 + ["decision needed", "supported"])
        mixed = compare(repo, "too_broad", "scoped", "policy", base="fixed", extra=("--reference", "policy"))
        self.assertEqual([c["state"] for c in mixed["comparisons"]], ["contradicted", "decision needed", "unknown"])
        self.assertIn("own reference", mixed["comparisons"][-1]["reason"])
        self.assertEqual(invoke(repo, sys.executable, "-m", "unittest", "test_messages"), "")

    def test_independent_standalone(self):
        repo = linked(self.root / "consumer")
        directory = shutil.copytree(STANDALONE, self.root / "private reviewer")
        script = directory / "scripts/quality_loop_compare.py"
        data = json.loads(invoke(repo, sys.executable, str(script), "--base", "shared",
                                 "--candidate", "combined", "--json"))
        self.assertNotIn("private reviewer", json.dumps(data))
        replay = external_replay(repo, data, directory)
        self.assertEqual(normalize(data), normalize(replay))
        self.assertEqual(normalize(data), normalize(compare(repo, "combined", base="shared")))
        # Exercise the original standalone CLI with a changed native repair test.
        (repo / "test_delay.py").write_text("from outbox import UNDO_MS\nassert UNDO_MS == 10000\n")
        output = invoke(repo, sys.executable, str(directory / "scripts/test_integrity.py"),
                        "--base", "shared", "--command", "python3 test_delay.py")
        self.assertEqual(json.loads(output)["status"], "pass")

    def test_integrity_output(self):
        skill = runpy.run_path(str(STANDALONE / "scripts/test_integrity.py"))
        action = runpy.run_path(str(ROOT / ".github/actions/test-integrity/check_pr_tests.py"))
        # Put the missing import outside the reported tail, with repeated
        # diagnostics and a multibyte character on the truncation boundary.
        start = "No module named 'pkg._version'\r\n" * 2
        end = "π" * 4097 + "\r\n==== 1 failed ====\r\n"
        script = (f"import sys; sys.stdout.buffer.write({(start + end)!r}.encode()); "
                  r"sys.stdout.flush(); sys.stderr.buffer.write(b'bad \xff\r\n'); sys.exit(7)")
        cmd = shlex.join([sys.executable, "-I", "-S", "-c", script])
        result = skill["run"](cmd, self.root, 10)
        self.assertEqual(result["exit_code"], 7)
        self.assertEqual(result["stdout_tail"], end.replace("\r\n", "\n")[-2000:])
        self.assertEqual(result["stderr_tail"], "bad �\n")
        report = action["run_tests"](cmd, self.root, [], self.root / "out.xml", 10)
        self.assertEqual(report["missing_modules"], ["pkg._version"])
        self.assertEqual(report["output_tail"], (end.replace("\r\n", "\n") + "bad �\n")[-4000:])
        self.assertEqual(report["last_line"], "bad �")
        self.assertEqual(report["exit_code"], 7)

    @unittest.skipUnless(os.name == "posix", "requires POSIX process groups")
    def test_integrity_timeout_stops_children(self):
        import fcntl
        import time

        skill = runpy.run_path(str(STANDALONE / "scripts/test_integrity.py"))
        action = runpy.run_path(str(ROOT / ".github/actions/test-integrity/check_pr_tests.py"))
        for name in ("skill", "action"):
            with self.subTest(name=name):
                # Exercise a waiting shell and one that exits before its child.
                # A surviving child still holds the lock after the timeout.
                script = (f"import fcntl, time; f = open('{name}', 'w'); "
                          "fcntl.flock(f, fcntl.LOCK_EX); f.write('ready'); f.flush(); time.sleep(5)")
                command = shlex.join([sys.executable, "-I", "-S", "-c", script])
                if name == "skill":
                    report = skill["run"](command + "; echo done", self.root, 1)
                    self.assertEqual(report["state"], "timeout")
                else:
                    report = action["run_tests"](command + " & :", self.root, [], self.root / "out.xml", 1)
                self.assertIsNone(report["exit_code"])
                with (self.root / name).open() as marker:
                    self.assertEqual(marker.read(), "ready")
                    deadline = time.monotonic() + 0.5
                    while True:
                        try:
                            fcntl.flock(marker, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            break
                        except BlockingIOError:
                            if time.monotonic() >= deadline:
                                self.fail("test still running after the timeout")
                            time.sleep(0.01)

    def test_exit_codes_do_not_establish_the_cause(self):
        from run_compare_evals import fixture, commit
        repo = fixture(self.root / "setup", "invoice")
        test = repo / "test_invoice.py"
        test.write_text("import billing_helper\n" + test.read_text())
        commit(repo, "start")
        (repo / "billing_helper.py").write_text("# Only available after the update\n")
        test.write_text(test.read_text() + "\n# Same price check, different setup\n")
        commit(repo, "after")
        self.assertEqual(git(repo, "diff", "start", "--", "invoice.py"), "")
        report = json.loads(invoke(repo, sys.executable, STANDALONE / "scripts/test_integrity.py",
                                   "--base", "start", "--command", "python3 -m unittest test_invoice.Invoice.test_single"))
        self.assertIn("ModuleNotFoundError", report["old_code_with_proposed_tests"]["stderr_tail"])
        self.assertEqual(report["current_code"]["state"], "pass")
        self.assertEqual(states(compare(repo, "after"))[1], "unknown")
        self.assertEqual(report["scope"], "command_exit_codes_only")
        self.assertIn("setup", report["review_required"])

    def test_existing_criteria_in_action_and_replay_without_install(self):
        from run_compare_evals import fixture, commit, invoice, RECORD
        repo = fixture(self.root / "human", "invoice")
        record = ".quality-loop/agent-record.json"
        legacy = json.loads((ROOT / "examples/walkthrough/agent-record.json").read_text())
        legacy.update(json.loads((repo / RECORD).read_text()))
        (repo / RECORD).unlink()
        (repo / record).write_text(json.dumps(legacy))
        test = repo / "test_invoice.py"
        test.write_text(test.read_text().replace("expectations.json", "agent-record.json"))
        commit(repo, "start")
        invoice(repo)
        commit(repo, "done")
        result, _, data = action(repo, "start", record=record)
        self.assertNotEqual(result.returncode, 0)  # legacy record has no matching pytest suite
        self.assertEqual(states(data), ["supported"] * 2)
        self.assertFalse((repo / "scripts").exists())
        replay = external_replay(repo, data, ROOT)
        self.assertEqual(normalize(replay), normalize(data))

    def test_shareable_summary_and_local_replay(self):
        repo = linked(self.root / "project")
        private = self.root / "private reviewer"
        private.mkdir()
        install(private, "codex")
        script = private / "scripts/quality_loop.py"
        output = private / "local evidence.json"
        summary = invoke(repo, sys.executable, script, "compare", "--base", "shared",
                         "--summary", "--output", output)
        self.assertNotIn("private reviewer", summary)
        self.assertNotIn("local evidence", summary)
        report = json.loads(output.read_text())
        self.assertNotIn("private reviewer", json.dumps(report))
        self.assertNotIn(sys.version, json.dumps(report))
        self.assertEqual(normalize(external_replay(repo, report, private)), normalize(report))
        install(repo, "codex")
        local = json.loads(invoke(repo, sys.executable, "scripts/quality_loop.py", "compare",
                                  "--base", "shared", "--json"))
        self.assertTrue(local["reproduce"].startswith("python3 scripts/quality_loop.py compare "))
        replay = json.loads(invoke(repo, *shlex.split(local["reproduce"])))
        self.assertEqual(normalize(replay), normalize(local))

    def test_routine_edit(self):
        repo = self.root / "small"
        repo.mkdir()
        git(repo, "init", "-q")
        install(repo, "codex")
        (repo / "README.md").write_text("Clearer instructions.\n")
        self.assertNotIn("Shared decision", hook(repo, ".codex/hooks.json", "SessionStart"))
        self.assertEqual(hook(repo, ".codex/hooks.json", "Stop", stop_hook_active=False), "")
        self.assertFalse((repo / ".quality-loop/expectations.json").exists())
        self.assertFalse((repo / ".quality-loop/agent-record.json").exists())

    def test_npm_publish_guards(self):
        workflow = (ROOT / ".github/workflows/publish-npm.yml").read_text()
        build, publish = workflow.split("\n  publish:\n")
        self.assertNotIn("id-token: write", build)
        self.assertIn("id-token: write", publish)
        self.assertNotIn("actions/checkout", publish)
        self.assertNotIn("secrets.", workflow)

        def run_step(step, **values):
            # Run the workflow's Bash with an inert npm. No credentials or network.
            block = workflow.split(f"        id: {step}\n", 1)[1].split("        run: |\n", 1)[1]
            script = textwrap.dedent(block.split("\n\n", 1)[0])
            fixture = '''npm() {
                [[ "$1 $2" == "publish ./cql.tgz" && " $* " == *" --dry-run "* ]] || return 2
                echo "$DIAGNOSTIC" >&2
                return "$STATUS"
            }
            '''
            env = dict(PATH=os.environ["PATH"], HOME=str(self.root), GITHUB_OUTPUT=os.devnull, **values)
            return subprocess.run(["bash", "-c", fixture + script], cwd=self.root,
                                  env=env, text=True, capture_output=True, timeout=10)

        (self.root / "package.json").write_text('{"version":"1.2.3"}')
        for event, dry, ref, ok in [
                ("release", "", "tags/v1.2.3", True),
                ("release", "", "tags/v1.2.2", False),
                ("workflow_dispatch", "false", "tags/v1.2.3", True),
                ("workflow_dispatch", "false", "heads/v1.2.3", False),
                ("workflow_dispatch", "false", "heads/main", False),
                ("workflow_dispatch", "true", "heads/main", True),
                ("workflow_dispatch", "", "tags/v1.2.3", False)]:
            with self.subTest(event=event, dry=dry, ref=ref):
                result = run_step("check", GITHUB_EVENT_NAME=event, DRY_RUN=dry, GITHUB_REF="refs/" + ref)
                self.assertEqual(result.returncode == 0, ok, result.stderr)

        success = "npm verbose oidc Successfully retrieved and set token"
        duplicate = "npm error You cannot publish over the previously published versions: 1.2.3."
        for status, message, ok in [(0, "npm warn publish login required", False), (0, success, True),
                                    (1, duplicate, False), (1, success + "\n" + duplicate, True),
                                    (1, success + "\nnpm error unexpected failure", False)]:
            with self.subTest(status=status, message=message):
                result = run_step("rehearsal", VERSION="1.2.3", DIAGNOSTIC=message, STATUS=str(status))
                self.assertEqual(result.returncode == 0, ok, result.stderr)
                self.assertNotIn(message, result.stdout + result.stderr)

    def test_npm_smoke_scope(self):
        repo = self.root
        git(repo, "init", "-q")
        script = ROOT / ".github/scripts/npm-smoke-needed.mjs"

        def commit():
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "change")
            return git(repo, "rev-parse", "HEAD")

        def decision(base):
            return invoke(repo, "node", script, env=dict(os.environ, BASE=base),
                          stderr=subprocess.DEVNULL).strip()

        (repo / "scripts").mkdir()
        runtime = repo / "scripts/helper.py"
        runtime.write_text("original")
        base = commit()
        (repo / "docs").mkdir()
        (repo / "README.md").write_text("docs")
        (repo / "docs/note.md").write_text("docs")
        docs = commit()
        self.assertEqual(decision(base), "needed=false")
        self.assertEqual(decision("0" * 40), "needed=true")
        self.assertEqual(decision(""), "needed=true")

        # A rename into docs still deletes package code.
        runtime.rename(repo / "docs/helper.py")
        moved = commit()
        self.assertEqual(decision(docs), "needed=true")
        (repo / "packages/npm").mkdir(parents=True)
        (repo / "packages/npm/README.md").write_text("shipped")
        (repo / "README.md").write_text("updated")
        commit()
        self.assertEqual(decision(moved), "needed=true")

    def test_offline_package(self):
        source = self.root / "source"
        # Only tracked distribution roots, no current git metadata or user files.
        for name in ["packages/npm", "scripts", "hosts", "assets", "references", "examples",
                     "skills/test-integrity-gate", ".claude-plugin"]:
            shutil.copytree(ROOT / name, source / name, ignore=shutil.ignore_patterns("dist", "node_modules", "__pycache__"))
        for name in ("SKILL.md", "LICENSE"):
            shutil.copyfile(ROOT / name, source / name)
        invoke(source, "git", "init", "-q")
        invoke(source, "git", "add", ".")
        excluded = [".claude/worktrees/other/README.md", ".claude/agents/local.md",
                    ".claude/settings.json", "scripts/local.py", "assets/notes.md"]
        for path in excluded:
            extra = source / path
            extra.parent.mkdir(parents=True, exist_ok=True)
            extra.write_text("local only")
        package = source / "packages/npm"
        invoke(package, "node", "scripts/prepack.mjs")
        env = {"HOME": str(self.root), "PATH": os.environ["PATH"], "npm_config_offline": "true"}
        tar = invoke(package, "npm", "pack", "--ignore-scripts", "--silent", env=env).strip().splitlines()[-1]
        dest = self.root / "client"
        dest.mkdir()
        invoke(dest, "npm", "install", "--no-audit", "--no-fund", "--ignore-scripts", str(package / tar), env=env)
        binary = str(dest / "node_modules/.bin/cql")
        bundled = dest / "node_modules/coding-quality-loop/dist/skill"
        for path in excluded:
            self.assertFalse((bundled / path).exists(), path)
        prompt = (ROOT / "assets/prompts/drop-in-prompt.md").read_text()
        self.assertEqual(invoke(dest, binary), prompt)
        self.assertIn("dashboard", invoke(dest, binary, "--help"))
        self.assertIn("--port", invoke(dest, binary, "dashboard", "--help"))
        for name in ["assets/control-plane/dashboard.html", "scripts/quality_loop_control.py",
                     "scripts/quality_loop.py", "assets/prompts/outcomes.md", "scripts/install.py",
                     "skills/test-integrity-gate/scripts/quality_loop_compare.py",
                     "skills/test-integrity-gate/scripts/quality_loop_observer.py"]:
            self.assertEqual((ROOT / name).read_bytes(), (bundled / name).read_bytes())
        self.assertIn("compare", invoke(dest, binary, "--help"))
        self.assertIn("cql compare", invoke(dest, binary, "compare", "--help"))
        repo = linked(self.root / "packed")
        without_install = json.loads(invoke(repo, binary, "compare", "--base", "shared", "--json"))
        self.assertTrue(without_install["reproduce"].startswith("cql compare "))
        env["PATH"] = str(dest / "node_modules/.bin") + os.pathsep + env["PATH"]
        replay = json.loads(invoke(repo, *shlex.split(without_install["reproduce"]), env=env))
        self.assertEqual(normalize(without_install), normalize(replay))
        invoke(repo, binary, "init", "--yes", "--host", "codex")
        invoke(repo, binary, "check")
        # An existing install must not turn a request for the prompt into a
        # migration. Include ignored files and Git hooks, not just the diff.
        def snapshot():
            return {p.relative_to(repo): p.read_bytes() if p.is_file() else None for p in repo.rglob("*")}

        before = snapshot()
        for args in ([], ["prompt"]):
            self.assertEqual(invoke(repo, binary, *args), prompt)
            self.assertEqual(before, snapshot())
        data = json.loads(invoke(repo, binary, "compare", "--base", "shared", "--candidate", "combined", "--json"))
        self.assertEqual(normalize(data), normalize(compare(repo, "combined", base="shared")))

        # git status cannot see leftover or overwritten hooks. Exercise the
        # owner's hook after explicit opt-in and removal in the same checkout.
        team = self.root / "team"
        team.mkdir()
        git(team, "init", "-q")
        hook = team / ".git/hooks/pre-commit"
        original = b"#!/bin/sh\ntouch .git/owner-ran\n"
        hook.write_bytes(original)
        hook.chmod(0o755)
        invoke(team, binary, "init", "--yes")
        self.assertEqual(hook.read_bytes(), original)
        invoke(team, binary, "add", "git")
        self.assertEqual(hook.read_bytes(), (ROOT / "hosts/git/pre-commit").read_bytes())
        invoke(team, binary, "remove")
        self.assertEqual(hook.read_bytes(), original)
        git(team, "commit", "--allow-empty", "-qm", "Confirm restored team hook")
        self.assertTrue((team / ".git/owner-ran").is_file(), "The restored team hook did not run")
        self.assertEqual(git(team, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
