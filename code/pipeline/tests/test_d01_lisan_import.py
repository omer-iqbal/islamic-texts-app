"""Tests for d01_lisan_import.py: heading candidates, the two copies compared, the book's order, the
decisions, the records with page markers, the proof, and the pages the copy skips.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_d01*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import d01_lisan_import as d  # noqa: E402
from hc_import import write_records  # noqa: E402

# Letters (escapes only: no Arabic in code)
HAMZA, ALEF, MADDA, MAQSURA, TA_M = "\u0623", "\u0627", "\u0622", "\u0649", "\u0629"
B, T, J, D, R, S, E, Q, K, L, M, N, H, W, Y = ("\u0628", "\u062A", "\u062C", "\u062F", "\u0631", "\u0633",
                                               "\u0639", "\u0642", "\u0643", "\u0644", "\u0645", "\u0646",
                                               "\u0647", "\u0648", "\u064A")
FATHA = "\u064E"
QALA = Q + FATHA + ALEF + L + FATHA       # "qala", vowelled as Lisan writes it before a quotation


def page(pid: int, num: int | None, lines: list[str], foot: str = "", part: str = "1") -> dict:
    return {"page_id": pid, "part": part, "page_num": num, "body": "\r".join(lines), "footnotes": foot}


def title(n: int) -> str:
    return f"<span data-type=\"title\" id=toc-{n}>x</span>"


class Letters(unittest.TestCase):
    def test_letters_drop_marks_and_tatweel(self):
        self.assertEqual(d.letters(B + FATHA + "\u0640" + R + ":"), B + R)

    def test_buckwalter_keeps_the_hamza_seat_and_writes_madda(self):
        self.assertEqual(d.bw(HAMZA + B + HAMZA), ">b>")
        self.assertEqual(d.bw(MADDA + B), "|b")

    def test_order_ranks(self):
        self.assertEqual(d.rank(HAMZA, True), 0)
        self.assertEqual(d.rank(ALEF, False), 0)                # an initial alif is a hamza
        for c in (ALEF, MAQSURA, W, Y):                          # a final weak letter: the last chapter
            self.assertEqual(d.rank(c, True), d.WEAK_RANK)
        self.assertEqual(d.rank(TA_M, True), d.rank(T, True))
        self.assertLess(d.order_key(B + R + HAMZA), d.order_key(HAMZA + B + B))   # chapter (last letter) first
        self.assertLess(d.order_key(J + R + B), d.order_key(D + E + ALEF))

    def test_longest_in_order(self):
        self.assertEqual(d.longest_in_order([(1, 1), (5, 0), (1, 2), (2, 0)]), {0, 2, 3})
        self.assertEqual(d.longest_in_order([]), set())


class Candidates(unittest.TestCase):
    def test_line_starts_with_a_word_and_a_colon(self):
        body = [HAMZA + B + HAMZA + ": a", "  " + QALA + ": b", "x " + B + B + B + ": c", B + ": d",
                ". " + Q + T + L + ": e", B + T + J + D + R + S + E + ": f"]
        cs = d.candidates([page(1, 23, body)])
        self.assertEqual([(d.bw(c.root), c.vowelled) for c in cs], [(">b>", False), ("qAl", True), ("qtl", False)])
        self.assertEqual(cs[0].off, 0)
        line3 = "\r".join(body[:4]) + "\r"
        self.assertEqual(cs[2].off, len(line3) + 2)              # after the stray full stop

    def test_openiti_page_marker_closes_its_page(self):
        text = ("#META#Header#End#\n### | x\n### $ " + HAMZA + B + HAMZA + ": t\nPageV01P023\n"
                "### $ " + B + R + ": u ~~ v PageV01P024\n### $ " + B + T + "\n")
        self.assertEqual(d.openiti_entries(text), [("1", 23, HAMZA + B + HAMZA), ("1", 24, B + R), ("", None, B + T)])

    def test_mark_openiti_matches_page_and_letters_once(self):
        pages = [page(1, 5, [B + R + ": a", B + R + ": b", Q + L + ": c"])]
        cs = d.candidates(pages)
        left = d.mark_openiti(pages, cs, [("1", 5, B + R), ("1", 6, Q + L), ("1", 5, B + R + R)])
        self.assertEqual([c.in_openiti for c in cs], [True, False, False])
        self.assertEqual(left, [("1", 6, Q + L), ("1", 5, B + R + R)])


def cand(n: int, root: str, oi: bool, voc: bool = False) -> d.Cand:
    return d.Cand(0, n, root, voc, oi)


class Decide(unittest.TestCase):
    def test_decisions(self):
        cs = [cand(0, Q + R + HAMZA, False, True),       # before the first entry
              cand(1, HAMZA + B + HAMZA, True),          # both
              cand(2, E + M + R, True, True),            # a name both tag, chapter wrong: not cut
              cand(3, B + R + HAMZA, False),             # bare, Shamela only, in order: cut
              cand(4, QALA, False, True),                # vowelled, one copy: not cut
              cand(5, L + Q + B, False),                 # bare, one copy, out of order: not cut
              cand(6, J + R + HAMZA, True),              # both
              cand(7, D + R + HAMZA, True),              # both
              cand(8, Q + R + B, True),                  # both, a new chapter
              cand(9, ALEF + L + ALEF, True, True),      # last chapter: both
              cand(10, K + L + ALEF, False)]             # last chapter, one copy: not cut
        d.decide(cs, (0, 9))
        self.assertEqual([c.decision for c in cs],
                         ["before the first entry", "both", "out of order, vowelled", "shamela",
                          "one copy, vowelled", "one copy, out of order", "both", "both", "both", "both",
                          "one copy, last chapter"])

    def test_a_bare_heading_both_give_out_of_order_is_still_cut(self):
        cs = [cand(0, HAMZA + B + HAMZA, True), cand(1, B + T + J, True), cand(2, J + R + HAMZA, True),
              cand(3, D + R + HAMZA, True)]
        d.decide(cs, None)
        self.assertEqual([c.decision for c in cs], ["both", "both-out", "both", "both"])

    def test_order_breaks_inside_a_section(self):
        cs = [cand(0, B + D + R, True), cand(1, B + S + R, True), cand(2, B + J + R, True), cand(3, B + S + R + R, True)]
        for c in cs:
            c.decision = "both"
        self.assertEqual(d.order_breaks(cs), {2})

    def test_openiti_only_needs_a_line_starting_with_the_word(self):
        pages = [page(1, 3, ["a", L + FATHA + ALEF + " x", HAMZA + L + ALEF + ": y"])]
        found, missing = d.openiti_only(pages, [("1", 3, L + ALEF), ("1", 3, M + T + MAQSURA), ("1", 9, B)], set())
        self.assertEqual([(c.off, c.decision) for c in found], [(2, "openiti")])
        self.assertEqual(missing, [("1", 3, M + T + MAQSURA), ("1", 9, B)])


class Records(unittest.TestCase):
    def pages(self):
        return [page(1, None, ["front"], part="1"),
                page(2, 23, [title(1), HAMZA + B + HAMZA + ": a", "b"], foot="(1) note", part="1"),
                page(3, 24, ["c", B + R + HAMZA + ": d"], part="1"),
                page(4, 3, [B + R + HAMZA + ": e " + title(2)], part="2")]

    def run_records(self):
        pages = self.pages()
        cs = d.candidates(pages)
        for c in cs:
            c.decision = "both"
        cuts, merged = d.merge_cuts(d.entry_cuts(cs) + d.heading_cuts(pages) + d.volume_cuts(pages))
        return pages, cuts, merged, d.segments(pages, cuts)

    def test_places_markers_and_proof(self):
        pages, cuts, merged, segs = self.run_records()
        self.assertEqual([pl for pl, _, _ in segs], ["vol:1", "head:1:23", ">b>", "br>", "br>-2"])
        self.assertEqual(merged, {"head:2:3": "br>-2"})            # a heading on the entry's line
        self.assertTrue(segs[0][2].startswith('<page n="1:"/>'))    # an unnumbered page
        self.assertTrue(segs[1][2].startswith('<page n="1:23"/>'))
        self.assertIn('<page n="1:24"/>c\n', segs[2][2])            # an entry runs on to the next page
        self.assertEqual(d.last_page(segs[2][2], "1:23"), "1:24")
        self.assertEqual(d.last_page(segs[3][2], "1:24"), "1:24")
        files = [("vol-01.md", write_records([(pl, t) for pl, i, t in segs if pages[i]["part"] == "1"])),
                 ("vol-02.md", write_records([(pl, t) for pl, i, t in segs if pages[i]["part"] == "2"]))]
        editor = [("vol-01-editor.md", write_records([("editor:1:23", "(1) note")]))]
        self.assertEqual(d.prove(pages, files, editor), [])

    def test_proof_fails_on_a_changed_letter_or_a_lost_footnote(self):
        pages, _c, _m, segs = self.run_records()
        recs = [(pl, t) for pl, _, t in segs]
        bad = [("v.md", write_records(recs[:-1] + [(recs[-1][0], recs[-1][1].replace(":", ";"))]))]
        errors = d.prove(pages, bad, [])
        self.assertIn("the records without the page markers are not the pages' text", errors)
        self.assertIn("the editor records are not the pages' footnotes", errors)


class Gaps(unittest.TestCase):
    def test_a_skipped_page_is_compared_with_the_witness(self):
        pages = [page(1, 10, [B * 100]), page(2, 12, [B * 100]), page(3, 13, [B * 100]),
                 page(4, 1, [B], part="2")]
        gaps = d.copy_gaps(pages, {("1", 10): 100, ("1", 11): 90, ("1", 12): 100})
        self.assertEqual(gaps, [{"vol": "1", "skipped": [11], "copy_letters": 200, "witness_letters": 290,
                                 "witness_has_pages": True}])

    def test_openiti_page_letters(self):
        text = "#META#Header#End#\n" + B + T + " PageV01P001 " + B + " x PageV01P002"
        self.assertEqual(d.openiti_page_letters(text), {("1", 1): 2, ("1", 2): 1})

    def test_openiti_pages_are_the_text_between_markers_exactly(self):
        text = "#META#Header#End#\n# " + B + T + " PageV01P001\n# " + B + " ~~x PageV01P002"
        self.assertEqual(d.openiti_pages(text), {("1", 1): "\n# " + B + T + " ", ("1", 2): "\n# " + B + " ~~x "})


class Missing(unittest.TestCase):
    def gap(self, copy, witness, has=True):
        return {"vol": "11", "skipped": [380, 381], "copy_letters": copy, "witness_letters": witness,
                "witness_has_pages": has}

    def test_missing_text_against_a_lost_marker(self):
        gaps = [self.gap(2960, 6013), self.gap(4638, 4655), self.gap(100, 6000, has=False)]
        self.assertEqual(d.missing_text(gaps), [("11", [380, 381])])


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "dar-sadir-1414"
        self.addCleanup(self.tmp.cleanup)

    def test_written_unchanged_and_stops_on_a_changed_text(self):
        files = {"vol-01.md": b"## a\n\nx\n", "entries.csv": b"seq\n"}
        self.assertEqual(d.write_folder(self.dir, files, False), "written")
        self.assertEqual(d.write_folder(self.dir, files, False), "unchanged")
        (self.dir / "vol-01.md").write_bytes(b"## a\n\ny\n")              # a later commit changed it
        (self.dir / "notes.txt").write_bytes(b"other")                    # not this script's: ignored
        with self.assertRaises(SystemExit):
            d.write_folder(self.dir, files, False)
        self.assertEqual((self.dir / "vol-01.md").read_bytes(), b"## a\n\ny\n")
        self.assertEqual(d.write_folder(self.dir, files, True), "written")
        self.assertEqual((self.dir / "vol-01.md").read_bytes(), files["vol-01.md"])
        self.assertTrue((self.dir / "notes.txt").exists())


class Keys(unittest.TestCase):
    def test_book_edition_place(self):
        self.assertEqual(d.EDITION["key"], "lisan-al-arab:dar-sadir-1414")
        self.assertEqual(d.TEXT_DIR.parts[-4:], ("text", "dictionaries", "lisan-al-arab", "dar-sadir-1414"))


if __name__ == "__main__":
    unittest.main()
