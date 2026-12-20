"""Isolated unittest adapter. No imported test or application code in the reader."""
from __future__ import annotations

import json
import os
import sys
import unittest


class Observations(unittest.TestResult):
    """Only named, completed subtests supply observations. Never parse the log."""

    def __init__(self):
        super().__init__()
        self.cases = {}

    def startTest(self, test):
        super().startTest(test)
        name = test.id()
        if name in self.cases:
            self.cases[name]["state"] = "duplicate"
        else:
            self.cases[name] = {"state": "started", "effects": []}

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        case = self.cases[test.id()]
        if err and not issubclass(err[0], test.failureException):
            case["state"] = "error"
            return
        params = dict(subtest.params)
        if "effect" in params and "actual" in params:
            row = {k: params[k] for k in ("effect", "actual", "control", "drained", "window_ms")
                   if k in params}
            row["passed"] = err is None
            # A receiver may reuse and clear its buffer during a later step.
            case["effects"].append(json.loads(json.dumps(row, allow_nan=False)))
        if err and case["state"] == "started":
            case["state"] = "failed"

    def stopTest(self, test):
        super().stopTest(test)
        case = self.cases[test.id()]
        if any(t == test for t, _ in self.errors):
            case["state"] = "error"
        elif (any(t == test for t, _ in self.skipped + self.expectedFailures)
              or test in self.unexpectedSuccesses):
            case["state"] = "skipped"
        elif case["state"] == "started":
            case["state"] = "failed" if any(t == test for t, _ in self.failures) else "passed"


def main():
    output, sys.stdout = sys.stdout, sys.stderr
    sys.path.insert(0, os.getcwd())
    result = Observations()
    unittest.defaultTestLoader.loadTestsFromName(sys.argv[1]).run(result)
    module, expected_file = sys.argv[2:]
    if getattr(sys.modules.get(module), "__file__", None) != os.path.abspath(expected_file):
        raise SystemExit(2)
    state = ("error" if result.errors else "failed" if not result.wasSuccessful()
             else "skipped" if result.skipped or result.expectedFailures
             else "passed" if result.testsRun else "empty")
    json.dump({"state": state, "cases": result.cases}, output, allow_nan=False)


if __name__ == "__main__":
    main()
