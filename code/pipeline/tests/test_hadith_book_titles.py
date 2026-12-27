"""Tests for hadith_book_titles.py (where each book's title is in a Shamela copy) and hadith_db's copy of it.

The titles are made up: kitab, bab and abwab with a made-up word after them.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hadith_book_titles as bt  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_db as hdb  # noqa: E402
import hadith_text as ht  # noqa: E402

KITAB = "\u0643\u062a\u0627\u0628"
KITAB_VOWELLED = "\u0643\u0650\u062a\u064e\u0627\u0628\u064f"
BAB = "\u0628\u0627\u0628"
ABWAB = "\u0623\u0628\u0648\u0627\u0628"
X, Y, Z = "\u0633\u0645\u0643", "\u0637\u064a\u0631\u0629", "\u0646\u062c\u0645"   # made-up words


class Norm(unittest.TestCase):
    def test_vowels_alif_ta_marbuta_and_marks_aside(self):
        self.assertEqual(bt.norm(f"{KITAB_VOWELLED} {Y}."), bt.norm(f"[{KITAB}  \u0637\u064a\u0631\u0647]"))
        self.assertEqual(bt.norm(ABWAB), bt.norm("\u0627\u0628\u0648\u0627\u0628"))
        self.assertEqual(bt.first_word(f"  {ABWAB} {X}"), "\u0627\u0628\u0648\u0627\u0628")


class DivisionOf(unittest.TestCase):
    divisions = {1: f"{KITAB} {X}", 2: f"{BAB} {Y}", 3: f"{KITAB_VOWELLED} {Y}", 4: f"{KITAB} {X}"}

    def test_the_division_of_the_same_title(self):
        self.assertEqual(bt.division_of(f"{KITAB} {Y}", 0, self.divisions), 3)

    def test_of_two_the_one_with_the_books_number(self):
        self.assertEqual(bt.division_of(f"{KITAB} {X}", 4, self.divisions), 4)
        self.assertIsNone(bt.division_of(f"{KITAB} {X}", 7, self.divisions))

    def test_none_has_it(self):
        self.assertIsNone(bt.division_of(f"{KITAB} {Z}", 1, self.divisions))


class TocEntry(unittest.TestCase):
    top = [((1, 5), 10, f"{KITAB} {X}"), ((1, 9), 11, f"{BAB} {Y}"), ((1, 9), 12, f"{KITAB} {Y}"),
           ((2, 3), 13, f"{ABWAB} {Z}")]

    def test_a_book_named_after_a_chapter_takes_the_contents_heading(self):
        self.assertEqual(bt.toc_entry(f"{BAB} {Y}", (1, 6), (1, 9), self.top), 12)
        self.assertEqual(bt.toc_entry(f"{ABWAB} {Z}", (1, 20), (2, 3), self.top), 13)

    def test_a_kitab_title_stays(self):
        self.assertIsNone(bt.toc_entry(f"{KITAB} {Y}", (1, 6), (1, 9), self.top))

    def test_only_between_the_previous_book_and_its_first_chapter(self):
        self.assertIsNone(bt.toc_entry(f"{BAB} {Y}", (1, 10), (2, 2), self.top))

    def test_a_bab_heading_in_the_contents_is_not_a_book(self):
        self.assertIsNone(bt.toc_entry(f"{BAB} {Y}", (1, 8), (1, 9), self.top[1:2]))


class CopiedByHadithDb(unittest.TestCase):
    """hadith_db.copy_book_titles: the titles from where shamela4/books.csv says, else books.csv's."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "data" / "text" / "hadith"
        self.coll = "bukhari"
        self.d = hc.print_dir(self.coll, self.root)
        self.d.mkdir(parents=True)
        (self.d / "toc.csv").write_text(
            f"id,parent,page,title\n1,,1:1,{KITAB} {X}\n2,1,1:2,{BAB} {Y}\n3,,2:4,\n4,,2:5,{KITAB} {Z}\n",
            encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rows: list[list[str]]):
        (self.d / bt.NAME).write_text(ht.csv_text(bt.COLUMNS, rows), encoding="utf-8")

    def test_from_a_tag_or_the_contents_or_books_csv(self):
        class Book:
            def __init__(self, n, title):
                self.book_no, self.title = n, title
        self.write([["0", "2", ""], ["1", "", "4"], ["2", "", ""]])
        got = hdb.copy_book_titles(self.coll, self.root, [Book(1, X), Book(2, Y)], [0, 1, 2])
        self.assertEqual(got, {0: Y, 1: f"{KITAB} {Z}"})

    def test_no_file_keeps_books_csv(self):
        self.assertEqual(hdb.copy_book_titles(self.coll, self.root, [], [1]), {})

    def test_each_book_once(self):
        self.write([["1", "", "4"]])
        with self.assertRaises(hdb.DataError):
            hdb.copy_book_titles(self.coll, self.root, [], [1, 2])

    def test_a_tag_or_entry_the_copy_lacks_stops(self):
        self.write([["1", "9", ""]])
        with self.assertRaises(hdb.DataError):
            hdb.copy_book_titles(self.coll, self.root, [], [1])
        self.write([["1", "", "2"]])        # not a top-level heading
        with self.assertRaises(hdb.DataError):
            hdb.copy_book_titles(self.coll, self.root, [], [1])


class CommittedFiles(unittest.TestCase):
    def test_each_lists_its_books(self):
        for coll in ht.PRINTS:
            try:
                path = hc.print_dir(coll) / bt.NAME
            except KeyError:
                continue
            if not path.exists():
                continue
            listed = ht.read_csv(path, bt.COLUMNS)
            books = ht.read_csv(ht.links_dir(coll) / "books.csv", ht.LINKS["books.csv"])
            self.assertEqual([r["book_no"] for r in listed], [r["book_no"] for r in books], coll)
            self.assertTrue(all(not (r["tag"] and r["toc"]) for r in listed), coll)


if __name__ == "__main__":
    unittest.main()
