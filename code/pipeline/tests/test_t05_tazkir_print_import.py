"""Tests for t05_tazkir_print_import.py on made-up pages: how a page is read, the notes' ayahs, the text, the proof.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_t05_*"
"""

from __future__ import annotations

import re
import sys
import unittest
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import t05_tazkir_print_import as t5  # noqa: E402
from pdf_text import Glyph  # noqa: E402
from t01_tafsir_import import read_records, write_records  # noqa: E402

FONT, ITALIC = "HoeflerText", "HoeflerText,Italic"


def line(y: float, text: str, size: float, x: float = 100) -> list[Glyph]:
    """A line's characters, each 5 wide. ^4 is a raised ayah number, ~a a raised letter, _word_ italic."""
    out, italic = [], False
    for m in re.finditer(r"\^(\d)|~(\w)|(_)|(.)", text):
        if m[3]:
            italic = not italic
            continue
        raised = m[1] or m[2]
        out.append(Glyph(raised or m[4], x, y + (3 if raised else 0), 6.3 if raised else size, ITALIC if italic else FONT, 5))
        x += 5
    return out


def page(number: int, translation: list[str], notes: list[tuple[float, str]], title: str = "") -> list[Glyph]:
    """A page: a title or a running head, the translation, the notes (with the gap above each), the number."""
    out = line(700, title, 14) if title else line(700, "Made Up 1: 1", 10.5)
    y = 680.0
    for s in translation:
        out += line(y, s, 10.5)
        y -= 13
    y -= 40
    for gap, s in notes:
        y -= gap
        out += line(y, s, 9.5)
    return out + line(50, str(number), 10.5)


def read(*pages) -> t5.Book:
    book = t5.Book()
    for n, glyphs in enumerate(pages):
        book.add_page(24 + n, t5.page_lines(glyphs, book.stats))
    book.finish()
    return book


def texts(book: t5.Book, qul=Counter(), inside=Counter()) -> list[str]:
    out, at = [], 0
    for n in book.notes:
        s, at = t5.note_text(n, at, qul, inside, book.stats)
        out.append(s)
    return out


class Pages(unittest.TestCase):
    def test_ayah_numbers_letters_and_notes(self):
        book = read(page(3, ["In the name", "^2 one two ^3 three~a four", "five~b"],
                         [(12, "~aFirst _note_ here."), (15, "Its second part."), (15, "~bAnother.")], "1. Made Up"))
        self.assertEqual(book.numbers, [(1, 2), (1, 3)])
        self.assertEqual([(m.letter, m.surah, m.ayah, m.before, m.after) for m in book.markers],
                         [("a", 1, 3, 1, 2), ("b", 1, 3, 3, 0)])
        self.assertEqual(texts(book), [
            '<page n="3"/><note n="a"/><p>First <i>note</i> here.</p>\n<p>Its second part.</p>',
            '<note n="b"/><p>Another.</p>'])

    def test_a_note_goes_on_over_the_page(self):
        first = page(3, ["one~a"], [(12, "~aA line that reaches the margin"), (12, "and a short one.")], "1. Made Up")
        full = page(3, ["one~a"], [(12, "~aA line that reaches")], "1. Made Up")
        second = page(4, ["^2 two~a"], [(12, "Carried over."), (15, "~aNext.")])
        self.assertEqual(texts(read(first, second))[0],
                         '<page n="3"/><note n="a"/><p>A line that reaches the margin and a short one.</p>\n'
                         '<page n="4"/><p>Carried over.</p>')
        self.assertEqual(texts(read(full, second))[0],
                         '<page n="3"/><note n="a"/><p>A line that reaches <page n="4"/>Carried over.</p>')

    def test_bold_by_drawing_again_is_one_character(self):
        glyphs = page(3, ["one~a"], [(12, "~aText.")], "1. Made Up")
        again = [Glyph(g.text, g.x + 0.2, g.y, g.size, g.font, g.width) for g in glyphs]
        book = read(glyphs + again)
        self.assertEqual(texts(book), ['<page n="3"/><note n="a"/><p>Text.</p>'])
        self.assertEqual(book.stats["characters drawn again in one place"], len(glyphs))

    def test_the_symbol_range_is_windows_latin(self):
        self.assertEqual([t5.plain(c) for c in ("\uf041", "\uf092", "A")], ["A", "\u2019", "A"])

    def test_a_page_set_again_over_its_old_text_is_read_as_the_book_has_it(self):
        old, new = line(680, "the old words", 10.5), line(680, "a new wording", 9.5)
        for g in new:
            g.font = "HoeflerText-Regular"
        stats: Counter = Counter()
        (page_number,) = t5.ON_TOP
        self.assertEqual(t5.as_in_the_book(page_number, old + new, stats), old)
        self.assertEqual(list(stats.values()), [len("anewwording")])
        self.assertEqual(t5.as_in_the_book(page_number + 1, old, stats), old)

    def test_anything_unexpected_stops(self):
        good = ["one~a"], [(12, "~aText.")], "1. Made Up"
        bad = {
            "the page number": page(5, *good),
            "an ayah left out": page(3, ["one ^3 three~a"], *good[1:]),
            "a surah left out": page(3, good[0], good[1], "2. Made Up"),
            "text before the first note": page(3, good[0], [(12, "Text.")], good[2]),
            "a raised letter inside a note": page(3, good[0], [(12, "~aText~b more.")], good[2]),
            "a small line above the translation": page(3, *good) + line(690, "What is this?", 9.5),
        }
        for what, glyphs in bad.items():
            with self.subTest(what), self.assertRaises(ValueError):
                read(glyphs)


def note(p: int, letter: str, words: int = 50) -> t5.Note:
    return t5.Note(p, letter, [[(p, line(0, "w " * words, 9.5))]])


class Ranges(unittest.TestCase):
    def ranges(self, notes, markers, placed=None, not_notes=(), read_as=None):
        got = t5.note_ranges(notes, [t5.Marker(*m) for m in markers], placed or {}, set(not_notes), read_as or {})
        return t5.record_keys(got)

    def test_from_the_last_marker_to_its_own(self):
        self.assertEqual(self.ranges(
            [note(1, "a"), note(1, "b"), note(1, "c"), note(2, "a")],
            [(1, "a", 2, 5, 9, 0), (1, "b", 2, 7, 3, 4), (1, "c", 2, 7, 7, 0), (2, "a", 3, 2, 4, 0)]),
            ["2:1-5", "2:6-7", "2:7", "3:1-2"])

    def test_a_short_note_inside_an_ayah_does_not_end_the_group(self):
        self.assertEqual(self.ranges([note(1, "a", 4), note(1, "b")], [(1, "a", 2, 3, 2, 5), (1, "b", 2, 4, 9, 0)]),
                         ["2:3", "2:1-4"])

    def test_a_letter_printed_twice_reaches_its_last_place(self):
        self.assertEqual(self.ranges([note(1, "a")], [(1, "a", 2, 3, 9, 0), (1, "a", 2, 6, 9, 0)]), ["2:1-6"])

    def test_notes_and_letters_settled_by_hand(self):
        notes = [note(1, "a"), note(1, "b"), note(1, "c"), note(2, "a"), note(2, "b")]
        markers = [(1, "a", 2, 3, 9, 0), (1, "x", 2, 4, 9, 0), (2, "a", 2, 8, 9, 0), (2, "a", 2, 9, 9, 0)]
        self.assertEqual(self.ranges(notes, markers, {(1, "b"): (None, "same"), (1, "c"): ((2, 2), "own")},
                                     {(1, "x")}, {(2, "a", 2, 9): "b"}),
                         ["2:1-3", "2:1-3#2", "2:2", "2:4-8", "2:9"])

    def test_what_is_not_settled_stops(self):
        a = (1, "a", 2, 3, 9, 0)
        for what, args in {
            "a note without its letter": ([note(1, "a"), note(1, "b")], [a]),
            "a letter without its note": ([note(1, "a")], [a, (1, "b", 2, 4, 9, 0)]),
            "placed by hand, but printed": ([note(1, "a")], [a], {(1, "a"): ((2, 3), "")}),
            "going back": ([note(1, "a"), note(1, "b")], [a, (1, "b", 2, 2, 9, 0)]),
        }.items():
            with self.subTest(what), self.assertRaises(ValueError):
                self.ranges(*args)


class Text(unittest.TestCase):
    def book(self, *lines):
        return read(page(3, ["one~a"], [(12, s) for s in lines], "1. Made Up"))

    def test_a_split_word_is_joined_and_a_hyphened_one_kept(self):
        book = self.book("~aThe won-", "derful well-", "known co-", "worker.")
        out = texts(book, Counter({"wonderful": 2, "well-known": 1}), Counter({"co-worker": 1}))[0]
        self.assertIn("<p>The won<hyphen/>derful well-known co-worker.</p>", out)
        self.assertEqual(t5.prove(book.notes, [("1:1", out)]), [])

    def test_spaces_and_italics(self):
        out = texts(self.book("~aA   wide _line in_", "_italics_ and _more_."))[0]
        self.assertIn("<p>A   wide <i>line in italics</i> and <i>more</i>.</p>", out)

    def test_the_proof_finds_any_change(self):
        book = self.book("~aOne two-three", "four.")
        good = texts(book)[0]
        self.assertEqual(t5.prove(book.notes, read_records(write_records([("1:1", good)]))), [])
        for bad in (good.replace("One", "One,"), good.replace("four", "for"), good.replace("two-three", "twothree"),
                    good.replace("One two", "One  two"), good.replace("</p>", "</p>more"),
                    good.replace('n="a"', 'n="b"'), good.replace(" four", "</p>\n<p>four")):
            self.assertNotEqual(t5.prove(book.notes, [("1:1", bad)]), [])


class CrossCheck(unittest.TestCase):
    LONG = " ".join(f"word{k}" for k in range(20))

    def test_a_group_finds_its_notes(self):
        records = [("2:1-3", f"<p>{self.LONG}.</p>"), ("2:4", "<p>The Quran.</p>"), ("9:9", "<p>The Quran.</p>")]
        self.assertEqual(t5.match_qul(records, [("2:1,2:2", self.LONG), ("9:9", "The Quran."), ("5:5", "Other words here")]),
                         [[0], [2], []])

    def test_only_words_that_differ_are_listed(self):
        self.assertEqual(t5.differences("<p>One look-out, <i>two</i> three.</p>", "One look out two four."), [("four", "three")])


if __name__ == "__main__":
    unittest.main()
