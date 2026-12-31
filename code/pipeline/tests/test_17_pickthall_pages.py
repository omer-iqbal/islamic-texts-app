"""Tests of 17_pickthall_pages.py, on made-up text."""

import sys
import unittest
import unittest.mock
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402

p17 = common.load_script("17_pickthall_pages.py")


def words(start: int, n: int) -> list[str]:
    """n words found nowhere else."""
    digits = str.maketrans("0123456789", "abcdefghij")
    return [f"w{i}x".translate(digits) for i in range(start, start + n)]


class Pages(unittest.TestCase):
    def setUp(self):
        patch = unittest.mock.patch.object(p17, "OFFSET", 0)
        patch.start()
        self.addCleanup(patch.stop)
        self.ayahs = {(1, 1): words(0, 9), (1, 2): ["and", *words(20, 8)], (1, 3): words(40, 9), (2, 1): ["ta", "ha"],
                      (2, 2): words(60, 9)}

    def pages(self, leaves, settled=None):
        self.counts = Counter()
        return p17.pages_of(self.ayahs, leaves, settled or {}, self.counts)

    def test_letters(self):
        self.assertEqual(p17.letters("12. One (two) 3 -- it's"), ["one", "two", "its"])

    def test_an_ayah_starts_where_its_first_words_stand_together(self):
        a = self.ayahs
        # the first word of 1:2 also stands in a note at the foot of the page before
        leaves = [["title"], [*a[(1, 1)], "note", "and", "more"], ["head", *a[(1, 2)], *a[(1, 3)][:4]],
                  ["head", *a[(1, 3)][4:], *a[(2, 1)], *a[(2, 2)]]]
        pages, errors = self.pages(leaves, {(2, 1): 3})
        self.assertEqual((pages, errors), ({(1, 1): 1, (1, 2): 2, (1, 3): 2, (2, 1): 3, (2, 2): 3}, []))
        self.assertEqual((self.counts["ayahs by their own words"], self.counts["ayahs read by eye"]), (4, 1))

    def test_where_an_ayah_ends(self):
        ayahs, page = list(self.ayahs), []
        a = self.ayahs

        def ends(leaves, starts, settled=None):
            self.counts = Counter()
            words_ = [w for ws in leaves for w in ws]
            page[:] = [n for n, ws in enumerate(leaves) for _ in ws]
            return p17.ends_of(dict(zip(ayahs, starts)), p17.last_words(list(a.values()), words_), page, settled or {}, self.counts)

        head = [["title"], [*a[(1, 1)], "note"]]
        # 1:2 goes on by one word; 1:3 starts and ends on the last page, with a last word that the machine misread
        leaves = [*head, [*a[(1, 2)][:-1]], ["head", a[(1, 2)][-1], *a[(1, 3)], *a[(2, 1)], *a[(2, 2)]]]
        pages, errors = ends(leaves, (1, 2, 3, 3, 3))
        self.assertEqual((list(pages.values()), errors), ([1, 3, 3, 3, 3], []))
        self.assertEqual(self.counts["ayahs that go on to a later page"], 1)
        # its last word is on neither page: it is read by eye
        leaves[3][1] = "zz"
        pages, errors = ends(leaves, (1, 2, 3, 3, 3))
        self.assertEqual((pages.get((1, 2)), errors), (None, ["1:2: where it ends is not settled: 2 to 3"]))
        self.assertEqual(ends(leaves, (1, 2, 3, 3, 3), {(1, 2): 3})[0][(1, 2)], 3)
        self.assertIn("1 ayahs that the edition has not", ends(leaves, (1, 2, 3, 3, 3), {(1, 2): 3, (9, 9): 3})[1][0])

    def test_what_is_not_settled(self):
        a = self.ayahs
        leaves = [["title"], [*a[(1, 1)], *a[(1, 2)]], [*a[(1, 3)], "xx"], a[(2, 2)]]
        pages, errors = self.pages(leaves)
        self.assertNotIn((2, 1), pages)
        self.assertEqual(errors, ["2:1: its page is not settled: between 2 and 3"])
        self.assertIn("need no settling, first 1:1", self.pages(leaves, {(2, 1): 3, (1, 1): 1})[1][0])
        self.assertIn("2:2: on a page before", self.pages(leaves, {(2, 1): 9})[1][0])
        leaves[2:] = [[*a[(1, 3)], "xx", *a[(2, 2)]]]
        self.assertEqual(self.pages(leaves), ({(1, 1): 1, (1, 2): 1, (1, 3): 2, (2, 1): 2, (2, 2): 2}, []))


if __name__ == "__main__":
    unittest.main()
