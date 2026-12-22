"""Tests for h01_hadith_import.py word helpers (no raw data needed).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from collections import Counter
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

    def test_vowelize_keeps_a_digit_inside_a_word(self):
        # a digit printed inside a word (a likely misprint) would be lost if the witness's
        # vowels were copied on: the print stays as it is, unvowelled
        print_word = QAF + "\u0661" + LAM
        self.assertIsNone(h01.vowelize(print_word, QAF + FATHA + LAM + FATHA))

    def test_a_digit_inside_a_word_is_listed_for_review(self):
        word = QAF + "\u0661" + LAM
        review, stats = [], Counter()
        words = h01.build_words(word, [], [QAF + FATHA + LAM + FATHA], "tirmidhi:1", "tirmidhi",
                                review, stats)
        self.assertEqual(words[0].text, word)
        self.assertEqual([r["category"] for r in review if r["category"] == "character inside a word"],
                         ["character inside a word"])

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



class IsnadParts(unittest.TestCase):
    """v1.9: an untagged opening of any length before Sanadset's isnad joins it (Muwatta's
    wa-haddathani yahya 'an malik); untagged hadith are split by the isnad model."""
    HDTHNI, YAHYA, AN, MALIK = "\u062D\u062F\u062B\u0646\u064A", "\u064A\u062D\u064A\u0649", "\u0639\u0646", "\u0645\u0627\u0644\u0643"
    NAFI, QALA, KHAYR = "\u0646\u0627\u0641\u0639", "\u0642\u0627\u0644", "\u062E\u064A\u0631"

    def test_short_opening_joins_the_isnad_long_one_waits(self):
        tagged = h01.tagged_tokens(f"<SANAD>{self.AN} {self.NAFI}</SANAD><MATN>{self.QALA} {self.KHAYR}</MATN>")
        short = h01.build_words(" ".join([self.HDTHNI, self.AN, self.NAFI, self.QALA, self.KHAYR]), tagged, [],
                                "x:1", "x", [], Counter())
        self.assertEqual([w.part for w in short], ["isnad"] * 3 + ["matn"] * 2)
        long = h01.build_words(" ".join([self.HDTHNI, self.YAHYA, self.AN, self.MALIK, self.AN, self.NAFI, self.QALA,
                                         self.KHAYR]), tagged, [], "malik:1", "malik", [], Counter())
        self.assertEqual([w.part for w in long], [None] * 4 + ["isnad"] * 2 + ["matn"] * 2)

    def test_long_openings_split_by_the_model(self):
        isnad, matn = [self.HDTHNI, self.YAHYA, self.AN, self.NAFI], [self.QALA, self.KHAYR, self.KHAYR]
        chain = [self.HDTHNI, self.YAHYA, self.AN, self.MALIK]
        rows_word, rows_hadith, spans = [], [], []
        cases = [(isnad + matn, ["isnad"] * 4 + ["matn"] * 3)] * 3 + [
            (chain + isnad + matn, [None] * 4 + ["isnad"] * 4 + ["matn"] * 3),          # a recension's chain
            (isnad + matn * 3 + isnad + matn, [None] * 13 + ["isnad"] * 4 + ["matn"] * 3)]   # a hadith joined to it
        for n, (ws, parts) in enumerate(cases):
            rows_hadith.append((f"x:{n}", "x", 1))
            spans.append((n, len(rows_word), len(rows_word) + len(ws)))
            rows_word += [(f"x:{n}", i, w, w, "", "", "", part, 0, 0) for i, (w, part) in enumerate(zip(ws, parts), 1)]
        h01.split_by_model(rows_hadith, rows_word, spans, {"x": Counter()})
        self.assertEqual([r[7] for r in rows_word[21:25]], ["isnad"] * 4)
        self.assertEqual([r[7] for r in rows_word[32:45]], ["isnad"] * 4 + ["matn"] * 9)

    def test_untagged_hadith_split_by_the_model(self):
        isnad, matn = [self.HDTHNI, self.YAHYA, self.AN, self.NAFI], [self.QALA, self.KHAYR, self.KHAYR]
        rows_word, rows_hadith, spans = [], [], []
        for n, parts in enumerate([["isnad"] * 4 + ["matn"] * 3] * 3 + [[None] * 7]):
            rows_hadith.append((f"x:{n}", "x", 0))
            spans.append((n, len(rows_word), len(rows_word) + 7))
            for i, (w, part) in enumerate(zip(isnad + matn, parts), 1):
                rows_word.append((f"x:{n}", i, w, w, "", "", "", part, 0, 0))
        stats = {"x": Counter()}
        model = h01.split_by_model(rows_hadith, rows_word, spans, stats)
        self.assertEqual(model.hadith, 3)
        self.assertEqual([r[7] for r in rows_word[21:]], ["isnad"] * 4 + ["matn"] * 3)
        self.assertEqual(rows_hadith[3][-1], 2)


KITAB, BAB, SAD = "\u0643\u062a\u0627\u0628", "\u0628\u0627\u0628", "\u0635"
ABWAB = "\u0623\u0628\u0648\u0627\u0628"


class MuslimStarredChapters(unittest.TestCase):
    BAB = "\u0628\u0627\u0628"

    def parse(self, *headings: str):
        """A Muslim-format print: one kitab, then the given chapter headings, each with a hadith."""
        lines = ["#META#Header#End#", "### | 1 - \u0643\u062a\u0627\u0628"]
        for n, head in enumerate(headings, 1):
            lines += [f"### || {head}", f"### $ {n} -", f"# ({n}) \u0642\u0627\u0644"]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "muslim.mARkdown"
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            stats = Counter()
            _, chapters, units = h01.parse_print("muslim", path, stats)
        return [(c.number, c.title) for c in chapters if c.title], units, stats

    def test_star_between_consecutive_numbers_stays_unnumbered(self):
        chapters, units, stats = self.parse(f"1 - {self.BAB} a", f"* {self.BAB} b", f"2 - {self.BAB} c")
        self.assertEqual(chapters, [("1", f"{self.BAB} a"), (None, f"{self.BAB} b"), ("2", f"{self.BAB} c")])
        self.assertEqual([u.chapter_no for u in units], [2, 3, 4])
        self.assertEqual(stats["muslim chapters headed * the print leaves unnumbered (* removed)"], 1)

    def test_star_in_a_gap_or_at_the_end_gets_the_missing_number(self):
        chapters, _, stats = self.parse(f"1 - {self.BAB} a", f"* {self.BAB} b", f"3 - {self.BAB} c", f"* {self.BAB} d")
        self.assertEqual([n for n, _ in chapters], ["1", "2", "3", "4"])
        self.assertEqual(stats["muslim chapters headed * where the number is missing (number restored)"], 2)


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
