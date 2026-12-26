"""Tests for script 13 on made-up corpus files (no real text) over the sample database.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

import contextlib
import csv
import io
import sqlite3
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t01 = common.load_script("01_text_import.py")
t08 = common.load_script("08_translations_import.py")
t13 = common.load_script("13_corpus_editions.py")

FIELDS = ["id", "source", "name", "author", "year", "license", "license_status", "note", "notes_edition_id",
          "duplicate_of"]


class Parse(unittest.TestCase):
    def test_translation_notes_and_paragraphs(self):
        e = t13.parse("|1|1|\nOne[^19] two.[^20]\n\n[^19] first note\n\nsecond paragraph\n\n[^20] next\n\n"
                      "|1|2|\nThree\n\nfour\n")
        self.assertEqual(e.errors, [])
        self.assertEqual(e.texts, {(1, 1): "One[^19] two.[^20]", (1, 2): "Three\nfour"})
        self.assertEqual(e.notes, [((1, 1), "19", "first note\nsecond paragraph"), ((1, 1), "20", "next")])
        self.assertEqual((e.counts["notes"], e.counts["markers"], e.counts["note paragraphs after the first"],
                          e.counts["translation paragraphs after the first"]), (2, 2, 1, 1))

    def test_key_lines_with_v(self):
        e = t13.parse("|2|1|v|\nA[^1]\n\n[^1] n\n\n|2|2|\nB\n")
        self.assertEqual((e.errors, sorted(e.texts), e.counts["key lines with v"]), ([], [(2, 1), (2, 2)], 1))

    def test_numbers_with_letters(self):
        e = t13.parse("|4|14|\nA[^25a] b[^45-A]\n\n[^25a] n\n")
        self.assertEqual(e.notes, [((4, 14), "25a", "n")])
        self.assertEqual(t13.unresolved(e, e), [((4, 14), "45-A")])

    def test_markup_decoded(self):
        e = t13.parse("|1|1|\nA,{{7}} b&ndash;c and & d\n\n[^7] x.<br/>y 9\\. z\n")
        self.assertEqual(e.texts[(1, 1)], "A,[^7] b–c and & d")
        self.assertEqual(e.notes[0][2], "x.\ny 9. z")

    def test_note_typed_into_the_translation(self):
        e = t13.parse("|48|9|\nA b,(4876- A) c d. 4876-A The note\n\nmore\n\n|48|10|\nE\n")
        self.assertEqual(e.texts[(48, 9)], "A b,[^4876-A] c d.")
        self.assertEqual(e.notes, [((48, 9), "4876-A", "The note\nmore")])

    def test_note_typed_under_another_note(self):
        e = t13.parse("|16|84|\nA[^2122] b.(2122- A)\n\n[^2122] first\n\n2122-A second\n")
        self.assertEqual(e.texts[(16, 84)], "A[^2122] b.[^2122-A]")
        self.assertEqual([n[1:] for n in e.notes], [("2122", "first"), ("2122-A", "second")])

    def test_errors(self):
        bad = t13.parse("|1|2|\nA\n|1|1|\nB[^1]\n|1|1|\nC\n|1|x|\n")
        self.assertEqual(len(bad.errors), 3)
        e = t13.parse("|1|1|\nA[^1] <b>\n\n[^1] \n\n[^1] n\n\n[^2] m\n")
        t13.check("en.x", e, {(1, 1), (1, 2)})
        self.assertEqual(len(e.errors), 5)  # an ayah missing, a number twice, an empty note, no marker, markup left


class Run(unittest.TestCase):
    """Two files with every sample ayah: one has notes, the other points to them."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.db = self.out / "content.sqlite"
        with contextlib.redirect_stdout(io.StringIO()):
            assert t01.run(common.SAMPLES_DIR, self.db, self.out / "r", partial=True) == 0
            assert t08.run(common.SAMPLES_DIR, self.db, self.out / "r", partial=True) == 0
        self.keys = self.q("SELECT surah_no, ayah_no FROM ayah ORDER BY 1, 2")
        self.folder = self.out / "raw" / "corpus" / "Verses"
        self.folder.mkdir(parents=True)
        self.write("notes", "[^5]", "\n\n[^5] a note\n\nits end")
        self.write("plain", "{{5}}", "")
        self.table = self.out / "t.csv"
        self.rows([["en.notes", "corpus", "N", "Au", "1938", "x", "recorded", "", "", ""],
                   ["en.plain", "corpus", "P", "Au", "", "y", "private_only", "", "en.notes", "en.sahih"]])

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, marker, note):
        lines = [f"|{s}|{a}|\ntext {s} {a}" + (marker + note if (s, a) == (2, 5) else "") for s, a in self.keys]
        (self.folder / name).write_text("\n\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    def rows(self, rows):
        with self.table.open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([FIELDS, *rows])

    def q(self, sql):
        con = sqlite3.connect(self.db)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()

    def run13(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), unittest.mock.patch.object(common, "PROJECT_ROOT", self.out):
            code = t13.run(self.out / "raw", self.db, self.out / "r", self.table)
        return code, buf.getvalue()

    def test_import_and_rerun(self):
        for _ in range(2):
            code, out = self.run13()
            self.assertEqual(code, 0, out)
            self.assertEqual(self.q("SELECT edition_id, count(*) FROM quran_translation_text WHERE edition_id LIKE '%n%s' "
                                    "OR edition_id = 'en.plain' GROUP BY 1"),
                             [("en.notes", len(self.keys)), ("en.plain", len(self.keys))])
            self.assertEqual(self.q("SELECT count(*) FROM edition WHERE source = 'Tanzil.net'"), [(6,)])
            self.assertEqual(self.q("PRAGMA foreign_key_check"), [])
        self.assertEqual(self.q("SELECT notes_edition_id, duplicate_of FROM edition WHERE edition_id = 'en.plain'"),
                         [("en.notes", "en.sahih")])
        # the note's anchor is its ayah, first word to end mark
        self.assertEqual(
            self.q("SELECT c.seq, c.note_no, c.text, a.surah_no, a.ayah_no, a.word_position, b.ayah_no, b.kind "
                   "FROM quran_commentary c JOIN word a ON a.word_id = c.first_word_id JOIN word b ON b.word_id = "
                   "c.last_word_id"), [(1, "5", "a note\nits end", 2, 5, 1, 5, "ayah_end")])
        # script 08 rewrites the edition a copy points at without touching the copy
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(t08.run(common.SAMPLES_DIR, self.db, self.out / "r", partial=True), 0)
        self.assertEqual(self.q("SELECT count(*) FROM edition"), [(8,)])
        self.assertEqual(self.q("SELECT count(*) FROM quran_commentary"), [(1,)])

    def test_a_tanzil_copy_of_a_corpus_edition(self):
        # script 08 ran before the kept edition was written, so script 13 marks the copy
        copy = "SELECT duplicate_of FROM edition WHERE edition_id = 'en.sahih'"
        table = [["en.sahih", "tanzil", "", "", "", "z", "recorded", "", "", "en.notes"],
                 ["en.notes", "corpus", "N", "Au", "1938", "x", "recorded", "", "", ""],
                 ["en.plain", "corpus", "P", "Au", "", "y", "private_only", "", "en.notes", ""]]
        self.rows(table)
        self.assertEqual(self.q(copy), [(None,)])
        code, out = self.run13()
        self.assertEqual((code, self.q(copy)), (0, [("en.notes",)]), out)
        self.assertEqual(self.q("PRAGMA foreign_key_check"), [])
        self.assertIn("| en.sahih (script 08) | | | en.notes | 0 of",
                      (self.out / "r" / "13_corpus_editions.md").read_text(encoding="utf-8"))
        table[1][-1] = "en.plain"       # a copy of a copy
        self.rows(table)
        code, out = self.run13()
        self.assertEqual(code, 1)
        self.assertIn("en.sahih: duplicate_of en.notes is a copy itself", out)

    def test_a_copy_of_an_edition_that_a_later_script_writes(self):
        self.rows([["en.notes", "corpus", "N", "Au", "", "x", "recorded", "", "", "en.typed"],
                   ["en.plain", "corpus", "P", "Au", "", "y", "private_only", "", "en.notes", ""],
                   ["en.typed", "typed", "T", "Au", "", "z", "recorded", "", "", ""]])
        code, out = self.run13()
        self.assertEqual(code, 0, out)
        self.assertIn("Copies not marked yet, their edition is not written: en.notes", out)
        self.assertEqual(self.q("SELECT duplicate_of FROM edition WHERE edition_id = 'en.notes'"), [(None,)])

    def test_a_file_whose_edition_a_later_script_writes_is_left_out(self):
        self.rows([["en.notes", "typed", "N", "Au", "1938", "x", "recorded", "", "", ""],
                   ["en.plain", "corpus", "P", "Au", "", "y", "private_only", "", "", "en.notes"]])
        self.write("plain", "", "")
        code, out = self.run13()
        self.assertEqual(code, 0, out)
        self.assertIn("Files not used, a later script writes their edition: en.notes", out)
        self.assertEqual(self.q("SELECT edition_id FROM edition WHERE source <> 'Tanzil.net'"), [("en.plain",)])
        self.assertIn("written by a later script: en.notes.", (self.out / "r" / "13_corpus_editions.md").read_text(encoding="utf-8"))

    def test_an_edition_that_goes_to_a_later_script_leaves_no_copy_pointing_at_it(self):
        # it was the corpus's, and script 08 marked a Tanzil copy of it
        tanzil = ["en.sahih", "tanzil", "", "", "", "z", "recorded", "", "", "en.notes"]
        plain = ["en.plain", "corpus", "P", "Au", "", "y", "private_only", "", "", ""]
        self.rows([tanzil, ["en.notes", "corpus", "N", "Au", "1938", "x", "recorded", "", "", ""], plain])
        self.write("plain", "", "")
        self.assertEqual(self.run13()[0], 0)
        self.rows([tanzil, ["en.notes", "typed", "N", "Au", "1938", "x", "recorded", "", "", ""], plain])
        code, out = self.run13()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.q("SELECT duplicate_of FROM edition WHERE edition_id = 'en.sahih'"), [(None,)])
        self.assertIn("Copies not marked yet, their edition is not written: en.sahih", out)

    def test_file_without_a_row_fails_and_writes_nothing(self):
        self.rows([["en.notes", "corpus", "N", "Au", "", "x", "recorded", "", "", ""]])
        code, out = self.run13()
        self.assertEqual(code, 1)
        self.assertIn("en.plain: no row", out)
        self.assertEqual(self.q("SELECT count(*) FROM edition"), [(6,)])

    def test_report_has_no_text(self):
        self.assertEqual(self.run13()[0], 0)
        md = (self.out / "r" / "13_corpus_editions.md").read_text(encoding="utf-8")
        self.assertNotIn("a note", md)
        self.assertNotIn("text 2 5", md)


if __name__ == "__main__":
    unittest.main()
