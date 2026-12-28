"""Tests for t06_tazkir_urdu_print_import.py on made-up lines and tables: the tables, the comments and their ayahs,
the spaces from QUL's copy, the records, the proof, the cross-check.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_t06_*"
"""

from __future__ import annotations

import sys
import unittest
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import t06_tazkir_urdu_print_import as t6  # noqa: E402
from urdu_print import Mark, Unit, Words  # noqa: E402

A, B, D, R, W, S = "\u0627", "\u0628", "\u062f", "\u0631", "\u0648", "\u0633"      # A, D, R and W do not join
STOP = "\u06d4"


def letter(font: str, char: str, text: str, uses: int = 1, width: str = "", face: str = "") -> dict:
    return {"font": font, "char": f"{ord(char):04x}", "width": width, "face": face, "text": text, "uses": str(uses)}


def mark(n: int, x: float, char: str, font: str = "DEHLN010", face: int = 1, width: float = 10) -> Mark:
    return Mark(n, font, char, face, x, 100.0, 10.0, width)


def placed(before: int, text: str, glyphs: str = "", kind: str = "outlines", left: float = 0, right: float = 1) -> dict:
    return {"before": str(before), "kind": kind, "glyphs": glyphs, "left": str(left), "right": str(right), "text": text}


def line(page: int, y: float, texts: str, start: float = 0, left: float = 40) -> t6.Line:
    """A line of units, given with | between them."""
    return t6.Line(page, y, start, left, [Unit(t, (page, y)) for t in texts.split("|")])


class Tables(unittest.TestCase):
    def test_a_name_that_stands_for_two_shapes(self):
        get = t6.Letters([letter("F", "a", A, 2, width="800"), letter("F", "a", B, 1, width="500"),
                          letter("G", "b", D, 1), letter("G", "b", R, 1, face="7")])
        self.assertEqual([get(mark(0, 0, "a", "F", width=8.1)), get(mark(0, 0, "a", "F", width=5)),
                          get(mark(0, 0, "a", "F", width=7.8)), get(mark(0, 0, "b", "G")), get(mark(0, 0, "b", "G", face=7))],
                         [A, B, A, D, R])
        self.assertEqual(get.wrong_uses(), [])
        with self.assertRaises(ValueError):
            get(mark(0, 0, "c", "F"))

    def test_uses_that_differ_from_the_table_are_found(self):
        get = t6.Letters([letter("F", "a", A, 2)])
        get(mark(0, 0, "a", "F"))
        self.assertEqual(len(get.wrong_uses()), 1)

    def test_spans(self):
        self.assertEqual(t6.spans("3-5 9"), [3, 4, 5, 9])
        self.assertEqual(t6.spans(""), [])

    def test_a_line_with_a_pieced_word_and_an_outlined_one(self):
        get = t6.Letters([letter("DEHLN010", "a", A, 2)])
        marks = [mark(0, 90, "a"), mark(1, 70, "x", "DEHLVC"), mark(2, 60, "y", "DEHLVC"), mark(3, 50, "a")]
        units = t6.row_units(1, 100.0, marks, [placed(1, B + S, "1-2", "pieces", 60, 80), placed(2, "free will")], {1, 2}, get)
        self.assertEqual([(u.text, u.own) for u in units], [(A, True), (B + S, True), (A, True), ("free will", False)])

    def test_a_stroke_that_no_table_explains_is_an_error(self):
        with self.assertRaises(ValueError):
            t6.row_units(1, 100.0, [mark(1, 70, "x", "DEHLVC")], [], set(), t6.Letters([]))

    def test_a_place_after_the_end_of_the_line_is_an_error(self):
        with self.assertRaises(ValueError):
            t6.row_units(1, 100.0, [], [placed(3, "word")], set(), t6.Letters([]))

    def test_a_pieced_word_has_the_marks_that_are_drawn(self):
        get = t6.Letters([letter("DEHLN011", "z", B + "\u0670", 1)])
        drawn = {1: mark(1, 70, "x", "DEHLVC"), 2: mark(2, 60, "M", "DEHLVC"), 3: mark(3, 60, "\u2026", "DEHLVC01"),
                 4: mark(4, 50, "z", "DEHLN011")}
        cases = [("1-2", B + "\u064e", False), ("1-2", B, True), ("1", B + "\u064e", True), ("2", "", True), ("1", "", False),
                 ("1 3", B + "\u0651\u0650", False), ("1 3", B + "\u0650", True), ("1 4", B + B + "\u0670", False)]
        for glyphs, text, want in cases:
            with self.subTest(glyphs=glyphs, text=ascii(text)):
                self.assertEqual(t6.missed_marks(1, placed(0, text, glyphs, "pieces"), drawn, get), want)

    def test_marks_that_stand_where_none_can(self):
        fatha, kasra, shadda, lam, he = "\u064e", "\u0650", "\u0651", "\u0644", "\u0647"
        odd = [fatha + B, f"{A} {kasra}{B}", B + fatha + kasra, B + fatha + shadda + kasra, B + fatha + A + fatha,
               A + lam + shadda + fatha + lam + he]
        right = [B + shadda + fatha + A, B + fatha + A + "\u064b", W + fatha + A + kasra + B, B + fatha + " " + A + fatha,
                 A + lam + lam + shadda + fatha + he, "free will"]
        self.assertEqual([t6.odd_marks(x) for x in odd], [True] * len(odd))
        self.assertEqual([t6.odd_marks(x) for x in right], [False] * len(right))

    def test_an_outlined_line(self):
        self.assertEqual([(u.text, u.own) for u in t6.table_units(1, 5.0, f"{A}|{{two words}}|{B}")],
                         [(A, True), ("two words", False), (B, True)])


class Reading(unittest.TestCase):
    def test_figures_in_the_translation(self):
        marks = [mark(0, 200, "3", t6.AYAH_FONT), mark(1, 180, "a"), mark(2, 160, "2", t6.AYAH_FONT),
                 mark(3, 150, "1", t6.AYAH_FONT), mark(4, 158, "x", "DEHLVC", width=2)]
        self.assertEqual(t6.figures(marks), ["3", "12"])

    def test_a_comment_has_the_ayahs_since_the_one_before(self):
        book = t6.Book([(1, 2), (1, 3), (1, 4)])
        book.ayah(20, "2")
        book.line(line(20, 90, A))
        book.line(line(21, 500, A))
        book.other()
        book.ayah(21, "3")
        book.other()
        book.ayah(21, "4")
        book.line(line(21, 90, A))
        self.assertEqual([c.ayahs for c in book.comments], [[(1, 2)], [(1, 3), (1, 4)]])
        self.assertEqual([len(c.lines) for c in book.comments], [2, 1])
        self.assertEqual(t6.record_keys(book.comments), ["1:2", "1:3-4"])

    def test_an_ayah_number_out_of_order_stops_the_import(self):
        book = t6.Book([(1, 2), (1, 3)])
        with self.assertRaises(ValueError):
            book.ayah(20, "3")

    def test_a_second_comment_and_one_over_a_surahs_end(self):
        c = [t6.Comment([line(1, 1, A)], [(1, 1)]), t6.Comment([line(1, 1, A)], [])]
        self.assertEqual(t6.record_keys(c), ["1:1", "1:1#2"])
        with self.assertRaises(ValueError):
            t6.record_keys([t6.Comment([line(1, 1, A)], [(1, 7), (2, 1)])])

    def test_paragraphs(self):
        lines = [line(1, 90, A, start=21), line(1, 80, A, left=200),            # the first ends early
                 line(1, 70, A), line(1, 60, A, start=22), line(1, 50, A, start=72), line(1, 40, A, start=90),
                 line(1, 30, A)]
        c = t6.Comment(lines)
        self.assertEqual([[n.y for n in q] for q in c.paragraphs()], [[90, 80], [70], [60], [50, 40], [30]])


class Qul(unittest.TestCase):
    def setUp(self):
        self.word = [A + D, W + B, S + B + A, R + S]
        self.units = [Unit(t, (1, 1.0)) for t in (A, D, W, B, S + B + A, R, S)]

    def test_the_comment_a_text_belongs_to(self):
        a, b = "abcdefghijklmnopqrstuvwxyz", "zyxwvutsrqponmlkjihgfedcba"
        self.assertEqual(t6.match_qul([a, b, a[:20] + b], [b, a, "nothing like the others"]), [[1], [0], [0, 1]])

    def test_spaces_where_the_letters_are_the_same(self):
        got = t6.qul_spaces(self.units, " ".join(self.word))
        self.assertEqual(got, [False, True, False, True, True, None if len(R + S) < 2 else False])
        self.assertEqual(t6.qul_spaces(self.units, "x"), [None] * 6)

    def test_quls_space_is_kept_unless_the_words_are_otherwise_everywhere(self):
        text = " ".join(self.word)
        stats: Counter = Counter()
        gaps, close = t6.spaces(self.units, text, Words([text] * 50), stats)
        self.assertEqual(gaps, [False, True, False, True, True, False])
        self.assertEqual(close, [])
        # QUL runs two words together here, but writes them apart fifty times.
        got, _ = t6.spaces(self.units, text.replace(A + D + " ", A + D), Words([text] * 50), stats)
        self.assertEqual(got, gaps)
        self.assertEqual(stats["spaces: not as QUL has it there, but as it has the words elsewhere"], 1)

    def slips(self, theirs: list[bool], ours: list[bool], words: list[str]) -> list[int]:
        units = [Unit(t, (1, 1.0)) for t in (A, D, W, B)]
        return t6.slips(units, theirs, {i: (g, 1.0) for i, g in enumerate(ours)}, Words(words))

    def test_quls_slips_of_typing(self):
        one, two, no, yes = A + D, W + B, False, True
        # known words run together: only where the long one is no word elsewhere
        self.assertEqual(self.slips([no, no, no], [no, yes, no], [one, two] * 5), [1])
        self.assertEqual(self.slips([no, no, no], [no, yes, no], [one] * 5 + [two] * 2), [])
        self.assertEqual(self.slips([no, no, no], [no, yes, no], [one, two, one + two] * 5), [])
        # a known word cut in two, or cut one letter too early
        self.assertEqual(self.slips([no, yes, no], [no, no, no], [one + two] * 5), [1])
        self.assertEqual(self.slips([no, yes, no], [no, no, no], [one + two, one, two] * 5), [])
        self.assertEqual(self.slips([no, yes, no], [yes, yes, no], [A, D, two] * 5), [])
        # a single letter is no word, whatever the others are, and the count's version must not have one
        self.assertEqual(self.slips([yes, no, no], [no, no, no], []), [0])
        self.assertEqual(self.slips([yes, yes, no], [no, yes, no], []), [0])

    def test_a_listed_word_is_never_cut(self):
        listed = {self.word[0], self.word[1] + self.word[2]}
        gaps = [True, True, False, True, True, False]
        self.assertEqual(t6.mend(self.units, gaps, listed), Counter(listed))
        self.assertEqual(gaps, [False, True, False, False, True, False])
        # signs beside the word do not hide it, a part of a longer word is not it, and a second place is counted
        units = [Unit(t, (1, 1.0)) for t in ("(", A, D, STOP, A, D, B, A, D)]
        gaps = [False, True, False, True, True, False, True, True]
        self.assertEqual(t6.mend(units, gaps, listed), Counter({self.word[0]: 2}))
        self.assertEqual(gaps, [False, False, False, True, True, False, True, False])

    def test_differences_ignore_spaces_signs_and_marks(self):
        a, b, c = self.word[:3]
        self.assertEqual(t6.differences(f"{a} {b}{STOP} {c}", f"{a}{b} {c}\u064e"), [])
        self.assertEqual(t6.differences(f"{a} {b} {c}", f"{a} {c}"), [("", b)])


class Records(unittest.TestCase):
    def comment(self) -> t6.Comment:
        return t6.Comment([line(19, 60, f"{A}|{B}", start=21), line(20, 500, f"{D}|{STOP}"), line(20, 480, S, start=21)], [(1, 1)])

    def test_the_text_and_its_proof(self):     # the PDF's pages 19 and 20 are printed 18 and 19
        c, gaps = self.comment(), [False, True, False, True]
        text, page = t6.record_text(c, gaps, 18)
        self.assertEqual((text, page), (f'<page n="18"/><p>{A}{B} <page n="19"/>{D}{STOP}</p>\n<p>{S}</p>', 20))
        self.assertEqual(t6.prove([c], [("1:1", text)], [gaps]), [])

    def test_the_proof_finds_every_kind_of_change(self):
        c, gaps = self.comment(), [False, True, False, True]
        text, _ = t6.record_text(c, gaps, 18)
        for bad in (text.replace(B, ""), text.replace(D, R), text.replace(A + B, A + " " + B), text.replace(f"</p>\n<p>{S}", f" {S}"),
                    text + A, text.replace('<page n="19"/>', "")):
            with self.subTest(bad=ascii(bad)):
                self.assertTrue(t6.prove([c], [("1:1", bad)], [gaps]))
        self.assertTrue(t6.prove([c], [], [gaps]))

    def test_signs_that_mean_something_in_the_file_are_written_out(self):
        c = t6.Comment([line(1, 1, "a & <b>")])
        text, _ = t6.record_text(c, [], 1)
        self.assertEqual(text, "<p>a &amp; &lt;b&gt;</p>")
        c.lines[0].page = 1
        self.assertEqual(t6.prove([c], [("1:1", '<page n="0"/>' + text)], [[]]), [])


if __name__ == "__main__":
    unittest.main()
