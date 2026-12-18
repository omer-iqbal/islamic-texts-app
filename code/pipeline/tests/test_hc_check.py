"""Tests for hc_check.py: folding, paragraph numbers, the two source layouts, grams,
the increasing run, word comparison and numbering against a tiny collection.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_hc_check*"
"""

from __future__ import annotations

import sys
import unittest
from collections import defaultdict
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import hc_check as hc  # noqa: E402


def A(codes: str) -> str:
    """Arabic from code points (no Arabic letters in this file)."""
    return "".join(chr(int(c, 16)) for c in codes.split())


KATABA = A("643 62A 628")                 # three letters
KATABA_V = A("643 64E 62A 64E 628 64E")   # with fatha on each
AHMAD_HAMZA = A("623 62D 645 62F")
AHMAD_BARE = A("627 62D 645 62F")


def word(i: int) -> str:
    """A distinct three-letter word for each i."""
    letters = [c for c in range(0x628, 0x63B) if c != 0x629]   # 18 letters, no ta marbuta
    return chr(letters[i % 18]) + chr(letters[(i // 18) % 18]) + chr(0x645)


class Fold(unittest.TestCase):
    def test_marks_and_seats(self):
        self.assertEqual(hc.fold(KATABA_V), KATABA)
        self.assertEqual(hc.fold(AHMAD_HAMZA), AHMAD_BARE)
        self.assertEqual(hc.fold(A("643 640 62A 628")), KATABA)    # tatweel
        self.assertEqual(hc.fold(A("64E")), "")

    def test_words_of_keeps_printed_form(self):
        ws = hc.words_of(f"[12] {KATABA_V}, {AHMAD_HAMZA}.")
        self.assertEqual(ws, [(KATABA_V, KATABA), (AHMAD_HAMZA, AHMAD_BARE)])


class Honorifics(unittest.TestCase):
    def test_dropped_in_full_and_as_ligature(self):
        sallam = hc.from_buckwalter("qAl Alnby Sly Allh Elyh wslm qAl")[0]
        ws = hc.drop_honorifics(hc.words_of(sallam))
        self.assertEqual([f for _, f in ws], [hc.fold(x) for x in hc.from_buckwalter("qAl Alnby qAl")[0].split()])
        ligature = hc.from_buckwalter("qAl Alnby")[0] + " " + chr(0xFDFA) + " " + hc.from_buckwalter("qAl")[0]
        self.assertEqual(hc.drop_honorifics(hc.words_of(ligature)), ws)

    def test_longest_phrase_first(self):
        anhuma = hc.from_buckwalter("Ebd Allh rDy Allh EnhmA")[0]
        self.assertEqual(len(hc.drop_honorifics(hc.words_of(anhuma))), 2)


class Numbers(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(hc.number_at_start(f"12 - {KATABA}"), 12)
        self.assertEqual(hc.number_at_start(f"(12) - {KATABA}"), 12)
        self.assertEqual(hc.number_at_start(f"[345] {KATABA}"), 345)
        self.assertEqual(hc.number_at_start(f"3/ 77 - {KATABA}"), 77)
        self.assertEqual(hc.number_at_start(A("661 662 20 2D 20") + KATABA), 12)   # Arabic-Indic digits

    def test_not_a_number(self):
        self.assertIsNone(hc.number_at_start(f"{KATABA} 12 - {KATABA}"))
        self.assertIsNone(hc.number_at_start("1999"))


class Layouts(unittest.TestCase):
    def test_shamela_page_order_and_markup(self):
        pages = [{"page_id": 2, "body": f"<span data-type='title'>{KATABA}</span>\r{AHMAD_HAMZA}"},
                 {"page_id": 1, "body": f"{KATABA_V}\r\r"}]
        self.assertEqual(hc.shamela_lines(pages), [(KATABA_V, 1), (KATABA, 2), (AHMAD_HAMZA, 2)])

    def test_openiti(self):
        text = (f"######OpenITI#\n#META# x\n#META#Header#End#\n\n# {KATABA}\n~~{AHMAD_HAMZA} PageV01P002\n"
                f"### | 7 - {KATABA_V} ms12\n")
        self.assertEqual(hc.openiti_lines(text), [(f"{KATABA} {AHMAD_HAMZA}", 2), (f"7 - {KATABA_V}", 2)])


class Grams(unittest.TestCase):
    def test_grams_are_stable(self):
        ws = [word(i) for i in range(7)]
        self.assertEqual(len(hc.grams(ws)), 3)
        self.assertEqual(hc.grams(ws)[0], hc.gram_hash(ws[:5]))
        self.assertEqual(hc.grams(ws[:4]), [])

    def test_longest_increasing(self):
        seq = [1, 2, 1, 2, 3, 3, 4, 10, 5]
        idx = hc.longest_increasing(seq)
        self.assertEqual([seq[i] for i in idx], [1, 2, 3, 4, 5])
        self.assertEqual(hc.longest_increasing([]), [])


class NumberGroup(unittest.TestCase):
    def test_neighbours_kept_far_keys_dropped(self):
        order = {f"m:{i}": i for i in range(100)}
        # Abd al-Baqi style: one number for three consecutive chains, confirmed on the first
        self.assertEqual(hc.number_group(["m:10", "m:11", "m:12"], ["m:10"], order), {"m:10", "m:11", "m:12"})
        # Malik style: the same number in three kitabs, far apart
        self.assertEqual(hc.number_group(["m:5", "m:40", "m:80"], ["m:40"], order), {"m:40"})


class Compare(unittest.TestCase):
    def test_counts(self):
        ours = [(KATABA_V, KATABA), (AHMAD_HAMZA, AHMAD_BARE), (KATABA, KATABA)]
        theirs = [(KATABA_V, KATABA), (AHMAD_BARE, AHMAD_BARE), (word(3), hc.fold(word(3)))]
        r = hc.compare_words(ours, theirs)
        self.assertEqual((r["words"], r["matched"], r["differ"]), (3, 2, 1))
        self.assertEqual((r["marks_both"], r["marks_same"]), (1, 1))


class FakeOurs(hc.Ours):
    """Two hadith of collection 'x', numbered 1 and 2 (print_number) but keyed 10 and 20."""

    def __init__(self):
        self.keys = {"x": ["x:10", "x:20"]}
        self.words = {"x:10": [(word(i), word(i)) for i in range(0, 30)],
                      "x:20": [(word(i), word(i)) for i in range(100, 130)]}
        self.numbers = {"x": {"print_number": defaultdict(list, {1: ["x:10"], 2: ["x:20"]}),
                              "key": defaultdict(list, {10: ["x:10"], 20: ["x:20"]})}}
        self._index = {}
        self._phrases = {}


class Against(unittest.TestCase):
    def test_printed_numbered_and_text(self):
        ours = FakeOurs()
        lines = ["1 - " + " ".join(word(i) for i in range(0, 30)),
                 " ".join(word(i) for i in range(500, 520)),
                 "2 - " + " ".join(word(i) for i in range(100, 128)) + " " + word(999) + " " + word(129),
                 "5 - " + word(700)]
        tokens, starts = [], []
        for line in lines:
            n = hc.number_at_start(line)
            if n is not None:
                starts.append((len(tokens), n))
            tokens += hc.words_of(line)
        r = hc.check_against("x", tokens, hc.grams([f for _, f in tokens]), starts, ours)
        self.assertEqual(r["printed"], 2)
        self.assertEqual(r["best_scheme"], "print_number")
        self.assertEqual(r["schemes"]["print_number"]["agree"], 2)
        self.assertEqual(r["schemes"]["key"]["agree"], 0)
        self.assertEqual(r["reached"], 2)
        self.assertEqual(r["unreached"], [])
        self.assertEqual(r["text"], {"identical": 1, "1-2 words": 1, "words": 60, "words_differ": 1})


class Phrases(unittest.TestCase):
    def run_copy(self, lines):
        ours = FakeOurs()
        tokens, starts = [], []
        for line in lines:
            n = hc.number_at_start(line)
            if n is not None:
                starts.append((len(tokens), n))
            tokens += hc.words_of(line)
        return hc.check_against("x", tokens, hc.grams([f for _, f in tokens]), starts, ours)

    def test_comment_without_the_hadith_is_confirmed_by_phrases(self):
        # each comment quotes two 3-word phrases of its hadith, never 5 words in a row
        r = self.run_copy(["1 - " + " ".join(word(i) for i in (500, 1, 2, 3, 501, 10, 11, 12, 502)),
                           "2 - " + " ".join(word(i) for i in (503, 104, 105, 106, 504, 120, 121, 122))])
        s = r["schemes"]["print_number"]
        self.assertEqual(r["printed"], 0)
        self.assertEqual((s["agree"], s["phrase_agree"], s["confirmed"]), (0, 2, 2))
        self.assertEqual(r["reached"], 2)

    def test_one_phrase_is_not_enough(self):
        r = self.run_copy(["1 - " + " ".join(word(i) for i in (500, 1, 2, 3, 501)),
                           "2 - " + " ".join(word(i) for i in (503, 504))])
        self.assertEqual(r["schemes"]["print_number"]["confirmed"], 0)
        self.assertEqual(sorted(r["unreached"]), ["x:10", "x:20"])


if __name__ == "__main__":
    unittest.main()
