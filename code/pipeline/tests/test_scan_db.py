"""Tests for scan_db.py: the checks of a scans.csv file, its rows as the table's, and the count of our
pages that fall on a scan.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_scan_db*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import scan_db as sd  # noqa: E402
import scan_map  # noqa: E402


def row(**kw: str) -> dict:
    base = {"vol": "1", "first_page": "2", "last_page": "100", "item": "some-item", "file": "part 01",
            "gap": "-1", "evidence_first": "2", "evidence_last": "100", "pages_tested": "99",
            "pages_agreeing": "97", "how": "ocr", "chosen_by": "omer-Iqbal", "chosen_on": "2026-12-23"}
    return {**base, **kw}


class Columns(unittest.TestCase):
    def test_same_as_scan_map(self):
        self.assertEqual(sd.FIELDS, scan_map.FIELDS)


class CheckRows(unittest.TestCase):
    def test_good_rows_pass(self):
        rows = [row(), row(first_page="101", last_page="200", gap="-3", evidence_first="101",
                           evidence_last="200", pages_tested="100", pages_agreeing="100"),
                row(vol="2", file="", gap="30")]
        self.assertEqual(sd.check_rows("f", rows), [])

    def test_each_problem_is_found(self):
        cases = {
            "not a whole number": row(gap="-1.5"),
            "run backwards": row(first_page="50", last_page="10", evidence_first="50", evidence_last="10",
                                 pages_tested="0", pages_agreeing="0"),
            "evidence": row(evidence_first="1"),
            "do not fit": row(pages_agreeing="100"),
            "before the scan's first page": row(gap="-3"),
            "identifier": row(item="a/b"),
            "without .pdf": row(file="part 01.pdf"),
            "how": row(how="guess"),
            "chosen_by": row(chosen_on="23-12-2026"),
        }
        for want, r in cases.items():
            with self.subTest(want):
                errs = sd.check_rows("f", [r])
                self.assertIn(want, errs[0], errs)
                if want != "run backwards":  # pages backwards put the evidence outside the row too
                    self.assertEqual(len(errs), 1, errs)

    def test_overlap_in_one_volume(self):
        rows = [row(), row(first_page="100", last_page="150", evidence_first="100", evidence_last="150",
                           pages_tested="51", pages_agreeing="51")]
        self.assertEqual(sd.check_rows("f", rows), ["f: volume 1: page 100 is in two rows"])
        rows[1]["vol"] = "2"
        self.assertEqual(sd.check_rows("f", rows), [])


class Rows(unittest.TestCase):
    def test_table_rows_keep_the_text_and_make_numbers(self):
        (t,) = sd.table_rows("malik", "hadith", [row(file="")])
        self.assertEqual(t[:3], ("malik", "hadith", 1))
        self.assertEqual(t[sd.FIELDS.index("gap") + 2], -1)
        self.assertEqual(t[sd.FIELDS.index("file") + 2], "")
        self.assertEqual(t[sd.FIELDS.index("chosen_by") + 2], "omer-Iqbal")
        self.assertEqual(len(t), 2 + len(sd.FIELDS))

    def test_on_a_scan(self):
        rows = sd.table_rows("p", "commentary", [row(), row(vol="3", first_page="5", last_page="9",
                                                            evidence_first="5", evidence_last="9",
                                                            pages_tested="5", pages_agreeing="5")])
        pages = [(1, 2), (1, 100), (1, 101), (2, 50), (3, 7), (3, 4)]
        self.assertEqual(sd.on_a_scan(pages, rows), 3)


if __name__ == "__main__":
    unittest.main()


class CheckPages(unittest.TestCase):
    SPANS = sd.table_rows("malik", "hadith", [row(file="", gap="30")])     # vol 1, pp. 2-100

    def page(self, **kw: str) -> dict:
        return {**{"key": "malik:1", "vol": "1", "page": "50", "how": "ocr"}, **kw}

    def test_good(self):
        self.assertEqual(sd.check_pages("p", [self.page(), self.page(key="malik:2", how="order")],
                                        {"malik:1": 1, "malik:2": 1}, self.SPANS), [])

    def test_each_problem(self):
        vols = {"malik:1": 1, "malik:9": 2}
        cases = {"not a hadith": self.page(key="malik:5"), "in volume 2": self.page(key="malik:9"),
                 "in no row": self.page(page="101"), "how": self.page(how="guess"),
                 "whole numbers": self.page(page="x")}
        for want, r in cases.items():
            with self.subTest(want):
                errs = sd.check_pages("p", [r], vols, self.SPANS)
                self.assertTrue(errs and want in errs[0], errs)
        self.assertIn("twice", sd.check_pages("p", [self.page(), self.page()], vols, self.SPANS)[0])
