"""Tests for 03_qac_morphology.py and qac_docs.py, built from data/samples/.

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

import arabic  # noqa: E402
import common  # noqa: E402

t01 = common.load_script("01_text_import.py")
t03 = common.load_script("03_qac_morphology.py")


class DocumentedTables(unittest.TestCase):
    """data/reference/qac_documented.json, parsed from QAC's pages."""

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(arabic.QAC_DOCUMENTED.read_text(encoding="utf-8"))

    def test_counts(self):
        self.assertEqual(len(self.doc["buckwalter"]), 60)
        self.assertEqual(len(self.doc["pos_tags"]), 44)

    def test_buckwalter_comes_from_the_documented_table(self):
        self.assertEqual(arabic.BUCKWALTER["'"], 0x0621)
        self.assertEqual(arabic.BUCKWALTER["{"], 0x0671)
        self.assertEqual(arabic.BUCKWALTER["]"], 0x06ED)
        self.assertEqual(len(arabic.BUCKWALTER), 60)

    def test_raw_pages_match_recorded_checksums(self):
        for src in self.doc["sources"].values():
            path = common.RAW_DIR / src["file"]
            if path.exists():  # data/raw is not in Git
                self.assertEqual(common.sha256_of(path), src["sha256"])


class Features(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = t03.Docs(arabic.QAC_DOCUMENTED)

    def seg(self, tag, features):
        s = t03.Segment("1:1:1:1", "x", tag, features)
        t03.read_features(s, self.docs)
        return s

    def test_verb(self):
        s = self.seg("V", "STEM|POS:V|IMPF|(II)|LEM:bad~ala|ROOT:bdl|3MP|MOOD:SUBJ")
        self.assertEqual((s.seg_type, s.pos, s.lemma, s.root), ("STEM", "V", "bad~ala", "bdl"))
        self.assertEqual(s.codes, ["IMPF", "II", "3MP", "SUBJ"])

    def test_participle_and_pronoun(self):
        self.assertEqual(self.seg("N", "STEM|POS:N|ACT|PCPL|LEM:x|ROOT:ktb|MP|GEN").codes,
                         ["ACT PCPL", "MP", "GEN"])
        self.assertEqual(self.seg("PRON", "SUFFIX|PRON:3MS").codes, ["PRON", "3MS"])

    def test_prefix_takes_tag_column(self):
        s = self.seg("DET", "PREFIX|Al+")
        self.assertEqual((s.seg_type, s.pos, s.codes), ("PREFIX", "DET", ["Al+"]))

    def test_lemma_index_kept(self):
        self.assertEqual(self.seg("PN", "STEM|POS:PN|LEM:Sa`liH2|ROOT:SlH|NOM").lemma, "Sa`liH2")

    def test_pgn_label_from_docs(self):
        self.docs.pgn("3MS")
        self.assertEqual(self.docs.used[("feature", "3MS")][0], "third person masculine singular")

    def test_undocumented_code_raises(self):
        for features in ("STEM|POS:XYZ", "STEM|POS:N|WHAT", "STEM|POS:N|ROOT:k?b", "POS:N"):
            with self.assertRaises(t03.Undocumented, msg=features):
                self.seg("N", features)


class SampleRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            assert t01.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True) == 0
            cls.code = t03.run(common.SAMPLES_DIR, out / "content.sqlite", out / "r", partial=True)
        cls.con = sqlite3.connect(out / "content.sqlite")
        cls.reports = out / "r"

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.tmp.cleanup()

    def q(self, sql, *args):
        return self.con.execute(sql, args).fetchall()

    def test_exit_and_counts(self):
        self.assertEqual(self.code, 0)
        with (common.SAMPLES_DIR / t03.QAC_FILE).open(encoding="utf-8") as f:
            qac_rows = sum(1 for line in f if line.startswith("("))
        self.assertEqual(self.q("SELECT count(*) FROM morph")[0][0], qac_rows)
        self.assertEqual(self.q("SELECT count(DISTINCT word_id) FROM morph")[0][0],
                         self.q("SELECT count(*) FROM word WHERE kind = 'word'")[0][0])

    def test_word_map_applied_at_2_181(self):
        rows = self.q("SELECT w.surah_no || ':' || w.ayah_no || ':' || w.word_position, segment_no, qac_location, pos "
                      "FROM morph JOIN word w USING (word_id) "
                      "WHERE qac_location IN ('2:181:3:1', '2:181:3:2', '2:181:4:1')")
        self.assertEqual(sorted(rows), [("2:181:3", 1, "2:181:3:1", "T"),
                                        ("2:181:4", 1, "2:181:3:2", "SUB"),
                                        ("2:181:5", 1, "2:181:4:1", "V")])

    def test_bismillah(self):
        self.assertEqual(self.q("SELECT root FROM word_root WHERE word_id = 1"), [("smw",)])
        root_ar = self.q("SELECT root_ar FROM root WHERE root_bw = 'smw'")[0][0]
        self.assertEqual(root_ar, "".join(map(chr, (0x0633, 0x0645, 0x0648))))
        lemma = self.q("SELECT lemma_ar, lemma_bare FROM lemma WHERE lemma_bw = '{som'")[0]
        self.assertEqual(lemma[1], "".join(map(chr, (0x0671, 0x0633, 0x0645))))

    def test_original_strings_kept(self):
        row = self.q("SELECT form_bw, features FROM morph WHERE qac_location = '1:1:1:2'")[0]
        self.assertEqual(row, ("somi", "STEM|POS:N|LEM:{som|ROOT:smw|M|GEN"))

    def test_labels_and_provenance(self):
        self.assertEqual(self.q("SELECT label FROM qac_label WHERE kind='pos' AND code='N'"), [("Noun",)])
        files = {r[0] for r in self.q("SELECT source_file FROM provenance WHERE table_name = 'morph'")}
        self.assertIn("data/reference/qac_documented.json", files)

    def test_report_has_no_text(self):
        md = (self.reports / "03_qac_morphology.md").read_text(encoding="utf-8")
        self.assertFalse(any("\u0600" <= c <= "\u06FF" for c in md))


if __name__ == "__main__":
    unittest.main()
