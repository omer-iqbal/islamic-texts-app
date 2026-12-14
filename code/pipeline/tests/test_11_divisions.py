"""Tests for 11_divisions.py, built from data/samples/ (surahs 1-2).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import io
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t01 = common.load_script("01_text_import.py")
t11 = common.load_script("11_divisions.py")


def build(out: Path) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        assert t01.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True) == 0


def run11(overrides: Path, out: Path) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = t11.run(overrides, out / "content.sqlite", out / "r", partial=True)
    return code, buf.getvalue()


def write_division(overrides: Path, did: str, units: list[str], titles: dict[str, str] | None = None) -> None:
    folder = overrides / "divisions"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.csv").write_text(f"id,name,unit_name,source,note\n{did},Test scholar,Section,test,\n",
                                      encoding="utf-8")
    titles = titles or {}
    (folder / f"{did}.csv").write_text(
        "first_ayah,title\n" + "".join(f"{k},{titles.get(k, '')}\n" for k in units), encoding="utf-8")


class RukuOnly(unittest.TestCase):
    """No division files: ruku alone, from ayah.ruku."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        build(out)
        cls.code, cls.out = run11(out / "no-overrides", out)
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

    def test_one_division(self):
        self.assertEqual(self.q("SELECT id, unit_name, sort FROM division"), [("ruku", "Ruku", 0)])

    def test_rukus_match_the_ayah_table(self):
        # Every ayah lies in the unit whose seq is its ruku number.
        self.assertEqual(self.q("""
            SELECT count(*) FROM ayah a LEFT JOIN division_unit u
              ON u.division_id = 'ruku' AND u.seq = a.ruku
             AND (a.surah_no, a.ayah_no) >= (u.first_surah, u.first_ayah)
             AND (a.surah_no, a.ayah_no) <= (u.last_surah, u.last_ayah)
             WHERE u.seq IS NULL"""), [(0,)])
        n = self.q("SELECT count(DISTINCT ruku) FROM ayah")[0][0]
        self.assertEqual(self.q("SELECT unit_count FROM division"), [(n,)])
        self.assertEqual(self.q("SELECT sum(ayah_count) FROM division_unit"), self.q("SELECT count(*) FROM ayah"))

    def test_al_fatiha_is_ruku_1(self):
        self.assertEqual(self.q("SELECT first_surah, first_ayah, last_surah, last_ayah, ayah_count "
                                "FROM division_unit WHERE seq = 1"), [(1, 1, 1, 7, 7)])
        self.assertEqual(self.q("SELECT first_surah, first_ayah FROM division_unit WHERE seq = 2"), [(2, 1)])

    def test_report(self):
        text = (self.reports / "11_divisions.md").read_text(encoding="utf-8")
        self.assertIn("| ruku |", text)
        self.assertIn("passed: cover: ruku", text)


class CsvDivision(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        build(self.out)
        self.overrides = self.out / "overrides"

    def tearDown(self):
        self.tmp.cleanup()

    def q(self, sql, *args):
        con = sqlite3.connect(self.out / "content.sqlite")
        try:
            return con.execute(sql, args).fetchall()
        finally:
            con.close()

    def test_units_run_to_the_next_first_ayah(self):
        write_division(self.overrides, "scholar_x", ["1:1", "2:1", "2:40", "2:142", "3:1"], {"2:40": "Bani Israil"})
        code, out = run11(self.overrides, self.out)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.q("SELECT id, sort, unit_count FROM division ORDER BY sort"),
                         [("ruku", 0, self.q("SELECT count(DISTINCT ruku) FROM ayah")[0][0]), ("scholar_x", 1, 4)])
        last = self.q("SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no DESC, ayah_no DESC LIMIT 1")[0]
        self.assertEqual(self.q("SELECT seq, first_surah, first_ayah, last_surah, last_ayah, title FROM division_unit "
                                "WHERE division_id = 'scholar_x' ORDER BY seq"),
                         [(1, 1, 1, 1, 7, None), (2, 2, 1, 2, 39, None), (3, 2, 40, 2, 141, "Bani Israil"),
                          (4, 2, 142, *last, None)])
        self.assertIn("1 units past the sample's last ayah left out", out)

    def test_must_start_at_1_1(self):
        write_division(self.overrides, "late", ["2:1", "2:40"])
        code, out = run11(self.overrides, self.out)
        self.assertEqual(code, 1)
        self.assertIn("must start at 1:1", out)
        self.assertEqual(self.q("SELECT name FROM sqlite_master WHERE name = 'division'"), [])

    def test_units_in_order(self):
        write_division(self.overrides, "back", ["1:1", "2:40", "2:10"])
        code, out = run11(self.overrides, self.out)
        self.assertEqual(code, 1)
        self.assertIn("do not start after the one before", out)

    def test_unknown_ayah(self):
        write_division(self.overrides, "bad", ["1:1", "1:9"])
        code, out = run11(self.overrides, self.out)
        self.assertEqual(code, 1)
        self.assertIn("line 3: first_ayah is not an ayah", out)

    def test_ruku_id_is_built_in(self):
        write_division(self.overrides, "ruku", ["1:1"])
        code, out = run11(self.overrides, self.out)
        self.assertEqual(code, 1)
        self.assertIn("'ruku' is built in", out)


if __name__ == "__main__":
    unittest.main()
