"""Tests for hc_link.py: when the text agrees, the outcomes, numbers between confirmed records,
the text printed before its number, and a tiny copy linked end to end.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_hc_link*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import hc_link as hl  # noqa: E402
from test_hc_place import QAWL, FakePlacing, word, ws  # noqa: E402


class Deciding(unittest.TestCase):
    def test_agrees_by_print_or_by_two_phrases_one_long(self):
        self.assertTrue(hl.agrees(0.5, 0, 0))
        self.assertTrue(hl.agrees(0.0, 2, 1))
        self.assertFalse(hl.agrees(0.49, 2, 0))       # two short phrases happen by chance
        self.assertFalse(hl.agrees(0.0, 1, 1))

    def test_outcomes(self):
        none = (0.0, 0, 0)
        self.assertEqual(hl.classify(True, (0.9, 0, 0), none), "number_text")
        self.assertEqual(hl.classify(False, (0.9, 0, 0), none), "text")
        self.assertEqual(hl.classify(True, none, (0.8, 0, 0)), "conflict")
        self.assertEqual(hl.classify(True, none, none), "number")
        self.assertEqual(hl.classify(False, (0.3, 0, 0), none), "weak")

    def test_number_between_confirmed(self):
        got = hl.upgrade_between(["number_text", "number", "number_text", "number", "number", "number_text"])
        self.assertEqual(got, ["number_text", "number_neighbours", "number_text", "number", "number", "number_text"])

    def test_best_outcome_per_hadith(self):
        recs = [{"keys": ["x:1"], "outcome": "number"}, {"keys": ["x:1", "x:2"], "outcome": "number_text"},
                {"keys": ["x:3"], "outcome": "conflict"}]
        self.assertEqual(hl.best_per_hadith(recs), {"x:1": "number_text", "x:2": "number_text", "x:3": "conflict"})

    def test_text_before_its_number(self):
        recs = [{"start": 0, "keys": ["x:1"]}, {"start": 100, "keys": ["x:2"]}, {"start": 200, "keys": ["x:3"]}]
        hl.move_back(recs, {"x:1": 5, "x:2": 80, "x:3": 70})
        self.assertEqual([r["start"] for r in recs], [0, 80, 200])   # x:3's text is before x:2's: not moved
        self.assertTrue(recs[1].get("text_before_number"))


def filler(start: int, n: int) -> str:
    return ws(*range(start, start + n))


class LinkCopy(unittest.TestCase):
    def test_end_to_end(self):
        ours = FakePlacing()
        lines = [("1 - " + ws(*range(100, 110)), 1),                         # x:1 numbered and printed
                 ("2 - " + filler(3000, 5), 1),                              # x:2: the number alone
                 ("3 - " + ws(*range(300, 310)), 2),                         # x:3
                 (ws(*range(500, 510)), 2),                                  # x:5 after it, no number
                 ("4 - " + ws(*range(600, 610)), 2),                         # x:4's number, x:6's text
                 (ws(*range(800, 810)), 3),                                  # x:8's text, then its number
                 ("8 - " + filler(3010, 210), 3),
                 ("10 - " + f"{QAWL} {ws(1001, 1002, 1003)} {QAWL} {ws(1005, 1006)} " + filler(3300, 210), 4),
                 (ws(*range(1200, 1210)), 5)]                                # x:12 printed, no number
        folded, flags, pages, starts = hl.copy_tokens(lines)
        gs = hl.grams(folded)
        r, records = hl.link_against("x", folded, flags, gs, starts, "print_number", ours)
        self.assertEqual([(x["keys"], x["outcome"]) for x in records],
                         [(["x:1"], "number_text"), (["x:2"], "number_neighbours"), (["x:3"], "number_text"),
                          (["x:5"], "text"), (["x:4"], "conflict"), (["x:8"], "number_text"), (["x:10"], "number_text"),
                          (["x:12"], "text")])
        self.assertEqual(records[4]["other_key"], "x:6")
        self.assertTrue(records[5].get("text_before_number"))
        self.assertEqual(records[6]["own"][1:], (2, 1))
        self.assertEqual(r["by_hadith"]["unlinked"], 6)
        self.assertEqual(r["by_hadith"]["unlinked_printed"], 1)                 # x:6
        self.assertEqual(r["text_before_number"], 1)
        self.assertEqual(r["control"], {"records": 8, "agrees": 0, "by_print": 0})

    def test_a_numbered_list_in_the_editors_introduction_is_no_hadith(self):
        ours = FakePlacing()
        intro = [(f"{n} - " + filler(4000 + 20 * n, 8), 1) for n in (1, 2, 3)] + [(ws(*range(100, 110)), 1)]
        # The commentary's own numbers miss one, so the list's make the longer run.
        text = [("1 - " + ws(*range(100, 110)), 2), ("3 - " + ws(*range(300, 310)), 3), ("10 - " + filler(3000, 5), 3)]
        folded, flags, pages, starts = hl.copy_tokens(intro + text)
        gs = hl.grams(folded)

        def linked(begin):
            _r, records = hl.link_against("x", folded, flags, gs, starts, "print_number", ours, begin)
            return [(x["keys"], x["outcome"], pages[x["start"]]) for x in records]

        begin = hl.text_from(pages, {"1:5": 1, "1:9": 2, "1:10": 3}, "1:9")
        self.assertEqual(linked(begin), [(["x:1"], "number_text", 2), (["x:3"], "number_text", 3),
                                         (["x:10"], "number", 3)])
        self.assertIn(1, [page for _k, _o, page in linked(0)], "without it, the list is taken for the hadith")

    def test_where_the_authors_text_begins(self):
        self.assertEqual(hl.text_from([1, 1, 2], {"1:5": 1, "1:9": 2}, ""), 0)
        self.assertEqual(hl.text_from([1, 1, 2], {"1:5": 1, "1:9": 2}, "1:9"), 2)
        with self.assertRaises(ValueError):
            hl.text_from([1], {"1:5": 1}, "1:7")
        self.assertEqual(hl.first_page_ids({7: ("1", "9"), 6: ("1", "9"), 8: ("2", "1")}), {"1:9": 6, "2:1": 8})
        self.assertEqual({k: hl.shortlist_row("shamela4-8254")[k] for k in ("numbers_from", "layout")},
                         {"numbers_from": "1:291", "layout": "apart"})
        self.assertEqual(hl.shortlist_row("shamela4-1455")["numbers_from"], "")
        self.assertEqual(hl.shortlist_row("not shortlisted")["layout"], "")


if __name__ == "__main__":
    unittest.main()
