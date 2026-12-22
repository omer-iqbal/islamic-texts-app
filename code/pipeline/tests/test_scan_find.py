"""Tests for scan_find.py: folding Arabic catalogue text, phrase matching, scoring an item against a
print, and reading an item's files. No network: the records here are made up."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scan_find as sf  # noqa: E402

A = sf.ar


class Folding(unittest.TestCase):
    def test_hamza_ta_marbuta_vowels_and_digits_fold(self):
        self.assertEqual(sf.fold(A("<HyA'")), sf.fold(A("AHyA'")))
        self.assertEqual(sf.fold(A("Alslfyp")), sf.fold(A("Alslfyh")))
        self.assertEqual(sf.fold(A("ftHu")), sf.fold(A("ftH")))
        self.assertEqual(sf.fold(chr(0x661) + chr(0x664) + chr(0x660) + chr(0x666)), " 1406 ")

    def test_every_print_is_written_in_buckwalter(self):
        for pr in sf.PRINTS:
            for words in pr["title"]:
                [A(w) for w in words]
            [A(p) for p in pr["publisher"] + pr["editor"]]

    def test_a_phrase_is_whole_words_in_order_with_wa_or_al_allowed(self):
        t = sf.fold(A("SHyH Albxary") + " - " + A("Twq AlnjAp") + " 1422")
        self.assertTrue(sf.has_phrase(t, A("Twq AlnjAp")))
        self.assertTrue(sf.has_phrase(sf.fold(A("wAlslfyp")), A("slfyp")))
        self.assertFalse(sf.has_phrase(t, A("AlnjAp Twq")))
        self.assertFalse(sf.has_phrase(sf.fold(A("Alslfyyn")), A("Alslfy")))


class Scoring(unittest.TestCase):
    PR = {"id": "x", "title": [["ftH", "AlbAry"]], "publisher": ["Alslfyp", "AlqAhrp"], "editor": ["Ebd AlbAqy"],
          "years": ["1380"], "cites": ("commentary", "x")}

    def test_the_title_is_required_and_the_record_adds_up(self):
        doc = {"title": A("ftH AlbAry") + " 3", "description": A("Almktbp Alslfyp bAlqAhrp") + " " + chr(0x661) + "380",
               "language": "ara"}
        s = sf.score(doc, self.PR)
        self.assertEqual((s["title"], s["publisher"], s["editor"], s["year"], s["arabic"]), (True, 1, 0, 1, True))
        self.assertEqual(s["score"], 4 + 2 + 1)                 # the year in mixed digits counts
        doc["description"] += " " + A("Ebd AlbAqy")
        self.assertEqual(sf.score(doc, self.PR)["score"], 4 + 2 + 2 + 1)
        self.assertEqual(sf.score({"title": A("AlbAry"), "description": A("Alslfyp")}, self.PR)["score"], 0)
        self.assertEqual(sf.numbers_in_title(doc), [3])

    def test_queries_ask_by_title_and_by_title_with_publisher(self):
        qs = sf.queries(self.PR)
        self.assertEqual(len(qs), 3)
        self.assertTrue(qs[0].startswith("title:(") and qs[1].count('"') == 2)


class Files(unittest.TestCase):
    def test_original_pdfs_ocr_page_data_and_emptied_items(self):
        meta = {"metadata": {"imagecount": "512"}, "files": [
            {"name": "v1.pdf", "source": "original", "size": "2000000"}, {"name": "v1_text.pdf", "source": "derivative"},
            {"name": "v1_djvu.txt", "source": "derivative"}, {"name": "x_page_numbers.json", "source": "derivative"},
            {"name": "set.rar", "source": "original"}, {"name": "v1_jp2.zip", "source": "derivative"}]}
        s = sf.files_summary(meta)
        self.assertEqual((s["pdfs"], s["pdf_mb"], s["ocr"], s["page_numbers"], s["archives"], s["leaves"], s["dark"]),
                         (1, 2, True, True, 1, "512", False))
        self.assertTrue(sf.files_summary({})["dark"])


if __name__ == "__main__":
    unittest.main()
