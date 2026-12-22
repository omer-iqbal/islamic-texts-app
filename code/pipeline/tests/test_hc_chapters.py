"""Tests for hc_chapters.py: heading kinds, title agreement, the order-keeping alignment, the hadith
after a heading, and headings inside a hadith record.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_hc_chapters*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import hc_chapters as hc  # noqa: E402
from hc_import import LINK_FIELDS  # noqa: E402
from test_hc_place import ws  # noqa: E402


def head(title: str) -> str:
    return f"<span data-type='title' id=toc-1>{title}</span>"


def T(*ns: int) -> frozenset[str]:
    return frozenset(hc.words(ws(*ns)))


class Titles(unittest.TestCase):
    def test_kinds_and_title_words(self):
        k, t = hc.kind_and_title(hc.words(hc.KITAB + " " + ws(1, 2)))
        self.assertEqual((k, t), ("kitab", T(1, 2)))
        self.assertEqual(hc.kind_and_title(hc.words(hc.BAB))[0:2], ("bab", frozenset()))
        self.assertEqual(hc.kind_and_title(hc.words(ws(3)))[0], "other")

    def test_abwab_is_a_book_heading_where_our_books_are_titled_so(self):
        # Tuhfat al-Ahwadhi (2026-12-22): Tirmidhi's 49 books are all "abwab ..."
        abwab = hc.words(hc.ABWAB)[0]
        title = hc.words(hc.ABWAB + " " + ws(1))
        self.assertEqual(hc.kind_and_title(title)[0], "other")
        self.assertEqual(hc.kind_and_title(title, (abwab,)), ("kitab", frozenset(title)))
        self.assertEqual(hc.book_words([(1, hc.ABWAB + " " + ws(1)), (2, hc.ABWAB + " " + ws(2)),
                                        (3, hc.KITAB + " " + ws(3))]), (abwab,))
        self.assertEqual(hc.book_words([(1, hc.ABWAB + " " + ws(1)), (2, hc.KITAB + " " + ws(2)),
                                        (3, hc.KITAB + " " + ws(3))]), ())

    def test_a_title_tag_left_open_ends_at_its_line(self):
        # al-Minhaj (2026-12-22): some tags open a book and close only after the next record starts
        closed = head(ws(1, 2))
        opened = "<span data-type='title' id=toc-2>" + ws(3, 4)
        tags = hc.title_tags(closed + "\n" + ws(5) + "\n" + opened + "\n" + ws(6) + "\n")
        self.assertEqual(tags, [(closed, ws(1, 2)), (opened, ws(3, 4))])
        self.assertEqual(hc.title_tags(opened), [(opened, ws(3, 4))])
        # a tag closed over a line break, before any other tag, keeps both lines (as before)
        two = "<span data-type='title' id=toc-3>" + ws(7) + "\n" + ws(8) + "</span>"
        self.assertEqual(hc.title_tags(two), [(two, ws(7) + "\n" + ws(8))])
        # a tag alone on its line that holds the next tag (the Fath, 5:29) reads to the first </span>
        outer = "<span data-type='title' id=toc-4>\n" + head(ws(9))
        tags = hc.title_tags(outer + "</span>\n")
        self.assertEqual(tags[0], (outer, "\n" + head(ws(9))[:-len("</span>")]))
        self.assertEqual(hc.words(tags[0][1]), hc.words(ws(9)))

    def test_dice(self):
        self.assertEqual(hc.dice(T(1, 2), T(1, 2)), 1.0)
        self.assertEqual(hc.dice(T(1, 2), T(2, 3)), 0.5)
        self.assertEqual(hc.dice(frozenset(), frozenset()), 1.0)       # two bare "bab"
        self.assertEqual(hc.dice(frozenset(), T(1)), 0.0)


class Align(unittest.TestCase):
    def test_keeps_order_and_skips(self):
        allowed = {(0, 0): 1.0, (1, 2): 1.0, (2, 1): 1.5, (3, 3): 1.0}
        self.assertEqual(hc.align(4, 4, lambda i, j: allowed.get((i, j))), [(0, 0), (2, 1), (3, 3)])

    def test_evidence(self):
        self.assertEqual(hc.evidence(0.9, 5, 5), (1.9, "agree"))
        self.assertEqual(hc.evidence(0.9, None, 5), (0.9, "none"))
        self.assertEqual(hc.evidence(0.2, 4, 5), (None, "differ"))     # neither title nor hadith
        self.assertEqual(hc.evidence(0.2, 5, 5), (1.2, "agree"))


class Match(unittest.TestCase):
    LINKS = [{**{f: "" for f in LINK_FIELDS}, "place": p, "hadith_key": k, "merged_into": m}
             for p, k, m in [("1", "x:1", ""), ("2", "x:2", ""), ("3", "x:3", ""), ("4", "x:4", ""),
                             ("head:1:9", "", "4")]]
    RECORDS = [
        ("head:1:1", head(hc.KITAB + " " + ws(10, 11))),      # book 1
        ("head:1:2", head(hc.BAB + " " + ws(20, 21))),        # chapter 1, by title and hadith
        ("1", "t"),
        ("head:1:3", head(ws(90, 91))),                       # a sub-heading: not linked
        ("2", "t"),
        ("head:1:4", head(hc.BAB + " " + ws(22, 23))),        # chapter 2, no hadith after: by title
        ("head:1:5", head(hc.BAB + " " + ws(80))),            # chapter 3, by its hadith only
        ("3", "t"),
        ("head:1:6", head(hc.KITAB + " " + ws(12))),          # book 2
        ("4", head(hc.BAB + " " + ws(30, 31)) + " 4 - t"),    # chapter 4's heading is inside record 4
    ]
    WHERE = {"x:1": (1, 1), "x:2": (1, 1), "x:3": (1, 3), "x:4": (2, 4)}
    BOOKS = [(1, T(10, 11)), (2, T(12))]
    CHAPTERS = {1: [(1, T(20, 21)), (2, T(22, 23)), (3, T(24, 25))], 2: [(4, T(30, 31))]}

    def test_books_chapters_and_a_heading_inside_a_hadith_record(self):
        expanded = hc.with_merged(self.RECORDS, self.LINKS)
        self.assertEqual([(p, r) for p, _t, r in expanded][-2:], [("head:1:9", "4"), ("4", "4")])
        records = [(p, t) for p, t, _ in expanded]
        hadith_of = {r["place"]: r["hadith_key"] for r in self.LINKS if r["hadith_key"]}
        heads = hc.headings(records, hadith_of, self.WHERE)
        after = {h["place"]: (h["kind"], h["book_after"], h["chapter_after"]) for h in heads}
        self.assertEqual(after["head:1:1"], ("kitab", 1, None))
        self.assertEqual(after["head:1:4"], ("bab", 1, None))
        self.assertEqual(after["head:1:9"], ("bab", 2, 4))
        rows = hc.match(heads, self.BOOKS, self.CHAPTERS)
        self.assertEqual([(r["place"], r["book_no"], r["chapter_no"], r["hadith"]) for r in rows], [
            ("head:1:1", 1, None, "agree"),
            ("head:1:2", 1, 1, "agree"),
            ("head:1:4", 1, 2, "none"),
            ("head:1:5", 1, 3, "agree"),
            ("head:1:6", 2, None, "agree"),
            ("head:1:9", 2, 4, "agree"),
        ])
        self.assertEqual(rows[3]["title_dice"], 0.0)

    def test_a_book_not_titled_kitab_takes_a_heading_with_its_title_and_its_hadith(self):
        # Ibn Raslan (2026-12-22): Abu Dawud's books 7, 24 and 30 are titled "bab ..." or "abwab ..."
        def h(place, kind, title, book_after, chapter_after=None):
            return {"place": place, "kind": kind, "title": title, "book_after": book_after,
                    "chapter_after": chapter_after}
        books = [(1, T(1)), (2, T(5, 6)), (3, T(9))]
        chapters = {1: [(10, T(2))], 2: [(20, T(7))], 3: [(30, T(10))]}
        heads = [h("head:1:1", "kitab", T(1), 1), h("head:1:2", "bab", T(2), 1, 10),
                 h("head:1:3", "other", T(5, 6), 1),            # the title, but book 1's hadith follow
                 h("head:1:4", "other", T(5, 6), 2),            # the title and book 2's hadith: book 2
                 h("head:1:5", "bab", T(7), 2, 20), h("head:1:6", "kitab", T(9), 3),
                 h("head:1:7", "other", T(5, 6), 2),            # after book 3's heading: not book 2
                 h("head:1:8", "bab", T(10), 3, 30)]
        rows = hc.match(heads, books, chapters)
        self.assertEqual([(r["place"], r["book_no"], r["chapter_no"]) for r in rows], [
            ("head:1:1", 1, None), ("head:1:2", 1, 10), ("head:1:4", 2, None), ("head:1:5", 2, 20),
            ("head:1:6", 3, None), ("head:1:8", 3, 30)])

    def test_the_users_links_name_a_book_heading_and_are_checked(self):
        # al-Zurqani (2026-12-22): the user linked Malik's books 48, 49, 50, 54 to headings worded otherwise
        def h(place, kind, title, book_after, chapter_after=None):
            return {"place": place, "kind": kind, "title": title, "book_after": book_after,
                    "chapter_after": chapter_after}
        books = [(1, T(1)), (2, T(5, 6)), (3, T(9))]
        chapters = {1: [(10, T(2))], 2: [(20, T(7))], 3: [(30, T(10))]}
        heads = [h("head:1:1", "kitab", T(1), 1), h("head:1:2", "bab", T(2), 1, 10),
                 h("head:1:4", "bab", T(4), 2),                 # worded otherwise than book 2
                 h("head:1:5", "bab", T(7), 2, 20), h("head:1:6", "kitab", T(9), 3), h("head:1:8", "bab", T(10), 3, 30)]
        self.assertNotIn("head:1:4", [r["place"] for r in hc.match(heads, books, chapters)])
        rows = hc.match(heads, books, chapters, {"head:1:4": 2})
        self.assertEqual([(r["place"], r["book_no"], r["chapter_no"], r["hadith"]) for r in rows], [
            ("head:1:1", 1, None, "agree"), ("head:1:2", 1, 10, "agree"), ("head:1:4", 2, None, "agree"),
            ("head:1:5", 2, 20, "agree"), ("head:1:6", 3, None, "agree"), ("head:1:8", 3, 30, "agree")])
        self.assertEqual(rows[2]["title_dice"], 0.0)
        for bad in ({"head:1:9": 2}, {"head:1:4": 7}, {"head:1:4": 1}, {"head:1:8": 2}):
            with self.assertRaises(SystemExit):           # no heading; not our book; linked already; out of order
                hc.match(heads, books, chapters, bad)

    def test_the_users_links_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "books-decided.csv"
            self.assertEqual(hc.read_decided(p), {})
            p.write_bytes(b"place,book_no,decided_by,decided_on,note\nhead:4:440,49,user,2026-12-22,x\n")
            self.assertEqual(hc.read_decided(p), {"head:4:440": 49})
            p.write_bytes(b"place,book_no,decided_by,decided_on,note\nhead:4:440,49,,2026-12-22,x\n")
            with self.assertRaises(SystemExit):
                hc.read_decided(p)


if __name__ == "__main__":
    unittest.main()
