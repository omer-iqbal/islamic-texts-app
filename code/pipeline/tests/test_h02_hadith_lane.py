"""Tests for h02_hadith_lane.py's spelling helpers: KFGQPC's own marks in
hadith_lane_reuse.norm, and the form without its case ending.

Run from the project root (the project .venv: h02 imports analyser_vote):
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_h02*"
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

_spec = importlib.util.spec_from_file_location("h02_hadith_lane", PIPELINE / "h02_hadith_lane.py")
h02 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h02)


def A(codes: str) -> str:
    """Arabic from code points (no Arabic letters in this file)."""
    return "".join(chr(int(c, 16)) for c in codes.split())


class Norm(unittest.TestCase):
    def test_kfgqpc_marks(self):
        # rajulun before idgham (U+065E), -hu and -hi of silah (U+0657, U+0656)
        self.assertEqual(h02.hlr.norm(A("0631 064E 062C 064F 0644 065E")), h02.hlr.norm(A("0631 064E 062C 064F 0644 064C")))
        self.assertEqual(h02.hlr.norm(A("0644 064E 0647 0657")), h02.hlr.norm(A("0644 064E 0647 064F")))
        self.assertEqual(h02.hlr.norm(A("0628 0650 0647 0656")), h02.hlr.norm(A("0628 0650 0647 0650")))


class Caseless(unittest.TestCase):
    def test_final_vowel_or_tanween_dropped(self):
        self.assertEqual(h02.caseless(A("0643 064E 0644 0650 0645 064C")), A("0643 064E 0644 0650 0645"))
        self.assertEqual(h02.caseless(A("0643 064E 0644 0650 0645 064E")), A("0643 064E 0644 0650 0645"))

    def test_final_shadda_kept(self):
        # rab~u: NFD puts the damma before the shadda
        form = h02.hlr.norm(A("0631 064E 0628 0651 064F"))
        self.assertEqual(h02.caseless(form), A("0631 064E 0628 0651"))

    def test_no_final_vowel_unchanged(self):
        self.assertEqual(h02.caseless(A("0645 0650 0646")), A("0645 0650 0646"))

    def test_case_features(self):
        kept = [x for x in "STEM|POS:N|LEM:kalim|ROOT:klm|MS|GEN|INDEF".split("|") if not h02.CASE_FEATURES.match(x)]
        self.assertEqual(kept, ["STEM", "POS:N", "LEM:kalim", "ROOT:klm", "MS"])


if __name__ == "__main__":
    unittest.main()
