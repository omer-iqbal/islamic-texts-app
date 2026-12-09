"""Tests for 05_lane_import.py and lane_docs.py, built from data/samples/.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t01 = common.load_script("01_text_import.py")
t05 = common.load_script("05_lane_import.py")


def ar(*cps: int) -> str:
    return "".join(map(chr, cps))


class Mapping(unittest.TestCase):
    """data/reference/lane_transliteration.json, read from lane.pl."""

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(t05.MAPPING.read_text(encoding="utf-8"))
        cls.lane = t05.Lane(t05.MAPPING)

    def test_substitutions_in_parser_order(self):
        self.assertEqual([(s["from"], s["to"]) for s in self.doc["substitutions"]],
                         [("A@", "{"), ("A_", "I"), ("A^", "O"), ("y^", "}"), ("w^", "W")])

    def test_raw_parser_matches_recorded_checksum(self):
        path = common.RAW_DIR / self.doc["source"]["file"]
        if path.exists():  # data/raw is not in Git
            self.assertEqual(common.sha256_of(path), self.doc["source"]["sha256"])

    def test_convert(self):
        self.assertEqual(self.lane.convert("ktb")[0], ar(0x0643, 0x062A, 0x0628))
        self.assertEqual(self.lane.convert("A^ahol")[0], ar(0x0623, 0x064E, 0x0647, 0x0652, 0x0644))
        self.assertEqual(self.lane.convert("A@b")[0], ar(0x0671, 0x0628))
        self.assertEqual(self.lane.convert("saA='")[0], ar(0x0633, 0x064E, 0x0622, 0x0621))

    def test_root_digits(self):
        # 1a2u3a with root ktb -> katuba
        self.assertEqual(self.lane.convert("1a2u3a", "ktb")[0], self.lane.convert("katuba")[0])
        # 3 repeats the 2nd letter of a two-letter root
        self.assertEqual(self.lane.convert("1a2a3", "rb")[0], self.lane.convert("rabab")[0])

    def test_unconverted_reported(self):
        self.assertEqual(self.lane.convert("k?b")[1], {"?"})

    def test_root_variants(self):
        self.assertEqual(self.lane.root_variants("$Sw and $SY"), ([("$Sw", False), ("$SY", False)], True))
        self.assertEqual(self.lane.root_variants("(dmw or dmY)"), ([("dmw", False), ("dmY", False)], True))
        self.assertEqual(self.lane.root_variants("Quasi $dqm"), ([("$dqm", True)], True))
        self.assertEqual(self.lane.root_variants(" tr ")[1], True)
        self.assertFalse(self.lane.root_variants("$E.")[1])


class SampleRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            assert t01.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True) == 0
            cls.code = t05.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True)
            cls.again = t05.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True)
        cls.con = sqlite3.connect(out / "content.sqlite")
        cls.reports = out / "r"

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.tmp.cleanup()

    def q(self, sql, *args):
        return self.con.execute(sql, args).fetchall()

    def test_counts_and_rerun(self):
        self.assertEqual((self.code, self.again), (0, 0))
        self.assertEqual(self.q("SELECT count(*) FROM dict_entry"), [(2,)])      # rerun replaced, not added
        self.assertEqual(self.q("SELECT count(*) FROM dict_segment"), [(25,)])   # 24 + 1 entryFree

    def test_entry_and_root(self):
        self.assertEqual(self.q("SELECT root_key, root_ar, page FROM dict_entry ORDER BY id")[0],
                         ("ktb", ar(0x0643, 0x062A, 0x0628), "2589"))
        self.assertEqual(self.q("SELECT root_bw, is_quasi FROM dict_entry_root WHERE entry_id = 1"), [("ktb", 0)])

    def test_first_segment(self):
        hw_bw, itype, ref, page = self.q("SELECT headword_bw, itype, source_ref, page FROM dict_segment "
                                         "WHERE entry_id = 1 AND seq = 1")[0]
        self.assertEqual((hw_bw, itype, ref, page), ("katabahu", "1", "n36626", "2589"))

    def test_body_html_is_safe_and_traceable(self):
        body = self.q("SELECT body_html FROM dict_segment WHERE entry_id = 1 AND seq = 1")[0][0]
        self.assertIn('data-bw="katabahu"', body)
        self.assertIn('<span class="pb" data-page="2590"></span>', body)
        self.assertIn('<span class="sense" data-type="b" data-n="2">-b2-</span>', body)
        self.assertIn('<span class="star" data-bw="*" hidden></span>', body)
        self.assertNotIn(chr(0x2015), body)
        for tag in ("<foreign", "<orth", "<entryFree", "<hi ", "<script"):
            self.assertNotIn(tag, body)

    def test_attribution_from_header(self):
        self.assertIn("Perseus Digital Library", self.q("SELECT attribution FROM dictionary")[0][0])

    def test_review_lists_marks(self):
        csv_text = (self.reports / "05_lane_review.csv").read_text(encoding="utf-8-sig")
        self.assertIn("mark A_,ktb,2590,n36626,A_isotamolaAhu", csv_text)

    def test_report_has_no_text(self):
        md = (self.reports / "05_lane_import.md").read_text(encoding="utf-8")
        self.assertFalse(any("\u0600" <= c <= "\u06FF" for c in md))


if __name__ == "__main__":
    unittest.main()
