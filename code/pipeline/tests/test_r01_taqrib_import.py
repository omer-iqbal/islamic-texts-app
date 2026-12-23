"""Tests for r01_taqrib_import.py: lines, cuts, records, the proof, pages and the corrections check.
The text is made up (letters as escapes), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r01_taqrib_import*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r01_taqrib_import as r01  # noqa: E402
from hc_import import read_records  # noqa: E402

A, B, M, N = "\u0627", "\u0628", "\u0645", "\u0646"        # alif, ba, mim, nun: made-up words
W1, W2 = A + B + M, M + N + B
ONE, TWO, THREE = "\u0661", "\u0662", "\u0663"             # Arabic-Indic digits
SPAN = '<span data-type="title" id=toc-1>' + W1 + "</span>"


def page(pid: int, num: int, *lines: str) -> dict:
    return {"page_id": pid, "page_num": num, "part": None, "body": "\r".join(lines)}


class Lines(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(r01.line_kind(ONE + "- " + W1), ("entry", "1", False, False, False))
        self.assertEqual(r01.line_kind("12- " + W1), ("entry", "12", False, False, False))
        self.assertEqual(r01.line_kind("[" + TWO + "- " + W1 + "]"), ("entry", "2", False, True, False))
        self.assertEqual(r01.line_kind(THREE + "-"), ("entry", "3", False, False, True))
        self.assertEqual(r01.line_kind("[] " + W1), ("ref", "", False, False, False))
        self.assertEqual(r01.line_kind(SPAN), ("head", "", True, False, False))
        self.assertEqual(r01.line_kind(SPAN + ONE + "- " + W1), ("entry", "1", True, False, False))
        self.assertEqual(r01.line_kind(W1 + " " + ONE + "- " + W2), ("", "", False, False, False))
        self.assertEqual(r01.line_kind("[" + W1 + "] " + W2), ("", "", False, False, False))


class Cuts(unittest.TestCase):
    PAGES = [
        page(10, 5, W1 + " " + W2, SPAN, ONE + "- " + W1, "[] " + W2, "[] " + W1),
        page(11, 6, W2 + " " + W1, TWO + "- " + W2, TWO + "- " + W1, "[] " + W2, SPAN, SPAN),
    ]

    def test_places(self):
        cs = r01.cuts(self.PAGES)
        self.assertEqual([c["place"] for c in cs],
                         ["head:5", "1", "ref:1:1", "ref:1:2", "2", "2-2", "ref:2-2:1", "head:6", "head:6-2"])
        self.assertEqual(cs[5]["notes"], ["number printed again"])

    def test_an_entry_run_on_inside_a_line(self):
        pages = [page(1, 1, ONE + "- " + W1 + " " + B + " " + TWO + "- " + W2, THREE + "- " + W1)]
        cs = r01.cuts(pages)
        self.assertEqual([(c["place"], c["notes"]) for c in cs], [("1", []), ("2", ["inside a line"]), ("3", [])])
        recs = r01.segments(pages, cs)
        self.assertEqual(recs[0]["text"], '<page n="1"/>' + ONE + "- " + W1 + " " + B + " ")  # the space stays before the cut
        self.assertEqual(recs[1]["text"], TWO + "- " + W2 + "\n")
        self.assertEqual(r01.prove(pages, r01.write_records([(r["place"], r["text"]) for r in recs])), [])

    def test_a_number_inside_a_line_is_cut_only_in_its_place(self):
        # a number that starts a line elsewhere, or is not the next one, is text
        line1 = ONE + "- " + W1 + " " + TWO + "- " + B
        cs = r01.cuts([page(1, 1, line1, TWO + "- " + W2)])
        self.assertEqual([(c["place"], c["offset"]) for c in cs], [("1", 0), ("2", len(line1) + 1)])
        cs = r01.cuts([page(1, 1, ONE + "- " + W1 + " " + THREE + "- " + B, TWO + "- " + W2)])
        self.assertEqual([c["place"] for c in cs], ["1", "2"])

    def test_a_number_whose_text_is_on_the_next_page(self):
        pages = [page(1, 1, ONE + "- " + W1, TWO + "-"), page(2, 2, W2), page(3, 3, THREE + "-")]
        cs = r01.cuts(pages)
        self.assertEqual(cs[1]["notes"], ["number without text"])
        counts = Counter()
        with tempfile.TemporaryDirectory() as tmp:
            files, facts = r01.build(pages, Path(tmp) / "b" / "e", False, counts)
        self.assertEqual(facts["numbers_without_text"], ["3"])                   # 2's text opens page 2

    def test_refs_before_the_first_entry(self):
        cs = r01.cuts([page(1, 1, "[] " + W1, ONE + "- " + W2)])
        self.assertEqual([c["place"] for c in cs], ["ref:0:1", "1"])

    def test_records_give_back_the_pages(self):
        recs = r01.segments(self.PAGES, r01.cuts(self.PAGES))
        self.assertEqual(recs[0]["place"], "intro")               # the first line starts no record
        content = r01.write_records([(r["place"], r["text"]) for r in recs])
        self.assertEqual(r01.prove(self.PAGES, content), [])
        self.assertTrue(recs[0]["text"].startswith('<page n="5"/>'))
        self.assertEqual(recs[5]["text"], TWO + "- " + W2 + "\n")
        self.assertIn('<page n="6"/>', recs[4]["text"])          # page 6 starts inside ref:1:2's record
        self.assertEqual(r01.record_pages(recs, self.PAGES)[4], ("5", "6"))
        self.assertEqual(r01.record_pages(recs, self.PAGES)[5], ("6", "6"))

    def test_a_cut_at_a_page_start_takes_the_marker(self):
        pages = [page(1, 1, ONE + "- " + W1), page(2, 2, TWO + "- " + W2)]
        recs = r01.segments(pages, r01.cuts(pages))
        self.assertEqual([r["place"] for r in recs], ["1", "2"])
        self.assertEqual(recs[1]["text"], '<page n="2"/>' + TWO + "- " + W2)

    def test_proof_finds_a_change(self):
        recs = r01.segments(self.PAGES, r01.cuts(self.PAGES))
        content = r01.write_records([(r["place"], r["text"].replace(W2, W1)) for r in recs])
        self.assertTrue(r01.prove(self.PAGES, content))

    def test_pages(self):
        pages, empty = r01.text_pages([page(3, 9, W1), page(1, 7, W2), page(2, 8, " ")])
        self.assertEqual([p["page_num"] for p in pages], [7, 9])
        self.assertEqual(empty, 1)
        self.assertEqual(r01.page_gaps(pages), [8])

    def test_missing_numbers(self):
        recs = [{"kind": "entry", "number": n} for n in ("1", "2", "4", "4")] + [{"kind": "ref", "number": ""}]
        self.assertEqual(r01.missing_numbers(recs), [3])


class Corrections(unittest.TestCase):
    PAGES = [page(1, 1, ONE + "- " + W1, TWO + "- " + W2)]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "book" / "ed-1"

    def tearDown(self):
        self.tmp.cleanup()

    def run_build(self, replace=False):
        counts = Counter()
        files, facts = r01.build(self.PAGES, self.out, replace, counts)
        r01.write_files(self.out, files, replace, r01.OWN_FILES)
        return files, facts, counts

    def stored(self) -> dict:
        return dict(read_records((self.out / r01.FILE).read_text(encoding="utf-8")))

    def correct(self, place: str, new: str, listed: bool):
        recs = [(k, new if k == place else t) for k, t in read_records((self.out / r01.FILE).read_text(encoding="utf-8"))]
        (self.out / r01.FILE).write_bytes(r01.write_records(recs).encode("utf-8"))
        rows = ",".join(r01.CORRECTIONS_FIELDS) + "\n"
        if listed:
            rows += f"ed-1,{place},,2026-12-23,corrected,\n"
        r01.corrections_path(self.out).write_bytes(rows.encode("utf-8"))

    def test_first_run_then_unchanged(self):
        files, facts, _ = self.run_build()
        self.assertEqual(facts["entries_numbered"], 2)
        self.assertEqual(r01.write_files(self.out, files, False, r01.OWN_FILES), "unchanged")
        self.assertIn((r01.EDITION_ID + ":2,2,entry,2").encode(), files["entries.csv"])

    def test_listed_correction_is_kept(self):
        self.run_build()
        self.correct("2", TWO + "- " + W1, listed=True)
        files, _, counts = self.run_build()
        self.assertEqual(self.stored()["2"], TWO + "- " + W1)
        self.assertEqual(counts["corrections: records corrected by the user"], 1)

    def test_unlisted_difference_stops(self):
        self.run_build()
        self.correct("2", TWO + "- " + W1, listed=False)
        with self.assertRaises(SystemExit):
            self.run_build()
        self.run_build(replace=True)                               # only after the user's yes
        self.assertEqual(self.stored()["2"], TWO + "- " + W2)

    def test_a_listed_place_the_text_lacks_stops(self):
        self.run_build()
        self.correct("9", W1, listed=True)
        with self.assertRaises(SystemExit):
            self.run_build()


if __name__ == "__main__":
    unittest.main()
