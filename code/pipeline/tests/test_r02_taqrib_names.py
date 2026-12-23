"""Tests for r02_taqrib_names.py: an entry's words, where the name ends, its name forms and facts, and the
lists written once. The entries are made up (written in Buckwalter, turned into Arabic by r02.one),
never the book's.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_r02_taqrib_names*"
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

import r01_taqrib_import as r01  # noqa: E402
import r02_taqrib_names as r02  # noqa: E402
from dict_text import csv_bytes, write_files  # noqa: E402
from hc_import import write_records  # noqa: E402


def ar(text: str) -> str:
    """Made-up Arabic from Buckwalter, word by word."""
    return " ".join(r02.one(w) for w in text.split())


def words(text: str) -> list[str]:
    return ar(text).split()


def names(text: str, kind: str = "entry") -> list[tuple[str, str, str]]:
    """(part, kind, Buckwalter-free Arabic) without the whole-name rows."""
    return [x for x in r02.entry_names(words(text), kind) if x[1] != "name"]


def got(text: str, kind: str = "entry") -> list[tuple[str, str, str]]:
    return names(text, kind)


def want(*rows: tuple[str, str, str]) -> list[tuple[str, str, str]]:
    return [(p, k, ar(t)) for p, k, t in rows]


class Words(unittest.TestCase):
    def test_marks_tags_number_and_brackets_left_out(self):
        text = ('<span data-type="title" id=toc-3>' + ar("bAb") + '</span>' + "12- " + ar("nAfl bn") +
                ' <page n="40"/>' + ar("smrd") + " [" + ar("zyAdp") + "] " + ar("vqp") + ".")
        self.assertEqual(r02.words_of(text), words("nAfl bn smrd vqp"))

    def test_a_bracketed_entry(self):
        self.assertEqual(r02.words_of("[7- " + ar("nAfl vqp") + "]"), words("nAfl vqp"))


class NameEnd(unittest.TestCase):
    def test_grade_generation_death(self):
        self.assertEqual(r02.name_end(words("nAfl bn smrd vqp mn AlvAlvp")), 3)
        self.assertEqual(r02.name_end(words("nAfl bn smrd mn AlvAlvp")), 3)
        self.assertEqual(r02.name_end(words("nAfl bn smrd mAt snp")), 3)
        self.assertEqual(r02.name_end(words("nAfl bn smrd")), 3)

    def test_a_grade_word_that_names_someone(self):
        # Kathir as an ism and after ibn; "min" not before a generation is part of the name
        self.assertEqual(r02.name_end(words("kvyr bn smrd vqp")), 3)
        self.assertEqual(r02.name_end(words("nAfl bn kvyr Sdwq")), 3)
        self.assertEqual(r02.name_end(words("nAfl mn wld smrd vqp")), 4)


class Forms(unittest.TestCase):
    def test_a_full_heading(self):
        self.assertEqual(got("nAfl bn smrd bn >by xndl Al>zdy >bw bkr AlbSry nzyl bgdAd vqp"), want(
            ("head", "ism", "nAfl"), ("head", "nasab", "bn smrd"), ("head", "nasab", "bn >by xndl"),
            ("head", "nisba", "Al>zdy"), ("head", "kunya", ">bw bkr"), ("head", "nisba", "AlbSry"),
            ("head", "nazil", "bgdAd")))

    def test_the_whole_name_row_and_its_match(self):
        rows = r02.entry_names(words("nAfl bn smrd bftH Almhmlp vqp"), "entry")
        self.assertEqual(rows[0], ("head", "name", ar("nAfl bn smrd bftH Almhmlp")))
        self.assertEqual("".join(r02.letters(w) for w in ar("nAfl bn smrd").split()), ar("nAflbnsmrd"))

    def test_spelling_notes_are_skipped(self):
        self.assertEqual(got("smrd bftH Almhmlp wskwn AlmEjmp Al>zdy mSgr vqp"), want(
            ("head", "ism", "smrd"), ("head", "nisba", "Al>zdy")))

    def test_compound_names(self):
        self.assertEqual(got("Ebd Allh bn Ebyd Allh vqp"), want(
            ("head", "ism", "Ebd Allh"), ("head", "nasab", "bn Ebyd Allh")))

    def test_an_ism_with_al(self):
        self.assertEqual(got("AlHArv bn smrd AlTwyl vqp"), want(
            ("head", "ism", "AlHArv"), ("head", "nasab", "bn smrd"), ("head", "laqab", "AlTwyl")))

    def test_a_nisba_without_al_but_not_a_name_in_iya(self):
        self.assertEqual(got("nAfl bn mEAwyp kwfy vqp"), want(
            ("head", "ism", "nAfl"), ("head", "nasab", "bn mEAwyp"), ("head", "nisba", "kwfy")))
        self.assertEqual(got("nAfl wqyl mEAwyp vqp"), want(("head", "ism", "nAfl"), ("alt", "ism", "mEAwyp")))

    def test_other_forms(self):
        self.assertEqual(got("nAfl bn smrd wyqAl bn xndl wqyl Asmh zyd vqp"), want(
            ("head", "ism", "nAfl"), ("head", "nasab", "bn smrd"), ("alt", "nasab", "bn xndl"),
            ("alt", "ism", "zyd")))

    def test_kunya_first_then_his_ism(self):
        self.assertEqual(got(">bw bkr Al>zdy smrd bn xndl tqdm", "ref"), want(
            ("ref", "kunya", ">bw bkr"), ("ref", "nisba", "Al>zdy"), ("ref", "ism", "smrd"),
            ("ref", "nasab", "bn xndl")))

    def test_kunya_after_a_verb(self):
        self.assertEqual(got("nAfl yknY >bA bkr vqp"), want(("head", "ism", "nAfl"), ("head", "kunya", ">bA bkr")))

    def test_clients_and_allies(self):
        self.assertEqual(got("nAfl Al>zdy mwlAhm >bw bkr vqp"), want(
            ("head", "ism", "nAfl"), ("head", "nisba", "Al>zdy"), ("head", "kunya", ">bw bkr")))
        self.assertEqual(got(">bw bkr mwlY Abn xndl Al>zdy vqp"), want(
            ("head", "kunya", ">bw bkr"), ("head", "mawla", "Abn xndl"), ("head", "nisba", "Al>zdy")))
        self.assertEqual(got("nAfl Hlyf bny smrd vqp"), want(("head", "ism", "nAfl"), ("head", "halif", "bny")))

    def test_kin_and_relations(self):
        self.assertEqual(got("nAfl Abn >xy smrd vqp"), want(("head", "ism", "nAfl"), ("head", "nasab", "Abn >xy smrd")))
        self.assertEqual(got("nAfl >xw smrd bn xndl Al>zdy vqp"), want(("head", "ism", "nAfl"), ("head", "nisba", "Al>zdy")))

    def test_laqab_and_origin(self):
        self.assertEqual(got("nAfl lqbh bTyx >Slh mn bgdAd vqp"), want(
            ("head", "ism", "nAfl"), ("head", "laqab", "bTyx"), ("head", "asl", "bgdAd")))
        self.assertEqual(got("nAfl AlmErwf bAlTwyl vqp"), want(("head", "ism", "nAfl"), ("head", "laqab", "AlTwyl")))

    def test_cross_references(self):
        self.assertEqual(got("Al>Erj hw smrd bn xndl", "ref"), want(
            ("ref", "laqab", "Al>Erj"), ("alt", "ism", "smrd"), ("alt", "nasab", "bn xndl")))
        self.assertEqual(got("AlHArv bn smrd hw nAfl", "ref"), want(
            ("ref", "ism", "AlHArv"), ("ref", "nasab", "bn smrd"), ("alt", "ism", "nAfl")))
        self.assertEqual(got("Abn xndl Asmh nAfl", "ref"), want(("ref", "nasab", "Abn xndl"), ("alt", "ism", "nAfl")))


class Facts(unittest.TestCase):
    def test_grade_generation_death_books(self):
        f = r02.entry_facts(words("nAfl bn smrd Sdwq yxTY' mn AlvAlvp mAt snp xms x m d"))
        self.assertEqual(f, {"grade": ar("Sdwq yxTY'"), "tabaqa": 3, "tabaqa_text": ar("mn AlvAlvp"),
                             "death": ar("mAt snp xms"), "books": "x m d", "books_text": ar("x m d")})

    def test_generations_with_ten_and_parts(self):
        self.assertEqual(r02.entry_facts(words("nAfl vqp mn AlvAnyp E$rp s"))["tabaqa"], 12)
        self.assertEqual(r02.entry_facts(words("nAfl vqp mn AlHAdyp E$rp s"))["tabaqa"], 11)
        self.assertEqual(r02.entry_facts(words("nAfl vqp mn kbAr AlvAlvp s"))["tabaqa"], 3)

    def test_symbols(self):
        self.assertEqual(r02.entry_facts(words("nAfl vqp mn AlvAlvp m") + ["\u0664"])["books"], "m 4")
        self.assertEqual(r02.entry_facts(words("nAfl vqp mn AlvAlvp tmyyz"))["books"], "tmyyz")
        self.assertEqual(r02.entry_facts(words("nAfl vqp mn AlvAlvp bx d tm sy"))["books"], "bx d tm sy")
        self.assertEqual(r02.entry_facts(words("nAfl vqp kmA sy>ty"))["books"], "")

    def test_no_generation(self):
        f = r02.entry_facts(words("nAfl SHAby mAt snp xms E"))
        self.assertEqual((f["grade"], f["tabaqa"], f["death"], f["books"]), (ar("SHAby"), "", ar("mAt snp xms"), "E"))


class Lists(unittest.TestCase):
    def folder(self, tmp: str) -> Path:
        out = Path(tmp)
        records = [("intro", ar("mqdmp")), ("1", "1- " + ar("nAfl bn smrd vqp mn AlvAlvp d")),
                   ("ref:1:1", "[] " + ar("Abn smrd hw nAfl"))]
        (out / r01.FILE).write_bytes(write_records(records).encode("utf-8"))
        rows = [{"seq": n, "key": f"b:e:{p}", "place": p, "kind": k, "number": "", "page": 1, "last_page": 1,
                 "heads": "", "note": "", "file": r01.FILE}
                for n, (p, k) in enumerate((("intro", "intro"), ("1", "entry"), ("ref:1:1", "ref")), 1)]
        (out / "entries.csv").write_bytes(csv_bytes(r01.ENTRY_FIELDS, rows))
        return out

    def test_lists_then_unchanged_then_a_difference_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.folder(tmp)
            files = r02.build(out, Counter())
            names_rows = list(csv.DictReader(io.StringIO(files["names.csv"].decode("utf-8"))))
            self.assertEqual([(x["place"], x["part"], x["kind"]) for x in names_rows], [
                ("1", "head", "name"), ("1", "head", "ism"), ("1", "head", "nasab"),
                ("ref:1:1", "ref", "name"), ("ref:1:1", "ref", "nasab"),
                ("ref:1:1", "alt", "name"), ("ref:1:1", "alt", "ism")])
            self.assertEqual(names_rows[2]["match"], ar("bnsmrd"))
            facts = list(csv.DictReader(io.StringIO(files["facts.csv"].decode("utf-8"))))
            self.assertEqual([(x["place"], x["tabaqa"], x["books"]) for x in facts], [("1", "3", "d")])
            self.assertEqual(write_files(out, files, False, r02.OWN_FILES), "written")
            self.assertEqual(write_files(out, r02.build(out, Counter()), False, r02.OWN_FILES), "unchanged")
            (out / "names.csv").write_bytes(files["names.csv"] + b"checked\n")
            with self.assertRaises(SystemExit):
                write_files(out, r02.build(out, Counter()), False, r02.OWN_FILES)


class Buckwalter(unittest.TestCase):
    def test_madda_and_unknown(self):
        self.assertEqual(r02.one("|xr"), "\u0622\u062e\u0631")
        with self.assertRaises(ValueError):
            r02.one("a?b")


if __name__ == "__main__":
    unittest.main()
