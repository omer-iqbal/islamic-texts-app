"""Tests for r12_tt_names.py: the name of a Tahdhib al-Tahdhib entry read for names.csv. The text is made up
(letters as escapes), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r12_tt*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r12_tt_names as r12  # noqa: E402

A, B, D, M, N, R, S = "\u0627", "\u0628", "\u062F", "\u0645", "\u0646", "\u0631", "\u0633"
FATHA = "\u064E"
NOT = "\u00ac"
IBN = B + N
NAME = M + FATHA + N + S  # a made-up name, vowelled
TITLE = "<span data-type='title' id=toc-5>"
RAWA, AN, HUWA, QALA = "\u0631\u0648\u0649", "\u0639\u0646", "\u0647\u0648", "\u0642\u0627\u0644"
TWELVE = "\u0661\u0662"


class Name(unittest.TestCase):
    def test_number_symbols_tags_and_footnotes_left_out(self):
        text = f'<page n="3:7"/>{TITLE}({TWELVE}) ({D} {M}-{NAME}) {IBN} (\u00ac1) {R}{D}.</span>\n{RAWA} {AN} {B}{A}'
        self.assertEqual(r12.name_text(text, True), f"{NAME} {IBN} {R}{D}")

    def test_the_name_goes_on_to_the_next_line_and_ends_at_rawa(self):
        text = f"{TITLE}({TWELVE}) ({D}-{NAME})</span>\n{IBN} {R}{D} {RAWA} {AN} {B}{A}. {S}{R}"
        self.assertEqual(r12.name_text(text, True), f"{NAME} {IBN} {R}{D}")

    def test_unnumbered_with_the_four_sunan_symbol(self):
        text = f"{TITLE}(\u0664 - {NAME} {IBN} {R}{D})</span>\n{RAWA} {AN} {B}{A}."
        self.assertEqual(r12.name_text(text, False), f"{NAME} {IBN} {R}{D}")

    def test_symbols_in_a_closed_bracket_and_he_is(self):
        text = f"{TITLE}({TWELVE}) ({D}) {NAME} {HUWA} {S}{R} {IBN} {B}{A}.</span>"
        self.assertEqual(r12.name_text(text, True), NAME)

    def test_stray_brackets_and_a_star_footnote(self):
        text = f"{TITLE}({TWELVE}) ({D}-{NAME})</span> ({NOT}1)) {IBN} ({NOT}*) {R}{D} ({NOT} {S}{R}."
        self.assertEqual(r12.name_text(text, True), f"{NAME} {IBN} {R}{D} {S}{R}")

    def test_the_name_ends_at_the_copys_star_and_before_qala(self):
        text = f"{TITLE}({TWELVE}) ({D}-{NAME}) {IBN} {R}{D}*{RAWA}</span> {AN} {B}{A}."
        self.assertEqual(r12.name_text(text, True), f"{NAME} {IBN} {R}{D}")
        # a star on the heading's line ends the name there: the next line is not read
        text = f"{TITLE}({TWELVE}) ({D}-{NAME})</span>*\n{IBN} {R}{D}."
        self.assertEqual(r12.name_text(text, True), NAME)
        text = f"{TITLE}({TWELVE}) ({D}-{NAME}) {IBN} {R}{D} {QALA} {S}{R} \u0648{QALA} {B}{A}.</span>"
        self.assertEqual(r12.name_text(text, True), f"{NAME} {IBN} {R}{D}")
        text = f"{TITLE}({TWELVE}) ({D}-{NAME}) {IBN} {R}{D} \u0648{QALA} {S}{R}.</span>"
        self.assertEqual(r12.name_text(text, True), f"{NAME} {IBN} {R}{D}")
        # a star between the number and the symbols starts nothing
        text = f"{TITLE}({TWELVE}) * ({D}-{NAME}) {IBN}</span>\n{R}{D}. {RAWA} {AN} {B}{A}"
        self.assertEqual(r12.name_text(text, True), f"{NAME} {IBN} {R}{D}")

    def test_a_short_name_alone_in_brackets_is_not_symbols(self):
        # about 210 entries lost their first name so: "('Umar) ibn ..." was listed as "ibn ..."
        umar, kht = "\u0639\u0645\u0631", "\u062e\u062a"
        text = f"{TITLE}({TWELVE}) ({umar})</span>\n{IBN} {R}{D}. {RAWA} {AN} {B}{A}."
        self.assertEqual(r12.name_text(text, True), f"{umar} {IBN} {R}{D}")
        text = f"{TITLE}({TWELVE}) (\u062f \u0633 {umar}) {IBN} {R}{D}.</span>"   # symbols, then the name
        self.assertEqual(r12.name_text(text, True), f"{umar} {IBN} {R}{D}")
        text = f"{TITLE}({TWELVE}) (\u062f \u0633) {NAME} {IBN} {R}{D}.</span>"   # symbols alone
        self.assertEqual(r12.name_text(text, True), f"{NAME} {IBN} {R}{D}")
        text = f"{TITLE}({TWELVE}) ({kht}) {HUWA} {NAME}.</span>"   # a laqab spelt like a symbol
        self.assertEqual(r12.name_text(text, True), kht)

    def test_the_name_ends_at_a_number_beside_the_last_line(self):
        # r11's MARGIN: the copy types 1498 before the words that end entry 1497; "(1)" ends nothing
        n = "\u0661\u0664\u0669\u0668"
        text = f"{TITLE}({TWELVE}) ({D}-{NAME})</span>\n{IBN} {R}{D}<page n=\"1:2\"/>({n}) {S}{R} {B}{A}."
        self.assertEqual(r12.name_text(text, True), f"{NAME} {IBN} {R}{D}")
        text = f"{TITLE}({TWELVE}) ({D}-{NAME}) {IBN} (\u0661) {R}{D}.</span>"
        self.assertTrue(r12.name_text(text, True).endswith(f"{R}{D}"))

    def test_forms_read_without_vowels_and_match_is_letters(self):
        rows = r12.name_rows("v3:12", f"{TITLE}({TWELVE}) ({D}-{NAME} {IBN} {R}{D}).</span>", True)
        self.assertEqual(rows[0]["text"], f"{NAME} {IBN} {R}{D}")  # as printed, the vowel kept
        self.assertEqual(rows[0]["match"], M + N + S + IBN + R + D)
        self.assertIn(("ism", M + N + S), [(r["kind"], r["text"]) for r in rows])
        self.assertIn(("nasab", f"{IBN} {R}{D}"), [(r["kind"], r["text"]) for r in rows])


if __name__ == "__main__":
    unittest.main()
