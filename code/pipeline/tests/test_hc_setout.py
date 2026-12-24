"""Tests for hc_setout.py: a print that gives a chapter's hadith first and then the commentary on each. The
hadith and the commentary are made-up words (test_hc_place's collection x:1..x:14)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import hc_import as hi  # noqa: E402
import hc_link as hl  # noqa: E402
import hc_setout as hs  # noqa: E402
from test_hc_place import BAB, FakePlacing, ws  # noqa: E402


def text(i: int) -> str:
    """Hadith x:i as the copy prints it."""
    return ws(*range(100 * i, 100 * i + 10))


def quotes(i: int) -> str:
    """Commentary on x:i: two of its phrases in brackets, among other words."""
    return f"({ws(100 * i, 100 * i + 1, 100 * i + 2)}) {ws(4001, 4002)} ({ws(100 * i + 5, 100 * i + 6)}) {ws(4003 + i)}"


STAR = "* * *"


class SetOut(unittest.TestCase):
    def build(self, lines: list[str], begin: int = 0):
        """({number: (first line, first line of its text apart or None)}, the lines of the texts apart)."""
        self.lines = [(line, 1) for line in lines]
        folded, flags, _pages, starts = hl.copy_tokens(self.lines)
        self.args = (folded, flags, hl.grams(folded), starts)
        records, matns = hs.build("x", self.lines, folded, flags, self.args[2], "print_number", FakePlacing(), begin)
        self.records, self.matns = records, matns
        at, tokens = {}, 0
        for i, line in enumerate(lines):
            if hs.tokens_of(line):          # a line without a word shares its token with the next
                at[tokens] = i
            tokens += len(hs.tokens_of(line))
        return ({r["number"]: (at[r["start"]], None if r["matn"] is None else at[r["matn"]]) for r in records},
                sorted(at[m["start"]] for m in matns))

    def test_a_chapter_of_several_hadith(self):
        got, apart = self.build([
            "1 - " + text(1), "2 - " + text(2), STAR, f"{BAB} {ws(5000)}",
            "[1] " + quotes(1), "[2] " + quotes(2)])
        # 1's commentary starts where the hadith end (the heading given again), 2's at its number
        self.assertEqual(got, {1: (3, 0), 2: (5, 1)})
        self.assertEqual(apart, [0, 1])

    def test_a_chapter_of_one_hadith_stays_one_record(self):
        got, apart = self.build(["1 - " + text(1), STAR, f"{BAB} {ws(5000)}", "[1] " + quotes(1),
                                 "2 - " + text(2), STAR, "[2] " + quotes(2)])
        self.assertEqual((got, apart), ({1: (0, None), 2: (4, None)}, []))

    def test_a_hadith_without_a_commentary_of_its_number_is_its_text(self):
        got, apart = self.build(["1 - " + text(1), "2 - " + text(2), "3 - " + text(3), STAR,
                                 "[1] " + quotes(1), "[3] " + quotes(3)])
        self.assertEqual((got, apart), ({1: (4, 0), 2: (1, None), 3: (5, 2)}, [0, 2]))

    def test_a_numbered_list_in_the_commentary_is_no_hadith(self):
        got, _ = self.build(["1 - " + text(1), "2 - " + text(2), "3 - " + text(3), STAR, "[1] " + quotes(1),
                             "1 - " + ws(4100), "2 - " + ws(4101), "[2] " + quotes(2), "[3] " + quotes(3)])
        self.assertEqual(got, {1: (4, 0), 2: (7, 1), 3: (8, 2)})

    def test_a_misprinted_number_is_settled_by_the_text(self):
        lines = ["1 - " + text(1), "12 - " + text(2), "3 - " + text(3), "4 - " + text(4), STAR,
                 "[1] " + quotes(1), "[2] " + quotes(2), "[13] " + quotes(3), "[4] " + quotes(4)]
        got, apart = self.build(lines)
        self.assertEqual((got, apart), ({1: (5, 0), 2: (6, 1), 3: (7, 2), 4: (8, 3)}, [0, 1, 2, 3]))
        self.assertEqual([r["number"] for r in self.records if not r["numbered"]], [3], "found by its text")
        # The same numbers on words that are no hadith of ours are left where they stand.
        lines[7] = "[13] " + ws(*range(4200, 4212))
        self.assertEqual(self.build(lines)[0][3], (2, None))

    def test_a_hadith_out_of_the_numbers_order(self):
        got, _ = self.build(["1 - " + text(1), STAR, "[1] " + quotes(1), "4 - " + text(4), "5 - " + text(5), STAR,
                             "[4] " + quotes(4), "[5] " + quotes(5), "2 - " + text(2), "3 - " + text(3), STAR,
                             "[2] " + ws(4300, 4301), "[3] " + quotes(3), "6 - " + text(6), STAR, "[6] " + quotes(6)])
        # 2's commentary quotes too little of it, but stands in the chapter that gives its text
        self.assertEqual(got, {1: (0, None), 4: (6, 3), 5: (7, 4), 2: (11, 8), 3: (12, 9), 6: (13, None)})

    def test_numbers_in_brackets_or_in_parts(self):
        got, _ = self.build([f"[1]- {text(1)}", "2/ 1 - " + text(2), "2/ 2 - " + ws(4400), STAR,
                             "[1] " + quotes(1), "[2/ 1] " + quotes(2), "[2/ 2] " + ws(4401)])
        self.assertEqual(got, {1: (4, 0), 2: (5, 1)})

    def test_a_number_printed_twice_the_second_for_the_next_hadith(self):
        got, _ = self.build(["1 - " + text(1), "2 - " + text(2), "2 - " + text(3), "3 - " + ws(4700, 4701), STAR,
                             "[1] " + quotes(1), "[2] " + quotes(2), "[3] " + quotes(3)])
        self.assertEqual(got, {1: (5, 0), 2: (6, 1), 3: (7, 2)})

    def test_a_hadith_in_parts_starts_at_the_first_even_when_the_second_is_ours(self):
        got, _ = self.build(["1 - " + text(1), "2/ 1 - " + ws(4800, 4801), "2/ 2 - " + text(2), STAR,
                             "[1] " + quotes(1), "[2] " + quotes(2)])
        self.assertEqual(got, {1: (4, 0), 2: (5, 1)})

    def test_nothing_before_the_authors_text_counts(self):
        intro = ["1 - " + ws(4500), "2 - " + ws(4501)]
        begin = sum(len(hs.tokens_of(x)) for x in intro)
        got, _ = self.build(intro + ["1 - " + text(1), STAR, "[1] " + quotes(1)], begin)
        self.assertEqual(got, {1: (2, None)})

    def test_the_text_apart_is_evidence_and_both_are_cut_at_their_lines(self):
        self.build(["1 - " + text(1), "2 - " + text(2), STAR, f"{BAB} {ws(5000)}",
                    "[1] " + ws(4600, 4601, 4602), "[2] " + quotes(2)])
        folded, flags, gs, starts = self.args
        _res, records = hl.link_against("x", folded, flags, gs, starts, "print_number", FakePlacing(), 0, self.records)
        # 1's commentary quotes nothing: its hadith's text, shown with it, says which hadith it is on
        self.assertEqual([(r["keys"], r["outcome"]) for r in records],
                         [(["x:1"], "number_text"), (["x:2"], "number_text")])
        pages = [{"part": "1", "page_num": 7, "page_id": 1, "body": "\r".join(line for line, _ in self.lines)}]
        lines = hi.page_lines(pages)
        cuts, links, _n = hi.hadith_cuts(pages, lines, records, starts, self.matns)
        segs = hi.segments(pages, hi.merge_cuts(cuts)[0])
        words = {place: t.replace('<page n="1:7"/>', "").strip().split("\n") for place, _i, t in segs}
        source = [line for line, _ in self.lines]
        self.assertEqual(words, {"matn:1": source[:1], "matn:2": source[1:2], "1": source[2:5], "2": source[5:]})
        self.assertEqual("".join(t for _p, _i, t in segs).replace('<page n="1:7"/>', ""), "\n".join(source))
        self.assertEqual((links["matn:2"]["linked_by"], links["matn:2"]["hadith_key"]), ("matn", "x:2"))


if __name__ == "__main__":
    unittest.main()
