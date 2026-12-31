"""Tests for script 16 on made-up pages and answers: the lines of the verses, the places of the note marks, the
numbers of the notes, and the text files.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_16_*"
"""

from __future__ import annotations

import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
import unittest.mock
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t14 = common.load_script("14_text.py")
y16 = common.load_script("16_yusuf_ali_1934.py")

FIELDS = ["id", "source", "name", "author", "year", "license", "license_status", "note", "notes_edition_id", "duplicate_of"]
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
        self.assertEqual({a: str(p) for a, p in v.pages.items()}, {1: "7", 2: "7-8"})
        self.assertEqual(v.errors, [])
        self.assertEqual(v.counts["lines above the first verse (the basmala)"], 2)

    def test_the_web_pages_own_numbers_are_left_out(self):
        page = PAGE.replace("1. A", '1. <span class="margnote"><FONT SIZE="-1">4</FONT></span> A').replace(
            "and more,", 'and more,<br> <font size="1" color="green">p. 80l</font>')
        self.assertEqual(y16.read_verses(page).texts, y16.read_verses(PAGE).texts)

    def test_verses_under_the_numbers_of_the_ayahs(self):
        v = y16.Verses(texts={1: "a", 2: "b1", 3: "b2", 4: "c", 5: "d\nOr e", 6: "f"}, pages={n: y16.translation_pages.Span(n, n) for n in range(1, 7)})
        y16.by_ayah(v, 2, 5, "Or")
        self.assertEqual(v.texts, {1: "a", 2: "b1\nb2", 3: "c", 4: "d", 5: "Or e", 6: "f"})
        self.assertEqual({a: str(p) for a, p in v.pages.items()}, {1: "1", 2: "2-3", 3: "4", 4: "5", 5: "5", 6: "6"})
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
            self.assertEqual(y16.write_new(root, m.texts, y16.EDITION, m.notes), "1 files")
            self.assertEqual((root / "quran" / y16.EDITION / "001.md").read_text(encoding="utf-8"),
                             "## 1:1\n\nOne[^7]\n\nTwo\n\n[^7]: A note\n\n    More\n")
            self.assertEqual(y16.write_new(root, m.texts, y16.EDITION, m.notes), "nothing, it is there")
            self.assertEqual(y16.write_new(root, m.texts, y16.TYPED, m.notes), "1 files")
            books, _ = t14.read_csv(root / "books.csv", t14.BOOKS_FIELDS)
            self.assertEqual([b["edition_id"] for b in books], [y16.TYPED, y16.EDITION])


class Run(unittest.TestCase):
    """One surah of two verses: the two editions start as the same text, and the typed one is hidden as a copy."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)
        for path, text in [(y16.VERSES / "yaq001.htm", PAGE), (y16.NUMBERS, "|1|1|\nA first line Of zeal[^7] and more,\n\n"
                            "[^7] A note\n\n|1|2|\nThe second verse begins\n"),
                           (y16.NOTES / "001.json", answer(row("A first line Of zeal<sup>1</sup> and more,", "A note"),
                                                           row("The second verse begins And ends on a new page.")))]:
            (self.out / "raw" / path).parent.mkdir(parents=True, exist_ok=True)
            (self.out / "raw" / path).write_text(text, encoding="utf-8")
        self.db = self.out / "content.sqlite"
        con = common.connect(self.db)
        with con:
            con.execute("CREATE TABLE ayah (surah_no INT, ayah_no INT, PRIMARY KEY (surah_no, ayah_no))")
            con.execute("CREATE TABLE word (word_id INTEGER PRIMARY KEY, surah_no INT, ayah_no INT)")
            con.executemany("INSERT INTO ayah VALUES (1, ?)", [(1,), (2,)])
            con.executemany("INSERT INTO word VALUES (?, 1, ?)", [(1, 1), (2, 1), (3, 2)])
            common.load_script("13_corpus_editions.py").quran_schema.ensure(
                con, ["edition", "edition_name", "quran_translation_text", "quran_commentary"])
        con.close()
        self.references = self.out / "refs.csv"
        self.references.write_text("ayah,note,typed,print\n", encoding="utf-8")
        self.table = self.out / "t.csv"
        t14.write_csv(self.table, FIELDS, [dict(zip(FIELDS, r)) for r in [
            [y16.TYPED, "typed", "T 1934", "Au", "1934", "x", "recorded", "", "", y16.EDITION],
            [y16.EDITION, "typed", "T 1938", "Au", "1938", "x", "recorded", "", "", ""]]])

    def q(self, sql):
        con = sqlite3.connect(self.db)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()

    def run16(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), unittest.mock.patch.object(common, "PROJECT_ROOT", self.out):
            code = y16.run(self.out / "raw", self.db, self.out / "r", self.out / "text", self.table, references=self.references)
        return code, buf.getvalue()

    def test_both_editions(self):
        for _ in range(2):  # a second run replaces them
            code, out = self.run16()
            self.assertEqual(code, 0, out)
            self.assertEqual(self.q("SELECT edition_id, year, duplicate_of FROM edition ORDER BY 1"),
                             [(y16.TYPED, 1934, y16.EDITION), (y16.EDITION, 1938, None)])
            for i in y16.EDITIONS:
                self.assertEqual(self.q(f"SELECT text FROM quran_translation_text WHERE edition_id = '{i}' AND ayah_no = 1"),
                                 [("A first line\nOf <i>zeal</i>[^7] \u2014 and more,",)])
                self.assertEqual(self.q(f"SELECT first_word_id, last_word_id, note_no, text FROM quran_commentary WHERE edition_id = '{i}'"),
                                 [(1, 2, "7", "A note")])

    def test_curly_quote_marks_in_the_1938_edition_only(self):
        page, numbers = self.out / "raw" / y16.VERSES / "yaq001.htm", self.out / "raw" / y16.NUMBERS
        for f in (page, numbers):
            f.write_text(f.read_text(encoding="utf-8").replace("A first line", "A 'first' line's"), encoding="utf-8")
        code, out = self.run16()
        self.assertEqual(code, 0, out)
        rows = self.q("SELECT edition_id, substr(text, 1, 16) FROM quran_translation_text WHERE ayah_no = 1 ORDER BY 1")
        self.assertEqual(rows, [(y16.TYPED, "A 'first' line's"), (y16.EDITION, "A \u2018first\u2019 line\u2019s")])
        page.write_text(page.read_text(encoding="utf-8").replace("line's", "line''s"), encoding="utf-8")
        code, out = self.run16()
        self.assertEqual(code, 1)
        self.assertIn("1:1: a quote mark that neither opens nor closes", out)

    def test_references_in_roman_numerals_in_the_1938_edition_only(self):
        site = self.out / "raw" / y16.NOTES / "001.json"
        site.write_text(site.read_text(encoding="utf-8").replace("A note", "A note: 2:45, 2:4 and Matt. 5:17 (cf. 42:15-17)"), encoding="utf-8")
        self.references.write_text("ayah,note,typed,print\n1:1,7,2:4,ii. 4\n1:1,7,42:15,xlii. 15\n", encoding="utf-8")
        code, out = self.run16()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.q("SELECT edition_id, text FROM quran_commentary ORDER BY 1"),
                         [(y16.TYPED, "A note: 2:45, 2:4 and Matt. 5:17 (cf. 42:15-17)"),
                          (y16.EDITION, "A note: 2:45, ii. 4 and Matt. 5:17 (cf. xlii. 15-17)")])
        self.references.write_text("ayah,note,typed,print\n1:1,7,3:4,iii. 4\n", encoding="utf-8")
        code, out = self.run16()
        self.assertEqual(code, 1)
        self.assertIn("1 references are not in their notes, first 1:1 7 3:4", out)
        self.references.write_text("ayah,note,typed,print\n1:1,7,2:4,iii. 4\n", encoding="utf-8")
        self.assertRaises(ValueError, self.run16)  # another surah than the typed one

    def test_references_that_the_print_has_otherwise(self):
        site = self.out / "raw" / y16.NOTES / "001.json"
        site.write_text(site.read_text(encoding="utf-8").replace("A note", "A note: 5:82, 5:3-5, Matt. 5:17-18 and Ps. 119:1"),
                        encoding="utf-8")
        rows = "1:1,7,5:82,[v. 85](quran:5:82)\n1:1,7,5:3-5,[v. 4-5](quran:5:3-5)\n1:1,7,5:17,v. 17\n1:1,7,119:1,cxix. 1\n"
        self.references.write_text("ayah,note,typed,print\n" + rows, encoding="utf-8")
        code, out = self.run16()
        self.assertEqual(code, 0, out)
        now = "A note: [v. 85](quran:5:82), [v. 4-5](quran:5:3-5), Matt. v. 17-18 and Ps. cxix. 1"
        self.assertEqual(self.q(f"SELECT text FROM quran_commentary WHERE edition_id = '{y16.EDITION}'"), [(now,)])
        refs = y16.roman_refs.read(self.references)["1:1", "7"]
        self.assertEqual(y16.roman_refs.restyle(now, refs), now)            # once is enough
        for bad in ("5:82,[vi. 85](quran:5:82)", "5:82,[v. 85](quran:5:81)", "5:3-5,v. 3-5", "151:1,cli. 1", "119:1,[cxix. 2](quran:119:1)"):
            self.references.write_text(f"ayah,note,typed,print\n1:1,7,{bad}\n", encoding="utf-8")
            self.assertRaises(ValueError, y16.roman_refs.read, self.references)

    def test_the_corpus_copy_of_the_name_must_go_first(self):
        con = sqlite3.connect(self.db)
        con.execute(y16.quran_schema.INSERT_EDITION, (y16.EDITION, "translation", "en", "ltr", "islamitexts-corpus", 1938, "x",
                                                      "recorded", "", "u", "2023-01-06", "N", None, None))
        con.commit()
        con.close()
        code, out = self.run16()
        self.assertEqual(code, 1)
        self.assertIn("the database has it from islamitexts-corpus (run 13 first)", out)


if __name__ == "__main__":
    unittest.main()
