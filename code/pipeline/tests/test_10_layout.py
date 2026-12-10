"""Tests for 10_layout.py, built from data/samples/ (pages 1-49, surahs 1-2).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import io
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t01 = common.load_script("01_text_import.py")
t10 = common.load_script("10_layout.py")


def build(out: Path) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        assert t01.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True) == 0


def run10(raw: Path, out: Path) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = t10.run(raw, out / "content.sqlite", out / "r", partial=True)
    return code, buf.getvalue()


class SampleRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        build(out)
        cls.code, cls.out = run10(common.SAMPLES_DIR, out)
        cls.con = sqlite3.connect(out / "content.sqlite")
        cls.reports = out / "r"

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.tmp.cleanup()

    def q(self, sql, *args):
        return self.con.execute(sql, args).fetchall()

    def test_passes(self):
        self.assertEqual(self.code, 0, self.out)

    def test_every_word_placed(self):
        self.assertEqual(self.q("SELECT count(*) FROM word WHERE page IS NULL OR line IS NULL"), [(0,)])
        self.assertEqual(self.q("SELECT min(page), max(page) FROM word"), [(1, 49)])

    def test_first_pages(self):
        # Page 1: header on line 1, al-Fatiha on lines 2-8 (its basmala is ayah 1).
        self.assertEqual(self.q("SELECT page, line FROM word WHERE key = '1:1:1'"), [(1, 2)])
        self.assertEqual(self.q("SELECT max(line) FROM word WHERE page = 1"), [(8,)])
        # Page 2: header, basmala, then 2:1:1 on line 3.
        self.assertEqual(self.q("SELECT line, line_type, surah FROM mushaf_line WHERE page = 2 AND line <= 2"),
                         [(1, "surah_name", 2), (2, "basmallah", None)])
        self.assertEqual(self.q("SELECT page, line FROM word WHERE key = '2:1:1'"), [(2, 3)])

    def test_last_word_of_surah_2_ends_page_49(self):
        last = self.q("SELECT key FROM word WHERE surah = 2 ORDER BY qul_id DESC LIMIT 1")[0][0]
        self.assertEqual(self.q("SELECT page, line FROM word WHERE key = ?", last), [(49, 15)])
        self.assertEqual(self.q("SELECT last_word_key FROM mushaf_line WHERE page = 49 AND line = 15"), [(last,)])

    def test_mushaf_line_rows(self):
        self.assertEqual(self.q("SELECT count(*) FROM mushaf_line"), [(721,)])
        self.assertEqual(self.q("SELECT line_type, count(*) FROM mushaf_line GROUP BY 1 ORDER BY 1"),
                         [("ayah", 718), ("basmallah", 1), ("surah_name", 2)])

    def test_line_keys_match_word_lines(self):
        # Every ayah line's first and last word sit on that line.
        bad = self.q("""SELECT m.page, m.line FROM mushaf_line m
                        JOIN word f ON f.key = m.first_word_key JOIN word l ON l.key = m.last_word_key
                        WHERE m.line_type = 'ayah'
                          AND (f.page, f.line, l.page, l.line) IS NOT (m.page, m.line, m.page, m.line)""")
        self.assertEqual(bad, [])

    def test_page_query_uses_index(self):
        plan = " ".join(r[3] for r in self.q(
            "EXPLAIN QUERY PLAN SELECT key, line FROM word WHERE page = 2 ORDER BY line, qul_id"))
        self.assertIn("word_page_line", plan)
        self.assertNotIn("TEMP B-TREE", plan)

    def test_glyph_codes(self):
        self.assertEqual(self.q("SELECT count(*) FROM word WHERE glyph_v1 IS NULL OR glyph_v1 = ''"), [(0,)])
        # 1:1:1 is drawn by one character of p1.ttf (code point only, no text).
        self.assertEqual([ord(c) for c in self.q("SELECT glyph_v1 FROM word WHERE key = '1:1:1'")[0][0]], [0xFB51])
        self.assertIn("glyphs: 6439 V1 glyph codes", self.out)

    def test_provenance(self):
        self.assertEqual(self.q("SELECT source_file FROM provenance WHERE table_name = 'mushaf_line'"),
                         [("data/samples/tarteel/qpc-v1-15-lines.db",)])

    def test_output_and_report_are_ascii(self):
        md = (self.reports / "10_layout.md").read_text(encoding="utf-8")
        self.assertTrue(md.isascii())
        self.assertTrue(self.out.isascii())
        self.assertIn("words per ayah line, most", md)


class Failures(unittest.TestCase):
    """Each test breaks one thing in a copy of the sample layout or database."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        build(self.out)
        self.raw = self.out / "raw"
        (self.raw / "tarteel").mkdir(parents=True)
        self.layout = self.raw / "tarteel" / "qpc-v1-15-lines.db"
        shutil.copy(common.SAMPLES_DIR / "tarteel" / "qpc-v1-15-lines.db", self.layout)
        self.glyphs = self.raw / "tarteel" / "qpc-v1-glyph-codes-wbw.db"
        shutil.copy(common.SAMPLES_DIR / "tarteel" / "qpc-v1-glyph-codes-wbw.db", self.glyphs)

    def tearDown(self):
        self.tmp.cleanup()

    def edit_layout(self, sql, *args):
        con = sqlite3.connect(self.layout)
        with con:
            con.execute(sql, args)
        con.close()

    def assert_fails(self, message):
        code, out = run10(self.raw, self.out)
        self.assertEqual(code, 1, out)
        self.assertIn(message, out)
        self.assertIn("Nothing written.", out)
        con = sqlite3.connect(self.out / "content.sqlite")
        self.assertEqual(con.execute("SELECT count(*) FROM word WHERE page IS NOT NULL").fetchone(), (0,))
        con.close()

    def test_word_skipped(self):
        self.edit_layout("UPDATE pages SET last_word_id = last_word_id - 1 WHERE page_number = 3 AND line_number = 4")
        self.assert_fails("words: word ids not each exactly once in order (0 repeated, 1 missing")

    def test_word_repeated(self):
        self.edit_layout("UPDATE pages SET first_word_id = first_word_id - 1 WHERE page_number = 3 AND line_number = 4")
        self.assert_fails("words: word ids not each exactly once in order (1 repeated")

    def test_line_missing(self):
        self.edit_layout("DELETE FROM pages WHERE page_number = 10 AND line_number = 15")
        self.assert_fails("pages: lines not 1..15 (1..8 on pages 1-2) on 1 pages, first [10]")

    def test_unknown_line_type(self):
        self.edit_layout("UPDATE pages SET line_type = 'picture' WHERE page_number = 5 AND line_number = 1")
        self.assert_fails("lines: 1 malformed, first: page 5 line 1: unknown type")

    def test_header_without_basmala(self):
        self.edit_layout("UPDATE pages SET line_type = 'surah_name', surah_number = 2 "
                         "WHERE page_number = 2 AND line_number = 2")
        self.assert_fails("headers:")

    def test_ayah_page_differs_from_tanzil(self):
        con = sqlite3.connect(self.out / "content.sqlite")
        with con:
            con.execute("UPDATE ayah SET page = 40 WHERE key = '2:20'")
        con.close()
        self.assert_fails("pages: 1 ayahs start on a different page than Tanzil's metadata, first 2:20")

    def edit_glyphs(self, sql):
        con = sqlite3.connect(self.glyphs)
        with con:
            con.execute(sql)
        con.close()

    def test_glyph_key_differs(self):
        self.edit_glyphs("UPDATE words SET location = '2:5:9' WHERE location = '2:5:8'")
        self.assert_fails("glyphs: 1 keys differ (first 2:5:8)")

    def test_glyph_missing(self):
        self.edit_glyphs("DELETE FROM words WHERE location = '2:7:1'")
        self.assert_fails("glyphs: 1 word ids missing")

    def test_glyph_empty(self):
        self.edit_glyphs("UPDATE words SET text = '' WHERE location = '1:3:1'")
        self.assert_fails("glyphs: 1 empty codes (first 1:3:1)")

    def test_wrong_info(self):
        self.edit_layout("UPDATE info SET lines_per_page = 16")
        self.assert_fails("info: 604 pages of 16 lines")


if __name__ == "__main__":
    unittest.main()
