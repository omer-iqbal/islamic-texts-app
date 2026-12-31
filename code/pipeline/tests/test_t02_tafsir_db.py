"""Tests for t02_tafsir_db.py: passage keys, pages, the checks of links.csv, and margins.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_t02_tafsir*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import t02_tafsir_db as t2  # noqa: E402
from t01_tafsir_import import write_records  # noqa: E402


class Keys(unittest.TestCase):
    def test_places(self):
        self.assertEqual(t2.parse_place("intro"), (0, 0, 0, "work_intro"))
        self.assertEqual(t2.parse_place("2:intro"), (2, 0, 0, "surah_intro"))
        self.assertEqual(t2.parse_place("2:ending"), (2, 0, 0, "surah_ending"))
        self.assertEqual(t2.parse_place("2:5"), (2, 5, 5, "ayahs"))
        self.assertEqual(t2.parse_place("2:1-5"), (2, 1, 5, "ayahs"))
        self.assertEqual(t2.parse_place("24:62#2"), (24, 62, 62, "ayahs"))
        for bad in ("margin:1:2", "2:0"):
            with self.assertRaises(ValueError):
                t2.parse_place(bad)


class Passages(unittest.TestCase):
    FILES = [
        ("000.md", write_records([("intro", '<page n="1:1"/>opening')])),
        ("001.md", write_records([("1:1-2", 'a<page n="1:2"/>b<page n="1:3"/>c'), ("1:3", "d"),
                                  ("1:4", '<page n="1:4"/>e')])),
    ]

    def test_rows_keep_the_text_and_find_the_pages(self):
        rows = t2.passage_rows("x", self.FILES)
        self.assertEqual([(r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[9]) for r in rows], [
            ("intro", 1, 0, 0, 0, "1:1", "1:1", "work_intro"),
            ("1:1-2", 2, 1, 1, 2, "1:1", "1:3", "ayahs"),   # starts on the page before its first marker
            ("1:3", 3, 1, 3, 3, "1:3", "1:3", "ayahs"),
            ("1:4", 4, 1, 4, 4, "1:4", "1:4", "ayahs"),     # starts with its own marker
        ])
        self.assertEqual(rows[1][8], 'a<page n="1:2"/>b<page n="1:3"/>c')

    def test_a_corrected_page_wins_over_the_markers(self):
        # a correction says both pages, the first and the last (the user, 2026-12-31); one number: only that page
        rows = t2.passage_rows("x", self.FILES, {"1:1-2": "1:2-3", "1:3": "1:4"})
        self.assertEqual([(r[6], r[7]) for r in rows],
                         [("1:1", "1:1"), ("1:2", "1:3"), ("1:4", "1:4"), ("1:4", "1:4")])
        rows = t2.passage_rows("x", self.FILES, {"1:1-2": "1:2"})
        self.assertEqual(rows[1][6:8], ("1:2", "1:2"))
        with self.assertRaisesRegex(ValueError, "no such passage: 1:9"):
            t2.passage_rows("x", self.FILES, {"1:9": "1:4"})



    def test_the_pages_as_the_app_says_them(self):
        for first, last, said in (("1:2", "1:3", "1:2-3"), ("5", "5", "5"), ("5", None, "5"), (None, None, ""), ("1:9", "2:1", "1:9")):
            self.assertEqual(t2.pages_text(first, last), said)


class Links(unittest.TestCase):
    PASSAGES = [("x", "1:intro", 1, 1, 0, 0, None, None, "t", "surah_intro"),
                ("x", "1:1-2", 2, 1, 1, 2, None, None, "t", "ayahs"),
                ("x", "1:4", 3, 1, 4, 4, None, None, "t", "ayahs")]
    AYAHS = [(1, 1), (1, 2), (1, 3), (1, 4)]
    GOOD = "surah,ayah,place,how\r\n1,1,1:1-2,passage\r\n1,2,1:1-2,passage\r\n1,3,1:1-2,nearby\r\n1,4,1:4,passage\r\n"

    def check(self, content):
        return t2.check_links(self.PASSAGES, t2.link_rows("x", content), self.AYAHS)

    def test_the_file_is_copied_as_it_is(self):
        self.assertEqual(t2.link_rows("x", self.GOOD)[2], ("x", 1, 3, "1:1-2", "nearby"))
        self.assertEqual(self.check(self.GOOD), [])

    def test_each_wrong_link_is_caught(self):
        bad = {
            "1,4,1:4,passage": ["1,4,1:9,passage", "1,4,1:intro,passage", "1,4,1:1-2,passage", "1,4,1:4,near"],
            "1,3,1:1-2,nearby": ["", "1,3,1:4,passage"],
            "1,2,1:1-2,passage": ["1,2,1:1-2,nearby", ""],
        }
        for line, wrongs in bad.items():
            for wrong in wrongs:
                content = self.GOOD.replace(line + "\r\n", wrong + ("\r\n" if wrong else ""))
                self.assertNotEqual(self.check(content), [], wrong or f"without {line}")
        self.assertNotEqual(self.check(self.GOOD + "1,4,1:4,passage\r\n"), [])   # listed twice

    def test_the_columns_are_checked(self):
        with self.assertRaises(ValueError):
            t2.link_rows("x", "surah,ayah,passage\r\n")

    def test_a_group_continued_into_the_next_surah(self):
        passages = [("x", "1:1-2", 1, 1, 1, 2, None, None, "t", "ayahs"),
                    ("x", "2:3", 2, 2, 3, 3, None, None, "t", "ayahs")]
        ayahs = [(1, 1), (1, 2), (2, 1), (2, 2), (2, 3)]
        head = "surah,ayah,place,how\n1,1,1:1-2,passage\n1,2,1:1-2,passage\n"
        good = head + "2,1,1:1-2,continued\n2,2,1:1-2,continued\n2,3,2:3,passage\n"
        check = lambda c: t2.check_links(passages, t2.link_rows("x", c), ayahs)  # noqa: E731
        self.assertEqual(check(good), [])
        for wrong in (head + "2,1,2:3,continued\n2,2,1:1-2,continued\n2,3,2:3,passage\n",  # not a surah before
                      head + "2,1,1:1-2,nearby\n2,2,1:1-2,continued\n2,3,2:3,passage\n",   # the ayah before is not
                      head + "2,1,1:1-2,continued\n2,2,1:1-2,continued\n2,3,1:1-2,continued\n"):  # in a range
            self.assertNotEqual(check(wrong), [], wrong)


class Quotes(unittest.TestCase):
    OPEN, CLOSE = chr(0xFD3F), chr(0xFD3E)
    TEXT = f"ab {OPEN}cd{CLOSE} ef (gh) ij"
    PASSAGES = [("x", "1:1-2", 1, 1, 1, 2, None, None, TEXT, "ayahs")]
    WORDS = {(1, 1, 1), (1, 1, 2), (1, 2, 1)}
    HEAD = "place,start,end,mark,surah,ayah,word,to_surah,to_ayah,to_word,how\n"
    GOOD = HEAD + "1:1-2,3,7,ornate,1,1,1,1,1,2,range\n1:1-2,11,15,paren,1,2,1,1,2,1,surah+start\n1:1-2,16,18,plain,1,1,2,1,2,1,unique\n"

    def check(self, content):
        return t2.check_quotes(self.PASSAGES, t2.quote_rows("x", content), self.WORDS)

    def test_a_good_file_is_copied_as_it_is(self):
        self.assertEqual(t2.quote_rows("x", self.GOOD)[0], ("x", "1:1-2", 3, 7, "ornate", 1, 1, 1, 1, 1, 2, "range"))
        self.assertEqual(self.check(self.GOOD), [])

    def test_each_wrong_quotation_is_caught(self):
        good = "1:1-2,3,7,ornate,1,1,1,1,1,2,range"
        for wrong in ("1:9,3,7,ornate,1,1,1,1,1,2,range",      # no such passage
                      "1:1-2,2,7,ornate,1,1,1,1,1,2,range",    # does not start with the bracket
                      "1:1-2,3,99,ornate,1,1,1,1,1,2,range",   # outside the passage
                      "1:1-2,3,7,bold,1,1,1,1,1,2,range",      # no such mark
                      "1:1-2,3,7,ornate,1,1,9,1,1,2,range",    # not a word of ours
                      "1:1-2,3,7,ornate,1,2,1,1,1,1,range",    # ends before it starts
                      "1:1-2,3,7,ornate,1,1,1,1,1,2,guess",    # how
                      "1:1-2,12,16,ornate,1,1,1,1,1,2,range"):  # overlaps the next
            self.assertNotEqual(self.check(self.GOOD.replace(good, wrong)), [], wrong)

    def test_offsets_must_be_utf16_ones(self):
        passages = [self.PASSAGES[0][:8] + (self.TEXT + chr(0x1F600), "ayahs")]
        rows = t2.quote_rows("x", self.GOOD)
        self.assertNotEqual(t2.check_quotes(passages, rows, self.WORDS), [])

    def test_the_columns_are_checked(self):
        with self.assertRaises(ValueError):
            t2.quote_rows("x", "place,start,end\n")


class Margins(unittest.TestCase):
    def test_margin_rows(self):
        files = [("vol-01-margin.md", write_records([("margin:1:5", "n1"), ("margin:1:6", "n2")]))]
        self.assertEqual(t2.margin_rows("x", files), [("x", "margin:1:5", "1", 5, "n1"), ("x", "margin:1:6", "1", 6, "n2")])
        with self.assertRaises(ValueError):
            t2.margin_rows("x", [("v.md", write_records([("1:1", "t")]))])


class Verified(unittest.TestCase):
    """data/text/verified.csv's rows of the tafsir."""
    TEXTS = {"x": {"1:1-2": "First.", "1:intro": "Opening."}}
    ROW = {"edition_id": "x", "at": "1:1-2", "note": "", "print": "P", "verifier": "tester",
           "verified_at": "2026-12-25T10:00:00Z", "seal": t2.seal_of("First.")}

    def rows(self, *rows):
        return t2.verification_rows(list(rows), self.TEXTS, {"tester"}, {"x"})

    def test_a_row_is_copied_and_another_texts_row_is_left_alone(self):
        other = {**self.ROW, "edition_id": "en.a", "at": "1:1", "seal": "?"}
        self.assertEqual(self.rows(other, self.ROW, {**self.ROW, "print": "Q"}), (
            [("x", "1:1-2", "P", "tester", "2026-12-25T10:00:00Z"), ("x", "1:1-2", "Q", "tester", "2026-12-25T10:00:00Z")], []))

    def test_each_wrong_row_is_caught(self):
        for change, why in [({"at": "1:3"}, "is not a passage"), ({"note": "a"}, "is not a passage"),
                            ({"verifier": "nobody"}, "not in people.csv"), ({"verified_at": "today"}, "UTC time"),
                            ({"seal": t2.seal_of("First!")}, "the text changed since it was verified")]:
            with self.subTest(change):
                rows, errors = self.rows({**self.ROW, **change})
                self.assertEqual((rows, len(errors)), ([], 1))
                self.assertIn(why, errors[0])
        self.assertIn("listed twice", self.rows(self.ROW, self.ROW)[1][0])

    def test_the_files_are_read_and_a_wrong_row_stops_the_script(self):
        t14 = t2.load_script("14_text.py")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "tafsir" / "x").mkdir(parents=True)
            (root / "tafsir" / "x" / "001.md").write_bytes(write_records([("1:1-2", "First.")]).encode("utf-8"))
            t14.write_csv(root / "people.csv", t14.PEOPLE_FIELDS, [{"person_id": "tester", "name": "A Tester"}])
            t14.write_csv(root / "verified.csv", t14.VERIFIED_FIELDS, [self.ROW])
            self.assertEqual(len(t2.read_verifications(root, ["x", "y"])), 1)
            t14.write_csv(root / "verified.csv", t14.VERIFIED_FIELDS, [{**self.ROW, "seal": "?"}])
            with self.assertRaises(SystemExit):
                t2.read_verifications(root, ["x", "y"])


if __name__ == "__main__":
    unittest.main()
