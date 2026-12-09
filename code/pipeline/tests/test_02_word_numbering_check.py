"""Tests for 02_word_numbering_check.py, built from data/samples/.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import csv
import io
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import arabic  # noqa: E402
import common  # noqa: E402

t01 = common.load_script("01_text_import.py")
t02 = common.load_script("02_word_numbering_check.py")


class Buckwalter(unittest.TestCase):
    def test_letters_and_marks(self):
        arabic_text, unknown = arabic.from_buckwalter("{ll~ahi")
        self.assertEqual(arabic_text, "".join(map(chr, (0x0671, 0x0644, 0x0644, 0x0651, 0x064E, 0x0647, 0x0650))))
        self.assertEqual(unknown, set())

    def test_unknown_characters_reported(self):
        self.assertEqual(arabic.from_buckwalter("b?")[1], {"?"})

    def test_qac_word_rasm_joins_segments(self):
        # "bi" + "somi" -> bsm
        self.assertEqual(t02.qac_word_rasm(["bi", "somi"]), "".join(map(chr, (0x0628, 0x0633, 0x0645))))


class QacComparison(unittest.TestCase):
    def words(self, *texts):
        return [t02.Word(i, i, "word", t) for i, t in enumerate(texts, 1)]

    def test_spelling_vs_numbering(self):
        b, t, m = chr(0x0628), chr(0x062A), chr(0x0645)
        words = {(1, 1): self.words(b, t, m), (1, 2): self.words(b, t)}
        qac = {(1, 1): {1: ["b"], 2: ["v"], 3: ["m"]},      # word 2 spelled differently
               (1, 2): {1: ["bt"]}}                          # two words merged
        res = t02.Result()
        t02.check_qac(words, qac, [(1, 1), (1, 2)], res)
        cats = {(d.key, d.category) for d in res.diffs}
        self.assertEqual(cats, {("1:1:2", "spelling differs"), ("1:2:1-2", "numbering differs")})


class WordMap(unittest.TestCase):
    # QAC ayah: word 1 = "a", word 2 = two segments "b"+"c", word 3 = "d"
    qac_ayah = {1: ["a"], 2: ["b", "c"], 3: ["d"]}

    def test_split_and_shift(self):
        grouped = t02.qac_words_by_our_position(self.qac_ayah, {2: [(1, 2), (2, 3)]})
        self.assertEqual(grouped, [["a"], ["b"], ["c"], ["d"]])

    def test_unmapped_ayah_unchanged(self):
        self.assertEqual(t02.qac_words_by_our_position(self.qac_ayah, {}), [["a"], ["b", "c"], ["d"]])

    def test_segments_must_be_covered(self):
        with self.assertRaises(ValueError):
            t02.qac_words_by_our_position(self.qac_ayah, {2: [(1, 2)]})

    def test_positions_must_follow_on(self):
        with self.assertRaises(ValueError):
            t02.qac_words_by_our_position(self.qac_ayah, {2: [(1, 3), (2, 4)]})

    def test_wrong_map_fails_the_check(self):
        b, t = chr(0x0628), chr(0x062A)
        words = {(1, 1): [t02.Word(1, 1, "word", b), t02.Word(2, 2, "word", t)]}
        res = t02.Result()
        # maps segments in the wrong order: our word 1 would get "t"
        t02.check_qac(words, {(1, 1): {1: ["t", "b"]}}, [(1, 1)], res, {(1, 1): {1: [(1, 1), (2, 2)]}})
        self.assertTrue(any("still differs" in e for e in res.errors))

    def test_project_map_file_reads_cleanly(self):
        res = t02.Result()
        wmap = t02.load_word_map(common.OVERRIDES_DIR / t02.WORD_MAP_FILE, res)
        self.assertEqual(res.errors, [])
        self.assertEqual(sorted(wmap), [(2, 181), (8, 6), (13, 37)])


class SampleRun(unittest.TestCase):
    """Builds the sample database with 01, then runs 02 on it."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        cls.reports = out / "reports"
        with contextlib.redirect_stdout(io.StringIO()):
            assert t01.run(common.SAMPLES_DIR, out / "content.sqlite", cls.reports, partial=True) == 0
            cls.code = t02.run(common.SAMPLES_DIR, out / "content.sqlite", cls.reports, partial=True)
        with (cls.reports / "02_word_numbering.csv").open(encoding="utf-8-sig") as f:
            cls.rows = list(csv.DictReader(f))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_exit_code(self):
        self.assertEqual(self.code, 0)

    def test_no_differences_left_with_the_project_word_map(self):
        # 2:181 (one QAC word, two KFGQPC words) is aligned by qac_word_map.csv.
        self.assertEqual(self.rows, [])
        md = (self.reports / "02_word_numbering.md").read_text(encoding="utf-8")
        self.assertIn("| QAC ayahs aligned by qac_word_map.csv | 1 |", md)

    def test_without_the_map_2_181_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            out = Path(tmp)
            t01.run(common.SAMPLES_DIR, out / "c.sqlite", out / "r", partial=True)
            t02.run(common.SAMPLES_DIR, out / "c.sqlite", out / "r", partial=True,
                    word_map_file=out / "none.csv")
            with (out / "r" / "02_word_numbering.csv").open(encoding="utf-8-sig") as f:
                rows = [(r["category"], r["key"]) for r in csv.DictReader(f)]
        self.assertEqual(rows, [("numbering differs", "2:181:3-4")])

    def test_report_has_no_text(self):
        md = (self.reports / "02_word_numbering.md").read_text(encoding="utf-8")
        self.assertFalse(any("\u0600" <= c <= "\u06FF" for c in md))
        self.assertNotIn("baEoda", md)


class LayoutChecks(unittest.TestCase):
    def setUp(self):
        self.words = {(1, 1): [t02.Word(1, 1, "word", "a"), t02.Word(2, 2, "ayah_end", "1")],
                      (2, 1): [t02.Word(3, 1, "word", "b"), t02.Word(4, 2, "ayah_end", "1")]}
        self.ayahs = {(1, 1): ("", 1), (2, 1): ("", 2)}

    def rows(self, second_page_first_id=3):
        page1 = [(1, 1, "surah_name", "", "", 1), (1, 2, "ayah", 1, 2, "")] + \
                [(1, n, "ayah", "", "", "") for n in range(3, 9)]
        page2 = [(2, 1, "surah_name", "", "", 2), (2, 2, "basmallah", "", "", ""),
                 (2, 3, "ayah", second_page_first_id, 4, "")] + [(2, n, "ayah", "", "", "") for n in range(4, 9)]
        return page1 + page2

    def run_check(self, rows):
        # Lines without words carry empty ids; give them an empty range.
        fixed = [(p, l, k, f if f != "" else 1, t if t != "" else 0, s) for p, l, k, f, t, s in rows]
        res = t02.Result()
        t02.check_layout(fixed, self.words, self.ayahs, sorted(self.ayahs), res)
        return res

    def test_valid_layout(self):
        self.assertEqual(self.run_check(self.rows()).errors, [])

    def test_missing_word_id_is_an_error(self):
        res = self.run_check(self.rows(second_page_first_id=4))
        self.assertTrue(any("word ids" in e for e in res.errors))


if __name__ == "__main__":
    unittest.main()
