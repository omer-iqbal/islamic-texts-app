"""Tests for script 14 (data/text/) on made-up text in a small database, and on the real data/text/.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

import contextlib
import csv
import io
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t14 = common.load_script("14_text.py")


def make_db(path: Path) -> None:
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE word (word_id INTEGER PRIMARY KEY, surah_no INTEGER, ayah_no INTEGER);
        CREATE TABLE edition (edition_id TEXT PRIMARY KEY, kind TEXT);
        CREATE TABLE translation_text (edition_id TEXT, surah_no INTEGER, ayah_no INTEGER, text TEXT,
                                       PRIMARY KEY (edition_id, surah_no, ayah_no));
        CREATE TABLE commentary (edition_id TEXT, seq INTEGER, parent_seq INTEGER, first_word_id INTEGER,
                                 last_word_id INTEGER, kind TEXT, note_no TEXT, text TEXT,
                                 PRIMARY KEY (edition_id, seq));
        CREATE TABLE provenance (table_name TEXT, source_file TEXT, sha256 TEXT, script TEXT,
                                 script_version TEXT, built_at TEXT);
    """)
    con.executemany("INSERT INTO word VALUES (?,?,?)",
                    [(1, 1, 1), (2, 1, 1), (3, 1, 2), (4, 1, 2), (5, 2, 1), (6, 2, 1)])
    con.executemany("INSERT INTO edition VALUES (?,?)", [("en.a", "translation"), ("en.b", "translation"),
                                                       ("ar.c", "tafsir")])
    con.executemany("INSERT INTO translation_text VALUES (?,?,?,?)", [
        ("en.a", 1, 1, "One[^1] line."), ("en.a", 1, 2, "Two.\nSecond paragraph.[^10][^9]"),
        ("en.a", 2, 1, "Three."), ("en.b", 1, 1, "Uno."), ("en.b", 2, 1, "Tres.")])
    con.executemany("INSERT INTO commentary VALUES (?,?,?,?,?,?,?,?)", [
        ("en.a", 1, None, 1, 2, "note", "1", "A note."),
        ("en.a", 2, None, 3, 4, "note", "10", "Ten.\nIts second paragraph.\nThird."),
        ("en.a", 3, None, 3, 4, "note", "9", "Nine, after ten in the print."),
        ("en.b", 1, None, 5, 6, "note", "2122-A", "A note on an ayah without text.")])
    con.execute("DELETE FROM translation_text WHERE edition_id = 'en.b' AND surah_no = 2")
    con.execute("INSERT INTO provenance VALUES ('translation_text', 'x', 'h', '08', '1', '2026-01-01T00:00:00Z')")
    con.commit()
    con.close()


def quiet(fn, *args, **kw):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = fn(*args, **kw)
    return code, out.getvalue()


class SurahFile(unittest.TestCase):
    def test_round_trip(self):
        ayahs = [t14.Ayah(1, 1, "One.\nTwo.", [("5", "Note.\nMore."), ("5a", "Other.")]),
                 t14.Ayah(1, 3, None, [("7", "Only a note.")])]
        text = t14.write_surah(ayahs)
        self.assertEqual(text, "## 1:1\n\nOne.\n\nTwo.\n\n[^5]: Note.\n\n    More.\n\n[^5a]: Other.\n\n"
                               "## 1:3\n\n[^7]: Only a note.\n")
        back, errors = t14.read_surah(text, 1)
        self.assertEqual(errors, [])
        self.assertEqual(back, ayahs)

    def test_not_the_one_written_form(self):
        for bad in ("## 1:1\n\nOne.", "## 1:1\n\nOne.\n\n", "## 1:1\nOne.\n", "## 1:1\n\nOne. \n",
                    "## 1:1\n\n    Indented.\n", "## 1:1\n\n[^1]: N.\n\nTranslation after the note.\n",
                    "## 1:2\n\nA.\n\n## 1:1\n\nB.\n", "## 2:1\n\nA.\n", "Before.\n\n## 1:1\n\nA.\n",
                    "## 1:1\n\n[^1]: N.\n\n[^1]: Twice.\n", "## 1:1\n"):
            with self.subTest(bad=bad):
                self.assertNotEqual(t14.read_surah(bad, 1)[1], [])


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.db, self.root, self.reports = d / "c.sqlite", d / "text", d / "reports"
        make_db(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self):
        con = sqlite3.connect(self.db)
        try:
            return (con.execute("SELECT * FROM translation_text ORDER BY 1,2,3").fetchall(),
                    con.execute("SELECT * FROM commentary ORDER BY 1,2").fetchall())
        finally:
            con.close()

    def init(self):
        before = self.rows()
        code, out = quiet(t14.run, self.db, self.root, self.reports, init=True)
        self.assertEqual(code, 0, out)
        return before

    def edit(self, edition, surah, old, new):
        f = self.root / "quran" / edition / f"{surah:03d}.md"
        s = f.read_bytes().decode()
        self.assertEqual(s.count(old), 1)
        f.write_bytes(s.replace(old, new).encode())

    def add_row(self, name, fields, row):
        with (self.root / name).open("a", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, fields, lineterminator="\n").writerow(row)

    def test_init_writes_the_import_unchanged(self):
        before = self.init()
        self.assertEqual(self.rows(), before)   # the same rows, notes in their order (10 before 9)
        self.assertEqual(sorted(p.name for p in (self.root / "quran" / "en.a").iterdir()), ["001.md", "002.md"])
        self.assertFalse((self.root / "quran" / "ar.c").exists())
        code, out = quiet(t14.run, self.db, self.root, self.reports, init=True)
        self.assertEqual(code, 1)               # only once
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.rows(), before)
        self.assertNotIn("One", (self.reports / "14_text.md").read_text(encoding="utf-8"))

    def test_a_change_not_listed_stops(self):
        before = self.init()
        self.edit("en.a", 1, "Two.", "Two!")
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("en.a 1:2: differs from the import", out)
        self.assertNotIn("Two", out)
        self.assertEqual(self.rows(), before)

    def test_a_listed_correction_goes_into_the_database(self):
        self.init()
        self.edit("en.a", 1, "Ten.", "Ten!")
        self.add_row("corrections.csv", t14.CORRECTIONS_FIELDS, {
            "edition_id": "en.a", "at": "1:2", "note": "10", "date": "2026-12-17", "kind": "corrected",
            "import_sha256": t14.sha256("Ten.\nIts second paragraph.\nThird.")})
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        self.assertIn(("en.a", 2, None, 3, 4, "note", "10", "Ten!\nIts second paragraph.\nThird."), self.rows()[1])

    def test_the_import_is_kept_after_the_database_holds_the_corrections(self):
        self.init()
        self.edit("en.a", 2, "Three.", "Three!")
        self.add_row("corrections.csv", t14.CORRECTIONS_FIELDS, {
            "edition_id": "en.a", "at": "2:1", "note": "", "date": "2026-12-17", "kind": "corrected",
            "import_sha256": ""})
        self.assertEqual(quiet(t14.run, self.db, self.root, self.reports)[0], 0)
        self.edit("en.a", 1, "One[^1] line.", "One[^1] line!")   # not listed: must still be caught
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("en.a 1:1: differs from the import", out)

    def test_a_new_import_under_a_correction_is_listed(self):
        self.init()
        self.edit("en.a", 2, "Three.", "Three!")
        self.add_row("corrections.csv", t14.CORRECTIONS_FIELDS, {
            "edition_id": "en.a", "at": "2:1", "note": "", "date": "2026-12-17", "kind": "corrected",
            "import_sha256": t14.sha256("Three.")})
        con = sqlite3.connect(self.db)
        con.execute("UPDATE translation_text SET text = 'Three?' WHERE edition_id = 'en.a' AND surah_no = 2")
        con.execute("UPDATE provenance SET built_at = '2026-02-01T00:00:00Z' WHERE table_name = 'translation_text'")
        con.commit()
        con.close()
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        self.assertIn("en.a 2:1", (self.reports / "14_text.md").read_text(encoding="utf-8"))

    def test_untouched_text_that_the_import_changed_stops(self):
        self.init()
        con = sqlite3.connect(self.db)
        con.execute("UPDATE translation_text SET text = 'Uno?' WHERE edition_id = 'en.b'")
        con.execute("UPDATE provenance SET built_at = '2026-02-01T00:00:00Z' WHERE table_name = 'translation_text'")
        con.commit()
        con.close()
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("en.b 1:1: differs from the import", out)

    def test_seals(self):
        self.init()
        row = {"edition_id": "en.a", "at": "1:1", "note": "", "print": "A publisher, 1990", "date": "2026-12-17",
               "seal": t14.sha256("One[^1] line.")}
        self.add_row("verified.csv", t14.VERIFIED_FIELDS, row)
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        con = sqlite3.connect(self.db)
        try:
            self.assertEqual(con.execute("SELECT * FROM verification").fetchall(),
                             [("en.a", 1, 1, "", "A publisher, 1990", "2026-12-17")])
        finally:
            con.close()
        self.edit("en.a", 1, "One[^1] line.", "One[^1] line!")
        self.add_row("corrections.csv", t14.CORRECTIONS_FIELDS, {
            "edition_id": "en.a", "at": "1:1", "note": "", "date": "2026-12-17", "kind": "corrected",
            "import_sha256": ""})
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)               # corrected after it was verified, seal not renewed
        self.assertIn("the seal does not match", out)

    def test_an_added_passage_must_be_listed(self):
        self.init()
        self.edit("en.b", 2, "## 2:1\n\n", "## 2:1\n\nTres.\n\n")
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("not listed as added", out)
        self.add_row("corrections.csv", t14.CORRECTIONS_FIELDS, {
            "edition_id": "en.b", "at": "2:1", "note": "", "date": "2026-12-17", "kind": "added",
            "import_sha256": ""})
        self.assertEqual(quiet(t14.run, self.db, self.root, self.reports)[0], 0)


class RealText(unittest.TestCase):
    """The tracked data/text/: every file in its one written form, every seal right."""

    def test_data_text(self):
        if not (t14.TEXT_DIR / "books.csv").exists():
            self.skipTest("data/text/ is not written yet")
        text = t14.read_text(t14.TEXT_DIR)
        self.assertEqual(text.errors, [])
        self.assertGreater(text.files, 0)


if __name__ == "__main__":
    unittest.main()
