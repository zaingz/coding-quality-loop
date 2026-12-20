"""Ordinary unittest cases. No CQL imports, sleeps or real messages."""
import json
from pathlib import Path
import unittest

from outbox import Outbox

START = 7_000
END = 13_000
contract = json.loads(Path(".quality-loop/expectations.json").read_text())
expected = {o["effect"]: o["want"] for ac in contract["acceptance_criteria"]
            for o in ac.get("observations", [])}


def journey(when, eligible=True):
    log = {"chat": [], "push": []}

    def reader(channel):
        return lambda key, at: log[channel].append((key, at - START))

    server = Outbox(START, reader("chat"), reader("push"))
    server.accept("message", eligible)
    server.accept("control")
    server.accept("message", eligible)
    accepted = False
    if when is not None:
        server.advance(START + when)
        accepted = server.cancel("message")
        server.accept("message", eligible)
    server.advance(START + END)
    return accepted, log, not server.jobs


class Observed(unittest.TestCase):
    def check(self, effect, value, **details):
        with self.subTest(effect=effect, actual=value, **details):
            self.assertEqual(value, expected[effect])


class Messages(Observed):
    def receiver(self, channel, when, name):
        accepted, log, drained = journey(when)
        self.assertTrue(accepted)
        times = [t for key, t in log[channel] if key == "message"]
        control = [t for key, t in log[channel] if key == "control"]
        self.check(name, times, control=control, drained=drained, window_ms=END)

    def test_chat(self):
        self.receiver("chat", 9_999, "chat")

    def test_push(self):
        self.receiver("push", 9_999, "push")

    def test_ordinary(self):
        for eligible, prefix in [(True, "normal"), (False, "immediate")]:
            _, log, drained = journey(None, eligible)
            for channel in log:
                self.check(prefix + "_" + channel, [t for k, t in log[channel] if k == "message"],
                           control=[t for k, t in log[channel] if k == "control"],
                           drained=drained, window_ms=END)


class Boundaries(Observed):

    def test_cutoff(self):
        times = [0, 1, 5_000, 9_998, 9_999, 10_000, 10_001]
        self.check("accepted", [journey(t)[0] for t in times])
        for channel in ("chat", "push"):
            _, log, _ = journey(10_000)
            self.check("late_" + channel, [t for k, t in log[channel] if k == "message"])

    def test_reopen(self):
        server = Outbox(START, lambda *_: None, lambda *_: None)
        server.accept("message")
        server.advance(START + 4_000)
        self.check("remaining", server.pending().get("message"))
        server.cancel("message")
        self.check("removed", "message" not in server.pending())

    def test_generated(self):
        # Independently compute the truth table over a bounded event space.
        passed, first_failure = 0, None
        for when in [*range(0, 11_001, 37), 9_999, 10_000, 10_001, None]:
            previous = passed
            with self.subTest(when=when):
                accepted, log, drained = journey(when)
                allow = when is not None and when < 10_000
                self.assertEqual(accepted, allow)
                self.assertTrue(drained)
                for channel, events in log.items():
                    self.assertEqual([t for k, t in events if k == "control"], [10_000])
                    self.assertEqual([t for k, t in events if k == "message"],
                                     [] if allow else [10_000], (channel, when))
                passed += 1
            if passed == previous and first_failure is None:
                first_failure = [when]  # [None] means the ordinary, uncancelled send.
        self.check("sequences_passed", passed)
        self.check("first_failed_ms", first_failure)
