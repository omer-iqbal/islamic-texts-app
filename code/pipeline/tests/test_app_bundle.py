"""Tests for app_bundle.py: a sample content database and stand-in font files.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import io
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

bundle = common.load_script("app_bundle.py")
FAKE_FONT = b"\x00\x01\x00\x00" + b"\x00" * 60


def build_content(out: Path) -> Path:
    db = out / "content.sqlite"
    with contextlib.redirect_stdout(io.StringIO()):
        for script in ("01_text_import.py", "03_qac_morphology.py", "05_lane_import.py",
                       "08_translations_import.py", "10_layout.py", "12_indopak_layout.py"):
            code = common.load_script(script).run(common.SAMPLES_DIR, db, out / "r", partial=True)
            assert code == 0, script
        assert common.load_script("07_lane_links.py").run(db, out / "r", partial=True) == 0, "07_lane_links.py"
        assert common.load_script("11_divisions.py").run(common.OVERRIDES_DIR, db, out / "r", partial=True) == 0, \
            "11_divisions.py"
        h01 = common.load_script("h01_hadith_import.py")
        code = h01.run(common.SAMPLES_DIR, db, review_csv=out / "hadith_review.csv", report=out / "r" / "h01.md")
        assert code == 0, "h01_hadith_import.py"
        assert (out / "hadith_review.csv").exists(), "h01 writes the review sheet it is given"
    # h02's analyser workers import it by name, so it runs as its own process
    h02 = subprocess.run([sys.executable, "-I", str(PIPELINE / "h02_hadith_lane.py"), "--db", str(db),
                          "--reports", str(out / "r"), "--workers", "1"], capture_output=True)
    assert h02.returncode == 0, "h02_hadith_lane.py"
    return db


def make_raw(raw: Path, names: list[str], payload: bytes = FAKE_FONT) -> None:
    (raw / "fonts").mkdir(parents=True)
    with zipfile.ZipFile(raw / bundle.V1_FONT_ZIP, "w") as z:
        for n in names:
            z.writestr(n, payload)
    (raw / bundle.HAFS_FONT).write_bytes(FAKE_FONT)
    (raw / bundle.INDOPAK_FONT).write_bytes(FAKE_FONT)
    for src in bundle.SURAH_FONTS:
        (raw / src).write_bytes(FAKE_FONT)


def run(raw: Path, db: Path, assets: Path, **kw) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = bundle.run(raw, db, assets, **kw)
    return code, buf.getvalue()


ALL_PAGES = [f"p{n}.ttf" for n in range(1, 605)]


class Bundle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        cls.db = build_content(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.case = tempfile.TemporaryDirectory(dir=self.out)
        self.raw = Path(self.case.name) / "raw"
        self.assets = Path(self.case.name) / "assets"

    def tearDown(self):
        self.case.cleanup()

    def test_full_bundle(self):
        make_raw(self.raw, ALL_PAGES)
        code, out = run(self.raw, self.db, self.assets)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(list((self.assets / "fonts" / "v1").glob("p*.ttf"))), 604)
        self.assertTrue((self.assets / "fonts" / "hafs.ttf").exists())
        self.assertTrue((self.assets / "fonts" / "surah_name.ttf").exists())
        self.assertTrue((self.assets / "fonts" / "surah_header.ttf").exists())
        self.assertTrue((self.assets / "fonts" / "indopak.ttf").exists())
        con = sqlite3.connect(self.assets / "content.sqlite")
        try:
            self.assertEqual(con.execute("SELECT count(*) FROM indopak_word").fetchone(), (6439,))
            self.assertEqual(con.execute("SELECT count(*) FROM indopak_juz").fetchone(), (3,))
            self.assertEqual(con.execute("SELECT count(*) FROM word WHERE glyph_v1 IS NULL").fetchone(), (0,))
            self.assertEqual(con.execute("SELECT count(*) FROM sqlite_master WHERE name = 'dict_segment'").fetchone(),
                             (0,))  # Lane lives in its own file
            cols = [r[1] for r in con.execute("PRAGMA table_info(ayah)")]
            self.assertNotIn("text_tanzil", cols)
            plan = " ".join(r[3] for r in con.execute(
                "EXPLAIN QUERY PLAN SELECT glyph_v1 FROM word WHERE page = 2 ORDER BY line, qul_id"))
            self.assertIn("word_page_line", plan)
            # Every IndoPak query joins the two word tables on qul_id; without an index on each side SQLite
            # built one for every query (the IndoPak ruku view took 0.5-1.7 s on the phone).
            where = "((w.surah = 2 AND w.ayah >= 8) OR (w.surah > 2 AND w.surah < 2) OR (w.surah = 2 AND w.ayah <= 20))"
            self.assertNotIn("AUTOMATIC", " ".join(r[3] for r in con.execute(  # ruku view
                f"EXPLAIN QUERY PLAN SELECT i.text FROM word w JOIN indopak_word i USING (qul_id) WHERE {where} "
                "ORDER BY w.surah, w.ayah, w.position")))
            for sql in [
                "SELECT w.key, i.text FROM indopak_word i JOIN word w USING (qul_id) WHERE i.page = 2 "
                "ORDER BY i.line, i.qul_id",  # page view
                "SELECT i.text FROM word w JOIN indopak_word i USING (qul_id) WHERE w.surah = 2 AND w.ayah = 5 "
                "ORDER BY w.position",  # verse screen
            ]:
                self.assertIndexed(con, sql)
            self.assertEqual(con.execute("SELECT first_surah, first_ayah, last_ayah FROM division_unit "
                                         "WHERE division_id = 'ruku' AND seq = 1").fetchone(), (1, 1, 7))
        finally:
            con.close()
        lane = sqlite3.connect(self.assets / "lane.sqlite")
        try:
            self.assertGreater(lane.execute("SELECT count(*) FROM dict_segment").fetchone()[0], 0)
        finally:
            lane.close()
        manifest = json.loads((self.assets / "bundle.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["outputs"]), {"content.sqlite", "lane.sqlite", "hadith.sqlite"})
        self.assertEqual(manifest["tables"]["word"], 6439)
        hadith = sqlite3.connect(self.assets / "hadith.sqlite")
        try:
            colls = {r[0] for r in hadith.execute("SELECT collection FROM hadith")}
            self.assertEqual(colls, {"bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik"})
            self.assertEqual(hadith.execute("SELECT count(*) FROM hadith h LEFT JOIN hadith_text t "
                                            "ON t.hadith_key = h.key WHERE t.hadith_key IS NULL").fetchone(), (0,))
        finally:
            hadith.close()

    def assertIndexed(self, con: sqlite3.Connection, sql: str) -> None:
        """Every table of [sql] is searched by an index: no full scan, no temporary (AUTOMATIC) index."""
        plan = [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql)]
        self.assertFalse([p for p in plan if p.startswith("SCAN") or "AUTOMATIC" in p], (sql, plan))

    def test_declared_keys(self):
        """The app's copy has the pipeline's keys: primary key, UNIQUE, foreign keys, WITHOUT ROWID,
        and every index whose columns are copied; nothing else."""
        make_raw(self.raw, ALL_PAGES)
        code, out = run(self.raw, self.db, self.assets)
        self.assertEqual(code, 0, out)

        def keys(con: sqlite3.Connection, table: str, cols: set[str]) -> dict:
            info = con.execute(f"PRAGMA table_info({table})").fetchall()
            idx = set()
            for _s, name, unique, origin, _p in con.execute(f"PRAGMA index_list({table})"):
                icols = tuple(r[2] for r in con.execute(f"PRAGMA index_info({name})"))
                if set(icols) <= cols and origin != "pk":
                    idx.add((icols, unique, origin))
            sql = con.execute("SELECT sql FROM sqlite_master WHERE name = ?", (table,)).fetchone()[0]
            return {
                "pk": [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])],
                "indexes": idx,
                "fks": {(r[2], r[3], r[4]) for r in con.execute(f"PRAGMA foreign_key_list({table})") if r[3] in cols},
                "without_rowid": "WITHOUT ROWID" in sql.upper(),
            }

        src = sqlite3.connect(self.db)
        try:
            for name, tables in (("content", bundle.TABLES), ("lane", bundle.LANE_TABLES),
                                 ("hadith", bundle.HADITH_TABLES)):
                app = sqlite3.connect(self.assets / f"{name}.sqlite")
                try:
                    for table, cols in tables.items():
                        copied = {r[1] for r in app.execute(f"PRAGMA table_info({table})")}
                        if cols is not None:
                            self.assertEqual(copied, set(cols), table)
                        self.assertEqual(keys(app, table, copied), keys(src, table, copied), f"{name}.{table}")
                finally:
                    app.close()
        finally:
            src.close()
        app = sqlite3.connect(self.assets / "content.sqlite")
        try:  # a pipeline-only column takes its index with it
            self.assertEqual(app.execute("SELECT count(*) FROM sqlite_master WHERE name = 'word_norm'").fetchone(),
                             (0,))
        finally:
            app.close()

    def test_no_lane(self):
        make_raw(self.raw, ALL_PAGES)
        code, out = run(self.raw, self.db, self.assets, lane=False)
        self.assertEqual(code, 0, out)
        self.assertFalse((self.assets / "lane.sqlite").exists())

    def test_missing_page_font_fails(self):
        make_raw(self.raw, ALL_PAGES[:-1])
        code, out = run(self.raw, self.db, self.assets)
        self.assertEqual(code, 1)
        self.assertIn("font zip: 603 entries", out)
        self.assertFalse(self.assets.exists())

    def test_not_a_font_fails(self):
        make_raw(self.raw, ALL_PAGES, payload=b"PK\x03\x04junk")
        code, out = run(self.raw, self.db, self.assets)
        self.assertEqual(code, 1)
        self.assertIn("entries are not fonts", out)

    def test_indopak_font_not_a_font_fails(self):
        make_raw(self.raw, ALL_PAGES)
        (self.raw / bundle.INDOPAK_FONT).write_bytes(b"<html>")
        code, out = run(self.raw, self.db, self.assets)
        self.assertEqual(code, 1)
        self.assertIn(f"IndoPak font: {bundle.INDOPAK_FONT.as_posix()} is not a TrueType/OpenType file", out)
        self.assertFalse(self.assets.exists())

    def test_old_assets_kept_on_failure(self):
        self.assets.mkdir()
        (self.assets / "keep.txt").write_text("x")
        make_raw(self.raw, ALL_PAGES[:10])
        code, _ = run(self.raw, self.db, self.assets)
        self.assertEqual(code, 1)
        self.assertTrue((self.assets / "keep.txt").exists())


if __name__ == "__main__":
    unittest.main()
