"""Tests for 12_indopak_layout.py, built from data/samples/ (IndoPak pages 1-49, surahs 1-2).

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
t11 = common.load_script("11_divisions.py")
t12 = common.load_script("12_indopak_layout.py")

FIXES_HEADER = "page,line,field,raw_key,fixed_key,reason\n"


# the IndoPak mushaf's words (i) and lines, with each word's key s:a:w
IW = ("(SELECT x.surah_no || ':' || x.ayah_no || ':' || x.word_position AS key, m.* "
      "FROM mushaf_word m JOIN word x USING (word_id) WHERE m.mushaf_id = 'indopak')")
IL = "(SELECT * FROM mushaf_line WHERE mushaf_id = 'indopak')"


def build(out: Path, divisions: bool = True) -> None:
    """01, then 10 and 11 (the Madinah juz the paras are checked against)."""
    db, r = out / "content.sqlite", out / "r"
    with contextlib.redirect_stdout(io.StringIO()):
        assert t01.run(common.SAMPLES_DIR, db, r, partial=True) == 0
        if divisions:
            assert t10.run(common.SAMPLES_DIR, db, r, partial=True) == 0
            assert t11.run(common.SAMPLES_DIR, out / "no-overrides", db, r, partial=True) == 0


def run12(raw: Path, out: Path, overrides: Path = common.OVERRIDES_DIR) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = t12.run(raw, out / "content.sqlite", out / "r", partial=True, overrides=overrides)
    return code, buf.getvalue()


class SampleRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        build(out)
        with sqlite3.connect(out / "content.sqlite") as con:  # rows of a run before 3.0
            con.executemany("INSERT INTO provenance VALUES (?, 'x', 'x', '12_indopak_layout.py', '2.0', 'x')",
                            [(t,) for t in t12.OLD_PROVENANCE])
        con.close()
        cls.code, cls.out = run12(common.SAMPLES_DIR, out)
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

    def test_every_word_placed_with_text(self):
        self.assertEqual(self.q(f"SELECT count(*) FROM word w JOIN {IW} i USING (word_id)"), [(6439,)])
        self.assertEqual(self.q(f"SELECT count(*) FROM {IW} WHERE text = '' OR instr(text, char(160))"), [(0,)])
        self.assertEqual(self.q(f"SELECT min(page), max(page) FROM {IW}"), [(1, 49)])
        self.assertEqual(self.q(f"SELECT count(*) FROM {IW} WHERE glyph IS NOT NULL"), [(0,)])
        self.assertEqual(self.q("SELECT * FROM mushaf WHERE mushaf_id = 'indopak'"),
                         [("indopak", 610, 15, "indopak_nastaleeq")])
        self.assertEqual(self.q("SELECT language, name FROM mushaf_name WHERE mushaf_id = 'indopak'"),
                         [("en", "IndoPak")])

    def test_fatiha_ayah_numbers(self):
        # Found by the user: the source leaves al-Fatiha's basmala unnumbered, so 1:1 ended with an
        # empty circle and 1:2..1:6 with the numbers 1..5. Each marker now draws its own number.
        rows = self.q(f"SELECT w.ayah_no, i.text FROM word w JOIN {IW} i USING (word_id) "
                      "WHERE w.surah_no = 1 AND w.kind = 'ayah_end' ORDER BY w.ayah_no")
        numbers = [[ord(c) - t12.AYAH_NUMBER_BASE for c in t if ord(c) in t12.PLAIN_NUMBERS] for _, t in rows]
        self.assertEqual(numbers, [[a] for a in range(1, 8)])
        self.assertFalse(any(t12.EMPTY_CIRCLE in t for _, t in rows))

    def test_madinah_layout_untouched(self):
        # Script 12 writes only its own mushaf's rows: script 10's and 11's are as they wrote them.
        self.assertEqual(self.q("SELECT mushaf_id, count(*) FROM mushaf_word GROUP BY mushaf_id"),
                         [("indopak", 6439), ("madinah", 6439)])
        self.assertEqual(self.q("SELECT * FROM mushaf WHERE mushaf_id = 'madinah'"), [("madinah", 604, 15, "qpc_v1")])
        self.assertEqual(self.q("SELECT division_id FROM division ORDER BY division_id"),
                         [("indopak_juz",), ("madinah_hizb_quarter",), ("madinah_juz",), ("ruku",)])

    def test_first_pages_headers(self):
        # Page 1: the header, then al-Fatiha (its basmala is ayah 1); 8 lines.
        self.assertEqual(self.q(f"SELECT line, line_type, surah_no FROM {IL} WHERE page = 1 AND line = 1"),
                         [(1, "surah_name", 1)])
        self.assertEqual(self.q(f"SELECT page, line FROM {IW} WHERE key = '1:1:1'"), [(1, 2)])
        # Page 2: header and basmala, then 2:1:1 on line 3; 8 lines.
        self.assertEqual(self.q(f"SELECT line, line_type, surah_no, is_centered FROM {IL} "
                                "WHERE page = 2 AND line <= 2"),
                         [(1, "surah_name", 2, 1), (2, "basmallah", None, 1)])
        self.assertEqual(self.q(f"SELECT page, line FROM {IW} WHERE key = '2:1:1'"), [(2, 3)])
        self.assertEqual(self.q(f"SELECT page, count(*) FROM {IL} WHERE page <= 2 GROUP BY page"),
                         [(1, 8), (2, 8)])

    def test_other_pages_have_15_lines(self):
        self.assertEqual(self.q(f"SELECT count(*) FROM (SELECT page FROM {IL} WHERE page > 2 "
                                "GROUP BY page HAVING count(*) != 15)"), [(0,)])

    def test_line_keys_match_word_lines(self):
        bad = self.q(f"""SELECT m.page, m.line FROM {IL} m
                        JOIN {IW} fi ON fi.word_id = m.first_word_id
                        JOIN {IW} li ON li.word_id = m.last_word_id
                        WHERE m.line_type = 'ayah'
                          AND (fi.page, fi.line, li.page, li.line) IS NOT (m.page, m.line, m.page, m.line)""")
        self.assertEqual(bad, [])

    def test_juz(self):
        self.assertEqual(self.q("SELECT name, mushaf_id FROM division WHERE division_id = 'indopak_juz'"),
                         [("juz", "indopak")])
        self.assertEqual(self.q("SELECT seq, first_surah_no, first_ayah_no, last_surah_no, last_ayah_no "
                                "FROM division_unit WHERE division_id = 'indopak_juz' ORDER BY seq"),
                         [(1, 1, 1, 2, 141), (2, 2, 142, 2, 252), (3, 2, 253, 2, 286)])
        # each para starts at the top of its page
        self.assertEqual(self.q(f"SELECT u.seq, i.page, i.line FROM division_unit u JOIN word w "
                                "ON (w.surah_no, w.ayah_no, w.word_position) = (u.first_surah_no, u.first_ayah_no, 1) "
                                f"JOIN {IW} i USING (word_id) WHERE u.division_id = 'indopak_juz' ORDER BY u.seq"),
                         [(1, 1, 2), (2, 22, 1), (3, 42, 1)])
        self.assertEqual(self.q("SELECT name FROM sqlite_master WHERE name = 'indopak_juz'"), [])
        self.assertEqual(self.q("PRAGMA foreign_key_check"), [])

    def test_needs_the_madinah_juz(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            build(out, divisions=False)
            code, text = run12(common.SAMPLES_DIR, out)
            self.assertEqual(code, 1)
            self.assertIn("run 11 first", text)

    def test_page_query_uses_index(self):
        plan = " ".join(r[3] for r in self.q(
            "EXPLAIN QUERY PLAN SELECT word_id, line FROM mushaf_word WHERE mushaf_id = 'indopak' AND page = 2 "
            "ORDER BY line, word_id"))
        self.assertIn("mushaf_word_page", plan)
        self.assertNotIn("TEMP B-TREE", plan)

    def test_provenance(self):
        self.assertEqual(self.q("SELECT count(*) FROM provenance WHERE table_name LIKE 'indopak_word%' "
                                "OR table_name IN ('indopak_line', 'indopak_juz')"), [(0,)])
        self.assertEqual(self.q("SELECT count(*) FROM provenance WHERE table_name = 'division.indopak_juz'"), [(2,)])
        self.assertEqual(self.q("SELECT source_file FROM provenance WHERE table_name = 'mushaf_word.indopak.text'"),
                         [("data/samples/tarteel/indopak-nastaleeq-word-by-word.db",)])

    def test_output_and_report_are_ascii(self):
        md = (self.reports / "12_indopak_layout.md").read_text(encoding="utf-8")
        self.assertTrue(md.isascii())
        self.assertTrue(self.out.isascii())
        self.assertIn("## IndoPak para starts", md)


class Units(unittest.TestCase):
    W = t12.Word

    def words(self):
        # surah 8's last ayah (2 words + end), surah 9 (no basmala), surah 10.
        w = {1: self.W("8:75:1", 8, 75, 1, "word"), 2: self.W("8:75:2", 8, 75, 2, "ayah_end"),
             3: self.W("9:1:1", 9, 1, 1, "word"), 4: self.W("9:1:2", 9, 1, 2, "ayah_end"),
             5: self.W("10:1:1", 10, 1, 1, "word"), 6: self.W("10:1:2", 10, 1, 2, "ayah_end")}
        return w

    def test_headers_before_first_words(self):
        L = t12.Line
        lines = [L(5, 1, "ayah", 0, 1, 2, None), L(5, 2, "ayah", 0, 3, 4, None), L(6, 1, "ayah", 0, 5, 6, None)]
        full, added, stray = t12.add_headers(lines, self.words())
        out = [(ln.page, ln.line, ln.kind, ln.surah) for ln in full]
        self.assertEqual(out, [(5, 1, "ayah", None), (5, 2, "surah_name", 9), (5, 3, "ayah", None),
                               (6, 1, "surah_name", 10), (6, 2, "basmallah", None), (6, 3, "ayah", None)])
        self.assertEqual((added, stray), (3, []))

    def test_existing_headers_kept(self):
        L = t12.Line
        lines = [L(1, 1, "surah_name", 1, None, None, 10), L(1, 2, "basmallah", 1, None, None, None),
                 L(1, 3, "ayah", 0, 5, 6, None)]
        full, added, stray = t12.add_headers(lines, self.words())
        self.assertEqual([(ln.line, ln.kind, ln.surah) for ln in full],
                         [(1, "surah_name", 10), (2, "basmallah", None), (3, "ayah", None)])
        self.assertEqual((added, stray), (0, []))

    def test_header_without_its_basmala_is_stray(self):
        L = t12.Line
        lines = [L(1, 1, "surah_name", 1, None, None, 10), L(1, 2, "ayah", 0, 5, 6, None)]
        _, _, stray = t12.add_headers(lines, self.words())
        self.assertEqual(stray, ["page 1 line 1"])

    def fix(self, lines, rows, partial=False):
        res = t12.Result(partial=partial)
        fixes = [dict(zip(("page", "line", "field", "raw_key", "fixed_key"), r)) for r in rows]
        return t12.apply_fixes(lines, fixes, self.words(), res), res

    def test_fix_first_word(self):
        L = t12.Line
        lines = [L(5, 1, "ayah", 0, 1, 4, None), L(5, 2, "ayah", 0, 3, 6, None)]
        out, res = self.fix(lines, [("5", "2", "first_word", "9:1:1", "10:1:1")])
        self.assertEqual(res.errors, [])
        self.assertEqual([(ln.first, ln.last) for ln in out], [(1, 4), (5, 6)])

    def test_fix_split(self):
        L = t12.Line
        out, res = self.fix([L(5, 1, "ayah", 0, 1, 6, None)], [("5", "1", "split", "10:1:2", "9:1:1")])
        self.assertEqual(res.errors, [])
        self.assertEqual([(ln.first, ln.last) for ln in out], [(1, 2), (3, 6)])

    def test_fix_on_changed_download_fails(self):
        L = t12.Line
        _, res = self.fix([L(5, 1, "ayah", 0, 1, 4, None)], [("5", "1", "first_word", "9:1:1", "8:75:2")])
        self.assertIn("the download changed", res.errors[0])

    def test_fix_for_a_page_outside_the_sample(self):
        L = t12.Line
        _, res = self.fix([L(5, 1, "ayah", 0, 1, 4, None)], [("304", "3", "first_word", "x", "y")], partial=True)
        self.assertEqual(res.errors, [])
        _, res = self.fix([L(5, 1, "ayah", 0, 1, 4, None)], [("304", "3", "first_word", "x", "y")])
        self.assertIn("no such line", res.errors[0])

    def test_font_coverage(self):
        # 8:75's end marker: the font's own glyph U+F4FF + 75.
        rows = [(1, "8:75:1", 8, 75, 1, chr(0x0628)), (2, "8:75:2", 8, 75, 2, chr(0x06DF) + chr(0xF4FF + 75))]
        words = {k: v for k, v in self.words().items() if k <= 2}
        res = t12.Result()
        t12.check_text(rows, words, {0x0628}, res)
        self.assertEqual(res.errors, ["font: 2 code points not in the font, first U+06DF, U+F54A"])
        res = t12.Result()
        t12.check_text(rows, words, {0x0628, 0x06DF, 0xF54A}, res)
        self.assertEqual(res.errors, [])
        self.assertEqual(res.stats["ayah-end markers holding U+F4FF + their ayah number"], 1)

    def test_marker_with_another_ayahs_number_fails(self):
        # 8:75's marker holding the number 74, or the circle with no number.
        words = {k: v for k, v in self.words().items() if k <= 2}
        for glyph in (chr(0xF4FF + 74), t12.EMPTY_CIRCLE):
            rows = [(1, "8:75:1", 8, 75, 1, chr(0x0628)), (2, "8:75:2", 8, 75, 2, chr(0x06DF) + glyph)]
            res = t12.Result()
            t12.check_text(rows, words, None, res)
            self.assertEqual(res.errors, ["words: 1 ayah-end markers draw another ayah's number or none, "
                                          "first ['8:75:2']"])


class Failures(unittest.TestCase):
    """Each test breaks one thing in a copy of the sample files."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        build(self.out)
        self.raw = self.out / "raw"
        (self.raw / "tarteel").mkdir(parents=True)
        for name in (t12.LAYOUT_DB, t12.TEXT_DB):
            shutil.copy(common.SAMPLES_DIR / name, self.raw / name)
        self.layout = self.raw / t12.LAYOUT_DB
        self.text = self.raw / t12.TEXT_DB
        self.overrides = self.out / "overrides"
        self.overrides.mkdir()
        (self.overrides / t12.FIXES_CSV).write_text(FIXES_HEADER, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, db, sql, *args):
        con = sqlite3.connect(db)
        with con:
            con.execute(sql, args)
        con.close()

    def key_of(self, qid):
        con = sqlite3.connect(self.text)
        try:
            return con.execute("SELECT location FROM words WHERE id = ?", (qid,)).fetchone()[0]
        finally:
            con.close()

    def line(self, page, line):
        con = sqlite3.connect(self.layout)
        try:
            return con.execute("SELECT first_word_id, last_word_id FROM pages WHERE page_number = ? "
                               "AND line_number = ?", (page, line)).fetchone()
        finally:
            con.close()

    def test_changed_fatiha_numbers_fail(self):
        # A download that already numbers 1:2 as 2 must not be "fixed" to 2 again silently.
        con = sqlite3.connect(self.text)
        qid, text = con.execute("SELECT id, text FROM words WHERE location = '1:2:5'").fetchone()
        con.close()
        self.edit(self.text, "UPDATE words SET text = ? WHERE id = ?", text.replace(chr(0xF500), chr(0xF501)), qid)
        self.assert_fails("1:2's marker no longer holds U+F500")

    def assert_fails(self, message):
        code, out = run12(self.raw, self.out, self.overrides)
        self.assertEqual(code, 1, out)
        self.assertIn(message, out)
        self.assertIn("Nothing written.", out)
        con = sqlite3.connect(self.out / "content.sqlite")
        try:
            self.assertEqual(con.execute("SELECT count(*) FROM mushaf_word WHERE mushaf_id = 'indopak'").fetchone(),
                             (0,))
        finally:
            con.close()

    def test_overlap_fails(self):
        self.edit(self.layout, "UPDATE pages SET first_word_id = first_word_id - 2 "
                               "WHERE page_number = 3 AND line_number = 4")
        self.assert_fails("words: word ids not each exactly once in order (2 repeated")

    def test_overlap_fixed_by_override(self):
        first, _ = self.line(3, 4)
        self.edit(self.layout, "UPDATE pages SET first_word_id = first_word_id - 2 "
                               "WHERE page_number = 3 AND line_number = 4")
        (self.overrides / t12.FIXES_CSV).write_text(
            FIXES_HEADER + f"3,4,first_word,{self.key_of(first - 2)},{self.key_of(first)},test\n", encoding="utf-8")
        code, out = run12(self.raw, self.out, self.overrides)
        self.assertEqual(code, 0, out)
        self.assertIn("fixes: 1 applied", out)

    def test_merged_lines_fail(self):
        # Join page 2's two last lines into one: the page is then a line short.
        _, last = self.line(2, 8)
        self.edit(self.layout, "UPDATE pages SET last_word_id = ? WHERE page_number = 2 AND line_number = 7", last)
        self.edit(self.layout, "DELETE FROM pages WHERE page_number = 2 AND line_number = 8")
        self.assert_fails("headers: with headers and basmalas in place, 1 pages have an unexpected line count, "
                          "first [(2, 7)]")

    def test_page_ending_inside_an_ayah_fails(self):
        # Move page 3's last word (an ayah-end marker) to the top of page 4.
        self.edit(self.layout, "UPDATE pages SET last_word_id = last_word_id - 1 "
                               "WHERE page_number = 3 AND line_number = 15")
        self.edit(self.layout, "UPDATE pages SET first_word_id = first_word_id - 1 "
                               "WHERE page_number = 4 AND line_number = 1")
        self.assert_fails("pages: 1 pages end inside an ayah, first [3]")

    def test_ayah_number_wrong(self):
        self.edit(self.text, "UPDATE words SET text = char(1635) WHERE location = '1:2:5'")
        # An Arabic-Indic digit 3 instead of the font's number glyph.
        self.assert_fails("words: 1 ayah-end markers without a number glyph, or with a letter or digit (first 1:2:5)")

    def test_header_for_another_surah_fails(self):
        self.edit(self.layout, "UPDATE pages SET surah_number = 3 WHERE page_number = 2 AND line_type = 'surah_name'")
        self.assert_fails("headers: 2 header or basmala lines not just before their surah's first word, "
                          "first ['page 2 line 1', 'page 2 line 2']")

    def test_key_differs(self):
        self.edit(self.text, "UPDATE words SET location = '2:5:9' WHERE location = '2:5:8'")
        self.assert_fails("words: 1 keys differ (first 2:5:8)")

    def test_empty_text(self):
        self.edit(self.text, "UPDATE words SET text = ' ' WHERE location = '1:3:1'")
        self.assert_fails("words: 1 empty texts (first 1:3:1)")

    def test_wrong_info(self):
        self.edit(self.layout, "UPDATE info SET number_of_pages = 604")
        self.assert_fails("info: 604 pages of 15 lines")


if __name__ == "__main__":
    unittest.main()
