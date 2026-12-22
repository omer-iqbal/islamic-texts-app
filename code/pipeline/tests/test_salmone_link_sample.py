"""Tests for review/salmone_link_sample.py: the sample per rule, ASCII only, and a judged file
never overwritten. A made-up database.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import io
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE / "review"))

import salmone_link_sample as sls  # noqa: E402

KTB = "\u0643\u064e\u062a\u064e\u0628\u064e"   # a made-up lemma: kataba


class Sample(unittest.TestCase):
    def setUp(self):
        self.console = sls.ascii_console
        sls.ascii_console = lambda: None   # the test captures the output instead
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "content.sqlite"
        con = sqlite3.connect(self.db)
        con.executescript("CREATE TABLE salmone_segment (id INT, headword_bw TEXT, kind TEXT, form INT, body_html TEXT);"
                          "CREATE TABLE salmone_word_link (root_bw TEXT, lemma_ar TEXT, kind TEXT, segment_id INT,"
                          " rule TEXT, rank INT);")
        con.execute("INSERT INTO salmone_segment VALUES (1, 'kataba', 'verb', 1, ?)",
                    ('<span class="ar" data-bw="kataba">' + KTB + '</span> To write <span hidden>[2]</span>, '
                     'to set down in letters a long while.',))
        con.executemany("INSERT INTO salmone_word_link VALUES (?,?,?,?,?,?)",
                        [(f"r{i}", KTB, "V1", 1, "headword", 1) for i in range(60)]
                        + [("ktb", KTB, "N1", 1, "of_verb", 1), ("ktb", KTB, "N1", 1, "phrase", 2)])
        con.commit()
        con.close()

    def tearDown(self):
        sls.ascii_console = self.console
        self.tmp.cleanup()

    def run_main(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        sys.argv = ["salmone_link_sample.py", "--db", str(self.db), *args]
        with contextlib.redirect_stdout(out):
            code = sls.main()
        return code, out.getvalue()

    def test_forty_per_rule_first_ranked_only_and_ascii(self):
        f = Path(self.tmp.name) / "s.tsv"
        code, _ = self.run_main("--out", str(f))
        self.assertEqual(code, 0)
        text = f.read_text(encoding="utf-8")
        self.assertTrue(text.isascii())
        lines = text.splitlines()
        self.assertEqual(sum(1 for x in lines if "\theadword\t" in x), 40)
        self.assertEqual(sum(1 for x in lines if "\tof_verb\t" in x), 1)
        self.assertFalse(any("\tphrase\t" in x for x in lines))          # rank 2
        self.assertIn("\tkataba\t", lines[1])                             # the lemma in Buckwalter
        self.assertIn("To write , to set down in letters a lo", text)    # 40 characters, [2] hidden

    def test_the_same_seed_draws_the_same_sample(self):
        a, b = Path(self.tmp.name) / "a.tsv", Path(self.tmp.name) / "b.tsv"
        self.run_main("--out", str(a))
        self.run_main("--out", str(b))
        self.assertEqual(a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8"))

    def test_a_judged_file_is_never_overwritten(self):
        f = Path(self.tmp.name) / "s.tsv"
        f.write_text("judged\n", encoding="utf-8")
        code, out = self.run_main("--out", str(f))
        self.assertEqual(code, 1)
        self.assertEqual(f.read_text(encoding="utf-8"), "judged\n")

    def test_precision_from_judgments(self):
        f = Path(self.tmp.name) / "s.tsv"
        self.run_main("--out", str(f))
        lines = f.read_text(encoding="utf-8").splitlines()
        judged = [lines[0]] + [x.replace("\t\t", "\tR\t", 1) if x.endswith("\t\t") else x for x in lines[1:]]
        f.write_text("\n".join(judged) + "\n", encoding="utf-8")
        code, out = self.run_main("--judgments", str(f))
        self.assertIn("headword", out)
        self.assertIn("100.0%", out)


if __name__ == "__main__":
    unittest.main()
