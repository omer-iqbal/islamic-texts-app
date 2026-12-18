"""Tests for hc_place.py: brackets, the longest quoted run, number groups, placing a phrase,
chapter headings, and a tiny copy placed end to end.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_hc_place*"
"""

from __future__ import annotations

import sys
import unittest
from collections import defaultdict
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import hc_place as hp  # noqa: E402


def word(i: int) -> str:
    """A distinct three-letter word for each i (no waw or fa, so no wa-/fa- to strip)."""
    letters = [c for c in range(0x628, 0x63B) if c != 0x629]   # 18 letters, no ta marbuta
    return chr(letters[i % 18]) + chr(letters[(i // 18) % 18]) + chr(letters[(i // 324) % 18])


def ws(*ns: int) -> str:
    return " ".join(word(n) for n in ns)


QAWL = hp.from_buckwalter("qwlh")[0]
BAB = hp.from_buckwalter("bAb")[0]
WA = chr(0x648)


class Tokens(unittest.TestCase):
    def test_bracket_flags(self):
        toks = hp.tokens_of(f"{word(1)} ({word(2)} {word(3)}) {chr(0xAB)}{word(4)}{chr(0xBB)}")
        self.assertEqual([f for f, _ in toks], [word(n) for n in (1, 2, 3, 4)])
        self.assertEqual([fl for _, fl in toks], [0, hp.OPENS, hp.CLOSES, hp.OPENS | hp.CLOSES])

    def test_honorific_dropped(self):
        line = hp.from_buckwalter("qAl Alnby Sly Allh Elyh wslm")[0] + " " + word(5)
        self.assertEqual(len(hp.tokens_of(line)), 3)

    def test_ibn_one_spelling(self):
        self.assertEqual(hp.same_word(hp.from_buckwalter("Abn")[0]), hp.from_buckwalter("bn")[0])


class Prefix(unittest.TestCase):
    def test_longest_run_and_every_place(self):
        hw = [word(n) for n in (1, 2, 3, 9, 1, 2, 7, 1, 2, 3)]
        self.assertEqual(hp.longest_prefix(hw, [word(1), word(2), word(3), word(4)]), (3, [0, 7]))
        self.assertEqual(hp.longest_prefix(hw, [word(8)]), (0, []))

    def test_first_word_may_carry_wa(self):
        hw = [word(1) + word(1)[:1], word(2)]          # a four-letter word, then another
        self.assertEqual(hp.longest_prefix(hw, [WA + hw[0], word(2)]), (2, [0]))


class Groups(unittest.TestCase):
    def test_nearest_group_after_previous(self):
        order = {f"m:{i}": i for i in range(100)}
        keys = ["m:5", "m:6", "m:40", "m:41", "m:80"]
        self.assertEqual(hp.nearest_group(keys, order, 38), ["m:40", "m:41"])
        self.assertEqual(hp.nearest_group(keys, order, 0), ["m:5", "m:6"])


class Scheme(unittest.TestCase):
    def check(self, in_order, confirmed, control):
        return {"best_scheme": "print_number", "schemes": {"print_number": {
            "in_order": in_order, "confirmed": confirmed, "phrase_control": control}}}

    def test_trusted_by_share_or_over_control(self):
        self.assertEqual(hp.trusted_scheme(self.check(2033, 1830, 12)), "print_number")
        self.assertEqual(hp.trusted_scheme(self.check(2168, 861, 2)), "print_number")    # short glosses
        self.assertIsNone(hp.trusted_scheme(self.check(1769, 59, 65)))                  # chance
        self.assertIsNone(hp.trusted_scheme(self.check(400, 90, 0)))                    # too few
        self.assertIsNone(hp.trusted_scheme(None))


class Place(unittest.TestCase):
    words = {"x:1": [word(n) for n in (1, 2, 3, 1, 2)], "x:2": [word(n) for n in (7, 8, 9)]}
    order = {"x:1": 0, "x:2": 1}

    def test_one_place(self):
        r = hp.place([word(7), word(8), word(50)], ["x:1"], ["x:1", "x:2"], self.words, self.order, (-1, -1))
        self.assertEqual(r, ("phrase", "x:2", 0, 2))

    def test_several_places_next_in_order(self):
        r = hp.place([word(1), word(2)], ["x:1"], ["x:1", "x:2"], self.words, self.order, (0, 1))
        self.assertEqual(r, ("order", "x:1", 3, 2))
        r = hp.place([word(1), word(2)], ["x:1"], ["x:1", "x:2"], self.words, self.order, (-1, -1))
        self.assertEqual(r[:3], ("order", "x:1", 0))

    def test_one_word_only_once_in_the_context(self):
        r = hp.place([word(3), word(50)], ["x:1"], ["x:1", "x:2"], self.words, self.order, (-1, -1))
        self.assertEqual(r, ("one_word", "x:1", 2, 1))
        r = hp.place([word(9), word(50)], ["x:1"], ["x:1", "x:2"], self.words, self.order, (-1, -1))
        self.assertEqual(r[0], "none")    # one word, but in a neighbour


class FakePlacing(hp.Placing):
    """Collection 'x': hadith x:1..x:14, each ten words of its own, numbered by print_number."""

    def __init__(self):
        keys = [f"x:{i}" for i in range(1, 15)]
        self.keys = {"x": keys}
        self.folded = {k: [word(100 * i + j) for j in range(10)] for i, k in enumerate(keys, 1)}
        self.words = {k: [(w, w) for w in v] for k, v in self.folded.items()}
        self.pos = {k: list(range(1, 11)) for k in keys}
        self.part = {k: ["isnad"] * 3 + ["matn"] * 7 for k in keys}
        self.numbers = {"x": {"print_number": defaultdict(list, {i: [k] for i, k in enumerate(keys, 1)})}}
        self.chapter = {k: ("x", 1 + (i - 1) // 7) for i, k in enumerate(keys, 1)}
        self.chapter_words = {("x", 1): [BAB, word(5000), word(5001)], ("x", 2): [BAB, word(5600)]}
        self._index = {}
        self._phrases = {}


class PlaceCopy(unittest.TestCase):
    def test_end_to_end(self):
        ours = FakePlacing()
        lines = [("1 - " + ws(*range(100, 110)), 1),                 # x:1 numbered and printed
                 (f"{QAWL} {ws(101, 102, 9999)}", 1),               # its words 2-3
                 (f"{QAWL} {ws(305, 306)}", 1),                     # x:3's words, a neighbour
                 (f"{QAWL} {BAB} {ws(5000, 5001)}", 1),             # the chapter heading
                 (f"{QAWL} {ws(9990, 9991)}", 2),                   # not found
                 (f"({ws(107, 108)}) {ws(9992)}", 2),               # a bracket of x:1's words
                 (f"({ws(9993, 9994)})", 2),                        # a bracket of other words: not counted
                 ("2 - " + ws(9995, 9996), 2)]                      # x:2 named, nothing placed
        folded, flags, pages, starts = hp.copy_tokens(lines)
        r, detail = hp.place_against("x", folded, flags, pages, starts, "print_number", ours)
        c = r["counts"]
        self.assertEqual((c["qawl"], c["bracket"]), (4, 1))
        self.assertEqual((c["qawl_phrase_own"], c["qawl_phrase_neighbour"], c["qawl_chapter"], c["qawl_none"]),
                         (1, 1, 1, 1))
        self.assertEqual(c["bracket_phrase_own"], 1)
        self.assertEqual(r["outcome"], {"phrase_own": 1, "phrase_neighbour": 1, "context_only": 1, "nothing": 11,
                                        "nothing_chapter_commented": 4})
        self.assertEqual(r["uncommented"][:2], ["x:4", "x:5"])
        self.assertEqual((r["isnad_words"], r["matn_words"]), (2, 4))
        first = detail[0]
        self.assertEqual(first[4:9], ("x:1", 2, 3, 2, "phrase"))
        self.assertEqual([d[8] for d in detail], ["phrase", "phrase", "chapter", "none", "phrase"])


class Shortlist(unittest.TestCase):
    def test_every_shortlisted_copy_is_a_downloaded_copy_of_that_work(self):
        import csv
        from hc_download import COPIES_CSV, read_copies
        copies = {r["copy"]: r for r in read_copies(COPIES_CSV)}
        path = COPIES_CSV.parent / "hadith_commentary_shortlist.csv"
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
        self.assertTrue(rows)
        for r in rows:
            c = copies.get(r["copy"])
            self.assertIsNotNone(c, r["copy"])
            self.assertEqual((c["work"], c["collection"]), (r["work"], r["collection"]), r["copy"])
            self.assertIn(r["tier"], ("1", "2"))
            self.assertTrue(r["edition_id"] and r["print"], r["copy"])
        for col in ("rank", "copy", "edition_id", "work"):
            self.assertEqual(len({r[col] for r in rows}), len(rows), col)
        self.assertEqual([int(r["rank"]) for r in rows], list(range(1, len(rows) + 1)))
        self.assertTrue(all(r["tier"] == "1" for r in rows[:8]))


if __name__ == "__main__":
    unittest.main()
