"""Tests for hadith_number_check.py: which hadith are disputed, when a record's text lands on a hadith, the
numbers before and after it, the verdict, a group's decision, al-Minhaj's records and the copy's note.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_hadith_number_check*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hadith_number_check as nc  # noqa: E402


class Disputed(unittest.TestCase):
    def test_all_the_same_is_not_disputed(self):
        self.assertIsNone(nc.disputed(12, 12, {12}))
        self.assertIsNone(nc.disputed(12, 12, set()))
        self.assertIsNone(nc.disputed(None, None, {12}))

    def test_classes(self):
        self.assertEqual(nc.disputed(12, 21, {21}), "changed")
        self.assertEqual(nc.disputed(None, 21, {21}), "lost")
        self.assertEqual(nc.disputed(12, 12, {13}), "same_sunnah_other")
        self.assertEqual(nc.disputed(12, None, {13}), "gained_other")
        self.assertEqual(nc.disputed(12, None, set()), "gained_no_sunnah")
        self.assertIsNone(nc.disputed(12, None, {12}))


class Evidence(unittest.TestCase):
    def test_lands(self):
        self.assertTrue(nc.lands(0.1, 0))
        self.assertTrue(nc.lands(0.0, 2))
        self.assertTrue(nc.lands(0.05, 1))
        self.assertFalse(nc.lands(0.04, 1))
        self.assertFalse(nc.lands(0.09, 0))

    def test_bounds_pass_over_a_cross_reference(self):
        # 821, [disputed], 823, then 154 (a cross-reference), 824
        agreed = [820, 821, None, 823, 154, 824, 825]
        self.assertEqual(nc.bounds(2, agreed), (821, 823))
        self.assertEqual(nc.bounds(4, agreed), (823, 824))
        self.assertEqual(nc.bounds(0, agreed), (None, 821))

    def test_fits(self):
        self.assertTrue(nc.fits(822, 821, 823))
        self.assertFalse(nc.fits(722, 821, 823))
        self.assertIsNone(nc.fits(822, None, 823))
        self.assertIsNone(nc.fits(822, 821, 900))      # too far apart to say


class Decide(unittest.TestCase):
    def test_the_text_decides(self):
        self.assertEqual(nc.decide(722, 822, {822}, {822}, {722: False, 822: True}, set())[:2], ("minhaj", 822))

    def test_the_text_and_the_order_disagree(self):
        self.assertEqual(nc.decide(2121, 2161, {2121}, {2121}, {2121: False, 2161: True}, set())[0], "doubtful")

    def test_two_records_land(self):
        self.assertEqual(nc.decide(2121, 2161, {2121}, {2121, 2161}, {2121: False, 2161: True}, set())[0], "doubtful")

    def test_the_order_with_the_openiti_copy_and_sunnah_com(self):
        self.assertEqual(nc.decide(4575, 2575, {2575}, set(), {4575: False, 2575: True}, {4575})[:2], ("order", 2575))
        # sunnah.com without it: not enough
        self.assertEqual(nc.decide(4575, 2575, set(), set(), {4575: False, 2575: True}, set())[0], "doubtful")

    def test_both_fit_and_the_copy_lacks_one(self):
        self.assertEqual(nc.decide(960, 961, {961}, set(), {960: True, 961: True}, {961})[:2], ("gap", 961))
        self.assertEqual(nc.decide(1992, 1993, {1993}, set(), {1992: True, 1993: True}, set())[0], "doubtful")

    def test_the_copy_is_right(self):
        self.assertEqual(nc.decide(274, 247, {274}, set(), {274: True, 247: False}, set())[:2], ("copy", 274))

    def test_no_number_in_the_copy(self):
        self.assertEqual(nc.decide(None, 1869, {1869}, set(), {1869: True}, set())[:2], ("order", 1869))


class SameGroup(unittest.TestCase):
    def row(self, place, v, number=None, t=1437, o=1427):
        return {"key": f"m:{place}", "place": place, "cls": "changed", "t": t, "o": o, "v": v, "number": number,
                "why": ""}

    def test_a_doubtful_chain_takes_its_groups_number(self):
        rows = [self.row(1, "minhaj", 1427), self.row(2, "doubtful"), self.row(3, "doubtful"),
                self.row(5, "doubtful")]                       # not next to them
        nc.same_group(rows)
        self.assertEqual([(r["v"], r["number"]) for r in rows],
                         [("minhaj", 1427), ("group", 1427), ("group", 1427), ("doubtful", None)])

    def test_not_when_the_group_disagrees_or_differs(self):
        rows = [self.row(1, "minhaj", 1427), self.row(2, "order", 1428), self.row(3, "doubtful")]
        nc.same_group(rows)
        self.assertEqual(rows[2]["v"], "doubtful")
        rows = [self.row(1, "minhaj", 1427), self.row(2, "doubtful", t=1992, o=1993)]
        nc.same_group(rows)
        self.assertEqual(rows[1]["v"], "doubtful")


class Records(unittest.TestCase):
    def test_a_record_ends_at_the_next_number_of_the_run(self):
        starts = [(0, 10), (50, 11), (70, 3), (90, 12)]
        main = [(0, 10), (50, 11), (90, 12)]
        r = nc.records_of(starts, main, 120)
        self.assertEqual(r[10], [(0, 50)])
        self.assertEqual(r[11], [(50, 90)])
        self.assertEqual(r[3], [(70, 90)])      # out of order: kept, to its next in-order start
        self.assertEqual(r[12], [(90, 120)])

    def test_a_number_printed_twice_has_two_records(self):
        r = nc.records_of([(0, 5), (40, 5)], [(0, 5)], 60)
        self.assertEqual(r[5], [(0, 60), (40, 60)])


class CopyNote(unittest.TestCase):
    def test_notes(self):
        self.assertEqual(nc.copy_note("muslim:5496", 4575, "4:1993"), "Shamela's copy and the print (p. 4:1993)")
        self.assertEqual(nc.copy_note("muslim:5607", 2602, "4:2023"), "Shamela's copy; the print has 2620 (p. 4:2023)")
        self.assertEqual(nc.copy_note("muslim:5607", 2602, "4:2024"), "Shamela's copy")    # not the page read
        self.assertEqual(nc.copy_note("muslim:1556", None, "2:600"), "Shamela's copy, in a form the app does not read")
        self.assertEqual(nc.copy_note("muslim:3966", None, "3:1500"), "Shamela's copy gives no number here")

    def test_notes_from_the_scans_read_to_settle_them(self):
        # the print's own slip, kept beside the right number; the print's number said in "by", not twice
        self.assertEqual(nc.copy_note("muslim:3614", 1689, "3:1311"), "Shamela's copy and the print (p. 3:1311)")
        self.assertEqual(nc.copy_note("muslim:1085", 562, "1:394"), "Shamela's copy")
        self.assertEqual(nc.copy_note("muslim:575", 247, "1:231"), "Shamela's copy")


class Read(unittest.TestCase):
    def test_each_reading_is_complete(self):
        for key, (page, printed, number, by) in nc.READ.items():
            self.assertRegex(key, r"^muslim:\d+$")
            self.assertRegex(page, r"^[1-4]:\d+$")
            self.assertTrue(printed == "(...)" or printed.isdigit(), key)
            self.assertTrue(0 < number <= nc.MAX_NUMBER, key)
            self.assertIn(f"p. {page}", by, key)

    def test_a_gap_names_its_neighbours(self):
        self.assertIn("between 1172 and 1174", nc.READ["muslim:2296"][3])
        self.assertEqual({nc.READ[f"muslim:{k}"][2] for k in range(2039, 2044)}, {1065})


class MayWrite(unittest.TestCase):
    def test_written_once(self):
        self.assertTrue(nc.may_write(None, "a\nb\n", False))
        self.assertTrue(nc.may_write("a\nb\n", "a\nb\n", False))
        self.assertFalse(nc.may_write("a\nb\n", "a\nb\nc\n", False))

    def test_add_keeps_every_row(self):
        self.assertTrue(nc.may_write("h\na\nc\n", "h\na\nb\nc\n", True))
        self.assertFalse(nc.may_write("h\na\nc\n", "h\na\nb\n", True))     # c dropped
        self.assertFalse(nc.may_write("h\na\n", "h\nA\nb\n", True))         # a changed


if __name__ == "__main__":
    unittest.main()
