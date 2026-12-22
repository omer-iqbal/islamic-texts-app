"""Tests for lane_salmone_db.py: the database is filled from data/text/dictionaries/ alone, every
passage's text read back equal, and a broken link or a missing text stops it with nothing written.
The sample roots from data/samples/ (05 and 06), and made-up link rows.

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
import dict_text as dt  # noqa: E402

t05 = common.load_script("05_lane_import.py")
t06 = common.load_script("06_salmone_import.py")
db_script = common.load_script("lane_salmone_db.py")


class Copy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.lane, cls.sal = cls.base / "text" / "lane" / "perseus", cls.base / "text" / "salmone" / "perseus"
        out = io.StringIO()
        db = cls.base / "content.sqlite"
        con = sqlite3.connect(db)   # what 06 reads: the roots of the texts
        con.executescript("CREATE TABLE word_root (word_id INT, root TEXT, source TEXT);"
                          "INSERT INTO word_root VALUES (1,'ktb','QAC');"
                          "CREATE TABLE hadith_morph (segment_type TEXT, root_bw TEXT);")
        con.close()
        with contextlib.redirect_stdout(out):
            assert t05.run(common.SAMPLES_DIR, cls.lane, cls.base / "r", partial=True) == 0, out.getvalue()
            assert t06.run(common.SAMPLES_DIR, db, cls.base / "r", partial=True) == 0, out.getvalue()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(dir=self.base))
        self.lane, self.sal = self.dir / "lane" / "perseus", self.dir / "salmone" / "perseus"
        shutil.copytree(type(self).lane, self.lane)
        shutil.copytree(type(self).sal, self.sal)
        self.db = self.dir / "content.sqlite"
        con = sqlite3.connect(self.db)
        con.executescript("CREATE TABLE word (word_id INTEGER PRIMARY KEY, surah_no INT, ayah_no INT, word_position INT);"
                          "INSERT INTO word VALUES (7, 2, 255, 3);")
        con.close()

    def run_db(self) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = db_script.run(self.db, self.lane, self.sal, self.dir / "r")
        return code, out.getvalue()

    def q(self, sql: str) -> list[tuple]:
        con = sqlite3.connect(self.db)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()

    def first_passage(self) -> dict:
        return dt.read_csv(self.lane / "passages.csv")[0]

    def add_links(self, folder: Path, name: str, fields: list[str], rows: list[list]) -> None:
        (folder / name).write_bytes(dt.csv_bytes(fields, [dict(zip(fields, r)) for r in rows]))

    def test_text_and_rows_copied_exactly(self):
        code, out = self.run_db()
        self.assertEqual(code, 0, out)
        texts = {}
        for f in self.lane.glob("text-*.md"):
            texts.update({int(k): v for k, v in dt.read_records(f.read_text(encoding="utf-8"))})
        self.assertEqual(dict(self.q("SELECT id, body_html FROM dict_segment")), texts)
        self.assertEqual(self.q("SELECT count(*) FROM dict_entry")[0][0],
                         len(dt.read_csv(self.lane / "entries.csv")))
        self.assertEqual(self.q("SELECT count(*) FROM salmone_segment")[0][0],
                         len(dt.read_csv(self.sal / "passages.csv")))
        self.assertEqual(self.q("SELECT count(*) FROM lane_word_link")[0][0], 0)   # no link file yet
        self.assertTrue((self.dir / "r" / db_script.REPORT).exists())

    def test_links_copied_with_a_word_named_by_its_place(self):
        p = self.first_passage()
        self.add_links(self.lane, "words.csv", t07_fields("words.csv"), [["2:255:3", 1, p["segment_id"], "headword", 1, ""]])
        self.add_links(self.lane, "roots.csv", t07_fields("roots.csv"), [["ktb", p["entry_id"], "", "exact", "ktb"]])
        code, out = self.run_db()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.q("SELECT * FROM lane_word_link"),
                         [(7, 1, int(p["segment_id"]), "headword", 1, None)])
        self.assertEqual(self.q("SELECT * FROM lane_root_link"),
                         [("ktb", int(p["entry_id"]), None, "exact", "ktb")])

    def test_empty_cells_read_back_as_the_scripts_stored_them(self):
        """A reference to the next passage has the label '' (NOT NULL); a link without a sense has NULL."""
        p = self.first_passage()
        self.add_links(self.lane, "refs.csv", t07_fields("refs.csv"), [[p["segment_id"], p["segment_id"], "next", "", 1]])
        self.add_links(self.lane, "words.csv", t07_fields("words.csv"), [["2:255:3", 1, p["segment_id"], "headword", 1, ""]])
        code, out = self.run_db()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.q("SELECT kind, label FROM lane_passage_ref"), [("next", "")])
        self.assertEqual(self.q("SELECT sense FROM lane_word_link"), [(None,)])

    def test_a_link_to_no_passage_stops_it_with_nothing_written(self):
        self.add_links(self.lane, "words.csv", t07_fields("words.csv"), [["2:255:3", 1, 999999, "headword", 1, ""]])
        code, out = self.run_db()
        self.assertEqual(code, 1)
        self.assertIn("do not exist", out)
        self.assertEqual(self.q("SELECT count(*) FROM sqlite_master WHERE name = 'dict_segment'")[0][0], 0)

    def test_a_word_the_quran_does_not_have_stops_it(self):
        p = self.first_passage()
        self.add_links(self.lane, "words.csv", t07_fields("words.csv"), [["9:9:9", 1, p["segment_id"], "headword", 1, ""]])
        code, out = self.run_db()
        self.assertEqual(code, 1)
        self.assertIn("name no Quran word", out)
        self.assertEqual(self.q("SELECT count(*) FROM sqlite_master WHERE name = 'dict_segment'")[0][0], 0)

    def test_a_passage_without_its_text_stops_it(self):
        f = sorted(self.sal.glob("text-*.md"))[0]
        recs = dt.read_records(f.read_text(encoding="utf-8"))
        f.write_text(dt.write_records(recs[:-1]), encoding="utf-8", newline="\n")
        code, out = self.run_db()
        self.assertEqual(code, 1)
        self.assertIn("without text", out)

    def test_a_link_file_with_other_columns_stops_it(self):
        self.add_links(self.sal, "words.csv", ["root_bw", "segment_id"], [["ktb", 1]])
        code, out = self.run_db()
        self.assertEqual(code, 1)
        self.assertIn("columns", out)


def t07_fields(name: str) -> list[str]:
    return db_script.LANE_LINKS[name][1]


if __name__ == "__main__":
    unittest.main()
