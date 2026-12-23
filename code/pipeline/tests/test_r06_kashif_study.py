"""Tests for r06_kashif_study.py: Shamela's study pages put before r05's records, cut at headings, with
the pages list. The text is made up (letters as escapes), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r06_kashif_study*"
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r05_kashif_import as r05  # noqa: E402
import r06_kashif_study as r06  # noqa: E402
from hc_import import read_records  # noqa: E402

A, B, D, M, N = "\u0627", "\u0628", "\u062F", "\u0645", "\u0646"
T = "<span data-type='title' id=toc-{}>"


def page(pid: int, num: int, body: str, part: int = 1) -> dict:
    return {"page_id": pid, "page_num": num, "part": str(part), "body": body}


PAGES = [
    page(10, 1, f"{A}{B}\r{T.format(1)}{D}{M}</span>\r{N}{A}"),       # text, then a heading, on p. 1
    page(11, 1, f"{B}{D}"),                                           # p. 1 again
    page(12, 3, f"{T.format(2)}{M}{N}</span>\r{A}{D}"),              # a heading at the page's first line
    page(13, 5, f"{D}{B}\r{M}"),
    page(14, 187, f"{N}{M}"),                                         # al-Dhahabi's preface: not the study
    page(15, 6, "  "),                                                # a blank page
    page(16, 3, f"{A}", part=2),                                      # another volume: not the study
]

RAW = ("#META#Header#End#\n\n"
       f"# {A} {B}\n~~{D} PageV01P187\n# | 1 ( {M} )\n# 1 {N} {A} PageV01P189\n# 2 {B} PageV01P190\n")


class Study(unittest.TestCase):
    def test_the_pages_of_the_study(self):
        self.assertEqual([p["page_id"] for p in r06.study_pages(PAGES)], [10, 11, 12, 13])

    def test_records_cut_at_headings(self):
        recs = r06.study_records(r06.study_pages(PAGES))
        self.assertEqual([(r["place"], r["page"], r["last_page"]) for r in recs],
                         [("front:1:1", "1:1", "1:1"), ("front:1:1-2", "1:1", "1:1"), ("front:1:3", "1:3", "1:5")])
        self.assertEqual(recs[0]["text"], f'<page n="1:1"/>{A}{B}\n')
        self.assertTrue(recs[1]["text"].endswith(f'{N}{A}<page n="1:1"/>{B}{D}'))
        self.assertTrue(recs[2]["text"].startswith(f'<page n="1:3"/>{T.format(2)}'))


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "book" / "ed"
        files, facts = r05.build(RAW, self.folder, False, Counter())
        files["edition.json"] = r05.json_bytes(r05.edition_doc(facts, {"repo": "r", "commit": "c", "path": "p",
                                                                     "sha256": "s"}))
        r05.write_files(self.folder, files, False, r05.OWN_FILES)
        self.before = read_records((self.folder / "vol-01.md").read_text(encoding="utf-8"))

    def tearDown(self):
        self.tmp.cleanup()

    def run_it(self, check=False):
        return r06.run(check, self.folder, PAGES, {"path": "x", "sha256": "y"})

    def test_added_before_the_preface_then_unchanged(self):
        r = self.run_it()
        self.assertEqual((r["written"], r["errors"]), ("written", []))
        recs = read_records((self.folder / "vol-01.md").read_text(encoding="utf-8"))
        self.assertEqual([p for p, _ in recs[:4]], ["front:1:1", "front:1:1-2", "front:1:3", "intro"])
        self.assertEqual(recs[3:], self.before)
        rows = r05.read_csv(self.folder / "entries.csv")
        self.assertEqual([(x["seq"], x["kind"]) for x in rows[:4]], [("1", "front"), ("2", "front"), ("3", "front"),
                                                                    ("4", "intro")])
        self.assertEqual(rows[0]["note"], r06.NOTE)
        pages = r05.read_csv(self.folder / "pages.csv")
        self.assertEqual([(x["page"], x["copy"]) for x in pages],
                         [("1:1", r06.COPY), ("1:1", r06.COPY), ("1:3", r06.COPY), ("1:5", r06.COPY),
                          ("1:187", r06.BASE_COPY), ("1:189", r06.BASE_COPY), ("1:190", r06.BASE_COPY)])
        doc = json.loads((self.folder / "edition.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["added"][0]["pages"], 4)
        self.assertEqual(self.run_it()["written"], "unchanged: added already")

    def test_check_writes_nothing(self):
        before = (self.folder / "entries.csv").read_bytes()
        self.assertEqual(self.run_it(check=True)["written"], "checked, not written")
        self.assertEqual((self.folder / "entries.csv").read_bytes(), before)

    def test_a_changed_study_is_found(self):
        self.run_it()
        vol = self.folder / "vol-01.md"
        vol.write_bytes(vol.read_bytes().replace(f"{M}{N}".encode("utf-8"), f"{N}{M}".encode("utf-8"), 1))
        r = self.run_it()
        self.assertTrue(r["errors"])

    def test_the_proof_finds_a_dropped_letter(self):
        pages = r06.study_pages(PAGES)
        recs = r06.study_records(pages)
        recs[2]["text"] = recs[2]["text"][:-1]
        new = [(r["place"], r["text"]) for r in recs] + self.before
        self.assertTrue(r06.prove(pages, recs, self.before, new))


if __name__ == "__main__":
    unittest.main()
