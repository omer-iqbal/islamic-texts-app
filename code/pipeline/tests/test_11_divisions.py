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
t10 = common.load_script("10_layout.py")
t11 = common.load_script("11_divisions.py")


def build(out: Path, layout: bool = True) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        assert t01.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True) == 0
        if layout:
            assert t10.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True) == 0


def run11(overrides: Path, out: Path) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = t11.run(common.SAMPLES_DIR, overrides, out / "content.sqlite", out / "r", partial=True)
    return code, buf.getvalue()


def write_division(overrides: Path, did: str, units: list[str], titles: dict[str, str] | None = None) -> None:
    folder = overrides / "divisions"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.csv").write_text(f"id,name,source,note\n{did},section,test,\n", encoding="utf-8")
    titles = titles or {}
    (folder / f"{did}.csv").write_text(
        "first_ayah,title\n" + "".join(f"{k},{titles.get(k, '')}\n" for k in units), encoding="utf-8")


# each ayah with the unit of [division] that holds it
HOLDS = """SELECT a.surah_no, a.ayah_no, u.seq FROM ayah a JOIN division_unit u
    ON u.division_id = ? AND (a.surah_no, a.ayah_no) >= (u.first_surah_no, u.first_ayah_no)
   AND (a.surah_no, a.ayah_no) <= (u.last_surah_no, u.last_ayah_no) ORDER BY a.surah_no, a.ayah_no"""


class BuiltIn(unittest.TestCase):
    """No division files: ruku, the Madinah juz and hizb quarters, from Tanzil's metadata."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        build(out)
        with sqlite3.connect(out / "content.sqlite") as con:  # rows of a run before 2.0
            con.executemany("INSERT INTO provenance VALUES (?, 'x', 'x', '11_divisions.py', '1.1', 'x')",
                            [(t,) for t in t11.OLD_PROVENANCE])
        con.close()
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

    def test_divisions(self):
        self.assertEqual(self.q("SELECT division_id, name, mushaf_id, sort FROM division ORDER BY sort"),
                         [("ruku", "ruku", None, 0), ("madinah_juz", "juz", "madinah", 100),
                          ("madinah_hizb_quarter", "hizb_quarter", "madinah", 101)])

    def test_units_follow_tanzil(self):
        pos = t01.tanzil_positions(common.SAMPLES_DIR)
        for did, key in (("ruku", "ruku"), ("madinah_juz", "juz"), ("madinah_hizb_quarter", "quarter")):
            held = self.q(HOLDS, did)
            self.assertEqual(len(held), self.q("SELECT count(*) FROM ayah")[0][0], did)  # each ayah once
            self.assertEqual([seq for _s, _a, seq in held], [pos[(s, a)][key] for s, a, _ in held], did)
        # Starts in quran-data.xml: juz 2 at 2:142, quarter 2 at 2:26, ruku 3 at 2:8; 2:286 is in ruku 41.
        self.assertEqual(self.q("SELECT first_surah_no, first_ayah_no FROM division_unit "
                                "WHERE (division_id, seq) IN (VALUES ('madinah_juz', 2), "
                                "('madinah_hizb_quarter', 2), ('ruku', 3)) ORDER BY division_id"),
                         [(2, 26), (2, 142), (2, 8)])  # hizb quarter, juz, ruku
        self.assertEqual(self.q("SELECT max(seq) FROM division_unit WHERE division_id = 'ruku'"), [(41,)])

    def test_al_fatiha_is_ruku_1(self):
        self.assertEqual(self.q("SELECT first_surah_no, first_ayah_no, last_surah_no, last_ayah_no "
                                "FROM division_unit WHERE division_id = 'ruku' AND seq = 1"), [(1, 1, 1, 7)])
        self.assertEqual(self.q("SELECT first_surah_no, first_ayah_no FROM division_unit "
                                "WHERE division_id = 'ruku' AND seq = 2"), [(2, 1)])

    def test_keys_declared(self):
        self.assertEqual(self.q("PRAGMA foreign_key_check"), [])
        fks = {(r[2], r[3]) for r in self.q("PRAGMA foreign_key_list(division_unit)")}
        self.assertEqual(fks, {("division", "division_id"), ("ayah", "first_surah_no"), ("ayah", "first_ayah_no"),
                               ("ayah", "last_surah_no"), ("ayah", "last_ayah_no")})
        self.assertEqual(self.q("SELECT count(*) FROM division_unit_name"), [(0,)])

    def test_provenance(self):
        self.assertEqual(self.q("SELECT count(*) FROM provenance WHERE table_name IN ('division', 'division_unit')"),
                         [(0,)])
        self.assertEqual({r[0] for r in self.q("SELECT table_name FROM provenance WHERE script = '11_divisions.py'")},
                         {"division.ruku", "division.madinah_juz", "division.madinah_hizb_quarter"})

    def test_report(self):
        text = (self.reports / "11_divisions.md").read_text(encoding="utf-8")
        self.assertIn("| ruku | ruku | all |", text)
        self.assertIn("| madinah_juz | juz | madinah | 3 |", text)
        self.assertIn("passed: cover: ruku", text)


class Rerun(unittest.TestCase):
    def test_keeps_other_mushafs_divisions_and_drops_its_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            build(out)
            write_division(out / "overrides", "gone", ["1:1", "2:1"])
            self.assertEqual(run11(out / "overrides", out)[0], 0)
            with sqlite3.connect(out / "content.sqlite") as con:  # a division 12 would write
                con.execute("INSERT INTO mushaf VALUES ('other', 1, 15, 'x')")
                con.execute("INSERT INTO division VALUES ('other_juz', 'juz', 'other', 'test', 100)")
                con.execute("INSERT INTO division_unit VALUES ('other_juz', 1, 1, 1, 2, 286)")
            con.close()
            code, out_text = run11(out / "no-overrides", out)
            self.assertEqual(code, 0, out_text)
            con = sqlite3.connect(out / "content.sqlite")
            try:
                self.assertEqual(con.execute("SELECT division_id FROM division ORDER BY division_id").fetchall(),
                                 [("madinah_hizb_quarter",), ("madinah_juz",), ("other_juz",), ("ruku",)])
                self.assertEqual(con.execute("SELECT count(*) FROM division_unit WHERE division_id = 'gone'")
                                 .fetchall(), [(0,)])
            finally:
                con.close()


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
        self.assertEqual(self.q("SELECT division_id, name, mushaf_id, sort FROM division WHERE mushaf_id IS NULL "
                                "ORDER BY sort"), [("ruku", "ruku", None, 0), ("scholar_x", "section", None, 1)])
        last = self.q("SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no DESC, ayah_no DESC LIMIT 1")[0]
        self.assertEqual(self.q("SELECT seq, first_surah_no, first_ayah_no, last_surah_no, last_ayah_no "
                                "FROM division_unit WHERE division_id = 'scholar_x' ORDER BY seq"),
                         [(1, 1, 1, 1, 7), (2, 2, 1, 2, 39), (3, 2, 40, 2, 141), (4, 2, 142, *last)])
        self.assertEqual(self.q("SELECT division_id, seq, language, name FROM division_unit_name"),
                         [("scholar_x", 3, "en", "Bani Israil")])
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

    def test_built_in_ids(self):
        for did in ("ruku", "madinah_juz", "indopak_juz"):
            write_division(self.overrides, did, ["1:1"])
            code, out = run11(self.overrides, self.out)
            self.assertEqual(code, 1, did)
            self.assertIn("is not a new id", out)


class Order(unittest.TestCase):
    def test_needs_the_madinah_mushaf(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            build(out, layout=False)
            code, text = run11(out / "no-overrides", out)
            self.assertEqual(code, 1)
            self.assertIn("run 10 first", text)


if __name__ == "__main__":
    unittest.main()
