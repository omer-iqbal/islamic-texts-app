"""Tests for tafsir_editions.py: the record the app shows readers about each edition.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_tafsir_editions*"
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import t01_tafsir_import as t  # noqa: E402
import tafsir_editions as te  # noqa: E402

SOURCE = {"dataset_revision": "r1", "revision_date": "2026-05-19", "book": "6118",
          "files": [{"path": "data/raw/tafsir/shamela4/6118/pages.jsonl", "sha256": "x",
                     "matches_published_checksum": True}]}
CHECKS = {"script": "t01", "version": "9", "marks_per_letter": 0.8, "pages_kept": 10, "pages_left_out": 0,
          "margin_notes_left_out": 0, "passages": 5, "ayahs_nearby": 2, "ayahs_twice": 0}


def razi():
    ed = next(e for e in t.EDITIONS if e["work"] == "razi")
    return dict(ed, author_name="Fakhr al-Din al-Razi")


class Record(unittest.TestCase):
    def test_every_edition_has_its_facts(self):
        self.assertEqual({e["id"] for e in t.EDITIONS}, set(te.FACTS))

    def test_the_record_says_where_from_what_was_left_out_and_how_checked(self):
        r = te.record(razi(), SOURCE, CHECKS)
        json.dumps(r)   # it can be written as JSON
        about = " ".join(r["about"])
        self.assertIn("book 23635", about)
        self.assertIn("matched the checksum", about)
        self.assertIn("Left out: the footnotes", about)
        self.assertIn("2 ayahs fall in no passage's range", about)
        self.assertIn("fully vowelled", about)
        self.assertIn("Not yet checked against the printed book by a person.", about)
        self.assertIsNone(r["checked_by_a_person"])
        self.assertEqual(r["source"]["dataset_revision"], "r1")

    def test_corrected_volume_numbers_are_said_only_where_there_are_some(self):
        self.assertNotIn("wrong volume", " ".join(te.record(razi(), SOURCE, CHECKS)["about"]))
        r = te.record(razi(), SOURCE, dict(CHECKS, volumes_corrected=13))
        self.assertIn("13 pages that Shamela puts under the wrong volume", " ".join(r["about"]))
        self.assertEqual(r["import"]["volume_numbers_corrected"], 13)

    def test_a_checksum_mismatch_is_said(self):
        src = dict(SOURCE, files=[dict(SOURCE["files"][0], matches_published_checksum=False)])
        self.assertIn("did NOT match", " ".join(te.record(razi(), src, CHECKS)["about"]))

    def test_same_typing_needs_both_ways(self):
        r = te.record(razi(), SOURCE, CHECKS)
        same = {o["copy"] for o in r["other_copies"]["copies"] if o["same_typing"]}
        self.assertIn("openiti-Shamela0023635", same)       # 0.979 / 0.971
        self.assertIn("openiti-Masaha002591Vols", same)     # 0.91 / 0.945: both at least 0.9
        kashshaf = te.record(dict(next(e for e in t.EDITIONS if e["work"] == "kashshaf"), author_name="x"),
                             SOURCE, CHECKS)
        self.assertNotIn("quranpedia-346", {o["copy"] for o in kashshaf["other_copies"]["copies"] if o["same_typing"]})

    def test_an_edition_not_yet_compared_with_other_copies_says_so(self):
        qurtubi = dict(next(e for e in t.EDITIONS if e["work"] == "qurtubi"), author_name="al-Qurtubi")
        r = te.record(qurtubi, SOURCE, CHECKS)
        about = " ".join(r["about"])
        self.assertIn("Not yet compared with other digital copies of this work.", about)
        self.assertNotIn("Compared with 0", about)
        self.assertEqual(r["other_copies"], {"compared": None, "copies": []})
        self.assertIn("Left out: the editors' introduction", about)

    def test_labels(self):
        self.assertIn("OpenITI", te.copy_label("openiti-JK000164"))
        self.assertIn("altafsir.com", te.copy_label("openiti-Tafsir01001"))
        self.assertIn("Quranpedia", te.copy_label("quranpedia-4"))
        self.assertIn("book 38", te.copy_label("shamela4-38"))


if __name__ == "__main__":
    unittest.main()
