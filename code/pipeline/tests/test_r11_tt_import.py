"""Tests for r11_tt_import.py: Shamela pages of Tahdhib al-Tahdhib cut where the copy's heading tags open
(entries, unnumbered entries, headings, volume openings), the numbers found differently from the sequence
checked against pinned readings of the print, the print's footnotes in files of their own, and the proof
that the files give the pages back. The text is made up (letters as escapes), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r11_tt*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r11_tt_import as r11  # noqa: E402
from dict_text import read_csv  # noqa: E402
from hc_import import read_records  # noqa: E402

A, B, D, M, N, R, S = "\u0627", "\u0628", "\u062F", "\u0645", "\u0646", "\u0631", "\u0633"
NOT = "\u00ac"
FOUR = "\u0664"
TITLE = "<span data-type='title' id=toc-{}>"
NO_PINS = {"check": {}, "again": {}, "second_run": None, "skips": {}, "added": {}, "untagged": {}, "inside": {},
           "unnumbered_untagged": {}, "margin": {}, "high": {}}


def ar(n: int) -> str:
    return str(n).translate(r11.TO_ARABIC)


def head(n: int | None, name: str = B + A + N, k: int = 1, symbols: str = D + " " + M) -> str:
    """An entry's heading line as the copy types it: the tag, "(n)", "(symbols-name)", the name going on."""
    num = f"({ar(n)}) " if n is not None else ""
    return f"{TITLE.format(k)}{num}({symbols}-{name}) {R}{S}</span>"


def chapter(k: int = 1) -> str:
    return f"{TITLE.format(k)}({M}{N} {A}{S}{M}{R})</span>"


def page(pid: int, num: int, body: str, part: int = 1, foot: str = "") -> dict:
    return {"page_id": pid, "part": str(part), "page_num": num, "body": body.replace("\n", "\r"),
            "footnotes": foot.replace("\n", "\r") or None}


def book(numbers: list, part: int = 1, first_id: int = 1, per_page: int = 2, opening: bool = True) -> list[dict]:
    """Pages of entries (None: an entry the print does not number), each with a line of text after it."""
    lines = [f"{M}{N} {S}{R}"] if opening else []
    for n in numbers:
        lines += [head(n), f"{R}{A}{S} {M}{N}."]
    pages, pid = [], first_id
    for k in range(0, len(lines), per_page * 2):
        pages.append(page(pid, pid, "\n".join(lines[k:k + per_page * 2]), part))
        pid += 1
    return pages


def places(pages: list[dict], **pins) -> list[tuple[str, str, list[str]]]:
    cs, _ = r11.cuts(r11.text_pages(pages)[0], {**NO_PINS, **pins})
    return [(c["kind"], c["place"], c["notes"]) for c in cs]


def entries(pages: list[dict], **pins) -> list[str]:
    return [p for k, p, _ in places(pages, **pins) if k in ("entry", "unnumbered")]


class Headings(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(r11.heading_kind(f"({ar(12)}) ({D}-{B})", 11), ("entry", 12))
        self.assertEqual(r11.heading_kind(f"({ar(12)} - {B}", 11), ("entry", 12))
        self.assertEqual(r11.heading_kind(f"({ar(12)} ({D}-{B})", 11), ("entry", 12))
        # "(4 - " is the book symbol of the four Sunan, not a number, unless 4 is the next number
        self.assertEqual(r11.heading_kind(f"({FOUR} - {B} {N})", 343), ("unnumbered", None))
        self.assertEqual(r11.heading_kind(f"({FOUR} - {B} {N})", 3), ("entry", 4))
        self.assertEqual(r11.heading_kind(f"({M}{N} {A}{S}{M}{R})", 5), ("head", None))

    def test_a_tag_after_a_footnote_mark_cuts_at_the_line_start(self):
        line = f"({NOT}{TITLE.format(1)}{ar(1)}) ({ar(188)}) ({D}-{B})</span>"
        self.assertEqual(r11.tag_cuts(line), [(0, f"({ar(188)}) ({D}-{B})")])

    def test_a_tag_inside_a_line_and_two_tags_on_a_line(self):
        line = f"{R}{A}{S} {head(7)}"
        self.assertEqual([at for at, _ in r11.tag_cuts(line)], [len(f"{R}{A}{S} ")])
        two = chapter(1) + head(8, k=2)
        cuts = r11.tag_cuts(two)
        self.assertEqual([at for at, _ in cuts], [0, len(chapter(1))])
        self.assertTrue(cuts[1][1].startswith(f"({ar(8)})"))


class Entries(unittest.TestCase):
    def test_places_go_from_the_volume_to_the_entry(self):
        pages = book([1, 2, 3]) + book([1, 2], part=2, first_id=10)
        got = places(pages)
        self.assertEqual([p for _, p, _ in got], ["v1:front", "v1:1", "v1:2", "v1:3", "v2:front", "v2:1", "v2:2"])

    def test_a_volume_opening_with_a_heading_has_no_front(self):
        pages = book([1, 2], opening=False)
        self.assertEqual(places(pages)[0][1], "v1:1")

    def test_an_unnumbered_entry_is_after_the_one_before(self):
        pages = book([1, 2, None, 3, None, None])
        got = places(pages)
        self.assertEqual([p for k, p, _ in got if k != "front"], ["v1:1", "v1:2", "v1:2:after", "v1:3", "v1:3:after",
                                                                   "v1:3:after-2"])
        self.assertIn("the print gives no number", got[3][2])

    def test_a_heading_is_its_page_and_head(self):
        pages = [page(1, 5, "\n".join([head(1), chapter(2), chapter(3), head(2, k=4)]))]
        self.assertEqual([p for _, p, _ in places(pages)], ["v1:1", "v1:p5:head", "v1:p5:head-2", "v1:2"])

    def test_a_number_corrected_against_the_print(self):
        pages = book([1, 2, 30, 4, 5])  # 30 stands on the page with id 2: "1:2"
        with self.assertRaises(SystemExit):
            entries(pages)
        got = places(pages, check={"1:2": [(30, 3, "copy")]})
        self.assertEqual([p for k, p, _ in got if k == "entry"], ["v1:1", "v1:2", "v1:3", "v1:4", "v1:5"])
        self.assertIn("number corrected: the copy types 30; the print has 3", got[3][2])
        got = places(pages, check={"1:2": [(30, 3, "print")]})
        self.assertIn("number corrected: the print has 30, a misprint", got[3][2])

    def test_a_number_used_again_and_a_second_run(self):
        pages = book([1, 2, 2, 3, 4, 5, 3, 4, 5, 6])
        with self.assertRaises(SystemExit):
            entries(pages)
        got = entries(pages, again={"1:2": [2]}, second_run=("1:4", 3, 5))
        self.assertEqual(got, ["v1:1", "v1:2", "v1:2-2", "v1:3", "v1:4", "v1:5", "v1:3-2", "v1:4-2", "v1:5-2", "v1:6"])

    def test_a_skip_is_kept_only_where_pinned(self):
        pages = book([1, 2, 4, 5])
        with self.assertRaises(SystemExit):
            entries(pages)
        self.assertEqual(entries(pages, skips={"1:2": "3"}), ["v1:1", "v1:2", "v1:4", "v1:5"])

    def test_a_pin_the_copy_does_not_show_stops_the_run(self):
        with self.assertRaises(SystemExit):
            entries(book([1, 2, 3]), again={"1:2": [2]})

    def test_a_number_added_where_the_sequence_needs_one(self):
        pages = book([1, 2, None, 4])
        got = places(pages, added={"1:2": (3, "none")})
        self.assertEqual([p for k, p, _ in got if k == "entry"], ["v1:1", "v1:2", "v1:3", "v1:4"])
        self.assertIn("number added: the print and the copy give this entry none", got[3][2])

    def test_entries_without_a_tag_where_pinned(self):
        body = "\n".join([head(1), f"({ar(2)}) {B}{A}{N}", f"{R}{S} ({ar(3)}) {B}{N}", head(4, k=2)])
        pages = [page(1, 9, body)]
        with self.assertRaises(SystemExit):
            entries(pages)
        got = places(pages, untagged={"1:9": 2}, inside={"1:9": 3})
        self.assertEqual([p for _, p, _ in got], ["v1:1", "v1:2", "v1:3", "v1:4"])
        self.assertIn("inside a line", got[2][2])

    def test_a_number_beside_an_entrys_last_line_starts_no_entry(self):
        # the copy types the margin's number before the words that end entry 1: they stay in entry 1
        note = "number 2 printed beside the last line: no entry has it"
        for middle in (f"{R}{A}{S}.\n({ar(2)}) {B}{A}{N}.", f"{R}{S} ({ar(2)}) {B}{N}.", f"{R}{A}{S}."):
            pages = [page(1, 9, "\n".join([head(1), middle, head(3, k=2)]))]
            got = places(pages, skips={"1:9": "2"}, margin={"v1:1": 2})
            self.assertEqual([(p, n) for _, p, n in got], [("v1:1", [note]), ("v1:3", [])])
        with self.assertRaises(SystemExit):   # not the number after the entry's own
            places(pages, skips={"1:9": "2"}, margin={"v1:1": 4})
        with self.assertRaises(SystemExit):   # an entry has the number
            places(book([1, 2]), margin={"v1:1": 2})
        with self.assertRaises(SystemExit):   # no such entry
            places(pages, skips={"1:9": "2"}, margin={"v1:7": 8})

    def test_numbers_the_print_sets_a_line_high(self):
        # the copy gives 2 to the last line of 1, 3 to the entry 2 is for, and no number or tag to 3
        body = "\n".join([head(1), f"({ar(2)}) {R}{A}{S}.", head(3, k=2), f"{R}{S}.", f"({D} {M}-{B}{A}{N}) {R}{S}.",
                          head(4, k=3)])
        pages = [page(1, 9, body)]
        with self.assertRaises(SystemExit):
            entries(pages)
        pins = {"check": {"1:9": [(3, 2, "high")]}, "added": {"1:9": (3, "high")}, "unnumbered_untagged": {"1:9": 1}}
        got = places(pages, **pins, high={"v1:1": 2})
        self.assertEqual([(k, p) for k, p, _ in got], [("entry", f"v1:{n}") for n in (1, 2, 3, 4)])
        self.assertEqual([n for _, _, n in got], [
            ["number 2 typed in the last line: it is the next entry's"],
            ["number corrected: the print sets 2 a line high; the copy gives this entry 3"],
            ["number corrected: the print sets 3 a line high; the copy gives this entry none"], []])
        with self.assertRaises(SystemExit):   # not the next entry's number
            places(pages, **pins, high={"v1:1": 3})

    def test_an_unnumbered_entry_without_a_tag_where_pinned(self):
        # the copy runs an entry the print does not number into the entry before, as a plain line
        body = "\n".join([head(1), f"{R}{A}{S}.", f"({D} {M}-{B}{A}{N}) {R}{S}.", head(2, k=2)])
        pages = [page(1, 9, body)]
        self.assertEqual(entries(pages), ["v1:1", "v1:2"])
        got = places(pages, unnumbered_untagged={"1:9": 1})
        self.assertEqual([p for _, p, _ in got], ["v1:1", "v1:1:after", "v1:2"])
        self.assertEqual(got[1][0], "unnumbered")
        self.assertIn("the print gives no number", got[1][2])
        with self.assertRaises(SystemExit):
            places(pages, unnumbered_untagged={"1:9": 2})
        with self.assertRaises(SystemExit):
            places(book([1, 2]), unnumbered_untagged={"1:1": 1})


class Files(unittest.TestCase):
    def pages(self) -> list[dict]:
        ps = book([1, 2, None, 3, 4])
        ps[1]["footnotes"] = f"({ar(1)}) {M}{N}"
        return ps + book([1, 2], part=2, first_id=10)

    def build(self, out: Path) -> tuple[dict, dict]:
        return r11.build(self.pages(), out, False, Counter(), {**NO_PINS})

    def test_files_give_the_pages_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            files, facts = self.build(Path(tmp) / "ed")
            self.assertEqual(sorted(files), ["entries.csv", "vol-01-editor.md", "vol-01.md", "vol-02.md"])
            self.assertEqual(read_records(files["vol-01-editor.md"].decode("utf-8")),
                             [("v1:p2:editor", f"({ar(1)}) {M}{N}")])
            self.assertEqual(facts["records"], {"entry": 6, "front": 2, "unnumbered": 1})
            self.assertEqual(facts["entries_by_volume"], {"1": 4, "2": 2})

    def test_prove_finds_a_changed_letter(self):
        pages = r11.text_pages(self.pages())[0]
        with tempfile.TemporaryDirectory() as tmp:
            files, _ = self.build(Path(tmp) / "ed")
        contents = {n: b.decode("utf-8") for n, b in files.items() if n.endswith(".md")}
        self.assertEqual(r11.prove(pages, contents), [])
        contents["vol-01.md"] = contents["vol-01.md"].replace(R + A + S, R + B + S, 1)
        self.assertIn("the records without the page markers are not the pages' text", r11.prove(pages, contents))

    def test_entries_csv_keys_and_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            files, _ = self.build(Path(tmp) / "ed")
            (Path(tmp) / "entries.csv").write_bytes(files["entries.csv"])
            rows = read_csv(Path(tmp) / "entries.csv")
        self.assertEqual(rows[0]["key"], "tahdhib-al-tahdhib:hyderabad-1325:v1:front")
        self.assertEqual([r["key"].split(":", 2)[2] for r in rows if r["kind"] != "front"],
                         ["v1:1", "v1:2", "v1:2:after", "v1:3", "v1:4", "v2:1", "v2:2"])
        self.assertEqual([r["page"] for r in rows][:4], ["1:1", "1:1", "1:1", "1:2"])  # front, 1, 2 on p. 1


if __name__ == "__main__":
    unittest.main()
