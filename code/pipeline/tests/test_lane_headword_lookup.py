"""Tests for lane_headword_lookup.py: the token-only rules, then lookups on the
full build when it exists.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests -p "test_lane*"
"""

from __future__ import annotations

import sqlite3
import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402
import lane_headword_lookup as lhl  # noqa: E402


def A(codes: str) -> str:
    """Arabic from code points (no Arabic letters in this file)."""
    return "".join(chr(int(c, 16)) for c in codes.split())


XULLATU = A("062E 064F 0644 0651 064E 0629 064F")          # xul~apu (friendship), bukhari:467
SARIYHATA = A("0633 064E 0631 0650 064A 062D 064E 0629 064E")   # Abu Sariihata: not sa- + riiHa
AZAL = A("0623 064E 0632 064E 0644 0652")                  # (lam) >azalo: not the verb >azala
RABBAKA = A("0631 064E 0628 0651 064E 0643 064E")          # rab~aka: the noun, not the verb rab~ahu
ALAAKHIRAH = A("0627 0644 0652 0622 062E 0650 0631 064E 0647 0652")   # pausal Alo|xiraho
FUHAYRATA = A("0641 064F 0647 064E 064A 0652 0631 064E 0629 064E")    # ibn Fuhayrata: a name
QUTAYBA = A("0642 064F 062A 064E 064A 0652 0628 064E 0629 064F")      # Qutaybatu


def bw(s: str) -> str:
    return "".join(lhl.TOBW.get(c, "?") for c in s or "")


class TokenRules(unittest.TestCase):
    def test_kind(self):
        self.assertEqual(lhl.kind("", lhl.clean(XULLATU), ""), "N")            # ta marbuta
        self.assertEqual(lhl.kind("", lhl.clean(AZAL), ""), "V")               # final sukun
        self.assertEqual(lhl.kind("", lhl.clean(A("0643 064E 062A 064E 0628 064E")), ""), "v")   # kataba

    def test_splits(self):
        sp = lhl.splits(A("0648 064E") + XULLATU)
        self.assertEqual((bw(sp[0][1]), sp[0][3]), ("", ""))                  # whole token first
        self.assertIn(("wa", bw(lhl.clean(XULLATU))), [(bw(s[1]), bw(s[2])) for s in sp])
        # the pausal -ah is read as ta marbuta
        self.assertTrue(lhl.splits(ALAAKHIRAH)[0][2].endswith(chr(0x629)))

    def test_names(self):
        forms = lhl.name_forms([QUTAYBA])
        self.assertTrue(lhl.is_name(A("0648 064E") + QUTAYBA, forms))          # wa-Qutaybatu
        self.assertTrue(lhl.is_name(A("0644 0650") + QUTAYBA, forms))          # li-Qutaybata
        self.assertFalse(lhl.is_name(XULLATU, forms))


@unittest.skipUnless(common.CONTENT_DB.exists(), "full build not present")
class Lookups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data, _ = lhl.t07.load(common.CONTENT_DB)
        _r, _w, _l, lane_ar, _h, _s, passages, _b = data
        con = sqlite3.connect(f"file:{common.CONTENT_DB.as_posix()}?mode=ro", uri=True)
        cls.hw = dict(con.execute("SELECT id, headword_bw FROM dict_segment"))
        hw_ar = dict(con.execute("SELECT id, headword_ar FROM dict_segment"))
        con.close()
        cls.idx = lhl.HeadwordIndex(passages, lane_ar, hw_ar)

    def test_xullatu(self):
        m = self.idx.lookup(XULLATU)
        self.assertEqual((m.passages[0], m.rule, m.pos, m.root_bw), (45989, "headword", "N", "xll"))

    def test_sa_only_before_a_verb(self):
        m = self.idx.lookup(SARIYHATA)
        self.assertTrue(m is None or m.prefixes == "")

    def test_sukun_end_takes_no_verb(self):
        m = self.idx.lookup(AZAL)
        self.assertTrue(m is None or m.pos == "N")

    def test_noun_before_a_suffix(self):
        m = self.idx.lookup(RABBAKA)
        self.assertEqual((m.pos, bw(m.suffix)), ("N", "ka"))

    def test_diptote_triptote_word_is_skipped(self):
        self.assertIsNone(self.idx.lookup(FUHAYRATA))

    def test_letters_rule_off_by_default(self):
        for t in (XULLATU, RABBAKA):
            m = self.idx.lookup(t)
            self.assertEqual(m.rule, "headword")


if __name__ == "__main__":
    unittest.main()
