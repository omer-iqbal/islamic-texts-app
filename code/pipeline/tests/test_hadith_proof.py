"""Tests for hadith_proof.py and the parts of h01 it proves (made-up text, no raw data).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from unittest import mock
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402
import hadith_proof as hp  # noqa: E402

h01 = common.load_script("h01_hadith_import.py")

QAL, AN, NAFI, BAB, SAD = "\u0642\u0627\u0644", "\u0639\u0646", "\u0646\u0627\u0641\u0639", "\u0628\u0627\u0628", "\u0635"
FATHA, COMMA = "\u064e", "\u060c"
KITAB = "\u0643\u062a\u0627\u0628"


def write(d: str, name: str, lines: list[str]) -> Path:
    p = Path(d) / name
    p.write_text("\n".join(["######OpenITI#", "#META#Header#End#", *lines]) + "\n", encoding="utf-8")
    return p


class Copy(unittest.TestCase):
    def test_line_change_kinds(self):
        self.assertEqual(hp.line_change(f"{QAL}0\r", f"{QAL}\r"), "trailing 0 removed")
        self.assertIsNone(hp.line_change(f"{QAL}1\r", f"{QAL}\r"))
        self.assertIsNone(hp.line_change(QAL, AN))

    def test_listed_changes_pass_and_others_stop(self):
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw.txt"
            copy = Path(d) / "copy.txt"
            raw.write_bytes(f"a\r\n{QAL}0\r\nb\r\n".encode("utf-8"))
            copy.write_bytes(f"a\r\n{QAL}\r\nb\r\n".encode("utf-8"))
            self.assertEqual(hp.prove_copy("nasai", raw, copy, {("nasai", "trailing 0 removed"): 1}),
                             {"trailing 0 removed": 1})
            with self.assertRaises(SystemExit):     # not listed
                hp.prove_copy("nasai", raw, copy, {})
            with self.assertRaises(SystemExit):     # another count
                hp.prove_copy("nasai", raw, copy, {("nasai", "trailing 0 removed"): 2})
            copy.write_bytes(f"a\r\n{QAL}0\r\n".encode("utf-8"))   # a line removed
            with self.assertRaises(SystemExit):
                hp.prove_copy("nasai", raw, copy, {})
            copy.write_bytes(raw.read_bytes())
            self.assertEqual(hp.prove_copy("bukhari", raw, copy, {}), {})

    def test_a_correction_passes_only_where_the_list_names_its_hadith(self):
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw.txt"
            copy = Path(d) / "copy.txt"
            raw.write_bytes(f"a\n{QAL}\nb\n{AN}\n".encode("utf-8"))
            copy.write_bytes(f'<hadith n="1">\na\n{AN}\n</hadith>\n<hadith n="2">\nb\n{AN}\n</hadith>\n'.encode("utf-8"))
            self.assertEqual(hp.prove_copy("bukhari", raw, copy, {}, {"1"}),
                             {"corrected in the app (corrections.csv)": 1})
            with self.assertRaises(SystemExit):     # not listed
                hp.prove_copy("bukhari", raw, copy, {})
            with self.assertRaises(SystemExit):     # listed, but the change is in another hadith
                hp.prove_copy("bukhari", raw, copy, {}, {"2"})
            with self.assertRaises(SystemExit):     # a listed hadith that is not there
                hp.prove_copy("bukhari", raw, copy, {}, {"1", "3"})

    def test_read_changes(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "changes.csv"
            p.write_text("collection,change,count,approved_by,approved_on\nnasai,trailing 0 removed,3,x,y\n",
                         encoding="utf-8")
            self.assertEqual(hp.read_changes(p), {("nasai", "trailing 0 removed"): 3})
            self.assertEqual(hp.read_changes(Path(d) / "none.csv"), {})


class LedgerTest(unittest.TestCase):
    def test_balanced(self):
        lg = hp.Ledger()
        lg.see(f"12 - {QAL}")
        lg.keep("12")
        lg.keep(QAL)
        lg.set_aside("structure", "-")
        lg.check("x")
        self.assertEqual(lg.counts(), {"set aside: structure": 1})

    def test_a_lost_letter_stops(self):
        lg = hp.Ledger()
        lg.see(f"{QAL} {AN}")
        lg.keep(QAL)
        with self.assertRaises(SystemExit) as e:
            lg.check("x")
        self.assertIn("U+0639", str(e.exception))     # ayn: read, not stored

    def test_text_set_aside_as_lost_stops(self):
        lg = hp.Ledger()
        lg.see(QAL)
        lg.set_aside(hp.DROPS[0], QAL)
        with self.assertRaises(SystemExit):
            lg.check("x")

    def test_indic_digits_count_as_digits(self):
        lg = hp.Ledger()
        lg.see("\u0661\u0662")
        lg.keep("12")
        lg.check("x")


class Words(unittest.TestCase):
    def test_display_rules(self):
        text = f'{QAL} "{AN}" {COMMA} @QB@{NAFI}@QE@ 5'
        want, used = hp.display_of(text)
        self.assertEqual(want, f'{QAL} "{AN}"{COMMA} {NAFI} 5')   # the quotes as printed (2026-12-23)
        self.assertEqual(used["display: space before closing punctuation hidden"], 1)
        self.assertEqual(used["display: Quran markers @QB@/@QE@ hidden"], 2)
        self.assertEqual(set(used), {"display: space before closing punctuation hidden",
                                     "display: Quran markers @QB@/@QE@ hidden"})

    def test_space_kept_before_numbers_dashes_and_openers(self):
        self.assertEqual(hp.hide_space(f"{QAL} 12 - ({AN}) \u00ab{NAFI}\u00bb ."), (f"{QAL} 12 - ({AN}) \u00ab{NAFI}\u00bb.", 1))

    def test_build_words_keeps_leading_tokens_and_shows_the_print(self):
        text = f"1162 - 1163 - {QAL} {AN} {COMMA} @QB@{NAFI}@QE@ 5"
        words = h01.build_words(text, [], [], "x:1", "x", [], Counter())
        self.assertEqual(words[0].pre, "1162 - 1163 - ")
        self.assertEqual(words[1].post, COMMA)
        self.assertEqual((words[2].pre, words[2].post), ("", " 5"))
        self.assertEqual(hp.prove_words("x:1", text, [(w.pre, w.text, w.post) for w in words], False)
                         ["display: space before closing punctuation hidden"], 1)

    def test_vowels_do_not_count_but_a_lost_number_does(self):
        hp.prove_words("x:1", f"{QAL} 5", [("", QAL[0] + FATHA + QAL[1:], " 5")], False)
        with self.assertRaises(SystemExit):
            hp.prove_words("x:1", f"5 {QAL}", [("", QAL, "")], False)
        hp.prove_words("x:1", f"5 {QAL}", [("", AN, "")], True)   # a review decision: not compared


class English(unittest.TestCase):
    def test_stored_exactly(self):
        hp.prove_english("x:1", "He said ", "He said ")
        with self.assertRaises(SystemExit):     # the full stop is the app's, not stored (2026-12-23)
            hp.prove_english("x:1", "He said.", "He said")

    def test_counts(self):
        with mock.patch.dict(hp.APPROVED, {("all", "a change"): 3}):
            hp.check_counts({("bukhari", "a change"): 1, ("nasai", "a change"): 2})
            with self.assertRaises(SystemExit):
                hp.check_counts({("bukhari", "a change"): 1})


class BukhariParse(unittest.TestCase):
    """h01's Bukhari branch: preface, numbered titles, labels, page markers, bare numbers."""

    def parse(self, lines):
        with tempfile.TemporaryDirectory() as d:
            lg, st = hp.Ledger(), Counter()
            books, chapters, units = h01.parse_print("bukhari", write(d, "b.txt", lines), st, lg)
            lg.check("bukhari")
        return chapters, units, st, lg

    def test_branch(self):
        chapters, units, st, lg = self.parse([
            "# PageV00P000",
            f"### | [{KITAB} {QAL}]",           # the work's title: opens the preface (chapter 0)
            f"# {AN}",
            f"### | [{NAFI}]",                   # a second preface heading: text of the preface
            f"# {QAL} {AN}",
            "### | 1 - ",                        # a numbered title before hadith 1
            f"# {BAB}",
            f"### | {NAFI}",                     # a chapter without baab
            "# PageV01P006",
            f"### | 1 - {QAL} {AN} {NAFI} {QAL}",
            "# PageV01P006",                     # the end of page 6 (OpenITI marks a page's end)
            f"### | [{SAD}: 7]",                 # a page of another edition
            f"### | [{AN} {QAL}]",               # a label: kept where it stands
            f"### | {BAB} {AN}",
            "### | 2 - ",                        # a number with no text: heads hadith 3's text
            f"### | 3 - {QAL} {AN}",
        ])
        self.assertEqual((chapters[0].chapter_no, chapters[0].title), (0, f"[{KITAB} {QAL}]"))
        self.assertEqual(chapters[0].intro, [AN, f"[{NAFI}]", f"{QAL} {AN}", f"1 - {BAB}"])
        self.assertEqual([c.chapter_no for c in chapters], [0, 1, 2])
        self.assertEqual([u.num for u in units], ["1", "3"])
        self.assertTrue(units[0].text.endswith(f"[{AN} {QAL}]"))
        self.assertTrue(units[1].text.startswith("2 - "))
        self.assertEqual((units[0].vol, units[0].page, units[0].chapter_no), (1, 6, 1))
        self.assertEqual(lg.counts()["set aside: markup: page markers"], 1)


class SunanAndMuslimParse(unittest.TestCase):
    def test_sunan_brackets_by_level(self):
        cfg = {"hadith_level": "|||", "division_levels": ("|",), "pages": "heading"}
        books, chapters, units, st = [h01.Book(0, None, "")], [], [], Counter()
        lg = hp.Ledger()
        target, _ = h01.sunan_heading(cfg, "|||", "1 -", books, chapters, units, None, (1, 1), st, lg)
        target, _ = h01.sunan_heading(cfg, "|||", f"[{QAL}] :", books, chapters, units, target, (1, 1), st, lg)
        self.assertEqual(units[0].lines, [f"[{QAL}] :"])           # a label at the hadith level
        target, _ = h01.sunan_heading(cfg, "||", f"[{AN}]", books, chapters, units, target, (1, 1), st, lg)
        self.assertEqual(chapters[-1].title, f"[{AN}]")            # a chapter at a chapter level
        self.assertIs(target, chapters[-1].intro)
        _, page = h01.sunan_heading(cfg, "|||", "[428]-", books, chapters, units, target, (1, 1), st, lg)
        self.assertEqual(page, 428)                                # Malik's page without "sad:"

    def test_muslim_number_and_text_headings_join(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "m.txt", [
                f"### | 1 - {KITAB}",
                f"### || 1 - {BAB} {QAL}",
                "### $ 1 -",                       # a number with no text ...
                f"### $ {AN} {QAL}",               # ... then its text with no number: one hadith
                f"### $ 2 -", f"# (9) - {NAFI}",
                "### $ 2",                         # the next chapter's number printed before it
                f"### || 2 - {BAB} {AN}",
                f"### $ 3 - {QAL}",
            ])
            lg, st = hp.Ledger(), Counter()
            _, chapters, units = h01.parse_print("muslim", p, st, lg)
            lg.check("muslim")
        self.assertEqual([(u.seq, u.num, u.abd_al_baqi) for u in units], [(2, "1", None), (3, "2", 9), (5, "3", None)])
        self.assertEqual(st["muslim: number heading and text heading joined (one hadith)"], 1)
        self.assertEqual(st["muslim: a chapter or book number printed again before its heading"], 1)


class SourceAndVowelChecks(unittest.TestCase):
    """hadith_sources_check and hadith_vowel_check: the helpers h01 uses."""

    def test_letters_tokens_and_compare(self):
        chk = h01.chk
        self.assertEqual(chk.tokens(f"<SANAD>{QAL}</SANAD> 12 {AN}"), [QAL, AN])
        self.assertEqual(chk.letters(QAL[0] + FATHA + QAL[1:]), QAL)
        ratio, same, both, equal = chk.compare(f"{QAL} {AN}", f"{QAL} {AN} {NAFI}")
        self.assertEqual((same, both, equal), (2, 0, 0))
        self.assertAlmostEqual(ratio, 0.8)
        self.assertEqual(chk.num_key("\u0661\u0662 "), "12")
        self.assertEqual(chk.bucket(0.96), ">=0.95")

    def test_align_finds_the_text(self):
        chk = h01.chk
        a = " ".join([QAL, AN, NAFI, QAL, AN, BAB])
        b = " ".join([BAB, NAFI, AN, QAL, KITAB, NAFI])
        self.assertEqual(chk.align([("s", a)], [("1", b), ("2", a)])[0][:2], ("s", "2"))

    def test_vowel_units(self):
        vc = h01.vc
        self.assertEqual(vc.units(QAL[0] + FATHA + QAL[1:]),
                         [(QAL[0], frozenset({FATHA})), (QAL[1], frozenset()), (QAL[2], frozenset())])


if __name__ == "__main__":
    unittest.main()
