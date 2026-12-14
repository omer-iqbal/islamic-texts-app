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
        self.assertEqual(self.q("SELECT translation_id, count(*) FROM translation_text GROUP BY 1 ORDER BY 1"),
                         [(t, 293) for t in ("en.pickthall", "en.sahih", "en.wahiduddin", "en.yusufali",
                                             "ur.jalandhry", "ur.maududi")])

    def test_text_verbatim(self):
        self.assertEqual(self.q("SELECT text FROM translation_text WHERE translation_id = 'en.sahih' "
                                "AND surah = 1 AND ayah = 1")[0][0],
                         "In the name of Allah, the Entirely Merciful, the Especially Merciful.")
        # &quot; in the file is a plain quotation mark in the database
        self.assertIn('"We believe in Allah', self.q(
            "SELECT text FROM translation_text WHERE translation_id = 'en.sahih' AND surah = 2 AND ayah = 8")[0][0])

    def test_metadata_and_licence(self):
        row = self.q("SELECT language, direction, translator, license, license_status, source_updated "
                     "FROM translation WHERE id = 'ur.maududi'")[0]
        self.assertEqual(row, ("ur", "rtl", "Abul A'ala Maududi", "Non-commercial use only", "recorded",
                               "November 15, 2010"))
        self.assertEqual(self.q("SELECT license_status FROM translation WHERE id = 'en.yusufali'"), [("to_verify",)])

    def test_range_query_uses_the_key(self):
        """The ruku view reads a range of ayahs of each chosen translation."""
        plan = " ".join(r[3] for r in self.q(
            "EXPLAIN QUERY PLAN SELECT text FROM translation_text WHERE translation_id IN ('en.sahih', 'ur.maududi') "
            "AND surah = 2 AND ayah BETWEEN 8 AND 20"))
        self.assertNotIn("SCAN", plan)

    def test_report_has_no_text(self):
        md = (self.reports / "08_translations.md").read_text(encoding="utf-8")
        self.assertNotIn("Merciful", md)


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
