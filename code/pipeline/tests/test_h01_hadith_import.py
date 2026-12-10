"""Tests for h01_hadith_import.py word helpers (no raw data needed).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

h01 = common.load_script("h01_hadith_import.py")

FATHA, DAMMA, KASRA, SUKUN, SHADDA = "َ", "ُ", "ِ", "ْ", "ّ"
AYN, NUN, QAF, ALIF, LAM, HA, WAW, ALIF_HAMZA = "ع", "ن", "ق", "ا", "ل", "ه", "و", "أ"


class Words(unittest.TestCase):
    def test_split_token_keeps_punctuation(self):
        word = QAF + ALIF + LAM
        self.assertEqual(h01.split_token('"' + word + ":"), ('"', word, ":"))

    def test_vowelize_copies_marks_onto_print_letters(self):
        print_word = QAF + ALIF + LAM                      # qal, unvowelled print
        witness = QAF + FATHA + ALIF + LAM + FATHA          # qala
        self.assertEqual(h01.vowelize(print_word, witness), witness)

    def test_vowelize_keeps_print_hamza_form(self):
        # print has alif with hamza, witness a bare alif: letters fold equal,
        # the print's letter is kept and the witness's marks are copied
        print_word = ALIF_HAMZA + NUN
        witness = ALIF + FATHA + NUN + SUKUN
        self.assertEqual(h01.vowelize(print_word, witness), ALIF_HAMZA + FATHA + NUN + SUKUN)

    def test_vowelize_refuses_different_letters(self):
        self.assertIsNone(h01.vowelize(QAF + ALIF + LAM, AYN + NUN))

    def test_shadda_comes_before_vowel(self):
        out = h01.vowelize(QAF + LAM, QAF + FATHA + LAM + FATHA + SHADDA)
        self.assertEqual(out, QAF + FATHA + LAM + SHADDA + FATHA)

    def test_compare_marks(self):
        a = AYN + FATHA + NUN + SUKUN       # 'an
        b = AYN + FATHA + NUN + KASRA       # 'ani (before wasla)
        self.assertEqual(h01.compare_marks(a, b, ALIF + LAM + NUN), "convention")
        self.assertEqual(h01.compare_marks(a, b, QAF + ALIF + LAM), "conflict")
        self.assertEqual(h01.compare_marks(a, AYN + FATHA + NUN, None), "style")
        self.assertEqual(h01.compare_marks(a, a, None), "identical")

    def test_tagged_tokens(self):
        w1, w2, w3 = QAF + ALIF + LAM, AYN + NUN, HA + WAW
        text = f"<SANAD>{w1} <NAR>{w2} {w3}</NAR></SANAD><MATN>{w1}</MATN>"
        self.assertEqual(h01.tagged_tokens(text), [
            (w1, "isnad", 1, 0), (w2, "isnad", 1, 1), (w3, "isnad", 1, 1), (w1, "matn", 1, 0)])


if __name__ == "__main__":
    unittest.main()
