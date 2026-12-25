"""Tests for hadith_copy_read.py: a tagged Shamela copy read as books, chapters and hadith (made-up text)."""
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hadith_copy_read as hr  # noqa: E402

QAL = "\u0642\u064e\u0627\u0644\u064e"          # qala, vowelled
AN = "\u0639\u064e\u0646\u0652"
NAFI = "\u0646\u064e\u0627\u0641\u0650\u0639\u064c"
BAB = "\u0628\u064e\u0627\u0628\u064c"
KITAB = "\u0643\u0650\u062a\u064e\u0627\u0628\u064f"


def ind(n: int) -> str:
    return "".join(chr(0x0660 + int(c)) for c in str(n))


FILES = {
    "vol-00.md": f'<page n="0:1"/>\n{NAFI} {NAFI}\n',
    "vol-01.md": "\n".join([
        '<page n="1:5"/>', '<book n="1" chapter="1">', f"({ind(1)}) {KITAB}", "</book>",
        f"{QAL} {AN}",                                              # the chapter's own text
        '<page n="1:5"/>', '<hadith n="1">',
        f'{ind(1)} - ({ind(7)}) <a href="inr://man-1">{QAL} </a>{AN}', "", f"\u2997{ind(6)}\u2998",
        f"{NAFI}", "</hadith>",
        '<page n="1:6"/>', '<chapter n="2">', f"<span data-type='title' id=toc-2>({ind(2)}) {BAB}</span>",
        "</chapter>",
        "<hadith n=\"2\">", f"\u2997{ind(7)}\u2998", f"{ind(2)} - {QAL}<hadeeth-5>{AN}", "</hadith>",
        '<chapter n="3">', f"{BAB} </chapter>{AN}",
        '<hadith n="1" part="2">', f"{QAL}", "</hadith>",
        '<page n="1:8"/>', '<hadith n="3">', "</hadith>", ""]),
}


class ReadTest(unittest.TestCase):
    def setUp(self):
        self.st = Counter()
        self.books, self.chapters, self.units = hr.read("muslim", FILES, self.st)

    def test_hadith_text_number_and_page(self):
        u1, u2, u3 = self.units
        self.assertEqual((u1.n, u1.num, u1.abd_al_baqi, u1.vol, u1.page), ("1", "1", 7, 1, 5))
        # markup and page turns not shown; its second part goes on after the first
        self.assertEqual(u1.text, f"{QAL} {AN} {NAFI} {QAL}")
        # its first word is after the page turn: page 7; markup between two letters shows as a space
        self.assertEqual((u2.text, u2.num, u2.page), (f"{QAL} {AN}", "2", 7))
        self.assertEqual((u3.text, u3.page), ("", None))
        self.assertEqual(self.st["hadith with no text in the copy"], 1)
        self.assertEqual([u.chapter_no for u in self.units], [1, 2, 3])

    def test_titles_numbers_and_own_text(self):
        self.assertEqual([(b.book_no, b.title) for b in self.books], [(1, KITAB)])
        c1, c2, c3 = self.chapters
        self.assertEqual((c1.chapter_no, c1.number, c1.title, c1.intro, c1.page), (1, "1", KITAB, [f"{QAL} {AN}"], 5))
        self.assertEqual((c2.number, c2.title, c2.page), ("2", BAB, 6))
        self.assertEqual((c3.title, c3.intro), (BAB, [AN]))
        self.assertGreater(self.st["characters before the first tag (not shown)"], 0)

    def test_a_tag_closing_out_of_order_stops(self):
        with self.assertRaises(hr.ReadError):
            hr.read("muslim", {"vol-01.md": '<page n="1:1"/>\n<hadith n="1">\n</chapter>\n'})
        with self.assertRaises(hr.ReadError):
            hr.read("muslim", {"vol-01.md": '<page n="1:1"/>\n<hadith n="1">\n</hadith>\n<hadith n="1">\n</hadith>\n'})


if __name__ == "__main__":
    unittest.main()
