"""Tests for 06_salmone_import.py: the sample root (ktb) from data/samples/, and small
made-up articles for the key, override and link rules. Keys are Buckwalter.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import io
import re
import sqlite3
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402
import dict_text as dt  # noqa: E402

t05 = common.load_script("05_lane_import.py")
t06 = common.load_script("06_salmone_import.py")
db_script = common.load_script("lane_salmone_db.py")


def ar(*cps: int) -> str:
    return "".join(map(chr, cps))


def entry(no: int, key: str, heads: list[str], roots: list[str] | None = None):
    own = t06.qac_key(key)
    return t06.Entry(no, key, roots if roots is not None else [own] if own else [], "1",
                     [t06.Segment(h, "", "1", "") for h in heads])


class Keys(unittest.TestCase):
    def test_qac_key(self):
        for source, want in [("ktb", "ktb"), ("'bd", "Abd"), ("qr'", "qrA"), ("r'rA^", "rArA"), ("dqq", "dqq"),
                             ("wql [yql]", "wql"), ("wqY [yqy]", "wqy"), ("qysr -", "qysr"), ("sbk^", "sbk")]:
            self.assertEqual(t06.qac_key(source), want, source)

    def test_qac_key_refuses_other_text(self):
        for source in ("...", "ElY AlmEs", "HsK", ""):
            self.assertEqual(t06.qac_key(source), "", source)

    def test_weak_variant_only_at_the_end(self):
        self.assertEqual(t06.weak_variant("rDw"), "rDy")
        self.assertEqual(t06.weak_variant("HSy"), "HSw")
        self.assertIsNone(t06.weak_variant("mwz"))     # bananas are not myz
        self.assertIsNone(t06.weak_variant("syA"))

    def test_headword_letters(self):
        for head, want in [("jaEofar", "jEfr"), ("xinoziyor", "xnzr"), ("xuroTuwom", "xrTm"), ("jawohar", "jwhr"),
                           ("baro*aEap", "br*E"), ("A^aronab", "Arnb"), ("busotaAn", "bstn"), ("dav~", "dvv")]:
            self.assertEqual(t06.headword_letters(head), want, head)


class Linking(unittest.TestCase):
    def link(self, entries, roots, ov=None):
        res = t06.link(entries, set(roots), ov or t06.Overrides())
        out: dict[str, set] = {}
        for root, no, seq, rule in res.rows:
            out.setdefault(root, set()).add((no, seq, rule))
        return out

    def test_every_entry_is_linked_by_its_own_root(self):
        # no text uses qrA here: a text added later finds it all the same
        self.assertEqual(self.link([entry(1, "qr'", ["qaraA^a"])], [])["qrA"], {(1, None, "exact")})

    def test_weak_variant_links_every_article_of_the_key(self):
        got = self.link([entry(1, "Hry", ["HaraY"]), entry(2, "Hry", ["Hariya"])], ["Hrw"])
        self.assertEqual(got["Hrw"], {(1, None, "weak_variant"), (2, None, "weak_variant")})

    def test_exact_comes_before_weak_variant(self):
        got = self.link([entry(1, "Hlw", ["x"]), entry(2, "Hly", ["y"])], ["Hlw", "Hly"])
        self.assertEqual({r: {x for x in v if x[2] != "split_article"} for r, v in got.items()},
                         {"Hlw": {(1, None, "exact")}, "Hly": {(2, None, "exact")}})

    def test_an_article_split_between_w_and_y_is_linked_whole(self):
        # Salmone has only EalaA under Elw, and Ealiy~ and the rest under Ely, next to it
        arts = [entry(1, "Elw", ["EalaA"]), entry(2, "Ely", ["Ealiy~"]), entry(9, "Ely", ["far"])]
        got = self.link(arts, ["Elw"])
        self.assertEqual(got["Elw"], {(1, None, "exact"), (2, None, "split_article")})

    def test_headword_passage(self):
        arts = [entry(1, "jEf", ["jaEafa", "jaEofar"]), entry(2, "jhr", ["jawohar"]), entry(3, "jwh", ["jawohar"]),
                entry(4, "jhn", ["jahana", "jahan~am"]), entry(5, "rHD", ["ruHaAq"])]
        got = self.link(arts, ["jEfr", "jwhr", "jhnm", "rHq"])
        self.assertEqual(got["jEfr"], {(1, 2, "headword_passage")})
        self.assertEqual(got["jwhr"], {(2, 1, "headword_passage"), (3, 1, "headword_passage")})
        self.assertEqual(got["jhnm"], {(4, 2, "headword_passage")})
        self.assertEqual(got["rHq"], {(5, 1, "headword_passage")})

    def test_headword_passage_not_for_short_weak_or_doubtful_roots(self):
        arts = [entry(1, "Ebs", ["bawon"]), entry(2, "aaa", ["binot"]), entry(3, "bny", ["binot"])]
        got = self.link(arts, ["bwn", "bnt"])
        self.assertNotIn("bwn", got)
        self.assertNotIn("bnt", got)     # two articles head a passage with these three letters

    def test_reviewed_root_replaces_the_source_key(self):
        ov = t06.Overrides(roots={2: ["ftl"]}, keys={2: "qtl"})
        arts = [entry(1, "qtl", ["qatala"]), entry(2, "qtl", ["qatala"], roots=["ftl"])]
        got = self.link(arts, ["qtl", "ftl"], ov)
        self.assertEqual(got, {"qtl": {(1, None, "exact")}, "ftl": {(2, None, "reviewed")}})

    def test_reviewed_passages_leave_the_article_its_own_root(self):
        ov = t06.Overrides(passages=[(1, "brz", [2, 3])], keys={1: "br*"})
        got = self.link([entry(1, "br*", ["bara*a", "mubaArazap", "A_iboraAz"])], ["br*", "brz"], ov)
        self.assertEqual(got, {"br*": {(1, None, "exact")}, "brz": {(1, 2, "reviewed"), (1, 3, "reviewed")}})


class OverridesFile(unittest.TestCase):
    def read(self, *rows: str):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "o.csv"
            p.write_text("\n".join(["source_no,source_key,action,roots,passages,note,reviewed_on", *rows]) + "\n",
                         encoding="utf-8")
            return t06.read_overrides(p)

    def test_actions(self):
        ov = self.read("7,rqn,roots,tqn,,,", "9,br*,passages,brz,16-18 20,,")
        self.assertEqual(ov.roots, {7: ["tqn"]})
        self.assertEqual(ov.passages, [(9, "brz", [16, 17, 18, 20])])
        self.assertEqual(ov.keys, {7: "rqn", 9: "br*"})

    def test_bad_rows_stop_the_run(self):
        for row in ("7,rqn,roots,t-n,,,", "7,rqn,roots,,,,", "7,rqn,maybe,tqn,,,", "7,br*,passages,brz,,,"):
            with self.assertRaises(ValueError, msg=row):
                self.read(row)

    def test_the_tracked_file_reads(self):
        ov = t06.read_overrides(t06.OVERRIDES)
        self.assertGreater(len(ov.roots), 40)
        self.assertGreater(len(ov.passages), 8)


class Sample(unittest.TestCase):
    """The ktb article, imported for real from data/samples/."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.db = cls.dir / "content.sqlite"
        con = sqlite3.connect(cls.db)
        con.executescript("CREATE TABLE word_root (word_id INT, root TEXT, source TEXT);"
                          "INSERT INTO word_root VALUES (1,'ktb','QAC'),(2,'ktb','QAC'),(3,'Hmd','QAC');"
                          "CREATE TABLE hadith_morph (segment_type TEXT, root_bw TEXT);"
                          "INSERT INTO hadith_morph VALUES ('STEM','ktb'),('STEM',''),('PREFIX','x'),('STEM','bhz');")
        con.close()
        cls.out = io.StringIO()
        with contextlib.redirect_stdout(cls.out):
            for _ in range(2):       # a second run writes the same files again
                assert t06.run(common.SAMPLES_DIR, cls.db, cls.dir / "r", partial=True) == 0, cls.out.getvalue()
            # 06 writes data/text (here text/salmone beside the database); the copy script fills the tables
            assert t05.run(common.SAMPLES_DIR, cls.dir / "text" / "lane" / "perseus", cls.dir / "r", partial=True) == 0
            assert db_script.run(cls.db, cls.dir / "text" / "lane" / "perseus", cls.dir / "text" / "salmone" / "perseus",
                                cls.dir / "r") == 0, \
                cls.out.getvalue()
        cls.con = sqlite3.connect(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.tmp.cleanup()

    def test_a_correction_not_in_the_list_stops_it_and_a_listed_one_is_kept(self):
        folder = self.dir / "text" / "salmone" / "perseus"
        f = folder / t06.TEXT_FILE
        before = f.read_text(encoding="utf-8")
        recs = dt.read_records(before)
        sid = recs[0][0]
        f.write_text(dt.write_records([(k, t + " (fixed)" if k == sid else t) for k, t in recs]), encoding="utf-8",
                     newline="\n")
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(t06.run(common.SAMPLES_DIR, self.db, self.dir / "r", partial=True), 1)
            self.assertIn("not in corrections.csv", out.getvalue())
            row = {"edition_id": "perseus", "at": sid, "note": "", "date": "2026-12-23", "kind": "corrected",
                   "import_sha256": ""}
            dt.corrections_path(folder).write_bytes(dt.csv_bytes(dt.CORRECTIONS_FIELDS, [row]))
            with contextlib.redirect_stdout(out):
                self.assertEqual(t06.run(common.SAMPLES_DIR, self.db, self.dir / "r", partial=True), 0, out.getvalue())
            self.assertIn("(fixed)", f.read_text(encoding="utf-8"))
        finally:
            f.write_text(before, encoding="utf-8", newline="\n")
            dt.corrections_path(folder).write_bytes(dt.csv_bytes(dt.CORRECTIONS_FIELDS, []))

    def bodies(self) -> list[str]:
        return [r[0] for r in self.con.execute("SELECT body_html FROM salmone_segment ORDER BY seq")]

    def test_tables(self):
        self.assertEqual(self.con.execute("SELECT id, root_key, root_ar, source_ar FROM salmone_entry").fetchall(),
                         [(1, "ktb", ar(0x643, 0x62A, 0x628), None)])
        self.assertEqual(len(self.bodies()), 32)
        self.assertEqual(self.con.execute("SELECT * FROM salmone_root_link").fetchall(), [("ktb", 1, None, "exact")])
        self.assertEqual(self.con.execute("SELECT count(*) FROM dictionary WHERE id = 'salmone'").fetchone(), (1,))

    def test_coverage_counts_each_text(self):
        self.assertIn("Quran: 1 of 2 roots linked; 2 of 3 words", self.out.getvalue())
        self.assertIn("Hadith: 1 of 2 roots linked; 1 of 2 words", self.out.getvalue())

    def test_only_the_html_the_app_draws(self):
        for b in self.bodies():
            self.assertFalse(set(re.findall(r"</?([a-z]+)", b)) - {"span", "i"}, b.encode("ascii", "replace"))
            self.assertEqual(b.count("<span"), b.count("</span>"))

    def test_headword_form_and_senses(self):
        first, second = self.bodies()[:2]
        self.assertEqual(first.count('class="tei-form"'), 1)
        self.assertIn('data-bw="kataba"', first.split("</span>")[0])
        self.assertIn('<span class="tei-itype">U</span>', first)
        self.assertEqual(re.findall(r'class="sense" data-type="" data-n="(.)"', first), list("abcdefghijk"))
        self.assertIn('<span class="tei-itype">II</span>', second)

    def test_the_source_text_is_kept_whole(self):
        # the user's rule (2026-12-16): the stored text is the source's, to the last bracket
        src = ET.parse(common.SAMPLES_DIR / t06.SOURCE).getroot().iter("entryFree")
        want = [t06.source_text(e) for e in src]
        self.assertEqual([t06.stored_text(b) for b in self.bodies()], want)
        self.assertTrue(any(re.search(r"\d", w) for w in want))

    def test_measure_numbers_are_kept_and_marked_for_hiding(self):
        bodies = " ".join(self.bodies())
        self.assertIn('<span class="measure">', bodies)
        shown = re.sub(r'<span class="measure(?:-ref)?">[^<]*</span>', "", bodies)
        self.assertFalse(re.search(r"\b\d+t?\b|\[\s*\]", re.sub(r"<[^>]*>", "", shown)))

    def test_a_reference_by_code_has_its_word_beside_it(self):
        # "see 23t (b)": 23t is the code of kitaAobap in this article
        self.assertTrue(any(re.search(
            r'<i>see</i> <span class="measure-ref">23t</span><span class="ar measure-word"[^>]*data-bw="kitaAobap">'
            r'[^<]+</span> \(b\)', b) for b in self.bodies()))

    def test_kinds_and_forms(self):
        got = self.con.execute("SELECT headword_bw, kind, form FROM salmone_segment WHERE seq <= 2").fetchall()
        self.assertEqual(got, [("kataba", "verb", 1), ("kat~aba", "verb", 2)])
        self.assertEqual(self.con.execute("SELECT kind, form FROM salmone_segment WHERE headword_bw = 'kitaAob'")
                         .fetchone(), ("noun", None))
        self.assertEqual(self.con.execute(
            "SELECT h.bw FROM salmone_head h JOIN salmone_segment s ON s.id = h.segment_id "
            "WHERE s.headword_bw = 'kitaAob' AND role = 'pl'").fetchall(), [("kutob",), ("kutub",)])

    def test_a_sense_that_is_only_a_reference_runs_on(self):
        # form VIII: "see I (a), (j)." The source files the "(j)" as a sense of its own
        body = next(b for b in self.bodies() if 'data-bw="A_ikotataba"' in b)
        self.assertIn("I (a), (j).", re.sub(r"<[^>]*>", "", body))
        self.assertNotIn('data-n="j"', body)


class SourceText(unittest.TestCase):
    """Small made-up entries."""

    def body(self, xml: str) -> tuple[ET.Element, str]:
        el = ET.fromstring(xml)
        return el, t06.Renderer(t05.Lane(t05.MAPPING), Counter(), Counter(), "dyn", [None]).entry(el)

    def test_the_brackets_of_a_number_are_marked_with_it(self):
        el, b = self.body('<entryFree><form><orth lang="ar">diyon</orth> [ <itype>\n 2 </itype> ]</form>, '
                          '<sense n="a">Faith.</sense></entryFree>')
        self.assertIn('<span class="measure">[2]</span>', b)
        self.assertIn('<span class="sense-only" data-n="a"></span>', b)
        self.assertEqual(t06.stored_text(b), t06.source_text(el))

    def test_a_changed_text_is_noticed(self):
        el, b = self.body('<entryFree><form><orth lang="ar">diyon</orth> [coll.]</form></entryFree>')
        self.assertEqual(t06.stored_text(b), "diyon[coll.]")
        self.assertNotEqual(t06.stored_text(b.replace("[coll.]", "")), t06.source_text(el))

    def test_plain_verbs_without_a_form(self):
        segs = [t06.Segment(h, "", None, "", k, f, [("head", f, h)]) for h, k, f in
                [("waEada", "noun", None), ("waE~ada", "verb", 2), ("waEoda", "noun", None)]]
        self.assertEqual(t06.mark_plain_verbs(segs), 1)
        self.assertEqual([(s.kind, s.form) for s in segs], [("verb", 1), ("verb", 2), ("noun", None)])
        for noun in ("baEoda", "wafod", "waraqap", "kitaAob"):
            self.assertEqual(t06.mark_plain_verbs([t06.Segment(noun, "", None, "", heads=[("head", None, noun)])]), 0, noun)

    def test_a_word_listed_with_another_form(self):
        el = ET.fromstring('<entryFree><form><orth lang="ar">tajam~aEa</orth><itype type="conj">V</itype>, '
                           '<form><orth lang="ar">A_ijotamaEa</orth><itype type="conj">VIII</itype></form>'
                           '</form></entryFree>')
        self.assertEqual(t06.heading(el), ("verb", 5, [("head", 5, "tajam~aEa"), ("alt", 8, "A_ijotamaEa")]))


class Transliteration(unittest.TestCase):
    def renderer(self, root: str):
        return t06.Renderer(t05.Lane(t05.MAPPING), Counter(), Counter(), root, [None])

    def test_open_vowel_not_written(self):
        r = self.renderer("jEl")
        self.assertEqual(r.convert("jaEVla"), r.convert("jaEla"))
        self.assertEqual(r.convert("jaEVla")[1], set())

    def test_root_digits(self):
        self.assertEqual(self.renderer("lqy").convert("lay~a3a")[0], self.renderer("lqy").convert("lay~aya")[0])
        self.assertEqual(self.renderer("Arnb").convert("A^araAni4u")[0], self.renderer("Arnb").convert("A^araAnibu")[0])
        self.assertEqual(self.renderer("ktb").convert("x4")[1], {"4"})    # no fourth letter: reported, not guessed


if __name__ == "__main__":
    unittest.main()
