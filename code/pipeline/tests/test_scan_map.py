"""Tests for scan_map.py: which volumes are written, contiguous rows, the PDF name, and the rule
that a different scans.csv is never overwritten without the user's yes. No network."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scan_map as sm  # noqa: E402


class Rows(unittest.TestCase):
    def test_stretches_become_contiguous_rows_over_the_volume(self):
        st = [{"gap": -1, "first": 5, "last": 170, "points": 30, "alone": 28},
              {"gap": -3, "first": 178, "last": 220, "points": 8, "alone": 7}]
        rows = sm.volume_rows(15, 1, 222, st)
        self.assertEqual([(r["first_page"], r["last_page"], r["gap"], r["evidence_first"], r["evidence_last"])
                          for r in rows], [(1, 177, -1, 5, 170), (178, 222, -3, 178, 220)])

    def test_a_volume_is_written_only_when_it_passes(self):
        good = {"samples": 40, "covered": 0.97, "stretches": [{}], "alone": 0.8}
        self.assertEqual(sm.accept(good), "")
        self.assertIn("stretches", sm.accept({**good, "stretches": [{}] * 5}))
        self.assertIn("weak", sm.accept({**good, "alone": 0.2}))
        self.assertIn("pages", sm.accept({**good, "samples": 3}))

    def test_the_book_is_named_by_its_pdf_without_the_extension(self):
        meta = {"files": [{"name": "v1.pdf"}, {"name": "v1_hocr_searchtext.txt.gz"}]}
        self.assertEqual(sm.pdf_name(meta, "v1"), "v1")
        with self.assertRaises(SystemExit):
            sm.pdf_name(meta, "v2")


    def test_pdfs_are_the_items_original_pdfs(self):
        meta = {"files": [{"name": "a.pdf", "source": "original"}, {"name": "a_text.pdf", "source": "derivative"}]}
        self.assertEqual(sm.pdfs(meta), 1)


class SharedPrint(unittest.TestCase):
    def test_texts_on_one_page_are_joined_in_page_order(self):
        self.assertEqual(sm.merge_pages([[(1, 3, "a"), (1, 2, "b"), (1, 3, "c")], [(1, 3, "d"), (2, 1, "e")]]),
                         [(1, 2, "b"), (1, 3, "a c d"), (2, 1, "e")])

    def test_only_our_prints_files_of_a_library_item(self):
        meta = {"metadata": {}, "files": [{"name": n} for n in (
            "01_106636.pdf", "01_106636_hocr_searchtext.txt.gz", "01_106636p.pdf", "09_106640.pdf", "other.pdf")]}
        with mock.patch.object(sm.sf, "fetch_json", lambda *a: meta):
            got = sm.item_meta("IslamSpirit-Mawsoaat-Hadith-PDF-01")
            self.assertEqual([f["name"] for f in got["files"]],
                             ["01_106636.pdf", "01_106636_hocr_searchtext.txt.gz"])
            self.assertEqual(sm.item_meta("some-other-item"), meta)


class Reprint(unittest.TestCase):
    ROW = {**{f: "1" for f in sm.FIELDS}}

    def test_only_a_reprint_has_the_column(self):
        self.assertNotIn(sm.REPRINT, sm.chosen("some-other-item"))
        self.assertEqual(sm.to_csv([self.ROW]).splitlines()[0], ",".join(sm.FIELDS))
        r = {**self.ROW, **sm.chosen("IslamSpirit-Mawsoaat-Hadith-PDF-01")}
        head, line = sm.to_csv([r]).splitlines()
        self.assertEqual(head, ",".join(sm.FIELDS + ["reprint"]))
        self.assertIn("4th printing", line)

    def test_an_earlier_printing_has_its_own_column(self):
        r = {**self.ROW, **sm.chosen("01_20220913_20220913")}
        self.assertNotIn(sm.REPRINT, r)
        head, line = sm.to_csv([r]).splitlines()
        self.assertEqual(head, ",".join(sm.FIELDS + ["earlier_printing"]))
        self.assertIn("1st printing", line)

    def test_each_item_keeps_the_day_it_was_chosen(self):
        self.assertEqual(sm.chosen("some-other-item"), {"chosen_by": "omer-Iqbal", "chosen_on": "2026-12-23"})
        self.assertEqual(sm.chosen("01121201")["chosen_on"], "2026-12-24")


class WriteOnce(unittest.TestCase):
    def test_a_different_file_needs_replace(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sm, "PROJECT_ROOT", Path(d)):
            p = Path(d) / "x" / "scans.csv"
            self.assertEqual(sm.write_once(p, "a\n", False), "new")
            self.assertEqual(sm.write_once(p, "a\n", False), "unchanged")
            with self.assertRaises(SystemExit):
                sm.write_once(p, "b\n", False)
            self.assertEqual(p.read_text(encoding="utf-8"), "a\n")
            self.assertEqual(sm.write_once(p, "b\n", True), "replaced")


if __name__ == "__main__":
    unittest.main()
