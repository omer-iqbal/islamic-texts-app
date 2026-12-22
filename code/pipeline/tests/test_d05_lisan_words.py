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


if __name__ == "__main__":
    unittest.main()
