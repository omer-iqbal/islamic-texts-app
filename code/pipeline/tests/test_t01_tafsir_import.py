"""Tests for t01_tafsir_import.py: volumes, margin notes, the file format and the proof.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_t01_tafsir*"
"""

from __future__ import annotations

import csv
import io
import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import t01_tafsir_import as t  # noqa: E402

INTRO = t.INTRO_PART
SIGN = t.CORRECTOR
D = {n: chr(0x660 + n) for n in range(10)}  # Arabic-Indic digits


def page(pid, part, num, body, foot=""):
    return {"page_id": pid, "part": part, "page_num": num, "body": body, "footnotes": foot}


def ed(margins=False, skip=()):
    return {"id": "x", "skip_parts": list(skip), "margins": margins}


PAGES = [
    page(1, INTRO, 5, "editor\rintro"),
    page(2, "1", 3, "first\rline (" + chr(0xAC) + "1)"),
    page(3, "1", 4, ""),
    page(4, "2", 5, "second\rvolume"),
]


class Volumes(unittest.TestCase):
    def test_skips_the_parts_left_out_and_keeps_empty_pages(self):
        vols = t.volumes(PAGES, [INTRO])
        self.assertEqual([(p, label, [x["page_id"] for x in ps]) for p, label, ps in vols],
                         [("1", "01", [2, 3]), ("2", "02", [4])])

    def test_a_part_without_a_number_gets_a_p_label(self):
        self.assertEqual([label for _, label, _ in t.volumes(PAGES, [])], ["p01", "01", "02"])

    def test_a_part_that_comes_back_stops(self):
        with self.assertRaises(ValueError):
            t.volumes([page(1, "1", 1, "a"), page(2, "2", 1, "b"), page(3, "1", 2, "c")], [])

    def test_volume_text_is_markers_and_bodies_unchanged(self):
        _, _, ps = t.volumes(PAGES, [INTRO])[0]
        self.assertEqual(t.volume_text(ps), '<page n="1:3"/>first\nline (' + chr(0xAC) + '1)<page n="1:4"/>')


class Margins(unittest.TestCase):
    FOOT = "(" + D[1] + ") . one\rmore\r(" + D[2] + ") . two " + SIGN + "\r(3) three"

    def test_notes_are_cut_at_numbered_lines_and_give_the_field_back(self):
        notes = t.split_notes(self.FOOT)
        self.assertEqual([n for n, _ in notes], ["1", "2", "3"])
        self.assertEqual("".join(x for _, x in notes), self.FOOT)

    def test_text_before_the_first_number_is_a_note_of_its_own(self):
        self.assertEqual(t.split_notes("lead\r(1) a"), [("", "lead\r"), ("1", "(1) a")])

    def test_a_number_inside_a_line_does_not_cut(self):
        self.assertEqual(len(t.split_notes("(1) see (2) here")), 1)

    def test_notes_signed_by_the_corrector_are_left_out_and_listed(self):
        records, excluded = t.margin_pages([page(9, "1", 7, "b", self.FOOT)])
        self.assertEqual(records, [("margin:1:7", "(" + D[1] + ") . one\nmore\n(3) three")])
        self.assertEqual([(r["volume"], r["page"], r["note"]) for r in excluded], [("1", "7", "2")])

    def test_a_page_whose_notes_are_all_left_out_has_no_record(self):
        records, excluded = t.margin_pages([page(9, "1", 7, "b", "(1) " + SIGN)])
        self.assertEqual((records, len(excluded)), ([], 1))


class Format(unittest.TestCase):
    def test_records_read_back_exactly(self):
        recs = [("vol:01", "a\rb"), ("vol:02", "")]
        self.assertEqual(t.read_records(t.write_records(recs)), recs)

    def test_a_file_must_start_with_a_heading(self):
        with self.assertRaises(ValueError):
            t.read_records("text\n## vol:01\n\nx\n")


class Proof(unittest.TestCase):
    def files(self, e, pages):
        return t.edition_files(e, pages)[0]

    def test_passes_on_its_own_files(self):
        for e in (ed(skip=[INTRO]), ed(margins=True)):
            pages = [dict(p, footnotes=Margins.FOOT) for p in PAGES]
            self.assertEqual(t.prove(e, pages, self.files(e, pages)), [])

    def test_a_changed_letter_fails(self):
        e = ed(skip=[INTRO])
        files = self.files(e, PAGES)
        files["vol-01.md"] = files["vol-01.md"].replace("first", "firsT")
        self.assertTrue(t.prove(e, PAGES, files))

    def test_a_changed_line_break_fails(self):
        e = ed(skip=[INTRO])
        files = self.files(e, PAGES)
        files["vol-02.md"] = files["vol-02.md"].replace("second\n", "second\r")
        self.assertTrue(t.prove(e, PAGES, files))

    def test_a_lost_page_marker_fails(self):
        e = ed(skip=[INTRO])
        files = self.files(e, PAGES)
        files["vol-01.md"] = files["vol-01.md"].replace('<page n="1:4"/>', "")
        self.assertTrue(t.prove(e, PAGES, files))

    def test_a_margin_note_dropped_without_listing_fails(self):
        e = ed(margins=True)
        pages = [dict(p, footnotes=Margins.FOOT) for p in PAGES]
        files = self.files(e, pages)
        files["vol-01-margin.md"] = files["vol-01-margin.md"].replace("\n(3) three", "")
        self.assertTrue(t.prove(e, pages, files))

    def test_a_note_listed_but_kept_fails(self):
        e = ed(margins=True)
        pages = [dict(p, footnotes=Margins.FOOT) for p in PAGES]
        files = self.files(e, pages)
        rows = list(csv.DictReader(io.StringIO(files["excluded.csv"])))
        rows.append({"volume": "1", "page": "3", "note": "3", "chars": "9", "reason": "x"})
        files["excluded.csv"] = t.csv_text(t.EXCLUDED_FIELDS, rows)
        self.assertTrue(t.prove(e, pages, files))

    def test_the_editions_list_the_four_works(self):
        self.assertEqual([e["work"] for e in t.EDITIONS], ["tabari", "ibnkathir", "kashshaf", "razi"])
        self.assertEqual((t.SOURCE_BREAK, t.WRITTEN_BREAK), ("\r", "\n"))  # Shamela's CR is written as LF

    def test_a_source_that_already_has_lf_fails(self):
        e = ed(skip=[INTRO])
        pages = [dict(p) for p in PAGES]
        pages[1]["body"] = "first\nline\rmore"
        self.assertTrue(t.prove(e, pages, self.files(e, pages)))

    def test_files_have_lf_where_the_source_has_cr(self):
        e = ed(margins=True)
        pages = [dict(p, footnotes=Margins.FOOT) for p in PAGES]
        files = self.files(e, pages)
        self.assertNotIn("\r", "".join(files.values()))
        self.assertIn("second\nvolume", files["vol-02.md"])


if __name__ == "__main__":
    unittest.main()
