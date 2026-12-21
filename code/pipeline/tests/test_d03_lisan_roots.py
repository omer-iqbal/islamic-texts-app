"""Tests for d03_lisan_roots.py: the keys of an entry's root as printed, the order of the rules, the
links for roots only the texts use, the checks, and the headings the import did not cut. Made-up
roots and text: no source text.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_d03*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import d03_lisan_roots as d  # noqa: E402

# Letters (escapes only: no Arabic in code): jim, zay, ra, dal, ayn, alif
J, Z, R, D, E, A = "\u062C", "\u0632", "\u0631", "\u062F", "\u0639", "\u0627"


class Keys(unittest.TestCase):
    def test_hamza_seats_and_maqsura(self):
        self.assertEqual(d.entry_keys(">tY", False), [("Aty", "exact")])
        self.assertEqual(d.entry_keys("br>", True), [("brA", "exact")])
        self.assertEqual(d.entry_keys("s<l", False), [("sAl", "exact")])

    def test_final_alif(self):
        self.assertEqual(d.entry_keys("dEA", False), [("dEw", "alif"), ("dEy", "alif")])
        self.assertEqual(d.entry_keys("ftA", True), [("ftA", "hamza_chapter")])

    def test_not_a_root(self):
        for root in ("HAl", "ASTbl", "Al|l", ""):
            self.assertEqual(d.entry_keys(root, False), [], root)

    def test_variants(self):
        self.assertEqual(d.weak_variant("rDw"), "rDy")
        self.assertEqual(d.weak_variant("smy"), "smw")
        self.assertIsNone(d.weak_variant("ktb"))
        self.assertEqual(d.reduplicated("zlzl"), "zll")
        self.assertIsNone(d.reduplicated("zlzm"))
        self.assertIsNone(d.reduplicated("llll"))

    def test_hamza_chapter(self):
        self.assertEqual(d.hamza_chapter(["b>", "ftA", "br>", "ktb"]), (0, 2))
        self.assertEqual(d.hamza_chapter(["ktb"]), (0, -1))


class Link(unittest.TestCase):
    ENTRIES = [("b>", "b>"), ("ftA", "ftA"), ("br>", "br>"),           # the hamza chapter
               ("ktb", "ktb"), ("ktb-2", "ktb"), ("zll", "zll"),
               ("Hmy", "Hmy"), ("HmA", "HmA"), ("dEA", "dEA"), ("rDy", "rDy"), ("HAl", "HAl")]

    def test_rows(self):
        rows, found = d.link(self.ENTRIES, {"ftA", "ktb", "Hmy", "Hmw", "dEw", "rDw", "zlzl", "jzr"})
        got = {(r["root_bw"], r["rank"], r["place"], r["rule"]) for r in rows}
        for row in [("ftA", 1, "ftA", "hamza_chapter"),
                    ("ktb", 1, "ktb", "exact"), ("ktb", 2, "ktb-2", "exact"),
                    ("Hmy", 1, "Hmy", "exact"),          # exact before alif: HmA is not linked to Hmy
                    ("Hmw", 1, "HmA", "alif"),
                    ("dEw", 1, "dEA", "alif"), ("dEy", 1, "dEA", "alif"),
                    ("rDw", 1, "rDy", "weak_variant"),
                    ("zlzl", 1, "zll", "reduplicated")]:
            self.assertIn(row, got)
        self.assertNotIn(("Hmy", 2, "HmA", "alif"), got)
        self.assertEqual(found["unlinked"], ["jzr"])
        self.assertEqual(found["no_key"], ["HAl"])
        self.assertEqual(d.check(rows, {p for p, _ in self.ENTRIES}), [])

    def test_check(self):
        rows = [{"root_bw": "ktb", "rank": 1, "place": "ktb", "rule": "exact"},
                {"root_bw": "ktb", "rank": 3, "place": "nope", "rule": "exact"},
                {"root_bw": "k>b", "rank": 1, "place": "ktb", "rule": "exact"}]
        errors = d.check(rows, {"ktb"})
        self.assertTrue(any("not an entry" in e for e in errors))
        self.assertTrue(any("ranks" in e for e in errors))
        self.assertTrue(any("not a QAC root key" in e for e in errors))

    def test_csv(self):
        b = d.csv_bytes([{"root_bw": "ktb", "rank": 1, "place": "ktb", "rule": "exact"}])
        self.assertEqual(b, b"root_bw,rank,place,rule\nktb,1,ktb,exact\n")


class Uncut(unittest.TestCase):
    def test_heading_inside_an_entry(self):
        records = [("jzE", f'{J}{Z}{E}: x\n<page n="4:133"/>y\n{J}{Z}{R}: z\n'),
                   ("jzr-not", f'{J}{Z}{D}: w\n')]          # a record's own heading is not counted
        self.assertEqual(d.uncut_headings(records, {"jzr", "jzd"}), {"jzr": ["4:133"]})


if __name__ == "__main__":
    unittest.main()
