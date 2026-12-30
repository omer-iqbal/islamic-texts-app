"""Tests of 18_yusuf_ali_note_pages.py, on made-up text."""

import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402

p18 = common.load_script("18_yusuf_ali_note_pages.py")


def words(start: int, n: int) -> list[str]:
    """n words found nowhere else."""
    digits = str.maketrans("0123456789", "abcdefghij")
    return [f"w{i}x".translate(digits) for i in range(start, start + n)]


V = {p: words(100 * p, 9) for p in (20, 21, 23)}        # the verses of each page; page 22 has only notes
N = {str(n): words(1000 * n, 20) for n in range(1, 7)}


def line(*parts) -> str:
    return " ".join(w for x in parts for w in ([x] if isinstance(x, str) else x))


class NotePages(unittest.TestCase):
    def place(self, lines, settled=None, verse_page=None):
        self.counts = Counter()
        typed = [(20, V[20]), (21, V[21]), (22, []), (23, V[23])]
        return p18.place(N, verse_page or dict.fromkeys(N, 20), typed, lines, settled or {}, self.counts)

    def test_a_note_is_on_the_page_whose_top_comes_last_before_it(self):
        lines = ["20", line(V[20]), line("1.", N["1"]), line("2.", N["2"]), "21", line(V[21]), line("3.", N["3"]),
                 "  22 ", line("more", N["3"][5:]), line("4.", N["4"]), "23", line(V[23]), line("5.", N["5"]), line("6.", N["6"])]
        pages = {"1": 20, "2": 20, "3": 21, "4": 22, "5": 23, "6": 23}
        self.assertEqual(self.place(lines), (pages, []))
        # without the number at the top, the verses still tell the page; a stray number tells nothing
        lines[4], lines[10] = "", "20"
        self.assertEqual(self.place(lines), (pages, []))
        # the page that has no verses is known only by its number
        lines[7] = ""
        self.assertEqual(self.place(lines)[1], ["note 3: its page is not settled: 21 to 22", "note 4: its page is not settled: 21 to 22"])
        self.assertEqual(self.place(lines, {"3": 21, "4": 22}), (pages, []))
        self.assertIn("first 77", self.place(lines, {"77": 21})[1][0])

    def test_a_note_that_the_machine_read_badly(self):
        bad = line("2.", "zq", "zr")
        lines = ["20", line(V[20]), line("1.", N["1"]), "21", line(V[21]), bad, line("3.", N["3"]), "22", line("4.", N["4"]),
                 "23", line(V[23]), line("5.", N["5"]), line("6.", N["6"])]
        pages, errors = self.place(lines)
        self.assertEqual((pages["2"], errors, self.counts["notes found by their number"]), (21, [], 1))
        lines[5] = "zq zr"
        self.assertEqual(self.place(lines)[1], ["note 2: its page is not settled: 20 to 21"])
        # its verse starts on the later of the two pages
        self.assertEqual(self.place(lines, verse_page={**dict.fromkeys(N, 20), "2": 21})[0]["2"], 21)

    def test_what_is_checked(self):
        verses = {(1, 1): 20, (1, 2): 21}
        self.assertEqual(p18.check({(1, 1, "1"): 20, (1, 1, "2"): 21, (1, 2, "3"): 22}, verses), [])
        self.assertIn("before that of the note before it", p18.check({(1, 1, "1"): 21, (1, 1, "2"): 20}, verses)[0])
        self.assertIn("its verse starts on 21", p18.check({(1, 2, "1"): 23}, verses)[0])

    def test_the_typed_copys_pages(self):
        a = '<html><a name="page_20"><font>p. 20</font></a><h5>HEAD</h5><p>1. One <i>two</i></p><a name="page_21">p. 21</a><p>three</p>'
        b = '<a name="page_22">p. 22</a><p>four<span class="margnote">5</span></p><p class="filenav">Next</p>'
        self.assertEqual(p18.typed_pages([a, b]), [(20, ["one", "two"]), (21, ["three"]), (22, ["four"])])

    def test_pages_that_grow_with_their_places(self):
        self.assertEqual(p18.in_order([(5, 20), (9, 90), (12, 21), (30, 22), (31, 21)]), [(5, 20), (12, 21), (30, 22)])


if __name__ == "__main__":
    unittest.main()
