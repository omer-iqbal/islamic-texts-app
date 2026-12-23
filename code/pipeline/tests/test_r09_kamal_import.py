"""Tests for r09_kamal_import.py: Shamela pages of Tahdhib al-Kamal cut into entries, cross-references,
headings and volume openings; the numbers found differently from the sequence (a slip, a number run
into the line before, a second run, a number used again) checked against the print; the editor's
footnotes in files of their own; and the proof that the files give the pages back. The text is made up
(letters as escapes), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r09_kamal*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r09_kamal_import as r09  # noqa: E402
from dict_text import read_csv  # noqa: E402
from hc_import import read_records  # noqa: E402

A, B, D, M, N, R, S = "\u0627", "\u0628", "\u062F", "\u0645", "\u0646", "\u0631", "\u0633"
BULLET = "\u2022"
TITLE = '<span data-type="title" id=toc-{}>'


def page(pid: int, num: int, body: str, part: int = 1, foot: str = "") -> dict:
    return {"page_id": pid, "part": str(part), "page_num": num, "body": body.replace("\n", "\r"),
            "footnotes": foot.replace("\n", "\r") or None}


def entry(n: str, name: str = B + A + N) -> str:
    """An entry's line as the book prints it: number, hyphen, symbols, colon, name."""
    return f"{n} - {D} {M}: {name} {R}{S}"


def book(numbers: list[str], per_page: int = 3, part: int = 1, first_id: int = 1, intro: bool = True) -> list[dict]:
    """Pages of entries, each with a line of text after it; an introduction with its own numbered list first."""
    lines = []
    if intro:
        lines += [TITLE.format(1) + M + N + "</span>", f"1 - {S}{R} {B}", f"2 - {A}{D} {N}", f"{M}{N} {S}{R}"]
    for n in numbers:
        lines += [entry(n), f"{R}{A}{S} {M}{N}."]
    pages, pid = [], first_id
    step = per_page * 2
    for k in range(0, len(lines), step):
        pages.append(page(pid, pid + 4, "\n".join(lines[k:k + step]), part))
        pid += 1
    return pages


def places(pages: list[dict], **checks) -> list[tuple[str, str, list[str]]]:
    with mock.patch.multiple(r09, **{k.upper(): v for k, v in checks.items()}):
        cs, _ = r09.cuts(r09.text_pages(pages)[0])
    return [(c["kind"], c["place"], c["notes"]) for c in cs]


def entries(pages: list[dict], **checks) -> list[str]:
    return [p for k, p, _ in places(pages, **checks) if k == "entry"]


NO_CHECKS = {"print_check": {}, "print_again": {}, "second_run": None}


class Slips(unittest.TestCase):
    def test_one_edit(self):
        for a, b in (("1295", "1259"), ("31", "131"), ("15060", "5060"), ("1320", "1330"), ("4233", "4223")):
            self.assertTrue(r09.one_edit(a, b), (a, b))
        for a, b in (("1259", "1259"), ("1956", "1569"), ("12", "1234"), ("3400", "4000")):
            self.assertFalse(r09.one_edit(a, b), (a, b))

    def test_near_is_same_length_only(self):
        self.assertTrue(r09.near(1295, 1259))
        self.assertFalse(r09.near(31, 131))


class Entries(unittest.TestCase):
    def test_entries_start_after_the_introduction_lists(self):
        got = places(book([str(n) for n in range(1, 8)]), **NO_CHECKS)
        self.assertEqual([p for k, p, _ in got if k == "entry"], [str(n) for n in range(1, 8)])
        self.assertEqual(got[0][:2], ("head", "head:1:5"))  # the introduction's heading opens the book

    def test_a_volume_opens_with_its_first_line(self):
        pages = book(["1", "2", "3", "4"]) + book(["5", "6", "7"], part=2, first_id=50, intro=False)
        second = next(p for p in pages if p["part"] == "2")
        second["body"] = f"{M}{N}\r" + second["body"]
        got = places(pages, **NO_CHECKS)
        self.assertIn(("vol", "vol:2", []), got)

    def test_a_slip_takes_the_number_the_sequence_needs(self):
        check = {"1:6": ("31", 13, "copy")}
        nums = [str(n) for n in range(1, 13)] + ["31"] + [str(n) for n in range(14, 18)]
        got = places(book(nums, per_page=12), print_check=check, print_again={}, second_run=None)
        e = [(p, notes) for k, p, notes in got if k == "entry"]
        self.assertEqual([p for p, _ in e], [str(n) for n in range(1, 18)])
        self.assertEqual(dict(e)["13"], ["number corrected: the copy types 31; the print has 13"])

    def test_a_slip_in_the_print_is_said_so(self):
        check = {"1:6": ("31", 13, "print")}
        nums = [str(n) for n in range(1, 13)] + ["31"] + [str(n) for n in range(14, 18)]
        got = places(book(nums, per_page=12), print_check=check, print_again={}, second_run=None)
        self.assertIn(("entry", "13", ["number corrected: the print has 31, a misprint"]), got)

    def test_a_slip_not_checked_against_the_print_stops_the_run(self):
        nums = [str(n) for n in range(1, 13)] + ["31"] + [str(n) for n in range(14, 18)]
        with self.assertRaises(SystemExit):
            places(book(nums, per_page=12), **NO_CHECKS)

    def test_a_number_inside_a_line(self):
        pages = book([str(n) for n in range(1, 10)], per_page=20)
        body = pages[0]["body"].replace(f"\r{entry('6')}", f" {entry('6')}")
        self.assertNotEqual(body, pages[0]["body"])
        pages[0]["body"] = body
        got = places(pages, **NO_CHECKS)
        self.assertIn(("entry", "6", ["inside a line"]), got)
        self.assertEqual([p for k, p, _ in got if k == "entry"], [str(n) for n in range(1, 10)])

    def test_a_space_inside_the_number(self):
        nums = [str(n) for n in range(1, 21)] + ["2 1"] + [str(n) for n in range(22, 25)]
        check = {"1:5": ("2 1", 21, "copy")}
        got = entries(book(nums, per_page=40), print_check=check, print_again={}, second_run=None)
        self.assertEqual(got, [str(n) for n in range(1, 25)])

    def test_a_second_run_and_a_number_used_again(self):
        nums = [str(n) for n in range(1, 31)] + [str(n) for n in range(12, 18)] + ["18", "18", "19"]
        pages = book(nums, per_page=100)
        got = places(pages, print_check={}, print_again={"1:5": ["18"]}, second_run=("1:5", 12, 30))
        e = [(p, notes) for k, p, notes in got if k == "entry"]
        self.assertEqual([p for p, _ in e][30:], ["12-2", "13-2", "14-2", "15-2", "16-2", "17-2", "18-2", "18-3",
                                                  "19-2"])
        self.assertEqual(dict(e)["12-2"], ["second run of 12-30 in the print"])
        self.assertEqual(dict(e)["18-3"], ["second run of 12-30 in the print"])

    def test_a_number_used_again_not_checked_stops_the_run(self):
        nums = [str(n) for n in range(1, 9)] + ["8"] + [str(n) for n in range(9, 12)]
        with self.assertRaises(SystemExit):
            places(book(nums, per_page=100), **NO_CHECKS)

    def test_cross_references_and_a_bullet_inside_a_heading(self):
        pages = book([str(n) for n in range(1, 6)], per_page=10)
        body = pages[0]["body"].replace(f"\r{entry('3')}", f"\r{BULLET} {B}{A}{N}: {M}{N}\r{entry('3')}")
        body = body.replace(f"\r{entry('5')}", f"\r5 - {TITLE.format(9)}({M}{N}) :\r{BULLET} - {S}{R}</span>.")
        pages[0]["body"] = body
        got = places(pages, **NO_CHECKS)
        self.assertIn(("ref", "ref:2:1", []), got)
        self.assertEqual([p for k, p, _ in got if k == "ref"], ["ref:2:1"])  # the bullet inside 5's heading is 5's


class Separator(unittest.TestCase):
    def test_a_line_of_bullets_starts_nothing(self):
        pages = book([str(n) for n in range(1, 6)], per_page=10)
        pages[0]["body"] = pages[0]["body"].replace(f"\r{entry('3')}", f"\r{BULLET} {BULLET} {BULLET}\r{entry('3')}")
        got = places(pages, **NO_CHECKS)
        self.assertEqual([p for k, p, _ in got if k == "ref"], [])
        self.assertTrue(r09.separator(f" {BULLET} {BULLET} {BULLET}"))
        self.assertFalse(r09.separator(f"{BULLET} {B}{A}{N}"))


class Files(unittest.TestCase):
    def pages(self) -> list[dict]:
        ps = book([str(n) for n in range(1, 9)]) + book(["9", "10", "11", "12"], part=2, first_id=50, intro=False)
        ps[1]["footnotes"] = f"(1) {M}{N} {R}{S}.\r(2) {B}{A}."
        ps[-1]["footnotes"] = f"(1) {D}{N}."
        return ps

    def build(self, out: Path) -> tuple[dict, dict]:
        with mock.patch.multiple(r09, PRINT_CHECK={}, PRINT_AGAIN={}, SECOND_RUN=None):
            return r09.build(self.pages(), out, False, Counter())

    def test_files_give_the_pages_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            files, facts = self.build(Path(tmp) / "ed")
        self.assertEqual(sorted(files), ["entries.csv", "vol-01-editor.md", "vol-01.md", "vol-02-editor.md",
                                         "vol-02.md"])
        texts = {n: c.decode("utf-8") for n, c in files.items() if n.endswith(".md")}
        self.assertEqual(r09.prove(r09.text_pages(self.pages())[0], texts), [])
        self.assertEqual(read_records(texts["vol-02-editor.md"]), [(f"editor:2:{self.pages()[-1]['page_num']}",
                                                                    f"(1) {D}{N}.")])
        self.assertEqual(facts["entries_numbered"], 12)
        self.assertEqual(facts["numbers_missing"], [])

    def test_prove_finds_a_changed_letter(self):
        pages = r09.text_pages(self.pages())[0]
        with tempfile.TemporaryDirectory() as tmp:
            files, _ = self.build(Path(tmp) / "ed")
        texts = {n: c.decode("utf-8") for n, c in files.items() if n.endswith(".md")}
        texts["vol-01.md"] = texts["vol-01.md"].replace(R + S, S + R, 1)
        self.assertIn("the records without the page markers are not the pages' text", r09.prove(pages, texts))

    def test_entries_csv_keys_and_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            files, _ = self.build(Path(tmp) / "ed")
            (Path(tmp) / "entries.csv").write_bytes(files["entries.csv"])
            rows = read_csv(Path(tmp) / "entries.csv")
        e9 = next(r for r in rows if r["place"] == "9")
        self.assertEqual(e9["key"], "tahdhib-al-kamal:al-risala-1400:9")
        self.assertEqual((e9["page"], e9["file"]), ("2:54", "vol-02.md"))

    def test_a_rerun_over_the_same_text_is_allowed_and_a_changed_record_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "ed"
            out.mkdir()
            files, _ = self.build(out)
            for n, c in files.items():
                (out / n).write_bytes(c)
            again, _ = self.build(out)  # the editor files are not records: no stop
            self.assertEqual(again["vol-01.md"], files["vol-01.md"])
            (out / "vol-01.md").write_bytes(files["vol-01.md"].replace((R + S).encode(), (S + R).encode(), 1))
            with self.assertRaises(SystemExit):
                self.build(out)


if __name__ == "__main__":
    unittest.main()
