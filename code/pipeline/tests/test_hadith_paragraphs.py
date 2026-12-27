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
WA_FI, FI, AL_BAB, AN = "\u0648\u0641\u064a", "\u0641\u064a", "\u0627\u0644\u0628\u0627\u0628", "\u0639\u0646"
HADITH, HASAN, SAHIH = "\u062d\u062f\u064a\u062b", "\u062d\u0633\u0646", "\u0635\u062d\u064a\u062d"
AL_HADITH, QISSA = "\u0627\u0644\u062d\u062f\u064a\u062b", "\u0642\u0635\u0629"


class GradingStartsTest(unittest.TestCase):
    def test_hadha_hadithun_starts_a_grading_and_hadha_al_hadith_does_not(self):
        self.assertEqual(hp.grading_starts([X, Y, HADHA, HADITHUN, X]), [3])
        self.assertEqual(hp.grading_starts([X, Y, HADHA, AL_HADITH, X]), [])

    def test_qala_abu_isa_before_it_goes_with_it(self):
        self.assertEqual(hp.grading_starts([X, Y, QALA, ABU, ISA, HADHA, HADITHUN, X, HADHA, HADITHUN]), [3, 9])

    def test_never_the_first_word(self):
        self.assertEqual(hp.grading_starts([HADHA, HADITHUN, X]), [])
        self.assertEqual(hp.grading_starts([QALA, ABU, ISA, HADHA, HADITHUN]), [])


class CommentStartsTest(unittest.TestCase):
    """As the scans show 1322 and others: "wa fi al-bab" and the grading each on a new line."""

    def test_wa_fi_al_bab_and_a_grading_hadith_x_hadith_each_start_one(self):
        words = [X, Y, X, WA_FI, AL_BAB, AN, X, HADITH, Y, HADITH, HASAN]
        posts = ["", "", ".", "", "", "", ":", "", "", "", "."]
        self.assertEqual(hp.comment_starts(words, posts), [(4, "wa fi al-bab"), (8, "grading")])

    def test_hadith_x_hasan_sahih_without_a_second_hadith(self):
        self.assertEqual(hp.comment_starts([X, Y, HADITH, X, Y, HASAN, SAHIH], ["", ".", "", "", "", "", ""]),
                         [(3, "grading")])

    def test_a_hadith_not_starting_a_sentence_or_without_a_grade_is_not_one(self):
        self.assertEqual(hp.comment_starts([X, Y, HADITH, X, HADITH, HASAN], ["", "", "", "", "", ""]), [])
        self.assertEqual(hp.comment_starts([X, Y, HADITH, X, Y], ["", ".", "", "", ""]), [])

    def test_a_bare_fi_al_bab_is_not_one_unless_qala_stands_before_it(self):
        self.assertEqual(hp.comment_starts([X, Y, FI, AL_BAB, AN, X]), [])
        self.assertEqual(hp.comment_starts([X, Y, QALA, FI, AL_BAB, AN, X], ["", ".", ":", "", "", "", ""]),
                         [(3, "wa fi al-bab")])

    def test_wa_fi_al_hadith_qissa(self):
        self.assertEqual(hp.comment_starts([X, Y, WA_FI, AL_HADITH, QISSA, X]), [(3, "wa fi al-hadith qissa")])

    def test_qala_before_a_grading_goes_with_it(self):
        self.assertEqual(hp.comment_starts([X, Y, QALA, HADHA, HADITHUN], ["", ".", ":", "", ""]), [(3, "grading")])
        # "kama qala: hadha hadith": the qala ends the sentence before, so the grading starts at hadha
        self.assertEqual(hp.comment_starts([X, Y, QALA, HADHA, HADITHUN], ["", "", ":", "", ""]), [(4, "grading")])


if __name__ == "__main__":
    unittest.main()
