"""Tests for scan_align.py on made-up text: cutting OCR text and our volumes into pages, finding
the scan page a text is on, and reading gaps and their stretches. No network."""

from __future__ import annotations

import gzip
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scan_align as sa  # noqa: E402

LETTERS = [chr(c) for c in range(0x628, 0x63B)]


def fake_words(n: int, seed: int) -> str:
    r = random.Random(seed)
    return " ".join("".join(r.choice(LETTERS) for _ in range(r.randint(3, 7))) for _ in range(n))


class Cutting(unittest.TestCase):
    def test_ocr_text_is_cut_by_its_page_index(self):
        self.assertEqual(sa.leaves_of("abcdefgh", [[0, 3, 0, 9], [3, 3, 9, 9], [3, 8, 9, 20]]), ["abc", "", "defgh"])

    def test_a_volume_is_cut_where_each_page_starts(self):
        md = 'front <page n="2:7"/>one <span data-type="title">t</span> two<page n="2:8"/>three'
        self.assertEqual([(v, p, " ".join(t.split())) for v, p, t in sa.pages_of(md)],
                         [(2, 7, "one t two"), (2, 8, "three")])

    def test_a_hadith_page_is_its_hadith_whole_but_only_the_start_of_the_last(self):
        found = [(1, 5, "a b c d"), (1, 5, "e f g"), (1, 6, "h i j")]
        self.assertEqual(sa.hadith_pages(found, head=2), [(1, 5, "a b c d e f"), (1, 6, "h i")])

    def test_ocr_files_need_both_the_text_and_its_index(self):
        meta = {"files": [{"name": "a_hocr_searchtext.txt.gz"}, {"name": "a_hocr_pageindex.json.gz"},
                          {"name": "b_hocr_searchtext.txt.gz"}]}
        self.assertEqual(sa.ocr_files(meta), ["a"])


class Cache(unittest.TestCase):
    def test_a_pdf_keeps_its_cached_text_whichever_other_files_are_read(self):
        asked = []

        def fetch(url, path):
            asked.append((url.rsplit("/", 1)[1], path.name))
            return gzip.compress(b"[]" if "pageindex" in url else b"")
        with mock.patch.object(sa, "fetch_bytes", fetch):
            sa.item_leaves("i", ["a", "b"])
            both, asked[:] = dict(asked), []
            sa.item_leaves("i", ["b"])
        self.assertEqual(len(set(both.values())), 4)
        self.assertEqual({k: both[k] for k, _ in asked}, dict(asked))


class Matching(unittest.TestCase):
    def test_each_text_finds_its_scan_page_and_the_gap_is_read(self):
        pages = [fake_words(80, s) for s in range(60)]
        leaves = [("v1.pdf", 0, "title page"), ("v1.pdf", 1, "")] + [("v1.pdf", i + 2, t) for i, t in enumerate(pages)]
        idx = sa.Index(leaves)
        points = []
        for printed, text in enumerate(pages, start=1):
            best = idx.best(" ".join(text.split()[5:40]))
            self.assertGreaterEqual(best[1], sa.CLEAR * best[2])
            f, leaf = idx.where[best[0]]
            points.append({"vol": 1, "page": printed, "file": f, "leaf": leaf})
        (g,) = sa.summarize(points)
        self.assertEqual((g["gap"], g["at_gap"], g["points"]), (1, 1.0, 60))
        self.assertEqual(g["runs"], [{"gap": 1, "first": 1, "last": 60, "points": 60}])

    def test_stretches_ignore_a_stray_match_and_show_a_jump(self):
        pts = [(p, 2) for p in range(1, 21)] + [(p, 4) for p in range(21, 41)]
        pts[7] = (8, 300)
        self.assertEqual([(r["gap"], r["first"], r["last"]) for r in sa.runs(pts)], [(2, 1, 20), (4, 21, 40)])

    def test_pooled_gaps_outvote_a_near_copy_on_the_next_page(self):
        rows = []
        for page in range(1, 31):
            sc = {2: 1.0, 3: 0.6}
            if page % 3 == 0:
                sc = {2: 0.8, 3: 1.0}                     # a near copy one page on wins alone
            if page > 20:
                sc = {4: 1.0, 2: 0.3}                     # the scan adds a page after p. 20
            rows.append((page, sc))
        st = sa.pooled(rows)
        self.assertEqual([(r["gap"], r["first"], r["last"]) for r in st], [(2, 1, 20), (4, 21, 30)])
        self.assertEqual((st[0]["points"], st[0]["alone"]), (20, 14))

    def test_a_stretch_that_returns_to_the_gap_it_left_is_folded(self):
        st = [{"gap": -2, "first": 1, "last": 30, "points": 10, "alone": 6},
              {"gap": -1, "first": 31, "last": 35, "points": 3, "alone": 2},
              {"gap": -2, "first": 36, "last": 90, "points": 20, "alone": 15},
              {"gap": 0, "first": 91, "last": 200, "points": 30, "alone": 25}]
        left, folded = sa.settle(st)
        self.assertEqual(folded, 1)
        self.assertEqual([(r["gap"], r["first"], r["last"], r["points"], r["alone"]) for r in left],
                         [(-2, 1, 90, 33, 21), (0, 91, 200, 30, 25)])
        left, folded = sa.settle(st[:3] + [{"gap": -2, "first": 95, "last": 99, "points": 3, "alone": 1}])
        self.assertEqual([(r["gap"], r["first"], r["last"], r["points"]) for r in left], [(-2, 1, 99, 36)])

    def test_votes_not_a_gap_nearly_as_good_on_every_page(self):
        rows = [(page, {-2: 1.0, -1: 0.95}) if page % 4 else (page, {-1: 1.0, -2: 0.2}) for page in range(1, 41)]
        st = sa.pooled(rows)
        self.assertEqual([(r["gap"], r["first"], r["last"]) for r in st], [(-2, 1, 40)])

    def test_a_long_stretch_is_not_folded_into_short_neighbours(self):
        st = [{"gap": -1, "first": 1703, "last": 1705, "points": 3, "alone": 1},
              {"gap": -2, "first": 1708, "last": 1744, "points": 25, "alone": 20},
              {"gap": -1, "first": 1745, "last": 1749, "points": 4, "alone": 3},
              {"gap": -2, "first": 1752, "last": 2299, "points": 200, "alone": 150},
              {"gap": -4, "first": 2301, "last": 2320, "points": 5, "alone": 3}]
        left, folded = sa.settle(st)
        self.assertEqual([(r["gap"], r["first"], r["last"], r["points"]) for r in left],
                         [(-2, 1703, 2299, 232), (-4, 2301, 2320, 5)])
        self.assertEqual(folded, 2)

    def test_verdict(self):
        def vol(n_stretches, covered=0.99):
            return {"samples": 100, "covered": covered, "stretches": [{}] * n_stretches}
        self.assertEqual(sa.verdict({"clear": 50, "volumes": [vol(1), vol(2)]}), "our printing")
        self.assertEqual(sa.verdict({"clear": 50, "volumes": [vol(1), vol(6)]}), "likely; check the changes")
        self.assertEqual(sa.verdict({"clear": 50, "volumes": [vol(20)]}), "another printing or text")
        self.assertEqual(sa.verdict({"clear": 5, "volumes": []}), "too few matches")


if __name__ == "__main__":
    unittest.main()
