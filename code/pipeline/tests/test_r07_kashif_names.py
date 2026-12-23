"""Tests for r07_kashif_names.py: an al-Kashif entry read into its name, teachers, students and facts;
a cross-reference's forms and the number it points to. The entries are made up (written in
Buckwalter and turned into Arabic letters), never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r07_kashif_names*"
"""

from __future__ import annotations

import csv
import io
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import r07_kashif_names as r07  # noqa: E402
from hc_import import write_records  # noqa: E402


def ws(bw: str) -> list[str]:
    """Words from Buckwalter, digits kept."""
    return [w if w.isdigit() else r07.one(w) for w in bw.split()]


def text(bw: str) -> str:
    return " ".join(ws(bw))


class Entry(unittest.TestCase):
    def test_a_typical_entry(self):
        e = r07.read_entry(ws("zyd bn Emrw Albsry En xAld wEbd Allh bn bkr wEn qys wEnh AbnA wjmAEp wwvqh wsEd "
                              "vqp mAt 120 d s"), Counter())
        self.assertEqual(e["name"], ws("zyd bn Emrw Albsry"))
        self.assertEqual(e["teachers"], [text("xAld"), text("Ebd Allh bn bkr"), text("qys")])
        self.assertEqual(e["students"], [text("AbnA"), text("sEd")])      # a filler and an aside left out
        self.assertEqual((e["grade"], e["death"], e["books_text"]), (text("vqp"), text("mAt 120"), text("d s")))
        self.assertEqual(r07.books_of(e["books_text"]), "d s")

    def test_a_companion_has_students_only(self):
        e = r07.read_entry(ws("Emrw bn zyd lh SHbp Enh xAld wbkr E"))
        self.assertEqual((e["name"], e["teachers"]), (ws("Emrw bn zyd"), []))
        self.assertEqual(e["students"], [text("xAld"), text("bkr")])
        self.assertEqual(e["books_text"], text("E"))

    def test_a_woman_s_students(self):
        e = r07.read_entry(ws("hnd bnt zyd En >byhA wEnhA Abnhm q"))
        self.assertEqual((e["teachers"], e["students"]), ([text(">byhA")], [text("Abnhm")]))

    def test_a_name_that_is_also_a_grade_word(self):
        e = r07.read_entry(ws("kvyr bn zyd En xAld wEnh SAlH bn bkr vqp q"))
        self.assertEqual(e["name"], ws("kvyr bn zyd"))
        self.assertEqual(e["students"], [text("SAlH bn bkr")])

    def test_names_that_start_with_waw(self):
        e = r07.read_entry(ws("zyd En wkyE wAbn whb wEnh ywns wwkyE d"))
        self.assertEqual(e["teachers"], [text("wkyE"), text("Abn whb")])
        self.assertEqual(e["students"], [text("ywns"), text("wkyE")])

    def test_the_eulogy_names_no_one(self):
        e = r07.read_entry(ws("zyd En Alnby SlY Allh Elyh wslm wEnh bkr d"))
        self.assertEqual(e["teachers"], [text("Alnby")])

    def test_a_list_ends_at_a_grade_before_al_hadith(self):
        e = r07.read_entry(ws("zyd En bkr wEnh xAld SAlH AlHdyv t"))
        self.assertEqual((e["students"], e["grade"]), ([text("xAld")], text("SAlH AlHdyv")))

    def test_a_title_and_another_form_stay_in_the_name(self):
        e = r07.read_entry(ws("bkr bn zyd Al<mAm >bw xAld wqyl bkyr En qys wEnh ywns d"))
        self.assertEqual(e["name"], ws("bkr bn zyd Al<mAm >bw xAld wqyl bkyr"))
        self.assertEqual([p for p, k, _ in r07.entry_names(e["name"]) if k == "name"], ["head", "alt"])
        self.assertIn(("head", "kunya", text(">bw xAld")), r07.entry_names(e["name"]))

    def test_no_symbols_no_books(self):
        e = r07.read_entry(ws("zyd En bkr wEnh xAld"))
        self.assertEqual((e["students"], e["books_text"]), ([text("xAld")], ""))


class Ref(unittest.TestCase):
    def test_a_cross_reference(self):
        got = r07.ref_names(ws("Em zyd hw xAld bn bkr 512"))
        self.assertEqual([(p, k) for p, k, _ in got if k in ("name", "see")], [("ref", "name"), ("alt", "name"),
                                                                              ("ref", "see")])
        self.assertEqual(got[-1][2], "512")

    def test_an_unnumbered_entry_without_a_number(self):
        got = r07.ref_names(ws("hnd En bED >zwAj Alnby s"))
        self.assertEqual(got[0], ("ref", "name", text("hnd")))
        self.assertNotIn("see", [k for _, k, _ in got])


class Build(unittest.TestCase):
    def test_the_lists(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            recs = [("intro", "# " + text("bsm Allh") + "\n"),
                    ("1", "# 1 " + text("zyd bn Emrw En xAld wbkr") + "\n~~" + text("wEnh qys vqp d") + "\n"),
                    ("ref:1:1", "# " + text("Abn Emrw hw zyd") + " 1\n")]
            (folder / "vol-01.md").write_text(write_records(recs), encoding="utf-8")
            rows = "seq,key,place,kind,number,page,last_page,heads,note,file\n" + "".join(
                f"{n},e:{p},{p},{k},{num},1:1,1:1,,,vol-01.md\n"
                for n, (p, k, num) in enumerate((("intro", "intro", ""), ("1", "entry", "1"),
                                                  ("ref:1:1", "ref", "")), 1))
            (folder / "entries.csv").write_text(rows, encoding="utf-8")
            counts = Counter()
            files = r07.build(folder, counts)
        read = {k: list(csv.DictReader(io.StringIO(v.decode("utf-8")))) for k, v in files.items()}
        self.assertEqual([r["text"] for r in read["teachers.csv"]], [text("xAld"), text("bkr")])
        self.assertEqual([(r["place"], r["n"], r["text"]) for r in read["students.csv"]], [("1", "1", text("qys"))])
        self.assertEqual(read["students.csv"][0]["match"], text("qys"))
        self.assertEqual([(r["grade"], r["books"]) for r in read["facts.csv"]], [(text("vqp"), "d")])
        see = [r for r in read["names.csv"] if r["kind"] == "see"]
        self.assertEqual([(r["place"], r["text"], r["match"]) for r in see], [("ref:1:1", "1", "1")])
        self.assertEqual(counts["entry: with teachers"], 1)


if __name__ == "__main__":
    unittest.main()
