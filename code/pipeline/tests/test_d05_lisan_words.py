"""Tests for d05_lisan_words.py: where Lisan explains a word, on made-up entries (Buckwalter turned
into Arabic: no source text), and the guarded writing of words.csv.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_d05*"
"""

from __future__ import annotations

import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import d05_lisan_words as d  # noqa: E402
from arabic import from_buckwalter  # noqa: E402

PUNCT = {",": "\u060C", ";": "\u061B"}


def A(s: str) -> str:
    """Made-up Arabic from Buckwalter; spaces, colons, full stops, newlines and ' ... ' kept, commas
    and semicolons made Arabic."""
    out = []
    for t in re.split(r"([ :.,;\n]+)", s):
        out.append(from_buckwalter(t)[0] if t and t[0] not in " :.,;\n" else "".join(PUNCT.get(c, c) for c in t))
    return "".join(out)


class Place(unittest.TestCase):
    def place(self, text: str, lemma: str, pos: str = "N", root: str = "") -> tuple[str, str] | None:
        p = d.place_of(A(text), A(lemma), pos, A(root))
        return None if p is None else (p[1], p[2])

    def test_head_after_the_heading(self):
        # the heading (bare root and a colon) names the root; the word's own clause comes after
        text = "Elm: AlEilomu naqiyDu Aljaholi.\nwAlEilomu: AlmaEorifapu."
        self.assertEqual(self.place(text, "Eilom"), (A("wAlEilomu"), "head"))

    def test_verb_with_its_imperfect(self):
        text = "qwm: qaAla Alra~julu,\nqaAma yaquwmu qiyaAmFA."
        self.assertEqual(self.place(text, "qaAma", "V", "q w m"), (A("qaAma"), "verb"))

    def test_a_verb_with_the_article_is_not_it(self):
        text = "qwm: AlqaAmu: Al$~ay'u."
        self.assertIsNone(self.place(text, "qaAma", "V", "q w m"))

    def test_poetry_and_quotations_are_skipped(self):
        text = ("Elm: qaAla Al$~aAEiru:\nwalAlEilomu: nuwrN ... wAljaholu Zuloma.\n"
                "wafiy AloHadiyvi:\nAlEilomu: xayorN\n; yuriydu.\nwAlEilomu: AlmaEorifapu.")
        self.assertEqual(d.place_of(A(text), A("Eilom"))[0], A(text).rindex(A("wAlEilomu")))

    def test_not_after_fi(self):
        text = "Elm: wanaZara fiy AlEilomi: kadaA."
        self.assertIsNone(self.place(text, "Eilom"))

    def test_a_word_of_saying_bringing_a_quotation(self):
        text = "qwl: qaAla: kalaAmN.\nqaAla yaquwlu qawolFA."
        self.assertEqual(self.place(text, "qaAla", "V", "q w l"), (A("qaAla"), "verb"))
        self.assertEqual(d.place_of(A(text), A("qaAla"), "V", A("q w l"))[0], A(text).rindex(A("qaAla")))

    def test_vowels_against_the_lemma(self):
        # Ealima (a verb) is not Eilom: the first letter's vowels differ
        self.assertIsNone(self.place("Elm: AlEilomu: AlmaEorifapu.", "Ealima", "V", "E l m"))

    def test_occurrence(self):
        self.assertEqual(d.occurrence("ab ab ab", 6, "ab"), 3)
        self.assertEqual(d.occurrence("ab ab ab", 0, "ab"), 1)

    def test_usual_spelling(self):
        self.assertEqual(d.usual_spelling(A("quro'aAn")), A("quro").replace(A("o"), A("o") + "\u0622") + A("n"))
        self.assertEqual(d.usual_spelling(A("ra'aA")), A("ra>aY"))


class Fixes(unittest.TestCase):
    """v1.1's four rules, and 1.0's places when they are off."""

    def place(self, text: str, lemma: str, pos: str = "N", fixes: bool = True) -> tuple[str, str] | None:
        p = d.place_of(A(text), A(lemma), pos, "", fixes)
        return None if p is None else (p[1], p[2])

    def at(self, text: str, lemma: str, pos: str = "N", fixes: bool = True) -> int:
        return d.place_of(A(text), A(lemma), pos, "", fixes)[0]

    def test_a_name_is_tried_last(self):
        text = "Elm: wAlEilomu: Aisomu rajulK.\nwAlEilomu: AlmaEorifapu."
        self.assertEqual(self.at(text, "Eilom"), A(text).rindex(A("wAlEilomu")))
        self.assertEqual(self.place(text, "Eilom")[1], "head")
        self.assertEqual(self.at(text, "Eilom", fixes=False), A(text).index(A("wAlEilomu")))
        self.assertEqual(self.at(text, "Eilom", pos="PN"), A(text).index(A("wAlEilomu")))  # a proper noun: kept
        self.assertEqual(self.place("Elm: wAlEilomu: Aisomu rajulK.", "Eilom"), (A("wAlEilomu"), "name"))

    def test_what_is_a_name(self):
        def name(meaning: str) -> bool:
            text = A("Elm: wAlEilomu: " + meaning)
            return d.is_name(text, text.index(":", 6))
        self.assertTrue(name("Aisomu rajulK."))
        self.assertTrue(name("Aisom."))
        self.assertTrue(name("mawoDiEN biAlbaAdiyapi."))
        self.assertTrue(name("laqabN."))
        self.assertFalse(name("Aisomu likul~i $ayo'K."))     # ism li-: a meaning
        self.assertFalse(name("mawoDiEu Alsuju_wdi."))       # the place of ...: a meaning
        self.assertFalse(name("AlmaEorifapu."))

    def test_the_vowelled_root_label(self):
        text = "Eilom: kadaA.\nwAlEilomu: AlmaEorifapu."
        self.assertEqual(self.place(text, "Eilom"), (A("wAlEilomu"), "head"))
        self.assertEqual(self.place(text, "Eilom", fixes=False), (A("Eilom"), "head"))

    def test_a_noun_is_not_placed_at_a_perfect_verb(self):
        text = "qwE: qaAEa: maAla.\nwAlqaAEu: AlmikoyaAlu."
        self.assertEqual(self.place(text, "qaAE"), (A("wAlqaAEu"), "head"))
        self.assertEqual(self.place(text, "qaAE", fixes=False), (A("qaAEa"), "head"))
        self.assertEqual(self.place(text, "qaAE", pos="LOC"), (A("qaAEa"), "head"))  # an adverb: kept
        self.assertEqual(self.place("End: Einoda: kadaA.", "Einod"), (A("Einoda"), "head"))  # built on a fatha
        # a genitive with the article after it: a construct, not a verb
        self.assertEqual(self.place("qwE: qaAEa Alqawomi: jamaAEatuhumo.", "qaAE"), (A("qaAEa"), "head"))
        self.assertTrue(d.perfect_like(A("qaAEa")))
        self.assertFalse(d.perfect_like(A("qaAEapa")))  # ta marbuta
        self.assertFalse(d.perfect_like(A("qaAEFA")))   # tanween
        self.assertFalse(d.perfect_like(A("AlqaAEa")))  # the article

    def test_the_dagger_alif_read_as_an_alif_first(self):
        records = [("mlk", A("mlk: wAlmaliku: Alsul~oTaAnu.\nwAlmaAliku: Alra~ab~u."))]
        text = records[0][1]
        hit = d.choose(records, A("ma`lik"))
        self.assertEqual((hit[0], hit[1], hit[3]), ("mlk", text.index(A("wAlmaAliku")), "head"))
        self.assertEqual(d.choose(records, A("ma`lik"), fixes=False)[1], text.index(A("wAlmaliku")))
        # the reading without it, when the alif reading has no reliable place
        records = [("mlk", A("mlk: wAlmaliku: Alsul~oTaAnu."))]
        self.assertEqual(d.choose(records, A("ma`lik"))[1], records[0][1].index(A("wAlmaliku")))


class Run(unittest.TestCase):
    def db(self, tmp: Path) -> Path:
        path = tmp / "c.sqlite"
        con = sqlite3.connect(path)
        con.executescript("""
            CREATE TABLE morph (segment_type TEXT, root_bw TEXT, lemma_bw TEXT, pos TEXT);
            CREATE TABLE lemma (lemma_bw TEXT, lemma_ar TEXT);
            CREATE TABLE root (root_bw TEXT, root_ar TEXT);
            CREATE TABLE hadith_morph (segment_type TEXT, root_bw TEXT, lemma_ar TEXT, pos TEXT, root_ar TEXT);
            CREATE TABLE lisan_root_link (root_bw TEXT, rank INT, place TEXT, rule TEXT);
            CREATE TABLE lisan_record (place TEXT, text TEXT);
        """)
        for lemma, root, pos in (("Eilom", "Elm", "N"), ("qaAma", "qwm", "V"), ("kabiyr", "kbr", "N")):
            con.execute("INSERT INTO morph VALUES ('STEM', ?, ?, ?)", (root, lemma, pos))
            con.execute("INSERT INTO lemma VALUES (?, ?)", (lemma, A(lemma)))
            con.execute("INSERT INTO root VALUES (?, ?)", (root, A(" ".join(root))))
            con.execute("INSERT INTO lisan_root_link VALUES (?, 1, ?, 'exact')", (root, root))
        con.execute("INSERT INTO hadith_morph VALUES ('STEM', 'Elm', ?, 'N', ?)", (A("Eilom"), A("E l m")))
        for place, text in (("Elm", "Elm: wAlEilomu: AlmaEorifapu."), ("qwm", "qwm: qaAma yaquwmu qiyaAmFA."),
                            ("kbr", "kbr: huwa kabiyrN fiy AlnaAsi.")):
            con.execute("INSERT INTO lisan_record VALUES (?, ?)", (place, A(text)))
        con.commit()
        con.close()
        return path

    def test_writes_the_reliable_places_once(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            db = self.db(tmp)
            r = d.run(db, tmp / "reports", tmp)
            self.assertEqual(r["written"], "written")
            self.assertEqual(r["by_rule"], {"head": 1, "verb": 1, "first": 1})
            self.assertEqual(r["weighted"]["head"], 2)  # used once in the Quran, once in hadith
            words = (tmp / "words.csv").read_bytes().decode("utf-8").splitlines()
            self.assertEqual(words[0], ",".join(d.FIELDS))
            self.assertEqual(words[1:], [f"Elm,{A('Eilom')},Elm,1,{A('wAlEilomu')},head",
                                         f"qwm,{A('qaAma')},qwm,1,{A('qaAma')},verb"])
            self.assertEqual(d.run(db, tmp / "reports", tmp)["written"], "unchanged")
            (tmp / "words.csv").write_bytes(b"different\n")
            with self.assertRaises(SystemExit):
                d.run(db, tmp / "reports", tmp)
            self.assertEqual((tmp / "words.csv").read_bytes(), b"different\n")
            self.assertEqual(d.run(db, tmp / "reports", tmp, check_only=True)["written"], "not written (--check)")
            self.assertEqual(d.run(db, tmp / "reports", tmp, replace=True)["written"], "written")

    def test_the_quran_words_follow_the_same_rules(self):
        # the same record for a Quran word and a hadith-only word: the vowelled root label is no place for
        # either (v1.1 kept the Quran's words on 1.0's rules, where it was one; v1.2 does not)
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            db = self.db(tmp)
            con = sqlite3.connect(db)
            for root, lemma in (("Hkm", "Hukom"), ("Hlm", "Hulom")):
                con.execute("INSERT INTO lisan_root_link VALUES (?, 1, ?, 'exact')", (root, root))
                con.execute("INSERT INTO lisan_record VALUES (?, ?)",
                            (root, A(f"{lemma}: kadaA.\nwAl{lemma}u: AlEaqolu.")))
            con.execute("INSERT INTO morph VALUES ('STEM', 'Hkm', 'Hukom', 'N')")
            con.execute("INSERT INTO lemma VALUES ('Hukom', ?)", (A("Hukom"),))
            con.execute("INSERT INTO hadith_morph VALUES ('STEM', 'Hlm', ?, 'N', ?)", (A("Hulom"), A("H l m")))
            con.commit()
            con.close()
            r = d.run(db, tmp / "reports", tmp)
            words = (tmp / "words.csv").read_bytes().decode("utf-8").splitlines()
            self.assertIn(f"Hkm,{A('Hukom')},Hkm,1,{A('wAlHukomu')},head", words)     # the Quran's
            self.assertIn(f"Hlm,{A('Hulom')},Hlm,1,{A('wAlHulomu')},head", words)     # hadith only
            self.assertIn("5 lemmas of the Quran and hadith.", r["lines"])


if __name__ == "__main__":
    unittest.main()
