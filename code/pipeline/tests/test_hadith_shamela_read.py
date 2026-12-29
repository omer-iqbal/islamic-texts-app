"""Tests for hadith_shamela_read.py, hadith_shamela_links.py, hadith_shamela_db.py and hadith_shamela_scans.py:
Musnad Ahmad's and Sunan al-Darimi's tagged copies read, their isnad runs, their rows and scan maps. The texts are
made up."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_shamela_db as hsd  # noqa: E402
import hadith_shamela_links as hl  # noqa: E402
import hadith_shamela_read as rd  # noqa: E402
import hadith_shamela_scans as sc  # noqa: E402
import hadith_text as ht  # noqa: E402

QAL, AN, NAFI, UMAR = "\u0642\u0627\u0644", "\u0639\u0646", "\u0646\u0627\u0641\u0639", "\u0639\u0645\u0631"
HADDATHANA = "\u062d\u062f\u062b\u0646\u0627"
ONE, TWO, THREE = "\u0661", "\u0662", "\u0663"     # Arabic-Indic digits


class Numbers(unittest.TestCase):
    def test_the_forms_of_a_printed_number(self):
        f = rd.number_refs
        self.assertEqual(f("a", "1", f"{ONE} - {QAL}"), (QAL, [("print_number", "1", "as printed")]))
        # the print's sign before the number stays in the text
        self.assertEqual(f("a", "2", f"\u2022 {TWO} - {AN}")[0], f"\u2022 {AN}")
        self.assertEqual(f("a", "3/2", f"3/ 2 - {AN}"), (AN, [("print_number", "3/2", "as printed")]))
        self.assertEqual(f("a", "3/4", f". . / 4 - {AN}"), (AN, [("print_number", "3/4", rd.DITTO.format(sub="4"))]))
        self.assertEqual(f("a", "7m", f"7 \u0645 - {AN}")[1], [("print_number", "7m", rd.WITH_MIM)])
        self.assertEqual(f("a", "8-2", f"8 - {AN}")[1], [("print_number", "8", rd.PRINTED_AGAIN)])
        self.assertEqual(f("a", "5", f"5 - 6 - {AN}")[1], [("print_number", "5", "as printed"),
                                                         ("print_number", "6", rd.PRINTED_WITH)])
        # a number the copy mistypes: the key's, corrected, and the copy's
        self.assertEqual(f("a", "12", f"13 - {AN}")[1], [("print_number", "12", rd.CORRECTED),
                                                       ("print_number_copy", "13", rd.COPY_NOTE)])
        # a footnote mark the copy types before the dash stays
        self.assertEqual(f("a", "9", f"9 (1) - {AN}")[0], f"(1) {AN}")

    def test_a_line_with_no_number_stops(self):
        with self.assertRaises(rd.ReadError):
            rd.number_refs("a", "1", QAL)


class Footnotes(unittest.TestCase):
    def test_a_page_split_into_its_footnotes(self):
        lead, notes = rd.split_footnotes(f"= {QAL}\n({ONE}) {AN}\n({TWO}) {NAFI} ({THREE}) {UMAR}")
        self.assertEqual(lead, f"= {QAL}")
        self.assertEqual([m for m, _ in notes], ["1", "2", "3"])
        self.assertEqual(notes[1][1], f"({TWO}) {NAFI}")

    def test_a_footnote_running_on_and_a_mark_typed_twice(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "vol-01-editor.md").write_bytes(
                (f'<note page="1:1">\n({ONE}) {QAL} =\n</note>\n'
                 f'<note page="1:2">\n= {AN}\n({ONE}) {NAFI}\n({ONE}) {UMAR}\n</note>\n').encode("utf-8"))
            odd: list = []
            got = rd.footnotes(Path(d), Counter(), odd)
        self.assertEqual(got[("1:1", "1")], f"({ONE}) {QAL} =\n= {AN}")
        self.assertEqual(set(got), {("1:1", "1"), ("1:2", "1?1"), ("1:2", "1?2")})
        self.assertEqual(odd, [("1:2", "1 1")])


def copy_files() -> dict[str, str]:
    """A made-up tagged copy of two volumes."""
    v1 = ['<page n="1:1"/>', "front matter", '<book n="1">', f"<span data-type='title' id=toc-1>{UMAR}</span>",
          "</book>", '<chapter n="1">', f"<span data-type='title' id=toc-2>{NAFI}</span> ({ONE})", "</chapter>",
          f"{HADDATHANA} {QAL}", '<hadith n="1">', f"{ONE} - {HADDATHANA} {UMAR} {AN} {NAFI} ({ONE})",
          '<page n="1:2"/>', ". . . . .", f"{QAL} {AN} ({ONE})", "</hadith>", "back matter"]
    v2 = ['<page n="2:5"/>', '<hadith n="2">', f"\u2022 {TWO} - {AN} {UMAR}", "</hadith>"]
    return {"vol-01.md": "\n".join(v1) + "\n", "vol-02.md": "\n".join(v2) + "\n"}


class Read(unittest.TestCase):
    def test_books_chapters_and_hadith(self):
        st: Counter = Counter()
        books, chapters, units = rd.read("musnad-ahmad", copy_files(), {}, st)
        self.assertEqual([(b.book_no, b.title) for b in books], [(1, UMAR)])
        c = chapters[0]
        self.assertEqual((c.title, c.intro, c.notes), (f"{NAFI} ({ONE})", [f"{HADDATHANA} {QAL}"], [("1:1", "1")]))
        u, v = units
        # the number out, the row of dots not shown, the hadith's page its first word's
        self.assertEqual(u.text, f"{HADDATHANA} {UMAR} {AN} {NAFI} ({ONE}) {QAL} {AN} ({ONE})")
        self.assertEqual((u.vol, u.page, u.book_no, u.chapter_no), (1, 1, 1, 1))
        self.assertEqual(u.notes, [("1:1", "1"), ("1:2", "1")])
        self.assertEqual((v.text, v.vol, v.page, v.chapter_no), (f"\u2022 {AN} {UMAR}", 2, 5, 1))
        self.assertEqual(st["rows of dots inside a hadith (not shown)"], 1)
        self.assertGreater(st["characters of front and back matter (not shown)"], 0)

    def test_a_book_title_cites_its_footnote(self):
        f = copy_files()
        f["vol-01.md"] = f["vol-01.md"].replace(f"id=toc-1>{UMAR}</span>", f"id=toc-1>{UMAR}</span> ({TWO})")
        books, _, _ = rd.read("musnad-ahmad", f, {}, Counter())
        self.assertEqual(books[0].notes, [("1:1", "2")])

    def test_tags_out_of_order_stop(self):
        f = copy_files()
        f["vol-02.md"] = f["vol-02.md"].replace("</hadith>", "</chapter>")
        with self.assertRaises(rd.ReadError):
            rd.read("musnad-ahmad", f, {}, Counter())


class Runs(unittest.TestCase):
    def test_runs_of_words(self):
        w = [("k", 1, "", "", "", "", "", "isnad", 1, 1), ("k", 2, "", "", "", "", "", "isnad", 1, 1),
             ("k", 3, "", "", "", "", "", "isnad", 1, 0), ("k", 4, "", "", "", "", "", None, 0, 0),
             ("k", 5, "", "", "", "", "", "matn", 1, 0)]
        self.assertEqual(hl.runs_of("k", w), [(1, 2, "isnad", "1", "1"), (3, 3, "isnad", "1", "0"),
                                              (5, 5, "matn", "1", "0")])


class Rows(unittest.TestCase):
    def test_the_rows_from_the_files(self):
        h01 = common.load_script("h01_hadith_import.py")
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "data" / "text" / "hadith"
            d = hc.print_dir("musnad-ahmad", root)
            d.mkdir(parents=True)
            for name, text in copy_files().items():
                (d / name).write_bytes(text.encode("utf-8"))
            (d / "toc.csv").write_text("id,parent,page,title\n1,,1:1,\n2,1,1:1,\n", encoding="utf-8")
            (d / "vol-01-editor.md").write_bytes(f'<note page="1:1">\n({ONE}) {QAL}\n</note>\n'.encode("utf-8"))
            files = {"books.csv": [(1, "", UMAR, "", "")], "chapters.csv": [(1, 1)],
                     "hadith.csv": [("musnad-ahmad:1", 1, 1), ("musnad-ahmad:2", 1, 0)],
                     "refs.csv": [("musnad-ahmad:1", "sanadset", "7", "")],
                     "isnad.csv": [("musnad-ahmad:1", 1, 2, "isnad", 1, 1), ("musnad-ahmad:1", 3, 6, "matn", 1, 0)]}
            for name, r in files.items():
                (d / name).write_text(ht.csv_text(ht.LINKS[name], r), encoding="utf-8")
            st: dict = {}
            missing: list = []
            out = hsd.rows(h01, root, st, missing)
            self.assertEqual(out["hadith_collection"][0][0], "musnad-ahmad")
            self.assertEqual([r[0] for r in out["hadith"]], ["musnad-ahmad:1", "musnad-ahmad:2"])
            self.assertEqual(out["hadith"][0][9], 6)                     # words
            self.assertEqual(out[hsd.TABLE], [("musnad-ahmad:1", 1, "1:1", "1", f"({ONE}) {QAL}")])
            self.assertEqual(missing, [("musnad-ahmad:1", "1:2", "1")])  # page 1:2 has no footnotes
            # the chapter's heading cites the footnote of its page too
            self.assertEqual(out[hsd.HEADING_TABLE], [("musnad-ahmad", "chapter", 1, 1, "1:1", "1", f"({ONE}) {QAL}")])
            # the report lists it, with the counts, and no text
            rep = Path(t) / "report.md"
            hsd.report(st, missing, [("1:9", "1 1 3")], rep)
            got = rep.read_text(encoding="utf-8")
            self.assertIn("- musnad-ahmad:1 1:2 (1)", got)
            self.assertIn("- 1:9: 1 1 3", got)
            self.assertIn("editor's notes of hadith: 1", got)
            self.assertNotIn(QAL, got)
            refs = {(r[0], r[1]): r[2] for r in out["hadith_ref"]}
            self.assertEqual(refs[("musnad-ahmad:1", "sanadset")], "7")
            self.assertEqual(refs[("musnad-ahmad:2", "print_vol_page")], "2:5")
            self.assertEqual([r[7] for r in out["hadith_word"][:3]], ["isnad", "isnad", "matn"])
            self.assertEqual(len(out["hadith_narrator"]), 1)
            # a file that does not list the copy's hadith stops
            (d / "hadith.csv").write_text(ht.csv_text(ht.LINKS["hadith.csv"], [("musnad-ahmad:1", 1, 1)]),
                                          encoding="utf-8")
            with self.assertRaises(hsd.DataError):
                hsd.rows(h01, root)


class Scans(unittest.TestCase):
    def test_a_label_read_without_its_first_digit_agrees(self):
        self.assertTrue(sc.label_agrees(251, 251))
        self.assertTrue(sc.label_agrees(251, 51))      # leaf 250 of a volume, its page read as 51
        self.assertFalse(sc.label_agrees(251, 1))      # one digit: too likely by chance
        self.assertFalse(sc.label_agrees(51, 1))
        self.assertFalse(sc.label_agrees(251, 201))

    def test_a_volume_gets_a_row_on_its_page_labels(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "hadith"
            d = hc.print_dir("musnad-ahmad", root)
            d.mkdir(parents=True)
            (d / "vol-01.md").write_text("".join(f'<page n="1:{p}"/>\n' for p in range(1, 61)), encoding="utf-8")
            (d / "vol-02.md").write_text('<page n="2:1"/>\n', encoding="utf-8")
            raw = Path(t) / "raw"
            (raw / "musnadahmed").mkdir(parents=True)
            labels = [{"leafNum": n, "pageNumber": str(n + 1) if n < 50 else "3"} for n in range(61)]
            (raw / "musnadahmed" / "ahmd_01_page_numbers.json").write_text(json.dumps({"pages": labels}),
                                                                         encoding="utf-8")
            rows, missing = sc.ahmad_rows(root, raw)
        self.assertEqual(rows, [[1, 1, 60, "musnadahmed", "ahmd_01", -1, 1, 50, 60, 50, "page_data", *sc.CHOSEN]])
        self.assertEqual(missing, [2])


if __name__ == "__main__":
    unittest.main()
