"""Tests for r08_kashif_pages.py: vol. 2's title pages from Shamela put before vol. 2's first record, with
the marker that opens vol. 2 moved after them; and the comparison of the two copies' page numbers.
The text is made up (letters as escapes), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r08_kashif_pages*"
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r05_kashif_import as r05  # noqa: E402
import r06_kashif_study as r06  # noqa: E402
import r08_kashif_pages as r08  # noqa: E402
from dict_text import read_csv  # noqa: E402
from hc_import import read_records  # noqa: E402

A, B, D, M, N, R, S = "\u0627", "\u0628", "\u062F", "\u0645", "\u0646", "\u0631", "\u0633"


def page(pid: int, num: int, body: str, part: int = 1) -> dict:
    return {"page_id": pid, "page_num": num, "part": str(part), "body": body}


TITLE = [page(20, 1, f"{A}{B}\r{D}", 2), page(21, 3, f"{M}{N}", 2), page(22, 4, f"{R}\r{S}", 2)]
STUDY = [page(10, 1, f"{A}{B}{D}")]
# JK's typing: vol. 1 pp. 187, 189; vol. 2 pp. 5, 6 (the marker at the end of a page names that page)
RAW = ("#META#Header#End#\n\n"
       f"# {A} {B}\n~~{D} PageV01P187\n# 1 {N} {A} PageV01P189\n# 2 {B} {M} PageV02P005\n# 3 {R} PageV02P006\n")


class Title(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "book" / "ed"
        files, facts = r05.build(RAW, self.folder, False, Counter())
        files["edition.json"] = r05.json_bytes(r05.edition_doc(facts, {"repo": "r", "commit": "c", "path": "p",
                                                                     "sha256": "s"}))
        r05.write_files(self.folder, files, False, r05.OWN_FILES)
        r06.run(False, self.folder, STUDY, {"path": "x", "sha256": "y"})
        self.files = r08.read_folder(self.folder)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_title_pages_open_vol_2_and_the_marker_moves_after_them(self):
        new = r08.with_title(self.files, TITLE)
        self.assertEqual(new["vol-02.md"][0], ("front:2:1", f'<page n="2:1"/>{A}{B}\n{D}<page n="2:3"/>{M}{N}'
                                                            f'<page n="2:4"/>{R}\n{S}<page n="2:5"/>'))
        self.assertEqual(new["vol-02.md"][1:], self.files["vol-02.md"])
        old_last, new_last = self.files["vol-01.md"][-1][1], new["vol-01.md"][-1][1]
        self.assertTrue(old_last.endswith('<page n="2:5"/>\n'))
        self.assertEqual(new_last, old_last.replace('<page n="2:5"/>', ""))
        self.assertEqual(r08.prove(self.files, new, TITLE), [])

    def test_the_records_pages_stay_and_the_title_record_has_its_own(self):
        new = r08.with_title(self.files, TITLE)
        old = dict(zip([p for p, _ in r08.in_order(self.files)], r08.record_pages(r08.in_order(self.files))))
        got = dict(zip([p for p, _ in r08.in_order(new)], r08.record_pages(r08.in_order(new))))
        self.assertEqual(got.pop("front:2:1"), ("2:1", "2:4"))
        self.assertEqual(got, old)

    def test_a_changed_letter_or_a_misplaced_marker_is_caught(self):
        new = r08.with_title(self.files, TITLE)
        bad = dict(new)
        bad["vol-02.md"] = [(p, t.replace(R, S)) for p, t in new["vol-02.md"]]
        self.assertIn("the text without markers", " ".join(r08.prove(self.files, bad, TITLE)))
        bad["vol-02.md"] = [new["vol-02.md"][0]] + [(p, t.replace('<page n="2:6"/>', "")) for p, t in new["vol-02.md"][1:]]
        self.assertIn("the markers", " ".join(r08.prove(self.files, bad, TITLE)))

    def test_other_title_pages_or_no_marker_at_vol_1s_end_stop_it(self):
        with self.assertRaises(ValueError):
            r08.with_title(self.files, TITLE[:2])
        files = dict(self.files)
        files["vol-01.md"] = self.files["vol-01.md"][:-1]
        with self.assertRaises(ValueError):
            r08.with_title(files, TITLE)

    def test_run_writes_says_the_copies_then_changes_nothing(self):
        pages = STUDY + TITLE
        r = r08.run(False, self.folder, pages, {"path": "x", "sha256": "y"})
        self.assertEqual((r["written"], r["errors"]), ("written", []))
        rows = read_csv(self.folder / "entries.csv")
        title = [x for x in rows if x["place"] == "front:2:1"]
        self.assertEqual([(x["kind"], x["page"], x["last_page"], x["file"]) for x in title],
                         [("front", "2:1", "2:4", "vol-02.md")])
        self.assertEqual([int(x["seq"]) for x in rows], list(range(1, len(rows) + 1)))
        copies = {x["page"]: x["copy"] for x in read_csv(self.folder / "pages.csv")}
        self.assertEqual([copies[p] for p in ("2:1", "2:3", "2:4", "2:5", "2:6")],
                         [r06.COPY] * 3 + [r06.BASE_COPY] * 2)
        doc = json.loads((self.folder / "edition.json").read_text(encoding="utf-8"))
        self.assertEqual([a.get("what") for a in doc["added"]][-1], r08.WHAT)
        before = {f.name: f.read_bytes() for f in self.folder.iterdir()}
        r = r08.run(False, self.folder, pages, {"path": "x", "sha256": "y"})
        self.assertEqual((r["written"], r["errors"]), ("unchanged: added already", []))
        self.assertEqual({f.name: f.read_bytes() for f in self.folder.iterdir()}, before)
        self.assertEqual(read_records((self.folder / "vol-02.md").read_text(encoding="utf-8"))[0][0], "front:2:1")


class Renumber(unittest.TestCase):
    GROUPS = {"1:189": ("1:189", "1:190")}       # JK's 1:189 is the print's 1:190, after a page of notes

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "book" / "ed"
        files, facts = r05.build(RAW, self.folder, False, Counter())
        files["edition.json"] = r05.json_bytes(r05.edition_doc(facts, {"repo": "r", "commit": "c", "path": "p",
                                                                     "sha256": "s"}))
        r05.write_files(self.folder, files, False, r05.OWN_FILES)
        r06.run(False, self.folder, STUDY, {"path": "x", "sha256": "y"})
        self.files = r08.read_folder(self.folder)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_marker_becomes_the_notes_page_and_the_prints_page(self):
        new = r08.renumbered(self.files, self.GROUPS)
        text = "".join(t for _, t in r08.in_order(new))
        self.assertIn('<page n="1:189"/><page n="1:190"/>', text)
        self.assertEqual(r08.prove_renumber(self.files, new, self.GROUPS), [])
        got = dict(zip([p for p, _ in r08.in_order(new)], r08.record_pages(r08.in_order(new))))
        self.assertEqual(got["1"], ("1:190", "1:190"))

    def test_a_marker_missing_or_twice_or_a_changed_letter_stops_it(self):
        with self.assertRaises(ValueError):
            r08.renumbered(self.files, {"1:188": ("1:188", "1:189")})
        new = r08.renumbered(self.files, self.GROUPS)
        bad = {k: [(p, t.replace(N, R)) for p, t in v] for k, v in new.items()}
        self.assertIn("text without markers", " ".join(r08.prove_renumber(self.files, bad, self.GROUPS)))
        self.assertIn("not JK's number", " ".join(r08.prove_renumber(self.files, new, {"1:189": ("1:189", "1:191")})))

    def test_run_writes_no_copy_for_the_notes_page_then_changes_nothing(self):
        r = r08.run_renumber(False, self.folder, self.GROUPS)
        self.assertEqual((r["written"], r["errors"], r["notes_only"]), ("written", [], ["1:189"]))
        self.assertEqual([c["place"] for c in r["records_with_other_pages"]], ["1"])
        rows = {x["place"]: x for x in read_csv(self.folder / "entries.csv")}
        self.assertEqual((rows["1"]["page"], rows["1"]["last_page"]), ("1:190", "1:190"))
        copies = {x["page"]: x["copy"] for x in read_csv(self.folder / "pages.csv")}
        self.assertEqual((copies["1:189"], copies["1:190"]), ("", r06.BASE_COPY))
        doc = json.loads((self.folder / "edition.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["print_pages"]["notes_only"], ["1:189"])
        before = {f.name: f.read_bytes() for f in self.folder.iterdir()}
        r = r08.run_renumber(False, self.folder, self.GROUPS)
        self.assertEqual((r["written"], r["errors"]), ("unchanged: renumbered already", []))
        self.assertEqual({f.name: f.read_bytes() for f in self.folder.iterdir()}, before)


class Compare(unittest.TestCase):
    WORDS = [A + B + D, M + N + R, S + A + M, B + R + D, N + S + B, D + M + A, R + A + N, S + D + R]

    def text(self, k: int) -> str:
        return " ".join(self.WORDS[(k + i) % 8] + self.WORDS[(3 * k + i) % 8] for i in range(8))

    def test_pages_numbered_differently_without_text_or_missing(self):
        # JK: 1:2 holds page text 0, 1:3 text 1, 1:5 text 2; Shamela: 2, 3 (blank), 4, 5
        joined = f'<page n="1:2"/>{self.text(0)}\n<page n="1:3"/>{self.text(1)}\n<page n="1:5"/>{self.text(2)}\n'
        pages = [page(1, 2, self.text(0)), page(2, 3, ".."), page(3, 4, self.text(1)), page(4, 5, self.text(2))]
        c = r08.compare(joined, pages, {1: 2})
        self.assertEqual(c["agree"], 2)
        self.assertEqual(c["differ"], [{"page": "1:4", "jk_page": "1:3", "jk_marker_offset": 0}])
        self.assertEqual(c["shamela_pages_without_text"], [{"page": "1:3", "letters": 0}])
        self.assertEqual(c["jk_pages_not_in_shamela"], [])
        c = r08.compare(joined, [pages[0], pages[3]], {1: 2})
        self.assertEqual(c["jk_pages_not_in_shamela"], ["1:3"])
        # renumbered: a notes-only page 1:3 before 1:4 in one place; the page with text is compared
        fixed = joined.replace('<page n="1:3"/>', '<page n="1:3"/><page n="1:4"/>')
        c = r08.compare(fixed, pages, {1: 2})
        self.assertEqual((c["agree"], c["differ"], c["jk_pages_not_in_shamela"]), (3, [], []))


if __name__ == "__main__":
    unittest.main()
