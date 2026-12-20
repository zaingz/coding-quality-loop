"""Receiver probe for a linked pair of changes. Times relative to acceptance."""
import unittest
from outbox import Outbox


class Preview(unittest.TestCase):
    def test_accepted(self):
        deliveries = []
        server = Outbox(0, lambda *_: None, lambda key, at: deliveries.append((key, at)))
        server.accept("one")
        server.advance(5000)
        accepted = server.cancel("one")
        server.accept("two")
        server.advance(18000)
        disclosed = [t for key, t in deliveries if key == "one" and accepted]
        positive = [t for key, t in deliveries if key == "two"]
        with self.subTest(effect="disclosure", actual=disclosed, control=positive,
                          drained=not server.jobs, window_ms=18000):
            self.assertEqual(disclosed, [])
