"""Tests for hadith_shamela.py: the hadith numbers of a print whose base is Shamela 4's copy, their keys, and the
pinned check against the print's scan. The texts are made up."""

from __future__ import annotations

import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hadith_shamela as hs  # noqa: E402

QAL, AN, NAFI = "\u0642\u0627\u0644", "\u0639\u0646", "\u0646\u0627\u0641\u0639"
MIM, ALIF, BA = "\u0645", "\u0623", "\u0628"


def text(*lines: str) -> hs.Text:
    return hs.Text(list(lines))


def keys(t: hs.Text, start: str = "1:1") -> list[tuple[str, str]]:
    got, _ = hs.numbers(t, start, Counter())
    return [(x.place, x.how) for x in got]


class Numbers(unittest.TestCase):
    def test_the_sequence(self):
        t = text('<page n="1:1"/>', f"1 - {QAL} {AN}", f"2 - {AN} 7 - {NAFI}", f"{QAL} 3 - {NAFI}")
        # 7 inside a line is not the next number: not a hadith's; 3 inside a line is
        self.assertEqual(keys(t), [("1", "next"), ("2", "next"), ("3", "next")])

    def test_before_the_start_page_nothing_counts(self):
        t = text('<page n="1:1"/>', f"5 - {QAL}", '<page n="1:2"/>', f"1 - {AN}")
        self.assertEqual(keys(t, "1:2"), [("1", "next")])

    def test_a_gap_a_repeat_and_a_misprint(self):
        t = text('<page n="1:1"/>', f"1 - {QAL}", f"3 - {AN}", f"3 - {NAFI}", f"9 - {QAL}", f"5 - {AN}",
                 f"6 - {NAFI}")
        # 3 after 1: a gap; 3 again: N-2; 9 where 5 and 6 follow: a misprint, keyed 4
        self.assertEqual(keys(t), [("1", "next"), ("3", "skip"), ("3-2", "again"), ("4", "misprint"),
                                   ("5", "next"), ("6", "next")])

    def test_mim_parts_letters_and_two_numbers(self):
        t = text('<page n="1:1"/>', f"1 - {QAL}", f"1 {MIM} - {AN}", f"1 {MIM} 2 - {NAFI}",
                 f"2/ 1 - {QAL}", f"2/ 2 - {AN}", f"3/ {ALIF} - {NAFI}", f"3/ {BA} - {QAL}",
                 f"4 \u0648 5 - {AN}", f"6 - {NAFI}")
        self.assertEqual(keys(t), [("1", "next"), ("1m", "mim"), ("1m2", "mim"), ("2/1", "part"), ("2/2", "part"),
                                   ("3/a", "part"), ("3/b", "part"), ("4", "next"), ("6", "next")])
        got, _ = hs.numbers(t, "1:1", Counter())
        self.assertEqual(got[7].n2, 5)

    def test_a_part_whose_number_is_left_out_as_dots(self):
        # Ahmad's appendix to Musnad al-Ansar: "24009/ 1 -", then ". . / 2 -", "\u00b0. . . / 3 -" (a mark first)
        t = text('<page n="1:1"/>', f"1 - {QAL}", f"2/ 1 - {AN}", f". . / 2 - {NAFI}", f"\u00b0. . . / 3 - {QAL}",
                 f". . / 5 - {AN}", f"3 - {NAFI}")
        # / 5 after / 3 is not the next part: not a hadith's number
        self.assertEqual(keys(t), [("1", "next"), ("2/1", "part"), ("2/2", "part"), ("2/3", "part"), ("3", "next")])

    def test_a_part_typed_again_is_the_next_part(self):
        # Ahmad 15414: the copy types "15414/ 1" twice; the print has 15414/1 and 15414/2
        t = text('<page n="1:1"/>', f"1 - {QAL}", f"2/ 1 - {AN}", f"2/ 1 - {NAFI}", f"3 - {QAL}")
        self.assertEqual(keys(t), [("1", "next"), ("2/1", "part"), ("2/2", "part misprint"), ("3", "next")])


class PrintCheck(unittest.TestCase):
    def setUp(self):
        self.t = text('<page n="1:5"/>', f"1 - {QAL}", '<page n="1:6"/>', f"3 - {AN}",
                      f"{NAFI} \u2997\u0667\u2998 {QAL}", f"3 - {NAFI}")
        self.got, _ = hs.numbers(self.t, "1:5", Counter())

    def test_the_page_follows_page_turns_inside_a_record(self):
        self.assertEqual(hs.page_at(self.t, 1), "1:5")
        self.assertEqual(hs.page_at(self.t, 3), "1:6")
        self.assertEqual(hs.page_at(self.t, 5), "1:7")

    def test_the_odd_ones(self):
        self.assertEqual(hs.odd_ones(self.t, self.got), {"3": ("skip", "1:6", "3"), "3-2": ("again", "1:7", "3")})

    def test_agreeing_with_the_pinned_check_and_differing(self):
        pinned = {"3": ("skip", "1:6", "3", "print"), "3-2": ("again", "1:7", "3", "print")}
        old = dict(hs.PRINT_CHECK)
        try:
            hs.PRINT_CHECK["made-up"] = pinned
            self.assertEqual(hs.check_print("made-up", self.t, self.got), [])
            hs.PRINT_CHECK["made-up"] = dict(pinned, **{"3-2": ("again", "1:8", "3", "print")})
            self.assertEqual(len(hs.check_print("made-up", self.t, self.got)), 1)
            hs.PRINT_CHECK["made-up"] = {"3": pinned["3"]}
            self.assertIn("not in the scan check", hs.check_print("made-up", self.t, self.got)[0])
            hs.PRINT_CHECK["made-up"] = dict(pinned, **{"9": ("skip", "1:9", "9", "print")})
            self.assertIn("not found", hs.check_print("made-up", self.t, self.got)[0])
        finally:
            hs.PRINT_CHECK.clear()
            hs.PRINT_CHECK.update(old)


class Read(unittest.TestCase):
    def test_the_volumes_are_one_text(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "vol-01.md").write_bytes(f'<page n="1:1"/>\n1 - {QAL}\n'.encode("utf-8"))
            (Path(d) / "vol-02.md").write_bytes(f'<page n="2:1"/>\n2 - {AN}\n'.encode("utf-8"))
            (Path(d) / "vol-01-editor.md").write_bytes(b"x\n")
            t = hs.read(Path(d))
            self.assertEqual(len(t.lines), 4)
            self.assertEqual([f for f, _ in t.files], ["vol-01.md", "vol-02.md"])

    def test_our_tags_are_read_past(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "vol-01.md").write_bytes(f'<page n="1:1"/>\n<hadith n="1">\n1 - {QAL}\n</hadith>\n'.encode("utf-8"))
            self.assertEqual(hs.read(Path(d)).lines, ['<page n="1:1"/>', f"1 - {QAL}"])


if __name__ == "__main__":
    unittest.main()
