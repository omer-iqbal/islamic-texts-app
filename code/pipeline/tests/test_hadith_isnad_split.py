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


RADIYA, ANHA, ANHU = "\u0631\u0636\u0649", "\u0639\u0646\u0647\u0627", "\u0639\u0646\u0647"
UMM, MUMININ = "\u0623\u0645", "\u0627\u0644\u0645\u0624\u0645\u0646\u064A\u0646"
AISHA = "\u0639\u0627\u0626\u0634\u0629"


class Honorifics(unittest.TestCase):
    def test_titles_after_the_last_name_join_the_isnad(self):
        ws = [HDTHNA, ZAYD, AN, AISHA, UMM, MUMININ, RADIYA, ALLAH, ANHA, QALA, KHAYR]
        parts = ["isnad"] * 4 + ["matn"] * 7
        out, moved = isp.join_honorifics(ws, parts)
        self.assertEqual(out, ["isnad"] * 9 + ["matn"] * 2)
        self.assertEqual(moved, 5)

    def test_hamza_seats_as_h01_gives_them(self):
        # chk.letters writes the hamza on waw as a plain waw: al-muwminin
        muwminin = MUMININ.replace("\u0624", "\u0648")
        ws = [AN, AISHA, "\u0627\u0645", muwminin, RADIYA, ALLAH, ANHA, QALA]
        out, moved = isp.join_honorifics(ws, ["isnad"] * 2 + ["matn"] * 6)
        self.assertEqual((out, moved), (["isnad"] * 7 + ["matn"], 5))

    def test_one_cut_in_the_middle_is_completed(self):
        ws = [AN, AISHA, RADIYA, ALLAH, ANHA, QALA]
        out, moved = isp.join_honorifics(ws, ["isnad"] * 4 + ["matn"] * 2)
        self.assertEqual((out, moved), (["isnad"] * 5 + ["matn"], 1))

    def test_elsewhere_in_the_matn_untouched(self):
        ws = [AN, AISHA, QALA, RADIYA, ALLAH, ANHU]
        parts = ["isnad"] * 2 + ["matn"] * 4
        self.assertEqual(isp.join_honorifics(ws, parts), (parts, 0))
        self.assertEqual(isp.join_honorifics([RADIYA, ALLAH, ANHU], ["matn"] * 3), (["matn"] * 3, 0))


class Quotes(unittest.TestCase):
    O, C = "\u00AB", "\u00BB"

    def test_pairs_become_guillemets(self):
        self.assertEqual(hm.quotes(f'{QALA}: "{KHAYR} {SALAT}" {AN}'), f"{QALA}: {self.O}{KHAYR} {SALAT}{self.C} {AN}")
        self.assertEqual(hm.quotes(f'{QALA}:"{KHAYR}"'), f"{QALA}:{self.O}{KHAYR}{self.C}")

    def test_closing_quote_before_a_comma(self):
        self.assertEqual(hm.quotes(f'"{KHAYR} "\u060C {AN}'), f"{self.O}{KHAYR}{self.C}\u060C {AN}")

    def test_no_space_inside_the_marks(self):
        self.assertEqual(hm.quotes(f'{QALA}: " {KHAYR} {SALAT} " {AN}'), f"{QALA}: {self.O}{KHAYR} {SALAT}{self.C} {AN}")

    def test_last_mark_closes_a_quote_opened_by_a_guillemet(self):
        self.assertEqual(hm.quotes(f'{QALA}: {self.O}{KHAYR} {SALAT} "'), f"{QALA}: {self.O}{KHAYR} {SALAT}{self.C}")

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
