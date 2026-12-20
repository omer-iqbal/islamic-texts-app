"""Tests for t02_tafsir_db.py: passage keys, pages, ayah links and margins.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_t02_tafsir*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import t02_tafsir_db as t2  # noqa: E402
from t01_tafsir_import import write_records  # noqa: E402


class Keys(unittest.TestCase):
    def test_places(self):
        self.assertEqual(t2.parse_place("intro"), (0, 0, 0, "work_intro"))
        self.assertEqual(t2.parse_place("2:intro"), (2, 0, 0, "surah_intro"))
        self.assertEqual(t2.parse_place("2:ending"), (2, 0, 0, "surah_ending"))
        self.assertEqual(t2.parse_place("2:5"), (2, 5, 5, "ayahs"))
        self.assertEqual(t2.parse_place("2:1-5"), (2, 1, 5, "ayahs"))
        self.assertEqual(t2.parse_place("24:62#2"), (24, 62, 62, "ayahs"))
        for bad in ("margin:1:2", "2:0"):
            with self.assertRaises(ValueError):
                t2.parse_place(bad)


class Passages(unittest.TestCase):
    FILES = [
        ("000.md", write_records([("intro", '<page n="1:1"/>opening')])),
        ("001.md", write_records([("1:1-2", 'a<page n="1:2"/>b<page n="1:3"/>c'), ("1:3", "d"),
                                  ("1:4", '<page n="1:4"/>e')])),
    ]

    def test_rows_keep_the_text_and_find_the_pages(self):
        rows = t2.passage_rows("x", self.FILES)
        self.assertEqual([(r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[9]) for r in rows], [
            ("intro", 1, 0, 0, 0, "1:1", "1:1", "work_intro"),
            ("1:1-2", 2, 1, 1, 2, "1:1", "1:3", "ayahs"),   # starts on the page before its first marker
            ("1:3", 3, 1, 3, 3, "1:3", "1:3", "ayahs"),
            ("1:4", 4, 1, 4, 4, "1:4", "1:4", "ayahs"),     # starts with its own marker
        ])
        self.assertEqual(rows[1][8], 'a<page n="1:2"/>b<page n="1:3"/>c')

    def test_ayah_links_in_range_and_nearby(self):
        rows = t2.passage_rows("x", self.FILES)
        rows = [r for r in rows if r[1] != "1:3"]   # ayah 3 has no passage now
        ayahs = [(1, 1), (1, 2), (1, 3), (1, 4), (2, 1)]
        links = t2.ayah_links("x", rows, ayahs)
        self.assertEqual([(r[1], r[2], r[3], r[4]) for r in links], [
            (1, 1, "1:1-2", "passage"), (1, 2, "1:1-2", "passage"), (1, 3, "1:1-2", "nearby"),
            (1, 4, "1:4", "passage")])   # surah 2 has no passage: not linked

    def test_at_a_surahs_start_the_passage_after(self):
        rows = [("x", "1:intro", 1, 1, 0, 0, None, None, "t", "surah_intro"),
                ("x", "1:2-3", 2, 1, 2, 3, None, None, "t", "ayahs")]
        links = t2.ayah_links("x", rows, [(1, 1), (1, 2), (1, 3)])
        self.assertEqual(links[0][3:], ("1:2-3", "nearby"))

    def test_an_ayah_in_two_passages_links_both(self):
        rows = [("x", "1:1-2", 1, 1, 1, 2, None, None, "t", "ayahs"), ("x", "1:2-3", 2, 1, 2, 3, None, None, "t", "ayahs")]
        links = t2.ayah_links("x", rows, [(1, 2)])
        self.assertEqual([r[3] for r in links], ["1:1-2", "1:2-3"])


class Margins(unittest.TestCase):
    def test_margin_rows(self):
        files = [("vol-01-margin.md", write_records([("margin:1:5", "n1"), ("margin:1:6", "n2")]))]
        self.assertEqual(t2.margin_rows("x", files), [("x", "margin:1:5", "1", 5, "n1"), ("x", "margin:1:6", "1", 6, "n2")])
        with self.assertRaises(ValueError):
            t2.margin_rows("x", [("v.md", write_records([("1:1", "t")]))])


if __name__ == "__main__":
    unittest.main()
