from unittest import TestCase

from catalog import Library


class Catalog(TestCase):
    def test_read(self):
        shelves = Library()
        shelves.create("Winter", ["A"])
        self.assertEqual(shelves.page("Winter")["items"], ["A"])
