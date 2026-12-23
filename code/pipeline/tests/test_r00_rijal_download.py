"""Tests for r00_rijal_download.py: the copy list and the manifest size.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r00_rijal_download*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r00_rijal_download as rd  # noqa: E402


class CopyList(unittest.TestCase):
    def test_tracked_list_is_valid(self):
        rows = rd.read_copies(rd.COPIES_CSV)
        self.assertEqual({r["work"] for r in rows}, set(rd.WORKS))
        for work in rd.WORKS:
            sources = {r["source"] for r in rows if r["work"] == work}
            self.assertEqual(sources, {"shamela4", "openiti"}, work)

    def test_openiti_refs_name_their_work(self):
        names = {"taqrib": "IbnHajarCasqalani.TaqribTahdhib", "tahdhib-kamal": "Mizzi.TahdhibKamal",
                 "tahdhib-tahdhib": "IbnHajarCasqalani.TahdhibTahdhib", "kashif": "Dhahabi.Kashif",
                 "siyar": "Dhahabi.SiyarAclamNubala", "mizan": "Dhahabi.MizanIctidal",
                 "lisan-mizan": "IbnHajarCasqalani.LisanMizan", "jarh-tadil": "IbnAbiHatimRazi.JarhWaTacdil"}
        for r in rd.read_copies(rd.COPIES_CSV):
            if r["source"] == "openiti":
                self.assertIn(names[r["work"]], r["ref"], r["copy"])


class CopyRows(unittest.TestCase):
    HEAD = "copy,work,author_death,source,ref,note\n"
    OI = "0875AH/data/0852X/0852X.TaqribTahdhib/0852X.TaqribTahdhib.JK000121-ara1.completed"

    def read(self, body: str):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.csv"
            p.write_text(self.HEAD + body, encoding="utf-8")
            return rd.read_copies(p)

    def test_good_rows(self):
        rows = self.read(f"shamela4-3076,taqrib,852,shamela4,3076,\nopeniti-JK000121,taqrib,852,openiti,{self.OI},\n")
        self.assertEqual([r["copy"] for r in rows], ["shamela4-3076", "openiti-JK000121"])

    def test_bad_rows_stop(self):
        for body in ("shamela4-1,taqrib,852,shamela4,2,\n",          # id does not match ref
                     "web-1,taqrib,852,web,1,\n",                    # unknown source
                     "shamela4-1,isaba,852,shamela4,1,\n",           # unknown work
                     "shamela4-1,taqrib,x,shamela4,1,\n",            # death year not a number
                     "shamela4-1,taqrib,852,shamela4,1,\nshamela4-1,taqrib,852,shamela4,1,\n"):
            with self.assertRaises(ValueError, msg=body):
                self.read(body)


class Size(unittest.TestCase):
    def test_total_counts_every_source(self):
        m = {"shamela4": {"copies": {"a": {"files": [{"size": 3}, {"size": 4}]}}},
             "openiti": {"copies": {"b": {"files": [{"size": 5}, {"missing_upstream": True}]}}}}
        self.assertEqual(rd.total_size(m), 12)


if __name__ == "__main__":
    unittest.main()
