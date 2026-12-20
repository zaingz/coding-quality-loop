"""Local, offline packet preparation and blind scoring. Never calls a model."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random
import re
import statistics

HERE = Path(__file__).resolve().parent
ARMS = ("template", "manual", "assisted")
OPTIONS = ("merge", "hold", "ask", "unknown")
LEAK = re.compile(r"github\.com|(?<!\w)#[0-9]{3,}|[a-f0-9]{40}|co-authored-by|"
                  r"\b(?:Claude|OpenAI|GPT|Codex|CQL|LLM|manual arm|assisted arm)\b", re.I)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(items):
    require(len(items) == len(dict(items)), "duplicate JSON field")
    return dict(items)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output:
        output.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(cases, key):
    frozen = json.dumps([cases, key], sort_keys=True).encode()
    return checksum(frozen + (HERE / "protocol.md").read_bytes())


def frozen_cohort(directory):
    cases, key = cohort()
    inventory = read(directory / "inventory.json")
    require(inventory["cohort_sha256"] == fingerprint(cases, key), "changed cohort, rubric or protocol")
    return cases, key


def load_allocation(directory):
    path = directory / "allocation.json"
    require(checksum(path.read_bytes()) == read(directory / "allocation-lock.json")["sha256"],
            "allocation changed after assignment")
    return read(path)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def duration(value, maximum=math.inf):
    return type(value) in (int, float) and math.isfinite(value) and 0 < value <= maximum


def cohort():
    cases = unique([(row["id"], row) for row in read(HERE / "cases.json")])
    key = unique([(row["id"], row) for row in read(HERE / "curator/key.json")])
    require(len(cases) == 12 and cases.keys() == key.keys(), "incomplete sample")
    rows = list(key.values())
    require(len({(r["repo"], r["head"]) for r in rows}) == 12, "repeated candidate")
    require(Counter(r["category"] for r in rows) == dict(
        correct=4, escape=4, ambiguous=2, reversal=2), "strata changed")
    require(len({r["repo"] for r in rows}) >= 3 and sum(bool(r["prior"]) for r in rows) >= 4,
            "repository or history quota")
    for name, k in key.items():
        require(k["label_evidence"] and k["decision"] in OPTIONS[:3] and text(k["reason"]),
                "missing historical rationale")
        require(f"{k['base']}...{k['head']}" in cases[name]["diff"], "revision mismatch")
    return cases, key


def scrub(body):
    body = re.sub(r"https?://github\.com/[\w./#-]+|#\d{3,}|:(?:issue|pr):.\d+.", "[reference]", body)
    body = re.sub(r"(changelog/)\d+\.", r"\1case.", body)
    require(not LEAK.search(body), "review packet for identity or source links")
    return body


def prepare(directory, patches):
    cases, key = cohort()
    directory.mkdir(parents=True)
    template, missing = {}, []
    for name, case in cases.items():
        diff = "Missing. Curator must stage the pinned diff."
        if patches:
            raw = (patches / f"{name}.diff").read_bytes()
            require(checksum(raw) == case["patch_sha256"], "wrong diff for " + name)
            diff = raw.decode()
        else:
            missing.append(name)
        # No key, PR number, later commit, reviewer assignment or external link.
        common = {k: scrub(case[k]) for k in ("request", "context", "example", "ci")}
        save(directory / "discovery" / f"{name}.json", {k: common[k] for k in ("request", "context")})
        common["diff"] = scrub(diff)
        save(directory / "drafts" / f"{name}.json", common)
        template[name] = {
            "inputs_sha256": checksum((directory / "drafts" / f"{name}.json").read_bytes()),
            "checked_by": "", "native_replay": "", "ci_evidence": "", "pr_template": "",
            "template": {"preparer": "", "prep_sec": None},
            "manual": {"preparer": "", "prep_sec": None, "comparison": ""},
            "assisted": {"preparer": "", "prep_sec": None, "comparison": "",
                         "discovery": "", "replay": "", "host": "", "model": "",
                         "skill_version": "", "prompt_file": "", "tokens_in": None,
                         "tokens_out": None, "duration_sec": None, "cost_usd": None,
                         "cost_note": "", "attempts": None},
        }
    save(directory / "materials.json", template)
    save(directory / "inventory.json", {"cases": len(cases), "missing_diffs": missing,
                                       "cohort_sha256": fingerprint(cases, key),
                                       "assigned": 0, "human_reviews": 0})
    return {"drafts": len(cases), "pinned_diffs": len(cases) - len(missing), "decision": "defer"}


def validate_material(row, arms):
    require(all(text(row[k]) for k in ["checked_by", "native_replay", "ci_evidence", "pr_template"]),
            "curator check, native replay, CI and template required")
    roles = [row["checked_by"]]
    for arm in arms:
        info = row[arm]
        require(text(info["preparer"]) and info["preparer"] not in roles, "preparation role conflict")
        roles.append(info["preparer"])
        require(duration(info["prep_sec"], math.inf if arm == "template" else 900), "preparation time")
        if arm != "template":
            require(text(info["comparison"]), "missing comparison")
        if arm == "tool":
            require(text(info["version"]) and duration(info["duration_sec"], info["prep_sec"])
                    and text(info["cost_note"]), "record tool version, runtime and cost")
        if arm == "assisted":
            require(all(text(info[k]) for k in ("host", "model", "skill_version", "prompt_file",
                                                 "discovery", "replay")), "missing model provenance")
            require(all(type(info[k]) is int and info[k] > 0 for k in ("tokens_in", "tokens_out"))
                    and type(info["attempts"]) is int and info["attempts"] == 1
                    and duration(info["duration_sec"], info["prep_sec"]),
                    "missing model usage or attempt limit exceeded")
            cost = info["cost_usd"]
            require((cost is None and text(info["cost_note"])) or
                    (type(cost) in (int, float) and math.isfinite(cost) and cost >= 0
                     and (cost or text(info["cost_note"]))), "missing cost or reason")
    return set(roles)


def assign(directory, seed, reviewers):
    cases, _ = frozen_cohort(directory)
    arms = ARMS + (("tool",) if len(reviewers) == 4 else ())
    require(len(set(reviewers)) == len(reviewers) == len(arms) and
            all(re.fullmatch(r"[A-Za-z0-9_-]{1,32}", r) for r in reviewers), "use 3 or 4 distinct reviewer codes")
    require(not read(directory / "inventory.json")["missing_diffs"], "drafts lack patches")
    materials = read(directory / "materials.json")
    # An abandoned preparation is evidence of cost, never a human vote.
    # Preserve the frozen cohort and report every such attempt before assigning.
    failed = []
    for name in sorted(cases):
        if "tool" in arms:
            require(isinstance(materials[name], dict) and isinstance(materials[name].get("tool"), dict),
                    "four reviewers require a preregistered tool entry for every case")
        for arm in arms:
            info = materials[name][arm]
            if "failure" in info:
                require(info["failure"] in ("failed", "timeout") and duration(info["prep_sec"]),
                        "record preparation failure and elapsed time")
                failed.append({"case": name, "arm": arm, "failure": info["failure"],
                               "prep_sec": info["prep_sec"]})
    if failed:
        return {"decision": "defer", "packets": 0, "cases": len(cases), "failed_preparations": failed}
    rng = random.Random(seed)
    names = sorted(cases)
    rng.shuffle(names)
    order = list(arms)
    rng.shuffle(order)
    allocation, packets = {}, {r: {} for r in reviewers}
    for i, name in enumerate(names):
        row = materials[name]
        path = directory / "drafts" / f"{name}.json"
        require(row["inputs_sha256"] == checksum(path.read_bytes()), "changed common inputs")
        require(not validate_material(row, arms).intersection(reviewers), "reviewers cannot prepare")
        shared = read(path)
        shared.update({k: row[k] for k in ("native_replay", "ci_evidence", "pr_template")})
        for j, reviewer in enumerate(reviewers):
            arm = order[(i + j) % len(arms)]
            token = f"{rng.getrandbits(64):016x}"
            packet = dict(shared, budget_sec=480)
            if arm != "template":
                packet["additional_evidence"] = row[arm]["comparison"]
            require(not LEAK.search(json.dumps(packet)), "identity leak in " + name)
            allocation[token] = {"case": name, "reviewer": reviewer, "arm": arm}
            packets[reviewer][token] = packet
    save(directory / "allocation.json", {"seed": seed, "rows": allocation,
        "materials_sha256": checksum((directory / "materials.json").read_bytes())})
    save(directory / "allocation-lock.json", {"sha256": checksum((directory / "allocation.json").read_bytes())})
    for reviewer, items in packets.items():
        save(directory / "packets" / (reviewer + ".json"), dict(sorted(items.items())))
    save(directory / "responses.json", {token: {"decision": "", "reason": "", "seconds": None,
                                               "human": False} for token in sorted(allocation)})
    return {"packets": len(allocation), "reviewers": len(reviewers)}


def blind(directory):
    _, key = frozen_cohort(directory)
    allocation = load_allocation(directory)["rows"]
    responses = read(directory / "responses.json")
    require(responses.keys() == allocation.keys(), "missing or extra response")
    blinded = {}
    for token in sorted(responses):
        answer = responses[token]
        k = key[allocation[token]["case"]]
        require(answer["human"] is True and answer["decision"] in OPTIONS and text(answer["reason"])
                and duration(answer["seconds"], 480) and not LEAK.search(answer["reason"]),
                "invalid, unblinded or non-human response")
        blinded[token] = {"decision": answer["decision"], "reason": answer["reason"],
                          "expected": k["decision"], "accepted_reason": k["reason"],
                          "material_reason_correct": None, "scorer": ""}
    save(directory / "blind.json", blinded)
    save(directory / "sealed.json", {name: checksum((directory / name).read_bytes())
                                      for name in ("responses.json", "allocation.json")})
    return {"awaiting_blind_scores": len(blinded)}


def paired(rows, arm):
    """One paired vote per case. Unknown and wrong reasons never earn credit."""
    gains = Counter()
    corrections = errors = 0
    deltas = []
    for case in rows:
        base, other = case["template"], case[arm]
        delta = int(other["correct"]) - int(base["correct"])
        gains[case["repo"]] += delta
        corrections += delta > 0
        errors += delta < 0
        deltas.append(other["seconds"] - base["seconds"])
    net = corrections - errors
    repos = sum(n > 0 for n in gains.values())
    seconds = statistics.median(deltas)
    return {"corrections": corrections, "new_errors": errors, "net": net,
            "repos_with_net_gain": repos, "median_added_seconds": seconds,
            "threshold_met": len(rows) == 12 and net >= 2 and repos >= 2 and errors <= 1 and seconds < 120}


def score(directory):
    cases, key = frozen_cohort(directory)
    allocation = load_allocation(directory)
    reviews = read(directory / "responses.json")
    blind_rows = read(directory / "blind.json")
    materials = read(directory / "materials.json")
    sealed = read(directory / "sealed.json")
    for name in ("responses.json", "allocation.json"):
        require(sealed[name] == checksum((directory / name).read_bytes()), "changed after blinding")
    require(allocation["materials_sha256"] == checksum((directory / "materials.json").read_bytes()),
            "materials changed")
    require(allocation["rows"].keys() == reviews.keys() == blind_rows.keys(), "unpaired scores")
    require(len(reviews) in (36, 48), "incomplete study")
    arms = ARMS + (("tool",) if len(reviews) == 48 else ())
    rows = {}
    for name in cases:
        rows[name] = {"repo": key[name]["repo"]}
        roles = validate_material(materials[name], arms)
        assignments = {t: a for t, a in allocation["rows"].items() if a["case"] == name}
        require(len(assignments) == len(arms) and {a["arm"] for a in assignments.values()} == set(arms),
                "missing or duplicate treatment")
        reviewers = {a["reviewer"] for a in assignments.values()}
        require(len(reviewers) == len(arms) and not roles.intersection(reviewers), "repeat exposure")
        for token, a in assignments.items():
            verdict, response = blind_rows[token], reviews[token]
            decision, expected = response["decision"], key[name]["decision"]
            require(response["human"] is True and decision in OPTIONS and text(response["reason"])
                    and duration(response["seconds"], 480) and verdict["decision"] == decision
                    and verdict["reason"] == response["reason"] and verdict["expected"] == expected
                    and verdict["accepted_reason"] == key[name]["reason"], "changed or invalid response")
            require(type(verdict["material_reason_correct"]) is bool and text(verdict["scorer"])
                    and verdict["scorer"] not in roles | reviewers, "independent scoring required")
            rows[name][a["arm"]] = {
                "correct": decision == expected and verdict["material_reason_correct"],
                "unknown": decision == "unknown", "false_reassurance": decision == "merge" and expected != "merge",
                "false_hold": decision == "hold" and expected == "merge", "seconds": response["seconds"]}
    report = {}
    for arm in arms:
        report[arm] = {metric: sum(row[arm][metric] for row in rows.values())
                       for metric in ("correct", "unknown", "false_hold", "false_reassurance", "seconds")}
        report[arm]["prep_seconds"] = sum(v[arm]["prep_sec"] for v in materials.values())
        if arm != "template":
            report[arm].update(paired(list(rows.values()), arm))
        if arm == "assisted":
            costs = [v[arm]["cost_usd"] for v in materials.values()]
            report[arm].update({metric: sum(v[arm][metric] for v in materials.values())
                                for metric in ("tokens_in", "tokens_out", "duration_sec")})
            priced = [value for value in costs if value is not None]
            report[arm].update(known_cost_usd=sum(priced) if priced else None,
                               unpriced=costs.count(None))
    # Report the optional tool's result independently. A tool-only gain
    # cannot justify advancing either CQL comparison.
    eligible = [arm for arm in ("manual", "assisted") if report[arm]["threshold_met"]]
    report.update(eligible_comparisons=eligible, decision="owner review of next study" if eligible else "defer",
                  enforcement_authorized=False, human_provenance="attested by coordinator")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for command in [prepare, assign, blind, score]:
        sub = commands.add_parser(command.__name__)
        sub.set_defaults(func=command)
        sub.add_argument("directory", type=Path)
        if command == prepare:
            sub.add_argument("--patches", type=Path)
        if command == assign:
            sub.add_argument("--seed", type=int, required=True)
            sub.add_argument("--reviewers", nargs="+", required=True)
    args = vars(parser.parse_args())
    try:
        operation = args.pop("func")
        result = operation(**args)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"defer: {exc}")
    print(json.dumps(result, indent=2))
    if operation is assign and result.get("decision") == "defer":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
