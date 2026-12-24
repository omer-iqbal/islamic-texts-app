"""Tests for 08_translations_import.py, built from data/samples/.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import csv
import io
import shutil
import sqlite3
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t01 = common.load_script("01_text_import.py")
t08 = common.load_script("08_translations_import.py")


def build(out: Path) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        assert t01.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True) == 0


def run08(raw: Path, out: Path, **kw) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = t08.run(raw, out / "content.sqlite", out / "r", partial=True, **kw)
    return code, buf.getvalue()


class SampleRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        build(out)
        with sqlite3.connect(out / "content.sqlite") as con:  # the tables of runs before 2.0 and before 2.2
            con.execute("CREATE TABLE translation (id TEXT PRIMARY KEY)")
            con.execute("CREATE TABLE translation_text (translation_id TEXT, surah INT, ayah INT, text TEXT)")
            con.execute("CREATE TABLE commentary (edition_id TEXT, seq INT, text TEXT)")
            con.execute("INSERT INTO provenance VALUES ('translation', 'x', 'x', '08', '1.1', 'x')")
            con.execute("INSERT INTO provenance VALUES ('translation_text', 'x', 'x', '08', '2.1', 'x')")
        con.close()
        cls.code, _ = run08(common.SAMPLES_DIR, out)
        cls.con = sqlite3.connect(out / "content.sqlite")
        cls.reports = out / "r"

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.tmp.cleanup()

    def q(self, sql, *args):
        return self.con.execute(sql, args).fetchall()

    def test_all_six_with_every_sample_ayah(self):
        self.assertEqual(self.code, 0)
        self.assertEqual(self.q("SELECT edition_id, count(*) FROM quran_translation_text GROUP BY 1 ORDER BY 1"),
                         [(t, 293) for t in ("en.pickthall", "en.sahih", "en.wahiduddin", "en.yusufali",
                                             "ur.jalandhry", "ur.maududi")])

    def test_text_verbatim(self):
        self.assertEqual(self.q("SELECT text FROM quran_translation_text WHERE edition_id = 'en.sahih' "
                                "AND surah_no = 1 AND ayah_no = 1")[0][0],
                         "In the name of Allah, the Entirely Merciful, the Especially Merciful.")
        # &quot; in the file is a plain quotation mark in the database
        self.assertIn('"We believe in Allah', self.q(
            "SELECT text FROM quran_translation_text WHERE edition_id = 'en.sahih' AND surah_no = 2 AND ayah_no = 8")[0][0])

    def test_metadata_and_licence(self):
        row = self.q("SELECT e.kind, e.language, e.direction, n.language, n.author, e.license, e.license_status, "
                     "e.source_updated FROM edition e JOIN edition_name n USING (edition_id) "
                     "WHERE edition_id = 'ur.maududi'")[0]
        self.assertEqual(row, ("translation", "ur", "rtl", "en", "Abul A'ala Maududi", "Non-commercial use only",
                               "recorded", "November 15, 2010"))
        self.assertEqual(self.q("SELECT license_status FROM edition WHERE edition_id = 'en.yusufali'"),
                         [("recorded",)])
        self.assertEqual(self.q("SELECT count(*) FROM edition_name WHERE name = ''"), [(0,)])

    def test_tables_declared(self):
        self.assertEqual(self.q("SELECT name FROM sqlite_master WHERE name IN "
                                "('translation', 'translation_text', 'commentary')"), [])  # dropped
        self.assertEqual(self.q("SELECT count(*) FROM quran_commentary"), [(0,)])  # created empty
        self.assertIn("quran_commentary_anchor", [r[1] for r in self.q("PRAGMA index_list(quran_commentary)")])
        # One complete record per note; no pieces joined by parent_seq, no kind (the user, 2026-12-19)
        self.assertEqual([r[1] for r in self.q("PRAGMA table_info(quran_commentary)")],
                         ["edition_id", "seq", "first_word_id", "last_word_id", "note_no", "text"])
        self.assertEqual({r[2] for r in self.q("PRAGMA foreign_key_list(quran_translation_text)")}, {"edition", "ayah"})
        self.assertEqual(self.q("PRAGMA foreign_key_check"), [])
        self.assertEqual(self.q("SELECT count(*) FROM provenance WHERE table_name IN "
                                "('translation', 'translation_text')"), [(0,)])

    def test_range_query_uses_the_key(self):
        """The ruku view reads a range of ayahs of each chosen translation."""
        plan = " ".join(r[3] for r in self.q(
            "EXPLAIN QUERY PLAN SELECT text FROM quran_translation_text WHERE edition_id IN ('en.sahih', 'ur.maududi') "
            "AND surah_no = 2 AND ayah_no BETWEEN 8 AND 20"))
        self.assertNotIn("SCAN", plan)

    def test_report_has_no_text(self):
        md = (self.reports / "08_translations.md").read_text(encoding="utf-8")
        self.assertNotIn("Merciful", md)


class Copies(unittest.TestCase):
    def test_a_copy_of_another_scripts_edition(self):
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.object(common, "PROJECT_ROOT", Path(tmp)):
            out = Path(tmp)
            build(out)
            shutil.copytree(common.SAMPLES_DIR, out / "raw")
            rows = t08.load_licenses(common.OVERRIDES_DIR / t08.LICENSE_FILE)

            def table(copy_of):
                path = out / "t.csv"
                with path.open("w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, list(rows["en.sahih"]))
                    w.writeheader()
                    w.writerows(r | {"duplicate_of": copy_of if i == "en.sahih" else ""} for i, r in rows.items())
                return path

            def marked():
                con = sqlite3.connect(out / "content.sqlite")
                try:
                    return con.execute("SELECT edition_id, duplicate_of FROM edition WHERE duplicate_of <> ''").fetchall()
                finally:
                    con.close()

            kept = "en.pickthall-meaning-1930"
            code, text = run08(out / "raw", out, license_file=table(kept))
            self.assertEqual((code, marked()), (0, []))         # not written yet: script 13 will mark it
            self.assertIn("Run 13", text)
            with sqlite3.connect(out / "content.sqlite") as con:
                con.execute("INSERT INTO edition VALUES (?, 'translation', 'en', 'ltr', 'test', NULL, 'x', "
                            "'recorded', NULL, 'x', NULL, 'x', NULL, NULL)", (kept,))
            con.close()
            code, text = run08(out / "raw", out, license_file=table(kept))
            self.assertEqual((code, marked()), (0, [("en.sahih", kept)]))
            self.assertNotIn("Run 13", text)
            code, text = run08(out / "raw", out, license_file=table("en.nothing"))
            self.assertEqual(code, 1)
            self.assertIn("en.sahih: duplicate_of en.nothing has no row", text)


class Rerun(unittest.TestCase):
    def test_rewrites_only_the_tanzil_editions(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            build(out)
            self.assertEqual(run08(common.SAMPLES_DIR, out)[0], 0)
            with sqlite3.connect(out / "content.sqlite") as con:  # an edition another script would own
                con.execute("INSERT INTO edition VALUES ('en.notes', 'translation', 'en', 'ltr', 'test', NULL, 'x', "
                            "'recorded', NULL, 'x', NULL, 'x', NULL, 'en.yusufali')")
                con.execute("INSERT INTO quran_commentary VALUES ('en.notes', 1, 1, 1, '25a', 'note')")
            con.close()
            self.assertEqual(run08(common.SAMPLES_DIR, out)[0], 0)
            con = sqlite3.connect(out / "content.sqlite")
            try:
                self.assertEqual(con.execute("SELECT source, count(*) FROM edition GROUP BY source").fetchall(),
                                 [("Tanzil.net", 6), ("test", 1)])
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(con.execute("SELECT count(*) FROM quran_commentary").fetchone(), (1,))
                self.assertEqual(con.execute("SELECT count(*) FROM quran_translation_text").fetchone(), (6 * 293,))
            finally:
                con.close()


    def test_rebuilds_after_the_edition_table_changed(self):
        """A new declaration of edition empties it; the texts and names left behind are replaced."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            build(out)
            self.assertEqual(run08(common.SAMPLES_DIR, out)[0], 0)
            with sqlite3.connect(out / "content.sqlite") as con:
                con.execute("ALTER TABLE edition ADD COLUMN old TEXT")
            con.close()
            code, text = run08(common.SAMPLES_DIR, out)
            self.assertEqual(code, 0)
            self.assertIn("Run 13 again", text)
            con = sqlite3.connect(out / "content.sqlite")
            try:
                self.assertEqual(con.execute("SELECT count(*) FROM quran_translation_text").fetchone(), (6 * 293,))
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
            finally:
                con.close()


class Failures(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        build(self.out)
        self.raw = self.out / "raw"
        shutil.copytree(common.SAMPLES_DIR / "tanzil", self.raw / "tanzil")

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_licence_row_fails(self):
        lic = self.out / "lic.csv"
        with lic.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "year", "license", "license_status", "note"])
            w.writerow(["en.sahih", "", "x", "recorded", ""])
        code, out = run08(self.raw, self.out, license_file=lic)
        self.assertEqual(code, 1)
        self.assertIn("en.pickthall: no row in lic.csv", out)

    def test_missing_ayah_fails(self):
        p = self.raw / "tanzil" / "en.sahih.xml"
        text = p.read_text(encoding="utf-8")
        start = text.index('<aya index="5"')
        p.write_text(text[:start] + text[text.index("/>", start) + 2:], encoding="utf-8")
        code, out = run08(self.raw, self.out)
        self.assertEqual(code, 1)
        self.assertIn("en.sahih: 1 ayahs missing, first 1:5", out)


if __name__ == "__main__":
    unittest.main()
