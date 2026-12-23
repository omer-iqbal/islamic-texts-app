"""Tests for r10_kamal_names.py: the name line of a Tahdhib al-Kamal entry or cross-reference read for
names.csv. The text is made up (letters as escapes), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r10_kamal*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r10_kamal_names as r10  # noqa: E402

A, B, D, M, N, R, S, Y = "\u0627", "\u0628", "\u062F", "\u0645", "\u0646", "\u0631", "\u0633", "\u064A"
FATHA = "\u064E"
IBN = B + N
NAME = M + FATHA + N + S  # a made-up name, vowelled
TITLE = '<span data-type="title" id=toc-5>'


class NameLine(unittest.TestCase):
    def test_entry_line_without_number_symbols_tags_and_footnotes(self):
        text = f'<page n="3:7"/>12 - {D} {M}: {TITLE}{NAME}</span>(1) {IBN} {R}{D}.\n{R}{S} {A}{N}: {B}{A}'
        self.assertEqual(r10.first_line(text, "entry"), f"{NAME} {IBN} {R}{D}")

    def test_cross_reference_with_bare_symbols(self):
        text = f"\u2022 {D}:{TITLE} {NAME}</span>: {S}{R} {IBN} {D}{A}.\n"
        rows = r10.name_rows("ref:12:1", text, "ref")
        self.assertEqual((rows[0]["part"], rows[0]["kind"], rows[0]["text"]), ("ref", "name", NAME))

    def test_cross_reference_with_a_hyphen(self):
        self.assertEqual(r10.first_line(f"\u2022 - {M} {S}: {NAME} {IBN} {R}{D}", "ref"), f"{NAME} {IBN} {R}{D}")

    def test_forms_read_without_vowels_and_match_is_letters(self):
        rows = r10.name_rows("12", f"12 - {D}: {NAME} {IBN} {R}{D}", "entry")
        self.assertEqual(rows[0]["text"], f"{NAME} {IBN} {R}{D}")  # as printed, the vowel kept
        self.assertEqual(rows[0]["match"], M + N + S + IBN + R + D)
        self.assertIn(("ism", M + N + S), [(r["kind"], r["text"]) for r in rows])
        self.assertIn(("nasab", f"{IBN} {R}{D}"), [(r["kind"], r["text"]) for r in rows])


if __name__ == "__main__":
    unittest.main()
