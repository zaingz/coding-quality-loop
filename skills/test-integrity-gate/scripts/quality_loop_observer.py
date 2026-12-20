"""Isolated unittest adapter. No imported test or application code in the reader."""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
import sys
import unittest


class Observations(unittest.TestResult):
    """Only named, completed subtests supply observations. Never parse the log."""

    def __init__(self, output):
        super().__init__()
        self.cases = {}
        self.output = output

    def startTest(self, test):
        super().startTest(test)
        self.skip_count = len(self.skipped)
        name = test.id()
        if name in self.cases:
            self.cases[name]["state"] = "duplicate"
        else:
            self.cases[name] = {"state": "started"}
        # Python 3.10 defers addSubTest until after teardown. Observe the
        # end of each block on this instance, forwarding every exception
        # to unittest's own context manager for its ordinary verdict.
        native = test.subTest
        self.original = test.__dict__.get("subTest")

        @contextmanager
        def observed(*args, **params):
            with native(*args, **params) as block:
                try:
                    yield block
                except test.failureException:
                    self.record(name, params, False)
                    raise
                else:
                    self.record(name, params, True)

        test.subTest = observed

    def record(self, name, params, passed):
        if "effect" in params and "actual" in params:
            row = {k: params[k] for k in ("effect", "actual", "control", "drained", "window_ms", "facts")
                   if k in params}
            row["passed"] = passed
            print(json.dumps([name, row], allow_nan=False), file=self.output, flush=True)
        elif not passed and self.cases[name]["state"] != "duplicate":
            # An unlabelled failure cannot be assigned to a sibling effect.
            self.cases[name]["state"] = "interrupted"

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        case = self.cases[test.id()]
        if err and not issubclass(err[0], test.failureException):
            case["state"] = "error"
            return
        if err and case["state"] == "started":
            case["state"] = "failed"

    def stopTest(self, test):
        if self.original is None:
            del test.subTest
        else:
            test.subTest = self.original
        super().stopTest(test)
        case = self.cases[test.id()]
        if any(t == test for t, _ in self.errors):
            case["state"] = "error"
        # unittest records a skipped subtest under its own object. Count
        # skips during this case instead of comparing against the parent.
        elif (len(self.skipped) > self.skip_count or any(t == test for t, _ in self.expectedFailures)
              or test in self.unexpectedSuccesses):
            case["state"] = "skipped"
        elif case["state"] != "duplicate" and any(t is test for t, _ in self.failures):
            # An assertion in the test itself (including teardown) stopped
            # the case. A named subtest failure alone leaves siblings valid.
            case["state"] = "interrupted"
        elif case["state"] == "started":
            case["state"] = "passed"


def main():
    output, sys.stdout = sys.stdout, sys.stderr
    sys.path.insert(0, os.getcwd())
    result = Observations(output)
    tests = unittest.defaultTestLoader.loadTestsFromName(sys.argv[1])
    module, expected_file = sys.argv[2:]
    if getattr(sys.modules.get(module), "__file__", None) != os.path.abspath(expected_file):
        raise SystemExit(2)
    tests.run(result)
    state = ("error" if result.errors else "failed" if not result.wasSuccessful()
             else "skipped" if result.skipped or result.expectedFailures
             else "passed" if result.testsRun else "empty")
    report = {"state": state, "cases": result.cases}
    if state == "failed":
        report["failure_count"] = len(result.failures)
        report["incomplete"] = bool(result.skipped or result.expectedFailures or result.unexpectedSuccesses)
    print(json.dumps(report), file=output)


if __name__ == "__main__":
    main()
