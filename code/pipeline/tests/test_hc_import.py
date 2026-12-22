"""Tests for hc_import.py: records cut at line starts, page markers, the copy's headings, the
editor's footnotes, the file format, and the proof that the files give the pages back.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_hc_import*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import hc_import as hi  # noqa: E402
import hc_link as hl  # noqa: E402
from test_hc_place import FakePlacing, ws  # noqa: E402

NOT = chr(0xAC)


def title(words: str, n: int) -> str:
    return f"<span data-type='title' id=toc-{n}>{words}</span>"


def page(pid: int, num: int, lines: list[str], foot: str = "", part: str = "1") -> dict:
    return {"page_id": pid, "part": part, "page_num": num, "body": "\r".join(lines), "footnotes": foot}


def filler(start: int, n: int) -> str:
    return ws(*range(start, start + n))


class Format(unittest.TestCase):
    def test_write_then_read_gives_the_records(self):
        recs = [("1", "a\n\nb\n"), ("head:1:2", "c"), ("text:5", "d\n")]
        content = hi.write_records(recs)
        self.assertTrue(content.endswith("\n") and not content.endswith("\n\n\n"))
        self.assertEqual(hi.read_records(content), recs)
        self.assertEqual(hi.write_records(hi.read_records(content)), content)

    def test_a_file_must_start_with_a_heading(self):
        with self.assertRaises(ValueError):
            hi.read_records("text\n## 1\n\nx\n")


class Cutting(unittest.TestCase):
    def test_empty_pages_are_skipped_and_order_is_page_id(self):
        kept, empty = hi.text_pages([page(3, 3, ["b"]), page(1, 1, [""]), page(2, 2, ["a"])])
        self.assertEqual(([p["page_id"] for p in kept], empty), ([2, 3], 1))

    def test_headings_cut_at_their_line_and_number_on_a_shared_page(self):
        pages = [page(1, 7, ["x " + title("t", 1), "y", title("u", 2)])]
        self.assertEqual(hi.heading_cuts(pages), [(0, 0, "head", "head:1:7"), (0, len("x " + title("t", 1)) + 3,
                                                                              "head", "head:1:7-2")])

    def test_headings_are_numbered_per_printed_page_when_the_copy_splits_one(self):
        # al-Sindi on Ibn Majah (2026-12-22): about four Shamela pages per printed page
        pages = [page(1, 7, [title("t", 1)]), page(2, 7, [title("u", 2), title("v", 3)]), page(3, 8, [title("w", 4)])]
        self.assertEqual([c[3] for c in hi.heading_cuts(pages)], ["head:1:7", "head:1:7-2", "head:1:7-3", "head:1:8"])

    def test_a_hadith_record_keeps_a_line_it_shares_with_a_heading(self):
        cuts, merged = hi.merge_cuts([(0, 5, "head", "head:1:1"), (0, 5, "hadith", "3"), (0, 0, "hadith", "2"),
                                      (0, 9, "hadith", "4"), (0, 9, "hadith", "text:5")])
        self.assertEqual([c[3] for c in cuts], ["2", "3", "4"])
        self.assertEqual(merged, {"head:1:1": "3", "text:5": "4"})

    def test_each_volume_opens_a_record_unless_one_starts_on_its_first_line(self):
        pages = [page(1, 3, ["a"]), page(2, 4, ["b"]), page(3, 3, ["c"], part="2")]
        self.assertEqual(hi.volume_cuts(pages), [(0, 0, "volume", "vol:1"), (2, 0, "volume", "vol:2")])
        cuts, merged = hi.merge_cuts([(0, 0, "head", "head:1:3")] + hi.volume_cuts(pages))
        self.assertEqual(([c[3] for c in cuts], merged), (["head:1:3", "vol:2"], {}))

    def test_consecutive_hadith_on_one_line_make_a_range(self):
        links = {n: {"place": n, "hadith_key": f"x:{n}", "last_hadith_key": "", "number": n,
                     "linked_by": "number_text", "other_hadith_key": ""} for n in ("1", "2", "3", "7", "9")}
        links["3"]["linked_by"] = "number"
        cuts, merged = hi.merge_cuts([(0, 0, "hadith", "1"), (0, 0, "hadith", "2"), (0, 0, "hadith", "3"),
                                      (0, 5, "hadith", "7"), (0, 5, "hadith", "9")])
        cuts, merged = hi.ranges(cuts, merged, links)
        self.assertEqual([c[3] for c in cuts], ["1-3", "7"])
        self.assertEqual(merged, {"2": "1-3", "3": "1-3", "9": "7"})         # 9 is not 7's next number
        self.assertEqual((links["1-3"]["hadith_key"], links["1-3"]["last_hadith_key"], links["1-3"]["number"],
                          links["1-3"]["linked_by"]), ("x:1", "x:3", "1, 2, 3", "number"))
        self.assertNotIn("1", links)

    def test_a_range_takes_only_its_own_hadith_not_a_heading_or_another_number_on_its_line(self):
        # al-Minhaj (2026-12-22): a heading tag on the line of a pair stopped the import
        links = {n: {"place": n, "hadith_key": f"x:{n}", "last_hadith_key": "", "number": n,
                     "linked_by": "number_text", "other_hadith_key": ""} for n in ("1", "2", "5")}
        cuts, merged = hi.merge_cuts([(0, 0, "head", "head:1:1"), (0, 0, "hadith", "1"), (0, 0, "hadith", "2"),
                                      (0, 0, "hadith", "5")])
        cuts, merged = hi.ranges(cuts, merged, links)
        self.assertEqual([c[3] for c in cuts], ["1-2"])
        self.assertEqual(merged, {"head:1:1": "1-2", "2": "1-2", "5": "1-2"})
        self.assertEqual((links["1-2"]["last_hadith_key"], links["1-2"]["number"]), ("x:2", "1, 2"))
        self.assertIn("5", links)

    def test_a_conflict_in_a_range_keeps_the_hadith_its_text_is(self):
        # al-Minhaj (2026-12-22): '2002-2003', the second conflicted, lost the hadith of its text
        links = {n: {"place": n, "hadith_key": f"x:{n}", "last_hadith_key": "", "number": n,
                     "linked_by": "number_text", "other_hadith_key": ""} for n in ("1", "2")}
        links["2"].update(linked_by="conflict", other_hadith_key="x:9")
        cuts, merged = hi.merge_cuts([(0, 0, "hadith", "1"), (0, 0, "hadith", "2")])
        hi.ranges(cuts, merged, links)
        self.assertEqual((links["1-2"]["linked_by"], links["1-2"]["other_hadith_key"]), ("conflict", "x:9"))

    def test_segments_carry_page_markers_and_text_before_the_first_cut_is_the_intro(self):
        pages = [page(1, 1, ["aa", "bb"]), page(2, 2, ["cc", "dd"])]
        segs = hi.segments(pages, [(0, 3, "hadith", "1"), (1, 0, "hadith", "2"), (1, 3, "hadith", "3")])
        self.assertEqual(segs, [("intro", 0, '<page n="1:1"/>aa\n'), ("1", 0, "bb"),
                                ("2", 1, '<page n="1:2"/>cc\n'), ("3", 1, "dd")])


class ImportEndToEnd(unittest.TestCase):
    """A tiny copy with hc_link's records (as in test_hc_link), a heading and a footnote."""

    def pages(self):
        return [
            page(10, 1, [title(filler(4000, 3), 1), "1 - " + ws(*range(100, 110)), "", "2 - " + filler(3000, 5)]),
            page(11, 2, ["3 - " + ws(*range(300, 310)) + f" (" + NOT + "1)", ws(*range(500, 510)),
                         "4 - " + ws(*range(600, 610))], foot="(" + NOT + "1) " + filler(4100, 4)),
            page(12, 3, [ws(*range(800, 810)), "8 - " + filler(3010, 210)]),
            page(13, 4, ["10 - " + filler(3300, 20)]),
            page(9, 0, [""]),
        ]

    def test_records_files_and_proof(self):
        pages, empty = hi.text_pages(self.pages())
        self.assertEqual(empty, 1)
        lines = hi.page_lines(pages)
        folded, flags, _pg, starts = hl.copy_tokens([(ln, pid) for ln, pid, _, _ in lines])
        _r, records = hl.link_against("x", folded, flags, hl.grams(folded), starts, "print_number", FakePlacing())
        hcuts, links, n = hi.hadith_cuts(pages, lines, records, starts)
        self.assertEqual(n, len(folded))
        cuts, merged = hi.merge_cuts(hcuts + hi.heading_cuts(pages) + hi.volume_cuts(pages))
        self.assertEqual(merged, {})
        segs = hi.segments(pages, cuts)
        self.assertEqual([s[0] for s in segs], ["head:1:1", "1", "2", "3", "text:5", "4", "8", "10"])
        self.assertTrue(segs[6][2].startswith('<page n="1:3"/>'))          # x:8's text before its number
        self.assertEqual(links["4"]["linked_by"], "conflict")
        self.assertEqual(links["4"]["other_hadith_key"], "x:6")
        self.assertEqual(links["text:5"]["number"], "")
        self.assertEqual(links["10"]["number"], "10")

        files = [("vol-01.md", hi.write_records([(p, t) for p, _, t in segs]))]
        ed = [("vol-01-editor.md", hi.write_records([("editor:1:2", "(" + NOT + "1) " + filler(4100, 4))]))]
        self.assertEqual(hi.prove(pages, files, ed), [])

        changed = [(files[0][0], files[0][1].replace(ws(301), ws(302), 1))]
        self.assertIn("the records without the page markers are not the pages' text", hi.prove(pages, changed, ed))
        no_marker = [(files[0][0], files[0][1].replace('<page n="1:2"/>', "", 1))]
        self.assertIn("the page markers are not the pages in order", hi.prove(pages, no_marker, ed))
        self.assertIn("the editor records are not the pages' footnotes", hi.prove(pages, files, []))


class DataText(unittest.TestCase):
    """data/text/ is the text once written: a run never overwrites a different text unasked."""

    def test_the_key_is_book_colon_edition(self):
        self.assertEqual(hi.edition_dir("fath-al-bari:salafiyya-1380"),
                         hi.TEXT_DIR / "fath-al-bari" / "salafiyya-1380")
        for bad in ("fathalbari-salafiyya-1380", "Fath:x", "a:b:c", "a:1x"):
            with self.assertRaises(SystemExit, msg=bad):
                hi.edition_dir(bad)

    def test_write_folder_unchanged_stops_or_replaces(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "book" / "ed"
            a = {"vol-01.md": b"## 1\n\na\n", "links.csv": b"place\n1\n"}
            self.assertEqual(hi.write_folder(out, a, False), "written")
            self.assertEqual(hi.write_folder(out, a, False), "unchanged")
            (out / "vol-01.md").write_bytes(b"## 1\n\ncorrected\n")       # the user's correction
            with self.assertRaises(SystemExit):
                hi.write_folder(out, a, False)
            self.assertEqual((out / "vol-01.md").read_bytes(), b"## 1\n\ncorrected\n")
            (out / "chapters.csv").write_bytes(b"place\n")                 # another script's file
            self.assertEqual(hi.write_folder(out, {"vol-01.md": b"## 1\n\ncorrected\n", "links.csv": a["links.csv"]},
                                             False), "unchanged")
            b = {"vol-02.md": b"## 2\n\nb\n"}
            self.assertEqual(hi.write_folder(out, b, True), "written")
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["chapters.csv", "vol-02.md"])

    def test_editions_csv_keeps_other_rows_and_is_sorted(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "editions.csv"
            row = {f: "" for f in hi.EDITION_FIELDS}
            hi.update_editions(path, {**row, "edition_id": "b:x", "title": "one"})
            hi.update_editions(path, {**row, "edition_id": "a:y"})
            hi.update_editions(path, {**row, "edition_id": "b:x", "title": "two"})
            import csv
            rows = list(csv.DictReader(path.read_text(encoding="utf-8").splitlines()))
            self.assertEqual([(r["edition_id"], r["title"]) for r in rows], [("a:y", ""), ("b:x", "two")])


if __name__ == "__main__":
    unittest.main()
