"""Tests for apply_edits.py: edits from the phone into a made-up data/text/ (no real text).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

import contextlib
import io
import re
import sqlite3
import sys
import tempfile
import unittest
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
            {"kind": "quran_note", "edition_id": "en.a", "place": "1:1", "part": "1", "base_text": "A note.\nMore.",
             "text": None, "verified": 1, "print": "Another print, 2001"}], prints={"en.a": "A publisher, 1990"})
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        t = self.text()
        self.assertEqual(t.passages[("en.a", 1, 2, "")], "Two!")
        self.assertEqual(t.passages[("en.a", 1, 1, "1")], "A note.\nMore.")
        c = t.corrections[("en.a", 1, 2, "")]
        self.assertEqual((c["kind"], c["import_sha256"], c["date"]), ("corrected", t14.sha256("Two."), "2026-12-17"))
        self.assertEqual(len(t.corrections), 1)
        self.assertEqual(t.verified[("en.a", 1, 2, "")][0]["print"], "A publisher, 1990")
        self.assertEqual(t.verified[("en.a", 1, 1, "1")][0]["print"], "Another print, 2001")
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
                        {"kind": "quran_note", "edition_id": "en.a", "place": "1:2", "part": "2", "text": "New."}])
        code, out = self.run_on(f)
        self.assertEqual(code, 0, out)
        t = self.text()
        self.assertEqual((t.passages[("en.b", 2, 1, "")], t.passages[("en.a", 1, 2, "2")]), ("Tres.", "New."))
        self.assertEqual(t.corrections[("en.b", 2, 1, "")]["kind"], "added")
        self.assertEqual(t14.compare(t, IMPORT, {"en.a", "en.b"}).errors, [])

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
        for i, bad in enumerate(("Two. ", "Two.\n\nThree.", "Two.\n## 1:3", "Two.\n[^5]: x", "")):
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
            self.assertEqual({r[1] for r in con.execute("PRAGMA table_info(edit)")}, ae.EDIT_COLUMNS | {"verifier"})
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


if __name__ == "__main__":
    unittest.main()
