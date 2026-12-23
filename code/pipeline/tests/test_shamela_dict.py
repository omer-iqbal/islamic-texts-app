"""shamela_dict, dict_links, d12, d22 and d13: made-up pages and words, never the source text."""

import sqlite3
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import d12_mufradat_links as d12  # noqa: E402
import d13_mufradat_nihaya_db as d13  # noqa: E402
import d21_nihaya_import as d21  # noqa: E402
import d22_nihaya_links as d22  # noqa: E402
import dict_links  # noqa: E402
import shamela_dict as sd  # noqa: E402
from d11_mufradat_import import entry_root as mufradat_root  # noqa: E402

BA, TA, RA, DAL, MIM, WAW, YA, ALIF = "\u0628", "\u062A", "\u0631", "\u062F", "\u0645", "\u0648", "\u064A", "\u0627"


def span(n: int, title: str) -> str:
    return f'<span data-type="title" id=toc-{n}>{title}</span>'


def page(pid: int, num: int, body: str, foot: str = "", part: str | None = "1") -> dict:
    return {"page_id": pid, "page_num": num, "part": part, "body": body, "footnotes": foot}


class Cutting(unittest.TestCase):
    def setUp(self):
        self.toc = {1: {"title_id": 10, "parent_id": None, "title_text": "K"},
                    2: {"title_id": 20, "parent_id": 10, "title_text": RA + DAL},
                    3: {"title_id": 30, "parent_id": 10, "title_text": BA + TA + RA},
                    4: {"title_id": 40, "parent_id": 10, "title_text": MIM + DAL + DAL}}
        self.pages = [
            page(1, 5, "front\r" + span(1, "K") + "\r" + span(2, RA + DAL) + " one\rtwo " + span(3, BA + TA + RA), "n1"),
            page(2, 6, "more of it " + span(4, MIM + DAL + DAL) + " last"),
        ]

    def test_records_cut_at_titles_and_prove(self):
        work = sd.Work("b", {"id": "e"}, "", "", {}, mufradat_root)
        texts, editors, rows, _ = sd.build(work, self.pages, self.toc)
        self.assertEqual([r["place"] for r in rows], ["intro", "head:1:5", "rd", "btr", "mdd"])
        self.assertEqual([r["kind"] for r in rows], ["intro", "head", "entry", "entry", "entry"])
        self.assertEqual(rows[3]["last_page"], "6")                 # btr runs onto the next page
        self.assertTrue(texts["text-01.md"][3][1].endswith("more of it "))   # cut inside a line, at the title
        files = [(n, sd.write_records(r)) for n, r in texts.items()]
        eds = [(n, sd.write_records(r)) for n, r in editors.items()]
        self.assertEqual(sd.prove(self.pages, files, eds), [])

    def test_prove_finds_a_changed_letter(self):
        work = sd.Work("b", {"id": "e"}, "", "", {}, mufradat_root)
        texts, editors, _, _ = sd.build(work, self.pages, self.toc)
        recs = [(p, t.replace("two", "tw0")) for p, t in texts["text-01.md"]]
        errors = sd.prove(self.pages, [("text-01.md", sd.write_records(recs))],
                          [(n, sd.write_records(r)) for n, r in editors.items()])
        self.assertIn("the records without the page markers are not the pages' text", errors)

    def test_title_only_entry_points_to_the_next_record(self):
        pages = [page(1, 1, span(2, RA + DAL) + "\r" + span(3, BA + TA + RA) + " " + (BA + TA + RA + " ") * 3)]
        work = sd.Work("b", {"id": "e"}, "", "", {}, mufradat_root)
        _, _, rows, _ = sd.build(work, pages, self.toc)
        self.assertEqual([(r["place"], r["text_in"]) for r in rows], [("rd", "btr"), ("btr", "")])

    def test_one_volume_book_is_volume_1(self):
        self.assertEqual(sd.marker(page(1, 9, "x", part=None)), '<page n="1:9"/>')


class EntryRules(unittest.TestCase):
    def test_mufradat_takes_titles_under_a_book(self):
        self.assertEqual(mufradat_root(RA + DAL, 1), RA + DAL)
        self.assertIsNone(mufradat_root(RA + DAL, 0))
        self.assertIsNone(mufradat_root("Index of verses", 1))

    def test_nihaya_takes_titles_in_parentheses(self):
        self.assertEqual(d21.entry_root(f"({BA}{TA}{RA})", 0), BA + TA + RA)
        self.assertEqual(d21.entry_root(f"({MIM}{RA}{MIM}{RA}", 0), MIM + RA + MIM + RA)   # left unclosed
        self.assertIsNone(d21.entry_root("()", 0))
        self.assertIsNone(d21.entry_root(BA + ALIF + BA, 1))


class Keys(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(dict_links.keys("rd"), [("rd", "exact"), ("rdd", "doubled")])
        self.assertEqual(dict_links.keys("bAb"), [("bwb", "hollow"), ("byb", "hollow")])
        self.assertEqual(dict_links.keys("|dm"), [("Adm", "madda")])
        self.assertEqual(dict_links.keys("smA"), [("smw", "alif"), ("smy", "alif")])
        self.assertEqual(dict_links.keys("hdY"), [("hdy", "exact")])

    def test_exact_wins_over_doubled(self):
        rows, _ = dict_links.link([("rd", "rd"), ("rdd", "rdd")], {"rdd"})
        self.assertEqual([(r["root_bw"], r["place"], r["rule"]) for r in rows],
                         [("rd", "rd", "exact"), ("rdd", "rdd", "exact")])

    def test_fold_and_words(self):
        self.assertEqual(dict_links.words("\u0623\u064E" + BA + " <b>x</b> " + MIM + "\u0629"),
                         [ALIF + BA, MIM + "\u0647"])


class References(unittest.TestCase):
    def test_surah_name_and_range(self):
        names = {"\u0646\u0648\u0631": 24}
        text = "x [\u0627\u0644\u0646\u0648\u0631/ 35] y [\u0633\u0648\u0631\u0629 \u0627\u0644\u0646\u0648\u0631/ 36- 37] z [\u0641\u0644\u0627\u0646/ 2]"
        self.assertEqual(d12.references(text, {**names, "\u0627\u0644\u0646\u0648\u0631": 24}),
                         [(1, 24, 35, 35), (2, 24, 36, 37), (3, None, 2, 2)])


class FakeHadith:
    def __init__(self, hadith: dict[str, list[str]], roots: dict[tuple[str, int], set[str]]):
        self.words = {k: list(enumerate(ws, 1)) for k, ws in hadith.items()}
        self.roots = defaultdict(set, roots)
        self.pairs = defaultdict(list)
        for k, ws in self.words.items():
            for i in range(len(ws) - 1):
                self.pairs[(ws[i][1], ws[i + 1][1])].append((k, i))

    find = d22.Hadith.find


class Quotations(unittest.TestCase):
    def test_whole_then_part(self):
        h = FakeHadith({"a:1": ["qala", "katab", "kitab", "lahu"], "a:2": ["x", "katab", "kitab", "lahu", "y"]},
                       {("a:1", 2): {"ktb"}, ("a:2", 2): {"ktb"}})
        rule, hits = d22.match(["katab", "kitab", "lahu"], {"ktb"}, ["ktb"], h)
        self.assertEqual(rule, "whole")
        self.assertEqual(sorted(hits), [("a:1", 2, 4, [2]), ("a:2", 2, 4, [2])])
        rule, hits = d22.match(["wa", "katab", "kitab", "lahu", "zzz"], {"ktb"}, ["ktb"], h)
        self.assertEqual(rule, "part")

    def test_two_words_need_the_root(self):
        h = FakeHadith({"a:1": ["qala", "rasul"]}, {})
        self.assertEqual(d22.match(["qala", "rasul"], {"ktb"}, ["ktb"], h), ("", []))


def sample_folders(out: Path) -> dict[str, Path]:
    """Made-up folders of both books, as d11/d12 and d21/d22 write them: one entry each, linked to ktb;
    al-Mufradat cites the verse 1:1 for its first word (word_id 1), al-Nihaya quotes bukhari:1."""
    fields = ",".join(sd.FIELDS)
    out_dirs = {}
    for book, extra in (("mufradat", ("quran.csv", "place,ref,surah,ayah,last_ayah,word_ids,found\nktb,1,1,1,1,1,words\n")),
                        ("nihaya", ("hadith.csv", "place,quote,hadith_key,first,last,positions,rule\n"
                                                  "ktb,1,bukhari:1,2,4,3,whole\n"))):
        d = out / book
        d.mkdir(parents=True)
        (d / "edition.json").write_bytes(b'{"edition": {}}')
        (d / "entries.csv").write_bytes(
            (f"{fields}\n1,{book}:e:ktb,ktb,entry,ktb,ktb,1,3,1,3,text-01.md,1,\n").encode())
        (d / "text-01.md").write_bytes(sd.write_records([("ktb", '<page n="1:3"/>KTB text \u00ab1\u00bb\n')]).encode())
        (d / "editor-01.md").write_bytes(sd.write_records([("editor:1:3", "(1) note\n")]).encode())
        # ten roots, all to the one entry: enough rows for SQLite to search the key rather than scan
        keys = sorted(["ktb", "kfr", "qwl", "Elm", "smw", "qry", "nzl", "jEl", "xlq", "Ebd"])
        (d / "roots.csv").write_bytes(("root_bw,rank,place,rule\n" + "".join(f"{k},1,ktb,exact\n" for k in keys)).encode())
        (d / extra[0]).write_bytes(extra[1].encode())
        out_dirs[book] = d
    return out_dirs


class DatabaseCopy(unittest.TestCase):
    def test_copied_as_it_is(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            db = tmp / "c.sqlite"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE word (word_id INTEGER, surah_no INT, ayah_no INT, word_position INT)")
            con.execute("INSERT INTO word VALUES (1, 1, 1, 1)")
            con.commit()
            con.close()
            r = d13.run(db, sample_folders(tmp))
            self.assertEqual(r["shamela_dict_record"], {"mufradat": 1, "nihaya": 1})
            con = sqlite3.connect(db)
            self.assertEqual(con.execute("SELECT * FROM shamela_dict_quran_word").fetchall(),
                             [("mufradat", "1:1:1", "ktb", 1)])
            self.assertEqual(con.execute("SELECT * FROM shamela_dict_hadith_word").fetchall(),
                             [("nihaya", "bukhari:1", 3, "ktb", 1, "whole")])
            self.assertEqual(con.execute("SELECT book, place, text_in FROM shamela_dict_record").fetchall(),
                             [("mufradat", "ktb", None), ("nihaya", "ktb", None)])
            con.close()

    def test_records_must_be_the_entry_list(self):
        entries = [{"file": "text-01.md", "place": "rd", "seq": "1", "kind": "entry", "root_bw": "rd", "vol": "1",
                    "page": "1", "last_vol": "1", "last_page": "1", "text_in": ""}]
        rows, errors = d13.record_rows("b", entries, [("text-01.md", sd.write_records([("rd", "t")]))])
        self.assertEqual((len(rows), errors), (1, []))
        _, errors = d13.record_rows("b", entries, [("text-01.md", sd.write_records([("rdd", "t")]))])
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
