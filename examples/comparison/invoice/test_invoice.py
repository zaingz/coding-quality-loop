"""Native tests. The subtest labels let a second reader inspect actual values."""
import json
from pathlib import Path
import unittest

from invoice import total

contract = json.loads(Path(".quality-loop/expectations.json").read_text())
expected = {o["effect"]: o["want"] for ac in contract["acceptance_criteria"]
            for o in ac["observations"]}


class Invoice(unittest.TestCase):
    def test_multi(self):
        amount = str(total(["3.335", "3.335", "3.330"]))
        with self.subTest(effect="multi", actual=amount):
            self.assertEqual(amount, expected["multi"])

    def test_single(self):
        amount = str(total(["3.335"]))
        with self.subTest(effect="single", actual=amount):
            self.assertEqual(amount, expected["single"])
