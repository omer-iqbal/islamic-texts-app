"""Tests for d04_lisan_db.py: a made-up edition folder copied into a database as it is, and the checks
that stop it (records that are not entries.csv's, a link to no entry). Made-up text: no source text.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_d04*"
"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import d04_lisan_db as d  # noqa: E402
from hc_import import write_records  # noqa: E402

# Letters (escapes only: no Arabic in code): kaf ta ba, qaf ra alif
KTB, QRA = "\u0643\u062A\u0628", "\u0642\u0631\u0627"

ENTRIES = """seq,key,place,kind,root_bw,vowelled,found_by,order,vol,page,last_vol,last_page,copies,file,merged_into
1,e:vol:1,vol:1,volume,,,,,1,,1,3,shamela4,vol-01.md,
2,e:head:1:3,head:1:3,head,,,,,1,3,1,3,shamela4,vol-01.md,
,,head:1:3-2,head,,,,,,,,,,,head:1:3
3,e:ktb,ktb,entry,ktb,1,both,,1,3,1,4,shamela4,vol-01.md,
4,e:qrA,qrA,entry,qrA,0,both,,1,4,1,4,jk;shamela4,vol-01.md,
"""
PAGES = """seq,vol,page,copy,letters,vowel_marks,footnotes,note
1,1,,shamela4,10,0.0,0,unnumbered in the source
2,1,3,shamela4,20,30.5,1,
3,1,4,jk;shamela4,20,0.0,0,filled
"""
ROOTS = "root_bw,rank,place,rule\nktb,1,ktb,exact\nqrw,1,qrA,alif\nqry,1,qrA,alif\n"
WORDS = f"root_bw,lemma_ar,place,occurrence,word,rule\nktb,{KTB},ktb,1,{KTB},head\n"
RECORDS = [("vol:1", "title\n"), ("head:1:3", '<page n="1:3"/>head\n'),
           ("ktb", f"{KTB}: one \u00AB1\u00BB\n<page n=\"1:4\"/>two\n"), ("qrA", f"{QRA}: three\n")]


def folder(tmp: Path, roots: str = ROOTS, records=RECORDS, words: str | None = WORDS) -> Path:
    (tmp / "entries.csv").write_bytes(ENTRIES.encode())
    (tmp / "pages.csv").write_bytes(PAGES.encode())
    (tmp / "roots.csv").write_bytes(roots.encode())
    if words is not None:
        (tmp / "words.csv").write_bytes(words.encode("utf-8"))
    (tmp / "edition.json").write_bytes(b'{"edition": {}}')
    (tmp / "vol-01.md").write_bytes(write_records(records).encode("utf-8"))
    (tmp / "vol-01-editor.md").write_bytes(write_records([("editor:1:3", "(1) note\n")]).encode("utf-8"))
    return tmp


class Copy(unittest.TestCase):
    def test_copied_as_it_is(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = folder(Path(t))
            db = tmp / "c.sqlite"
            r = d.run(tmp, db)
            self.assertEqual(r["records_by_kind"], {"volume": 1, "head": 1, "entry": 2})
            con = sqlite3.connect(db)
            rows = con.execute("SELECT place, seq, kind, root_bw, vol, page, last_page, copies, text "
                               "FROM lisan_record ORDER BY seq").fetchall()
            self.assertEqual([r[0] for r in rows], ["vol:1", "head:1:3", "ktb", "qrA"])
            self.assertEqual(rows[2][1:8], (3, "entry", "ktb", 1, 3, 4, "shamela4"))
            self.assertEqual(rows[2][8], RECORDS[2][1])
            self.assertIsNone(rows[0][5])
            self.assertEqual(con.execute("SELECT * FROM lisan_note").fetchall(), [("editor:1:3", 1, 3, "(1) note\n")])
            self.assertEqual(con.execute("SELECT place FROM lisan_root_link WHERE root_bw = 'qry'").fetchall(),
                             [("qrA",)])
            self.assertEqual(con.execute("SELECT count(*), sum(page IS NULL) FROM lisan_page").fetchone(), (3, 1))
            self.assertEqual(r["root_links"], 3)
            self.assertEqual(con.execute("SELECT * FROM lisan_word").fetchall(), [("ktb", KTB, "ktb", 1, KTB, "head")])
            con.close()

    def test_no_words_file(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = folder(Path(t), words=None)
            self.assertEqual(d.run(tmp, tmp / "c.sqlite")["word_places"], 0)

    def test_word_not_there(self):
        for words in (WORDS.replace(",1,", ",2,"),  # the word occurs once only
                      WORDS.replace("ktb,1,", "ktb,1,").replace(",ktb,1", ",qrA,1"),  # not ktb's entry
                      WORDS + WORDS.splitlines()[1] + "\n"):  # twice
            with self.subTest(words=words.encode("unicode_escape")), tempfile.TemporaryDirectory() as t:
                tmp = folder(Path(t), words=words)
                with self.assertRaises(SystemExit):
                    d.run(tmp, tmp / "c.sqlite")

    def test_records_not_entries(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = folder(Path(t), records=RECORDS[:3])
            with self.assertRaises(SystemExit):
                d.run(tmp, tmp / "c.sqlite")

    def test_link_to_no_entry(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = folder(Path(t), roots=ROOTS + "xyz,1,nope,exact\n")
            with self.assertRaises(SystemExit):
                d.run(tmp, tmp / "c.sqlite")
            tmp2 = folder(Path(t), roots=ROOTS.replace("qrw,1,qrA", "qrw,2,qrA"))
            with self.assertRaises(SystemExit):
                d.run(tmp2, tmp2 / "c.sqlite")


if __name__ == "__main__":
    unittest.main()
