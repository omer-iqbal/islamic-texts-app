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
        self.assertEqual((u3.text, u3.vol, u3.page), ("", 1, 8))        # no text: where its tag stands
        self.assertEqual(self.st["hadith with no text in the copy"], 1)
        self.assertEqual([u.chapter_no for u in self.units], [1, 2, 3])

    def test_muslim_further_chains_and_two_numbers(self):
        """The print's "(...)": the copy's mim line repeats the number before it and gives the hadith it goes
        on; "(2914/ 2913)": two numbers. Their numbers are read, their text left as it is (isnad.csv)."""
        mim = "\u0645"
        lines = [f"{ind(67)} - {mim} - ({ind(2913)}) {QAL}", f"{ind(87)} {mim} - ({ind(1428)}) {QAL}",
                 f"{ind(17)} - {mim} {ind(2)} - ({ind(2170)}) {QAL}", f"{ind(151)} - {mim}- ({ind(2242)}) {QAL}",
                 f"{ind(69)} - ({ind(2914)}/ {ind(2913)}) {QAL}", f"{ind(69)} - {mim} - ({ind(2914)}/ {ind(2913)}) {QAL}",
                 f"{ind(70)} - ({ind(2915)}) {QAL}"]
        body = ['<page n="1:5"/>'] + [x for i, t in enumerate(lines, 1) for x in (f'<hadith n="{i}">', t, "</hadith>")]
        st = Counter()
        _, _, units = hr.read("muslim", {"vol-01.md": "\n".join(body + [""])}, st)
        got = [(u.num, u.abd_al_baqi, u.abd_al_baqi_also, u.continues) for u in units]
        self.assertEqual(got, [("67", 2913, [], True), ("87", 1428, [], True), ("17", 2170, [], True),
                               ("151", 2242, [], True), ("69", 2914, [2913], False), ("69", 2914, [2913], True),
                               ("70", 2915, [], False)])
        self.assertEqual(units[0].text, f"{mim} - ({ind(2913)}) {QAL}")      # left as it is
        self.assertEqual(units[1].text, f"{ind(87)} {mim} - ({ind(1428)}) {QAL}")
        self.assertEqual(units[6].text, QAL)                                   # the usual bracket: not shown
        self.assertEqual(st["muslim: further chains, mim (the print's (...))"], 5)
        self.assertEqual(st["muslim: two numbers in one bracket"], 1)

    def test_not_a_further_chain(self):
        st = Counter()
        _, _, units = hr.read("muslim", {"vol-01.md": "\n".join(
            ['<page n="1:5"/>', '<hadith n="1">', f"{ind(94)} - {QAL} {AN}", "</hadith>",
             '<hadith n="2">', f"{ind(5)} \u0645{QAL}", "</hadith>", ""])}, st)
        self.assertEqual([(u.num, u.abd_al_baqi, u.continues) for u in units], [("94", None, False), (None, None, False)])

    def test_titles_numbers_and_own_text(self):
        self.assertEqual([(b.book_no, b.title) for b in self.books], [(1, KITAB)])
        c1, c2, c3 = self.chapters
        self.assertEqual((c1.chapter_no, c1.number, c1.title, c1.intro, c1.page), (1, "1", KITAB, [f"{QAL} {AN}"], 5))
        self.assertEqual((c2.number, c2.title, c2.page), ("2", BAB, 6))
        self.assertEqual((c3.title, c3.intro), (BAB, [AN]))
        self.assertGreater(self.st["characters before the first tag (not shown)"], 0)

    def test_page_lines_out_of_order_are_not_used(self):
        self.assertEqual(hr.in_order([463, 463, 5, 5, 6]), [False, False, True, True, True])
        self.assertEqual(hr.in_order([8, 9, 1, 10]), [True, True, False, True])
        self.assertEqual(hr.in_order([]), [])
        files = {
            "vol-01.md": "\n".join(['<page n="1:8"/>', BAB, '<page n="1:9"/>', '<hadith n="1">', QAL, "</hadith>",
                                    '<page n="1:1"/>', '<hadith n="2">', QAL, "</hadith>",       # a page 1 between 9 and 10
                                    '<page n="1:10"/>', '<hadith n="3">', QAL, "</hadith>", ""]),
            "vol-02.md": "\n".join(['<page n="2:10"/>', '<hadith n="4">', f"{QAL} \u2997{ind(4)}\u2998 {AN}",
                                    "</hadith>", '<chapter n="2">', BAB, "</chapter>",          # the part before's page
                                    '<page n="2:5"/>', '<hadith n="5">', QAL, "</hadith>", ""]),
        }
        st = Counter()
        _, chapters, units = hr.read("tirmidhi", files, st)
        self.assertEqual([(u.vol, u.page) for u in units], [(1, 9), (1, 9), (1, 10), (None, None), (2, 5)])
        self.assertEqual((chapters[0].vol, chapters[0].page), (None, None))
        self.assertEqual(st["page lines out of their volume's page order (not used)"], 2)
        self.assertEqual(st["hadith and chapters with no page in the copy"], 2)

    def test_a_tag_closing_out_of_order_stops(self):
        with self.assertRaises(hr.ReadError):
            hr.read("muslim", {"vol-01.md": '<page n="1:1"/>\n<hadith n="1">\n</chapter>\n'})
        with self.assertRaises(hr.ReadError):
            hr.read("muslim", {"vol-01.md": '<page n="1:1"/>\n<hadith n="1">\n</hadith>\n<hadith n="1">\n</hadith>\n'})

    def test_numbers_printed_with_a_hadith_and_split_hadith(self):
        mim = "(\u0645)"
        files = {"vol-01.md": "\n".join([
            '<page n="1:1"/>', '<hadith n="408">', f"{ind(408)} - {ind(409)} - {QAL} {AN}", "</hadith>",
            '<hadith n="4246">', f"{ind(4246)} {ind(4247)} - {QAL}", "</hadith>",
            '<hadith n="4456">', f"{ind(4456)} - {ind(4457)} {QAL}", "</hadith>",
            '<hadith n="5490">', f"{ind(5490)} - {QAL}", "</hadith>",
            '<hadith n="5491" split="5490">', f"{ind(5491)} {mim} - {AN}", "</hadith>",
            '<hadith n="7">', f"{ind(7)} - {ind(3)} {QAL}", "</hadith>", ""])}
        st = Counter()
        _, _, units = hr.read("bukhari", files, st)
        got = [(u.n, u.num, u.also, u.text, u.split_from) for u in units]
        self.assertEqual(got, [
            ("408", "408", ["409"], f"{QAL} {AN}", None),
            ("4246", "4246", ["4247"], QAL, None),
            ("4456", "4456", ["4457"], QAL, None),
            ("5490", "5490", [], QAL, None),
            ("5491", "5491", [], AN, "5490"),             # the letter in brackets is not part of the text
            ("7", "7", [], f"{ind(3)} {QAL}", None),       # a smaller number is the text's
        ])
        self.assertEqual(st["hadith printed with two or more numbers"], 3)
        # only Bukhari prints hadith with two numbers: elsewhere the second stays in the text
        _, _, units = hr.read("tirmidhi", {"vol-01.md": files["vol-01.md"].split('<hadith n="4246">')[0]}, Counter())
        self.assertEqual((units[0].also, units[0].text), ([], f"{ind(409)} - {QAL} {AN}"))


if __name__ == "__main__":
    unittest.main()
