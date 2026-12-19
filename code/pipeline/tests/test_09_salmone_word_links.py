"""Tests for 09_salmone_word_links.py: which Salmone entries a word's page shows.
Made-up articles with real headwords, in Buckwalter.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import sys
import unittest
from collections import defaultdict
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t05 = common.load_script("05_lane_import.py")
t09 = common.load_script("09_salmone_word_links.py")
CONV = t05.Lane(t05.MAPPING)


def ar(bw: str) -> str:
    return CONV.convert(bw, "")[0]


def article(*entries: tuple) -> list:
    """(kind, form, headword, [(role, form, word)...])"""
    out = []
    for i, (kind, form, head, *more) in enumerate(entries, 1):
        s = t09.Segment(i, 1, i, kind, form)
        s.heads = [t09.make_head(r, b, ar(b), f) for r, f, b in [("head", form, head), *(more[0] if more else [])]]
        if kind == "phrase":
            s.tokens = [(b, ar(b)) for b in head.split()]
        out.append(s)
    return out


def word(root: str, lemma: str, kind: str):
    return t09.Word(root, ar(lemma), kind, lemma)


# QAC's and the hadith analyser's spellings, by code point
IMRU = {"{mora>": "\u0671\u0645\u0652\u0631\u064e\u0623", "{mori}": "\u0671\u0645\u0652\u0631\u0650\u0626",
        "Amori}": "\u0627\u0645\u0652\u0631\u0650\u0626", "Aimoru&": "\u0627\u0650\u0645\u0652\u0631\u064f\u0624",
        "{moru&NA": "\u0671\u0645\u0652\u0631\u064f\u0624\u064c\u0627"}


class Case(unittest.TestCase):
    def found(self, w, segs, override=None):
        return [(next(s.heads[0].bw for s in segs if s.id == i), rule) for i, rule, _ in t09.passages_of(w, segs, override)]


class Kinds(unittest.TestCase):
    def test_word_kind(self):     # the same cases as dictionary_test.dart
        for pos, features, want in [("V", "STEM|POS:V|PERF|3MS", "V1"), ("V", "STEM|POS:V|IMPF|(IV)|3MS", "V4"),
                                    ("N", "STEM|POS:N|ACT|PCPL|M", "A1"), ("N", "STEM|POS:N|PASS|PCPL|(II)|M", "P2"),
                                    ("N", "STEM|POS:N|VN|(VIII)|M", "N8"), ("N", "STEM|POS:N|M", "W"),
                                    ("PN", "STEM|POS:PN|MS", "M"),
                                    ("PN", "STEM|POS:PN|PASS|PCPL|MS", "P1")]:
            self.assertEqual(t09.word_kind(pos, features.split("|")), want)


class Words(Case):
    MLK = article(("verb", 1, "malaka"), ("noun", None, "malok"), ("noun", None, "malik"), ("noun", None, "maAolik"),
                  ("phrase", None, "maAolik AlHaziyon"))

    def test_only_the_word_itself(self):
        self.assertEqual(self.found(word("mlk", "maAlik", "A1"), self.MLK),
                         [("maAolik", "headword"), ("maAolik AlHaziyon", "phrase")])
        self.assertEqual(self.found(word("mlk", "malik", "W"), self.MLK), [("malik", "headword")])

    def test_a_verb_is_not_its_look_alike_noun(self):
        qwl = article(("verb", 1, "qaAla"), ("noun", None, "qaAl"))
        self.assertEqual(self.found(word("qwl", "qaAla", "V1"), qwl), [("qaAla", "headword")])
        rbb = article(("verb", 1, "rab~a"), ("noun", None, "rab~"))
        self.assertEqual(self.found(word("rbb", "rab~", "W"), rbb), [("rab~", "headword")])

    def test_two_entries_of_one_spelling_are_both_shown(self):
        xyr = article(("noun", None, "xayor"), ("noun", None, "xiyor"), ("noun", None, "xayor"))
        self.assertEqual(self.found(word("xyr", "xayor", "W"), xyr), [("xayor", "headword")] * 2)

    def test_spellings_of_salmone(self):
        self.assertEqual(self.found(word("bny", "Aibon", "W"), article(("noun", None, "A_ibon"))), [("A_ibon", "headword")])
        self.assertEqual(self.found(word("Hqq", "A^aHaq~", "W"), article(("noun", None, "A^aHoqaqu"))),
                         [("A^aHoqaqu", "headword")])

    def test_a_man_in_every_case(self):
        # the vowel before the hamza follows the case: imra'a, imru'un, imri'in (Bukhari 1)
        imra = article(("noun", None, "AmoraA^"), ("noun", None, "A_imorA^ap"))
        for root_lemma in ("{mora>", "{mori}", "Amori}", "Aimoru&", "{moru&NA"):
            w = t09.Word("mrA", IMRU[root_lemma], "W", root_lemma)
            self.assertEqual(self.found(w, imra), [("AmoraA^", "headword")], root_lemma)

    def test_participles_and_verbal_nouns(self):
        n_r = article(("verb", 1, "na$ara"), ("verb", 8, "A_inota$ara"), ("nac", 8, "A_inota$ara"),
                      ("phrase", None, "A_inoti$aAr AlA_iyomaAn"))
        self.assertEqual(self.found(word("n$r", "Ainoti$aAr", "N8"), n_r),
                         [("A_inota$ara", "participle"), ("A_inoti$aAr AlA_iyomaAn", "phrase")])
        # no entry of its own: its verb
        self.assertEqual(self.found(word("n$r", "naA$ir", "A1"), n_r), [("na$ara", "of_verb")])

    def test_plural_and_verbal_noun_listed_in_a_heading(self):
        rjl = article(("noun", None, "rajul", [("pl", None, "rijaAl")]), ("verb", 1, "rajila", [("nac", None, "rajal")]))
        self.assertEqual(self.found(word("rjl", "rijaAl", "W"), rjl), [("rajul", "plural")])
        self.assertEqual(self.found(word("rjl", "rajal", "W"), rjl), [("rajila", "verbal_noun")])

    def test_verbal_nouns_listed_after_the_first(self):         # 31:6 huzuw: "n. ac. huzo', huzuw^, ..."
        hza = article(("verb", 1, "hazaA^a", [("nac", None, "huzo'"), ("alt", None, "huzuw^"),
                                              ("alt", None, "mahozaA^ap")]),
                      ("verb", 5, "tahaz~aA^a", [("alt", 6, "tahaAozaA^a"), ("alt", None, "tahozi}ap")]))
        self.assertEqual(self.found(word("hzA", "huzuw^", "W"), hza), [("hazaA^a", "verbal_noun")])
        # Hafs reads huzuwan: QAC's lemma huzuw, compared in the dictionaries' spelling huzu'
        qac = t09.Word("hzA", "\u0647\u064F\u0632\u064F\u0648", "W", "huzuw")
        self.assertEqual(self.found(qac, hza), [("hazaA^a", "verbal_noun")])
        # a word with a form of its own ends the list: tahozi}ap is not named as a verbal noun
        self.assertEqual([h.bw for h in t09.nac_heads(hza[0])], ["huzo'", "huzuw^", "mahozaA^ap"])
        self.assertEqual(t09.nac_heads(hza[1]), [])

    def test_a_name_is_no_plural(self):
        umra = article(("noun", None, "Eumorap", [("pl", None, "Eumar")]), ("noun", None, "zayod"))
        self.assertEqual(self.found(word("Emr", "Eumar", "W"), umra), [("Eumorap", "plural")])
        self.assertEqual(self.found(word("Emr", "Eumar", "M"), umra), [])
        self.assertEqual(self.found(word("zyd", "zayod", "M"), umra), [("zayod", "headword")])

    def test_a_verb_listed_under_another_form(self):
        jmE = article(("verb", 1, "jamaEa"), ("verb", 5, "tajam~aEa", [("alt", 8, "A_ijotamaEa")]))
        self.assertEqual(self.found(word("jmE", "AijotamaEa", "V8"), jmE), [("tajam~aEa", "headword")])

    def test_nothing_is_guessed(self):
        self.assertEqual(self.found(word("mlk", "malakuwt", "W"), self.MLK), [])

    def test_override(self):
        self.assertEqual(self.found(word("mlk", "malik", "W"), self.MLK, [2]), [("malok", "override")])


class Phrases(Case):
    QLB = article(("verb", 1, "qalaba"), ("noun", None, "qalob", [("pl", None, "quluwb")]), ("phrase", None, "qalobu AloA^asad"),
                  ("phrase", None, "muqal~ibu Alquluwobi"), ("phrase", None, "qalaba AlA^aroD"))

    def test_the_words_own_phrases(self):
        self.assertEqual(self.found(word("qlb", "qalob", "W"), self.QLB),
                         [("qalob", "headword"), ("qalobu AloA^asad", "phrase"), ("muqal~ibu Alquluwobi", "phrase")])
        self.assertEqual(self.found(word("qlb", "qalaba", "V1"), self.QLB),
                         [("qalaba", "headword"), ("qalaba AlA^aroD", "phrase")])

    def test_a_phrase_without_an_entry_for_its_word(self):
        segs = article(("verb", 8, "A_ijotamaEa"), ("phrase", None, "biAlzaEom AlbaAoTil"))
        self.assertEqual(self.found(word("zEm", "zaEom", "W"), segs), [("biAlzaEom AlbaAoTil", "phrase")])

    def test_ibn_and_abu(self):
        self.assertEqual(self.found(word("bny", "Aibon", "W"), article(("phrase", None, "A_ibon Alsabiyol"))),
                         [("A_ibon Alsabiyol", "phrase")])
        self.assertEqual(self.found(word("Abw", "A^ab", "W"), article(("phrase", None, "A^abuw maAolik"))),
                         [("A^abuw maAolik", "phrase")])


class References(Case):
    def test_an_entry_that_only_refers(self):
        see = '<span class="tei-form"><span class="ar orth" lang="ar" data-bw="A^anozala">x</span></span>, <i>see</i> II (a).'
        self.assertTrue(t09.only_refers(see))
        self.assertFalse(t09.only_refers(see + " Sent down."))
        segs = article(("verb", 1, "nazala"), ("verb", 2, "naz~ala"), ("verb", 4, "A^anozala"))
        segs[2].see = t09.targets(segs[2], see, segs, {})
        self.assertEqual(self.found(word("nzl", "A^anozala", "V4"), segs), [("A^anozala", "headword"), ("naz~ala", "see")])

    def test_a_word_named_by_a_reference(self):
        segs = article(("noun", None, "rifaAoE"), ("noun", None, "rafaAoE"))
        body = '<i>see</i> <span class="measure-ref">22</span><span class="ar measure-word" data-bw="rafaAoE">x</span>.'
        self.assertEqual(t09.targets(segs[0], body, segs, {}), [segs[1]])
        # in other articles only when one article alone has it
        other = [t09.Segment(8, 2, 1, "noun", None), t09.Segment(9, 3, 1, "noun", None)]
        self.assertEqual(t09.targets(segs[0], body, segs[:1], defaultdict(list, rafaAoE=other)), [])
        self.assertEqual(t09.targets(segs[0], body, segs[:1], defaultdict(list, rafaAoE=other[:1])), other[:1])


if __name__ == "__main__":
    unittest.main()
