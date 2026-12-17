"""Tests for font_allah.py: the tracked copy of the Urdu font is the original plus the one rule.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

fa = common.load_script("font_allah.py")


class FontAllah(unittest.TestCase):
    def test_the_tracked_copy_is_rebuilt_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "copy.ttf"
            subprocess.run([sys.executable, "-I", str(PIPELINE / "font_allah.py"), str(out)], check=True,
                           capture_output=True)
            self.assertEqual(out.read_bytes(), fa.TARGET.read_bytes())

    def test_only_the_rule_is_added(self):
        from fontTools.ttLib import TTFont
        before, after = TTFont(fa.SOURCE), TTFont(fa.TARGET)
        self.assertEqual(before.getGlyphOrder(), after.getGlyphOrder())
        self.assertEqual(before.getBestCmap(), after.getBestCmap())
        old, new = before["GSUB"].table.LookupList.Lookup, after["GSUB"].table.LookupList.Lookup
        self.assertEqual(len(new), len(old) + 2)
        self.assertEqual([x.LookupType for x in new[-2:]], [2, 6])
        for b, a in zip(before["GSUB"].table.FeatureList.FeatureRecord, after["GSUB"].table.FeatureList.FeatureRecord):
            extra = [len(new) - 1] if b.FeatureTag == "ccmp" else []
            self.assertEqual(a.Feature.LookupListIndex, extra + b.Feature.LookupListIndex)
        for tag in ("glyf", "GPOS", "hmtx"):
            self.assertEqual(before.reader[tag], after.reader[tag], tag)


if __name__ == "__main__":
    unittest.main()
