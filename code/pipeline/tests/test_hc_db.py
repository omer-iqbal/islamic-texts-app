"""Tests for hc_db.py: record rows with their keys and printed pages, the hadith links (ranges,
merged records, conflicts), the editor records and the verification seals.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_hc_db*"
"""

from __future__ import annotations

import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import hc_db as hd  # noqa: E402
from hc_import import LINK_FIELDS, write_records  # noqa: E402

E = "fath-al-bari:salafiyya-1380"


def link(place: str, **kw: str) -> dict:
    return {**{f: "" for f in LINK_FIELDS}, "place": place, **kw}


LINKS = [
    link("vol:1", linked_by="volume", file="vol-01.md"),
    link("52", hadith_key="bukhari:52", number="52", linked_by="number_text", file="vol-01.md"),
    link("53-54", hadith_key="bukhari:53", last_hadith_key="bukhari:54", number="53, 54",
         linked_by="number_neighbours", file="vol-01.md"),
    link("head:1:3", linked_by="heading", file="vol-01.md"),
    link("56", hadith_key="bukhari:56", number="56", linked_by="conflict", other_hadith_key="bukhari:55",
         file="vol-02.md"),
    link("54", hadith_key="bukhari:54", number="54", linked_by="number_text", merged_into="53-54"),
    link("head:1:2", linked_by="heading", merged_into="52"),
]
FILES = [
    ("vol-01.md", write_records([("vol:1", '<page n="1:1"/>opening'), ("52", "a<page n=\"1:2\"/>b"),
                                 ("53-54", "c"), ("head:1:3", '<page n="1:3"/>d')])),
    ("vol-02.md", write_records([("56", '<page n="2:1"/>e<page n="2:2"/>f')])),
]


class Records(unittest.TestCase):
    def test_keys_links_and_printed_pages(self):
        rows, errors = hd.record_rows(E, "bukhari", FILES, LINKS)
        self.assertEqual(errors, [])
        self.assertEqual([(r[0], r[4], r[5], r[6], r[9], r[10], r[11]) for r in rows], [
            (E + ":vol:1", 1, None, None, "volume", "1:1", "1:1"),
            (E + ":52", 2, "bukhari:52", None, "number_text", "1:1", "1:2"),     # starts on 1:1, runs to 1:2
            (E + ":53-54", 3, "bukhari:53", "bukhari:54", "number_neighbours", "1:2", "1:2"),
            (E + ":head:1:3", 4, None, None, "heading", "1:3", "1:3"),
            (E + ":56", 5, "bukhari:56", None, "conflict", "2:1", "2:2"),
        ])
        self.assertEqual(rows[4][7], "bukhari:55")
        self.assertEqual([r[12] for r in rows], ['<page n="1:1"/>opening', 'a<page n="1:2"/>b', "c",
                                                 '<page n="1:3"/>d', '<page n="2:1"/>e<page n="2:2"/>f'])

    def test_a_record_without_a_link_row_and_a_row_without_a_record_are_problems(self):
        _rows, errors = hd.record_rows(E, "bukhari", FILES, LINKS[:-3] + [link("99", file="vol-02.md")])
        self.assertIn("56: no row in links.csv", errors)
        self.assertIn("99: in links.csv, not in the files", errors)


class Links(unittest.TestCase):
    def test_ranges_merged_records_and_conflicts(self):
        rows = sorted(hd.link_rows(E, LINKS))
        self.assertEqual(rows, [
            ("bukhari:52", E, "52", "record"),
            ("bukhari:53", E, "53-54", "record"),
            ("bukhari:54", E, "53-54", "record"),
            ("bukhari:55", E, "56", "other"),          # a conflict shows under both hadith
            ("bukhari:56", E, "56", "record"),
        ])

    def test_a_hadiths_text_apart_from_its_commentary(self):
        row = {f: "" for f in hd.LINK_FIELDS}
        text = {**row, "place": "matn:7", "hadith_key": "bukhari:7", "linked_by": "matn"}
        own = {**row, "place": "7", "hadith_key": "bukhari:7", "linked_by": "number_text"}
        self.assertEqual(sorted(hd.link_rows(E, [text, own])),
                         [("bukhari:7", E, "7", "record"), ("bukhari:7", E, "matn:7", "matn")])
        self.assertEqual(hd.matn_errors([text, own]), [])
        # Without a record on the same hadith, or with two, the app would show it nowhere.
        self.assertEqual(len(hd.matn_errors([text])), 1)
        self.assertEqual(len(hd.matn_errors([text, {**text, "place": "matn:8"}, own])), 1)
        self.assertEqual(len(hd.matn_errors([{**text, "merged_into": "6"}, own])), 1)

    def test_span(self):
        self.assertEqual(hd.span("bukhari:7", ""), ["bukhari:7"])
        self.assertEqual(hd.span("bukhari:7", "bukhari:9"), ["bukhari:7", "bukhari:8", "bukhari:9"])
        with self.assertRaises(ValueError):
            hd.span("bukhari:9", "muslim:10")


class Editor(unittest.TestCase):
    def test_editor_records_keep_their_page(self):
        files = [("vol-06-editor.md", write_records([("editor:6:629", "(1) note")]))]
        self.assertEqual(hd.editor_rows(E, files), [(E + ":editor:6:629", E, "editor:6:629", "6:629", "(1) note")])
        with self.assertRaises(SystemExit):
            hd.editor_rows(E, [("x.md", write_records([("52", "t")]))])


class Chapters(unittest.TestCase):
    def test_rows_and_problems(self):
        rows = [{"place": "head:1:3", "record": "head:1:3", "collection": "bukhari", "book_no": "1", "chapter_no": "2",
                 "title_dice": "0.90", "hadith": "agree"},
                {"place": "head:1:2", "record": "52", "collection": "bukhari", "book_no": "1", "chapter_no": "",
                 "title_dice": "1.00", "hadith": "agree"}]
        records = {"head:1:3", "52"}
        books, chapters = {("bukhari", 1)}, {("bukhari", 1, 2)}
        out, errors = hd.chapter_rows(E, rows, records, LINKS, books, chapters)
        self.assertEqual(errors, [])
        self.assertEqual(out[1], (E, "head:1:2", "52", "bukhari", 1, None, 1.0, "agree"))
        bad = [{**rows[0], "record": "52"}, {**rows[1], "chapter_no": "9"}, {**rows[0], "place": "52", "record": "52"}]
        _out, errors = hd.chapter_rows(E, bad, records, LINKS, books, chapters)
        self.assertEqual(len(errors), 3)


class Verification(unittest.TestCase):
    def test_seals(self):
        texts = {E + ":52": (E, "52", "the text")}
        seal = hashlib.sha256("the text".encode("utf-8")).hexdigest()
        row = {"key": E + ":52", "print": "salafiyya", "verifier": "omer", "verified_at": "2026-12-21T00:00:00Z",
               "seal": seal}
        rows, errors = hd.verification_rows([row], texts, {"omer"})
        self.assertEqual((rows, errors), ([(E + ":52", E, "52", "salafiyya", "omer", "2026-12-21T00:00:00Z")], []))
        _r, errors = hd.verification_rows([{**row, "seal": "0" * 64}], texts, {"omer"})
        self.assertEqual(len(errors), 1)
        _r, errors = hd.verification_rows([{**row, "verifier": "x"}, {**row, "key": E + ":99"}], texts, {"omer"})
        self.assertEqual(len(errors), 2)


class Files(unittest.TestCase):
    def test_volume_files_are_read_in_the_order_links_csv_gives(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            rows = [link("x", file="vol-p00.md"), link("1", file="vol-01.md")]
            with open(folder / "links.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, LINK_FIELDS, lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
            for name in ("vol-01.md", "vol-p00.md", "vol-01-editor.md"):
                (folder / name).write_bytes(write_records([("1", "t")]).encode("utf-8"))
            files, editors, links = hd.edition_files(folder)
            self.assertEqual([n for n, _ in files], ["vol-p00.md", "vol-01.md"])
            self.assertEqual([n for n, _ in editors], ["vol-01-editor.md"])
            (folder / "vol-02.md").write_bytes(b"")
            with self.assertRaises(SystemExit):
                hd.edition_files(folder)


if __name__ == "__main__":
    unittest.main()
