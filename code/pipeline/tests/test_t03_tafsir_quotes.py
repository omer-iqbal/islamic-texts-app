"""Tests for t03_tafsir_quotes.py: finding the Quran quotations in a tafsir passage and placing them.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_t03_tafsir*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import t03_tafsir_quotes as t3  # noqa: E402

BW = {"A": 0x627, "b": 0x628, "t": 0x62A, "j": 0x62C, "H": 0x62D, "d": 0x62F, "r": 0x631, "s": 0x633,
      "S": 0x635, "E": 0x639, "f": 0x641, "q": 0x642, "k": 0x643, "l": 0x644, "m": 0x645, "n": 0x646,
      "h": 0x647, "w": 0x648, "y": 0x64A, "p": 0x629, "z": 0x632, "x": 0x62E, "g": 0x63A, "D": 0x636,
      "T": 0x637, "*": 0x630, "'": 0x621}
FATHA = chr(0x64E)
OPEN, CLOSE = chr(0xFD3F), chr(0xFD3E)


def ar(s: str) -> str:
    """Arabic from Buckwalter (no Arabic literals in code)."""
    return "".join(chr(BW[c]) if c in BW else c for c in s)


def vowel(s: str) -> str:
    """Every letter given a fatha: how a voweled quotation looks."""
    return "".join(c + FATHA if c.isalpha() else c for c in s)


def digits(n: int) -> str:
    return "".join(chr(0x660 + int(c)) for c in str(n))


# A made-up Quran: (surah, ayah) -> words. "qrb bEd" ("near far") is in 1:2 and 2:3; "Hsn" in 1:1 and 2:1.
AYAT = {
    (1, 1): "Hmd rbk fy SbH",
    (1, 2): "qrb bEd jbl nhr",
    (1, 3): "*hb fDp swq tjr",
    (2, 1): "Hsn ktb qlm lwH",
    (2, 2): "Sbr Skr rDy xwf",
    (2, 3): "qrb bEd smk Tyr",
    (2, 4): "nwr Zlm brq rEd mTr sHb",
}
FILLER = ar("wqAl fy *lk mn bEd")   # ordinary words of comment


def quran() -> t3.Quran:
    rows = [(s, a, w, ar(word)) for (s, a), ws in AYAT.items() for w, word in enumerate(ws.split(), 1)]
    return t3.Quran.of(rows, [(1, ar("Alfjr")), (2, ar("AlbHr"))])


class Index(unittest.TestCase):
    def test_places_of_one_two_and_more_words(self):
        q = quran()
        self.assertEqual(len(q.places([t3.tp.key(ar("qrb"))])), 2)
        two = q.places([t3.tp.key(ar(w)) for w in ("qrb", "bEd")])
        self.assertEqual([q.where[p][:2] for p in two], [(1, 2), (2, 3)])
        four = q.places([t3.tp.key(ar(w)) for w in "qrb bEd jbl nhr".split()])
        self.assertEqual([q.where[p] for p in four], [(1, 2, 1)])
        self.assertEqual(q.places([t3.tp.key(ar(w)) for w in "qrb bEd nhr".split()]), [])

    def test_surah_names_keep_their_long_vowels(self):
        # al-Nisa' and al-Nas have the same letters once long vowels are dropped; names must not
        self.assertNotEqual(t3.name_key(ar("AlnsA'")), t3.name_key(ar("AlnAs")))
        self.assertEqual(t3.name_key(ar("swrp AlbHr")), t3.name_key(ar("AlbHr")))


class Marked(unittest.TestCase):
    def test_spans(self):
        text = (f"{OPEN}{ar('qrb bEd')} ({digits(2)}){CLOSE} {FILLER} ({vowel(ar('Sbr Skr'))}) "
                f"({ar('ktAb Alnfqp')}) (12)")
        spans = t3.marked_spans(text, ("ornate", "paren"))
        self.assertEqual([m for _, _, m in spans], ["ornate", "paren"])   # the number and the unvoweled: no
        self.assertEqual(text[spans[1][0]:spans[1][1]], f"({vowel(ar('Sbr Skr'))})")
        # a round bracket holding an ornate one is not a quotation of its own: they would overlap
        text = f"({vowel(ar('Sbr'))} {OPEN}{ar('qrb bEd')}{CLOSE} {vowel(ar('Skr'))})"
        self.assertEqual([m for _, _, m in t3.marked_spans(text, ("ornate", "paren"))], ["ornate"])

    def test_in_the_passages_ayahs_first_then_the_surah_nearest_then_unique(self):
        q = quran()
        text = f"{FILLER} {OPEN}{ar('qrb bEd')}{CLOSE} {FILLER}"
        rows = t3.find_quotes(text, (2, 3, 4), ("ornate",), q)
        self.assertEqual((rows[0]["surah"], rows[0]["ayah"], rows[0]["word"], rows[0]["how"]), (2, 3, 1, "range"))
        self.assertEqual((rows[0]["start"], rows[0]["end"]), (text.index(OPEN), text.index(CLOSE) + 1))
        rows = t3.find_quotes(text, (1, 3, 3), ("ornate",), q)
        self.assertEqual((rows[0]["surah"], rows[0]["ayah"], rows[0]["how"]), (1, 2, "surah"))
        text = f"{OPEN}{ar('nwr Zlm brq')}{CLOSE}"
        rows = t3.find_quotes(text, (1, 1, 1), ("ornate",), q)
        self.assertEqual((rows[0]["surah"], rows[0]["ayah"], rows[0]["to_word"], rows[0]["how"]), (2, 4, 3, "unique"))

    def test_a_reference_after_a_footnote_marker_decides_and_its_surah_name_counts(self):
        q = quran()
        ref = lambda name, n: f" (\u00ac{digits(5)}) [{ar(name)}: {digits(n)}]"   # noqa: E731
        text = f"{OPEN}{ar('qrb bEd')}{CLOSE}" + ref("AlbHr", 3)
        rows = t3.find_quotes(text, (1, 1, 1), ("ornate",), q)
        self.assertEqual((rows[0]["surah"], rows[0]["ayah"], rows[0]["how"]), (2, 3, "reference"))
        # the print's ayah number is off: the named surah still decides
        text = f"{OPEN}{ar('qrb bEd')}{CLOSE}" + ref("Alfjr", 7)
        rows = t3.find_quotes(text, (2, 1, 1), ("ornate",), q)
        self.assertEqual((rows[0]["surah"], rows[0]["ayah"], rows[0]["how"]), (1, 2, "reference"))

    def test_one_word_is_linked_only_in_the_passages_ayahs(self):
        q = quran()
        text = f"{OPEN}{ar('Hsn')}{CLOSE}"
        self.assertEqual(t3.find_quotes(text, (1, 2, 3), ("ornate",), q), [])
        self.assertEqual(t3.find_quotes(text, (2, 1, 2), ("ornate",), q)[0]["ayah"], 1)

    def test_a_round_bracket_holding_a_surahs_name_names_the_surah(self):
        # "(Al 'Imran)" is a reference to the surah, though its words are in 3:33 alone.
        rows = [(s, a, w, ar(word)) for (s, a), ws in AYAT.items() for w, word in enumerate(ws.split(), 1)]
        q = t3.Quran.of(rows, [(1, ar("Alfjr")), (2, ar("nwr Zlm"))])
        counts = t3.Counter()
        text = f"{FILLER} ({vowel(ar('nwr Zlm'))}) {FILLER}"
        self.assertEqual(t3.find_quotes(text, (1, 1, 1), ("paren",), q, counts), [])
        self.assertEqual(counts["paren: a surah's name"], 1)
        self.assertEqual(t3.find_quotes(text, (2, 4, 4), ("paren",), q)[0]["how"], "range")
        ornate = f"{OPEN}{ar('nwr Zlm')}{CLOSE}"   # the Quran's own brackets: still the only place
        self.assertEqual(t3.find_quotes(ornate, (1, 1, 1), ("ornate",), q)[0]["how"], "unique")

    def test_the_longest_opening_run_when_the_rest_is_not_quran(self):
        q = quran()
        counts = t3.Counter()
        text = f"{OPEN}{ar('nwr Zlm brq ktAb qlm')}{CLOSE} {OPEN}{ar('ktAb Alnfqp mAl')}{CLOSE}"
        rows = t3.find_quotes(text, (2, 4, 4), ("ornate",), q, counts)
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["ayah"], rows[0]["word"], rows[0]["to_word"], rows[0]["how"]), (4, 1, 3, "range+start"))
        self.assertEqual(counts["ornate: not Quran words"], 1)


class Plain(unittest.TestCase):
    def test_runs_stop_at_brackets_tags_and_full_stops(self):
        q = quran()
        run = ar("nwr Zlm brq rEd mTr sHb")
        text = f"{FILLER} {run} {FILLER}"
        runs = t3.plain_runs(text, q)
        self.assertEqual([(text[s:e], len(ks)) for s, e, ks in runs], [(run, 6)])
        for cut in (". ", "<page n=\"1:2\"/>", f" ({FILLER}) "):
            text = f"{ar('nwr Zlm brq')}{cut}{ar('rEd mTr sHb')}"
            self.assertEqual(t3.plain_runs(text, q), [], cut)

    def test_short_runs_only_in_the_passages_ayahs_unless_a_reference_says(self):
        q = quran()
        text = f"{FILLER} {ar('Sbr Skr rDy xwf')} {FILLER}"
        self.assertEqual(t3.find_quotes(text, (1, 1, 3), ("plain",), q), [])
        self.assertEqual(t3.find_quotes(text, (2, 1, 3), ("plain",), q)[0]["how"], "range")
        text = f"{FILLER} {ar('Sbr Skr rDy xwf')} [{ar('AlbHr')}: {digits(2)}]"
        self.assertEqual(t3.find_quotes(text, (1, 1, 3), ("plain",), q)[0]["how"], "reference")

    def test_where_the_quran_is_voweled_an_unvoweled_run_elsewhere_is_not_linked(self):
        q = quran()
        bare, voweled = ar("nwr Zlm brq rEd mTr sHb"), vowel(ar("nwr Zlm brq rEd mTr sHb"))
        self.assertEqual(t3.find_quotes(bare, (1, 1, 1), ("plain",), q, plain_voweled=True), [])
        self.assertEqual(t3.find_quotes(voweled, (1, 1, 1), ("plain",), q, plain_voweled=True)[0]["how"], "unique")
        self.assertEqual(t3.find_quotes(bare, (2, 4, 4), ("plain",), q, plain_voweled=True)[0]["how"], "range")


class WriteOnce(unittest.TestCase):
    def test_a_different_file_is_replaced_only_with_replace(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "quotes.csv"
            self.assertEqual(t3.write_once(p, "a", False), "new")
            self.assertEqual(t3.write_once(p, "a", False), "same")
            with self.assertRaises(SystemExit):
                t3.write_once(p, "b", False)
            self.assertEqual(p.read_text(), "a")
            self.assertEqual(t3.write_once(p, "b", True), "replaced")


if __name__ == "__main__":
    unittest.main()
