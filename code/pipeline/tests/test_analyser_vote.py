"""Tests for analyser_vote.py: the comparison helpers, then the analysers
themselves when camel-tools and qalsadi are installed (the project's .venv).

Run from the project root:
    .venv/Scripts/python.exe -m unittest discover -s code/pipeline/tests -p "test_analyser*"
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import analyser_vote as av  # noqa: E402


def A(codes: str) -> str:
    """Arabic from code points (no Arabic letters in this file)."""
    return "".join(chr(int(c, 16)) for c in codes.split())


KATABA = A("0643 064E 062A 064E 0628 064E")
KATABAHU = A("0643 064E 062A 064E 0628 064E 0647 064F")
QAALA = A("0642 064E 0627 0644 064E")
FARIIDATII = A("0641 064E 0631 0650 064A 0636 064E 062A 0650 064A")   # my obligation: frD
WAKIIRI = A("0648 064E 0643 0650 064A 0631 0650")                     # wa-kiiri (and the bellows)
HAS_ANALYSERS = bool(importlib.util.find_spec("camel_tools") and importlib.util.find_spec("qalsadi"))


class Helpers(unittest.TestCase):
    def test_compatible(self):
        self.assertTrue(av.compatible(KATABAHU, KATABAHU))
        self.assertFalse(av.compatible(KATABAHU, A("0643 064E 062A 064E 0628 064E 0629 064C")))  # katabatun
        self.assertFalse(av.compatible(KATABA, A("0643 064E 062A 0651 064E 0628 064E")))        # kattaba
        self.assertTrue(av.compatible(KATABA, A("0643 062A 0628")))                              # no marks

    def test_roots(self):
        self.assertEqual(av.root_key(A("0631 0628")), "rbb")
        self.assertEqual(av.camel_root_key("\u0642.#.\u0644"), "q#l")
        self.assertTrue(av.weak_eq("q#l", "qwl"))
        self.assertTrue(av.weak_eq("bx", "bxx"))
        self.assertTrue(av.weak_eq("DHDH", "DHH"))
        self.assertFalse(av.weak_eq("q#l", "qll"))


@unittest.skipUnless(HAS_ANALYSERS, "camel-tools and qalsadi not installed (use the .venv)")
class Analysers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v = av.Voter()

    def test_camel_root(self):
        self.assertEqual(self.v.camel_root(QAALA), "q#l")

    def test_agreed(self):
        o = self.v.agreed(FARIIDATII)
        self.assertEqual((o.root_bw, o.pos), ("frD", "N"))

    def test_overruled(self):
        self.assertEqual(self.v.overruled(WAKIIRI, "wkr").root_bw, "kyr")
        self.assertIsNone(self.v.overruled(FARIIDATII, "frD"))

    def test_contradicts(self):
        self.assertTrue(self.v.contradicts(QAALA, "qll"))
        self.assertFalse(self.v.contradicts(QAALA, "qwl"))


if __name__ == "__main__":
    unittest.main()
