"""Tests for translation_compare.py on made-up texts."""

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

import quran_schema  # noqa: E402
import translation_compare as tc  # noqa: E402


def text(*ayahs):
    return {(1, n): tc.words(t) for n, t in enumerate(ayahs, 1)}


class Compare(unittest.TestCase):
    def test_note_numbers_and_markup_are_not_words(self):
        self.assertEqual(tc.words('A [^12a]<w n="3">red</w> bird\u2019s nest[^4]'), ["a", "red", "birds", "nest"])

    def test_kinds(self):
        self.assertEqual(tc.kind(["blue", "bird"], ["bluebird"]), "joined")
        self.assertEqual(tc.kind(["allahfearing"], ["god", "fearing"]), "God/Allah")
        self.assertEqual(tc.kind(["garden"], ["gardin"]), "one letter")
        self.assertEqual(tc.kind(["garden"], ["gardens"]), "one letter")
        self.assertEqual(tc.kind(["day"], ["say"]), "words")        # short words: a letter makes another word
        self.assertEqual(tc.kind(["red"], []), "words")

    def test_places(self):
        a = text("the red bird sings", "a tree stands", "it rains")
        b = text("the old bird sings", "a tree stands", "it rains now")
        self.assertEqual(tc.places(a, b), [((1, 1), "words", ["red"], ["old"]), ((1, 3), "words", [], ["now"])])

    def test_words_in_the_next_ayah_are_no_difference(self):
        self.assertEqual(tc.places(text("one two", "three four"), text("one two three", "four")), [])
        # but not across an ayah that is the same in both
        self.assertEqual(len(tc.places(text("one two", "x", "four"), text("one", "x", "two four"))), 2)

    def test_shared(self):
        self.assertEqual(tc.shared(text("a b c d"), text("a b c e")), 0.75)


class Run(unittest.TestCase):
    def test_report_and_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "c.sqlite"
            con = sqlite3.connect(db)
            for t in ("edition", "quran_translation_text"):
                for sql in quran_schema.TABLES[t]:
                    con.execute(sql)
            for e, dup, words in (("en.a", "en.b", "the red bird"), ("en.b", None, "the old bird"),
                                  ("en.c", None, "the red bird"), ("en.d", None, "something else")):
                con.execute(quran_schema.INSERT_EDITION,
                            (e, "translation", "en", "ltr", "t", None, "x", "recorded", "", "x", "", "x", None, dup))
                con.execute("INSERT INTO quran_translation_text VALUES (?, 1, 1, ?)", (e, words))
            con.commit()
            con.close()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(tc.run(db, Path(tmp) / "r"), 0)
            md = (Path(tmp) / "r" / "translation_compare.md").read_text(encoding="utf-8")
            self.assertIn("### en.a with en.b", md)
            self.assertNotIn("| en.a | en.c |", md.split("## Other pairs")[0])
            self.assertIn("| en.a | en.c | 100.0% |", md)       # a copy nobody marked
            self.assertNotIn("bird", md)
            with (Path(tmp) / "r" / "translation_compare.csv").open(encoding="utf-8-sig", newline="") as f:
                self.assertEqual(list(csv.reader(f))[1:], [["en.a", "en.b", "1:1", "words", "red", "old"]])


if __name__ == "__main__":
    unittest.main()
