"""Tests for tafsir_download.py: the copy list, Quranpedia's manifest and the manifest size.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_tafsir_download*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import tafsir_download as td  # noqa: E402

FIVE = {"tabari", "kashshaf", "ibnkathir", "razi", "ibnashur"}
# Imported on 2026-12-22 from their Shamela copy alone (the user's word); not compared with other copies yet.
LATER = {"baghawi", "qurtubi", "abuhayyan"}


class CopyList(unittest.TestCase):
    def test_tracked_list_is_valid(self):
        rows = td.read_copies(td.COPIES_CSV)
        self.assertEqual({r["work"] for r in rows}, FIVE | LATER)
        for work in FIVE:
            sources = {r["source"] for r in rows if r["work"] == work}
            self.assertEqual(sources, {"shamela4", "openiti", "quranpedia"}, work)
        for work in LATER:
            sources = {r["source"] for r in rows if r["work"] == work}
            self.assertEqual(sources, {"shamela4"}, work)

    def test_openiti_refs_name_their_work(self):
        names = {"tabari": "Tabari.JamicBayan", "kashshaf": "Zamakhshari.Kashshaf", "ibnkathir": "IbnKathir.TafsirQuran",
                 "razi": "FakhrDinRazi.MafatihGhayb", "ibnashur": "TahrirWaTanwir"}
        for r in td.read_copies(td.COPIES_CSV):
            if r["source"] == "openiti":
                self.assertIn(names[r["work"]], r["ref"], r["copy"])


class CopyRows(unittest.TestCase):
    HEAD = "copy,work,author_death,source,ref,note\n"

    def read(self, body: str):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.csv"
            p.write_text(self.HEAD + body, encoding="utf-8")
            return td.read_copies(p)

    def test_good_rows(self):
        rows = self.read("shamela4-6118,razi,606,shamela4,6118,\nquranpedia-352,razi,606,quranpedia,352,\n")
        self.assertEqual([r["copy"] for r in rows], ["shamela4-6118", "quranpedia-352"])

    def test_bad_rows_stop(self):
        for body in ("quranpedia-1,a,1,quranpedia,2,\n", "web-1,a,1,web,1,\n",
                     "shamela4-1,a,1,shamela4,1,\nshamela4-1,a,1,shamela4,1,\n"):
            with self.assertRaises(ValueError, msg=body):
                self.read(body)


class Quranpedia(unittest.TestCase):
    SHA = "ab" * 32

    def test_one_entry_with_its_hash(self):
        m = {"files": [{"name": "tafsir-book-4.json.gz", "sha256": self.SHA},
                       {"name": "tafsir-book-44.json.gz", "sha256": self.SHA}]}
        self.assertEqual(td.quranpedia_file(m, 4)["name"], "tafsir-book-4.json.gz")

    def test_missing_duplicate_or_unhashed_stops(self):
        e = {"name": "tafsir-book-4.json.gz", "sha256": self.SHA}
        for files in ([], [e, e], [{"name": "tafsir-book-4.json.gz", "sha256": ""}]):
            with self.assertRaises(ValueError):
                td.quranpedia_file({"files": files}, 4)


class Manifest(unittest.TestCase):
    def test_total_size_counts_meta_and_copies(self):
        m = {"shamela4": {"meta_files": [{"size": 5}], "copies": {"a": {"files": [{"size": 7}, {"size": 1}]}}},
             "openiti": {"copies": {"b": {"files": [{"size": 10}, {"path": "x", "missing_upstream": True}]}}}}
        self.assertEqual(td.total_size(m), 23)

    def test_meta_files_are_in_the_meta_folder(self):
        self.assertTrue(all(p.startswith("_meta/") for p in td.HF_META_FILES))


if __name__ == "__main__":
    unittest.main()
