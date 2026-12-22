"""Tests for 05_lane_import.py, built from data/samples/ and a made-up file.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

import dict_text  # noqa: E402

t05 = common.load_script("05_lane_import.py")


def ar(*cps: int) -> str:
    return "".join(map(chr, cps))


class Mapping(unittest.TestCase):
    """data/reference/lane_transliteration.json, read from lane.pl."""

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(t05.MAPPING.read_text(encoding="utf-8"))
        cls.lane = t05.Lane(t05.MAPPING)

    def test_substitutions_in_parser_order(self):
        self.assertEqual([(s["from"], s["to"]) for s in self.doc["substitutions"]],
                         [("A@", "{"), ("A_", "I"), ("A^", "O"), ("y^", "}"), ("w^", "W")])

    def test_raw_parser_matches_recorded_checksum(self):
        path = common.RAW_DIR / self.doc["source"]["file"]
        if path.exists():  # data/raw is not in Git
            self.assertEqual(common.sha256_of(path), self.doc["source"]["sha256"])

    def test_convert(self):
        self.assertEqual(self.lane.convert("ktb")[0], ar(0x0643, 0x062A, 0x0628))
        self.assertEqual(self.lane.convert("A^ahol")[0], ar(0x0623, 0x064E, 0x0647, 0x0652, 0x0644))
        self.assertEqual(self.lane.convert("A@b")[0], ar(0x0671, 0x0628))
        self.assertEqual(self.lane.convert("saA='")[0], ar(0x0633, 0x064E, 0x0622, 0x0621))

    def test_root_digits(self):
        # 1a2u3a with root ktb -> katuba
        self.assertEqual(self.lane.convert("1a2u3a", "ktb")[0], self.lane.convert("katuba")[0])
        # 3 repeats the 2nd letter of a two-letter root
        self.assertEqual(self.lane.convert("1a2a3", "rb")[0], self.lane.convert("rabab")[0])

    def test_unconverted_reported(self):
        self.assertEqual(self.lane.convert("k?b")[1], {"?"})

    def test_root_variants(self):
        self.assertEqual(self.lane.root_variants("$Sw and $SY"), ([("$Sw", False), ("$SY", False)], True))
        self.assertEqual(self.lane.root_variants("(dmw or dmY)"), ([("dmw", False), ("dmY", False)], True))
        self.assertEqual(self.lane.root_variants("Quasi $dqm"), ([("$dqm", True)], True))
        self.assertEqual(self.lane.root_variants(" tr ")[1], True)
        self.assertFalse(self.lane.root_variants("$E.")[1])


class SampleRun(unittest.TestCase):
    """The samples (root ktb) written to a data/text folder."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        cls.dir = out / "text"
        with contextlib.redirect_stdout(io.StringIO()):
            cls.code = t05.run(common.SAMPLES_DIR, cls.dir, out / "r", partial=True)
            cls.again = t05.run(common.SAMPLES_DIR, cls.dir, out / "r", partial=True)
        cls.reports = out / "r"
        cls.entries = dict_text.read_csv(cls.dir / "entries.csv")
        cls.roots = dict_text.read_csv(cls.dir / "entry-roots.csv")
        cls.passages = dict_text.read_csv(cls.dir / "passages.csv")
        cls.texts = dict(r for f in sorted(cls.dir.glob("text-*.md"))
                         for r in dict_text.read_records(f.read_text(encoding="utf-8")))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts_and_rerun(self):
        self.assertEqual((self.code, self.again), (0, 0))                 # the same bytes again: no stop
        self.assertEqual(len(self.entries), 2)
        self.assertEqual(len(self.passages), 25)                          # 24 + 1 entryFree
        self.assertEqual(set(self.texts), {p["segment_id"] for p in self.passages})

    def test_entry_and_root(self):
        e = self.entries[0]
        self.assertEqual((e["entry_id"], e["root_key"], e["root_ar"], e["page"]),
                         ("1", "ktb", ar(0x0643, 0x062A, 0x0628), "2589"))
        self.assertEqual([(r["root_bw"], r["is_quasi"]) for r in self.roots if r["entry_id"] == "1"], [("ktb", "0")])

    def test_first_segment(self):
        p = self.passages[0]
        self.assertEqual((p["segment_id"], p["entry_id"], p["seq"], p["headword_bw"], p["itype"], p["source_ref"],
                          p["page"]), ("1", "1", "1", "katabahu", "1", "n36626", "2589"))

    def test_body_html_is_safe_and_traceable(self):
        body = self.texts["1"]
        self.assertIn('data-bw="katabahu"', body)
        self.assertIn('<span class="pb" data-page="2590"></span>', body)
        self.assertIn('<span class="sense" data-type="b" data-n="2">-b2-</span>', body)
        self.assertIn('<span class="star" data-bw="*" hidden></span>', body)
        self.assertIn(f'<span class="bar" hidden>{chr(0x2015)}</span>', body)   # kept, hidden (2026-12-23)
        for tag in ("<foreign", "<orth", "<entryFree", "<hi ", "<script"):
            self.assertNotIn(tag, body)

    def test_attribution_from_header(self):
        ed = json.loads((self.dir / "edition.json").read_text(encoding="utf-8"))
        self.assertIn("Perseus Digital Library", ed["dictionary"]["attribution"])
        self.assertEqual([s["file"] for s in ed["sources"]], ["k0.xml", "k1.xml"])

    def test_review_lists_marks(self):
        csv_text = (self.reports / "05_lane_review.csv").read_text(encoding="utf-8-sig")
        self.assertIn("mark A_,ktb,2590,n36626,A_isotamolaAhu", csv_text)

    def test_report_has_no_text(self):
        md = (self.reports / "05_lane_import.md").read_text(encoding="utf-8")
        self.assertFalse(any("\u0600" <= c <= "\u06FF" for c in md))


# A made-up root article in Perseus's shape: text before the first passage, a page break between
# passages, and a passage with a bar before its sense marker.
MADE_UP = """<?xml version="1.0" encoding="UTF-8"?>
<TEI.2><teiHeader><fileDesc><publicationStmt><availability><quote>Made up.</quote></availability>
</publicationStmt></fileDesc></teiHeader><text><body><div1 type="alphabetic letter" n="b"><head>b</head>
<div2 type="root" n="bxr"><head>bxr</head> Some words about <foreign lang="ar">bxr</foreign> first.
<pb n="7"/>
<entryFree id="n1" key="baxara" type="main"><form><itype>1</itype><orth lang="ar">baxara</orth></form>
it smoked. \u2015 -b2- Also, it steamed.</entryFree>
<pb n="8"/>
<entryFree id="n2" key="baxorN" type="main"><form><orth lang="ar">baxorN</orth></form> steam.</entryFree>
</div2>
<div2 type="root" n="bxs"><head>bxs</head> Only a note, and no passage.</div2>
</div1></body></text></TEI.2>
"""


class MadeUp(unittest.TestCase):
    """05 v2.0 on a made-up file: nothing of the text is left out, and pages turn between passages."""

    def build(self, xml: str, replace: bool = False, out: Path | None = None) -> tuple[int, Path]:
        raw = Path(self.tmp.name) / "raw"
        (raw / t05.LANE_DIR).mkdir(parents=True, exist_ok=True)
        (raw / t05.LANE_DIR / "b0.xml").write_text(xml, encoding="utf-8")
        out = out or Path(self.tmp.name) / "lane" / "perseus"
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            code = t05.run(raw, out, Path(self.tmp.name) / "r", partial=True, replace=replace)
        self.output = buf.getvalue()
        return code, out

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_text_outside_passages_kept_in_place(self):
        code, out = self.build(MADE_UP)
        self.assertEqual(code, 0, self.output)
        ps = dict_text.read_csv(out / "passages.csv")
        # entry 1: the text before n1 (a passage of its own, numbered after the entryFree), n1, n2
        self.assertEqual([(p["entry_id"], p["seq"], p["segment_id"], p["headword_bw"]) for p in ps],
                         [("1", "1", "3", ""), ("1", "2", "1", "baxara"), ("1", "3", "2", "baxorN"),
                          ("2", "1", "4", "")])
        texts = dict(dict_text.read_records((out / "text-01.md").read_text(encoding="utf-8")))
        self.assertIn("Some words about", texts["3"])
        self.assertIn("Only a note", texts["4"])

    def test_page_turns_between_passages(self):
        code, out = self.build(MADE_UP)
        pages = {p["segment_id"]: p["page"] for p in dict_text.read_csv(out / "passages.csv")}
        self.assertEqual((pages["3"], pages["1"], pages["2"]), ("6", "7", "8"))

    def test_bar_kept_hidden(self):
        code, out = self.build(MADE_UP)
        texts = dict(dict_text.read_records((out / "text-01.md").read_text(encoding="utf-8")))
        self.assertIn('<span class="bar" hidden>\u2015</span> <span class="sense" data-type="b" data-n="2">', texts["1"])

    def test_a_changed_text_is_noticed(self):
        """The proof compares what would be stored with the source: a passage that lost text stops the
        run. (Simulated: the renderer drops one word, as v1 dropped the bar.)"""
        orig = t05.Renderer.text

        def lossy(self, s):
            return orig(self, (s or "").replace("steamed", ""))
        t05.Renderer.text = lossy
        try:
            code, out = self.build(MADE_UP)
        finally:
            t05.Renderer.text = orig
        self.assertEqual(code, 1)
        self.assertIn("not the source's text", self.output)
        self.assertFalse(out.exists())                                    # nothing written

    def correct(self, out: Path, sid: str, old: str, new: str, listed: bool, import_sha: str = "") -> Path:
        """A correction as the app makes it: the text in data/text, and (if listed) a row in the list."""
        f = out / "text-01.md"
        recs = dict_text.read_records(f.read_text(encoding="utf-8"))
        f.write_text(dict_text.write_records([(k, t.replace(old, new) if k == sid else t) for k, t in recs]),
                     encoding="utf-8", newline="\n")
        if listed:
            row = {"edition_id": "perseus", "at": sid, "note": "", "date": "2026-12-23", "kind": "corrected",
                   "import_sha256": import_sha}
            dict_text.corrections_path(out).write_bytes(dict_text.csv_bytes(dict_text.CORRECTIONS_FIELDS, [row]))
        return f

    def test_an_empty_corrections_list_beside_the_edition(self):
        code, out = self.build(MADE_UP)
        self.assertEqual(code, 0, self.output)
        self.assertEqual((out.parent / "corrections.csv").read_text(encoding="utf-8"),
                         ",".join(dict_text.CORRECTIONS_FIELDS) + "\n")

    def test_an_unlisted_difference_stops_it(self):
        code, out = self.build(MADE_UP)
        f = self.correct(out, "2", "steam.", "steam (by hand).", listed=False)
        code, _ = self.build(MADE_UP, out=out)
        self.assertEqual(code, 1)
        self.assertIn("not in corrections.csv", self.output)
        self.assertIn("by hand", f.read_text(encoding="utf-8"))           # nothing written
        code, _ = self.build(MADE_UP, replace=True, out=out)              # only with the user's yes
        self.assertEqual(code, 0)
        self.assertNotIn("by hand", f.read_text(encoding="utf-8"))

    def test_a_listed_correction_is_kept_even_with_replace(self):
        code, out = self.build(MADE_UP)
        imported = dict(dict_text.read_records((out / "text-01.md").read_text(encoding="utf-8")))["2"]
        f = self.correct(out, "2", "steam.", "steam (corrected).", listed=True, import_sha=dict_text.sha256(imported))
        for replace in (False, True):
            code, _ = self.build(MADE_UP, replace=replace, out=out)
            self.assertEqual(code, 0, self.output)
            self.assertIn("corrected", f.read_text(encoding="utf-8"))
        self.assertRegex(self.output, r"1  corrections: passages corrected by the user")
        self.assertRegex(self.output, r"0  corrections: the import changed under a correction")

    def test_the_import_changing_under_a_correction_is_counted(self):
        code, out = self.build(MADE_UP)
        self.correct(out, "2", "steam.", "steam (corrected).", listed=True, import_sha="0" * 64)
        code, _ = self.build(MADE_UP, out=out)
        self.assertEqual(code, 0, self.output)
        self.assertRegex(self.output, r"1  corrections: the import changed under a correction")

    def test_a_listed_passage_that_is_not_there_stops_it(self):
        code, out = self.build(MADE_UP)
        self.correct(out, "99", "", "", listed=True)
        code, _ = self.build(MADE_UP, replace=True, out=out)
        self.assertEqual(code, 1)
        self.assertIn("passage 99 is not in data/text", self.output)

if __name__ == "__main__":
    unittest.main()
