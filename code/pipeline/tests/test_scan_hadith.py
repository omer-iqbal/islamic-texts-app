"""Tests for scan_hadith.py: the pages a hadith may start on, the cut of the words into pages, the
scan pinning a hadith to a page, our page kept where it does not, and the gap.
Made-up words only.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_scan_hadith*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import scan_hadith as sh  # noqa: E402


class Windows(unittest.TestCase):
    def test_in_order(self):
        self.assertEqual(sh.in_order([5, 6, 974, 7, 7, 9]), [True, True, False, True, True, True])
        self.assertEqual(sh.in_order([]), [])
        # a run far past the volume at its end (Bukhari's copy): out of order too
        self.assertEqual(sh.in_order([180, 181, 1226, 1226, 1294]), [True, True, False, False, False])

    def test_start_style_runs_to_the_next_page_we_know(self):
        # a marker gives the page from where it stands: 10 means 10 or later, up to the next known
        self.assertEqual(sh.windows([10, 10, 13, 14], "start", 0), [(10, 13), (10, 13), (13, 14), (14, 14 + sh.EDGE)])

    def test_end_style_runs_back_to_after_the_page_before(self):
        self.assertEqual(sh.windows([10, 10, 13, 14], "end", 0),
                         [(10 - sh.EDGE, 10), (10 - sh.EDGE, 10), (11, 13), (14, 14)])

    def test_out_of_order_page_takes_its_neighbours_and_slack_widens(self):
        w = sh.windows([5, 6, 974, 8], "start", 0)
        self.assertEqual(w[2], (6, 8 + sh.EDGE))
        self.assertEqual(sh.windows([5, 6], "start", 1)[0], (4, 7))


class Align(unittest.TestCase):
    """Three scan pages; each holds rare words of its own. Hadith A is all on page 1, B starts on
    page 1 and runs on to page 2, C is on page 3."""

    PAGES = {1: {"alpha", "beta", "gamma", "delta"}, 2: {"eps", "zeta"}, 3: {"eta", "theta"}}

    def setUp(self):
        self.words = ["alpha", "beta", "gamma", "delta", "eps", "zeta", "eta", "theta"]
        self.first = [0, 2, 6]      # A: alpha beta; B: gamma delta eps zeta; C: eta theta

    def on(self, p):
        return self.PAGES.get(p, set())

    def test_each_hadith_gets_the_page_of_its_first_word(self):
        wins = [(1, 3), (1, 3), (1, 3)]
        total, pages, seen = sh.align(self.words, self.first, wins, self.on, lambda w: 1.0)
        self.assertEqual(pages, [1, 1, 3])
        self.assertEqual(total, 8.0)
        self.assertEqual(seen, [True, True, True])

    def test_windows_hold(self):
        # C may not start before page 3, nor B after page 1
        _t, pages, _s = sh.align(self.words, self.first, [(1, 1), (1, 1), (3, 3)], self.on, lambda w: 1.0)
        self.assertEqual(pages, [1, 1, 3])

    def test_no_words(self):
        self.assertEqual(sh.align([], [0, 0], [(4, 5), (6, 7)], self.on, lambda w: 1.0)[1], [4, 6])


class Pinned(unittest.TestCase):
    def test_pinned_only_when_clearly_on_its_page(self):
        on = {10: {"a", "b", "c"}, 11: {"c"}, 12: set()}
        words_on = lambda q: on.get(q, set())  # noqa: E731
        self.assertEqual(sh.pinned([10], [["a", "b", "c"]], words_on, lambda w: 1.0), [True])
        # a hadith starting at the foot of page 10 and running on: its words on both pages
        on[11] = {"a", "b", "c"}
        self.assertEqual(sh.pinned([11], [["a", "b", "c"]], words_on, lambda w: 1.0), [False])
        self.assertEqual(sh.pinned([5], [["q"]], words_on, lambda w: 1.0), [False])
        self.assertEqual(sh.pinned([5], [[]], words_on, lambda w: 1.0), [False])

    def test_settle_keeps_our_page_where_not_pinned(self):
        self.assertEqual(sh.settle_pages([10, 12, 13], [True, False, True], [9, 11, 13]), [10, 11, 13])
        # our page far out of order: no page, unless the scan pins it
        self.assertEqual(sh.settle_pages([10, 11, 12], [False] * 3, [10, 974, 12]), [10, None, 12])
        self.assertEqual(sh.settle_pages([10, 11, 12], [False, True, False], [10, 974, 12]), [10, 11, 12])


class Gap(unittest.TestCase):
    def test_most_hadith_on_our_page(self):
        leaves = [12, 13, 13, 15, 16]
        ours = [10, 11, 11, 13, 13]
        g, fits = sh.volume_gap(leaves, ours, [(o, o + 1) for o in ours], 1)
        self.assertEqual(g, 2)
        self.assertEqual(fits[2][0], 4)


class ScansFile(unittest.TestCase):
    """scans.csv written before: kept when its gaps fit; when they differ, rewritten only with --replace."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "scans.csv"
        self.rows = [{"vol": 1, "first_page": 3, "last_page": 9, "item": "x", "file": "", "gap": -1,
                      "evidence_first": 3, "evidence_last": 9, "pages_tested": 7, "pages_agreeing": 5,
                      "how": "ocr", "chosen_by": "omer-Iqbal", "chosen_on": "2026-12-23"}]

    def tearDown(self):
        self.dir.cleanup()

    def write(self, gap):
        self.path.write_text(sh.sm.to_csv([self.rows[0] | {"gap": gap}]), encoding="utf-8", newline="\n")

    def test_none_yet_is_written(self):
        self.assertEqual(sh.scans_file(self.path, self.rows, False, False), ("new", True))
        self.assertIn(",-1,", self.path.read_text(encoding="utf-8"))

    def test_same_gaps_kept(self):
        self.write(-1)
        before = self.path.read_text(encoding="utf-8")
        self.assertEqual(sh.scans_file(self.path, self.rows, False, True), ("kept (written before)", True))
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)

    def test_other_gaps_stop_the_pages_without_replace(self):
        self.write(-2)
        state, fits = sh.scans_file(self.path, self.rows, False, False)
        self.assertFalse(fits)
        self.assertIn("gaps differ", state)
        self.assertIn(",-2,", self.path.read_text(encoding="utf-8"))

    def test_other_gaps_rewritten_with_replace_not_when_dry(self):
        self.write(-2)
        self.assertTrue(sh.scans_file(self.path, self.rows, True, True)[1])
        self.assertIn(",-2,", self.path.read_text(encoding="utf-8"))
        state, fits = sh.scans_file(self.path, self.rows, False, True)
        self.assertTrue(fits)
        self.assertTrue(state.startswith("replaced"))
        self.assertIn(",-1,", self.path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
