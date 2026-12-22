"""Tests for lane_docs.py: the transliteration table read from the Lane's Lexicon parser.

A made-up lane.pl, in the parser's shapes, stands in for the real one (data/raw).

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_lane_docs*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lane_docs  # noqa: E402

LETTERS = "AbtvjHxd*rzs$SDTZEgfqklmnhwyY'>&<}|aiuoFNK~`{"   # 46 + 6 below = 52 characters
EXTRA = "pIOWJV"
TARGETS = list(range(0x0621, 0x0621 + len(LETTERS) + len(EXTRA)))


def fake_parser(subs: int = 5, bar: bool = True) -> str:
    left = "".join("\\" + c if c in "$&<>|{}~`'*" else c for c in LETTERS)
    right = "".join(f"\\x{{{cp:04x}}}" for cp in TARGETS[:len(LETTERS)])
    left2, right2 = EXTRA, "".join(f"\\x{{{cp:04x}}}" for cp in TARGETS[len(LETTERS):])
    lines = ["#!/usr/bin/perl", "sub convertString {", "  my $t = shift;",
             *[f"  $t =~ s/{a}/{b}/g;" for a, b in [("A@", "{"), ("A_", "I"), ("A\\^", "O"), ("y\\^", "}"), ("w\\^", "W")][:subs]],
             "  # $t =~ s/x/y/g;   a comment is skipped",
             f"  $c += ($t =~ tr/{left}/{right}/);",
             f"  $c += ($t =~ tr/{left2}/{right2}/);",
             "  return $t;", "}",
             "sub convertVowelling {", "  push @n,substr($root,$ix - 1,1);", "}",
             "sub insertSenses {", "  while ($xml =~  /-([Ab])(\\d+)-/g) {", "  }",
             ("  $x =~ s/\u2015//g;" if bar else "  $x =~ s/-//g;"), "}",
             "sub last {", "}"]
    return "\n".join(lines) + "\n"


class Parse(unittest.TestCase):
    def parse(self, text: str) -> dict:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "lane.pl"
            p.write_text(text, encoding="utf-8")
            return lane_docs.parse(p)

    def test_table_and_rules(self):
        doc = self.parse(fake_parser())
        self.assertEqual([s["from"] for s in doc["substitutions"]], ["A@", "A_", "A^", "y^", "w^"])
        self.assertEqual(doc["characters"]["A"], "U+0621")
        self.assertEqual(doc["characters"]["$"], f"U+{TARGETS[LETTERS.index('$')]:04X}")   # escaped in tr///
        self.assertEqual(len(doc["characters"]), len(LETTERS) + len(EXTRA))
        self.assertEqual([r["rule"] for r in doc["rules"]], ["root_digits", "sense_markers", "strip_bar"])
        bar = doc["rules"][2]
        self.assertEqual(bar["character"], "U+2015")
        self.assertIn("hidden", bar["description"])   # 05 keeps the bar (the user, 2026-12-23)

    def test_a_changed_parser_stops(self):
        with self.assertRaises(SystemExit):
            self.parse(fake_parser(bar=False))       # the bar line is gone
        with self.assertRaises(SystemExit):
            self.parse(fake_parser(subs=3))          # too few substitutions: convertString not recognised


if __name__ == "__main__":
    unittest.main()
