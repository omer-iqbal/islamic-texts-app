"""Tests for d02_lisan_fill.py: letters and their offsets, the joins, the gaps between words, the page
turns (JK's, or Shia's where they differ), new entries in the block, the copies of a page, and the
proof that a block is JK's text. Made-up text of random letters: no source text.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_d02*"
"""

from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import d02_lisan_fill as f  # noqa: E402

# Letters (escapes only: no Arabic in code)
HAMZA, ALEF, HAMZA_ALEF, MAQSURA, YA, TA_M, HA = "\u0621", "\u0627", "\u0623", "\u0649", "\u064A", "\u0629", "\u0647"
FATHA = "\u064E"
LETTERS = [chr(c) for c in range(0x0628, 0x063B) if c != 0x0629] + [chr(c) for c in range(0x0641, 0x0649)]
H_, Q, L_, W_, R_, M_, S_ = "\u062D", "\u0642", "\u0644", "\u0648", "\u0631", "\u0645", "\u0633"


def words(rng: random.Random, n_letters: int) -> str:
    """Words of random letters, n_letters in all, with spaces between."""
    out, n = [], 0
    while n < n_letters:
        k = min(rng.randint(3, 6), n_letters - n)
        out.append("".join(rng.choice(LETTERS) for _ in range(k)))
        n += k
    return " ".join(out)


def mark(v: int, p: int) -> str:
    return f"PageV{v:02d}P{p:03d}"


class Letters(unittest.TestCase):
    def test_norm_index_offsets_and_forms(self):
        raw = "x" + HAMZA_ALEF + FATHA + "b" + HAMZA + MAQSURA + " " + TA_M
        s, at, after = f.norm_index(raw)
        self.assertEqual(s, ALEF + YA + HA)          # hamza alone left out; seats set to one form
        self.assertEqual(list(at), [1, 5, 7])
        self.assertEqual(list(after), [3, 6, 8])      # after the letter and its vowel marks

    def test_find_join_and_both_sides(self):
        rng = random.Random(1)
        x, lost, y = words(rng, 300), words(rng, 600), words(rng, 300)
        s = f.norm_index(x + " " + y)[0]
        t = f.norm_index(x + " " + lost + " " + y)[0]
        la = len(f.norm_index(x)[0])
        jn = f.find_join(s, la, t, la)
        self.assertEqual((jn["s"], jn["k"], jn["j"] - jn["k"]), (la, la, len(f.norm_index(lost)[0])))
        self.assertTrue(jn["at_page_end"])

    def test_extend_steps_over_a_small_difference(self):
        rng = random.Random(2)
        a, b = words(rng, 60).replace(" ", ""), words(rng, 60).replace(" ", "")
        s, t = a + "\u0641\u0635\u0644" + b, a + b      # three letters only one copy has
        i, k, stepped = f.extend(s, 0, t, 0, 1)
        self.assertEqual((i, k, stepped), (len(s), len(t), 3))


class Gaps(unittest.TestCase):
    def test_gap_head_keeps_what_belongs_to_the_word(self):
        w = H_ + Q + L_
        self.assertEqual(f.gap_head(w + ": \n" + w, 3), 4)              # the colon, not the line break
        self.assertEqual(f.gap_head(w + " ( 1 ) " + w, 3), 9)           # a note mark
        self.assertEqual(f.gap_head(w + " PageV13P097 " + w, 3), 3)     # a page marker starts the next
        self.assertEqual(f.gap_head(w + w, 3), 3)                       # words run together
        self.assertEqual(f.gap_head(w + ' <page n="1:2"/>' + w, 3), 3)

    def test_turn_at_steps_back_over_attached_punctuation_only(self):
        w = H_ + Q + L_
        self.assertEqual(f.turn_at(w + " (" + w, 5), 4)
        self.assertEqual(f.turn_at(w + "\n~~" + w, 6), 6)
        self.assertEqual(f.turn_at(w + w, 3), 3)

    def test_same_but_markers(self):
        w = H_ + Q + L_
        raw = w + " PageV01P002 " + w
        self.assertTrue(f.same_but_markers(w + ' <page n="1:3"/> ' + w, raw, 0))
        self.assertTrue(f.same_but_markers(w + ' <page n="1:3"/>' + w, raw, 1))
        self.assertFalse(f.same_but_markers(w + ' <page n="1:3"/>' + w + w, raw, 0))
        self.assertFalse(f.same_but_markers(w + " " + w, raw, 0))     # one space is not taken out here


class Fill(unittest.TestCase):
    """A made-up volume 2: the print has pages 3-6; Shamela's copy lost the end of page 4 and the
    start of page 5, and its 'page 4' runs on with the rest of page 5."""

    def setUp(self):
        rng = random.Random(7)
        self.p2, self.p3, self.p4a, self.p4b = (words(rng, n) for n in (300, 300, 150, 250))
        self.p5a, self.p5b, self.p6, self.p7 = (words(rng, n) for n in (400, 200, 300, 300))
        self.recs = [("vol:2", f'<page n="2:3"/>{self.p3}\n<page n="2:4"/>{self.p4a} {self.p5b}\n'
                               f'<page n="2:6"/>{self.p6}\n')]
        self.jk = self.openiti(self.p4b + " " + mark(2, 4) + " " + self.p5a)

    def openiti(self, middle: str) -> str:
        return (f"#META#Header#End#\n{self.p3[:50]} {mark(2, 2)} {self.p3} {mark(2, 3)} {self.p4a} "
                f"{middle} {self.p5b} {mark(2, 5)} {self.p6} {mark(2, 6)} {self.p7} {mark(2, 7)}\n")

    def test_the_block_is_inserted_at_the_join_with_jks_turn(self):
        recs, info = f.fill("2", [5], self.recs, self.jk.split("#META#Header#End#")[1],
                            self.jk.split("#META#Header#End#")[1], set(), {})
        text = "".join(t for _, t in recs)
        self.assertEqual(text, f'<page n="2:3"/>{self.p3}\n<page n="2:4"/>{self.p4a} {self.p4b} '
                               f'<page n="2:5"/> {self.p5a} {self.p5b}\n<page n="2:6"/>{self.p6}\n')
        self.assertEqual(info["letters_inserted"], len(f.norm_index(self.p4b + self.p5a)[0]))
        self.assertEqual(info["page_turns"][0]["from"], "jk")
        self.assertEqual(info["joins_read_on"], {"jk": [True, True], "shia": [True, True]})
        self.assertTrue(f.same_but_markers(info["_block"], info["_raw"], 0))

    def test_shias_turn_is_used_where_jks_is_far_from_it(self):
        cut = self.p5a.index(" ", 200)
        shia = self.openiti(self.p4b + " " + self.p5a[:cut] + " " + mark(2, 4) + self.p5a[cut:])
        body = lambda s: s.split("#META#Header#End#")[1]  # noqa: E731
        recs, info = f.fill("2", [5], self.recs, body(self.jk), body(shia), set(), {})
        turn = info["page_turns"][0]
        self.assertEqual(turn["from"], "shia")
        self.assertTrue(turn["jk_marker_taken_out"] and turn["space_taken_out"])
        text = "".join(t for _, t in recs)
        self.assertIn(f'{self.p4b} {self.p5a[:cut]} <page n="2:5"/>{self.p5a[cut + 1:]}', text)
        self.assertTrue(f.same_but_markers(info["_block"], info["_raw"], 1))

    def test_a_root_heading_in_the_block_starts_a_new_entry(self):
        root = R_ + M_ + S_
        middle = self.p4b + "\n# " + root + "\n# ] " + root + " : " + self.p5a[:200] + " " + mark(2, 4) + " " \
            + self.p5a[200:]
        jk = self.openiti(middle).split("#META#Header#End#")[1]
        recs, info = f.fill("2", [5], self.recs, jk, jk, {f.d01.bw(root)}, {})
        self.assertEqual([pl for pl, _ in recs], ["vol:2", f.d01.bw(root) + "-2"])
        self.assertTrue(recs[1][1].startswith("# " + root + "\n"))
        self.assertEqual(info["entries"], [(f.d01.bw(root) + "-2", "jk")])


class Copies(unittest.TestCase):
    def test_copies_of_a_span(self):
        w = H_ + Q + L_
        text = w + " " + w + " " + w
        self.assertEqual(f.copies_of(text, 0, len(text), [(4, 7)]), {"shamela4", "jk"})
        self.assertEqual(f.copies_of(text, 4, 7, [(4, 7)]), {"jk"})
        self.assertEqual(f.copies_of(text, 8, 11, [(4, 7)]), {"shamela4"})
        self.assertEqual(f.copies_of(text, 3, 4, [(4, 7)]), set())


if __name__ == "__main__":
    unittest.main()
