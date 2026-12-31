"""Tests for apply_edits.py: edits from the phone into a made-up data/text/ (no real text).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

import contextlib
import io
import json
import re
import sqlite3
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t14 = common.load_script("14_text.py")
ae = common.load_script("apply_edits.py")

# The phone's edits.sqlite, built from the app's own migrations, so that the two cannot drift apart.
STORE_DART = PIPELINE.parents[1] / "code" / "app" / "lib" / "src" / "edits" / "store.dart"


def app_migrations() -> list[list[str]]:
    src = STORE_DART.read_text(encoding="utf-8")
    body = src[src.index("const List<List<String>> editMigrations = ["):]
    body = body[:body.index("\n];")]
    out = []
    for block in re.split(r"\n  \[", body)[1:]:
        out.append([a or b for a, b in re.findall(r"'''(.*?)'''|'([^'\n]*)'", block, re.S)])
    return out


MIGRATIONS = app_migrations()
TESTER = ("tester", "A Tester")   # the phone's verifier in these tests


def noted(*notes) -> str:
    """The notes column of a verified verse, as the app writes it."""
    return json.dumps([dict(zip(("edition", "at", "note", "text"), n)) for n in notes])


NOTE_1 = ("en.a", "1:1", "1", "A note.\nMore.")


def edits_schema(version: int) -> str:
    """The phone's file at [version], from the app's first [version] migrations."""
    return ";\n".join(sql for m in MIGRATIONS[:version] for sql in m) + f";\nPRAGMA user_version = {version};"

IMPORT = {("en.a", 1, 1, ""): "One[^1] line.", ("en.a", 1, 1, "1"): "A note.\nMore.",
          ("en.a", 1, 2, ""): "Two.", ("en.a", 2, 1, ""): "Three.", ("en.b", 1, 1, ""): "Uno."}


def quiet(fn, *args, **kw):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = fn(*args, **kw)
    return code, out.getvalue()


class Apply(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.root = d / "text"
        self.root.mkdir()
        t14.write_text(self.root, IMPORT, ["en.a", "en.b"])
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def edits(self, rows, name="edits.sqlite", prints=None, version=len(MIGRATIONS), names=(TESTER,)):
        path = Path(self.tmp.name) / name
        con = sqlite3.connect(path)
        con.executescript(edits_schema(version))
        con.executemany("INSERT INTO meta VALUES (?,?)", [(f"print:{e}", p) for e, p in (prints or {}).items()])
        con.executemany("INSERT INTO meta VALUES (?,?)", [(f"person:{i}", n) for i, n in names])
        for r in rows:
            self.n += 1
            row = {"id": f"id{self.n}", "kind": "quran_translation", "part": "", "base_text": None, "text": None,
                   "verified": 0, "print": "", "created_at": "2026-12-17T10:00:00Z",
                   "updated_at": f"2026-12-17T10:{self.n:02d}:00Z", "deleted": 0, "device_id": "d", **r}
            if version >= 2:
                row.setdefault("verifier", TESTER[0] if row["verified"] else None)
            if version >= 3:
                row.setdefault("notes", noted() if row["verified"] else None)
            cols = ",".join(row)
            con.execute(f"INSERT INTO edit ({cols}) VALUES ({','.join('?' * len(row))})", list(row.values()))
        con.commit()
        con.close()
        return path

    def run_on(self, *paths, dry_run=False):
        return quiet(ae.run, list(paths), self.root, dry_run)

    def text(self):
        t = t14.read_text(self.root)
        self.assertEqual(t.errors, [])
        return t

    def test_a_correction_and_a_verification(self):
        f = self.edits([
            {"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "text": "Two!", "verified": 1},
            {"edition_id": "en.a", "place": "1:1", "base_text": "One[^1] line.", "verified": 1,
             "print": "Another print, 2001", "notes": noted(NOTE_1)}], prints={"en.a": "A publisher, 1990"})
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        t = self.text()
        self.assertEqual(t.passages[("en.a", 1, 2, "")], "Two!")
        self.assertEqual(t.passages[("en.a", 1, 1, "1")], "A note.\nMore.")
        c = t.corrections[("en.a", 1, 2, "")]
        self.assertEqual((c["kind"], c["import_sha256"], c["date"]), ("corrected", t14.sha256("Two."), "2026-12-17"))
        self.assertEqual(len(t.corrections), 1)
        self.assertEqual(t.verified[("en.a", 1, 2, "")][0]["print"], "A publisher, 1990")
        self.assertEqual(t.verified[("en.a", 1, 1, "")][0]["print"], "Another print, 2001")
        self.assertEqual(t.verified[("en.a", 1, 1, "")][0]["seal"], t14.sha256("One[^1] line.\n\n[^1]: A note.\nMore."))
        v = t.verified[("en.a", 1, 2, "")][0]
        self.assertEqual((v["verifier"], v["verified_at"]), ("tester", "2026-12-17T10:01:00Z"))
        self.assertEqual(t.people, {"tester": "A Tester"})
        self.assertNotIn("Two", out)
        # The same file pulled twice changes nothing.
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)
        self.assertIn("already in the text: 1", out)

    def own(self):
        t14.write_csv(self.root / "own.csv", t14.OWN_FIELDS,
                      [{"edition_id": "en.own", "language": "en", "direction": "ltr", "name": "My translation"}])

    def test_own_translations_with_notes_and_states(self):
        self.own()
        f = self.edits([
            {"edition_id": "en.own", "place": "1:2", "text": "Mine[^1] and[^2].", "status": "draft"},
            {"kind": "quran_note", "edition_id": "en.own", "place": "1:2", "part": "1", "text": "First."},
            {"kind": "quran_note", "edition_id": "en.own", "place": "1:2", "part": "2", "text": "Second."},
            {"kind": "hadith_translation", "edition_id": "en.own", "place": "bukhari:7", "text": "Seven[^1].",
             "status": "needs_look"},
            {"kind": "hadith_note", "edition_id": "en.own", "place": "bukhari:7", "part": "1", "text": "Its note."}])
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        t = self.text()
        self.assertEqual(t.passages[("en.own", 1, 2, "")], "Mine[^1] and[^2].")
        self.assertEqual(t.passages[("en.own", 1, 2, "2")], "Second.")
        self.assertEqual(t.hadith, {("en.own", "bukhari:7", ""): "Seven[^1].", ("en.own", "bukhari:7", "1"): "Its note."})
        self.assertEqual({k: r["status"] for k, r in t.status.items()},
                         {("en.own", "1:2", ""): "draft", ("en.own", "bukhari:7", ""): "needs_look"})
        self.assertEqual(t.corrections, {})     # not corrections of an import
        self.assertNotIn("Mine", out)
        # Later: the second marker deleted, so its note goes; the translation is complete.
        f2 = self.edits([
            {"edition_id": "en.own", "place": "1:2", "base_text": "Mine[^1] and[^2].", "text": "Mine[^1].",
             "status": "complete"},
            {"kind": "quran_note", "edition_id": "en.own", "place": "1:2", "part": "2", "base_text": "Second.",
             "text": ""}], name="later.sqlite")
        code, out = self.run_on(f2)
        self.assertEqual(code, 0, out)
        t = self.text()
        self.assertNotIn(("en.own", 1, 2, "2"), t.passages)
        self.assertEqual(t.status[("en.own", "1:2", "")]["status"], "complete")
        self.assertEqual(t14.compare(t, IMPORT, {"en.a", "en.b"}).errors, [])

    def test_own_text_is_not_verified_and_hadith_only_for_own_editions(self):
        self.own()
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        f = self.edits([
            {"edition_id": "en.own", "place": "1:2", "text": "Mine.", "verified": 1},
            {"kind": "hadith_translation", "edition_id": "en.a", "place": "bukhari:7", "text": "Not mine."},
            {"kind": "hadith_translation", "edition_id": "en.own", "place": "1:2", "text": "Not a hadith key."}])
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        self.assertIn("3 held", out)
        after = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file() and p.name != "status.csv"}
        self.assertEqual(after, before)

    def test_14_accepts_the_result(self):
        f = self.edits([{"edition_id": "en.a", "place": "2:1", "base_text": "Three.", "text": "Three!"}])
        self.assertEqual(self.run_on(f)[0], 0)
        check = t14.compare(self.text(), IMPORT, {"en.a", "en.b"})
        self.assertEqual(check.errors, [])
        self.assertEqual(check.counts["corrected by the user"], 1)

    def test_an_edit_on_text_that_changed_since_is_held(self):
        f = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two?", "text": "Two!"},
                        {"edition_id": "en.b", "place": "1:1", "base_text": "Uno?", "verified": 1}])
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        self.assertIn("held: en.a 1:2: the text is no longer", out)
        self.assertIn("held: en.b 1:1: verified a text that is no longer", out)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)

    def test_an_edit_begun_before_the_roman_numerals_gets_them_too(self):
        listed = {("1:1", "1"): {"2:4": "ii. 4"}}
        with unittest.mock.patch.object(ae.roman_refs, "EDITION", "en.a"), \
                unittest.mock.patch.object(ae.roman_refs, "read", lambda: listed):
            root = self.root / "quran" / "en.a" / "001.md"
            root.write_bytes(root.read_bytes().replace(b"A note.", b"A note, ii. 4."))
            path = self.edits([dict(kind="quran_note", edition_id="en.a", place="1:1", part="1",
                                    base_text="A note, 2:4.\nMore.", text="A *note*, 2:4.\nMore.")])
            code, out = self.run_on(path)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.text().passages[("en.a", 1, 1, "1")], "A *note*, ii. 4.\nMore.")

    def test_an_edit_begun_before_the_curly_quote_marks_gets_them_too(self):
        with unittest.mock.patch.object(ae.print_quotes, "EDITION", "en.a"):
            root = self.root / "quran" / "en.a" / "001.md"
            root.write_bytes(root.read_bytes().replace(b"Two.", "\u201cTwo.\u201d".encode()))
            code, out = self.run_on(self.edits([dict(edition_id="en.a", place="1:2", base_text='"Two."',
                                                     text='"Two: \'Three.\'"', verified=1)]))
        self.assertEqual(code, 0, out)
        self.assertEqual(self.text().passages[("en.a", 1, 2, "")], "\u201cTwo: \u2018Three.\u2019\u201d")
        self.assertIn(("en.a", 1, 2, ""), self.text().verified)

    def test_a_correction_ends_earlier_verifications(self):
        self.assertEqual(self.run_on(self.edits(
            [{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "verified": 1}], "e1.sqlite"))[0], 0)
        self.assertIn(("en.a", 1, 2, ""), self.text().verified)
        code, out = self.run_on(self.edits(
            [{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "text": "Two!"}], "e2.sqlite"))
        self.assertEqual(code, 0, out)
        self.assertNotIn(("en.a", 1, 2, ""), self.text().verified)
        self.assertIn("earlier verifications ended: 1", out)

    def test_a_second_correction_keeps_the_import_hash(self):
        self.run_on(self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "text": "Two!"}], "e1"))
        self.run_on(self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two!", "text": "Two!!"}], "e2"))
        t = self.text()
        self.assertEqual(t.passages[("en.a", 1, 2, "")], "Two!!")
        self.assertEqual(t.corrections[("en.a", 1, 2, "")]["import_sha256"], t14.sha256("Two."))

    def test_a_note_and_a_translation_added(self):
        f = self.edits([{"edition_id": "en.b", "place": "2:1", "base_text": None, "text": "Tres."},
                        {"kind": "quran_note", "edition_id": "en.a", "place": "1:2", "part": "2", "text": "New."},
                        {"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "text": "Two.[^2]"}])
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        t = self.text()
        self.assertEqual((t.passages[("en.b", 2, 1, "")], t.passages[("en.a", 1, 2, "2")]), ("Tres.", "New."))
        self.assertEqual(t.corrections[("en.b", 2, 1, "")]["kind"], "added")
        self.assertEqual(t14.compare(t, IMPORT, {"en.a", "en.b"}).errors, [])

    def test_a_new_note_stands_by_its_number_and_is_verified_with_its_verse(self):
        self.run_on(self.edits([
            {"edition_id": "en.a", "place": "1:1", "base_text": "One[^1] line.", "text": "One[^1] line.[^2]"},
            {"kind": "quran_note", "edition_id": "en.a", "place": "1:1", "part": "2", "text": "Second."}]))
        new = "One[^1] li[^1-A]ne.[^2]"
        f = self.edits([
            {"kind": "quran_note", "edition_id": "en.a", "place": "1:1", "part": "1-A", "text": "Between.\nMore."},
            {"edition_id": "en.a", "place": "1:1", "base_text": "One[^1] line.[^2]", "text": new, "verified": 1,
             "notes": noted(NOTE_1, ("en.a", "1:1", "1-A", "Between.\nMore."), ("en.a", "1:1", "2", "Second."))}], "e2")
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        self.assertNotIn("held", out)
        t = self.text()
        self.assertEqual([k[3] for k in t.passages if k[:3] == ("en.a", 1, 1)], ["", "1", "1-A", "2"])
        self.assertEqual(t.corrections[("en.a", 1, 1, "1-A")]["kind"], "added")
        self.assertEqual(len(t.verified), 1)

    def test_a_new_note_that_no_marker_opens_is_held(self):
        f = self.edits([{"kind": "quran_note", "edition_id": "en.a", "place": "1:2", "part": "2", "text": "New."}])
        _, out = self.run_on(f)
        self.assertIn("no verse of its surah has its marker", out)
        self.assertNotIn(("en.a", 1, 2, "2"), self.text().passages)

    def test_the_latest_row_wins_across_files(self):
        a = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "text": "Two!"}], "a")
        b = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "text": "Two?"}], "b")
        self.assertEqual(self.run_on(b, a)[0], 0)
        self.assertEqual(self.text().passages[("en.a", 1, 2, "")], "Two?")

    def test_deleted_drafts_and_unknown_kinds_are_not_applied(self):
        f = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "text": "Two!", "deleted": 1},
                        {"edition_id": "en.a", "place": "2:1", "base_text": "Three.", "draft": "Thr"},
                        {"kind": "hadith_translation", "edition_id": "en.a", "place": "1:2", "text": "x"},
                        {"edition_id": "en.zz", "place": "1:1", "text": "x"}])
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        self.assertIn("kind hadith_translation is not applied yet", out)
        self.assertIn("en.zz 1:1: not a passage", out)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)

    def test_text_a_file_cannot_hold_is_held(self):
        for i, bad in enumerate(("Two. ", "Two.\n\n\nThree.", "Two.\n\\\nThree.", "Two.\n## 1:3", "Two.\n[^5]: x", "")):
            with self.subTest(bad=bad):
                f = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "text": bad}], f"bad{i}")
                code, out = self.run_on(f)
                self.assertEqual(code, 0, out)
                self.assertIn("held: en.a 1:2", out)
                self.assertEqual(self.text().passages[("en.a", 1, 2, "")], "Two.")

    def test_dry_run_writes_nothing(self):
        f = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "text": "Two!"}])
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        code, out = self.run_on(f, dry_run=True)
        self.assertEqual(code, 0, out)
        self.assertIn("en.a: corrected: 1", out)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)

    def test_the_app_and_this_script_read_the_same_file(self):
        self.assertEqual(len(MIGRATIONS), max(ae.SCHEMA_VERSIONS))
        con = sqlite3.connect(self.edits([]))
        try:
            self.assertEqual({r[1] for r in con.execute("PRAGMA table_info(edit)")}, ae.EDIT_COLUMNS | {"verifier", "notes"})
        finally:
            con.close()

    def test_a_file_of_another_schema_stops(self):
        f = self.edits([], version=len(MIGRATIONS) + 1)
        code, out = self.run_on(f)
        self.assertEqual(code, 1)
        self.assertIn(f"schema version {len(MIGRATIONS) + 1}", out)

    def test_word_matches_are_no_correction_and_keep_the_verification(self):
        v = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "verified": 1, "print": "P"}],
                       "v.sqlite")
        self.assertEqual(self.run_on(v)[0], 0)
        m = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.",
                         "text": '<w n="1">Two</w>.'}], "m.sqlite")
        code, out = self.run_on(m)
        self.assertEqual(code, 0, out)
        self.assertIn("en.a: word matches: 1", out)
        t = self.text()
        self.assertEqual(t.passages[("en.a", 1, 2, "")], '<w n="1">Two</w>.')
        self.assertEqual(t.corrections, {})
        self.assertEqual(len(t.verified[("en.a", 1, 2, "")]), 1)   # the words did not change
        # A correction of a matched text is a correction: listed, and it ends the verification.
        c = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": '<w n="1">Two</w>.',
                         "text": '<w n="1">Two</w>!'}], "c.sqlite")
        code, out = self.run_on(c)
        self.assertEqual(code, 0, out)
        t = self.text()
        self.assertEqual(t.corrections[("en.a", 1, 2, "")]["import_sha256"], t14.sha256("Two."))
        self.assertNotIn(("en.a", 1, 2, ""), t.verified)

    def test_a_verification_needs_who_verified(self):
        old = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "verified": 1}],
                         "v1.sqlite", version=1)
        code, out = self.run_on(old)                 # a file from before the app recorded the verifier
        self.assertEqual(code, 0, out)
        self.assertIn("held: en.a 1:2: verified before the app recorded who verified", out)
        nameless = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "verified": 1}],
                              "v2.sqlite", names=())
        code, out = self.run_on(nameless)
        self.assertIn("held: en.a 1:2: verifier 'tester' has no name", out)
        self.assertEqual(self.text().verified, {})

    def test_two_people_verify_the_same_passage(self):
        a = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "verified": 1, "print": "P"}],
                       "a.sqlite")
        b = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "verified": 1, "print": "P",
                         "verifier": "other"}], "b.sqlite", names=(("other", "Another Person"),))
        self.assertEqual(self.run_on(a)[0], 0)
        self.assertEqual(self.run_on(b)[0], 0)
        t = self.text()
        self.assertEqual(sorted(r["verifier"] for r in t.verified[("en.a", 1, 2, "")]), ["other", "tester"])
        self.assertEqual(t.people, {"other": "Another Person", "tester": "A Tester"})

    def verse(self, **kw):
        return {"edition_id": "en.a", "place": "1:1", "base_text": "One[^1] line.", "verified": 1, "print": "P",
                "notes": noted(NOTE_1), **kw}

    def test_a_verse_is_verified_with_the_notes_that_were_read(self):
        other = noted(("en.a", "1:1", "1", "A note?"))
        for name, row, why in [
            ("other", self.verse(notes=other), "its notes are no longer the ones verified"),
            ("fewer", self.verse(notes=noted()), "its notes are no longer the ones verified"),
            ("unsaid", self.verse(notes=None), "verified before the mark covered the notes too"),
            ("alone", {"kind": "quran_note", "edition_id": "en.a", "place": "1:1", "part": "1",
                       "base_text": NOTE_1[3], "verified": 1}, "a note is verified with its verse"),
        ]:
            with self.subTest(name):
                code, out = self.run_on(self.edits([row], f"{name}.sqlite"))
                self.assertEqual(code, 0, out)
                self.assertIn(f"held: en.a 1:1{' note 1' if name == 'alone' else ''}: {why}", out)
                self.assertEqual(self.text().verified, {})
        # A verse without notes was wholly verified before, too: a file of schema 2 is taken.
        old = self.edits([{"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "verified": 1}], "v2.sqlite", version=2)
        self.assertEqual(self.run_on(old)[0], 0)
        self.assertEqual(list(self.text().verified), [("en.a", 1, 2, "")])

    def test_a_note_corrected_and_then_its_verse_verified(self):
        fixed = {"kind": "quran_note", "edition_id": "en.a", "place": "1:1", "part": "1", "base_text": NOTE_1[3],
                 "text": "A note!"}
        code, out = self.run_on(self.edits([fixed, self.verse(notes=noted((*NOTE_1[:3], "A note!")))]))
        self.assertEqual(code, 0, out)
        t = self.text()
        self.assertEqual(t.passages[("en.a", 1, 1, "1")], "A note!")
        self.assertEqual(len(t.verified[("en.a", 1, 1, "")]), 1)

    def test_a_corrected_note_ends_the_verification_of_every_verse_that_opens_it(self):
        t14.write_csv(self.root / "books.csv", t14.BOOKS_FIELDS, [
            {"edition_id": "en.a", "format": "plain", "notes_of": ""},
            {"edition_id": "en.b", "format": "plain", "notes_of": "en.a"}])
        self.assertEqual(self.run_on(self.edits([
            {"edition_id": "en.b", "place": "1:1", "base_text": "Uno.", "text": "Uno[^1]."}], "marker"))[0], 0)
        code, out = self.run_on(self.edits([
            self.verse(), self.verse(edition_id="en.b", base_text="Uno[^1]."),
            {"edition_id": "en.a", "place": "1:2", "base_text": "Two.", "verified": 1, "print": "P"}], "verified"))
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.text().verified), 3)
        code, out = self.run_on(self.edits([
            {"kind": "quran_note", "edition_id": "en.a", "place": "1:1", "part": "1", "base_text": NOTE_1[3],
             "text": "A note!"}], "corrected"))
        self.assertEqual(code, 0, out)
        self.assertIn("en.a: earlier verifications ended: 2", out)
        self.assertEqual(list(self.text().verified), [("en.a", 1, 2, "")])

    def tafsir(self):
        folder = self.root / "tafsir" / "work-a"
        folder.mkdir(parents=True)
        (self.root / "tafsir" / "editions.csv").write_text("edition_id,work\nwork-a,a\n", encoding="utf-8")
        (folder / "001.md").write_bytes(b'## 1:intro\n\nOpening.\n\n## 1:1-2\n\n<page n="4"/><p>First.</p>\n<p>Second.</p>\n')
        return {"kind": "tafsir", "edition_id": "work-a", "place": "1:1-2",
                "base_text": '<page n="4"/><p>First.</p>\n<p>Second.</p>', "verified": 1, "print": "P"}

    def test_a_commentarys_passage_is_verified(self):
        row = self.tafsir()
        f = self.edits([row, self.verse()])
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        self.assertIn("work-a: verified: 1", out)
        rows, _ = t14.read_csv(self.root / "verified.csv", t14.VERIFIED_FIELDS)
        self.assertEqual([(r["edition_id"], r["at"], r["note"], r["print"], r["verifier"]) for r in rows],
                         [("work-a", "1:1-2", "", "P", "tester"), ("en.a", "1:1", "", "P", "tester")])
        self.assertEqual(rows[0]["seal"], t14.sha256(row["base_text"]))
        self.assertEqual(len(self.text().verified), 1)       # 14 leaves the tafsir's row to t02
        code, out = self.run_on(f)                           # the same file again
        self.assertIn("work-a: verification already recorded: 1", out)
        self.assertEqual(t14.read_csv(self.root / "verified.csv", t14.VERIFIED_FIELDS)[0], rows)
        # A correction elsewhere keeps it.
        self.run_on(self.edits([{"edition_id": "en.a", "place": "1:1", "base_text": "One[^1] line.",
                                 "text": "One[^1] line!"}], "later"))
        self.assertEqual(t14.read_csv(self.root / "verified.csv", t14.VERIFIED_FIELDS)[0], rows[:1])

    def test_a_commentarys_mark_that_does_not_fit_is_held(self):
        row = self.tafsir()
        f = self.edits([{**row, "base_text": "Another text."}, {**row, "place": "1:3"},
                        {**row, "place": "1:intro", "base_text": "Opening.", "text": "Opening!"},
                        {**row, "edition_id": "work-b"}])
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        for why in ("work-a 1:1-2: verified a text that is no longer", "work-a 1:3: not a passage of data/text/tafsir/",
                    "work-a 1:intro: a commentary can be verified, but not corrected", "work-b 1:1-2: not a passage"):
            self.assertIn(f"held: {why}", out)
        self.assertEqual(t14.read_csv(self.root / "verified.csv", t14.VERIFIED_FIELDS)[0], [])

    def pages(self):
        (self.root / "quran-pages").mkdir()
        (self.root / "quran-pages" / "en.a.csv").write_text("at,page\n1:1,4\n1:2,6\n2:1,6\n", encoding="utf-8", newline="")
        return lambda at, old, new, **k: {"kind": "page", "edition_id": "en.a", "place": at, "base_text": old, "text": new, **k}

    def test_a_page_is_corrected_and_the_verification_stays(self):
        page = self.pages()
        self.run_on(self.edits([self.verse()], "before"))
        f = self.edits([page("1:2", "6", "5"), page("1:1", "4", "5")])
        code, out = self.run_on(f, dry_run=True)
        self.assertIn("en.a: page corrected: 2", out)
        self.assertEqual(self.verse_pages(), {(1, 1): "4", (1, 2): "6", (2, 1): "6"})
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        t = self.text()
        self.assertEqual(self.verse_pages(), {(1, 1): "5", (1, 2): "5", (2, 1): "6"})
        self.assertEqual((len(t.verified), len(t.corrections)), (1, 0))
        self.assertIn("en.a: page already in the text: 2", self.run_on(f)[1])

    def verse_pages(self) -> dict:
        return {k: str(p) for k, p in self.text().pages["en.a"].items()}

    def test_a_verse_that_goes_on_to_a_later_page(self):
        page = self.pages()
        f = self.edits([page("1:1", "4", "4-5"), page("1:2", "6", "5-6")], "a")
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        self.assertIn("en.a: page corrected: 2", out)
        self.assertEqual(self.verse_pages(), {(1, 1): "4-5", (1, 2): "5-6", (2, 1): "6"})
        self.assertIn("en.a: page already in the text: 2", self.run_on(f)[1])
        # it ends after the next one starts, or starts before the last one ends; a volume, and pages the wrong way round
        code, out = self.run_on(self.edits([page("1:1", "4-5", "4-6"), page("2:1", "6", "5-6")], "b"))
        for at in ("1:1", "2:1"):
            self.assertIn(f"held: en.a {at}: the page is out of order", out)
        out = self.run_on(self.edits([page("1:1", "4-5", "1:4"), page("2:1", "6", "7-6")], "c"))[1]
        for at in ("1:1", "2:1"):
            self.assertIn(f"held: en.a {at}: not a page of a passage", out)
        # the app of before 2026-12-31 said only where it starts: where it ends stays
        self.run_on(self.edits([page("1:1", "4", "3")], "d"))
        self.assertEqual(self.verse_pages(), {(1, 1): "3-5", (1, 2): "5-6", (2, 1): "6"})

    def test_a_paragraph_inside_a_verse(self):
        old = "One[^1] line."
        new = "One[^1]\nline.\n\nA second\nparagraph."
        edit = {"kind": "quran_translation", "edition_id": "en.a", "place": "1:1", "base_text": old}
        code, out = self.run_on(self.edits([{**edit, "text": new}], "good"))
        self.assertEqual(code, 0, out)
        self.assertEqual(self.text().passages[("en.a", 1, 1, "")], new)
        # in a note one line break is a paragraph already
        note = {"kind": "quran_note", "edition_id": "en.a", "place": "1:1", "part": "1"}
        note["base_text"] = self.text().passages[("en.a", 1, 1, "1")]
        self.assertIn("held: en.a 1:1 note 1: the new text has spaces", self.run_on(self.edits([{**note, "text": "A.\n\nB."}], "note"))[1])

    def note_pages(self) -> dict:
        notes = t14.translation_pages.read_notes(self.root / "quran-note-pages" / "en.a.csv")[0]
        return {k: str(p) for k, p in notes.items()}

    def test_the_page_of_a_note(self):
        page = self.pages()
        note = {"kind": "quran_note", "edition_id": "en.a", "part": "1-A", "base_text": None, "text": "New."}
        marked = {"edition_id": "en.a", "place": "1:1", "base_text": "One[^1] line.", "text": "One[^1] line.[^1-A]"}
        # no edition has pages of its notes yet
        self.assertIn("held: en.a 1:1 note 1: not a page of a note", self.run_on(self.edits([page("1:1", "", "4", part="1")], "a"))[1])
        t14.translation_pages.write_new_notes(self.root, "en.a", {(1, 1, "1"): t14.translation_pages.Span(4, 4)})
        # a corrected one, and the first page of a note that the same file adds
        f = self.edits([page("1:1", "4", "5", part="1"), page("1:1", "", "6-7", part="1-A"), marked, {**note, "place": "1:1"}], "b")
        self.assertIn("en.a: page of a note corrected: 2", self.run_on(f, dry_run=True)[1])
        self.assertEqual(self.note_pages(), {(1, 1, "1"): "4"})
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.note_pages(), {(1, 1, "1"): "5", (1, 1, "1-A"): "6-7"})
        self.assertEqual(self.verse_pages()[(1, 1)], "4")       # the verse's own page is another
        self.assertIn("en.a: page already in the text: 2", self.run_on(f)[1])
        # what does not fit
        code, out = self.run_on(self.edits([page("1:1", "4", "3", part="1"), page("1:1", "6-7", "2", part="1-A"),
                                            page("1:2", "", "6", part="9")], "c"))
        for why in ("en.a 1:1 note 1: the page is no longer the one", "en.a 1:1 note 1-A: the page is out of order",
                    "en.a 1:2 note 9: not a page of a note"):
            self.assertIn(f"held: {why}", out)
        self.assertEqual(self.note_pages(), {(1, 1, "1"): "5", (1, 1, "1-A"): "6-7"})

    def test_a_page_that_does_not_fit_is_held(self):
        page = self.pages()
        code, out = self.run_on(self.edits([
            page("1:2", "7", "5"), page("2:1", "6", "5"), page("1:1", "4", "40"), page("1:3", "6", "5"),
            page("1:1", "4", "v", part="1"), page("1:1", "1", "2", edition_id="en.b")]))
        self.assertEqual(code, 0, out)
        for why in ("en.a 1:2: the page is no longer the one", "en.a 2:1: the page is out of order",
                    "en.a 1:1: the page is out of order", "en.a 1:3: not a page of a passage",
                    "en.a 1:1 note 1: not a page of a note", "en.b 1:1: not a page of a passage"):
            self.assertIn(f"held: {why}", out)
        self.assertEqual(self.verse_pages(), {(1, 1): "4", (1, 2): "6", (2, 1): "6"})

    def test_a_group_of_verses_is_corrected(self):
        (self.root / "quran-groups").mkdir()
        path = self.root / "quran-groups" / "en.a.csv"
        path.write_text("first,last\n1:1,1:2\n2:1,2:1\n", encoding="utf-8", newline="")

        def group(at, old, new, **k):
            return {"kind": "group", "edition_id": "en.a", "place": at, "base_text": old, "text": new, **k}
        f = self.edits([group("1:2", "joined", "first")])
        code, out = self.run_on(f, dry_run=True)
        self.assertIn("en.a: group boundary corrected: 1", out)
        self.assertEqual(self.text().groups["en.a"], [(1, 1, 2), (2, 1, 1)])
        self.assertEqual(self.run_on(f)[0], 0)
        self.assertEqual(self.text().groups["en.a"], [(1, 1, 1), (1, 2, 2), (2, 1, 1)])
        self.assertIn("en.a: group already in the text: 1", self.run_on(f)[1])
        code, out = self.run_on(self.edits([
            group("1:2", "joined", "joined"), group("2:1", "first", "joined"), group("1:9", "joined", "first"),
            group("1:1", "first", "2"), group("1:2", "joined", "first", edition_id="en.b")], "wrong"))
        for why in ("en.a 1:2: the group is no longer the one", "en.a 2:1: not a verse whose group",
                    "en.a 1:9: not a verse whose group", "en.a 1:1: not a verse whose group", "en.b 1:2: not a verse whose group"):
            self.assertIn(f"held: {why}", out)
        self.assertEqual(self.text().groups["en.a"], [(1, 1, 1), (1, 2, 2), (2, 1, 1)])

    def test_the_page_a_comment_starts_on_is_corrected_beside_its_text(self):
        self.tafsir()
        folder = self.root / "tafsir" / "work-a"
        before = (folder / "001.md").read_bytes()
        row = {"kind": "page", "edition_id": "work-a", "place": "1:1-2", "base_text": "4", "text": "3"}
        code, out = self.run_on(self.edits([row, {**row, "place": "1:intro", "base_text": None, "text": "2"}]))
        self.assertEqual(code, 0, out)
        self.assertIn("work-a: page corrected: 2", out)
        self.assertEqual((folder / "001.md").read_bytes(), before)
        self.assertEqual(ae.t02.read_starts(folder), {"1:intro": "2", "1:1-2": "3"})
        code, out = self.run_on(self.edits([{**row, "base_text": "3", "text": "3-4"}], "on"))
        self.assertEqual(ae.t02.read_starts(folder), {"1:intro": "2", "1:1-2": "3-4"})


if __name__ == "__main__":
    unittest.main()
