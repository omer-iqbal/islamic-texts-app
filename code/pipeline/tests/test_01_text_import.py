"""Tests for 01_text_import.py and arabic.py, built from data/samples/.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
(pytest, once installed, runs these unchanged.)
"""

from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import sqlite3
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import arabic  # noqa: E402
import common  # noqa: E402
import quran_schema  # noqa: E402


def load_script(filename: str, name: str):
    spec = importlib.util.spec_from_file_location(name, PIPELINE / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses need the module registered
    spec.loader.exec_module(module)
    return module


text_import = load_script("01_text_import.py", "text_import_01")


class ArabicHelpers(unittest.TestCase):
    def test_arabic_indic_digits(self):
        self.assertEqual(arabic.to_arabic_indic(255), "\u0662\u0665\u0665")

    def test_pause_marks_exclude_small_high_seen(self):
        self.assertIn("\u06DA", arabic.PAUSE_MARKS)
        self.assertNotIn("\u06DC", arabic.PAUSE_MARKS)

    def test_rasm_drops_marks_hamza_and_unifies_alif_and_ya(self):
        # alif wasla + lam + sukun + hamza-on-alif + alif maqsura
        self.assertEqual(arabic.rasm("\u0671\u0644\u0652\u0623\u0649"), "\u0627\u0644\u0627\u064A")
        self.assertEqual(arabic.rasm("\u0621"), "")

    def test_kfgqpc_code_points_fold_to_tanzil(self):
        k = "\u0644\u06E1\u0627\u0652\u0647\u0657"  # sukun, silent circle, open fathatan
        t = "\u0644\u0652\u0627\u06DF\u0647\u064B"
        self.assertEqual(arabic.kfgqpc_comparison_form(k), arabic.tanzil_comparison_form(t))

    def test_iqlab_tanween(self):
        self.assertEqual(arabic.tanzil_comparison_form("\u0645\u064C\u06E2"),
                         arabic.kfgqpc_comparison_form("\u0645\u064F\u06E2"))

    def test_hamza_madd_spelling_both_sides(self):
        tanzil = "\u0644\u0640\u0654\u064E\u0627"
        kfgqpc = "\u0644\u0623\u0653"
        self.assertEqual(arabic.tanzil_comparison_form(tanzil), arabic.kfgqpc_comparison_form(kfgqpc))
        self.assertEqual(arabic.kfgqpc_comparison_form(tanzil), arabic.kfgqpc_comparison_form(kfgqpc))

    def test_quarter_sign_and_pause_marks_left_out_of_word_comparison(self):
        k = "\u06DE \u0644\u064E\u0627\u06DA"
        self.assertEqual(arabic.kfgqpc_comparison_form(k), arabic.tanzil_comparison_form("\u0644\u064E\u0627"))

    def test_sajda_overline_ignored_in_kfgqpc(self):
        word = chr(0x0644) + chr(0x064E) + chr(0x0627)
        self.assertEqual(arabic.kfgqpc_comparison_form(word[:1] + chr(0x06E4) + word[1:]),
                         arabic.tanzil_comparison_form(word))

    def test_hamza_below_on_ya_or_waw_seat_equals_hamza_above(self):
        for seat, composed in ((0x064A, 0x0626), (0x0648, 0x0624)):
            k = chr(0x0644) + chr(seat) + chr(0x0655)
            t = chr(0x0644) + chr(composed)
            self.assertEqual(arabic.kfgqpc_comparison_form(k), arabic.tanzil_comparison_form(t))

    def test_hamza_below_on_alif_is_not_folded(self):
        # alif + hamza below is the letter alif-with-hamza-below, not alif-with-hamza-above
        self.assertNotEqual(arabic.kfgqpc_comparison_form(chr(0x0627) + chr(0x0655)),
                            arabic.kfgqpc_comparison_form(chr(0x0623)))

    def test_rule_counts(self):
        counts: dict[str, int] = {}
        arabic.tanzil_comparison_form("\u0644\u0640\u0649", counts)
        self.assertEqual(counts, {"R1 tatweel": 1, "R4 alif maqsura": 1})


class TanzilWords(unittest.TestCase):
    def test_pause_tokens_attach_to_previous_word_quarter_sign_to_next(self):
        a, b, c = "\u0627", "\u0628", "\u062A"
        words = text_import.tanzil_words(f"\u06DE {a} {b} \u06DA {c} \u06E9")
        self.assertEqual([w.text for w in words], [a, b, c])
        self.assertEqual([w.marks for w in words], ["\u06DE", "\u06DA", "\u06E9"])


    def test_saktah_token_joins_previous_word(self):
        a, b = chr(0x0627), chr(0x0628)
        words = text_import.tanzil_words(f"{a} {chr(0x06DC)} {b}")
        self.assertEqual([w.text for w in words], [a + chr(0x06DC), b])


    def test_kfgqpc_word_with_a_space_takes_two_tanzil_pieces(self):
        a, b, c = chr(0x0627), chr(0x0628), chr(0x062A)
        tw = text_import.tanzil_words(f"{a} {b} {c}")
        kw = [text_import.KWord(1, 37, 130, 1, "37:130:1", a),
              text_import.KWord(2, 37, 130, 2, "37:130:2", f"{b} {c}")]
        grouped = text_import.group_to_kfgqpc(tw, kw)
        self.assertEqual([w.text for w in grouped], [a, f"{b} {c}"])
        self.assertIsNone(text_import.group_to_kfgqpc(tw[:2], kw))


class Review(unittest.TestCase):
    def write(self, text: str) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = Path(tmp.name) / "text_review.csv"
        p.write_text("category,kfgqpc_key,decision,note,reviewed_on\n" + text, encoding="utf-8")
        return p

    def diff(self, category: str, key: str):
        return text_import.Diff(category, key, "1", "", "", "")

    def test_exact_and_wildcard_entries(self):
        res = text_import.Result()
        review = text_import.load_review(self.write(
            "marks differ,1:1:1,keep_kfgqpc,,\npause marks differ,*,keep_kfgqpc,,\n"), res)
        diffs = [self.diff("marks differ", "1:1:1"), self.diff("marks differ", "1:1:2"),
                 self.diff("pause marks differ", "9:9:9")]
        self.assertEqual(text_import.apply_review(diffs, review), [])
        self.assertEqual([d.decision for d in diffs], ["keep_kfgqpc", "", "keep_kfgqpc"])
        self.assertEqual(res.errors, [])

    def test_stale_entry_is_warned(self):
        review = text_import.load_review(self.write("marks differ,2:2:2,keep_kfgqpc,,\n"), text_import.Result())
        warnings = text_import.apply_review([self.diff("marks differ", "1:1:1")], review)
        self.assertEqual(len(warnings), 1)
        self.assertIn("2:2:2", warnings[0])

    def test_unknown_decision_is_an_error(self):
        res = text_import.Result()
        text_import.load_review(self.write("marks differ,1:1:1,use_tanzil,,\n"), res)
        self.assertEqual(len(res.errors), 1)

    def test_project_review_file_is_valid(self):
        res = text_import.Result()
        review = text_import.load_review(common.OVERRIDES_DIR / text_import.REVIEW_FILE, res)
        self.assertEqual(res.errors, [])
        self.assertIn(("pause marks differ", "*"), review)


class ChecksFail(unittest.TestCase):
    def test_sajda_overline_far_from_a_sajda_is_an_error(self):
        meta = text_import.load_metadata(common.SAMPLES_DIR / text_import.METADATA_XML)
        near = {(7, 206): [text_import.KWord(1, 7, 206, 1, "7:206:1", chr(0x06E4))],
                (17, 107): [text_import.KWord(2, 17, 107, 1, "17:107:1", chr(0x06E4))]}
        res = text_import.Result()
        text_import.check_sajda_overline(near, meta, res)
        self.assertEqual(res.errors, [])
        far = {(2, 1): [text_import.KWord(3, 2, 1, 1, "2:1:1", chr(0x06E4))]}
        text_import.check_sajda_overline(far, meta, res)
        self.assertEqual(len(res.errors), 1)

    def test_metadata_counts_checked(self):
        meta = text_import.load_metadata(common.SAMPLES_DIR / text_import.METADATA_XML)
        meta.suras.pop()
        res = text_import.Result()
        text_import.check_metadata(meta, res)
        self.assertTrue(any("114" in e for e in res.errors))

    def test_missing_ayah_number_glyph_is_an_error(self):
        w = [text_import.KWord(1, 1, 1, 1, "1:1:1", "\u0628"), text_import.KWord(2, 1, 1, 2, "1:1:2", "\u0628")]
        res = text_import.Result()
        text_import.check_kfgqpc(w, [(1, 1)], res)
        self.assertTrue(any("ayah-number glyph" in e for e in res.errors))


class SampleRun(unittest.TestCase):
    """Runs the script on data/samples (surahs 1-2) into a temporary folder."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        cls.db, cls.reports = out / "content.sqlite", out / "reports"
        with contextlib.redirect_stdout(io.StringIO()):
            cls.code = text_import.run(common.SAMPLES_DIR, cls.db, cls.reports, partial=True)
        cls.con = sqlite3.connect(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.tmp.cleanup()

    def q(self, sql, *args):
        return self.con.execute(sql, args).fetchall()

    def test_exit_code(self):
        self.assertEqual(self.code, 0)

    def test_counts(self):
        self.assertEqual(self.q("SELECT COUNT(*) FROM surah"), [(2,)])
        self.assertEqual(self.q("SELECT COUNT(*) FROM ayah"), [(293,)])
        self.assertEqual(self.q("SELECT kind, COUNT(*) FROM word GROUP BY kind ORDER BY kind"),
                         [("ayah_end", 293), ("word", 6146)])
        self.assertEqual(self.q("SELECT COUNT(*) FROM surah_name"), [(6,)])

    def test_surah_rows(self):
        self.assertEqual(self.q("SELECT surah_no, ayah_count, revelation_type FROM surah ORDER BY surah_no"),
                         [(1, 7, "meccan"), (2, 286, "medinan")])

    def test_positions_from_metadata(self):
        # Starts in quran-data.xml: page 3 at 2:6, juz 2 at 2:142, quarter 2 at 2:26, ruku 3 at 2:8.
        # None of them is stored in ayah (each is a mushaf's page or a division); tanzil_positions() gives them.
        pos = text_import.tanzil_positions(common.SAMPLES_DIR)
        row = lambda s, a: tuple(pos[(s, a)][k] for k in ("juz", "quarter", "ruku"))
        self.assertEqual(row(2, 5), (1, 1, 2))
        self.assertEqual(row(2, 8)[2], 3)
        self.assertEqual(row(2, 26)[1], 2)
        self.assertEqual(row(2, 141)[0], 1)
        self.assertEqual(row(2, 142)[0], 2)
        self.assertEqual(row(2, 286), (3, 20, 41))  # ruku is numbered across the Quran
        self.assertEqual((pos[(2, 5)]["page"], pos[(2, 6)]["page"], pos[(2, 286)]["page"]), (2, 3, 49))
        self.assertEqual(len(pos), 6236)
        self.assertEqual([r[1] for r in self.q("PRAGMA table_info(ayah)")],
                         ["surah_no", "ayah_no", "sajda", "text_tanzil", "text_norm"])
        self.assertEqual(self.q("SELECT COUNT(*) FROM ayah WHERE sajda IS NOT NULL"), [(0,)])

    def test_tanzil_text_stored_verbatim(self):
        root = ET.parse(common.SAMPLES_DIR / text_import.TANZIL_XML).getroot()
        expected = {f"{s.get('index')}:{a.get('index')}": a.get("text") for s in root for a in s}
        stored = dict(self.q("SELECT surah_no || ':' || ayah_no, text_tanzil FROM ayah"))
        self.assertEqual(stored, expected)

    def test_word_text_is_kfgqpc_verbatim(self):
        src = common.open_raw_sqlite(common.SAMPLES_DIR / text_import.KFGQPC_DB)
        words = src.execute("SELECT surah, ayah, word, text FROM words ORDER BY id").fetchall()
        src.close()
        self.assertEqual(self.q("SELECT surah_no, ayah_no, word_position, text FROM word ORDER BY word_id"), words)

    def test_ayah_end_rows(self):
        self.assertEqual(self.q("SELECT word_id, word_position, kind, text_norm FROM word "
                                "WHERE surah_no = 1 AND ayah_no = 1 AND word_position = 5"),
                         [(5, 5, "ayah_end", "")])

    def test_keys_declared(self):
        """word_id is the primary key; (surah_no, ayah_no, word_position) is unique."""
        self.assertEqual(self.q("SELECT name FROM pragma_table_info('word') WHERE pk > 0"), [("word_id",)])
        uniques = [[c for (c,) in self.q(f"SELECT name FROM pragma_index_info('{i}')")]
                   for (i,) in self.q("SELECT name FROM pragma_index_list('word') WHERE \"unique\" AND origin = 'u'")]
        self.assertEqual(uniques, [["surah_no", "ayah_no", "word_position"]])

    def test_rerun_keeps_rows_that_point_at_words(self):
        """A second run rebuilds the words under rows of other tables that point at them."""
        con = sqlite3.connect(self.db)
        try:
            quran_schema.ensure(con, ["mushaf", "mushaf_word"])
            with con:
                con.execute("INSERT INTO mushaf VALUES ('m', 1, 15, 'f')")
                con.execute("INSERT INTO mushaf_word VALUES ('m', 5, 1, 1, 'x', NULL)")
        finally:
            con.close()
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                code = text_import.run(common.SAMPLES_DIR, self.db, self.reports, partial=True)
            self.assertEqual(code, 0)
            self.assertEqual(self.q("SELECT count(*) FROM word"), [(6439,)])
        finally:
            con = sqlite3.connect(self.db)
            with con:
                con.execute("DELETE FROM mushaf_word")
                con.execute("DELETE FROM mushaf")
            con.close()

    def test_rerun_fails_when_a_row_points_at_no_word(self):
        con = sqlite3.connect(self.db)
        try:
            quran_schema.ensure(con, ["mushaf", "mushaf_word"])
            con.execute("PRAGMA foreign_keys = OFF")
            with con:
                con.execute("INSERT INTO mushaf VALUES ('m', 1, 15, 'f')")
                con.execute("INSERT INTO mushaf_word VALUES ('m', 999999, 1, 1, 'x', NULL)")
        finally:
            con.close()
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = text_import.run(common.SAMPLES_DIR, self.db, self.reports, partial=True)
            self.assertEqual(code, 1)
            self.assertIn("foreign keys: 1 rows of mushaf_word -> word", out.getvalue())
            self.assertEqual(self.q("SELECT count(*) FROM word"), [(6439,)])  # the earlier rows stay
        finally:
            con = sqlite3.connect(self.db)
            with con:
                con.execute("DELETE FROM mushaf_word")
                con.execute("DELETE FROM mushaf")
            con.close()

    def test_every_word_matches_tanzil(self):
        with (self.reports / "01_text_differences.csv").open(encoding="utf-8-sig") as f:
            categories = {r["category"] for r in csv.DictReader(f)}
        self.assertEqual(categories, {"pause marks differ"})

    def test_provenance(self):
        rows = self.q("SELECT DISTINCT source_file FROM provenance WHERE table_name='word' ORDER BY 1")
        self.assertEqual([r[0] for r in rows],
                         ["tanzil/quran-data.xml", "tanzil/quran-uthmani.xml", "tarteel/qpc-hafs-word-by-word.db"])

    def test_report_has_no_arabic_text(self):
        md = (self.reports / "01_text_import.md").read_text(encoding="utf-8")
        self.assertFalse(any("\u0600" <= c <= "\u06FF" for c in md))


if __name__ == "__main__":
    unittest.main()
