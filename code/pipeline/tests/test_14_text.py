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
        CREATE TABLE word (word_id INTEGER PRIMARY KEY, surah_no INTEGER, ayah_no INTEGER, word_position INTEGER,
                           kind TEXT);
        CREATE TABLE edition (edition_id TEXT PRIMARY KEY, kind TEXT);
        CREATE TABLE quran_translation_text (edition_id TEXT, surah_no INTEGER, ayah_no INTEGER, text TEXT,
                                       PRIMARY KEY (edition_id, surah_no, ayah_no));
        CREATE TABLE quran_commentary (edition_id TEXT, seq INTEGER, first_word_id INTEGER,
                                 last_word_id INTEGER, note_no TEXT, text TEXT,
                                 PRIMARY KEY (edition_id, seq));
        CREATE TABLE provenance (table_name TEXT, source_file TEXT, sha256 TEXT, script TEXT,
                                 script_version TEXT, built_at TEXT);
    """)
    con.executemany("INSERT INTO word VALUES (?,?,?,?,?)",     # 1:1 and 1:2 have two words, 2:1 one
                    [(1, 1, 1, 1, "word"), (2, 1, 1, 2, "word"), (3, 1, 2, 1, "word"), (4, 1, 2, 2, "word"),
                     (5, 2, 1, 1, "word"), (6, 2, 1, 2, "ayah_end")])
    con.executemany("INSERT INTO edition VALUES (?,?)", [("en.a", "translation"), ("en.b", "translation"),
                                                       ("ar.c", "tafsir")])
    con.executemany("INSERT INTO quran_translation_text VALUES (?,?,?,?)", [
        ("en.a", 1, 1, "One[^1] line."), ("en.a", 1, 2, "Two.\nSecond paragraph.[^10][^9]"),
        ("en.a", 2, 1, "Three."), ("en.b", 1, 1, "Uno."), ("en.b", 2, 1, "Tres.")])
    con.executemany("INSERT INTO quran_commentary VALUES (?,?,?,?,?,?)", [
        ("en.a", 1, 1, 2, "1", "A note."),
        ("en.a", 2, 3, 4, "10", "Ten.\nIts second paragraph.\nThird."),
        ("en.a", 3, 3, 4, "9", "Nine, after ten in the print."),
        ("en.b", 1, 5, 6, "2122-A", "A note on an ayah without text.")])
    con.execute("DELETE FROM quran_translation_text WHERE edition_id = 'en.b' AND surah_no = 2")
    con.execute("INSERT INTO provenance VALUES ('quran_translation_text', 'x', 'h', '08', '1', '2026-01-01T00:00:00Z')")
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


class CollectionFile(unittest.TestCase):
    def test_round_trip(self):
        entries = [t14.Ayah(0, 1, "One[^1].", [("1", "Note.\nMore.")]), t14.Ayah(0, 12, "Twelve.")]
        text = t14.write_collection(entries)
        self.assertEqual(text, "## 1\n\nOne[^1].\n\n[^1]: Note.\n\n    More.\n\n## 12\n\nTwelve.\n")
        back, errors = t14.read_collection(text)
        self.assertEqual((back, errors), (entries, []))

    def test_not_the_one_written_form(self):
        for bad in ("## 0:1\n\nA.\n", "## 2\n\nA.\n\n## 1\n\nB.\n", "## 1\n\nA.", "## bukhari:1\n\nA.\n"):
            with self.subTest(bad=bad):
                self.assertNotEqual(t14.read_collection(bad)[1], [])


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
            return (con.execute("SELECT * FROM quran_translation_text ORDER BY 1,2,3").fetchall(),
                    con.execute("SELECT * FROM quran_commentary ORDER BY 1,2").fetchall())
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

    def test_a_references_address_is_checked(self):
        self.init()
        for new, wrong in (("Ten [v. 3](quran:1:2).", False), ("Ten [v. 9](quran:1:999).", True), ("Ten [v. 3](quran:1:2-1).", True)):
            text = t14.read_text(self.root)
            text.passages[("en.a", 1, 2, "10")] = new
            con = sqlite3.connect(self.db)
            errors = t14.check_places(con, text)
            con.close()
            self.assertEqual(any("points to no ayah" in e for e in errors), wrong, new)

    def test_the_prints_pages(self):
        self.init()
        ayahs = sorted(k[1:3] for k in t14.read_text(self.root).passages if k[0] == "en.a" and not k[3])
        pages = {k: 7 + i // 2 for i, k in enumerate(ayahs)}
        tp = t14.translation_pages

        def write(root, edition, starts):
            return tp.write_new(root, edition, {k: tp.Span(p, p) for k, p in starts.items()})
        self.assertEqual(write(self.root, "en.a", pages), f"{len(pages)} pages")
        self.assertEqual(write(self.root, "en.a", pages), "nothing, it is there")
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT * FROM quran_translation_page ORDER BY 2, 3").fetchall(),
                         [("en.a", *k, p, p) for k, p in pages.items()])
        con.close()
        path = self.root / "quran-pages" / "en.a.csv"
        good = path.read_text(encoding="utf-8")
        self.assertIn("NOTHING", write(self.root, "en.a", {ayahs[0]: 99}))
        self.assertEqual(path.read_text(encoding="utf-8"), good)        # what is there is never changed
        lines = good.splitlines()
        # the first ayah on page 7, the second goes on from 7 to 8
        path.write_text("\n".join([*lines[:2], lines[2] + "-8", *lines[3:]]) + "\n", encoding="utf-8")
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT page, last_page FROM quran_translation_page ORDER BY surah_no, ayah_no LIMIT 2").fetchall(),
                         [(7, 7), (7, 8)])
        con.close()
        self.assertIn("NOTHING", write(self.root, "en.a", pages))
        for bad, said in ((lines[:-1], "1 ayahs are not the edition's"), ([lines[0], *lines[:0:-1]], "is out of order"),
                          ([*lines[:-1], "1:x,3"], "needs an ayah and a page"), (["at,p"], "the columns must be"),
                          ([lines[0], lines[1] + "-8", *lines[2:]], "is out of order"),
                          ([lines[0], lines[1] + "-6", *lines[2:]], "needs an ayah and a page")):
            path.write_text("\n".join(bad) + "\n", encoding="utf-8")
            code, out = quiet(t14.run, self.db, self.root, self.reports)
            self.assertEqual(code, 1)
            self.assertIn(said, out)

    def test_the_last_pages_are_added_to_a_file_that_is_there(self):
        tp = t14.translation_pages
        span, ayahs = tp.Span, [(1, 1), (1, 2), (1, 3), (1, 4), (2, 1)]
        # as stored: 1:2 was corrected to where it ends, 1:3 to a page the print has not for it, 1:4 has its last page
        stored = dict(zip(ayahs, (span(4, 4), span(6, 6), span(8, 8), span(8, 10), span(10, 10))))
        tp.write(self.root, "en.a", stored)
        read = dict(zip(ayahs, (span(4, 5), span(5, 7), span(7, 7), span(8, 9), span(10, 10))))
        path = self.root / tp.FOLDER / "en.a.csv"
        before = path.read_bytes()
        self.assertEqual(tp.add_ends(self.root, "en.a", read, False), "2 last pages could be added (--ends), of 5 ayahs")
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(tp.add_ends(self.root, "en.a", read, True), "2 last pages added, of 5 ayahs")
        self.assertEqual([str(p) for p in tp.read(path)[0].values()], ["4-5", "6-7", "8", "8-10", "10"])

    def test_an_empty_line_starts_a_paragraph(self):
        text = "First line,\nsecond line.\n\nA new paragraph,\nits second line."
        file = t14.write_surah([t14.Ayah(1, 1, text, [("1", "A note.")]), t14.Ayah(1, 2, "Next.")])
        self.assertIn("\n\nsecond line.\n\n\\\n\nA new paragraph,\n\n", file)
        ayahs, errors = t14.read_surah(file, 1)
        self.assertEqual((ayahs[0].text, errors), (text, []))
        for bad in ("## 1:1\n\n\\\n\nLine.\n", "## 1:1\n\nLine.\n\n\\\n", "## 1:1\n\nOne.\n\n\\\n\n\\\n\nTwo.\n"):
            self.assertIn("an empty line", " ".join(t14.read_surah(bad, 1)[1]))

    def test_the_pages_of_the_notes(self):
        self.init()
        notes = [k[1:] for k in t14.read_text(self.root).passages if k[0] == "en.a" and k[3]]
        self.assertGreater(len(notes), 1)
        pages = {k: 7 + i for i, k in enumerate(sorted(notes))}
        tp = t14.translation_pages

        def write(root, edition, starts):
            return tp.write_new_notes(root, edition, {k: tp.Span(p, p) for k, p in starts.items()})
        self.assertEqual(write(self.root, "en.a", pages), f"{len(pages)} pages")
        self.assertEqual(write(self.root, "en.a", pages), "nothing, it is there")
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT * FROM quran_note_page ORDER BY page").fetchall(),
                         [("en.a", *k, p, p) for k, p in pages.items()])
        con.close()
        path = self.root / "quran-note-pages" / "en.a.csv"
        good = path.read_text(encoding="utf-8")
        self.assertIn("NOTHING", write(self.root, "en.a", {(1, 1, "9"): 99}))
        self.assertEqual(path.read_text(encoding="utf-8"), good)
        lines = good.splitlines()
        # a note without a page is no error: the user may have added it just now
        for bad, said in ((lines[:-1], None), ([*lines, "114:6,777,99"], "1 notes are not the edition's, first 114:6 note 777"),
                          ([lines[0], *lines[:0:-1]], "is out of order"), ([*lines[:-1], "1:1,,3"], "needs an ayah, a note and a page"),
                          (["at,page"], "the columns must be")):
            path.write_text("\n".join(bad) + "\n", encoding="utf-8")
            code, out = quiet(t14.run, self.db, self.root, self.reports)
            self.assertEqual(code, 1 if said else 0, out)
            self.assertIn(said or "", out)

    def test_the_groups_of_verses(self):
        self.init()
        ayahs = sorted(k[1:3] for k in t14.read_text(self.root).passages if k[0] == "en.a" and not k[3])
        tg = t14.translation_groups
        groups = tg.from_starts({(1, 2)}, ayahs)            # a surah's first ayah starts one all the same
        self.assertEqual([g[:2] for g in groups], [(1, 1), (1, 2), *sorted({(s, 1) for s, _ in ayahs if s > 1})])
        self.assertEqual(tg.write_new(self.root, "en.a", groups), f"{len(groups)} groups")
        self.assertEqual(tg.write_new(self.root, "en.a", groups), "nothing, it is there")
        self.assertIn("NOTHING", tg.write_new(self.root, "en.a", groups[:1]))
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT * FROM quran_translation_group ORDER BY 2, 3").fetchall(),
                         [("en.a", *g) for g in groups])
        con.close()
        path = self.root / "quran-groups" / "en.a.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        for bad, said in ((lines[:-1], "do not follow on"), ([lines[0], *lines[:0:-1]], "do not follow on"),
                          ([*lines[:-1], "2:1,1:1"], "needs the first and the last ayah"), (["first"], "the columns must be")):
            path.write_text("\n".join(bad) + "\n", encoding="utf-8")
            code, out = quiet(t14.run, self.db, self.root, self.reports)
            self.assertEqual(code, 1)
            self.assertIn(said, out)

    def test_a_listed_correction_goes_into_the_database(self):
        self.init()
        self.edit("en.a", 1, "Ten.", "Ten!")
        self.add_row("corrections.csv", t14.CORRECTIONS_FIELDS, {
            "edition_id": "en.a", "at": "1:2", "note": "10", "date": "2026-12-17", "kind": "corrected",
            "import_sha256": t14.sha256("Ten.\nIts second paragraph.\nThird.")})
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        self.assertIn(("en.a", 2, 3, 4, "10", "Ten!\nIts second paragraph.\nThird."), self.rows()[1])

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
        con.execute("UPDATE quran_translation_text SET text = 'Three?' WHERE edition_id = 'en.a' AND surah_no = 2")
        con.execute("UPDATE provenance SET built_at = '2026-02-01T00:00:00Z' WHERE table_name = 'quran_translation_text'")
        con.commit()
        con.close()
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        self.assertIn("en.a 2:1", (self.reports / "14_text.md").read_text(encoding="utf-8"))

    def test_untouched_text_that_the_import_changed_stops(self):
        self.init()
        con = sqlite3.connect(self.db)
        con.execute("UPDATE quran_translation_text SET text = 'Uno?' WHERE edition_id = 'en.b'")
        con.execute("UPDATE provenance SET built_at = '2026-02-01T00:00:00Z' WHERE table_name = 'quran_translation_text'")
        con.commit()
        con.close()
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("en.b 1:1: differs from the import", out)

    def test_seals(self):
        self.init()
        row = {"edition_id": "en.a", "at": "1:1", "note": "", "print": "A publisher, 1990", "verifier": "tester",
               "verified_at": "2026-12-17T10:01:00Z", "seal": t14.sha256("One[^1] line.\n\n[^1]: A note.")}
        self.add_row("verified.csv", t14.VERIFIED_FIELDS, row)
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)               # the verifier is not in people.csv
        self.assertIn("verifier 'tester' is not in people.csv", out)
        self.add_row("people.csv", t14.PEOPLE_FIELDS, {"person_id": "tester", "name": "A Tester"})
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        con = sqlite3.connect(self.db)
        try:
            self.assertEqual(con.execute("SELECT * FROM verification").fetchall(),
                             [("en.a", 1, 1, "", "A publisher, 1990", "tester", "2026-12-17T10:01:00Z")])
            self.assertEqual(con.execute("SELECT * FROM person").fetchall(), [("tester", "A Tester")])
        finally:
            con.close()
        self.add_row("verified.csv", t14.VERIFIED_FIELDS, {**row, "verified_at": "2026-12-17"})
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("verified_at must be a UTC time", out)
        rows, _ = t14.read_csv(self.root / "verified.csv", t14.VERIFIED_FIELDS)
        t14.write_csv(self.root / "verified.csv", t14.VERIFIED_FIELDS, rows[:1])
        self.edit("en.a", 1, "One[^1] line.", "One[^1] line!")
        self.add_row("corrections.csv", t14.CORRECTIONS_FIELDS, {
            "edition_id": "en.a", "at": "1:1", "note": "", "date": "2026-12-17", "kind": "corrected",
            "import_sha256": ""})
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)               # corrected after it was verified, seal not renewed
        self.assertIn("the seal does not match", out)
        self.edit("en.a", 1, "One[^1] line!", "One[^1] line.")
        self.assertEqual(quiet(t14.run, self.db, self.root, self.reports)[0], 0)
        self.edit("en.a", 1, "[^1]: A note.", "[^1]: A note!")
        self.assertIn("the seal does not match the text and its notes", "".join(t14.read_text(self.root).errors))

    def test_a_note_has_no_verification_of_its_own(self):
        self.init()
        self.add_row("people.csv", t14.PEOPLE_FIELDS, {"person_id": "tester", "name": "A Tester"})
        self.add_row("verified.csv", t14.VERIFIED_FIELDS, {
            "edition_id": "en.a", "at": "1:1", "note": "1", "print": "P", "verifier": "tester",
            "verified_at": "2026-12-25T10:00:00Z", "seal": t14.seal_of("A note.")})
        self.assertIn("a note is verified with its verse", "".join(t14.read_text(self.root).errors))

    def test_a_tafsirs_rows_are_left_to_t02(self):
        self.init()
        self.add_row("verified.csv", t14.VERIFIED_FIELDS, {
            "edition_id": "work-a", "at": "2:1-5", "note": "", "print": "P", "verifier": "x", "verified_at": "", "seal": ""})
        self.assertEqual(len(t14.read_text(self.root).errors), 1)      # no such edition
        (self.root / "tafsir").mkdir()
        (self.root / "tafsir" / "editions.csv").write_text("edition_id,work\nwork-a,a\n", encoding="utf-8")
        text = t14.read_text(self.root)
        self.assertEqual((text.errors, text.verified), ([], {}))

    def test_the_notes_a_verse_opens(self):
        passages = {("n", 1, 1, "1"): "One.", ("n", 1, 2, "1"): "One again.", ("n", 1, 2, "2a"): "Two.",
                    ("n", 2, 2, "3"): "Another surah's.", ("t", 1, 1, "3"): "Not its own.",
                    ("t", 1, 2, ""): "A[^1] b[^2a] c[^1] d[^3].", ("t", 1, 3, ""): "A[^2a] b[^1]."}
        notes = {"t": "n"}
        self.assertEqual(t14.verse_notes(passages, notes, "t", 1, 2), [("n", 1, 2, "1"), ("n", 1, 2, "2a")])
        # A neighbour's note, as the app opens it: the first of the surah with that number.
        self.assertEqual(t14.verse_notes(passages, notes, "t", 1, 3), [("n", 1, 2, "2a"), ("n", 1, 1, "1")])
        self.assertEqual(t14.verse_notes(passages, notes, "t", 1, 3, text="A."), [])
        self.assertEqual(t14.verse_notes(passages, {}, "t", 1, 2), [("t", 1, 1, "3")])
        sealed = t14.verse_seal(passages, notes, "t", 1, 3)
        passages[("n", 1, 2, "1")] = "Changed."       # not one of its notes
        self.assertEqual(t14.verse_seal(passages, notes, "t", 1, 3), sealed)
        passages[("n", 1, 1, "1")] = "Changed."
        self.assertNotEqual(t14.verse_seal(passages, notes, "t", 1, 3), sealed)
        self.assertEqual(t14.verse_seal({("t", 1, 1, ""): '<w n="1">One</w>.'}, {}, "t", 1, 1), t14.sha256("One."))

    def test_whose_notes_an_edition_uses(self):
        self.init()
        con = sqlite3.connect(self.db)
        con.execute("ALTER TABLE edition ADD COLUMN notes_edition_id TEXT")
        con.execute("UPDATE edition SET notes_edition_id = 'en.a' WHERE edition_id = 'en.b'")
        con.commit()
        con.close()
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("books.csv: en.b: notes_of is '', the edition table has 'en.a'", out)
        t14.write_csv(self.root / "books.csv", t14.BOOKS_FIELDS, [
            {"edition_id": "en.a", "format": "plain", "notes_of": ""},
            {"edition_id": "en.b", "format": "plain", "notes_of": "en.a"}])
        self.assertEqual(quiet(t14.run, self.db, self.root, self.reports)[0], 0)
        t14.write_csv(self.root / "books.csv", t14.BOOKS_FIELDS, [
            {"edition_id": "en.a", "format": "plain", "notes_of": "en.zz"},
            {"edition_id": "en.b", "format": "plain", "notes_of": "en.a"}])
        self.assertIn("notes_of 'en.zz' is no other edition", "".join(t14.read_text(self.root).errors))

    def test_a_grammar_stretch_is_listed_with_no_arabic_word(self):
        self.init()
        self.edit("en.a", 1, "One[^1] line.", '<w n="1">One</w>[^1] <grammar>line</grammar>.')
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        con = sqlite3.connect(self.db)
        try:
            self.assertEqual(con.execute("SELECT kind, first_word_id, start, \"end\" FROM word_match").fetchall(),
                             [("match", 1, 0, 3), ("grammar", None, 8, 12)])
        finally:
            con.close()

    def test_word_matches(self):
        self.init()
        self.add_row("people.csv", t14.PEOPLE_FIELDS, {"person_id": "tester", "name": "A Tester"})
        self.add_row("verified.csv", t14.VERIFIED_FIELDS, {
            "edition_id": "en.a", "at": "1:1", "note": "", "print": "P", "verifier": "tester",
            "verified_at": "2026-12-19T10:00:00Z", "seal": t14.sha256("One[^1] line.\n\n[^1]: A note.")})
        self.edit("en.a", 1, "One[^1] line.", '<w n="1">One</w>[^1] <w n="2">line</w>.')
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)        # the same words as the import, still verified
        self.assertIn("ayahs matched completely: 1", out)
        con = sqlite3.connect(self.db)
        try:
            self.assertEqual(con.execute("SELECT * FROM word_match").fetchall(), [
                ("en.a", 1, 1, 1, "match", 1, 1, 0, 3), ("en.a", 1, 1, 2, "match", 2, 2, 8, 12)])
            self.assertEqual(con.execute("SELECT text FROM quran_translation_text WHERE edition_id = 'en.a' AND "
                                         "surah_no = 1 AND ayah_no = 1").fetchone(),
                             ('<w n="1">One</w>[^1] <w n="2">line</w>.',))   # the record keeps its tags
        finally:
            con.close()
        self.edit("en.a", 1, '<w n="2">line</w>', '<w n="3">line</w>')
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("en.a 1:1: n=3-3: 1:1 has 2 words", out)
        self.edit("en.a", 1, '<w n="3">line</w>', '<b>line</b>')
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("1:1: a '<' that starts no known tag", out)
        self.edit("en.a", 1, '<b>line</b>', "line")
        self.edit("en.a", 1, "[^1]: A note.", '[^1]: A <w n="1">note</w>.')
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("1:1 note 1: notes carry no tags", out)

    def test_italics_come_from_the_import_and_are_compared_with_it(self):
        con = sqlite3.connect(self.db)
        con.execute("UPDATE quran_translation_text SET text = 'One[^1] <i>long line</i>.' "
                    "WHERE edition_id = 'en.a' AND surah_no = 1 AND ayah_no = 1")
        con.commit()
        con.close()
        self.init()
        self.assertEqual(quiet(t14.run, self.db, self.root, self.reports)[0], 0)
        self.assertIn("One[^1] <i>long line</i>.", [r[3] for r in self.rows()[0]])
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT count(*) FROM word_match").fetchone(), (0,))
        con.close()
        # matched words may cut an italic stretch, but not lose it
        self.edit("en.a", 1, "<i>long line</i>", '<w n="1"><i>long</i></w><i> </i><w n="2"><i>line</i></w>')
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 0, out)
        self.edit("en.a", 1, '<i>line</i>', "line")
        code, out = quiet(t14.run, self.db, self.root, self.reports)
        self.assertEqual(code, 1)
        self.assertIn("en.a 1:1: differs from the import", out)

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


class OwnEditions(Run):
    """The user's own translations: no import, Quran and hadith, with their states."""

    def own_files(self, quran=((1, 2),), hadith=(1, 12), status=(("1:2", "draft"), ("bukhari:12", "complete"))):
        t14.write_csv(self.root / "own.csv", t14.OWN_FIELDS,
                      [{"edition_id": "en.own", "language": "en", "direction": "ltr", "name": "My translation"}])
        (self.root / "quran" / "en.own").mkdir(parents=True, exist_ok=True)
        for s, a in quran:
            (self.root / "quran" / "en.own" / f"{s:03d}.md").write_bytes(
                t14.write_surah([t14.Ayah(s, a, "Mine[^1].", [("1", "My note.")])]).encode())
        (self.root / "hadith" / "en.own").mkdir(parents=True, exist_ok=True)
        (self.root / "hadith" / "en.own" / "bukhari.md").write_bytes(t14.write_collection(
            [t14.Ayah(0, hadith[0], "Hadith one[^1].", [("1", "Its note.")]), t14.Ayah(0, hadith[1], "Twelve.")]).encode())
        t14.write_csv(self.root / "status.csv", t14.STATUS_FIELDS,
                      [{"edition_id": "en.own", "at": at, "note": "", "status": st, "date": "2026-12-18"}
                       for at, st in status])

    def hadith_tables(self):
        con = sqlite3.connect(self.db)
        con.executescript("""
            CREATE TABLE hadith (key TEXT PRIMARY KEY);
            CREATE TABLE hadith_translation (id TEXT PRIMARY KEY, collection TEXT, language TEXT, translator TEXT,
                license TEXT, license_status TEXT, source_url TEXT, attribution TEXT);
            CREATE TABLE hadith_translation_text (translation_id TEXT, hadith_key TEXT, seq INTEGER,
                sunnah_number TEXT, text TEXT);
            INSERT INTO hadith VALUES ('bukhari:1'), ('bukhari:12');
            INSERT INTO hadith_translation VALUES ('en.x.bukhari', 'bukhari', 'en', 'X', 'l', 'recorded', '', 'X');
            INSERT INTO hadith_translation_text VALUES ('en.x.bukhari', 'bukhari:1', 1, '1', 'Theirs.');
        """)
        con.commit()
        con.close()

    def test_own_editions_go_into_the_database(self):
        self.init()
        self.hadith_tables()
        self.own_files()
        for _ in range(2):                     # the second run finds the own edition in the database: not an import
            code, out = quiet(t14.run, self.db, self.root, self.reports)
            self.assertEqual(code, 0, out)
            self.assertIn("your own translations and notes: 5", out)
        con = sqlite3.connect(self.db)
        try:
            q = lambda sql: con.execute(sql).fetchall()
            self.assertEqual(q("SELECT kind FROM edition WHERE edition_id = 'en.own'"), [("translation",)])
            self.assertEqual(q("SELECT text FROM quran_translation_text WHERE edition_id = 'en.own'"), [("Mine[^1].",)])
            self.assertEqual(q("SELECT note_no, text FROM quran_commentary WHERE edition_id = 'en.own'"), [("1", "My note.")])
            self.assertEqual(q("SELECT id, collection, translator FROM hadith_translation ORDER BY id"),
                             [("en.own.bukhari", "bukhari", "My translation"), ("en.x.bukhari", "bukhari", "X")])
            self.assertEqual(q("SELECT hadith_key, text FROM hadith_translation_text WHERE translation_id = "
                               "'en.own.bukhari' ORDER BY hadith_key"),
                             [("bukhari:1", "Hadith one[^1]."), ("bukhari:12", "Twelve.")])
            self.assertEqual(q("SELECT * FROM hadith_translation_note"), [("en.own.bukhari", "bukhari:1", "1", 1, "Its note.")])
            self.assertEqual(q("SELECT at, status FROM text_status ORDER BY at"), [("1:2", "draft"), ("bukhari:12", "complete")])
        finally:
            con.close()

    def test_a_place_that_does_not_exist_stops(self):
        self.init()
        self.hadith_tables()
        for quran, hadith in ((((9, 9),), (1, 12)), (((1, 2),), (1, 99))):
            with self.subTest(quran=quran, hadith=hadith):
                for f in (self.root / "quran" / "en.own").glob("*.md") if (self.root / "quran" / "en.own").exists() else []:
                    f.unlink()
                self.own_files(quran=quran, hadith=hadith, status=())
                code, out = quiet(t14.run, self.db, self.root, self.reports)
                self.assertEqual(code, 1)
                self.assertIn("there is no such", out)

    def test_a_state_needs_its_passage(self):
        self.init()
        self.own_files(status=(("1:3", "draft"),))
        self.assertIn("status.csv line 2: not a passage of an own edition", t14.read_text(self.root).errors)
        self.own_files(status=(("1:2", "finished"),))
        self.assertTrue(any("status must be one of" in e for e in t14.read_text(self.root).errors))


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
