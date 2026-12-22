"""Tests for tafsir_places.py: where each ayah's passage starts in a tafsir copy.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_tafsir_places*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import tafsir_places as tp  # noqa: E402

BW = {"A": 0x627, "b": 0x628, "t": 0x62A, "j": 0x62C, "H": 0x62D, "d": 0x62F, "r": 0x631, "s": 0x633,
      "S": 0x635, "E": 0x639, "f": 0x641, "q": 0x642, "k": 0x643, "l": 0x644, "m": 0x645, "n": 0x646,
      "h": 0x647, "w": 0x648, "y": 0x64A, "p": 0x629, "|": 0x622, "<": 0x625, ">": 0x623, "Y": 0x649,
      "z": 0x632, "x": 0x62E, "g": 0x63A, "D": 0x636, "T": 0x637, "*": 0x630}


def ar(s: str) -> str:
    """Arabic from Buckwalter (no Arabic literals in code)."""
    return "".join(chr(BW[c]) if c in BW else c for c in s)


def digits(n: int) -> str:
    return "".join(chr(0x660 + int(c)) for c in str(n))


FILLER = ar("wqAl fy *lk mn bEd")  # words of comment, between printed ayahs
OPEN, CLOSE = "\ufd3f", "\ufd3e"


def title(s: str) -> str:
    return f"<span data-type='title' id=toc-1>{s}</span>"


class Keys(unittest.TestCase):
    def test_uthmani_and_ordinary_spellings_agree(self):
        # long vowels and hamza seats dropped, ta marbuta as ha, marks ignored
        self.assertEqual(tp.key(ar("AlktAb")), tp.key(ar("Alktb")))
        self.assertEqual(tp.key(ar("rHmp")), tp.key(ar("rHmh")))
        self.assertEqual(tp.key(ar("ml") + "\u0670" + ar("k")), tp.key(ar("mAlk")))
        self.assertEqual(tp.key("(12)"), "")

    def test_sura_titles(self):
        for t in ("swrp Albqrp", "tfsyr swrp Albld", "Alqwl fy tfsyr Alswrp Alty y*kr fyhA Albqrp",
                  ">wl tfsyr Alswrp", "tfsyr swrty AlmEw*tyn"):
            self.assertTrue(tp.is_sura_title(ar(t)), t)
        for t in ("Alqwl fy t>wyl qwlh", "*kr mn qAl *lk", "Aljz' AlvAny"):
            self.assertFalse(tp.is_sura_title(ar(t)), t)


class LineStart(unittest.TestCase):
    def test_a_cut_on_a_pages_first_line_takes_the_marker(self):
        text = 'A\nB<page n="1:2"/>CD\nE'
        self.assertEqual(tp.line_start(text, text.index("CD") + 1), text.index("<page"))
        self.assertEqual(tp.line_start(text, text.index("E")), text.index("E"))
        self.assertEqual(tp.line_start(text, text.index("B")), text.index("B"))


class Anchors(unittest.TestCase):
    AYAHS = [(1, 1), (1, 2), (1, 3), (2, 1)]

    def test_anchors_and_adjacent_anchors(self):
        a = lambda n: f'<span id="aya-{n}"></span>'  # noqa: E731
        text = "intro\n" + a(1) + "x\n" + a(2) + a(3) + title("y") + "\nz\n" + a(4) + "w"
        cuts = tp.anchor_cuts(text, self.AYAHS)
        self.assertEqual([(c.surah, c.first, c.last) for c in cuts], [(1, 1, 1), (1, 2, 3), (2, 1, 1)])
        self.assertEqual(cuts[0].offset, text.index(a(1)))


class Headings(unittest.TestCase):
    def test_one_ayah_and_a_range_in_either_digits(self):
        one = title("[" + ar("swrp Albqrp") + " (2) : " + ar("|yp") + " 5]")
        rng = title("[" + ar("swrp Al>nEAm") + f" ({digits(6)}) : " + ar("Al|yAt") + f" {digits(8)} "
                    + ar("<lY") + f" {digits(10)}]")
        other = title(ar("Alqwl fy t>wyl"))
        text = "a\n" + one + "\nb\n" + other + "\nc\n" + rng + "\nd"
        cuts = tp.heading_cuts(text)
        self.assertEqual([(c.surah, c.first, c.last) for c in cuts], [(2, 5, 5), (6, 8, 10)])
        self.assertEqual([c.offset for c in cuts], [text.index(one), text.index(rng)])


QURAN = [(1, 1), (1, 2), (1, 3), (1, 4)]
WORDS = [ar(x).split() for x in ("Hmd llh rb AlEAlmyn", "AlrHmn AlrHym mlk ywm", "qAl rbk lmlykp jAEl",
                                 "kn fykwn wqDY Alhm")]


class VowelledHeadings(unittest.TestCase):
    def test_a_vowelled_heading_is_read_only_with_its_marks_set_aside(self):
        # al-Qurtubi: "[Sura al-Nisa' (4): ayatan 1]" with fatha and tanwin on "ayatan"
        head = "[" + ar("swrp AlnsA'") + " (" + digits(4) + "): " + ar("|y") + "\u064e" + ar("p") + "\u064b " + digits(1) + "]"
        text = "a\n" + title(head) + "\nb"
        self.assertEqual(tp.heading_cuts(text), [])
        self.assertEqual([(c.surah, c.first, c.last) for c in tp.heading_cuts(text, marks_aside=True)], [(4, 1, 1)])


class TextFinding(unittest.TestCase):
    def test_printed_ayahs_beat_an_earlier_quote(self):
        a1, a2, a3, a4 = (" ".join(w) for w in WORDS)
        text = (f"{OPEN}{a1} (1){CLOSE}\n{FILLER}: {a2} {FILLER}\n"
                f"{OPEN}{a2} ({digits(2)}) {a3} (3){CLOSE}\n{FILLER}\n{OPEN}{a4} (4){CLOSE}\nend")
        found = tp.find_ayahs(text, WORDS)
        keys, offs = tp.tokens(text)
        self.assertEqual(offs[found[1][0]], text.index(OPEN + a2) + 1)   # not the quote before it
        cuts, _ = tp.text_cuts(text, QURAN, WORDS)
        self.assertEqual([(c.first, c.last) for c in cuts], [(1, 1), (2, 3), (4, 4)])
        self.assertEqual(cuts[1].offset, text.index(OPEN + a2))

    def test_a_quote_fills_in_when_the_ayah_is_not_printed(self):
        a1, a2, a3, a4 = (" ".join(w) for w in WORDS)
        text = f"{OPEN}{a1}{CLOSE}\nx {a2} y\n{OPEN}{a3}{CLOSE}\n{OPEN}{a4}{CLOSE}"
        found = tp.find_ayahs(text, WORDS)
        self.assertTrue(all(found))

    def test_an_ayah_printed_out_of_order_is_left_out(self):
        a1, a2, a3, a4 = (" ".join(w) for w in WORDS)
        text = f"{OPEN}{a1}{CLOSE}\n{OPEN}{a3}{CLOSE}\n{OPEN}{a2}{CLOSE}\n{OPEN}{a4}{CLOSE}"
        found = tp.find_ayahs(text, WORDS)
        self.assertEqual(sum(1 for f in found if f), 3)
        positions = [f[0] for f in found if f]
        self.assertEqual(positions, sorted(positions))

    def test_short_ayahs_are_not_looked_for(self):
        self.assertEqual(tp.find_ayahs(ar("Alm") + " x", [[ar("Alm")]]), [None])

    def test_a_short_ayah_printed_in_the_opening_bracket_joins_the_range(self):
        # Ibn Kathir prints "Ya Sin (1) wal-Qur'an ... (2)": ayah 1 is too short to look for by its
        # words, but its number in the bracket that opens the passage puts it in the passage's range.
        a1, a2 = (" ".join(w) for w in WORDS[:2])
        ayahs, words = [(1, 1), (1, 2), (1, 3)], [[ar("ys")], WORDS[0], WORDS[1]]
        text = f'<page n="1:1"/>{OPEN}{ar("ys")} ({digits(1)}) {a1} ({digits(2)}){CLOSE}\n{FILLER}\n{OPEN}{a2} (3){CLOSE}\nend'
        cuts, found = tp.text_cuts(text, ayahs, words)
        self.assertIsNone(found[0])
        self.assertEqual([(c.first, c.last) for c in cuts], [(1, 2), (3, 3)])
        self.assertEqual(cuts[0].offset, 0)

    def test_widening_takes_only_ayahs_no_passage_has_and_keeps_the_range_unbroken(self):
        text = f"{OPEN}x (1) y (2){CLOSE}\nA\n{OPEN}z (4) w (6) v (7){CLOSE}\nB\nC {OPEN}u (9){CLOSE}"
        cuts = [tp.Cut(0, 1, 2, 2, "text"), tp.Cut(text.index("A") + 2, 1, 7, 7, "text"),
                tp.Cut(text.index("C"), 1, 8, 8, "text")]
        got = tp.widen_to_printed(text, cuts)
        self.assertEqual((got[0].first, got[0].last), (1, 2))   # ayah 1 joins
        self.assertEqual((got[1].first, got[1].last), (7, 7))   # 4 and 6 would leave 5 out: no change
        self.assertEqual((got[2].first, got[2].last), (8, 8))   # text before the bracket: not an opening



REFRAIN = ar("fbAy nEm rbkmA tk*bAn")  # the same words at ayahs 2 and 4, as surah 55's refrain


class Refrains(unittest.TestCase):
    """al-Baghawi, surah 55: he prints 55:19-21, quotes the refrain in his comment, then prints 55:22
    with the refrain after it. The chain took the quoted refrain as 55:23, so 55:22's printing no
    longer fitted, and 55:22 was linked to the passage before while its text was in the one after."""

    AYAHS = [(1, 1), (1, 2), (1, 3), (1, 4), (1, 5)]

    def words(self):
        return [WORDS[0], REFRAIN.split(), WORDS[1], REFRAIN.split(), WORDS[2]]

    def text(self):
        a, b, c = (" ".join(w) for w in WORDS[:3])
        comment = FILLER + " " + FILLER
        return (f"{OPEN}{a} (1) {REFRAIN} (2){CLOSE}\n{comment} {OPEN}{REFRAIN}{CLOSE} {comment}\n"
                f"{OPEN}{b} {REFRAIN} (4){CLOSE}\n{comment}\n{OPEN}{c} (5){CLOSE}\nend")

    def test_a_refrain_is_placed_by_its_neighbours(self):
        text, words = self.text(), self.words()
        found = tp.find_ayahs(text, words, self.AYAHS)
        keys, offs = tp.tokens(text)
        b_line = text.index(OPEN + " ".join(WORDS[1]))
        self.assertEqual(offs[found[2][0]], b_line + 1)                     # ayah 3, where it is printed
        self.assertEqual(offs[found[3][0]], b_line + 1 + len(" ".join(WORDS[1])) + 1)   # its refrain after it
        cuts, _ = tp.text_cuts(text, self.AYAHS, words)
        self.assertEqual([(c.first, c.last) for c in cuts], [(1, 2), (3, 4), (5, 5)])
        self.assertEqual(cuts[1].offset, b_line)

    def test_without_the_surah_the_chain_can_take_the_quote(self):
        # find_ayahs without ayahs (no surahs, so no repeats known): the old behaviour, kept for callers
        found = tp.find_ayahs(self.text(), self.words())
        self.assertIsNone(found[2])

    def test_repeated_nearby_is_within_ten_ayahs_of_one_surah(self):
        r, w = REFRAIN.split(), WORDS[0]
        ayahs = [(1, a) for a in range(1, 14)] + [(2, 1)]
        words = [r, w, r] + [[ar("Alm")]] * 9 + [r, r]   # one-word ayahs between: never repeats
        # ayahs 1 and 3 repeat each other; 13 is 10 away from 3, so it counts; 2:1 is another surah
        self.assertEqual(tp.repeated_nearby(ayahs, words), {0, 2, 12})
        short = [[ar("Alm")], w, [ar("Alm")]]
        self.assertEqual(tp.repeated_nearby([(1, 1), (1, 2), (1, 3)], short), set())   # under 3 words


class Spelling(unittest.TestCase):
    """An ayah printed in the commentary's spelling rather than the mushaf's."""

    def test_the_known_differences_are_set_aside(self):
        joined = (ar("fwlwA wjwhkm Hyv mA kntm").split(), ar("fwlwA wjwhkm HyvmA kntm"))   # "haythuma" as one
        layl = (ar("wAlyl k*lk ysr").split(), ar("wAllyl k*lk ysr"))                      # al-layl, three lams
        janna = (ar("fy jnt nEym").split(), ar("fy jnp nEym"))                            # open ta, ta marbuta
        words = [WORDS[0], joined[0], layl[0], janna[0], WORDS[2]]
        a, c = " ".join(WORDS[0]), " ".join(WORDS[2])
        text = (f"{OPEN}{a} (1){CLOSE}\n{FILLER}\n{OPEN}{joined[1]} (2){CLOSE}\n{FILLER}\n"
                f"{OPEN}{layl[1]} (3){CLOSE}\n{FILLER}\n{OPEN}{janna[1]} (4){CLOSE}\n{FILLER}\n{OPEN}{c} (5){CLOSE}")
        ayahs = [(1, a) for a in range(1, 6)]
        found = tp.find_ayahs(text, words, ayahs)
        keys, offs = tp.tokens(text)
        self.assertEqual(offs[found[1][0]], text.index(joined[1]))
        self.assertEqual(found[1][1] - found[1][0] + 1, 4, "four words as printed, five in the mushaf")
        self.assertEqual(offs[found[2][0]], text.index(layl[1]))
        self.assertEqual(offs[found[3][0]], text.index(janna[1]))
        cuts, _ = tp.text_cuts(text, ayahs, words)
        self.assertEqual([(c.first, c.last) for c in cuts], [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5)])

    def test_only_at_a_printed_spot(self):
        words = [WORDS[0], ar("wAlyl k*lk ysr").split(), WORDS[2]]
        a, c = " ".join(WORDS[0]), " ".join(WORDS[2])
        text = f"{OPEN}{a} (1){CLOSE}\n{FILLER} {ar('wAllyl k*lk ysr')} {FILLER}\n{OPEN}{c} (3){CLOSE}"
        self.assertIsNone(tp.find_ayahs(text, words, [(1, 1), (1, 2), (1, 3)])[1])   # a quote in the comment

    def test_a_different_word_is_not_a_spelling(self):
        words = [WORDS[0], ar("wAlyl k*lk ysr").split(), WORDS[2]]
        a, c = " ".join(WORDS[0]), " ".join(WORDS[2])
        text = f"{OPEN}{a} (1){CLOSE}\n{OPEN}{ar('wAlnhAr k*lk ysr')} (2){CLOSE}\n{OPEN}{c} (3){CLOSE}"
        self.assertIsNone(tp.find_ayahs(text, words, [(1, 1), (1, 2), (1, 3)])[1])

class SuraCuts(unittest.TestCase):
    def test_the_last_sura_title_before_a_surahs_first_passage(self):
        text = ("a\n" + title(ar("swrp AlfAtHp")) + "\n" + "h1\nx\n" + title(ar("swrp Albqrp")) + "\n" + "h2\n")
        cuts = [tp.Cut(text.index("h1"), 1, 1, 7, "heading"), tp.Cut(text.index("h2"), 2, 1, 5, "heading")]
        sura = tp.sura_cuts(text, cuts)
        self.assertEqual([(c.surah, c.first) for c in sura], [(1, 0), (2, 0)])
        self.assertEqual(sura[1].offset, text.index(title(ar("swrp Albqrp"))))


class SuraLines(unittest.TestCase):
    """Al-Baghawi: surah titles are plain lines, often at the top of a page."""

    def test_a_line_or_a_pages_first_line_that_opens_with_sura(self):
        text = (f'<page n="1:1"/>' + ar("mqdmp") + "\n" + ar("swrp AlfAtHp") + " x\nh1\n" + ar("swrp fy") + " y\n"
                + f'end<page n="1:2"/><span>' + ar("swrp") + "</span> " + ar("Albqrp") + "\nh2\n")
        cuts = [tp.Cut(text.index("h1"), 1, 1, 7, "text"), tp.Cut(text.index("h2"), 2, 1, 5, "text")]
        sura = tp.sura_line_cuts(text, cuts)
        self.assertEqual([(c.surah, c.first) for c in sura], [(1, 0), (2, 0)])
        self.assertEqual(sura[0].offset, text.index(ar("swrp AlfAtHp")))
        # the last such line before the surah's first passage: the page's first line, with its marker
        self.assertEqual(sura[1].offset, text.index('<page n="1:2"/>'))

    def test_no_sura_line_no_cut(self):
        text = "a\nh1\n" + ar("qAl") + " " + ar("swrp") + "\nh2\n"
        cuts = [tp.Cut(text.index("h1"), 1, 1, 7, "text"), tp.Cut(text.index("h2"), 2, 1, 5, "text")]
        self.assertEqual(tp.sura_line_cuts(text, cuts), [])


class PrintedOpenings(unittest.TestCase):
    """Al-Baghawi prints al-Rahman's "al-Rahman (1) 'allama al-Qur'an (2)": too short to be found by
    their words, so the surah's first passage would start at ayah 3 and its opening would fall in the
    surah before."""

    FIRST = {2: [tp.key(ar("AlrHmn"))]}

    def text(self, opening: str) -> str:
        return (f"{OPEN}x (7){CLOSE}\nh1\n{FILLER}\n{OPEN}{opening}{CLOSE}\n{FILLER}\n"
                f'{OPEN}{ar("Alr")}{CLOSE} {FILLER}\nh2 {OPEN}y (3){CLOSE}\n')

    def cuts(self, text):
        return [tp.Cut(text.index("h1"), 1, 7, 7, "text"), tp.Cut(text.index("h2"), 2, 3, 3, "text")]

    def test_the_bracket_that_prints_the_surahs_first_ayahs_with_their_numbers(self):
        text = self.text(f'{ar("AlrHmn")} ({digits(1)}) {ar("Elm Alqr|n")} ({digits(2)})')
        got = tp.printed_openings(text, self.cuts(text), self.FIRST)
        self.assertEqual([(c.surah, c.first, c.last) for c in got], [(2, 1, 2)])
        self.assertEqual(got[0].offset, text.index(OPEN + ar("AlrHmn")))

    def test_not_when_the_words_or_the_numbers_are_not_the_opening(self):
        for opening in (f'{ar("Elm")} ({digits(1)}) {ar("Alqr|n")} ({digits(2)})',   # not ayah 1's words
                        f'{ar("AlrHmn")} ({digits(1)}) {ar("Elm")} ({digits(3)})',   # numbers broken
                        f'{ar("AlrHmn")} ({digits(1)}) x (2) y (3)',                  # reaches the first passage
                        ar("AlrHmn")):                                                 # no numbers: a quote
            text = self.text(opening)
            self.assertEqual(tp.printed_openings(text, self.cuts(text), self.FIRST), [], opening)

    def test_not_for_a_surah_whose_first_passage_has_ayah_1(self):
        text = self.text(f'{ar("AlrHmn")} ({digits(1)})')
        cuts = [tp.Cut(text.index("h1"), 1, 7, 7, "text"), tp.Cut(text.index("h2"), 2, 1, 3, "text")]
        self.assertEqual(tp.printed_openings(text, cuts, self.FIRST), [])


if __name__ == "__main__":
    unittest.main()
