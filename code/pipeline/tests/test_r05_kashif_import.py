"""Tests for r05_kashif_import.py: JK's page markers written as ours, the cuts, the records per
volume, the proof and the corrections check. The text is made up (letters as escapes), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r05_kashif_import*"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r05_kashif_import as r05  # noqa: E402
from hc_import import read_records  # noqa: E402

A, B, D, M, N, H = "\u0627", "\u0628", "\u062F", "\u0645", "\u0646", "\u0647"
W1, W2, W3 = A + B + D, M + N + H, D + A + M

RAW = ("######OpenITI#\n#META#Header#End#\n\n"
       f"# | {W1} {W2}\n# {W3} {W1}\n~~{W2} PageV01P187\n"           # the preface, p. 187
       f"# | 1 ( {W1} )\n# 1 {W2} {W3}\n~~{W1} PageV01P189\n"         # a heading and entry 1, p. 189
       f"# {W3} {W2} 1\n# 2 {W1} ms001\n# PageV01P190\n"             # a cross-reference, entry 2, page 190 ends
       f"# 2 {W2}\n~~{W3} | {W1} PageV02P005\n"                        # 2 again, p. 2:5
       f"# 4 {W3} PageV02P006 ms002\n")                                # entry 4, the end of the book


class Pages(unittest.TestCase):
    def test_the_text_starts_after_the_header(self):
        self.assertTrue(r05.jk_text(RAW).startswith("# | "))

    def test_jk_s_markers_become_ours(self):
        text = r05.jk_text(RAW)
        self.assertEqual(r05.jk_pages(text), ["1:187", "1:189", "1:190", "2:5", "2:6"])
        ours = r05.with_our_markers(text)
        self.assertTrue(ours.startswith('<page n="1:187"/># | '))
        self.assertIn(f'{W2} <page n="1:189"/>\n', ours)            # where p. 187 ends, p. 189 begins
        self.assertTrue(ours.endswith(f"# 4 {W3}  ms002\n"))         # the end of the book: no marker
        self.assertEqual(r05.OUR_MARK.findall(ours), r05.jk_pages(text))

    def test_a_page_out_of_order_is_noted_and_left_out_of_the_last_page(self):
        text = f'<page n="1:187"/># {W1} <page n="1:1"/> {W2} <page n="1:189"/>\n# 1 {W3} <page n="1:190"/> {W1}\n'
        recs = r05.segments(text, r05.cuts(text))
        self.assertEqual([r["place"] for r in recs], ["intro", "1"])
        self.assertEqual(r05.out_of_order(recs), ["intro"])
        self.assertEqual(r05.last_pages(recs), ["1:187", "1:190"])

    def test_page_gaps(self):
        self.assertEqual(r05.page_gaps(["1:187", "1:1", "1:189", "1:191", "2:5", "2:7"]),
                         ["1:1 after 1:187", "1:188", "1:190", "2:6"])


class Cuts(unittest.TestCase):
    def setUp(self):
        self.text = r05.jk_text(RAW)
        self.ours = r05.with_our_markers(self.text)

    def test_places_and_pages(self):
        cs = r05.cuts(self.ours)
        self.assertEqual([(c["place"], c["page"]) for c in cs],
                         [("head:1:189", "1:189"), ("1", "1:189"), ("ref:1:1", "1:190"), ("2", "1:190"),
                          ("2-2", "2:5"), ("4", "2:6")])
        self.assertEqual(cs[4]["notes"], ["number printed again"])

    def test_a_line_before_the_first_entry_is_not_a_cross_reference(self):
        recs = r05.segments(self.ours, r05.cuts(self.ours))
        self.assertEqual(recs[0]["place"], "intro")
        self.assertIn(f"# {W3} {W1}", recs[0]["text"])

    def test_a_line_without_letters_cuts_nothing(self):
        recs = r05.segments(self.ours, r05.cuts(self.ours))
        two = next(r for r in recs if r["place"] == "2")
        self.assertEqual(two["text"], f'# 2 {W1} ms001\n# <page n="2:5"/>\n')

    def test_a_record_s_pages_are_those_of_its_first_and_last_letters(self):
        recs = r05.segments(self.ours, r05.cuts(self.ours))
        last = dict(zip([r["place"] for r in recs], r05.last_pages(recs)))
        self.assertEqual(last["1"], "1:189")       # its text ends with the marker that begins p. 190
        self.assertEqual(last["2"], "1:190")       # a line with only a marker adds no page
        self.assertEqual(last["2-2"], "2:5")
        text = f'# {W1} <page n="1:5"/>\n# 3 {W2}\n# <page n="1:6"/> {W3}\n'
        refs = r05.cuts(text)
        self.assertEqual([(c["place"], c["page"]) for c in refs], [("3", "1:5"), ("ref:3:1", "1:6")])

    def test_the_proof(self):
        counts = Counter()
        with tempfile.TemporaryDirectory() as tmp:
            files, facts = r05.build(RAW, Path(tmp) / "b" / "e", False, counts)
        self.assertEqual(sorted(files), ["entries.csv", "vol-01.md", "vol-02.md"])
        contents = {k: v.decode("utf-8") for k, v in files.items() if k.endswith(".md")}
        self.assertEqual(r05.prove(self.text, contents), [])
        self.assertEqual([p for p, _ in read_records(contents["vol-02.md"])], ["2-2", "4"])
        self.assertEqual(facts["numbers_missing"], [3])
        self.assertEqual(facts["numbers_printed_again"], ["2-2"])
        changed = {**contents, "vol-02.md": contents["vol-02.md"].replace(W3, W1)}
        self.assertTrue(r05.prove(self.text, changed))


class Corrections(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "book" / "ed-1"

    def tearDown(self):
        self.tmp.cleanup()

    def run_build(self, replace=False):
        files, _ = r05.build(RAW, self.out, replace, Counter())
        return r05.write_files(self.out, files, replace, r05.OWN_FILES)

    def test_first_run_then_unchanged(self):
        self.assertEqual(self.run_build(), "written")
        self.assertEqual(self.run_build(), "unchanged")

    def test_an_unlisted_difference_stops_and_a_listed_one_is_kept(self):
        self.run_build()
        vol = self.out / "vol-01.md"
        recs = [(k, t.replace(W2, W1) if k == "1" else t) for k, t in read_records(vol.read_text(encoding="utf-8"))]
        vol.write_bytes(r05.write_records(recs).encode("utf-8"))
        with self.assertRaises(SystemExit):
            self.run_build()
        rows = ",".join(r05.CORRECTIONS_FIELDS) + "\ned-1,1,,2026-12-23,corrected,\n"
        r05.corrections_path(self.out).write_bytes(rows.encode("utf-8"))
        self.assertEqual(self.run_build(), "unchanged")


if __name__ == "__main__":
    unittest.main()
