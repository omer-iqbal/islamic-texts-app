"""Tests for hadith_shamela_tags.py: the hadith, chapter and book tags of a copy with no OpenITI copy beside it
(Musnad Ahmad, Sunan al-Darimi). The texts are made up."""

from __future__ import annotations

import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hadith_copy as hc  # noqa: E402
import hadith_shamela_tags as tg  # noqa: E402

QAL, AN, NAFI, UMAR = "\u0642\u0627\u0644", "\u0639\u0646", "\u0646\u0627\u0641\u0639", "\u0639\u0645\u0631"
MUSNAD, HADITH = "\u0645\u0633\u0646\u062f", "\u062d\u062f\u064a\u062b"
IMAM = "\u0627\u0644\u0625\u0645\u0627\u0645"
ADDENDA = "\u0627\u0633\u062a\u062f\u0631\u0627\u0643"


def span(toc: int, words: str) -> str:
    return f"<span data-type='title' id=toc-{toc}>{words}</span> (1)"


TOC = [{"id": "1", "parent": "", "page": "1:1", "title": ""}, {"id": "2", "parent": "1", "page": "1:1", "title": ""},
       {"id": "3", "parent": "", "page": "2:5", "title": ""}]


def files() -> dict[str, str]:
    vol1 = ['<page n="1:1"/>', span(1, f"{MUSNAD} {UMAR}"), span(2, f"{HADITH} {NAFI}"), f"1 - {QAL} {AN}",
            f"{NAFI} {QAL}", '<page n="1:2"/>', "", f"2 - {AN} {UMAR}",
            # a plain heading the copy left untagged, before a hadith
            f"{HADITH} {UMAR} {AN} {NAFI}", f"3 - {QAL} {NAFI}", f"{ADDENDA} {QAL}", f"{AN} {NAFI}"]
    vol2 = ['<page n="2:3"/>', f"{MUSNAD} {IMAM} {UMAR}", '<page n="2:5"/>', span(3, f"{MUSNAD} {NAFI}"),
            f"{HADITH} {QAL} {AN}", "", f"4 - {QAL} {UMAR}"]
    return {"vol-01.md": "\n".join(vol1) + "\n", "vol-02.md": "\n".join(vol2) + "\n"}


class Tags(unittest.TestCase):
    def setUp(self):
        self.old = dict(tg.COLLECTIONS)
        tg.COLLECTIONS["made-up"] = {"start": "1:1", "plain": True, "divisions": ("1:1", "2:5")}

    def tearDown(self):
        tg.COLLECTIONS.clear()
        tg.COLLECTIONS.update(self.old)

    def test_the_tags_and_the_copy_given_back(self):
        st: Counter = Counter()
        out, heads = tg.tag("made-up", files(), TOC, st)
        self.assertEqual({n: hc.strip_copy(t) for n, t in out.items()}, files())
        v1 = out["vol-01.md"].split("\n")
        # the division's heading is a book, the Companion's a chapter; hadith 1 runs to its last line
        self.assertEqual(v1[1:7], ['<book n="1">', span(1, f"{MUSNAD} {UMAR}"), "</book>", '<chapter n="1">',
                                   span(2, f"{HADITH} {NAFI}"), "</chapter>"])
        self.assertEqual(v1[7:11], ['<hadith n="1">', f"1 - {QAL} {AN}", f"{NAFI} {QAL}", "</hadith>"])
        # the plain heading is a chapter; the addenda after the volume's last hadith are outside every tag
        self.assertIn('<chapter n="2">', v1)
        self.assertEqual(v1[v1.index(f"3 - {QAL} {NAFI}") + 1], "</hadith>")
        v2 = out["vol-02.md"].split("\n")
        # the work's title in the front matter is not a heading; the book's heading is followed by a plain one
        self.assertEqual(v2[1], f"{MUSNAD} {IMAM} {UMAR}")
        self.assertEqual(v2[3:6], ['<book n="2">', span(3, f"{MUSNAD} {NAFI}"), "</book>"])
        self.assertEqual(v2[6:9], ['<chapter n="3">', f"{HADITH} {QAL} {AN}", "</chapter>"])
        self.assertEqual((st["books"], st["chapters"], st["hadith"]), (2, 3, 4))
        self.assertEqual([h.how for h in heads], ["tag", "tag", "plain", "tag", "plain"])

    def test_a_plain_heading_right_after_a_title_tag_with_text_after_it(self):
        # vol 35: Ubayy ibn Ka'b's heading under the division's title, followed by the editors' text, not a hadith
        toc = [{"id": "1", "parent": "", "page": "1:1", "title": ""}]
        tg.COLLECTIONS["made-up"] = {"start": "1:1", "plain": True, "divisions": ("1:1",)}
        f = {"vol-01.md": "\n".join(['<page n="1:1"/>', span(1, f"{MUSNAD} {UMAR}"), "", f"{MUSNAD} {NAFI}",
                                     f"{QAL} {AN} {UMAR}", f"1 - {AN} {NAFI}"]) + "\n"}
        out, heads = tg.tag("made-up", f, toc, Counter())
        v = out["vol-01.md"].split("\n")
        self.assertEqual(v[1:9], ['<book n="1">', span(1, f"{MUSNAD} {UMAR}"), "</book>", "", '<chapter n="1">',
                                  f"{MUSNAD} {NAFI}", "</chapter>", f"{QAL} {AN} {UMAR}"])
        self.assertEqual([h.how for h in heads], ["tag", "plain"])

    def test_a_book_with_no_heading_and_a_heading_found_by_its_toc_row(self):
        tg.COLLECTIONS["made-up"] = {"start": "1:1", "plain": False, "divisions": None}
        toc = [{"id": "1", "parent": "", "page": "1:1", "title": UMAR},
               {"id": "2", "parent": "1", "page": "1:1", "title": f"{HADITH} {QAL}"}]
        f = {"vol-01.md": "\n".join(['<page n="1:1"/>', f"{HADITH} {QAL} {AN}", f"1 - {AN} {NAFI}"]) + "\n"}
        out, _ = tg.tag("made-up", f, toc, Counter())
        self.assertEqual(out["vol-01.md"].split("\n")[1:5], ['<book n="1" toc="1"></book>', '<chapter n="1">',
                                                             f"{HADITH} {QAL} {AN}", "</chapter>"])

    def test_a_copy_with_tags_already_stops(self):
        f = files()
        f["vol-01.md"] = '<hadith n="1">\n' + f["vol-01.md"]
        with self.assertRaises(tg.TagError):
            tg.tag("made-up", f, TOC, Counter())


if __name__ == "__main__":
    unittest.main()
