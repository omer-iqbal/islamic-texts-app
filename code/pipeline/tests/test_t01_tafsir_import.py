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
from tafsir_places import Cut  # noqa: E402

INTRO = t.INTRO_PART
SIGN = t.CORRECTOR
D = {n: chr(0x660 + n) for n in range(10)}  # Arabic-Indic digits


def page(pid, part, num, body, foot=""):
    return {"page_id": pid, "part": part, "page_num": num, "body": body, "footnotes": foot}


def ed(margins=False, skip=(), start=None):
    return {"id": "x", "skip_parts": list(skip), "margins": margins, "start": start}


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

    def test_pages_before_the_first_page_kept_are_left_out(self):
        # An editor's introduction printed in volume 1 before the author's text (al-Baghawi).
        self.assertEqual([p["page_id"] for p in t.kept_pages(PAGES, [], "1:4")], [3, 4])
        self.assertEqual([p["page_id"] for p in t.kept_pages(PAGES, [INTRO], None)], [2, 3, 4])
        self.assertEqual([(p, [x["page_id"] for x in ps]) for p, _, ps in t.volumes(PAGES, [], "1:4")],
                         [("1", [3]), ("2", [4])])
        with self.assertRaises(ValueError):
            t.kept_pages(PAGES, [], "1:99")

    def test_kept_text_is_markers_and_bodies_unchanged(self):
        kept, text = t.kept_text(PAGES, [INTRO])
        self.assertEqual([p["page_id"] for p in kept], [2, 3, 4])
        self.assertEqual(text, '<page n="1:3"/>first\nline (' + chr(0xAC) + '1)<page n="1:4"/><page n="2:5"/>second\nvolume')


class PageLabels(unittest.TestCase):
    ROW = {"page_id": "4", "volume": "2", "page": "5", "volume_in_print": "3"}

    def test_a_listed_page_takes_the_prints_volume_and_nothing_else_changes(self):
        out = t.relabel(PAGES, [self.ROW])
        self.assertEqual([t.marker(p) for p in out[1:]], ['<page n="1:3"/>', '<page n="1:4"/>', '<page n="3:5"/>'])
        self.assertEqual([dict(p, part=0) for p in out], [dict(p, part=0) for p in PAGES])
        self.assertEqual(PAGES[3]["part"], "2", "the copy's own page is not touched")

    def test_a_row_that_is_not_the_copys_page_stops(self):
        for rows in ([dict(self.ROW, page="6")], [dict(self.ROW, volume="1")], [dict(self.ROW, page_id="99")],
                     [self.ROW, self.ROW]):
            with self.subTest(rows), self.assertRaises(ValueError):
                t.relabel(PAGES, rows)

    def test_the_list_is_the_users_decision(self):
        import csv
        with t.PAGE_LABELS.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 13)
        self.assertEqual({(r["edition_id"], r["decided_by"]) for r in rows}, {("baghawi-tayba-1417", "omer-Iqbal")})
        self.assertEqual(len(t.page_labels("baghawi-tayba-1417")), 13)
        self.assertEqual(t.page_labels("razi-ihya-1420"), [])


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
        """The text before volume 2 is the work's opening (000.md); volume 2 is the passage 1:1 (001.md)."""
        _, text = t.kept_text(pages, e["skip_parts"], e["start"])
        cut = Cut(text.index('<page n="2:5"/>'), 1, 1, 1, "heading")
        return t.edition_files(e, pages, [cut])[0]

    def test_passes_on_its_own_files(self):
        for e in (ed(skip=[INTRO]), ed(margins=True), ed(start="1:4")):
            pages = [dict(p, footnotes=Margins.FOOT) for p in PAGES]
            self.assertEqual(t.prove(e, pages, self.files(e, pages)), [])

    def test_a_changed_letter_fails(self):
        e = ed(skip=[INTRO])
        files = self.files(e, PAGES)
        files["000.md"] = files["000.md"].replace("first", "firsT")
        self.assertTrue(t.prove(e, PAGES, files))

    def test_a_changed_line_break_fails(self):
        e = ed(skip=[INTRO])
        files = self.files(e, PAGES)
        files["001.md"] = files["001.md"].replace("second\n", "second\r")
        self.assertTrue(t.prove(e, PAGES, files))

    def test_a_lost_page_marker_fails(self):
        e = ed(skip=[INTRO])
        files = self.files(e, PAGES)
        files["000.md"] = files["000.md"].replace('<page n="1:4"/>', "")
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

    def test_pages_left_out_before_the_first_page_kept_do_not_come_back(self):
        e = ed(start="1:4")
        files = self.files(e, PAGES)
        self.assertNotIn("first", "".join(files.values()))
        files["000.md"] = files["000.md"].replace('<page n="1:4"/>', '<page n="1:3"/>first\nline<page n="1:4"/>')
        self.assertTrue(t.prove(e, PAGES, files))

    def test_the_editions_list_the_seven_works(self):
        self.assertEqual([e["work"] for e in t.EDITIONS],
                         ["tabari", "ibnkathir", "kashshaf", "razi", "baghawi", "qurtubi", "abuhayyan"])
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
        self.assertIn("second\nvolume", files["001.md"])


if __name__ == "__main__":
    unittest.main()


class Passages(unittest.TestCase):
    TEXT = "opening\nA\nB\nC\nD\n"

    def cut(self, line, s, a, b=None):
        return Cut(self.TEXT.index(line + "\n"), s, a, a if b is None else b, "heading")

    def test_keys_and_texts(self):
        cuts = [self.cut("A", 1, 0), self.cut("B", 1, 1, 3), self.cut("C", 2, 5), self.cut("D", 2, 5)]
        got = t.passages(self.TEXT, cuts)
        self.assertEqual([(k, s) for k, s, _ in got], [("intro", 0), ("1:intro", 1), ("1:1-3", 1), ("2:5", 2), ("2:5#2", 2)])
        self.assertEqual("".join(x for _, _, x in got), self.TEXT)

    def test_a_surah_title_on_a_plain_line_when_it_has_no_title_tag(self):
        # al-Qurtubi: most surahs open with a title tag, a few with a plain line "Sura ...".
        sura, aya, name = "\u0633\u0648\u0631\u0629", "\u0622\u064a\u0629", "\u0627\u0644\u0628\u0642\u0631\u0629"

        def head(s, a):
            return f"<span data-type='title' id=toc-1>[{sura} {name} ({s}) : {aya} {a}]</span>"
        text = f"x\n{head(1, 1)}\nA\n{head(1, 2)}\nB\n{sura} {name}\nC\n{head(2, 1)}\nD\n"
        keys = {}
        for by in ("title", "title+line"):
            cuts, _ = t.passage_cuts("heading", text, [], [], by)
            keys[by] = [k for k, _, _ in t.passages(text, cuts)]
        self.assertEqual(keys["title"], ["intro", "1:1", "1:2", "2:1"])
        self.assertEqual(keys["title+line"], ["intro", "1:1", "1:2", "2:intro", "2:1"])
        with self.assertRaises(ValueError):
            t.passage_cuts("heading", text, [], [], "lines")

    def test_no_opening_when_the_first_passage_starts_the_text(self):
        got = t.passages("A\nB\n", [Cut(0, 1, 1, 1, "anchor"), Cut(2, 1, 2, 2, "anchor")])
        self.assertEqual([k for k, _, _ in got], ["1:1", "1:2"])

    def test_a_surah_going_back_stops(self):
        with self.assertRaises(ValueError):
            t.passages(self.TEXT, [self.cut("A", 2, 1), self.cut("B", 1, 1)])

    def test_two_cuts_at_one_place_stop(self):
        with self.assertRaises(ValueError):
            t.passages(self.TEXT, [self.cut("A", 1, 1), self.cut("A", 1, 2)])

    def test_surah_of_a_key(self):
        self.assertEqual([t.surah_of(k) for k in ("intro", "2:intro", "2:ending", "2:1-5", "24:62#2")], [0, 2, 2, 2, 24])
        for bad in ("vol:01", "2:0", "2:end", "2:intro-3"):
            with self.assertRaises(ValueError):
                t.surah_of(bad)


class ProofOfPassages(unittest.TestCase):
    def setUp(self):
        self.e = ed(skip=[INTRO])
        self.files = Proof.files(None, self.e, PAGES)

    def test_a_passage_in_another_surahs_file_fails(self):
        self.files["000.md"] = self.files["000.md"].replace("## intro", "## 1:9")
        self.assertTrue(any("not of this surah" in x for x in t.prove(self.e, PAGES, self.files)))

    def test_a_key_used_twice_fails(self):
        self.files["000.md"] = self.files["000.md"].replace("## intro", "## 1:1")
        files = {"001.md": self.files["000.md"] + "\n" + self.files["001.md"]}
        self.assertTrue(any("twice" in x for x in t.prove(self.e, PAGES, files)))

    def test_passages_out_of_order_fail(self):
        (_, opening), = t.read_records(self.files["000.md"])
        (_, volume2), = t.read_records(self.files["001.md"])
        files = {"001.md": t.write_records([("1:1", volume2), ("1:2", opening)])}
        self.assertTrue(any("not the pages' text" in x for x in t.prove(self.e, PAGES, files)))


class Source(unittest.TestCase):
    def test_checksums_are_checked_against_the_manifest(self):
        import hashlib
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d)
            (raw / "tafsir" / "shamela4" / "9").mkdir(parents=True)
            f = raw / "tafsir" / "shamela4" / "9" / "pages.jsonl"
            f.write_bytes(b"abc")
            good = hashlib.sha256(b"abc").hexdigest()
            manifest = raw / "m.json"

            def write(sha):
                manifest.write_text(json.dumps({"shamela4": {"revision": "r1", "last_modified": "2026-05-19T00:00:00Z",
                                                             "copies": {"shamela4-9": {"files": [
                                                                 {"path": "shamela4/9/pages.jsonl", "sha256": sha}]}}}}))
            old = t.RAW_DIR
            t.RAW_DIR = raw
            try:
                write(good)
                got = t.check_source("9", manifest)
                self.assertEqual((got["dataset_revision"], got["revision_date"]), ("r1", "2026-05-19"))
                self.assertTrue(got["files"][0]["matches_published_checksum"])
                write("0" * 64)
                with self.assertRaises(SystemExit):
                    t.check_source("9", manifest)
            finally:
                t.RAW_DIR = old

    def test_marks_per_letter(self):
        page = {"body": "\u0628\u064e\u0628"}   # two letters, one mark
        self.assertEqual(t.marks_per_letter([page]), 0.5)


class Links(unittest.TestCase):
    def test_in_range_and_nearby(self):
        places = ["intro", "1:1-2", "1:4", "2:intro"]   # ayah 1:3 has no passage; surah 2 none at all
        links = t.ayah_links(places, [(1, 1), (1, 2), (1, 3), (1, 4), (2, 1)])
        self.assertEqual([(r["surah"], r["ayah"], r["place"], r["how"]) for r in links], [
            (1, 1, "1:1-2", "passage"), (1, 2, "1:1-2", "passage"), (1, 3, "1:1-2", "nearby"),
            (1, 4, "1:4", "passage")])

    def test_at_a_surahs_start_the_passage_after(self):
        links = t.ayah_links(["1:intro", "1:2-3"], [(1, 1), (1, 2), (1, 3)])
        self.assertEqual((links[0]["place"], links[0]["how"]), ("1:2-3", "nearby"))

    def test_an_ayah_in_two_passages_links_both(self):
        links = t.ayah_links(["1:1-2", "1:2-3", "1:2#2"], [(1, 2)])
        self.assertEqual([r["place"] for r in links], ["1:1-2", "1:2-3", "1:2#2"])


class Guard(unittest.TestCase):
    def test_a_different_file_is_replaced_only_with_replace(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "ed"
            self.assertEqual(t.write_folder(folder, {"001.md": "a", "links.csv": "l"}, False), [])
            (folder / "edition.json").write_text("{}")
            # the same files again, and a new one: nothing replaced, edition.json left alone
            self.assertEqual(t.write_folder(folder, {"001.md": "a", "links.csv": "l", "002.md": "b"}, False), [])
            for files in ({"001.md": "A", "links.csv": "l", "002.md": "b"},    # a file changes
                          {"001.md": "a", "002.md": "b"}):                    # a file is no longer made
                with self.assertRaises(SystemExit):
                    t.write_folder(folder, files, False)
            self.assertEqual((folder / "001.md").read_text(), "a")
            self.assertEqual(t.write_folder(folder, {"001.md": "A", "002.md": "b"}, True), ["001.md", "links.csv"])
            self.assertEqual(sorted(x.name for x in folder.iterdir()), ["001.md", "002.md", "edition.json"])

    def test_the_files_of_other_scripts_are_left_alone(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "ed"
            t.write_folder(folder, {"001.md": "a"}, False)
            (folder / "quotes.csv").write_text("q")
            (folder / "scans.csv").write_text("s")
            self.assertEqual(t.write_folder(folder, {"001.md": "a"}, False), [])
            self.assertEqual(t.write_folder(folder, {"001.md": "A"}, True), ["001.md"])
            self.assertEqual((folder / "quotes.csv").read_text(), "q")
            self.assertEqual((folder / "scans.csv").read_text(), "s")
            self.assertEqual((folder / "001.md").read_text(), "A")
