"""Tests for form_reuse.py on a small made-up index.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests -p "test_form*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import form_reuse as fr  # noqa: E402


def A(codes: str) -> str:
    """Arabic from code points (no Arabic letters in this file)."""
    return "".join(chr(int(c, 16)) for c in codes.split())


TADRUUNA = A("062A 064E 062F 0652 0631 064F 0648 0646 064E")          # tadruuna
A_TADRUUNA = A("0623 064E") + TADRUUNA                               # a-tadruuna
NISAAI = A("0646 0650 0633 064E 0627 0621 0650")                     # nisaa'i
NISAAIHI = A("0646 0650 0633 064E 0627 0626 0650 0647 0650")         # nisaa'ihi
AAKHIRATU = A("0627 0644 0652 0622 062E 0650 0631 064E 0629 064F")     # al-aakhiratu
AAKHIRAH = A("0627 0644 0652 0622 062E 0650 0631 064E 0647 0652")      # al-aakhirah (pausal)
AYN = A("0639 064E 064A 0652 0646 064C")                             # aynun
AYNA = A("0639 064E 064A 0652 0646 064B")                            # aynan


class FormReuse(unittest.TestCase):
    def setUp(self):
        self.idx = fr.FormIndex()
        self.idx.add(TADRUUNA, "dry", A("062F 064E 0631 064E 0649"), "V")
        self.idx.add(NISAAI, "nsw", A("0646 0650 0633 064E 0627 0621"), "N")
        self.idx.add(AAKHIRATU, "Axr", A("0622 062E 0650 0631 064E 0629"), "N")
        self.idx.add(AYN, "Eyn", A("0639 064E 064A 0652 0646"), "N")

    def test_question_a(self):
        r = self.idx.lookup(A_TADRUUNA)
        self.assertEqual((r.step, r.form, r.root_bw, r.proclitics), ("a-", TADRUUNA, "dry", A("0623 064E")))

    def test_suffix_and_hamza_seat(self):
        r = self.idx.lookup(NISAAIHI)
        self.assertEqual((r.form, r.root_bw, r.enclitic), (NISAAI, "nsw", A("0647 0650")))
        self.assertIn("spelling", r.step)

    def test_pausal(self):
        r = self.idx.lookup(AAKHIRAH)
        self.assertEqual((r.form, r.root_bw), (AAKHIRATU, "Axr"))

    def test_case_ending(self):
        r = self.idx.lookup(AYNA)
        self.assertEqual((r.step, r.form), ("case", AYN))

    def test_ambiguous_form_gives_nothing(self):
        self.idx.add(TADRUUNA, "drr", A("062F 064E 0631 0651 064E"), "V")
        self.assertIsNone(self.idx.lookup(A_TADRUUNA))

    def test_unknown(self):
        self.assertIsNone(self.idx.lookup(A("0642 064E 0637 0652")))


if __name__ == "__main__":
    unittest.main()
