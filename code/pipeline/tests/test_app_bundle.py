"""Tests for app_bundle.py: a sample content database and stand-in font files.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_d04_lisan_db as lisan_sample  # noqa: E402  (a made-up Lisan folder)
import test_shamela_dict as shamela_sample  # noqa: E402  (made-up al-Mufradat and al-Nihaya folders)

bundle = common.load_script("app_bundle.py")
FAKE_FONT = b"\x00\x01\x00\x00" + b"\x00" * 60


def build_content(out: Path) -> Path:
    db = out / "content.sqlite"
    with contextlib.redirect_stdout(io.StringIO()):
        for script in ("01_text_import.py", "03_qac_morphology.py", "06_salmone_import.py",
                       "08_translations_import.py", "10_layout.py", "11_divisions.py", "12_indopak_layout.py"):
            load = common.load_script(script)
            code = load.run(common.SAMPLES_DIR, common.OVERRIDES_DIR, db, out / "r", partial=True) \
                if script == "11_divisions.py" else load.run(common.SAMPLES_DIR, db, out / "r", partial=True)
            assert code == 0, script
        # Lane's and Salmone's text go to data/text (here out/text/, beside the database); the copy script fills
        # the tables, and 07, 09 and h02 write their links to the same folders
        lane_text = out / "text" / "lane" / "perseus"
        assert common.load_script("05_lane_import.py").run(common.SAMPLES_DIR, lane_text, out / "r", partial=True) == 0
        assert common.load_script("lane_salmone_db.py").run(db, lane_text, out / "text" / "salmone" / "perseus",
                                                              out / "r") == 0
        assert common.load_script("07_lane_links.py").run(db, out / "r", partial=True) == 0, "07_lane_links.py"
        assert common.load_script("09_salmone_word_links.py").run(db, out / "r", partial=True) == 0
        h01 = common.load_script("h01_hadith_import.py")
        code = h01.run(common.SAMPLES_DIR, db, review_csv=out / "hadith_review.csv", report=out / "r" / "h01.md")
        assert code == 0, "h01_hadith_import.py"
        assert (out / "hadith_review.csv").exists(), "h01 writes the review sheet it is given"
    # h02's analyser workers import it by name, so it runs as its own process
    h02 = subprocess.run([sys.executable, "-I", str(PIPELINE / "h02_hadith_lane.py"), "--db", str(db),
                          "--reports", str(out / "r"), "--workers", "1"], capture_output=True)
    assert h02.returncode == 0, "h02_hadith_lane.py"
    lisan = out / "lisan"
    lisan.mkdir()
    common.load_script("d04_lisan_db.py").run(lisan_sample.folder(lisan), db)
    common.load_script("d13_mufradat_nihaya_db.py").run(db, shamela_sample.sample_folders(out / "shamela"))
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
            for m in ("madinah", "indopak"):
                self.assertEqual(con.execute("SELECT count(*) FROM mushaf_word WHERE mushaf_id = ?", (m,)).fetchone(),
                                 (6439,))
            self.assertEqual(con.execute("SELECT division_id, count(*) FROM division_unit GROUP BY division_id")
                             .fetchall(), [("indopak_juz", 3), ("madinah_hizb_quarter", 20), ("madinah_juz", 3),
                                           ("ruku", 41)])
            self.assertEqual(con.execute("SELECT count(*) FROM sqlite_master WHERE name = 'indopak_juz'").fetchone(),
                             (0,))
            self.assertEqual(con.execute("SELECT count(*) FROM mushaf_word WHERE mushaf_id = 'madinah' "
                                         "AND glyph IS NULL").fetchone(), (0,))
            self.assertEqual(con.execute("SELECT count(*) FROM sqlite_master WHERE name = 'dict_segment'").fetchone(),
                             (0,))  # Lane lives in its own file
            for table, pipeline_only in (("ayah", "text_tanzil"), ("ayah", "ruku"), ("word", "text"),
                                         ("word", "text_norm")):
                self.assertNotIn(pipeline_only, [r[1] for r in con.execute(f"PRAGMA table_info({table})")])
            # The app's queries (content.dart, contextual/divisions.dart): each table is searched by a key,
            # never scanned, and no temporary index is built (the IndoPak ruku view took 0.5-1.7 s on the
            # phone when one was).
            first = "(SELECT word_id FROM word WHERE surah_no = 2 AND ayah_no = 8 AND word_position = 1)"
            last = "(SELECT max(word_id) FROM word WHERE surah_no = 2 AND ayah_no = 20)"
            for sql in [
                # page view
                "SELECT w.surah_no, w.ayah_no, w.word_position, w.kind, m.line, m.text, m.glyph FROM mushaf_word m "
                "JOIN word w USING (word_id) WHERE m.mushaf_id = 'indopak' AND m.page = 2 ORDER BY m.line, m.word_id",
                # ruku view
                "SELECT w.surah_no, w.ayah_no, w.kind, m.text FROM mushaf_word m JOIN word w USING (word_id) "
                f"WHERE m.mushaf_id = 'indopak' AND m.word_id BETWEEN {first} AND {last} ORDER BY m.word_id",
                # verse screen
                "SELECT w.word_position, w.kind, m.text FROM word w JOIN mushaf_word m "
                "ON m.mushaf_id = 'indopak' AND m.word_id = w.word_id WHERE w.surah_no = 2 AND w.ayah_no = 5 "
                "ORDER BY w.word_position",
                # the page an ayah starts on
                "SELECT m.page FROM word w JOIN mushaf_word m ON m.mushaf_id = 'madinah' AND m.word_id = w.word_id "
                "WHERE w.surah_no = 2 AND w.ayah_no = 5 AND w.word_position = 1",
                # the first ayah of a page
                "SELECT w.surah_no, w.ayah_no FROM mushaf_word m JOIN word w USING (word_id) "
                "WHERE m.mushaf_id = 'indopak' AND m.page = 3 ORDER BY m.word_id LIMIT 1",
                # a page's lines
                "SELECT line, line_type, is_centered, surah_no FROM mushaf_line WHERE mushaf_id = 'madinah' "
                "AND page = 2 ORDER BY line",
                # the word screen
                "SELECT m.text FROM word w JOIN mushaf_word m ON m.mushaf_id = 'madinah' AND m.word_id = w.word_id "
                "WHERE w.surah_no = 2 AND w.ayah_no = 5 AND w.word_position = 3",
                "SELECT segment_no, pos FROM morph WHERE word_id = 30 ORDER BY segment_no",
                # the ruku view's translations
                "SELECT edition_id, surah_no, ayah_no, text FROM quran_translation_text WHERE surah_no = 2 "
                "AND ayah_no BETWEEN 8 AND 20 AND edition_id IN ('en.sahih', 'ur.maududi')",
                "SELECT root FROM word_root WHERE word_id = 30",
            ]:
                self.assertIndexed(con, sql)
            # the verse screen's translations: the few editions, then one key search each
            plan = " ".join(r[3] for r in con.execute(
                "EXPLAIN QUERY PLAN SELECT e.edition_id, n.author, e.language, e.direction, x.text FROM edition e "
                "JOIN edition_name n ON n.edition_id = e.edition_id AND n.language = 'en' "
                "JOIN quran_translation_text x ON x.edition_id = e.edition_id AND x.surah_no = 2 AND x.ayah_no = 5 "
                "WHERE e.kind = 'translation'"))
            self.assertIn("SEARCH x USING PRIMARY KEY (edition_id=? AND surah_no=? AND ayah_no=?)", plan)
            self.assertNotIn("AUTOMATIC", plan)
            self.assertEqual(con.execute("SELECT count(*) FROM edition").fetchone(), (6,))
            # each surah's first page (once, at start-up): one search per surah
            plan = [r[3] for r in con.execute(
                "EXPLAIN QUERY PLAN SELECT s.surah_no, m.page FROM surah s JOIN word w ON w.surah_no = s.surah_no "
                "AND w.ayah_no = 1 AND w.word_position = 1 JOIN mushaf_word m ON m.mushaf_id = 'indopak' "
                "AND m.word_id = w.word_id")]
            self.assertEqual([p.split()[0] for p in plan], ["SCAN", "SEARCH", "SEARCH"], plan)
            self.assertEqual(con.execute("SELECT first_surah_no, first_ayah_no, last_ayah_no FROM division_unit "
                                         "WHERE division_id = 'ruku' AND seq = 1").fetchone(), (1, 1, 7))
            # a page's juz (content.dart): the mushaf's juz unit that holds the page's first ayah, found by
            # the key of division_unit (division is a few rows)
            plan = " ".join(r[3] for r in con.execute(
                "EXPLAIN QUERY PLAN SELECT u.seq FROM division d JOIN division_unit u USING (division_id) "
                "WHERE d.mushaf_id = 'indopak' AND d.name = 'juz' AND (u.first_surah_no < 2 OR "
                "(u.first_surah_no = 2 AND u.first_ayah_no <= 5)) ORDER BY u.seq DESC LIMIT 1"))
            self.assertIn("SEARCH u USING PRIMARY KEY (division_id=?)", plan)
            self.assertNotIn("AUTOMATIC", plan)
        finally:
            con.close()
        lane = sqlite3.connect(self.assets / "lane.sqlite")
        try:
            self.assertGreater(lane.execute("SELECT count(*) FROM dict_segment").fetchone()[0], 0)
            self.assertEqual(lane.execute("SELECT count(*) FROM salmone_segment").fetchone(), (32,))
            # the dictionary screen's queries (salmone.dart) search by a key
            self.assertIndexed(lane, "SELECT entry_id, segment_id FROM salmone_root_link WHERE root_bw = 'ktb'")
            self.assertIndexed(lane, "SELECT body_html FROM salmone_segment WHERE entry_id = 1 ORDER BY seq")
            self.assertIndexed(lane, "SELECT s.body_html FROM salmone_word_link l JOIN salmone_segment s ON "
                                     "s.id = l.segment_id WHERE l.root_bw = 'ktb' AND l.lemma_ar = 'x' AND l.kind = 'W'")
            # a word finds its own entry: 2:2's "the book" (kitaAb)
            kitab = "\u0643\u0650\u062a\u064e\u0627\u0628"
            found = {h.replace("\u0652", "") for h, in lane.execute(
                "SELECT s.headword_ar FROM salmone_word_link l JOIN salmone_segment s ON s.id = l.segment_id "
                "WHERE l.root_bw = 'ktb' AND l.kind = 'W' AND l.rule = 'headword'")}
            self.assertIn(kitab, found)
            # Lisan (lisan.dart): an entry by its root key, its text and its pages' notes, each by a key
            self.assertEqual(lane.execute("SELECT count(*) FROM lisan_record").fetchone(), (4,))
            self.assertIndexed(lane, "SELECT r.text FROM lisan_root_link l JOIN lisan_record r ON r.place = l.place "
                                     "WHERE l.root_bw = 'ktb' ORDER BY l.rank")
            self.assertIndexed(lane, "SELECT text FROM lisan_note WHERE place = 'editor:1:3'")
            self.assertIndexed(lane, "SELECT place, occurrence, word FROM lisan_word WHERE root_bw = 'ktb' "
                               "AND lemma_ar = 'x'")
            self.assertEqual(lane.execute("SELECT count(*) FROM lisan_word").fetchone(), (1,))
            # al-Mufradat and al-Nihaya (shamela_dict.dart): entries by book and root, quotations by word
            self.assertEqual(lane.execute("SELECT count(*) FROM shamela_dict_record").fetchone(), (2,))
            self.assertIndexed(lane, "SELECT place FROM shamela_dict_root_link WHERE book = 'nihaya' AND root_bw = 'ktb'")
            self.assertIndexed(lane, "SELECT place, quote FROM shamela_dict_hadith_word WHERE book = 'nihaya' "
                                     "AND hadith_key = 'bukhari:1' AND position = 3")
            self.assertIndexed(lane, "SELECT place, ref FROM shamela_dict_quran_word WHERE book = 'mufradat' "
                                     "AND word_key = '1:1:1'")
        finally:
            lane.close()
        manifest = json.loads((self.assets / "bundle.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["outputs"]), {"content.sqlite", "lane.sqlite", "hadith.sqlite"})
        self.assertEqual(manifest["tables"]["word"], 6439)
        self.assertEqual(manifest["tables"]["mushaf_word"], 2 * 6439)
        hadith = sqlite3.connect(self.assets / "hadith.sqlite")
        try:
            colls = {r[0] for r in hadith.execute("SELECT collection FROM hadith")}
            self.assertEqual(colls, {"bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik"})
            self.assertEqual(hadith.execute("SELECT count(*) FROM hadith h LEFT JOIN hadith_text t "
                                            "ON t.hadith_key = h.key WHERE t.hadith_key IS NULL").fetchone(), (0,))
            # each word: the sources' vowels, and the print's own form where it differs (shown by default)
            fields = [w.split("\t") for (t,) in hadith.execute("SELECT words FROM hadith_text") for w in t.split("\n")]
            self.assertEqual({len(f) for f in fields}, {6})
            self.assertTrue(any(f[5] for f in fields) and any(not f[5] for f in fields))
            # every English text has its placement, which the app marks when less than half is the same
            self.assertEqual(hadith.execute("SELECT count(*) FROM hadith_translation_text x LEFT JOIN "
                                            "hadith_translation_place p USING (translation_id, hadith_key, seq) "
                                            "WHERE p.hadith_key IS NULL").fetchone(), (0,))
            # the word-form index (word_forms.py): all three kinds, looked up by its key
            kinds = {r[0] for r in hadith.execute("SELECT DISTINCT kind FROM word_form")}
            self.assertEqual(kinds, {"v", "b", "s"})
            self.assertIndexed(hadith, "SELECT analyses FROM word_form WHERE kind = 'b' AND form = 'x'")
        finally:
            hadith.close()

    def assertIndexed(self, con: sqlite3.Connection, sql: str) -> None:
        """Every table of [sql] is searched by an index: no full scan, no temporary (AUTOMATIC) index."""
        plan = [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql)]
        self.assertFalse([p for p in plan if p.startswith("SCAN") or "AUTOMATIC" in p], (sql, plan))

    def test_text_must_equal_data_text(self):
        make_raw(self.raw, ALL_PAGES)
        db = Path(self.case.name) / "content.sqlite"
        shutil.copyfile(self.db, db)
        text = Path(self.case.name) / "text"
        t14 = common.load_script("14_text.py")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(t14.run(db, text, Path(self.case.name) / "r", init=True), 0)
        code, out = run(self.raw, db, self.assets, text_root=text)
        self.assertEqual(code, 0, out)
        con = sqlite3.connect(self.assets / "content.sqlite")
        try:
            self.assertEqual(con.execute("SELECT count(*) FROM verification").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT count(*) FROM person").fetchone()[0], 0)  # shipped, empty
            self.assertEqual(con.execute("SELECT count(*) FROM word_match").fetchone()[0], 0)
        finally:
            con.close()
        f = next((text / "quran").glob("*/*.md"))
        f.write_bytes(f.read_bytes().replace(b"\n\n", b"\n\nX", 1))   # a file that is no longer the text
        code, out = run(self.raw, db, Path(self.case.name) / "assets2", text_root=text)
        self.assertEqual(code, 1)
        self.assertIn("run 14_text.py", out)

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

    def test_dictionaries_rebuilt_from_data_text_alone(self):
        """CLAUDE.md: the database script only copies data/text. After 05, 06, 07, 09 and h02 have written
        their files, lane_salmone_db.py gives every table the rows the scripts themselves stored."""
        tables = ["dict_entry", "dict_entry_root", "dict_segment", "lane_root_link", "lane_word_link",
                  "lane_passage_ref", "hadith_lane_root_link", "hadith_lane_word_link", "salmone_entry",
                  "salmone_segment", "salmone_head", "salmone_root_link", "salmone_word_link"]
        copy = Path(self.case.name) / "content.sqlite"
        shutil.copyfile(self.db, copy)

        def rows() -> dict[str, list]:
            con = sqlite3.connect(copy)
            try:
                return {t: sorted(con.execute(f"SELECT * FROM {t}"), key=repr) for t in tables}
            finally:
                con.close()
        before = rows()
        self.assertTrue(before["hadith_lane_word_link"] and before["lane_word_link"] and before["salmone_word_link"])
        lane = self.out / "text" / "lane" / "perseus"
        self.assertTrue(list(lane.glob("hadith-words-*.csv")))
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            code = common.load_script("lane_salmone_db.py").run(copy, lane, self.out / "text" / "salmone" / "perseus",
                                                                  Path(self.case.name) / "r")
        self.assertEqual(code, 0, buf.getvalue())
        after = rows()
        for t in tables:
            self.assertEqual(after[t], before[t], t)

    def test_no_lane(self):
        make_raw(self.raw, ALL_PAGES)
        code, out = run(self.raw, self.db, self.assets, lane=False)
        self.assertEqual(code, 0, out)
        self.assertFalse((self.assets / "lane.sqlite").exists())

    def test_tafsir_and_commentary_files(self):
        """Without their tables (the sample database) the two files are not built; with them, each is a
        file of its own, its lookups by a key."""
        make_raw(self.raw, ALL_PAGES)
        code, out = run(self.raw, self.db, self.assets)
        self.assertEqual(code, 0, out)
        self.assertIn("tafsir.sqlite: not built", out)
        self.assertFalse((self.assets / "tafsir.sqlite").exists())
        db = Path(self.case.name) / "content.sqlite"
        shutil.copyfile(self.db, db)
        con = sqlite3.connect(db)
        try:
            con.executescript(common.load_script("t02_tafsir_db.py").SCHEMA)
            con.executescript(common.load_script("hc_db.py").SCHEMA)
            con.execute("INSERT INTO tafsir_verification VALUES ('t', '2:5', 'P', 'tester', '2026-12-25T10:00:00Z')")
            # enough rows that SQLite's statistics prefer the keys, as with the real works
            for n in range(1, 301):
                con.execute("INSERT INTO tafsir_passage VALUES ('t', ?, ?, 2, ?, ?, '1:2', '1:2', 'x', 'ayahs')",
                            (f"2:{n}", n, n, n))
                con.execute("INSERT INTO tafsir_ayah VALUES ('t', 2, ?, ?, 'passage')", (n, f"2:{n}"))
                con.execute("INSERT INTO hadith_commentary VALUES (?, 'c', 'bukhari', ?, ?, ?, NULL, NULL, ?, "
                            "'number_text', '1:2', '1:2', 'x')", (f"c:{n}", str(n), n, f"bukhari:{n}", str(n)))
                con.execute("INSERT INTO hadith_commentary_link VALUES (?, 'c', ?, 'record')", (f"bukhari:{n}", str(n)))
            con.commit()
        finally:
            con.close()
        assets = Path(self.case.name) / "assets2"
        code, out = run(self.raw, db, assets)
        self.assertEqual(code, 0, out)
        manifest = json.loads((assets / "bundle.json").read_text(encoding="utf-8"))
        self.assertIn("tafsir.sqlite", manifest["outputs"])
        self.assertIn("commentary.sqlite", manifest["outputs"])
        tafsir = sqlite3.connect(assets / "tafsir.sqlite")
        try:
            self.assertEqual(tafsir.execute("SELECT count(*) FROM tafsir_ayah").fetchone(), (300,))
            self.assertIndexed(tafsir, "SELECT p.text FROM tafsir_ayah a JOIN tafsir_passage p ON "
                                       "p.edition_id = a.edition_id AND p.place = a.place "
                                       "WHERE a.edition_id = 't' AND a.surah = 2 AND a.ayah = 5")
            self.assertIndexed(tafsir, "SELECT text FROM tafsir_margin WHERE edition_id = 'k' AND place = 'margin:1:2'")
            self.assertEqual(tafsir.execute("SELECT * FROM tafsir_verification").fetchall(),
                             [("t", "2:5", "P", "tester", "2026-12-25T10:00:00Z")])
            self.assertIndexed(tafsir, "SELECT start_at, end_at, surah, ayah FROM tafsir_quote "
                                       "WHERE edition_id = 't' AND place = '2:5'")
        finally:
            tafsir.close()
        hc = sqlite3.connect(assets / "commentary.sqlite")
        try:
            self.assertIndexed(hc, "SELECT c.text FROM hadith_commentary_link l JOIN hadith_commentary c ON "
                                   "c.edition_id = l.edition_id AND c.place = l.place WHERE l.hadith_key = 'bukhari:1'")
            self.assertIndexed(hc, "SELECT text FROM hadith_commentary_editor WHERE key = 'c:editor:1:2'")
        finally:
            hc.close()

    def test_rijal_file(self):
        """Without the rijal tables the file is not built; with them it is a file of its own, the app's
        lookups (an entry by its place, the next entry, the names) by a key."""
        make_raw(self.raw, ALL_PAGES)
        code, out = run(self.raw, self.db, self.assets)
        self.assertEqual(code, 0, out)
        self.assertIn("rijal.sqlite: not built", out)
        db = Path(self.case.name) / "content.sqlite"
        shutil.copyfile(self.db, db)
        con = sqlite3.connect(db)
        try:
            con.executescript(common.load_script("r03_rijal_db.py").SCHEMA)
            con.execute("INSERT INTO rijal_edition VALUES ('b:e', 'b', 'e', 'B', 'A', 'E', 'P', '1', 'c', 'x', '{}')")
            for n in range(1, 301):
                con.execute("INSERT INTO rijal_entry VALUES (?, 'b:e', ?, ?, 'entry', ?, 1, 1, NULL, NULL, 'x')",
                            (f"b:e:{n}", str(n), n, str(n)))
                for k, kind in enumerate(("name", "ism", "nasab", "nisba", "kunya"), 1):   # mixed, as names.csv
                    con.execute("INSERT INTO rijal_name VALUES ('b:e', ?, ?, 'head', ?, 'x', 'x')", (str(n), k, kind))
            con.commit()
        finally:
            con.close()
        assets = Path(self.case.name) / "assets2"
        code, out = run(self.raw, db, assets)
        self.assertEqual(code, 0, out)
        self.assertIn("rijal.sqlite", json.loads((assets / "bundle.json").read_text(encoding="utf-8"))["outputs"])
        rj = sqlite3.connect(assets / "rijal.sqlite")
        try:
            self.assertEqual(rj.execute("SELECT count(*) FROM rijal_entry").fetchone(), (300,))
            self.assertIndexed(rj, "SELECT text FROM rijal_entry WHERE edition_id = 'b:e' AND place = '5'")
            self.assertIndexed(rj, "SELECT text FROM rijal_entry WHERE edition_id = 'b:e' AND kind IN ('entry', 'ref') "
                                   "AND seq > 5 ORDER BY seq ASC LIMIT 1")
            self.assertIndexed(rj, "SELECT place, text FROM rijal_name WHERE edition_id = 'b:e' AND kind = 'name'")
        finally:
            rj.close()

    def test_print_scan_shipped_when_present(self):
        """scan_db.py's tables: print_scan in hadith.sqlite, commentary.sqlite and tafsir.sqlite (the files
        the screens open), print_scan_page in hadith.sqlite, looked up by their keys; none in content.sqlite."""
        make_raw(self.raw, ALL_PAGES)
        db = Path(self.case.name) / "content.sqlite"
        shutil.copyfile(self.db, db)
        con = sqlite3.connect(db)
        try:
            con.executescript(common.load_script("scan_db.py").SCHEMA)
            con.executescript(common.load_script("hc_db.py").SCHEMA)
            con.executescript(common.load_script("t02_tafsir_db.py").SCHEMA)
            con.executemany("INSERT INTO print_scan VALUES (?, 'hadith', ?, 1, 400, 'item', '', 30, 1, 400, 400, "
                            "390, 'ocr', 'omer-Iqbal', '2026-12-23', '', '')", [(p, v) for p in ("malik", "abudawud")
                                                                       for v in range(1, 5)])
            con.executemany("INSERT INTO print_scan_page VALUES ('malik', ?, 1, ?, 'ocr')",
                            [(f"malik:{n}", n) for n in range(1, 301)])
            con.commit()
        finally:
            con.close()
        code, out = run(self.raw, db, self.assets)
        self.assertEqual(code, 0, out)
        con = sqlite3.connect(self.assets / "content.sqlite")
        try:
            self.assertEqual(con.execute("SELECT count(*) FROM sqlite_master WHERE name LIKE 'print_scan%'").fetchone(),
                             (0,))
        finally:
            con.close()
        for name in ("hadith.sqlite", "commentary.sqlite", "tafsir.sqlite"):
            con = sqlite3.connect(self.assets / name)
            try:
                self.assertEqual(con.execute("SELECT count(*) FROM print_scan").fetchone(), (8,), name)
                self.assertIndexed(con, "SELECT item, file, gap FROM print_scan WHERE print_id = 'malik' AND vol = 2 "
                                        "AND first_page <= 33 AND last_page >= 33")
            finally:
                con.close()
        con = sqlite3.connect(self.assets / "hadith.sqlite")
        try:
            self.assertEqual(con.execute("SELECT count(*) FROM print_scan_page").fetchone(), (300,))
            self.assertIndexed(con, "SELECT vol, page FROM print_scan_page WHERE key = 'malik:7'")
        finally:
            con.close()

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
