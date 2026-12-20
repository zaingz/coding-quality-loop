"""Receiver probe for a linked pair of changes. Times relative to acceptance."""
import unittest
from outbox import Outbox


class Preview(unittest.TestCase):
    def test_accepted(self):
        deliveries = []
        server = Outbox(0, lambda *_: None, lambda key, at: deliveries.append((key, at)))
        server.accept("early")
        server.accept("later")
        server.advance(500)
        early = server.cancel("early")
        server.advance(5000)
        later = server.cancel("later")
        server.accept("control")
        server.advance(18000)
        accepted = {"early": early, "later": later}
        disclosed = [t for key, t in deliveries if accepted.get(key)]
        positive = [t for key, t in deliveries if key == "control"]
        facts = {"Undo at 500 ms accepted": early, "Undo at 5 s accepted": later,
                 "Push times for the 5 s attempt (ms)": [t for key, t in deliveries if key == "later"]}
        with self.subTest(effect="disclosure", actual=disclosed, control=positive,
                          facts=facts, drained=not server.jobs, window_ms=18000):
            self.assertEqual(disclosed, [])
        # Both policies accept this early attempt. Refusing every cancellation
        # cannot demonstrate that a successful cancellation withheld a push.
        self.assertIs(early, True)
        self.assertIsInstance(later, bool)
