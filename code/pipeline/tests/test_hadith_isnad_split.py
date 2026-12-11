"""Tests for hadith_isnad_split.py (the isnad model) and hadith_marks.py (quotes, full stop).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests -p "test_hadith_isnad*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hadith_isnad_split as isp  # noqa: E402
import hadith_marks as hm  # noqa: E402

# letters only, as h01 gives the model: haddathana, 'an, qala, rasul, allah, ibn, names
HDTHNA = "\u062D\u062F\u062B\u0646\u0627"
WA_HDTHNA = "\u0648" + HDTHNA
AN = "\u0639\u0646"
QALA = "\u0642\u0627\u0644"
RASUL = "\u0631\u0633\u0648\u0644"
ALLAH = "\u0627\u0644\u0644\u0647"
BN = "\u0628\u0646"
ZAYD, AMR, BAKR = "\u0632\u064A\u062F", "\u0639\u0645\u0631\u0648", "\u0628\u0643\u0631"
SALLA, KHAYR, SALAT = "\u0635\u0644\u0649", "\u062E\u064A\u0631", "\u0635\u0644\u0627\u0629"


def model() -> isp.IsnadModel:
    m = isp.IsnadModel()
    for names in ([ZAYD, AMR], [AMR, BAKR], [BAKR, ZAYD], [ZAYD, BAKR]):
        isnad = [HDTHNA, names[0], BN, names[1], AN, BAKR]
        m.learn(isnad + [QALA, QALA, RASUL, ALLAH, SALLA, KHAYR, SALAT], len(isnad))
    return m


class Model(unittest.TestCase):
    def test_boundary_after_the_chain(self):
        ws = [WA_HDTHNA, AMR, BN, ZAYD, AN, ZAYD, QALA, QALA, RASUL, ALLAH, KHAYR]
        self.assertEqual(model().boundary(ws), 6)   # wa- stripped: wa-haddathana is haddathana

    def test_all_matn_and_all_isnad(self):
        m = model()
        self.assertEqual(m.boundary([QALA, RASUL, ALLAH, SALLA, KHAYR, SALAT]), 0)
        self.assertEqual(m.boundary([HDTHNA, ZAYD, BN, AMR, AN, BAKR]), 6)

    def test_opening_before_a_known_matn(self):
        ws = [HDTHNA, ZAYD, AN, AMR, QALA, RASUL, ALLAH, SALAT]
        self.assertEqual(model().boundary(ws, end=4, matn_after=True), 4)


class Quotes(unittest.TestCase):
    O, C = "\u00AB", "\u00BB"

    def test_pairs_become_guillemets(self):
        self.assertEqual(hm.quotes(f'{QALA}: "{KHAYR} {SALAT}" {AN}'), f"{QALA}: {self.O}{KHAYR} {SALAT}{self.C} {AN}")
        self.assertEqual(hm.quotes(f'{QALA}:"{KHAYR}"'), f"{QALA}:{self.O}{KHAYR}{self.C}")

    def test_closing_quote_with_a_space_before_a_comma(self):
        self.assertEqual(hm.quotes(f'"{KHAYR} "\u060C {AN}'), f"{self.O}{KHAYR} {self.C}\u060C {AN}")

    def test_guillemets_and_unpaired_quote(self):
        self.assertEqual(hm.quotes(f"{self.O}{KHAYR}{self.C}"), f"{self.O}{KHAYR}{self.C}")
        self.assertEqual(hm.quotes(f'"{KHAYR}'), f"{self.O}{KHAYR}")


class FullStop(unittest.TestCase):
    def test_added(self):
        self.assertEqual(hm.full_stop("He said, Go "), "He said, Go.")
        self.assertEqual(hm.full_stop("washed his feet (up to the ankles)"), "washed his feet (up to the ankles).")

    def test_kept(self):
        for s in ("Why?", "worth a shield.\u201D", "(See it.)", "as follows:", "Go!"):
            self.assertEqual(hm.full_stop(s), s)
        self.assertEqual(hm.full_stop("  "), "")


if __name__ == "__main__":
    unittest.main()
