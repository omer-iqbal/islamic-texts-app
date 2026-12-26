"""Tests for script 16 on made-up pages and answers: the lines of the verses, the places of the note marks, the
numbers of the notes, and the text files.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_16_*"
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t14 = common.load_script("14_text.py")
y16 = common.load_script("16_yusuf_ali_1934.py")

PAGE = """<html><body><p>The book, tr. by someone</p><h3 align="center">S&#363;ra II.</h3>
<p><a name="page_7"><font size="1" color="green">p. 7</font></A></p>
<p><i>In the name of the test,<br> Most made up.</i></p><h5 align="center">SECTION 1.</h5>
<p>1. A first line<br> Of <i>zeal</i> &#8212;  and more,</p>
<p>2. The second verse begins</p> <p><a name="page_8"><font size="1">p. 8</font></A></p>
<p>And ends on a new page.</p>
<p><div class="filenav"><CENTER><A HREF="x.htm">Next: another</A></CENTER></div>
"""


def answer(*rows: str) -> str:
    return json.dumps({"d": json.dumps({"transContent": [list(rows)]})})


def row(verse: str, *notes: str) -> str:
    items = "".join(f"<li>{n}</li>" for n in notes)
    return f'<div><div>{verse}</div><div class="trans-commentary"><div class="type1-100"><ul>{items}</ul></div></div></div>'


class Verses(unittest.TestCase):
    def test_lines_italics_pages(self):
        v = y16.read_verses(PAGE)
        self.assertEqual(v.texts, {1: "A first line\nOf <i>zeal</i> \u2014 and more,",
                                   2: "The second verse begins\nAnd ends on a new page."})
        self.assertEqual(v.pages, {1: 7, 2: 7})
        self.assertEqual(v.errors, [])
        self.assertEqual(v.counts["lines above the first verse (the basmala)"], 2)

    def test_the_web_pages_own_numbers_are_left_out(self):
        page = PAGE.replace("1. A", '1. <span class="margnote"><FONT SIZE="-1">4</FONT></span> A').replace(
            "and more,", 'and more,<br> <font size="1" color="green">p. 80l</font>')
        self.assertEqual(y16.read_verses(page).texts, y16.read_verses(PAGE).texts)

    def test_verses_under_the_numbers_of_the_ayahs(self):
        v = y16.Verses(texts={1: "a", 2: "b1", 3: "b2", 4: "c", 5: "d\nOr e", 6: "f"}, pages={n: n for n in range(1, 7)})
        y16.by_ayah(v, 2, 5, "Or")
        self.assertEqual(v.texts, {1: "a", 2: "b1\nb2", 3: "c", 4: "d", 5: "Or e", 6: "f"})
        self.assertEqual(v.pages, {1: 1, 2: 2, 3: 4, 4: 5, 5: 5, 6: 6})
        y16.by_ayah(v, 2, 5, "Nor")
        self.assertTrue(v.errors)

    def test_a_number_out_of_order_is_an_error(self):
        self.assertTrue(y16.read_verses(PAGE.replace("<p>2. The", "<p>4. The")).errors)


class Notes(unittest.TestCase):
    def test_answer(self):
        c = Counter()
        got = y16.read_notes(answer("<p>basmala</p>", '<div><div class="suraIntro">Long.</div><div>One verse.</div></div>',
                                    row("Two:<sup>1</sup> words", '<em>Cf.</em> <a href="/#5:3">5:3</a>.<br/>More')), 2, c)
        self.assertEqual(got, {1: ("One verse.", []), 2: ("Two:\x01 words", ["*Cf.* 5:3.\nMore"])})
        self.assertEqual(c["introductions not used"], 1)
        with self.assertRaises(ValueError):
            y16.read_notes(answer("a", "b", "c"), 1, c)


    def test_italics_inside_italics_and_a_quotation(self):
        self.assertEqual(y16.note_text("One <em>two <em>three</em> four</em>:<blockquote>Five</blockquote>six", Counter()),
                         "One *two three four*:\nFive\nsix")


class Places(unittest.TestCase):
    def marked(self, verse: str, other: str) -> tuple[str, list[bool]]:
        plain, marks = "", []
        for part in other.split("^"):
            plain += part
            marks.append(len(plain))
        got = y16.place(verse, plain, marks[:-1])
        out, last = "", 0
        for at, _ in got:
            out += verse[last:at] + "^"
            last = at
        return out + verse[last:], [s for _, s in got]

    def test_behind_the_word_and_its_signs(self):
        self.assertEqual(self.marked("Of the worlds;\nMost kind", "of the worlds;^ most^ kind"),
                         ("Of the worlds;^\nMost^ kind", [True, True]))
        self.assertEqual(self.marked('Hear,\u2014"and heed', "hear^,- and heed"), ('Hear^,\u2014"and heed', [True]))
        self.assertEqual(self.marked('He said: "Go"', "he said:^ \u201cGo\u201d"), ('He said:^ "Go"', [True]))

    def test_one_word_in_two_ways(self):
        self.assertEqual(self.marked("Slay the wrong-\ndoers); that", "slay the wrongdoers)^; that"),
                         ("Slay the wrong-\ndoers)^; that", [True]))
        self.assertEqual(self.marked("dwelling therein for ever.", "dwelling therein forever.^"),
                         ("dwelling therein for ever.^", [True]))

    def test_italics_are_not_words(self):
        self.assertEqual(self.marked("The <i>Hajj</i> or <i>'umra</i> in", "the Hajj or 'umra^ in"),
                         ("The <i>Hajj</i> or <i>'umra</i>^ in", [True]))

    def test_words_that_are_not_there_are_not_certain(self):
        self.assertEqual(self.marked("One two.", "One two. Three four^ five")[1], [False])


class Joining(unittest.TestCase):
    def test_numbers_by_order_and_a_note_only_the_old_file_has(self):
        m = y16.Made()
        y16.join((2, 1), "One two\nThree four.", ("One\x01 two three four.\x01", ["The first note here", "Other words now"]),
                 "One[^7] two[^8] three four[^9].",
                 {"7": "The first note here", "8": "Only in the old file", "9": "Other words now"}, m)
        self.assertEqual(m.texts[2, 1], "One[^7] two[^8]\nThree four.[^9]")
        self.assertEqual([(n, t) for _, n, t in m.notes],
                         [("7", "The first note here"), ("8", "Only in the old file"), ("9", "Other words now")])
        self.assertEqual(m.from_old, [((2, 1), "8")])
        self.assertEqual(y16.check(m, {(2, 1): "One two\nThree four."}, [(2, 1)]), [])

    def test_a_rewritten_note_keeps_its_number(self):
        self.assertEqual(y16.pair(["nothing like it", "same words"], ["quite another text", "same words"]), [0, 1])

    def test_the_next_verse_repeated_is_left_out(self):
        m = y16.Made()
        y16.join((2, 1), "One two.", ("One two. Three\x01 four.", ["A note"]), "One two. Three[^5] four.", {"5": "A note"}, m,
                 frozenset({"5"}))
        self.assertEqual((m.texts[2, 1], m.notes, m.repeated), ("One two.", [], [((2, 1), "5")]))

    def test_the_check_finds_a_changed_word(self):
        m = y16.Made(texts={(2, 1): "One too."})
        self.assertTrue(y16.check(m, {(2, 1): "One two."}, [(2, 1)]))


class Files(unittest.TestCase):
    def test_new_files_once(self):
        m = y16.Made(texts={(1, 1): "One[^7]\nTwo"}, notes=[((1, 1), "7", "A note\nMore")])
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            t14.write_csv(root / "books.csv", t14.BOOKS_FIELDS, [])
            (root / "quran").mkdir()
            self.assertEqual(y16.write_new(root, m), "1 files")
            self.assertEqual((root / "quran" / y16.EDITION / "001.md").read_text(encoding="utf-8"),
                             "## 1:1\n\nOne[^7]\n\nTwo\n\n[^7]: A note\n\n    More\n")
            self.assertEqual(y16.write_new(root, m), "nothing, it is there")


if __name__ == "__main__":
    unittest.main()
