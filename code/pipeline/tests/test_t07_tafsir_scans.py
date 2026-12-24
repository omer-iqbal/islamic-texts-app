"""Tests for t07_tafsir_scans.py: our printed pages from the tafsir files' markers, and which item
each volume's rows come from. No network; the texts here are made up."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import t07_tafsir_scans as t7  # noqa: E402


class Pages(unittest.TestCase):
    def test_a_page_runs_from_its_marker_to_the_next_across_passages(self):
        md = '## 1:1\n\n<page n="1:5"/>one <span>two</span>\n\n## 1:2\n\nthree\n<page n="1:6"/>four'
        self.assertEqual([(v, p, t.split()) for v, p, t in t7.pages_of(md)],
                         [(1, 5, ["one", "two", "three"]), (1, 6, ["four"])])

    def test_a_volume_without_a_number_is_left_out(self):
        self.assertEqual([r[:2] for r in t7.pages_of('<page n="intro:1"/>a<page n="1:1"/>b')], [(1, 1)])

    def test_pages_are_in_the_prints_order_and_a_split_page_is_joined(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x").mkdir()
            (Path(d) / "x" / "001.md").write_text('<page n="1:9"/>a<page n="1:9"/>b', encoding="utf-8")
            (Path(d) / "x" / "002.md").write_text('<page n="2:1"/>c<page n="1:10"/>d', encoding="utf-8")
            (Path(d) / "x" / "vol-01-margin.md").write_text('<page n="3:1"/>e', encoding="utf-8")
            self.assertEqual(t7.our_pages("x", Path(d)), [(1, 9, "a b"), (1, 10, "d"), (2, 1, "c")])

    def test_every_print_is_an_edition_in_buckwalter(self):
        for pr in t7.PRINTS:
            self.assertTrue((t7.TEXT_DIR / pr["id"] / "edition.json").exists(), pr["id"])
            for x in [w for ws in pr["title"] for w in ws] + pr["publisher"] + pr["editor"]:
                t7.sf.ar(x)


class Rows(unittest.TestCase):
    META = {"files": [{"name": "a.pdf", "source": "original"}, {"name": "b.pdf", "source": "original"}]}
    ONE = {"files": [{"name": "c.pdf", "source": "original"}]}

    @staticmethod
    def vol(n, file, gap, alone=0.9, covered=1.0):
        return {"vol": n, "file": file, "samples": 40, "covered": covered, "alone": alone,
                "stretches": [{"gap": gap, "first": 2, "last": 9, "points": 8, "alone": 7}]}

    def test_each_volume_comes_from_the_item_that_agrees_best(self):
        pages = [(v, p, "") for v in (1, 2, 3) for p in range(1, 11)]
        tests = [("set", self.META, [self.vol(1, "a", -1), self.vol(2, "b", 40, alone=0.3)]),
                 ("single", self.ONE, [self.vol(1, "c", 70, alone=0.2), self.vol(2, "c", 3)])]
        rows, left = t7.rows_of(pages, tests, {"chosen_by": "x", "chosen_on": "2026-01-01"})
        self.assertEqual([(r["vol"], r["item"], r["file"], r["gap"], r["first_page"], r["last_page"]) for r in rows],
                         [(1, "set", "a", -1, 1, 10), (2, "single", "", 3, 1, 10)])
        self.assertEqual(left, [(3, "no clear match")])

    def test_a_volume_that_fails_is_left_out_with_the_reason(self):
        rows, left = t7.rows_of([(1, 1, "")], [("set", self.META, [self.vol(1, "a", -1, alone=0.1)])], {})
        self.assertEqual(rows, [])
        self.assertIn("weak", left[0][1])


if __name__ == "__main__":
    unittest.main()
