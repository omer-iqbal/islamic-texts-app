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
