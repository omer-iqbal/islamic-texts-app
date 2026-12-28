"""Tests for hadith_db.py: the hadith tables copied from data/text alone, and what h01 writes there.

h01 runs on the sample data (data/samples) into a temporary folder, writes its text and
decisions there, and builds the tables from them; h01 itself stops if the copy differs from what
it decided. These tests then break the files one way at a time.
"""

from __future__ import annotations

import re
import shutil
import sqlite3
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_copy_tags as tg  # noqa: E402
import hadith_db as hdb  # noqa: E402
import hadith_text as ht  # noqa: E402

h01 = common.load_script("h01_hadith_import.py")


def shamela_copy(t: Path, coll: str) -> None:
    """A made-up Shamela copy in t: the sample's tagged OpenITI copy, its markup out, a fatha after each ba, one
    hadith's words left out; the isnad runs carried to it as hadith_copy_tags does."""
    body = ht.read(ht.print_path(coll, t)).split("#META#Header#End#", 1)[1]
    lines, blank = ['<page n="1:1"/>'], None
    for x in body.split("\n"):
        if not ht.TAG_LINE.fullmatch(x):
            x = re.sub(r"PageV\d+P\d+|\bms\d+\b|@QB@|@QE@", " ", x)
            x = re.sub(r"^#+\s*\|*\s*|^~~", "", x).replace("\u0628", "\u0628\u064e")
            if blank and not x.startswith("<"):
                x = ""
        elif x.startswith("<hadith n=") and blank is None and len(lines) > 30:
            blank = x
        elif x == "</hadith>":
            blank = blank and False
        lines.append(x)
    d = hc.print_dir(coll, t)
    d.mkdir(parents=True, exist_ok=True)
    (d / "vol-01.md").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    tg.carry_isnad(coll, h01, t)


class FromText(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        code = h01.run(common.SAMPLES_DIR, cls.out / "c.sqlite", review_csv=cls.out / "review.csv",
                       report=cls.out / "r.md")
        assert code == 0
        cls.text = cls.out / "hadith-text"
        cls.colls = [c for c in ht.PRINTS if ht.print_path(c, cls.text).exists()]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def copy(self) -> Path:
        d = Path(tempfile.mkdtemp(dir=self.out))
        shutil.copytree(self.text, d / "t")
        return d / "t"

    def test_the_tables_come_from_the_files_alone(self):
        self.assertTrue(self.colls)
        con = sqlite3.connect(self.out / "c.sqlite")
        try:
            want = {t: con.execute(f"SELECT * FROM {t}").fetchall() for t in hdb.TABLES}
        finally:
            con.close()
        got = hdb.rows(h01, self.text)
        for t in hdb.TABLES:   # (a table with a primary key reads back in its key's order)
            self.assertTrue(sorted(got[t], key=repr) == sorted(want[t], key=repr), t)

    def test_a_shamela_copy_is_the_shown_text(self):
        t = self.copy()
        coll = self.colls[0]
        shamela_copy(t, coll)
        got = hdb.rows(h01, t)
        old = hdb.rows(h01, self.text)
        keys = lambda r: sorted(x[0] for x in r["hadith"] if x[1] == coll)
        self.assertEqual(keys(got), keys(old))
        words = [w for w in got["hadith_word"] if w[0].startswith(coll + ":")]
        self.assertEqual({w[6] for w in words}, {"shamela4", "openiti"})
        missing = {w[0] for w in words if w[6] == "openiti"}
        self.assertEqual(len(missing), 1)
        self.assertTrue(any("\u0628\u064e" in w[2] for w in words if w[6] == "shamela4"))
        self.assertTrue(all(w[2] == w[3] for w in words))       # the copy's word is what is shown
        coll_row = next(r for r in got["hadith_collection"] if r[0] == coll)
        self.assertTrue(coll_row[-1].endswith("/shamela4"))

    def test_split_hadith_numbers_printed_together_and_notes(self):
        # Bukhari's copy as above, with: a hadith split off from the first (split="..", issue 99), the last
        # printed with the next number too ("L - L+1 - "), the second printed with the third, whose words
        # are gone (no words of its own), and margins.csv naming a chapter (issue 98)
        t = self.copy()
        coll = "bukhari"
        body = ht.read(ht.print_path(coll, t)).split("#META#Header#End#", 1)[1]
        lines = ['<page n="1:1"/>']
        for x in body.split("\n"):
            if not ht.TAG_LINE.fullmatch(x):
                x = re.sub(r"PageV\d+P\d+|\bms\d+\b|@QB@|@QE@", " ", x)
                x = re.sub(r"^#+\s*\|*\s*|^~~", "", x)
            lines.append(x)
        opens = [i for i, x in enumerate(lines) if x.startswith("<hadith n=")]
        n = [re.match(r'<hadith n="(\d+)"', lines[i]).group(1) for i in opens]
        first_end = lines.index("</hadith>", opens[0])
        lines[first_end:first_end] = ["</hadith>", f'<hadith n="9001" split="{n[0]}">',
                                      "9001 - \u0628\u062a\u062b \u062c\u062d\u062e"]
        opens = [i for i, x in enumerate(lines) if x.startswith("<hadith n=")]
        lines[opens[2] + 1] = lines[opens[2] + 1].replace(f"{n[1]} - ", f"{n[1]} - {n[2]} - ", 1)
        third_end = lines.index("</hadith>", opens[3])
        lines[opens[3] + 1:third_end] = []
        last = max(i for i, x in enumerate(lines) if x.startswith(f'<hadith n="{n[-1]}"'))
        lines[last + 1] = lines[last + 1].replace(f"{n[-1]} - ", f"{n[-1]} - {int(n[-1]) + 1} - ", 1)
        d = hc.print_dir(coll, t)
        d.mkdir(parents=True)
        (d / "vol-01.md").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
        tg.carry_isnad(coll, h01, t)
        titles = {c.chapter_no: c.title for c in h01.parse_print(coll, ht.print_path(coll, t), Counter())[1]}
        chapter = next(c for c, x in titles.items() if x)
        (ht.links_dir(coll, t) / hdb.MARGINS).write_text(f"chapter,scan_leaf,vs_openiti,note\n{chapter},1,same,\n",
                                                         encoding="utf-8")
        got = hdb.rows(h01, t)
        row = {r[0]: r for r in got["hadith"]}
        first = row[f"{coll}:{n[0]}"]
        self.assertEqual(row[f"{coll}:9001"][3:5], first[3:5])           # its chapter's book and chapter
        runs = any(w[0] == f"{coll}:9001" and w[7] is not None for w in got["hadith_word"])
        self.assertEqual(row[f"{coll}:9001"][-1], first[-1] if runs else 0)   # its source's split, if it has runs
        refs = {(r[0], r[1], r[2], r[3]) for r in got["hadith_ref"]}
        self.assertIn((f"{coll}:{n[1]}", "print_number", n[2], hdb.PRINTED_WITH), refs)
        self.assertIn((f"{coll}:{n[-1]}", "print_number", str(int(n[-1]) + 1), hdb.PRINTED_WITH), refs)
        self.assertEqual(row[f"{coll}:{n[2]}"][8], "")                    # no words of its own, not the OpenITI's
        self.assertIn(f"{coll}:{n[2]}", {r[0] for r in got["hadith_ref"] if r[1] == "printed_with"})
        margins = {r[1]: r[8] for r in got["hadith_chapter"] if r[0] == coll}
        self.assertEqual(margins[chapter], titles[chapter])
        self.assertEqual(sum(1 for v in margins.values() if v), 1)

    def test_a_vowel_for_a_word_the_print_lacks_stops(self):
        t = self.copy()
        p = ht.links_dir(self.colls[0], t) / "vowels.csv"
        rows = ht.read_csv(p, ht.LINKS["vowels.csv"])
        rows.append(dict(rows[0], pos="9999"))
        p.write_text(ht.csv_text(ht.LINKS["vowels.csv"], [list(r.values()) for r in rows]), encoding="utf-8")
        with self.assertRaises(hdb.DataError):
            hdb.rows(h01, t)

    def test_a_hadith_missing_from_hadith_csv_stops(self):
        t = self.copy()
        p = ht.links_dir(self.colls[0], t) / "hadith.csv"
        lines = p.read_text(encoding="utf-8").split("\n")
        p.write_text("\n".join(lines[:1] + lines[2:]), encoding="utf-8")
        with self.assertRaises(hdb.DataError):
            hdb.rows(h01, t)

    def test_placement_of_english_the_file_lacks_stops(self):
        t = self.copy()
        coll = self.colls[0]
        p = ht.english_path(coll, h01.TRANSLATIONS[coll][0], t).parent / "placement.csv"
        rows = ht.read_csv(p, ht.PLACEMENT)
        rows[0]["n"] = "no-such-number"
        p.write_text(ht.csv_text(ht.PLACEMENT, [list(r.values()) for r in rows]), encoding="utf-8")
        with self.assertRaises(hdb.DataError):
            hdb.rows(h01, t)

    def test_h01_writes_data_text_once(self):
        t = self.copy()
        p = ht.links_dir(self.colls[0], t) / "chapters.csv"
        p.write_text(p.read_text(encoding="utf-8") + "999,1\n", encoding="utf-8")
        with self.assertRaises(ht.WriteError):
            ht.write_once(p, "chapter_no,book_no\n")
        self.assertEqual(ht.write_once(p, "chapter_no,book_no\n", replace=True), "replaced")
        self.assertEqual(ht.write_once(p, "chapter_no,book_no\n"), "same")


def word(*codes: int) -> str:
    return "".join(chr(c) for c in codes)


# made-up words of Arabic letters (no source text)
A, B, C, D, E, F, G, H, I, J, K = (word(0x628 + i, 0x644, 0x645 + i % 3) for i in range(11))


class Numbers(unittest.TestCase):
    """numbers.csv (issue 97): the right number in the copy's place, the copy's kept under <scheme>_copy."""

    def fix(self, key, in_copy, number, scheme="abd_al_baqi"):
        return {(key, scheme): {"key": key, "scheme": scheme, "in_copy": in_copy, "number": number,
                                "by": "al-Minhaj's text", "copy_note": "Shamela's copy", "decided_on": "2026-12-26"}}

    def test_the_right_number_and_the_copys(self):
        mine = [("print_number", "53", "as printed"), ("abd_al_baqi", "4575", "as printed"),
                ("print_vol_page", "4:1993", "where the hadith starts")]
        got = hdb.corrected("muslim:5496", mine, self.fix("muslim:5496", "4575", "2575"))
        self.assertEqual(got, [("print_number", "53", "as printed"),
                               ("abd_al_baqi", "2575", "corrected: al-Minhaj's text"),
                               ("print_vol_page", "4:1993", "where the hadith starts"),
                               ("abd_al_baqi_copy", "4575", "Shamela's copy")])

    def test_other_hadith_are_untouched(self):
        mine = [("abd_al_baqi", "12", "as printed")]
        self.assertEqual(hdb.corrected("muslim:7", mine, self.fix("muslim:5496", "4575", "2575")), mine)

    def test_a_number_the_copy_shows_but_is_not_read(self):
        got = hdb.corrected("muslim:1556", [("print_number", "225", "as printed")],
                            self.fix("muslim:1556", "(7889", "788"))
        self.assertEqual(got[1:], [("abd_al_baqi", "788", "corrected: al-Minhaj's text"),
                                   ("abd_al_baqi_copy", "(7889", "Shamela's copy")])

    def test_the_copy_must_have_what_the_list_says(self):
        with self.assertRaises(hdb.DataError):
            hdb.corrected("muslim:5496", [("abd_al_baqi", "4576", "as printed")], self.fix("muslim:5496", "4575", "2575"))
        with self.assertRaises(hdb.DataError):     # a number is read where the list says none is
            hdb.corrected("muslim:1556", [("abd_al_baqi", "788", "as printed")], self.fix("muslim:1556", "(7889", "788"))

    def test_the_list_reads(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / hdb.NUMBERS
            self.assertEqual(hdb.read_numbers(p), {})
            p.write_text(",".join(hdb.NUMBER_COLUMNS) + "\nmuslim:5496,abd_al_baqi,4575,2575,al-Minhaj,Shamela's copy,"
                         "2026-12-26\n", encoding="utf-8")
            self.assertEqual(hdb.read_numbers(p)[("muslim:5496", "abd_al_baqi")]["number"], "2575")
            p.write_text(",".join(hdb.NUMBER_COLUMNS) + "\nmuslim:5496,abd_al_baqi,4575,,al-Minhaj,,2026-12-26\n",
                         encoding="utf-8")
            with self.assertRaises(hdb.DataError):
                hdb.read_numbers(p)


class EnglishPlacement(unittest.TestCase):
    """h01.place_english: every English record goes to the hadith where its Arabic is found."""

    def unit(self, seq: int, *words: str):
        return h01.Unit(seq, str(seq), 1, 1, lines=[" ".join(words)])

    def test_each_record_by_its_arabic(self):
        units = [self.unit(1, A, B, C), self.unit(2, D, E, F, G), self.unit(3, H, A, B, C, D)]
        ar = [{"hadithnumber": 1, "text": f"{A} {B} {C}"},
              {"hadithnumber": 2, "text": f"{D} {E}"},          # not placed: inside hadith 2 with 3
              {"hadithnumber": 3, "text": f"{F} {G}"},
              {"hadithnumber": 4, "text": " "},                # no Arabic: follows the record before
              {"hadithnumber": 5, "text": f"{H} {I} {J} {K}"}]  # only a quarter anywhere: marked
        en = [{"hadithnumber": n, "text": f"e{n}"} for n in (1, 2, 3, 4, 5)] + [{"hadithnumber": 6, "text": ""}]
        fz_of = {0: [ar[0]], 1: [ar[2]]}
        st = Counter()
        got = h01.place_english(units, ar, en, fz_of, {}, True, st)
        self.assertEqual(dict(got), {0: [("1", 1.0)], 1: [("2", 1.0), ("3", 1.0), ("4", None)], 2: [("5", 0.25)]})
        self.assertEqual(st["English: placed by content (its Arabic was not placed)"], 2)
        self.assertEqual(st["English: less than half the same as its hadith (marked)"], 1)

    def test_a_hadith_wholly_inside_a_longer_record_is_the_same(self):
        units = [self.unit(1, A, B), self.unit(2, C, D, E)]
        ar = [{"hadithnumber": 1, "text": f"{A} {B} {C} {D} {E}"}]
        got = h01.place_english(units, ar, [{"hadithnumber": 1, "text": "e"}], {0: [ar[0]]}, {}, True, Counter())
        self.assertEqual(dict(got), {0: [("1", 1.0)]})

    def test_where_the_number_is_printed_the_record_stays(self):
        units = [self.unit(1, A, B), self.unit(2, C, D, E)]
        ar = [{"hadithnumber": 1, "text": f"{C} {D} {E}"}]
        en = [{"hadithnumber": 1, "text": "e"}]
        self.assertEqual(dict(h01.place_english(units, ar, en, {0: [ar[0]]}, {}, True, Counter())),
                         {0: [("1", 0.0)]})
        # placed by text (Muslim, Malik): it moves to where it is the same
        self.assertEqual(dict(h01.place_english(units, ar, en, {0: [ar[0]]}, {}, False, Counter())),
                         {1: [("1", 1.0)]})


class Corrections(unittest.TestCase):
    HEAD = "edition_id,at,note,date,kind,import_sha256\n"

    def read(self, body: str):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "corrections.csv"
            p.write_text(self.HEAD + body, encoding="utf-8")
            return ht.read_corrections(p)

    def test_the_list_reads_by_edition(self):
        self.assertEqual(self.read(""), {})
        self.assertEqual(self.read("tawq-al-najat-1422,12,,2026-12-23,corrected,x\n"),
                         {"tawq-al-najat-1422": {"12"}})
        with self.assertRaises(ht.WriteError):
            self.read("tawq-al-najat-1422,12,,2026-12-23,fixed,x\n")
        with self.assertRaises(ht.WriteError):
            self.read("e,12,,d,corrected,x\ne,12,,d,added,x\n")

    def test_the_committed_list_reads(self):
        self.assertIsInstance(ht.read_corrections(), dict)

    def test_english_may_differ_only_where_listed(self):
        rec = lambda n, t: {"n": n, "book": "1", "text": t}  # noqa: E731
        src = ht.english_md([rec("1", "a"), rec("2", "b")])
        mine = ht.english_md([rec("1", "a!"), rec("2", "b")])
        ht.check_english(mine, src, {"1"})
        with self.assertRaises(ht.WriteError):
            ht.check_english(mine, src, set())
        with self.assertRaises(ht.WriteError):
            ht.check_english(mine, src, {"1", "7"})
        with self.assertRaises(ht.WriteError):
            ht.check_english(ht.english_md([rec("1", "a")]), src, {"1"})


class EnglishCopy(unittest.TestCase):
    def test_round_trip_keeps_the_text_exactly(self):
        recs = [{"n": "1", "arabic": "1", "book": "1", "in-book": "1", "text": " Narrated 'Umar: x. "},
                {"n": "2.01", "arabic": "", "book": "1", "in-book": "2", "text": ""},
                {"n": "3", "arabic": "3", "book": "2", "in-book": "1", "text": "a\nb"}]
        back = ht.read_english(ht.english_md(recs))
        self.assertEqual([r["text"] for r in back], [r["text"] for r in recs])
        self.assertEqual([r["n"] for r in back], ["1", "2.01", "3"])
        self.assertNotIn("arabic", back[1])

    def test_text_like_a_tag_stops(self):
        with self.assertRaises(ht.TagError):
            ht.english_md([{"n": "1", "text": "a <hadith n=1> b"}])

    def test_empty_values_are_null(self):
        self.assertEqual(ht.csv_text(["a", "b"], [(None, 1)]), "a,b\n,1\n")


if __name__ == "__main__":
    unittest.main()


class EnglishBookNames(unittest.TestCase):
    """issue 114 (the user, 2026-12-27): a book's English name as the user decided it, over the source's."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def write(self, *rows):
        (self.root / hdb.ENGLISH_NAMES).write_text(
            ht.csv_text(hdb.ENGLISH_NAME_COLUMNS, rows), encoding="utf-8")

    def test_the_users_name_replaces_the_sources(self):
        self.write(["nasai", "35", "The Book of Agriculture", "The Book of Oaths and Vows", "omer-Iqbal",
                    "2026-12-27", ""])
        names, used = hdb.english_book_names(self.root), set()
        row = {"book_no": "35", "name_en": "The Book of Agriculture"}
        self.assertEqual(hdb.english_name("nasai", row, names, used), "The Book of Oaths and Vows")
        self.assertEqual(used, {("nasai", 35)})
        self.assertEqual(hdb.english_name("nasai", {"book_no": "36", "name_en": "Women"}, names, used), "Women")
        self.assertIsNone(hdb.english_name("nasai", {"book_no": "37", "name_en": ""}, names, used))

    def test_stops_where_the_source_has_changed(self):
        self.write(["nasai", "35", "The Book of Agriculture", "The Book of Oaths and Vows", "omer-Iqbal",
                    "2026-12-27", ""])
        with self.assertRaises(hdb.DataError):
            hdb.english_name("nasai", {"book_no": "35", "name_en": "Agriculture"},
                             hdb.english_book_names(self.root), set())

    def test_one_row_a_book_with_who_decided(self):
        self.write(["nasai", "35", "A", "B", "", "2026-12-27", ""])
        with self.assertRaises(hdb.DataError):
            hdb.english_book_names(self.root)
        self.write(["nasai", "35", "A", "B", "omer-Iqbal", "", ""], ["nasai", "35", "A", "C", "omer-Iqbal", "", ""])
        with self.assertRaises(hdb.DataError):
            hdb.english_book_names(self.root)

    def test_no_file_no_names(self):
        self.assertEqual(hdb.english_book_names(self.root), {})

    def test_the_committed_file_names_real_books(self):
        names = hdb.english_book_names(ht.HADITH_DIR)
        for (coll, book_no), r in names.items():
            books = ht.read_csv(ht.links_dir(coll) / "books.csv", ht.LINKS["books.csv"])
            source = {int(b["book_no"]): b["name_en"] for b in books}
            self.assertEqual(source.get(book_no), r["source_name_en"], (coll, book_no))


class AddedChapterBooks(unittest.TestCase):
    """issue 101: a chapter the copy adds (toc="..") takes the book of its first hadith, else of a neighbour."""

    def test_book_of_its_first_hadith_else_the_chapter_after_else_before(self):
        from types import SimpleNamespace as N
        chapters = [N(chapter_no=1, toc=None), N(chapter_no=50, toc="7"), N(chapter_no=2, toc=None),
                    N(chapter_no=51, toc="8"), N(chapter_no=3, toc=None), N(chapter_no=52, toc="9")]
        units = [N(n="1", chapter_no=1), N(n="2", chapter_no=51), N(n="3", chapter_no=3)]
        hadith = {"x:1": {"book_no": "1"}, "x:2": {"book_no": "4"}, "x:3": {"book_no": "5"}}
        books = hdb.added_chapter_books("x", chapters, units, hadith, {1: 1, 2: 2, 3: 5})
        self.assertEqual(books, {50: 2, 51: 4, 52: 5})


class FixPages(unittest.TestCase):
    """issue 94: where the copy's page numbers run one above the print's, the print's are shown."""

    def write(self, rows: list[str]) -> Path:
        d = Path(tempfile.mkdtemp())
        p = d / hdb.PRINTED_PAGES
        p.write_text("\n".join([",".join(hdb.PRINTED_PAGE_COLUMNS)] + rows) + "\n", encoding="utf-8")
        return p

    def test_pages_in_a_row_move_and_others_stay(self):
        from types import SimpleNamespace as N
        items = [N(vol=3, page=315), N(vol=3, page=317), N(vol=3, page=660), N(vol=2, page=317), N(vol=3, page=None)]
        p = self.write(["3,317,660,-1,omer-Iqbal,2026-12-27,issue 94"])
        hdb.fix_pages("tirmidhi", p, items)
        self.assertEqual([x.page for x in items], [315, 316, 659, 317, None])
        self.assertEqual(hdb.fix_pages("tirmidhi", p.parent / "none.csv", items), Counter())

    def test_a_bad_row_stops(self):
        from types import SimpleNamespace as N
        for row in ["3,400,317,-1,omer-Iqbal,,", "3,317,660,0,omer-Iqbal,,", "3,317,660,-1,,,", "3,1,2,-1,omer-Iqbal,,"]:
            with self.assertRaises(hdb.DataError):
                hdb.fix_pages("tirmidhi", self.write([row]), [N(vol=3, page=317)])
