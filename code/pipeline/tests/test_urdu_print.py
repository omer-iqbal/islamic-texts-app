"""Tests for urdu_print.py on made-up pages and words: a page's lines, the order of its glyphs, units, spaces.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_urdu_print*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

from urdu_print import (HAMZA, TANWEEN, Mark, Unit, Words, align, bare, digits_forward, fixed_gaps,  # noqa: E402
                        in_order, join_marks, lone, page_rows, settle_gaps, spelled)

A, B, D, R, H, W = "\u0627", "\u0628", "\u062f", "\u0631", "\u06c1", "\u0648"      # B and H join to the next letter
STOP, ZER = "\u06d4", "\u0650"


class Page:
    """Glyphs numbered in the order they are drawn."""

    def __init__(self):
        self.marks: list[Mark] = []

    def add(self, x: float, y: float, font: str = "DEHLN010", size: float = 13.44, width: float = 10, char: str = "a"):
        self.marks.append(Mark(len(self.marks), font, char, 1, x, y, size, width))
        return self

    def line(self, y: float, right: float, n: int, **k):
        for i in range(n):
            self.add(right - 10 * (i + 1), y, **k)
        return self


def u(text: str, left: float = 0, right: float = 0, row: tuple = (1, 100.0), own: bool = True) -> Unit:
    return Unit(text, row, left, right, own)


class Rows(unittest.TestCase):
    def test_the_comment_the_translation_and_the_arabic(self):
        p = Page()
        p.line(575, 356, 5)                                         # the running head
        p.line(500, 188, 12, size=14.0).add(300, 500, "qura001", 15).add(200, 500, "Numbers", 12)
        p.line(480, 188, 3, size=14.0)
        p.line(440, 334, 28).line(420, 356, 30).line(400, 356, 6)
        rows, margin = page_rows(p.marks)
        self.assertEqual(margin, 356)
        self.assertEqual([(r.y, r.kind) for r in rows if r.kind != "number"],
                         [(500, "arabic"), (500, "translation"), (480, "translation"), (440, "comment"), (420, "comment"),
                          (400, "comment")])
        self.assertEqual([r.start for r in rows if r.kind == "comment"], [22, 0, 0])

    def test_strokes_go_to_the_line_they_stand_on(self):
        p = Page().line(440, 356, 30).line(420, 356, 30).add(200, 447, "DEHLVC", width=3).add(150, 431, "DEHLVC", width=3)
        rows, _ = page_rows(p.marks)
        self.assertEqual([len(r.marks) for r in rows], [31, 31])
        self.assertIn(60, [m.n for m in rows[0].marks])
        self.assertIn(61, [m.n for m in rows[1].marks])

    def test_words_a_little_lower_are_on_the_same_line(self):
        rows, _ = page_rows(Page().line(440, 356, 10).line(437, 256, 10).marks)
        self.assertEqual([(r.y, len(r.marks)) for r in rows], [(440, 20)])

    def test_an_empty_page(self):
        self.assertEqual(page_rows([]), ([], 0.0))


class Order(unittest.TestCase):
    def test_a_line_drawn_in_two_runs(self):
        p = Page().line(440, 200, 3).line(440, 356, 3)              # the left part of the line is drawn first
        self.assertEqual([m.n for m in in_order(p.marks)], [3, 4, 5, 0, 1, 2])

    def test_a_small_letter_drawn_out_of_turn_beside_a_wide_one(self):
        p = Page().add(300, 440, width=8).add(306, 440, width=2).add(290, 440)      # the second is read first
        self.assertEqual([m.n for m in in_order(p.marks)], [1, 0, 2])


class Units(unittest.TestCase):
    def test_the_figures_of_a_number_stand_from_the_left(self):
        units = [u(A, 60, 70), u("\u06f8", 50, 55), u("\u06f4", 44, 49), u(STOP, 40, 43)]
        self.assertEqual([x.text for x in digits_forward(units)], [A, "\u06f4", "\u06f8", STOP])

    def joined(self, *units: tuple) -> list[str]:
        """units: (text, left, right, its place in the order of drawing)."""
        return [x.text for x in join_marks([Unit(t, (1, 1.0), a, b, n > 0, [n]) for t, a, b, n in units])]

    def test_a_mark_goes_to_the_letters_drawn_just_before_it(self):
        self.assertEqual(self.joined((A, 60, 70, 1), (B, 45, 58, 2), (ZER, 60, 64, 3), (D, 30, 40, 4)), [A, B + ZER, D])

    def test_a_mark_drawn_out_of_turn_goes_to_the_letters_under_it(self):
        self.assertEqual(self.joined((A, 60, 70, 10), (ZER, 48, 50, 3), (B, 45, 58, 11), (D, 200, 210, 2)), [A, B + ZER, D])

    def test_a_tanween_drawn_out_of_turn_goes_to_the_hamza(self):
        self.assertEqual(self.joined((B, 60, 70, 10), (TANWEEN, 60, 62, 3), (A, 58, 60, 11), (HAMZA, 54, 57.5, 12)),
                         [B, A, HAMZA + TANWEEN])

    def test_a_mark_beside_an_outlined_word_only(self):
        self.assertEqual(self.joined((A + B, 60, 70, 0), (ZER, 62, 64, 5), ("(", 50, 55, 4)), [A + B + ZER, "("])

    def test_a_mark_with_no_letter_is_an_error(self):
        with self.assertRaises(ValueError):
            join_marks([u(ZER)])


class Gaps(unittest.TestCase):
    def test_what_the_letters_and_signs_settle(self):
        cases = [
            (u(B), u(A), True),                                     # B joins: a new glyph is a new word
            (u(A), u(B), None),                                     # A does not: open
            (u(A), u(B, row=(1, 80.0)), True),                      # a new line
            (u(A), u(STOP), False), (u(STOP), u(A), True),
            (u(A), u("("), True), (u("("), u(A), False), (u(A), u(")"), False), (u(")"), u(STOP), False),
            (u(A), u("\u2019"), True), (u("\u2019"), u(A), False), (u(A), u("\u2018"), False),
            (u("\u06f1"), u("\u06f2"), False), (u(A), u("\u06f2"), True),
            (u(A), u("-"), False), (u("-"), u(A), False),
            (u(D + "\u064c"), u(B), True),                          # a tanween ends a word
            (u(D + "\u064b"), u(A), None),                          # but an alif can carry it
            (u(A), u("book", own=False), True), (u("("), u("book", own=False), False),
        ]
        for a, b, want in cases:
            with self.subTest(a=ascii(a.text), b=ascii(b.text)):
                self.assertEqual(fixed_gaps([a, b]), [want])

    def test_align_finds_the_same_letters_around_a_difference(self):
        a, b = list("onetwothreefourfive"), list("onetwoxthreefourfiv")
        pairs = align(a, b, 3)
        self.assertEqual([(a[i], b[j]) for i, j in pairs], [(c, c) for c in "onetwothreefourfiv"])
        self.assertEqual(dict(pairs)[6], 7)
        self.assertEqual(align(list("ab"), list("xy")), [])

    def test_the_count_of_words_settles_the_open_places(self):
        one, two = A + D, W + B
        words = Words([f"{one} {two}"] * 20)
        units = [u(A), u(D), u(W), u(B)]
        gaps = fixed_gaps(units)
        self.assertEqual(gaps, [None, None, None])
        got = settle_gaps(units, gaps, words)
        self.assertEqual([got[i][0] for i in range(3)], [False, True, False])
        self.assertTrue(all(lead > 3 for _, lead in got.values()))

    def test_an_unseen_word_stays_apart_from_the_common_word_before_it(self):
        """A common word that many different words follow is no reason to glue an unseen word to it."""
        four = "\u0631\u0632\u0688\u0698"
        words = Words([f"{D + A} {x + y + z}" for x in four for y in four for z in four] * 40)
        got = settle_gaps([u(D), u(A), u(W), u(D + B)], [None, None, None], words)
        self.assertEqual([got[i][0] for i in range(3)], [False, True, False])

    def test_the_copys_slips_are_settled_before_counting(self):
        apart, whole = f"{A + D} {W + B}", D + A + W + B
        words = Words([apart] * 8 + [A + D + W + B] * 2 + [whole] * 8 + [f"{D + A} {W + B}"] + [f"{D} {A + W + B}"])
        self.assertEqual((words.one[A + D], words.one[A + D + W + B]), (10, 0))
        self.assertEqual((words.one[whole], words.one[A + W + B], words.one[D]), (10, 0, 0))
        # as often apart as together: both stay
        words = Words([apart] * 8 + [A + D + W + B] * 8)
        self.assertEqual((words.one[A + D], words.one[A + D + W + B]), (8, 8))

    def test_a_stray_letter_goes_to_the_commoner_word(self):
        words = Words([D + A] * 8 + [A + W] * 40 + [f"{D} {A} {W}"])
        self.assertEqual((words.one[D + A], words.one[A + W]), (8, 41))

    def test_letters_that_only_end_a_word(self):
        for last in "\u06ba\u06d2":
            with self.subTest(last=ascii(last)):
                self.assertEqual(fixed_gaps([u(B + last), u(A)]), [True])
                self.assertEqual(Words([B + last + A + D]).one, {B + last: 1, A + D: 1})

    def test_one_letter_words(self):
        self.assertEqual([lone(x) for x in (A, B, W, "\u0622", A + B)], [True, True, False, False, False])
        self.assertEqual(spelled("\u0622\u064e\u0628 \u0627\u0653\u0643"), "\u0622\u0628 \u0622\u06a9")

    def test_a_settled_place_is_kept(self):
        words = Words([A + B] * 20)
        self.assertEqual(settle_gaps([u(A), u(B), u(A), u(B)], [None, True, None], words).keys(), {0, 2})

    def test_bare_letters(self):
        self.assertEqual(bare("\u0623\u064e\u0643\u0629"), "\u0627\u06a9\u06c1")


if __name__ == "__main__":
    unittest.main()
