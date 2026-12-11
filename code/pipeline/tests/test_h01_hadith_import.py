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

FATHA, DAMMA, KASRA, SUKUN, SHADDA = "\u064e", "\u064f", "\u0650", "\u0652", "\u0651"
AYN, NUN, QAF, ALIF, LAM, HA, WAW, ALIF_HAMZA = "\u0639", "\u0646", "\u0642", "\u0627", "\u0644", "\u0647", "\u0648", "\u0623"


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


KITAB, BAB, SAD = "\u0643\u062a\u0627\u0628", "\u0628\u0627\u0628", "\u0635"
ABWAB = "\u0623\u0628\u0648\u0627\u0628"


class SunanHeadings(unittest.TestCase):
    """The sunan-format parser (Abu Dawud's levels: "$" divisions, "|" for the rest)."""

    CFG = {"hadith_level": "|", "division_levels": ("$",), "pages": "heading"}

    def setUp(self):
        from collections import Counter
        self.books, self.chapters, self.units, self.stats = [h01.Book(0, None, "")], [], [], Counter()

    def head(self, level, rest, target=None, vp=(1, 5), cfg=None):
        return h01.sunan_heading(cfg or self.CFG, level, rest, self.books, self.chapters, self.units,
                                 target, vp, self.stats)

    def test_division_chapter_and_hadith(self):
        self.head("$", f"1 - {KITAB} X")
        self.assertEqual((self.books[-1].number, self.books[-1].title), ("1", f"{KITAB} X"))
        self.head("|", f"{BAB} Y")
        target, page = self.head("|", "12 -")
        self.assertIsNone(page)
        self.assertEqual(len(self.units), 1)
        u = self.units[0]
        self.assertEqual((u.num, u.book_no, u.chapter_no, u.vol, u.page), ("12", 1, 2, 1, 5))
        self.assertIs(target, u.lines)

    def test_division_words_at_the_hadith_level(self):
        self.head("|", f"{ABWAB} Z")
        self.assertEqual(len(self.books), 2)

    def test_number_printed_twice_is_one_hadith(self):
        self.head("|", "7 -")
        self.head("|", "7 -")
        self.assertEqual(len(self.units), 1)

    def test_page_break_keeps_the_text_going(self):
        t, _ = self.head("|", "3 -")
        target, page = self.head("|", f"[{SAD}: 42]", target=t)
        self.assertIs(target, t)
        self.assertEqual(page, 42)

    def test_tirmidhi_levels_and_indic_digits(self):
        cfg = {"hadith_level": "|||", "division_levels": ("|",), "pages": "end"}
        self.head("|", "\u0661 - " + ABWAB + " Q", cfg=cfg)
        self.head("||", BAB + " R", cfg=cfg)
        self.head("|||", "\u0662\u0663 -", cfg=cfg)
        self.assertEqual(self.units[0].num, "23")
        self.assertEqual(self.books[-1].number, "1")


class StrayNumbers(unittest.TestCase):
    def test_number_out_of_sequence_joins_the_hadith_before(self):
        from collections import Counter
        units = [h01.Unit(i, n, 1, 1, lines=[f"t{n}"]) for i, n in enumerate(["1", "2", "14", "3", "14"], 1)]
        out = h01.drop_stray_numbers(units, Counter())
        self.assertEqual([u.num for u in out], ["1", "2", "3", "14"])
        self.assertEqual(out[1].lines, ["t2", "t14"])
        self.assertEqual([u.seq for u in out], [1, 2, 3, 4])


class SunanBooks(unittest.TestCase):
    def test_books_named_from_divisions(self):
        from collections import Counter
        units = [h01.Unit(i, str(i), b, b) for i, b in ((1, 1), (2, 1), (3, 2), (4, 2))]
        names = h01.division_book_names([(1, "A"), (1, "A2"), (4, "B")], units, [(1, 2, 1), (3, 4, 2)],
                                        {2: "C"}, Counter())
        # the first division at a book's first hadith (a kitab before its abwab), else the chapter title
        self.assertEqual(names, {1: "A", 2: "B"})
        names = h01.division_book_names([(1, "A")], units, [(1, 2, 1), (3, 4, 2)], {2: "C"}, Counter())
        self.assertEqual(names, {1: "A", 2: "C"})

    def test_sanadset_collection_by_exact_title(self):
        self.assertEqual(h01.sanadset_collection(h01.SANADSET_BOOK["abudawud"], list(h01.COLLECTIONS)), "abudawud")
        self.assertIsNone(h01.sanadset_collection(h01.SANADSET_BOOK["abudawud"] + " x", ["abudawud"]))


if __name__ == "__main__":
    unittest.main()
