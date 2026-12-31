"""Tests for script 15 on made-up lines, tables and texts: the English lines and their spaces, the Urdu letters, ayahs
and spaces, the database and the new files.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_15_*"
"""

from __future__ import annotations

import contextlib
import csv
import io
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
import t05_tazkir_print_import as t05  # noqa: E402
from pdf_text import Glyph  # noqa: E402
from urdu_print import Mark, Unit  # noqa: E402

t01 = common.load_script("01_text_import.py")
t08 = common.load_script("08_translations_import.py")
t14 = common.load_script("14_text.py")
p15 = common.load_script("15_print_translations.py")

A, B, D, R, W, S = "\u0627", "\u0628", "\u062f", "\u0631", "\u0648", "\u0633"      # A, D, R and W do not join
SIZE, SMALL = 10.5, 6.3


def glyphs(*runs: tuple[str, float, float]) -> list[Glyph]:
    """Characters 5 wide, from runs of (text, size, gap before the run)."""
    out, x = [], 100.0
    for text, size, gap in runs:
        x += gap
        for ch in text:
            out.append(Glyph(ch, x, 600.0, size, "F", 5))
            x += 5
    return out


def units(texts: str, row=(1, 100.0)) -> list[Unit]:
    """The units of a line, given with | between them."""
    return [Unit(t, row) for t in texts.split("|")]


class EnglishLines(unittest.TestCase):
    def put(self, *runs, ayah: int = 1) -> list[tuple[int, str]]:
        book = p15.English()
        book.surah, book.ayah = 2, ayah
        with unittest.mock.patch.object(t05.Book, "_translation"):       # the numbers are checked there
            book._translation(30, t05.Line(600.0, glyphs(*runs)))
        self.stats = book.stats
        return [(k[1], text) for k, lines in book.lines.items() for *_, text in lines]

    def test_a_line_is_cut_at_the_ayah_numbers_and_loses_the_letters_of_notes(self):
        self.assertEqual(self.put(("one two ", SIZE, 0), ("12", SMALL, 0), ("three", SIZE, 0), ("a", SMALL, 0),
                                  (" four", SIZE, 0), ayah=12),
                         [(11, "one two "), (12, "three four")])

    def test_a_space_that_is_only_a_gap(self):
        self.assertEqual(self.put(("one", SIZE, 0), ("two", SIZE, 2.6)), [(1, "one two")])
        self.assertEqual(self.put(("one", SIZE, 0), ("two", SIZE, 0.7)), [(1, "onetwo")])

    def test_a_space_set_at_the_size_of_a_notes_letter(self):
        self.assertEqual(self.put(("one,", SIZE, 0), ("a ", SMALL, 0), ("two", SIZE, 0)), [(1, "one, two")])
        self.assertEqual(self.stats["spaces set small, or only as a gap"], 1)
        # nothing is added where the sign belongs to the word before it
        self.assertEqual(self.put(("one", SIZE, 0), ("a ", SMALL, 0), ("?", SIZE, 0)), [(1, "one?")])
        self.assertEqual(self.put(("one", SIZE, 0), ("a", SMALL, 0), (", two", SIZE, 0)), [(1, "one, two")])

    def test_the_basmala_is_an_ayah_only_at_the_start(self):
        book = p15.English()
        with unittest.mock.patch.object(t05.Book, "_basmala"):
            for page in (t05.FIRST, t05.FIRST + 1):
                book._basmala(page, t05.Line(600.0, glyphs((f"p{page}", SIZE, 0))))
        self.assertEqual({k: [t for *_, t in v] for k, v in book.lines.items()}, {(1, 1): [f"p{t05.FIRST}"]})

    def test_a_paragraph_starts_a_group(self):
        book = p15.English()
        book.surah = 2
        with unittest.mock.patch.object(t05.Book, "_translation"), unittest.mock.patch.object(t05.Book, "_title"):
            for page, y, runs in ((30, 600, (("1", SMALL, 0), ("Alif", SIZE, 0))),
                                  (30, 580, (("rest ", SIZE, 0), ("2", SMALL, 0), ("two", SIZE, 0))),  # starts inside ayah 1
                                  (30, 567, (("3", SMALL, 0), ("three", SIZE, 0))),                    # the next line
                                  (30, 548, (("4", SMALL, 0), ("four", SIZE, 0))),                     # after a gap
                                  (31, 600, (("5", SMALL, 0), ("five", SIZE, 0)))):                    # a new page
                book._translation(page, t05.Line(float(y), glyphs(*runs)))
            book._title("3.")
            book.surah = 3
            book._translation(31, t05.Line(588.0, glyphs(("1", SMALL, 0), ("one", SIZE, 0))))
        self.assertEqual(book.starts, {(2, 1), (2, 4), (2, 5), (3, 1)})

    def test_joining_lines(self):
        c: Counter = Counter()
        lines = [(1, 600, "Alif "), (1, 580, "self-"), (1, 567, "made one\u2014"), (1, 554, "two "), (2, 700, "three"),
                 (2, 687, " \u2014 four"), (2, 674, " ")]
        self.assertEqual(p15.join_lines(lines, c), "Alif\nself-made one\u2014two three\u2014 four")
        self.assertEqual((c["paragraphs after the first"], c["line ends at a hyphen or a dash, no space"]), (1, 3))


class Italics(unittest.TestCase):
    def put(self, text: str) -> str:
        """An ayah printed as given, its italic characters between underscores."""
        line, italic = [], False
        for g in glyphs((text, SIZE, 0)):
            if g.text == "_":
                italic = not italic
                continue
            g.font = "F,Italic" if italic else "F"
            line.append(g)
        book = p15.English()
        book.surah, book.ayah = 2, 1
        with unittest.mock.patch.object(t05.Book, "_translation"), \
                unittest.mock.patch.object(t05, "read_print", lambda path, b: b):
            book._translation(30, t05.Line(600.0, line))
            with unittest.mock.patch.object(p15, "English", lambda: book):
                self.edition = p15.read_english(Path())
        self.assertEqual(self.edition.errors, [])
        return self.edition.texts[(2, 1)]

    def test_the_pages_on_which_an_ayah_stands(self):
        book = p15.English()
        first = t05.OFFSET + 1
        for k, lines in (((2, 1), [(first, 600, "one "), (first + 1, 700, "two")]),
                         ((2, 2), [(first + 1, 700, "three"), (first + 2, 700, " ")])):      # only a space on the next page
            book.lines[k] = lines
        with unittest.mock.patch.object(t05, "read_print", lambda path, b: book), \
                unittest.mock.patch.object(p15, "join_lines", lambda lines, c: "x"):
            self.assertEqual({k: str(p) for k, p in p15.read_english(Path()).pages.items()}, {(2, 1): "1-2", (2, 2): "2"})

    def test_an_italic_word_without_the_spaces_at_its_ends(self):
        self.assertEqual(self.put("pay _alms _duly"), "pay <i>alms</i> duly")
        self.assertEqual(self.put("_One Two_"), "<i>One Two</i>")
        self.assertEqual(self.put("a_ _b _c, _d"), "a b <i>c,</i> d")
        self.assertEqual(self.edition.counts["italic characters, without spaces"], 2)
        self.assertEqual(self.put("none here"), "none here")
        self.assertEqual(p15.check(p15.Edition({(2, 1): "<i> a</i>"}), [(2, 1)]),
                         ["1 ayahs without a page, first 2:1", "1 ayahs with spaces at an end, first 2:1"])

    def test_a_paragraph_ends_a_stretch(self):
        self.assertEqual(p15.with_italics("ab\nc d", [True] * 4), "<i>ab</i>\n<i>c d</i>")


class UrduAyahs(unittest.TestCase):
    DUE = [(1, 1), (1, 2), (2, 1), (2, 2)]
    ONE, TWO = "\u06f1", "\u06f2"

    def book(self) -> p15.Ayahs:
        book = p15.Ayahs(self.DUE)
        book.line(18, units(f"{self.ONE}|{p15.FULL_STOP}|{B}|{A}"))
        return book

    def text(self, book: p15.Ayahs) -> dict:
        return {k: p15.joined(u) for k, u in book.units.items()}

    def test_a_line_is_cut_at_the_numbers(self):
        book = self.book()
        book.line(18, units(f"{S}|{self.TWO}|{p15.FULL_STOP}|{p15.STAR}|{D}"))
        self.assertEqual(self.text(book), {(1, 1): B + A + S, (1, 2): D})
        self.assertEqual(p15.joined(book.left_out), f"{self.ONE}{p15.FULL_STOP}{self.TWO}{p15.FULL_STOP}{p15.STAR}")

    def test_a_comment_starts_a_group(self):
        book = p15.Ayahs([(1, 1), (1, 2), (1, 3), (1, 4)])
        for above, figure in ((0, self.ONE), (0, self.TWO), (3, "\u06f3"), (3, "\u06f4")):
            book.below(above)
            book.line(18, units(f"{figure}|{p15.FULL_STOP}|{B}"))
        self.assertEqual(book.starts, {(1, 1), (1, 3)})

    def test_the_basmala_above_a_surah_is_left_out_there_only(self):
        book = self.book()
        book.line(18, units(f"{self.TWO}|{p15.FULL_STOP}|{D}"))
        book.line(19, units(f"{B}|{A}"))
        book.line(19, units(f"{self.ONE}|{p15.FULL_STOP}|{R}"))
        book.line(19, units(f"{B}|{A}"))        # the same words inside a surah are its text
        self.assertEqual(self.text(book), {(1, 1): B + A, (1, 2): D, (2, 1): R + B + A})
        self.assertEqual(list(book.basmala), [2])

    def test_a_number_that_is_not_the_next_ayahs(self):
        with unittest.mock.patch.object(p15.t06, "NOT_AYAHS", {(20, "1")}):
            book = self.book()
            book.line(20, units(f"{W}|{self.ONE}"))
            self.assertEqual(self.text(book), {(1, 1): B + A + W + self.ONE})
            for bad in (f"{W}|{self.ONE}", f"{self.TWO}|{W}"):      # not listed for this page; no sign after it
                with self.subTest(ascii(bad)), self.assertRaises(ValueError):
                    self.book().line(21, units(bad))
        with self.assertRaises(ValueError):
            p15.Ayahs(self.DUE).line(18, units(W))

    def test_signs_drawn_after_the_word_they_stand_before(self):
        a, b, c = (Unit(t, (48, 1.0), marks=[n]) for t, n in ((A, 360), (B, 361), (W, 362)))
        self.assertEqual(p15.read_first([a, b, c]), [a, c, b])
        a, b, c = (Unit(t, (49, 1.0), marks=[n]) for t, n in ((A, 360), (B, 361), (W, 362)))
        self.assertEqual(p15.read_first([a, b, c]), [a, b, c])


class UrduSpaces(unittest.TestCase):
    def set(self, texts: str, gaps: list[bool], counted: str, right: str) -> str | None:
        us = units(texts)
        return p15.urdu_text(us, gaps) if p15.set_spaces(us, gaps, counted, right) else None

    def test_a_space_moved_taken_out_and_put_in(self):
        F, T = False, True
        self.assertEqual(self.set(f"{B}|{A}|{R}|{S}", [F, T, F], f"{B}{A} {R}{S}", f"{B}{A}{R} {S}"), f"{B}{A}{R} {S}")
        self.assertEqual(self.set(f"{D}|{A}|{W}", [T, F], f"{D} {A}{W}", f"{D}{A}{W}"), f"{D}{A}{W}")
        self.assertEqual(self.set(f"{D}|{A}|{W}", [T, F], f"{A}{W}", f"{A} {W}"), f"{D} {A} {W}")

    def test_only_a_whole_place_and_only_the_first(self):
        F, T = False, True
        # the same letters inside a longer word are another word
        self.assertEqual(self.set(f"{A}|{W}|{D}|{A}|{W}", [F, F, T, F], f"{A}{W}", f"{A} {W}"), f"{A}{W}{D} {A} {W}")
        self.assertEqual(self.set(f"{A}|{W}|{A}|{W}", [F, T, F], f"{A}{W}", f"{A} {W}"), f"{A} {W} {A}{W}")
        self.assertIsNone(self.set(f"{A}|{W}|{D}", [F, F], f"{A}{W}", f"{A} {W}"))
        # one shape is never cut
        self.assertIsNone(self.set(f"{B}{A}|{W}", [F], f"{B}{A}{W}", f"{B} {A}{W}"))

    def test_a_row_that_changes_a_letter_is_an_error(self):
        with self.assertRaises(ValueError):
            self.set(f"{A}|{W}", [False], f"{A}{W}", f"{A} {D}")


class UrduTables(unittest.TestCase):
    def row(self, char: str, text: str, uses: int) -> dict:
        return {"font": "F", "char": f"{ord(char):04x}", "width": "", "face": "", "text": text, "uses": str(uses)}

    def test_the_translations_own_names_win(self):
        get = p15.Letters([self.row("a", A, 9), self.row("b", B, 9)], [self.row("a", D, 1)])
        self.assertEqual([get(Mark(0, "F", c, 1, 0.0, 0.0, 10.0, 5.0)) for c in "ab"], [D, B])
        self.assertEqual(get.wrong_uses(), [])          # letters.csv counts the comments' uses, not these
        get(Mark(0, "F", "a", 1, 0.0, 0.0, 10.0, 5.0))
        self.assertEqual(len(get.wrong_uses()), 1)

    def test_a_glyph_in_two_placed_words_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            placed = ["page", "line", "before", "kind", "glyphs", "left", "right", "text"]
            letters = ["font", "char", "width", "face", "text", "uses"]
            word = ["20", "100.0", "0", "pieces", "3-5", "1", "2", B]
            for name, fields, rows in (("placed.csv", placed, [word]), ("translation_placed.csv", placed, [word]),
                                       ("translation_outlined.csv", ["page", "line", "text"], []),
                                       ("letters.csv", letters, []), ("translation_letters.csv", letters, [])):
                with open(Path(tmp) / name, "w", encoding="utf-8", newline="") as f:
                    csv.writer(f).writerows([fields, *rows])
            with self.assertRaisesRegex(ValueError, "twice"):
                p15.read_tables(Path(tmp))


class UrduSpaces(unittest.TestCase):
    """Units that do not join, where only the count of words can tell a space."""
    ONE, TWO = A + D, W + R

    def spaced(self, line: str, texts: list[str], rows: list[tuple[str, str]] = ()) -> str:
        words = p15.Vocabulary(texts, [{"kind": k, "words": w} for k, w in rows])
        us = units(line)
        self.counts: Counter = Counter()
        return p15.urdu_text(us, p15.urdu_gaps(us, words, self.counts)[0])

    def test_a_word_the_comments_lack(self):
        line, texts = "|".join(self.ONE + self.TWO), [f"{A} {B} {self.TWO}"] * 30
        self.assertEqual(self.spaced(line, texts, [("word", self.ONE)]), f"{self.ONE} {self.TWO}")

    def test_a_word_never_cut_in_two(self):
        line, texts = "|".join(self.ONE + self.TWO), [f"{self.ONE} {self.TWO}"] * 50
        self.assertEqual(self.spaced(line, texts), f"{self.ONE} {self.TWO}")
        self.assertEqual(self.spaced(line, texts, [("together", self.ONE + self.TWO)]), self.ONE + self.TWO)

    def test_words_never_written_together(self):
        line, texts = "|".join(self.ONE + self.TWO), [self.ONE + self.TWO] * 50
        self.assertEqual(self.spaced(line, texts), self.ONE + self.TWO)
        self.assertEqual(self.spaced(line, texts, [("apart", f"{self.ONE} {self.TWO}")]), f"{self.ONE} {self.TWO}")

    def test_a_lines_end_is_always_a_space(self):
        words = p15.Vocabulary([], [{"kind": "together", "words": self.ONE + self.TWO}])
        us = units("|".join(self.ONE)) + units("|".join(self.TWO), (1, 80.0))
        self.assertEqual(p15.urdu_text(us, p15.urdu_gaps(us, words, Counter())[0]), f"{self.ONE} {self.TWO}")


FIELDS = ["id", "source", "name", "author", "year", "license", "license_status", "note", "notes_edition_id",
          "duplicate_of"]


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)
        self.db, self.root = self.out / "content.sqlite", self.out / "text"
        with contextlib.redirect_stdout(io.StringIO()):
            assert t01.run(common.SAMPLES_DIR, self.db, self.out / "r", partial=True) == 0
            assert t08.run(common.SAMPLES_DIR, self.db, self.out / "r", partial=True) == 0
        self.keys = self.q("SELECT surah_no, ayah_no FROM ayah ORDER BY 1, 2")
        self.texts = {i: {k: f"{i} {k[0]} {k[1]}" for k in self.keys} for i in p15.FILES}
        self.pages = {k: p15.translation_pages.Span(3 + i, 3 + i + i % 2) for i, k in enumerate(self.keys)}
        self.rows(["en.sahih", "tanzil", "", "", "", "x", "recorded", "", "", p15.ENGLISH],
                  [p15.ENGLISH, "print", "N", "Au", "2016", "x", "private_only", "", "", ""],
                  [p15.URDU, "print", "M", "Au", "2023", "x", "private_only", "", "", ""])
        self.root.mkdir()
        t14.write_csv(self.root / "books.csv", t14.BOOKS_FIELDS, [{"edition_id": "zz.last", "format": "plain"}])

    def rows(self, *rows):
        with (self.out / "t.csv").open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([FIELDS, *rows])

    def q(self, sql):
        con = sqlite3.connect(self.db)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()

    def run15(self, init=False, replace=None, ends=False, **change):
        pdf = self.out / "print.pdf"
        pdf.write_bytes(b"made up")
        files = {i: (pdf, change.get("sha", common.sha256_of(pdf)), "url", "2026-12-24", "A print.") for i in p15.FILES}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), unittest.mock.patch.multiple(
                p15, FILES=files, read_english=lambda path: p15.Edition(dict(self.texts[p15.ENGLISH]), pages=self.pages),
                read_urdu=lambda path, due, words: p15.Edition(dict(self.texts[p15.URDU]), pages=self.pages)), \
                unittest.mock.patch.multiple(p15.t06, QUL=pdf, read_qul=lambda path: [("1:1", A)]), \
                unittest.mock.patch.object(common, "PROJECT_ROOT", self.out), \
                unittest.mock.patch.object(p15, "TABLES", self.tables()):
            code = p15.run(self.db, self.out / "r", self.root, self.out / "t.csv", init, replace, ends)
        return code, buf.getvalue()

    def tables(self) -> Path:
        for name in ("letters.csv", "placed.csv", *p15.OWN_TABLES):
            (self.out / name).write_text("kind,words,from\n", encoding="utf-8")
        return self.out

    def test_the_database_and_a_second_run(self):
        before = self.q("SELECT count(*) FROM quran_translation_text")[0][0]
        for _ in range(2):
            code, said = self.run15()
            self.assertEqual(code, 0, said)
            self.assertEqual(self.q("SELECT count(*) FROM quran_translation_text")[0][0], before + 2 * len(self.keys))
        self.assertEqual(self.q("SELECT language, direction, source, year FROM edition "
                                f"WHERE edition_id = '{p15.URDU}'"), [("ur", "rtl", p15.SOURCE, 2023)])
        self.assertEqual(self.q("SELECT duplicate_of FROM edition WHERE edition_id = 'en.sahih'"), [(p15.ENGLISH,)])
        self.assertEqual(self.q(f"SELECT text FROM quran_translation_text WHERE edition_id = '{p15.ENGLISH}' "
                                "AND surah_no = 1 AND ayah_no = 2"), [(f"{p15.ENGLISH} 1 2",)])
        self.assertFalse((self.root / "quran").exists())        # without --init

    def test_the_last_pages_are_added_alone(self):
        self.assertEqual(self.run15(init=True)[0], 0)
        tp = p15.translation_pages
        for i in p15.FILES:
            tp.write(self.root, i, {k: tp.Span(p.first, p.first) for k, p in self.pages.items()})
        before = self.db.read_bytes()
        code, out = self.run15(ends=True)
        self.assertEqual((code, out.count(f"{len(self.keys) // 2:,} last pages added")), (0, 2), out)
        self.assertEqual(self.db.read_bytes(), before)
        for i in p15.FILES:
            self.assertEqual(tp.read(self.root / "quran-pages" / f"{i}.csv"), (self.pages, []))

    def test_new_files_are_written_once_and_never_again(self):
        self.assertEqual(self.run15(init=True)[0], 0)
        books, errors = t14.read_csv(self.root / "books.csv", t14.BOOKS_FIELDS)
        self.assertEqual(([r["edition_id"] for r in books], errors), ([p15.ENGLISH, p15.URDU, "zz.last"], []))
        path = self.root / "quran" / p15.ENGLISH / "001.md"
        ayahs, errors = t14.read_surah(path.read_text(encoding="utf-8"), 1)
        self.assertEqual(({(a.surah, a.ayah): a.text for a in ayahs}, errors),
                         ({k: t for k, t in self.texts[p15.ENGLISH].items() if k[0] == 1}, []))
        for i in p15.FILES:
            self.assertEqual(p15.translation_pages.read(self.root / "quran-pages" / f"{i}.csv"), (self.pages, []))
            self.assertEqual(p15.translation_groups.read(self.root / "quran-groups" / f"{i}.csv"),
                             (p15.translation_groups.from_starts(set(), self.keys), []))
        path.write_text("the user's own", encoding="utf-8")
        self.assertEqual(self.run15(init=True)[0], 0)
        self.assertEqual(path.read_text(encoding="utf-8"), "the user's own")

    def test_replace_writes_an_edition_again_but_never_over_the_users_work(self):
        self.assertEqual(self.run15(init=True)[0], 0)
        path = self.root / "quran" / p15.ENGLISH / "001.md"
        self.texts[p15.ENGLISH][(1, 2)] = "with <i>italics</i>"
        self.assertEqual(self.run15()[0], 0)
        self.assertNotIn("italics", path.read_text(encoding="utf-8"))
        code, said = self.run15(replace=p15.ENGLISH)
        self.assertEqual(code, 0, said)
        self.assertIn(f"{p15.ENGLISH}: 1 files written again", said)
        now = path.read_text(encoding="utf-8")
        self.assertIn("with <i>italics</i>", now)
        self.texts[p15.ENGLISH][(1, 2)] = "other words"
        path.write_text(now.replace("with", '<w n="1">with</w>'), encoding="utf-8", newline="\n")
        code, said = self.run15(replace=p15.ENGLISH)
        self.assertEqual(code, 1)
        self.assertIn("words are matched in 1 files, first 001.md", said)
        path.write_text(now, encoding="utf-8", newline="\n")
        t14.write_csv(self.root / "corrections.csv", t14.CORRECTIONS_FIELDS, [{"edition_id": p15.ENGLISH, "at": "1:2"}])
        code, said = self.run15(replace=p15.ENGLISH)
        self.assertEqual(code, 1)
        self.assertIn("corrections.csv has 1 of its passages", said)
        self.assertEqual(path.read_text(encoding="utf-8"), now)

    def test_what_stops_it(self):
        def fails(what, **change):
            code, said = self.run15(**change)
            self.assertEqual(code, 1, what)
            self.assertIn("Nothing written.", said)
            self.assertEqual(self.q(f"SELECT count(*) FROM edition WHERE source = '{p15.SOURCE}'"), [(0,)])
        fails("another file", sha="0")
        good = self.texts[p15.URDU]
        self.texts[p15.URDU] = {k: t for k, t in good.items() if k != (1, 2)}
        fails("an ayah left out")
        self.texts[p15.URDU] = {**good, (1, 2): "a \n b"}
        fails("spaces at a line's end")
        self.texts[p15.URDU] = good
        self.rows([p15.ENGLISH, "print", "N", "Au", "2016", "x", "private_only", "", "", ""])
        fails("no row for the Urdu")


if __name__ == "__main__":
    unittest.main()
