"""Tests for hadith_paragraphs.py: where al-Tirmidhi's gradings start (made-up words)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hadith_paragraphs as hp  # noqa: E402

X, Y = "\u0628\u062a", "\u062b\u062c"
HADHA = "\u0647\u064e\u0630\u064e\u0627"                 # with vowel marks, as the copy prints it
HADITHUN = "\u062d\u064e\u062f\u0650\u064a\u062b\u064c"
AL_HADITH = "\u0627\u0644\u062d\u062f\u064a\u062b"
QALA, ABU, ISA = "\u0642\u0627\u0644", "\u0623\u0628\u0648", "\u0639\u064a\u0633\u0649"


class GradingStartsTest(unittest.TestCase):
    def test_hadha_hadithun_starts_a_grading_and_hadha_al_hadith_does_not(self):
        self.assertEqual(hp.grading_starts([X, Y, HADHA, HADITHUN, X]), [3])
        self.assertEqual(hp.grading_starts([X, Y, HADHA, AL_HADITH, X]), [])

    def test_qala_abu_isa_before_it_goes_with_it(self):
        self.assertEqual(hp.grading_starts([X, Y, QALA, ABU, ISA, HADHA, HADITHUN, X, HADHA, HADITHUN]), [3, 9])

    def test_never_the_first_word(self):
        self.assertEqual(hp.grading_starts([HADHA, HADITHUN, X]), [])
        self.assertEqual(hp.grading_starts([QALA, ABU, ISA, HADHA, HADITHUN]), [])


if __name__ == "__main__":
    unittest.main()
