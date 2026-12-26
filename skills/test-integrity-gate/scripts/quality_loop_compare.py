"""Advisory comparison of native unittest observations on two committed trees.

Shared by CQL and the standalone skill. Git objects are inputs, not a checkout:
no host hooks, filters, working files or candidate-selected shell commands.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import html
from io import BytesIO
import json
import math
import os
from pathlib import Path
import platform
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time

RECORD = ".quality-loop/expectations.json"
ALLOW = ".quality-loop/allowed-commands"
OBSERVER = Path(__file__).resolve().with_name("quality_loop_observer.py")
COMMAND = re.compile(r"python3 -m unittest ([a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*)", re.ASCII)
KINDS = {"repair", "preserve", "capability", "invariant", "absence"}
UNKNOWN = "unknown"
CHOICE = "decision needed"
BAD = "contradicted"
GOOD = "supported"
CLEANUP_UNKNOWN = "cleanup unconfirmed"
INCOMPLETE = {"skipped", "error", "timeout", "runner error", "output limit", "interrupted", CLEANUP_UNKNOWN}
MAX_REPORT_BYTES = 1024 * 1024


class MissingInput(ValueError):
    """Only fixed, safe-to-print messages. No child output or local paths."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate key")
    return obj


def parse(data):
    def invalid(_):
        raise ValueError("invalid number")
    def finite(number):
        value = float(number)
        return value if math.isfinite(value) else invalid(number)
    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid, parse_float=finite)


def git(*args, data=b""):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0",
               GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(["git", *args], input=data, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, check=True, timeout=30, env=env).stdout


def resolve(name):
    return git("rev-parse", "--verify", "--end-of-options", name + "^{commit}").decode().strip()


def safe_path(path):
    return (isinstance(path, str) and all(part not in ("", ".", "..", ".git")
            for part in path.lower().split("/")) and not re.search(r"[\\:\x00-\x1f]", path))


def snapshot(revision, contents):
    """Validate every path, then fetch each missing Git blob once."""
    entries = git("ls-tree", "-rlz", "--full-tree", revision)
    paths, missing, size = {}, {}, 0
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        mode, kind, oid, length = meta.split()
        name = path.decode()
        if mode not in (b"100644", b"100755") or kind != b"blob" or not safe_path(name):
            raise ValueError("unsupported tree entry")
        size += int(length)
        if size > 64 * 1024 * 1024 or len(paths) >= 20000:
            raise ValueError("snapshot limit")
        paths[name] = oid
        if oid not in contents:
            missing[oid] = length
    if missing:
        batch = BytesIO(git("cat-file", "--batch", data=b"".join(oid + b"\n" for oid in missing)))
        for oid, length in missing.items():
            if batch.readline() != oid + b" blob " + length + b"\n":
                raise ValueError("invalid Git object")
            data = batch.read(int(length))
            if batch.read(1) != b"\n":
                raise ValueError("incomplete Git object")
            contents[oid] = data
    return {name: contents[oid] for name, oid in paths.items()}


def read_run(raw, interruption):
    """A final case inventory is required for support. Retain earlier violations."""
    lines = raw.splitlines(keepends=True)
    # The observer emits rows as arrays, then a final inventory object.
    # Even exit zero can be premature when only rows made it to disk.
    if not interruption and lines and lines[-1].startswith(b"["):
        interruption = "runner error"
    if interruption:
        result = {"state": interruption, "cases": {}}
    else:
        result = parse(lines.pop())
        if (result["state"] not in ("passed", "failed", "empty", "skipped", "error")
                or not isinstance(result["cases"], dict)):
            raise ValueError("invalid result")
        if result["state"] == "failed" and (
                type(result.get("failure_count")) is not int or type(result.get("incomplete")) is not bool):
            raise ValueError("missing failure details")
        for case in result["cases"].values():
            if case["state"] not in ("passed", "failed", "error", "skipped", "interrupted", "duplicate", "started"):
                raise ValueError("invalid case")
            case["effects"] = []
        fields = ["state", "cases"]
        if result["state"] == "failed":
            fields.extend(["failure_count", "incomplete"])
        result = {k: result[k] for k in fields}
    for line in lines:
        if interruption and (not line.endswith(b"\n") or not line.startswith(b"[")):
            break
        name, row = parse(line)
        if not present(name) or not present(row["effect"]) or type(row["passed"]) is not bool or "actual" not in row:
            raise ValueError("invalid observation")
        if interruption:
            result["cases"].setdefault(name, {"state": interruption, "effects": []})
        result["cases"][name]["effects"].append(row)
    return result


def execute(files, module, selector, observer, timeout):
    """Bound each process. The outer machine must also be disposable for untrusted code."""
    if os.name != "posix":
        return {"state": "requires POSIX process groups"}
    with tempfile.TemporaryDirectory(prefix="cql-observe-") as temp, tempfile.TemporaryFile() as out:
        root = Path(temp)
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(content)
        env = {"HOME": temp, "TMPDIR": temp, "PATH": os.defpath, "LANG": "C", "TZ": "UTC"}
        cleanup_unknown = False
        with subprocess.Popen([sys.executable, "-I", "-S", "-B", str(OBSERVER),
                               selector, module, observer],
                              cwd=temp, env=env, stdin=subprocess.DEVNULL, stdout=out,
                              stderr=subprocess.DEVNULL, start_new_session=True) as process:
            code = None
            try:
                code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                pass
            finally:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except PermissionError:
                    # The observer may have exited but left a child in the
                    # group. Never call that a clean successful run.
                    cleanup_unknown = True
                    if code is None:
                        process.kill()
        interruption = "timeout" if code is None else "runner error" if code else None
        if out.tell() > MAX_REPORT_BYTES:
            interruption = "output limit"
        out.seek(0)
        try:
            result = read_run(out.read(MAX_REPORT_BYTES), interruption)
        except (ValueError, KeyError, TypeError, IndexError, RecursionError):
            return {"state": "invalid output"}
        if cleanup_unknown:
            result["state"] = CLEANUP_UNKNOWN
            for case in result["cases"].values():
                if case["state"] in ("passed", "failed"):
                    case["state"] = CLEANUP_UNKNOWN
        return result


def observer_matches(selector, paths):
    # A package or method can itself start with test_. Resolve the module
    # on the trusted tree, leaving at most a class and method as suffix.
    parts = selector.split(".")
    matches = []
    for i in range(max(1, len(parts) - 2), len(parts) + 1):
        path = "/".join(parts[:i]) + ".py"
        if parts[i - 1].startswith("test_") and path in paths:
            matches.append((".".join(parts[:i]), path))
    return matches


def package_files(observer):
    return {(parent / "__init__.py").as_posix() for parent in Path(observer).parents}


def run(files, reference, inputs, command, timeout):
    """Execute only a fixed runner and a dotted selector permitted on the trusted ref."""
    match = COMMAND.fullmatch(command)
    if not match or command not in reference.get(ALLOW, b"").decode().splitlines():
        return {"state": "not an allowed unittest selector"}
    selector = match.group(1)
    matches = observer_matches(selector, reference)
    if not matches:
        return {"state": "observer unavailable"}
    if len(matches) > 1:
        return {"state": "ambiguous observer module"}
    module, observer = matches[0]
    # Overlay a separately approved new probe on both builds. An edit/removal
    # in the candidate is never silently substituted for a trusted observer.
    pinned = {*inputs, observer}
    for init in package_files(observer):
        if init in reference or init in files:
            pinned.add(init)
    if any(p not in reference for p in pinned):
        return {"state": "observer package changed"}
    start = time.monotonic()
    clean = {p: v for p, v in files.items() if not p.endswith((".pyc", ".pyo"))}
    clean.update({p: reference[p] for p in pinned})
    try:
        result = execute(clean, module, selector, observer, timeout)
    except OSError:
        # A local file or process error belongs to this run, not the batch.
        result = {"state": "runner error"}
    result.update(observer=observer, observer_sha256=digest(reference[observer]),
                  inputs={p: digest(reference[p]) for p in sorted(pinned)},
                  duration_ms=round(1000 * (time.monotonic() - start)))
    return result


def same(a, b):
    # JSON booleans must never match numeric counts (True == 1 in Python).
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def present(value):
    return isinstance(value, str) and bool(value.strip())


def evidence(run, check):
    """A command can fail while a different, completed subtest still tells us something."""
    missing = {"valid": False, "reason": run["state"]}
    case = run.get("cases", {}).get(check["case"])
    if not case:
        if "cases" in run and run["state"] != "timeout":
            missing["reason"] = "case unavailable or not run"
        return missing
    rows = [o for o in case["effects"] if o["effect"] == check["effect"]]
    if case["state"] == "duplicate" or len(rows) > 1:
        return {"valid": False, "reason": "use a unique case and effect for each observation",
                "possible_violation": any(not row["passed"] and not same(row["actual"], check["want"])
                                          for row in rows),
                "readings": [row["actual"] for row in rows]}
    if case["state"] not in {"passed", "failed"} | INCOMPLETE:
        return {"valid": False, "reason": "case " + case["state"]}
    if not rows:
        return {"valid": False, "reason": "missing observation"}
    row = rows[0]
    matched = same(row["actual"], check["want"])
    if row["passed"] is not matched:
        return {"valid": False, "reason": "native assertion and observation disagree"}
    proof = {"valid": True, "actual": row["actual"], "matched": matched}
    # Optional, predeclared context makes conditional observations readable.
    # A missing fact can withhold support, never erase a counterexample.
    if check.get("facts"):
        supplied = row.get("facts")
        facts = supplied if isinstance(supplied, dict) else {}
        proof["facts"] = {key: facts[key] for key in check["facts"] if key in facts}
        if len(proof["facts"]) != len(check["facts"]):
            proof["incomplete"] = "missing observation context"
            if matched:
                proof.update(valid=False, reason=proof["incomplete"])
    if case["state"] in INCOMPLETE:
        # Do not lose a completed receiver violation when a later step breaks.
        # An incomplete case can never establish support, including a repair.
        proof["incomplete"] = case["state"]
        if matched:
            proof.update(valid=False, reason="case " + case["state"])
    if check["want"] == []:
        # A witnessed event is a counterexample even if the window was truncated.
        if (not isinstance(row["actual"], list)
                or not all(type(t) is int and t >= 0 for t in row["actual"])):
            return dict(proof, valid=False, possible_violation=bool(row["actual"]),
                        reason="invalid event stream, expected integer milliseconds")
        through = check.get("through_ms")
        window = row.get("window_ms")
        control = row.get("control")
        proof.update(window_ms=window, drained=row.get("drained"), control=control)
        if matched and not (type(through) is int and through > 0 and type(window) is int
                            and window >= through and row.get("drained") is True
                            and isinstance(control, list) and control
                            and all(type(t) is int and 0 <= t <= window for t in control)):
            proof.update(valid=False, reason="missing positive control, drain or observation window")
    return proof


def collect(runs, command, check):
    """Retain disagreements when a required suite and a focused case overlap."""
    answer = evidence(runs.get(command, {"state": "no observation command"}), check)
    conflicts = []
    for other, run in runs.items():
        if other == command or check["case"] not in run.get("cases", {}):
            continue
        peer = evidence(run, check)
        if not same(peer, answer):
            conflicts.append({"command": other, **peer})
    if conflicts:
        suspect = any(p.get("possible_violation") or p.get("matched") is False
                      for p in [answer, *conflicts])
        answer.update(valid=False, reason="inconsistent observations", conflicts=conflicts,
                      possible_violation=suspect)
    return answer


def observe(check, kind, before, after, cmd):
    old, new = collect(before, cmd, check), collect(after, cmd, check)
    result = {k: check[k] for k in ("case", "effect", "want", "was", "through_ms") if k in check}
    result.update(base=old, candidate=new)
    if new["valid"] and not new["matched"]:
        state, reason = BAD, "candidate violates the example"
    elif not new["valid"]:
        state, reason = UNKNOWN, new["reason"]
        if new.get("possible_violation"):
            reason += " (possible violation)"
    elif kind in ("repair", "preserve") and not old["valid"]:
        state, reason = UNKNOWN, "base: " + old["reason"]
    elif kind == "preserve" and not old["matched"]:
        state, reason = BAD, "base does not satisfy the agreed rule"
    elif kind == "repair" and old.get("incomplete"):
        state, reason = UNKNOWN, "base: " + old["incomplete"]
    elif kind == "repair" and (old["matched"] or "was" not in check
                               or not same(old["actual"], check["was"])):
        state, reason = UNKNOWN, "intended failure absent on base"
    else:
        state, reason = GOOD, {"preserve": "both versions", "repair": "intended failure corrected"}.get(
            kind, "candidate only")
    return dict(result, state=state, reason=reason)


def assess(ac, contract, before, after, changed):
    if not isinstance(ac, dict):
        ac = {"criterion": ac}
    kind = ac.get("kind") if present(ac.get("kind")) else None
    claim = {"criterion": ac.get("criterion"), "kind": kind,
             "source": ac.get("source", contract.get("source")),
             "authority": ac.get("authority", contract.get("authority")),
             "command": ac.get("proving_command"), "observations": []}
    for field in ("why", "domain", "choice", "example"):
        if present(ac.get(field)):
            claim[field] = ac[field]
    if not present(claim["criterion"]):
        return dict(claim, state=UNKNOWN, reason="missing criterion")
    if (kind == "judgment" and claim["authority"] == "owner" and present(claim["source"])
            and present(ac.get("decision")) and present(ac.get("evidence")) and not changed):
        return dict(claim, state=GOOD, decision=ac["decision"], evidence=ac["evidence"],
                    reason="owner decision on record")
    proposed = claim["authority"] in ("inferred", "retrospective")
    if kind == "judgment" or proposed:
        claim.update(state=CHOICE, reason=ac.get("choice") or "confirm this interpretation")
        if kind == "judgment":
            return claim
    elif claim["authority"] != "owner" or not present(claim["source"]):
        return dict(claim, state=UNKNOWN, reason="no pinned owner decision")
    checks = ac.get("observations")
    if (kind not in KINDS or not present(claim["command"]) or not isinstance(checks, list) or not checks
            or (kind == "invariant" and not present(ac.get("domain")))):
        if proposed:
            return claim
        return dict(claim, state=UNKNOWN, reason="supply typed observations and the agreed domain")
    for check in checks:
        if (not isinstance(check, dict) or not present(check.get("effect"))
                or not present(check.get("case")) or "want" not in check
                or not isinstance(check.get("facts", []), list)
                or not all(present(key) for key in check.get("facts", []))
                or ("through_ms" in check and (type(check["through_ms"]) is not int or check["through_ms"] < 1))
                or (kind == "absence" and check["want"] != [])):
            claim["observations"].append({"state": UNKNOWN, "reason": "invalid observation"})
            continue
        observation = observe(check, kind, before, after, claim["command"])
        if proposed and observation["state"] != UNKNOWN:
            observation.update(state=CHOICE, reason="proposed expectation needs confirmation")
        elif changed and observation["state"] == GOOD:
            observation.update(state=UNKNOWN, reason="check or decision changed; review pinned reference")
        claim["observations"].append(observation)
    if proposed:
        return claim
    decisive = min(claim["observations"], key=lambda o: [BAD, UNKNOWN, GOOD].index(o["state"]))
    state, reason = decisive["state"], decisive["reason"]
    return dict(claim, state=state, reason=reason)


def base_complete(result, claims):
    """An explicitly required base run may be red only for expected repairs."""
    if result["state"] != "failed":
        return result["state"] == "passed"
    failures = [(name, row["effect"]) for name, case in result["cases"].items()
                for row in case["effects"] if not row["passed"]]
    expected = {(obs["case"], obs["effect"]) for claim in claims
                if claim["kind"] == "repair" and claim["authority"] == "owner"
                for obs in claim["observations"] if obs.get("base", {}).get("valid")
                and not obs["base"].get("incomplete")
                and "was" in obs and same(obs["base"]["actual"], obs["was"])
                and not obs["base"]["matched"]}
    return (bool(failures) and not result.get("incomplete")
            and len(failures) == result.get("failure_count") and set(failures) <= expected)


def compare(base, candidates, reference, record, timeout):
    if not safe_path(record) or not 1 <= timeout <= 120:
        raise ValueError("invalid record or timeout")
    base = resolve(base)
    ref = resolve(reference) if reference else base
    # Share immutable contents of the trusted and base trees for this invocation.
    shared = {}
    trusted = snapshot(ref, shared)
    original = trusted if ref == base else snapshot(base, shared)
    if record not in trusted:
        raise MissingInput("no agreement on the trusted revision; select --record or pin a decision")
    contract = parse(trusted[record])
    fixtures = contract.get("fixtures", [])
    if not isinstance(fixtures, list) or not all(safe_path(p) and p in trusted for p in fixtures):
        raise MissingInput("fixture unavailable on the trusted revision")
    inputs = [record, *fixtures]
    criteria = contract["acceptance_criteria"]
    if not isinstance(criteria, list) or not criteria or len(criteria) > 100:
        raise ValueError("expected one to 100 criteria")
    required = contract.get("required_commands", [])
    if not isinstance(required, list) or not all(present(cmd) for cmd in required):
        raise ValueError("invalid required commands")
    commands = list(dict.fromkeys(required + [
        ac["proving_command"] for ac in criteria if isinstance(ac, dict)
        and present(ac.get("proving_command"))]))
    if len(commands) > 32 or not 1 <= len(candidates) <= 32:
        raise ValueError("batch limit")
    runs = {}
    output = {
        "schema": "cql.compare.v1", "advisory": True, "base": base, "reference": ref,
        "record": record, "decision_sha256": digest(trusted[record]),
        "goal": contract.get("goal"), "source": contract.get("source"), "why": contract.get("why"),
        "environment": {"python": platform.python_version(), "system": sys.platform,
                        "build_sha256": digest((sys.version + "\n" + platform.platform()).encode()),
                        "adapter_sha256": digest(OBSERVER.read_bytes()),
                        "reader_sha256": digest(Path(__file__).read_bytes()), "timeout": timeout},
        "runs": runs, "comparisons": [],
    }
    if ref != base:
        paths = original.keys() | trusted.keys()
        pinned = {*inputs, ALLOW}
        for cmd in commands:
            match = COMMAND.fullmatch(cmd)
            if match:
                for _, observer in observer_matches(match.group(1), paths):
                    pinned.update({observer, *package_files(observer)})
        changes = sorted(p for p in pinned if original.get(p) != trusted.get(p))
        output["reference_changes"] = changes
        if record in changes and record in original:
            # List old labels, without inferring which new rule replaces
            # which. Reordering is harmless. Count duplicates separately.
            previous = parse(original[record]).get("acceptance_criteria", [])
            if not isinstance(previous, list) or len(previous) > 100:
                raise MissingInput("check the earlier agreement before replacing it")
            remaining = Counter(json.dumps(row, sort_keys=True) for row in criteria)
            output["revised_or_removed"] = []
            for index, row in enumerate(previous, 1):
                key = json.dumps(row, sort_keys=True)
                remaining[key] -= 1
                if remaining[key] < 0:
                    label = row.get("criterion") if isinstance(row, dict) else row
                    output["revised_or_removed"].append(label if present(label) else f"Criterion {index}")
        # A first observer may be supplied for a human PR. Replacing an
        # existing input of an agreed decision needs a scoped explanation.
        if record in original and any(p in original for p in changes):
            amendment = contract.get("amendment", {})
            if (not isinstance(amendment, dict) or not all(present(amendment.get(key))
                    for key in ("scope", "why", "source")) or amendment.get("replaces") != base):
                return dict(output, state=UNKNOWN, reason="changed reference needs an amendment naming "
                            "the base, scope, source and reason")
    if isinstance(contract.get("amendment"), dict):
        output["amendment"] = {k: v for k, v in contract["amendment"].items()
                               if k in ("scope", "why", "source", "replaces") and present(v)}
    seen = set()
    for index, candidate in enumerate(candidates):
        revision = None
        try:
            revision = resolve(candidate)
            if revision in seen:
                continue
            seen.add(revision)
            # A shallow copy keeps candidate-only blobs out of the shared set.
            files = snapshot(revision, shared.copy())
        except (ValueError, OSError, subprocess.SubprocessError):
            output["comparisons"].append({"candidate": revision, "state": UNKNOWN, "claims": [],
                                          "reason": f"candidate {index + 1} unavailable or unsupported"})
            continue
        if files == original or files == trusted:
            output["comparisons"].append({"candidate": revision, "state": UNKNOWN,
                                          "reason": "empty diff" if files == original else
                                          "candidate cannot be its own reference", "claims": []})
            continue
        for sha, tree in [(base, original), (revision, files)]:
            if sha not in runs:
                runs[sha] = {cmd: run(tree, trusted, inputs, cmd, timeout) for cmd in commands}
        old, new = runs[base], runs[revision]
        def drift(path):
            # A new probe can live only in a separate trusted reference.
            return files.get(path) not in (original.get(path), trusted.get(path))
        pinned = {p for result in new.values() for p in result.get("inputs", {})}
        differences = {p for p in pinned.union(inputs, {ALLOW}) if drift(p)}
        claims = []
        for ac in criteria:
            cmd = ac.get("proving_command") if isinstance(ac, dict) else None
            touched = present(cmd) and differences.intersection(new.get(cmd, {}).get("inputs", {}))
            claims.append(assess(ac, contract, old, new, touched or record in differences or ALLOW in differences))
        issues = [cmd for cmd in commands if new[cmd]["state"] != "passed"]
        base_issues = [cmd for cmd in commands if cmd in required and not base_complete(old[cmd], claims)]
        states = {c["state"] for c in claims}
        if issues or base_issues or differences:
            states.add(UNKNOWN)
        state = next(s for s in (BAD, UNKNOWN, CHOICE, GOOD) if s in states)
        output["comparisons"].append({"candidate": revision, "state": state, "claims": claims,
                                      "changed_reference_files": sorted(differences),
                                      "incomplete_base_commands": base_issues,
                                      "incomplete_commands": issues})
        del files, tree  # release candidate bytes before loading the next revision
    # Expose structured evidence under each observation. Omit unselected test
    # values and arbitrary diagnostics from the runner inventory.
    named = {o["case"] for item in output["comparisons"] for c in item["claims"]
             for o in c["observations"] if "case" in o}
    for commands_run in runs.values():
        for result in commands_run.values():
            cases = result.get("cases", {})
            result["case_count"] = len(cases)
            result["cases"] = {k: v["state"] for k, v in cases.items() if k in named}
    return redact(output)


def public_value(value):
    """Expose small numeric examples only. Text payloads and objects stay private."""
    if value is None or type(value) in (int, bool, float):
        return value
    if isinstance(value, str) and re.fullmatch(r"-?\d{1,8}\.\d{1,8}", value):
        return value
    if isinstance(value, list) and len(value) <= 64:
        return [public_value(v) for v in value]
    return "[redacted]"


def redact(report):
    for group in report["comparisons"]:
        for claim in group["claims"]:
            for example in claim["observations"]:
                for key in ("want", "was"):
                    if key in example:
                        example[key] = public_value(example[key])
                for side in ("base", "candidate"):
                    seen = example.get(side, {})
                    for item in [seen, *seen.get("conflicts", [])]:
                        for key, value in item.get("facts", {}).items():
                            item["facts"][key] = public_value(value)
                        for field in ("actual", "control", "window_ms", "drained", "readings"):
                            if field in item:
                                item[field] = public_value(item[field])
    return report


def reading(value):
    if "readings" in value:
        return f"repeated {value['readings']}"
    return value.get("actual", "unobserved")


def render(report):
    lines = ["CQL shadow · advisory only · legacy gates separate",
             str(report.get("goal") or "Review the pinned decision")]
    for path in report.get("reference_changes", []):
        lines.append(f"Base to reference · {path}")
    for label in report.get("revised_or_removed", []):
        lines.append(f"Previous criterion revised or removed · {label}")
    if report.get("reason"):
        return "\n".join(lines + ["unknown · " + report["reason"]])
    base, ref = report["base"], report["reference"]
    lines.append(f"Decision · {report['record']} @ {ref[:9]}")
    if present(report.get("why")):
        lines.append(report["why"])
    if report.get("amendment"):
        lines.append("Amendment · " + json.dumps(report["amendment"]))
    for comparison in report["comparisons"]:
        rev = comparison["candidate"] or "?"
        lines.append(f"{base[:9]} → {rev[:9]} · {comparison['state']}")
        if comparison.get("reason"):
            lines.append(comparison["reason"])
        if (comparison["state"] == UNKNOWN and report["runs"].get(rev)
                and comparison.get("incomplete_commands") == []):
            lines.append("  All selected candidate commands passed. Evidence is still incomplete.")
        for claim in sorted(comparison["claims"], key=lambda c: [BAD, UNKNOWN, GOOD, CHOICE].index(c["state"])):
            note = "" if claim["state"] == GOOD else " · " + str(claim["reason"])
            lines.append(f"  {claim['state']} · {claim['kind'] or 'untyped'} · {claim['criterion']}{note}")
            if claim.get("example") and claim["state"] != GOOD:
                lines.append("    " + claim["example"])
            if "decision" in claim:
                lines.append(f"    Owner chose {claim['decision']} · {claim['evidence']}")
            for o in claim["observations"]:
                if "candidate" not in o:
                    continue
                single_control = claim["kind"] == "preserve" and len(claim["observations"]) == 1
                if (o["state"] != GOOD or claim["kind"] in ("absence", "repair")
                        or single_control or o["candidate"].get("facts")):
                    values = [reading(v) for v in (o["base"], o["candidate"])]
                    line = f"    {o['effect']}: {values[0]} → {values[1]} (want {o['want']})"
                    if o["candidate"].get("window_ms") is not None:
                        line += f" through {o['candidate']['window_ms']} ms"
                    lines.append(line)
                    old, new = (o[side].get("facts", {}) for side in ("base", "candidate"))
                    for key in dict.fromkeys([*old, *new]):
                        lines.append(f"    {key}: {old.get(key, 'unobserved')} → {new.get(key, 'unobserved')}")
                    for side in ("base", "candidate"):
                        for peer in o[side].get("conflicts", []):
                            lines.append(f"    {side} disagreed in {peer['command']} · {reading(peer)}")
        for path in comparison.get("changed_reference_files", []):
            lines.append(f"  Review change to pinned input: {path}")
        for cmd in comparison.get("incomplete_base_commands", []):
            lines.append(f"  base {report['runs'][base][cmd]['state']} · {cmd}")
        for cmd in comparison.get("incomplete_commands", []):
            lines.append(f"  {report['runs'][rev][cmd]['state']} · {cmd}")
        next_step = {
            BAD: "Inspect the counterexample and correct the candidate or agree a scoped change.",
            UNKNOWN: "Restore missing evidence and rerun on a nonempty committed change.",
            CHOICE: "Resolve the open choice with the owner.",
            GOOD: "Check remaining risks and the separate legacy verdict."
        }[comparison["state"]]
        if comparison["state"] == UNKNOWN:
            gap = next((o for c in comparison["claims"] for o in c["observations"]
                        if o["state"] == UNKNOWN and "case" in o), None)
            if gap:
                next_step = f"Check {gap['effect']} in {gap['case']} and replay."
        suspect = next((o for c in comparison["claims"] for o in c["observations"]
                        if o.get("candidate", {}).get("possible_violation")), None)
        if suspect:
            evidence_row = suspect["candidate"]
            detail = "conflicting" if "readings" in evidence_row or "conflicts" in evidence_row else "unexpected"
            conflict = f"Inspect {detail} {suspect['effect']} readings in {suspect['case']}."
            next_step = next_step + " " + conflict if comparison["state"] == BAD else conflict
        lines.append("Next · " + next_step)
    return "\n".join(lines)


def replay(report, standalone):
    # Shared reports must not print the reviewer's checkout path. An
    # external runner never falls back to code in the candidate project.
    script = "scripts/quality_loop_compare.py" if standalone else "scripts/quality_loop.py"
    if not standalone and os.environ.get("CQL_NPM_CLI") == "1":
        prefix = "cql"
    elif Path(sys.argv[0]).absolute() == Path.cwd() / script:
        prefix = "python3 " + script
    else:
        prefix = 'python3 "${CQL_ROOT:?Set CQL_ROOT to the trusted skill directory}/' + script + '"'
    args = []
    if not standalone:
        args.append("compare")
    args.extend(["--base", report["base"], "--record", report["record"],
                 "--reference", report["reference"], "--timeout", str(report["environment"]["timeout"])])
    for item in report["comparisons"]:
        if item["candidate"] is None:
            return "Resolve each missing candidate commit and retry."
        args.extend(["--candidate", item["candidate"]])
    return prefix + " " + shlex.join(args + ["--json"])


def main(argv=None):
    standalone = Path(sys.argv[0]).name == "quality_loop_compare.py"
    prog = "cql" if os.environ.get("CQL_NPM_CLI") == "1" else "python3 scripts/quality_loop.py"
    parser = argparse.ArgumentParser(
        prog="python3 scripts/quality_loop_compare.py" if standalone else prog + " compare",
        description="Compare committed outcomes in shadow mode.")
    parser.add_argument("--base", required=True, help="Trusted base commit, normally the merge target")
    parser.add_argument("--candidate", action="append", help="Commit to observe (repeatable, default HEAD)")
    parser.add_argument("--reference", help="Explicit trusted decision and observer commit (default base)")
    parser.add_argument("--record", default=RECORD, help="Repository path on the trusted commit")
    parser.add_argument("--timeout", type=int, default=10, help="Per command in seconds (1–120)")
    parser.add_argument("--output", type=Path, help="Write evidence to a new JSON file")
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--json", action="store_true", help="Print the machine result")
    formats.add_argument("--summary", action="store_true", help="Print a GitHub job summary with evidence")
    args = parser.parse_args(argv)
    try:
        report = compare(args.base, args.candidate or ["HEAD"], args.reference, args.record, args.timeout)
        if report["comparisons"]:
            report["reproduce"] = replay(report, standalone)
    except (ValueError, TypeError, KeyError, AttributeError, OSError, subprocess.SubprocessError, RecursionError) as exc:
        report = {"schema": "cql.compare.v1", "advisory": True, "state": UNKNOWN,
                  "reason": str(exc) if isinstance(exc, MissingInput) else
                  "check commits, trusted decision, amendments, observer and supported snapshot limits"}
    encoded = json.dumps(report, indent=2, allow_nan=False)
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(encoded + "\n")
        except OSError:
            parser.error("cannot create evidence file; choose a new writable path")
    if args.json:
        print(encoded)
        return 0
    summary = render(report)
    if args.output:
        summary += "\nEvidence · saved to the requested JSON file"
    if "reproduce" in report:
        summary += "\nReplay · " + report["reproduce"]
    if args.summary:
        print("### CQL outcome comparison\n\n<pre>" + html.escape(summary) + "</pre>")
        details = html.escape(encoded)
        if len(details) < 750000:
            print("\n<details><summary>Evidence (JSON)</summary>\n\n<pre>" + details + "</pre></details>")
        else:
            print("\nEvidence exceeds the summary limit. Replay locally for JSON.")
    else:
        print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
