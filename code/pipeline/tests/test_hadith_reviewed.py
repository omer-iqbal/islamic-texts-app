"""Tests for hadith_reviewed.py: the hadith's Arabic corrected and verified in the app, on the sample data."""

from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import app_bundle  # noqa: E402
import apply_edits as ae  # noqa: E402
import common  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_db as hdb  # noqa: E402
import hadith_reviewed as hv  # noqa: E402
import hadith_text as ht  # noqa: E402
import test_hadith_db as base  # noqa: E402

h01 = common.load_script("h01_hadith_import.py")
t14 = common.load_script("14_text.py")
BA, TA, JIM, FATHA = "\u0628", "\u062a", "\u062c", "\u064e"


class Positions(unittest.TestCase):
    def test_words_stand_for_the_copys_words(self):
        old = [BA, TA, JIM, BA + BA]
        self.assertEqual(hv.runs_of(old, [BA + FATHA, TA, JIM, BA + BA]), [(1, 4, 1)])           # a vowel
        self.assertEqual(hv.runs_of(old, [BA, TA, TA + TA, JIM, BA + BA]), [(1, 2, 1), (4, 5, 3)])   # a word added
        self.assertEqual(hv.runs_of(old, [BA, JIM, BA + BA]), [(1, 1, 1), (2, 3, 3)])              # one left out
        self.assertEqual(hv.runs_of(old, [BA, TA, JIM + JIM, BA + BA]), [(1, 4, 1)])               # another word
        self.assertEqual(hv.runs_of(old, [BA, TA, JIM, BA, BA]), [(1, 3, 1)])                      # one word in two

    def test_isnad_marks_are_carried(self):
        def word(text, part=None, chain=0, narrator=0):
            return SimpleNamespace(text=text, part=part, chain=chain, narrator=narrator)
        old = [word(BA, "isnad", 1, 1), word(TA, "isnad", 1, 1), word(JIM, "matn")]
        new = [word(BA + FATHA), word(BA + BA), word(TA + TA), word(JIM), word(BA)]
        rows = hv.carry(new, old, [(1, 1, 1), (3, 4, 2)])
        self.assertEqual([(w.part, w.chain, w.narrator) for w in new],
                         [("isnad", 1, 1), ("isnad", 1, 1), ("isnad", 1, 1), ("matn", 0, 0), ("matn", 0, 0)])
        self.assertEqual(rows, [(1, 1, 1), (3, 2, 0), (4, 3, 1)])

    def test_what_the_app_is_given_and_its_lines(self):
        text = hv.shown([("(", BA, ""), ("", TA, " -"), ("", JIM, ".")], {3})
        self.assertEqual(text, f"({BA} {TA} -\n{JIM}.")
        self.assertEqual(hv.starts_of(h01, text), [3])
        self.assertEqual(hv.starts_of(h01, f"{BA}\n-\n{TA}"), [2])
        self.assertEqual(hv.seal(text), hv.seal(text.replace("\n", "  ")))


class Reviewed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        assert h01.run(common.SAMPLES_DIR, cls.out / "c.sqlite", review_csv=cls.out / "review.csv",
                       report=cls.out / "r.md") == 0
        cls.sample = cls.out / "hadith-text"
        cls.coll = next(c for c in ht.PRINTS if ht.print_path(c, cls.sample).exists())
        cls.edition = ht.PRINTS[cls.coll]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(dir=self.out)) / "text"
        self.root.mkdir()
        t14.write_text(self.root, {("en.a", 1, 1, ""): "One."}, ["en.a"])
        self.hadith = self.root / "hadith"
        shutil.copytree(self.sample, self.hadith)
        self.before = hdb.rows(h01, self.hadith)
        texts = hdb.shown_texts(self.before)
        marked = {r[0] for r in self.before["hadith_word"] if r[7] == "isnad"}
        self.a, self.b = [k for k in texts if k.startswith(self.coll + ":") and k in marked
                          and len(texts[k].split()) > 8][:2]
        self.texts = texts

    def edit(self, key, text=None, kind=hv.KIND, base=None, verified=False, at="2026-12-28T10:00:00Z"):
        return ae.Edit(kind, self.edition, key, "", self.texts[key] if base is None else base, text, verified, "A print",
                       at, verifier="tester" if verified else "", verifier_name="A Tester")

    def apply(self, *edits, dry_run=False):
        res = ae.apply(list(edits), self.root, dry_run)
        self.assertEqual(res.errors, [])
        return res

    def files(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def corrected(self):
        """The text of [a] with a word added after its second word, and a new line before its fifth."""
        w = self.texts[self.a].split()
        return " ".join([*w[:2], BA + JIM + BA, *w[2:4]]) + "\n" + " ".join(w[4:])

    def test_corrected_and_verified(self):
        new = self.corrected()
        res = self.apply(self.edit(self.a, new, verified=True), self.edit(self.b, verified=True))
        self.assertEqual(res.held, [])
        got = hdb.rows(h01, self.hadith)
        self.assertEqual(hdb.shown_texts(got)[self.a], new)
        self.assertEqual({r[0] for r in got["hadith_text_verification"]}, {self.edition})
        self.assertEqual(sorted(r[1] for r in got["hadith_text_verification"]), sorted([self.a, self.b]))
        self.assertEqual(sorted(r[0] for r in got["hadith_reviewed"]), sorted([self.a, self.b]))
        words = {k: [r for r in rows["hadith_word"] if r[0] == self.a] for k, rows in
                 (("old", self.before), ("new", got))}
        self.assertEqual(len(words["new"]), len(words["old"]) + 1)
        self.assertEqual([r[7:9] for r in words["new"]][3:], [r[7:9] for r in words["old"]][2:], "the isnad marks")
        self.assertIn((self.a, 6, hv.WHY), got["hadith_paragraph"])
        others = lambda rows, t: [r for r in rows[t] if self.a not in r[:2] and self.b not in r[:2]]
        for t in hdb.TABLES:
            self.assertEqual(others(got, t), others(self.before, t), t)
        # only the corrected one is listed; the copy itself and what is written about it stay
        self.assertEqual([(r["edition_id"], r["at"], r["import_sha256"]) for r in hv.read_list(self.hadith)],
                         [(self.edition, self.a.split(":")[1], hv.seal(self.texts[self.a]))])
        for p in self.sample.rglob("*"):
            if p.is_file() and p.name != "corrections.csv":
                self.assertEqual((self.hadith / p.relative_to(self.sample)).read_bytes(), p.read_bytes(), p.name)
        self.assertEqual(t14.read_text(self.root).errors, [])
        # the same edits again change nothing
        files = self.files()
        self.assertEqual(self.apply(self.edit(self.a, new, verified=True), self.edit(self.b, verified=True)).held, [])
        self.assertEqual(self.files(), files)

    def test_a_later_correction_ends_the_verification_and_can_be_taken_back(self):
        self.apply(self.edit(self.a, verified=True))
        new = self.corrected()
        res = self.apply(self.edit(self.a, new))
        self.assertEqual(res.applied[(self.edition, "earlier verifications ended")], 1)
        self.assertEqual(hdb.rows(h01, self.hadith)["hadith_text_verification"], [])
        self.assertEqual(self.apply(self.edit(self.a, "x")).held[0][1], "the new text has no words, a <, spaces at its "
                         "ends or a blank line")
        self.assertIn("no longer", self.apply(self.edit(self.a, new + " " + BA)).held[0][1])
        self.apply(self.edit(self.a, self.texts[self.a], base=new))
        self.assertEqual(hv.files(hc.print_dir(self.coll, self.hadith)), [])
        self.assertEqual(hv.read_list(self.hadith), [])
        self.assertEqual(hdb.rows(h01, self.hadith), self.before)

    def test_a_dry_run_writes_nothing(self):
        files = self.files()
        self.assertEqual(self.apply(self.edit(self.a, self.corrected(), verified=True), dry_run=True).held, [])
        self.assertEqual(self.files(), files)

    def test_the_page(self):
        # the sample's Bukhari has no pages: Muslim's, on 1:11, 1:11, 1:11, 1:11, 1:12
        key, edition = "muslim:5", ht.PRINTS["muslim"]
        page = lambda rows: next(f"{r[5]}:{r[6]}" for r in rows["hadith"] if r[0] == key)
        self.assertEqual(page(self.before), "1:12")

        def edit(old, new):
            return ae.Edit(ae.PAGE_KIND, edition, key, "", old, new, False, "", "2026-12-28T10:00:00Z")
        self.assertEqual(self.apply(edit("1:12", "1:11")).held, [])
        got = hdb.rows(h01, self.hadith)
        self.assertEqual(page(got), "1:11")
        self.assertIn((key, "print_vol_page", "1:11", "where the hadith starts"), got["hadith_ref"])
        self.assertEqual(hv.read_list(self.hadith), [], "no correction of the text")
        self.assertIn("out of order", self.apply(edit("1:11", "1:900")).held[0][1])
        self.assertIn("not a volume and page", self.apply(edit("1:11", "12")).held[0][1])

    def test_another_copy_leaves_the_reviewed_texts_as_they_are(self):
        new = self.corrected()
        self.apply(self.edit(self.a, new, verified=True), self.edit(self.b, verified=True))
        old = hc.print_dir(self.coll, self.hadith)
        kept = {p.name: p.read_bytes() for p in hv.files(old)}
        base.shamela_copy(self.hadith, self.coll)       # another digitized text: a fatha after each ba
        with self.assertRaisesRegex(hv.ReviewError, "no longer the one"):
            hdb.rows(h01, self.hadith)
        st = hv.new_copy(h01, "2026-12-29", self.hadith)
        self.assertEqual(st[f"{self.coll}: reviewed"], 2)
        self.assertEqual((old / hv.TEXT).read_bytes(), kept[hv.TEXT])
        got = hdb.rows(h01, self.hadith)
        self.assertEqual({k: hdb.shown_texts(got)[k] for k in (self.a, self.b)},
                         {self.a: new, self.b: self.texts[self.b]})
        self.assertEqual(len(got["hadith_text_verification"]), 2)

    def test_the_dictionaries_links_follow_their_words(self):
        self.apply(self.edit(self.a, self.corrected()))
        got = hdb.rows(h01, self.hadith)
        db = self.root / "x.sqlite"
        con = sqlite3.connect(db)
        con.executescript(hdb.REVIEW_SCHEMA)
        for t in ("hadith_reviewed", "hadith_word_base"):
            con.executemany(f"INSERT INTO {t} VALUES ({','.join('?' * len(got[t][0]))})", got[t])
        con.execute("CREATE TABLE shamela_dict_hadith_word (book, hadith_key, position INTEGER, place, quote, rule)")
        con.executemany("INSERT INTO shamela_dict_hadith_word VALUES ('n', ?, ?, 'p', '', '')",
                        [(self.a, 2), (self.a, 3), (self.b, 3)])
        con.commit()
        moved = app_bundle.carried(con)
        con.close()
        self.assertEqual((moved[self.a][2], moved[self.a][3]), (2, 4))
        app_bundle.carry_quotations(db, moved)
        con = sqlite3.connect(db)
        self.assertEqual(sorted(con.execute("SELECT hadith_key, position FROM shamela_dict_hadith_word")),
                         sorted([(self.a, 2), (self.a, 4), (self.b, 3)]))
        con.close()


class Lists(unittest.TestCase):
    def test_a_file_that_does_not_fit_stops(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            hv.write(folder, {"12": BA, "2m": TA}, {"12": [(1, 1, 1)], "2m": []}, {"2m": "1:5"})
            texts, runs, pages = hv.read(folder)
            self.assertEqual((list(texts), runs, pages), (["2m", "12"], {"12": [(1, 1, 1)], "2m": []}, {"2m": "1:5"}))
            (folder / hv.WORDS).write_text("n,first,last,base\n13,1,1,1\n", encoding="utf-8")
            with self.assertRaisesRegex(hv.ReviewError, "names 13"):
                hv.read(folder)


if __name__ == "__main__":
    unittest.main()
