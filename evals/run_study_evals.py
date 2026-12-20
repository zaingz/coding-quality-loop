"""Only plumbing controls. No fixture is a review, a participant or a study result."""
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench/comparison"))
import study


def write(path, data):
    path.write_text(json.dumps(data))


class StudyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "study"

    def test_frozen_sample_without_inputs_cannot_advance(self):
        cases, key = study.cohort()
        self.assertEqual(len(cases), 12)
        self.assertEqual(len({r["repo"] for r in key.values()}), 5)
        status = study.prepare(self.directory, None)
        self.assertEqual(status, {"drafts": 12, "pinned_diffs": 0, "decision": "defer"})
        for file in (self.directory / "drafts").glob("*.json"):
            self.assertFalse(study.LEAK.search(file.read_text()))
            self.assertFalse(set(study.read(file)) & {"decision", "category", "reason", "source"})
        with self.assertRaisesRegex(ValueError, "lack patches"):
            study.assign(self.directory, 1, ["r1", "r2", "r3"])

    def test_thresholds(self):
        def assess(gains, losses, secs=119, multiple=True, n=12):
            rows = []
            for i in range(n):
                rows.append({"repo": str(i if multiple else 0),
                             "template": {"seconds": 90, "correct": i >= gains},
                             "manual": {"seconds": 90 + secs, "correct": i < n - losses}})
            return study.paired(rows, "manual")["threshold_met"]
        self.assertTrue(assess(2, 0))
        self.assertTrue(assess(3, 1))
        self.assertFalse(assess(2, 1))
        self.assertFalse(assess(4, 2))
        self.assertFalse(assess(2, 0, secs=120))
        self.assertFalse(assess(2, 0, multiple=False))
        self.assertFalse(assess(2, 0, n=11))
        self.assertFalse(assess(0, 0))

    def test_isolated_plumbing(self):
        # Replace the entire cohort with abstract inputs. Discard every file.
        d = self.directory
        cases, key = {}, {}
        patches = d.parent / "patches"
        patches.mkdir()
        for i in range(12):
            name = str(i)
            (patches / (name + ".diff")).write_bytes(b"fixture")
            cases[name] = dict(request=name, context="fixture", example="input", ci="local",
                               patch_sha256=study.checksum(b"fixture"))
            key[name] = dict(repo=name, decision="hold", reason="fixture key")
        with patch.object(study, "cohort", return_value=(cases, key)):
            study.prepare(d, patches)
            reviewers = ["fixture1", "fixture2", "fixture3"]
            with self.assertRaises(ValueError):
                study.assign(d, 11, reviewers)
            materials = study.read(d / "materials.json")
            for row in materials.values():
                row.update(checked_by="check", native_replay="test", ci_evidence="test", pr_template="test")
                for arm in study.ARMS:
                    row[arm].update(preparer=arm, prep_sec=2, comparison="test")
                row["assisted"].update(discovery="d", replay="r", host="h", model="m", skill_version="v",
                                       prompt_file="f", tokens_in=1, tokens_out=1, duration_sec=1,
                                       cost_note="fixture", attempts=1)
            write(d / "materials.json", materials)
            with self.assertRaises(ValueError):
                study.assign(d, 11, ["fixture1"] * 3)
            with self.assertRaisesRegex(ValueError, "preregistered tool"):
                study.assign(d, 11, reviewers + ["fixture4"])
            with (patch.dict(materials["0"]["assisted"], failure="timeout", comparison="", prep_sec=900),
                  patch.dict(materials["1"]["manual"], failure="failed", comparison="")):
                write(d / "materials.json", materials)
                failed = study.assign(d, 11, reviewers)
                self.assertEqual(failed["decision"], "defer")
                self.assertEqual((failed["cases"], failed["packets"]), (12, 0))
                self.assertEqual(failed["failed_preparations"], [
                    {"case": "0", "arm": "assisted", "failure": "timeout", "prep_sec": 900},
                    {"case": "1", "arm": "manual", "failure": "failed", "prep_sec": 2}])
                argv = ["study.py", "assign", str(d), "--seed", "11", "--reviewers", *reviewers]
                with patch.object(sys, "argv", argv), patch.object(sys, "stdout", StringIO()) as output:
                    with self.assertRaises(SystemExit) as stopped:
                        study.main()
                self.assertEqual(stopped.exception.code, 2)
                self.assertEqual(json.loads(output.getvalue()), failed)
                self.assertEqual(study.read(d / "materials.json"), materials)
                self.assertFalse((d / "allocation.json").exists())
                self.assertFalse((d / "responses.json").exists())
            write(d / "materials.json", materials)
            study.assign(d, 11, reviewers)
            mapping = study.read(d / "allocation.json")["rows"]
            for r in reviewers:
                rows = [v for v in mapping.values() if v["reviewer"] == r]
                self.assertEqual({v["case"] for v in rows}, set(cases))
                self.assertEqual({arm: sum(v["arm"] == arm for v in rows) for arm in study.ARMS},
                                 dict.fromkeys(study.ARMS, 4))
            with self.assertRaises(ValueError):
                study.blind(d)
            responses = study.read(d / "responses.json")
            for row in responses.values():
                row.update(human=True, decision="merge", reason="unit test", seconds=2)
            write(d / "responses.json", responses)
            with patch.dict(key["1"], decision="merge"):
                with self.assertRaisesRegex(ValueError, "changed cohort"):
                    study.blind(d)
            original = (d / "allocation.json").read_bytes()
            changed = study.read(d / "allocation.json")
            changed["rows"][next(iter(mapping))]["arm"] = "changed"
            write(d / "allocation.json", changed)
            with self.assertRaisesRegex(ValueError, "allocation changed"):
                study.blind(d)
            (d / "allocation.json").write_bytes(original)
            study.blind(d)
            with self.assertRaises(ValueError):
                study.score(d)
            blinded = study.read(d / "blind.json")
            for row in blinded.values():
                self.assertFalse({"reviewer", "arm", "seconds"} & row.keys())
                row.update(scorer="judge", material_reason_correct=True)
            write(d / "blind.json", blinded)
            result = study.score(d)
            self.assertEqual(result["decision"], "defer")
            self.assertFalse(result["enforcement_authorized"])
            self.assertEqual(result["human_provenance"], "attested by coordinator")
            self.assertFalse(result["manual"]["threshold_met"])
            self.assertEqual(result["template"]["false_reassurance"], 12)
            self.assertIsNone(result["assisted"]["known_cost_usd"])
            self.assertEqual(result["assisted"]["unpriced"], 12)
            # Independent plumbing control. Only a third-party tool wins.
            # Its gain must not promote either comparison condition.
            extra = d.parent / "tool-control"
            study.prepare(extra, patches)
            tool = dict(preparer="tool", prep_sec=2, duration_sec=1, cost_note="test",
                        version="test", comparison="test")
            write(extra / "materials.json", {k: dict(v, tool=tool) for k, v in materials.items()})
            study.assign(extra, 11, reviewers + ["fixture4"])
            roles = study.read(extra / "allocation.json")["rows"]
            control = study.read(extra / "responses.json")
            for token, row in control.items():
                decision = "hold" if roles[token]["arm"] == "tool" else "merge"
                row.update(human=True, decision=decision, reason="unit test", seconds=2)
            write(extra / "responses.json", control)
            study.blind(extra)
            fixture = study.read(extra / "blind.json")
            for row in fixture.values():
                row.update(scorer="judge", material_reason_correct=True)
            write(extra / "blind.json", fixture)
            score = study.score(extra)
            self.assertTrue(score["tool"]["threshold_met"])
            self.assertEqual(score["decision"], "defer")
            self.assertEqual(score["eligible_comparisons"], [])
            with patch.dict(materials["1"]["assisted"], attempts=True):
                with self.assertRaisesRegex(ValueError, "attempt limit"):
                    study.validate_material(materials["1"], study.ARMS)
            with patch.dict(materials["1"]["manual"], prep_sec=1):
                write(d / "materials.json", materials)
                with self.assertRaisesRegex(ValueError, "materials changed"):
                    study.score(d)
            write(d / "materials.json", materials)
            responses[next(iter(responses))]["seconds"] = 3
            write(d / "responses.json", responses)
            with self.assertRaisesRegex(ValueError, "changed after blinding"):
                study.score(d)


if __name__ == "__main__":
    unittest.main(verbosity=2)
