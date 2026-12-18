"""Tests for hc_download.py: the copy list, OpenITI side files, hashes and folder choice.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_hc_download*"
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import hc_download as hd  # noqa: E402

FATH = "0875AH/data/0852IbnHajarCasqalani/0852IbnHajarCasqalani.FathBari/0852IbnHajarCasqalani.FathBari.JK000166-ara1"


class CopyList(unittest.TestCase):
    HEAD = "copy,collection,work,author_death,source,ref,note\n"

    def read(self, body: str):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.csv"
            p.write_text(self.HEAD + body, encoding="utf-8")
            return hd.read_copies(p)

    def test_good_rows(self):
        rows = self.read(f"shamela4-1455,bukhari,fathalbari,852,shamela4,1455,\nopeniti-JK000166,bukhari,fathalbari,852,openiti,{FATH},\n")
        self.assertEqual([r["copy"] for r in rows], ["shamela4-1455", "openiti-JK000166"])

    def test_duplicate_id_stops(self):
        with self.assertRaises(ValueError):
            self.read("shamela4-1,a,b,1,shamela4,1,\nshamela4-1,a,b,1,shamela4,1,\n")

    def test_id_must_match_ref(self):
        with self.assertRaises(ValueError):
            self.read("shamela4-2,a,b,1,shamela4,1,\n")
        with self.assertRaises(ValueError):
            self.read(f"openiti-JK000999,a,b,1,openiti,{FATH},\n")

    def test_unknown_source_stops(self):
        with self.assertRaises(ValueError):
            self.read("web-1,a,b,1,web,1,\n")

    def test_tracked_list_is_valid(self):
        rows = hd.read_copies(hd.COPIES_CSV)
        self.assertGreater(len(rows), 100)
        self.assertTrue(all(int(r["author_death"]) <= 1353 for r in rows))


class OpenITI(unittest.TestCase):
    def test_version_id(self):
        self.assertEqual(hd.openiti_version_id(FATH), "JK000166")
        self.assertEqual(hd.openiti_version_id("x/0855BadrDinCayni.CumdatQari.Shamela0005756-ara1.completed"),
                         "Shamela0005756")
        with self.assertRaises(ValueError):
            hd.openiti_version_id("x/README.md")

    def test_side_files(self):
        side = hd.openiti_side_files(FATH + ".completed")
        folder = "0875AH/data/0852IbnHajarCasqalani"
        self.assertEqual(side, [
            f"{folder}/0852IbnHajarCasqalani.FathBari/0852IbnHajarCasqalani.FathBari.JK000166-ara1.yml",
            f"{folder}/0852IbnHajarCasqalani.FathBari/0852IbnHajarCasqalani.FathBari.yml",
            f"{folder}/0852IbnHajarCasqalani.yml",
        ])

    def test_git_blob_sha1_matches_git(self):
        data = b"hello\n"
        self.assertEqual(hd.git_blob_sha1(data), "ce013625030ba8dba906f756967f9e9ca394464a")
        try:
            out = subprocess.run(["git", "hash-object", "--stdin"], input=data, capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError):
            return
        self.assertEqual(out.stdout.decode().strip(), hd.git_blob_sha1(data))


class Shamela(unittest.TestCase):
    def test_book_folder(self):
        names = ["07__x/1455__a", "07__x/14550__b", "07__x/145__c"]
        self.assertEqual(hd.book_folder(names, 1455), "07__x/1455__a")
        with self.assertRaises(ValueError):
            hd.book_folder(names, 9)

    def test_expected_hash_and_check(self):
        data = b"abc"
        sha = hashlib.sha256(data).hexdigest()
        self.assertEqual(hd.expected_hash({"oid": "g", "lfs": {"oid": sha}}), ("sha256", sha))
        self.assertEqual(hd.expected_hash({"oid": "g"}), ("git", "g"))
        self.assertTrue(hd.hash_matches(data, "sha256", sha))
        self.assertTrue(hd.hash_matches(data, "git", hd.git_blob_sha1(data)))
        self.assertFalse(hd.hash_matches(b"abd", "sha256", sha))


if __name__ == "__main__":
    unittest.main()
