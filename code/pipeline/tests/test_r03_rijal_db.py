"""Tests for r03_rijal_db.py: a made-up edition folder copied into the database, read back, and the
problems that stop it. The text is made up (letters as escapes), never a book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r03_rijal_db*"
"""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r03_rijal_db as r03  # noqa: E402
from dict_text import csv_bytes  # noqa: E402
from hc_import import write_records  # noqa: E402

A, B, M, N = "\u0627", "\u0628", "\u0645", "\u0646"
EID = "book-x:print-1400"


def make(root: Path, *, key_prefix: str = EID, extra_name: str | None = None, swap: bool = False,
         editor: list[tuple[str, str]] | None = None) -> Path:
    folder = root / "book-x" / "print-1400"
    folder.mkdir(parents=True)
    doc = {"edition": {"id": EID, "book": "book-x", "edition": "print-1400", "title": "Book X", "author": "A",
                       "editor": "E", "publisher": "P", "printing": "1st", "cite_as": "Book X, p. <page>"},
           "copy": {"id": "copy-1"}}
    (folder / "edition.json").write_bytes(json.dumps(doc).encode("utf-8"))
    records = [("intro", A + B), ("1", '<page n="5"/>1- ' + M + N), ("ref:1:1", "[] " + B + A)]
    (folder / "vol-01.md").write_bytes(write_records(records).encode("utf-8"))
    order = [("intro", "intro", ""), ("1", "entry", "1"), ("ref:1:1", "ref", "")]
    if swap:
        order = [order[0], order[2], order[1]]
    rows = [{"seq": n, "key": f"{key_prefix}:{p}", "place": p, "kind": k, "number": num, "page": 5, "last_page": 5,
             "heads": "", "note": "", "file": "vol-01.md"} for n, (p, k, num) in enumerate(order, 1)]
    (folder / "entries.csv").write_bytes(csv_bytes(r03.ENTRY_FIELDS, rows))
    names = [{"place": "1", "n": 1, "part": "head", "kind": "name", "text": M + N, "match": M + N},
             {"place": "1", "n": 2, "part": "head", "kind": "ism", "text": M + N, "match": M + N}]
    if extra_name:
        names.append({"place": extra_name, "n": 1, "part": "head", "kind": "ism", "text": A, "match": A})
    (folder / "names.csv").write_bytes(csv_bytes(r03.NAME_FIELDS, names))
    facts = [{"place": "1", "grade": B, "tabaqa": 3, "tabaqa_text": M, "death": "", "books": "d s",
              "books_text": N}]
    (folder / "facts.csv").write_bytes(csv_bytes(r03.FACT_FIELDS, facts))
    if editor is not None:
        (folder / "vol-01-editor.md").write_bytes(write_records(editor).encode("utf-8"))
    return folder


class Load(unittest.TestCase):
    def run_load(self, **kw) -> tuple[list[dict], list[str], sqlite3.Connection]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        make(Path(tmp.name), **kw)
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        report, errors, _ = r03.load(con, Path(tmp.name))
        return report, errors, con

    def test_copied_as_it_is(self):
        report, errors, con = self.run_load()
        self.assertEqual(errors, [])
        self.assertEqual(report[0]["records"], 3)
        self.assertEqual(con.execute("SELECT key, kind, number, page, text FROM rijal_entry WHERE place = '1'").fetchone(),
                         (EID + ":1", "entry", "1", "5", '<page n="5"/>1- ' + M + N))
        self.assertEqual(con.execute("SELECT title, copy_id FROM rijal_edition").fetchone(), ("Book X", "copy-1"))
        self.assertEqual(con.execute("SELECT count(*) FROM rijal_name").fetchone()[0], 2)
        self.assertEqual(con.execute("SELECT tabaqa, death, books FROM rijal_fact").fetchone(), (3, None, "d s"))

    def test_editor_notes_one_row_per_page(self):
        report, errors, con = self.run_load(editor=[("editor:1:5", "(1) " + M + N), ("editor:1:6", "(1) " + B)])
        self.assertEqual(errors, [])
        self.assertEqual(report[0]["editor_pages"], 2)
        self.assertEqual(con.execute("SELECT page, text FROM rijal_editor ORDER BY page").fetchall(),
                         [("1:5", "(1) " + M + N), ("1:6", "(1) " + B)])

    def test_an_editor_note_of_another_volume_stops(self):
        _, errors, _ = self.run_load(editor=[("editor:2:5", A)])
        self.assertEqual(errors, [EID + ": vol-01-editor.md: editor:2:5 is not editor:<its volume>:<page> or "
                                        "v<its volume>:p<page>:editor"])
        _, errors, _ = self.run_load(editor=[("v2:p5:editor", A)])
        self.assertEqual(len(errors), 1)

    def test_editor_notes_with_volume_and_page_prefixes(self):
        report, errors, con = self.run_load(editor=[("v1:p5:editor", "(1) " + M + N), ("v1:p16:editor", B)])
        self.assertEqual(errors, [])
        self.assertEqual(con.execute("SELECT page FROM rijal_editor ORDER BY page").fetchall(), [("1:16",), ("1:5",)])

    def test_a_key_that_is_not_edition_place_stops(self):
        _, errors, _ = self.run_load(key_prefix="other:print")
        self.assertEqual(len(errors), 3)
        self.assertIn("not " + EID + ":<place>", errors[0])

    def test_another_order_stops(self):
        _, errors, _ = self.run_load(swap=True)
        self.assertTrue(any("entries.csv and the records differ" in e for e in errors))

    def test_a_name_for_no_record_stops(self):
        _, errors, _ = self.run_load(extra_name="99")
        self.assertEqual(errors, [EID + ": names.csv: 1 places that are not records, e.g. ['99']"])


if __name__ == "__main__":
    unittest.main()
