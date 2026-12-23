"""Tests for r04_taqrib_fill.py: the block JK's typing gives before Shamela's first page, its page
markers, the join and the proof. The text is made up (letters as escapes), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r04_taqrib_fill*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r04_taqrib_fill as r04  # noqa: E402

A, B, D, M, N, H = "\u0627", "\u0628", "\u062F", "\u0645", "\u0646", "\u0647"     # made-up words
W1, W2, W3, W4 = A + B + D, M + N + H, D + A + M, H + B + N
SH1, SH2 = N + D + B + M + A + H, B + M + H + D + N + A                         # Shamela's first words

JK = ("#META#Header#Begin#\n#META#Header#End#\n\n### | \n"
      f"# {W1} {W2} | {W3}\n~~{W4} | PageV01P073 | {W2}\n"
      f"# {W3} ms001 {W1} . | PageV01P074\n# {W4} {W2}\n"
      f"# {SH1} {SH2} {W1} {W2} {W3}\n### $ 1 {W4}\n")
INTRO = f'<page n="75"/>{SH1} {SH2} {W1} {W2} {W3}\n'


class Block(unittest.TestCase):
    def setUp(self):
        self.text = r04.openiti_text(JK)

    def test_letters_keep_their_places(self):
        lt, pos = r04.letters("\u0623" + B + " \u0649")
        self.assertEqual(lt, A + B + "\u064A")
        self.assertEqual(pos, [0, 1, 3])

    def test_the_block_starts_at_the_first_line_with_letters(self):
        self.assertTrue(self.text[r04.block_start(self.text):].startswith("# " + W1))

    def test_the_join_is_at_the_start_of_jk_s_line(self):
        start = r04.block_start(self.text)
        first = r04.letters(INTRO)[0][:10]
        join = r04.find_join(self.text, start, len(self.text), first)
        end = r04.block_end(self.text, join)
        self.assertEqual(self.text[end:join], "# ")
        self.assertTrue(self.text[:end].endswith(f"{W2}\n"))

    def test_a_join_inside_a_line_stops(self):
        text = f"# {W1} {SH1} {SH2}\n"
        with self.assertRaises(SystemExit):
            r04.block_end(text, text.index(SH1))

    def test_a_join_found_twice_stops(self):
        text = f"# {SH1} {SH2}\n# {SH1} {SH2}\n"
        with self.assertRaises(SystemExit):
            r04.find_join(text, 0, len(text), r04.letters(SH1 + SH2)[0])

    def test_jk_s_markers_become_ours_and_back(self):
        raw = f"{W1} | PageV01P073 | {W2} PageV01P074\n"
        block = r04.ours(raw)
        self.assertEqual(block, f'<page n="73"/>{W1} | <page n="74"/> | {W2} <page n="75"/>\n')
        self.assertEqual(r04.back_to_jk(block), raw)
        with self.assertRaises(SystemExit):
            r04.ours(f"{W1} PageV01P073\n")                           # a turn missing
        with self.assertRaises(SystemExit):
            r04.ours(f"{W1} PageV01P073 PageV01P074 PageV01P075\n")   # a turn too many


class Fill(unittest.TestCase):
    RECORDS = [("intro", INTRO), ("1", f"\u0661- {W4}\n")]

    def test_fill_puts_jk_s_block_before_shamela_s_text(self):
        new, info = r04.fill(self.RECORDS, r04.openiti_text(JK))
        intro = new[0][1]
        self.assertTrue(intro.startswith('<page n="73"/># ' + W1))
        self.assertEqual(intro.count('<page n="75"/>'), 1)               # Shamela's own is taken out
        self.assertTrue(intro.endswith(f"{W4} {W2}\n{SH1} {SH2} {W1} {W2} {W3}\n"))
        self.assertEqual(new[1:], self.RECORDS[1:])
        self.assertTrue(info["join_reads_on_in_jk"])
        self.assertEqual(info["letters_on_page_75"], len(r04.letters(f"{W4}{W2}")[0]))
        self.assertEqual(r04.prove(self.RECORDS, new, info["_block"], info["_raw"], r04.openiti_text(JK)), [])

    def test_the_proof_finds_a_change(self):
        new, info = r04.fill(self.RECORDS, r04.openiti_text(JK))
        changed = [(new[0][0], new[0][1].replace(SH2, W1))] + new[1:]
        self.assertTrue(r04.prove(self.RECORDS, changed, info["_block"], info["_raw"], r04.openiti_text(JK)))
        other = new[:1] + [("1", f"\u0661- {W1}\n")]
        self.assertTrue(r04.prove(self.RECORDS, other, info["_block"], info["_raw"], r04.openiti_text(JK)))

    def test_only_an_unfilled_intro_is_filled(self):
        new, _ = r04.fill(self.RECORDS, r04.openiti_text(JK))
        with self.assertRaises(SystemExit):
            r04.fill(new, r04.openiti_text(JK))

    def test_entries_row(self):
        rows = [{"place": "intro", "page": "75", "note": ""}, {"place": "1", "page": "77", "note": ""}]
        out = r04.new_entries(rows)
        self.assertEqual(out[0], {"place": "intro", "page": "73", "note": r04.NOTE})
        self.assertEqual(out[1], rows[1])

    def test_ngram_share(self):
        self.assertEqual(r04.ngram_share(W1 + W2 + W3, W1 + W2 + W3 + W4), 1.0)
        self.assertEqual(r04.ngram_share(W1, W2), 0.0)


if __name__ == "__main__":
    unittest.main()
