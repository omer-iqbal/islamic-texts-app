"""Tests for hadith_gap_rules.py and the word list it reads.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests -p "test_hadith_gap*"
"""

from __future__ import annotations

import csv
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hadith_gap_rules as gr  # noqa: E402

import analyser_vote as av  # noqa: E402

HAS_ANALYSERS = bool(importlib.util.find_spec("camel_tools") and importlib.util.find_spec("qalsadi"))


def A(codes: str) -> str:
    """Arabic from code points (no Arabic letters in this file)."""
    return "".join(chr(int(c, 16)) for c in codes.split())


BIN = A("0628 0652 0646 064F")                                       # bnu (bin)
WA_ABII = A("0648 064E 0623 064E 0628 0650 064A")                     # wa-abii
BANII = A("0628 064E 0646 0650 064A")                                # banii
DHII = A("0630 0650 064A")                                           # dhii
KULLI = A("0643 064F 0644 0651 0650")                                # kulli
QURAYZA = A("0642 064F 0631 064E 064A 0652 0638 064E 0629 064E")      # qurayZata
QURAYZU = A("0642 064F 0631 064E 064A 0652 0638 064E 0629 064F")      # qurayZatu
WA_QURAYZA = A("0648 064E") + QURAYZA                                # wa-qurayZata
HULAYFA = A("0627 0644 0652 062D 064F 0644 064E 064A 0652 0641 064E 0629 0650")  # al-Hulayfati
HUMA = A("062D 064F 0645 064E 0629 064D")                            # Humatin
TUFYA2 = A("0627 0644 0637 0651 064F 0641 0652 064A 064E 062A 064E 064A 0652 0646 0650")  # al-Tufyatayni
YAZAL = A("064A 064E 0632 064E 0644 0652")                           # yazal


class Introducers(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(gr.introducer(BIN), "person")
        self.assertEqual(gr.introducer(WA_ABII), "person")
        self.assertEqual(gr.introducer(BANII), "group")
        self.assertEqual(gr.introducer(DHII), "place")
        self.assertIsNone(gr.introducer(KULLI))
        self.assertIsNone(gr.introducer(None))

    def test_place_needs_a_definite_or_diptote_word(self):
        self.assertTrue(gr.after_introducer(HULAYFA, DHII))
        self.assertFalse(gr.after_introducer(HUMA, DHII))       # dhii Humatin: any creature with venom
        self.assertFalse(gr.after_introducer(TUFYA2, DHII))     # a dual describes
        self.assertTrue(gr.after_introducer(QURAYZA, BANII))
        self.assertFalse(gr.after_introducer(QURAYZA, KULLI))


class Names(unittest.TestCase):
    def test_list_takes_other_case_and_wa(self):
        names = gr.NameList()
        names.add_context(QURAYZA, BANII)
        self.assertTrue(names.has(QURAYZU))
        self.assertTrue(names.has(WA_QURAYZA))
        self.assertFalse(names.has(HULAYFA))

    def test_place_names_are_not_collected(self):
        names = gr.NameList()
        names.add_context(HUMA, DHII)
        self.assertFalse(names.has(HUMA))

    def test_quran_word_vetoes(self):
        names = gr.NameList()
        names.add_context(QURAYZA, BANII)
        names.add_context(QURAYZU, BIN, quran_word=True)
        self.assertFalse(names.has(QURAYZA))


class WordList(unittest.TestCase):
    def test_project_list_loads(self):
        entries, err = gr.word_list()
        self.assertIsNone(err)
        e = entries[YAZAL]
        self.assertEqual((e.pos, e.lemma_bw, e.root_bw, e.features), ("V", "zaAla", "zwl", ["IMPF"]))
        # a row without a root is a particle, pronoun or demonstrative (no Lane link, as in the Quran)
        self.assertTrue(all(e.root_bw or e.pos in ("COND", "P", "ACC", "AMD", "DEM") for e in entries.values()))

    def test_repeated_row_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "list.csv"
            with p.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["form_bw", "pos", "lemma_bw", "root_bw", "features", "note", "reviewed_on"])
                w.writerow(["yazalo", "V", "zaAla", "zwl", "IMPF", "", ""])
                w.writerow(["yazalo", "V", "zaAla", "zwl", "IMPF", "", ""])
            entries, err = gr.word_list(p)
            self.assertEqual(entries, {})
            self.assertIn("repeated", err)


@unittest.skipUnless(HAS_ANALYSERS, "camel-tools and qalsadi not installed (use the .venv)")
class ProperNoun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vote = av.Voter()

    def test_place_and_word(self):
        hiraa = A("062D 0650 0631 064E 0627 0621 064D")                 # Hiraa'in
        kitaab = A("0627 0644 0652 0643 0650 062A 064E 0627 0628 064F")  # al-kitaabu
        self.assertTrue(self.vote.proper_noun(hiraa))
        self.assertFalse(self.vote.proper_noun(kitaab))


if __name__ == "__main__":
    unittest.main()
