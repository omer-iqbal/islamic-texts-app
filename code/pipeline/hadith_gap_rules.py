"""Names and a reviewed word list for hadith tokens no analyser reads.

Not a pipeline step: helpers for h02, run on the tokens the analysers, the
Lane headword fallback and the vote leave. Two rules:

Names (no Lane link: Lane explains the word a name comes from, not the person)
    after_introducer()      the token follows ibn / bin / bint / abuu / abii / abaa /
                            umm (a person), banuu / banii / aal (a tribe or family) or
                            dhuu / dhii / dhaat (a place, as dhuu l-Hulayfa; not with
                            tanween or a dual ending, which describe): a name
    NameList                vowelled forms seen after a person or tribe introducer
                            anywhere in the text (not after dhuu: dhii Huma is "any
                            creature with venom"), unless the Quran's analysis of
                            that token is not a proper noun; the same form elsewhere
                            is a name (qurayZapa alone, after banii qurayZapa)
    Voter.proper_noun()     (analyser_vote, in the .venv) every CAMeL reading of the
                            letters is a proper noun (Hiraa', 'Ukaaz)

Word list (data/overrides/hadith_word_list.csv, reviewed by hand)
    Frequent forms nothing reads: zaala's imperfect (lam yazal), ayyumaa,
    iHdaahunna, qaT, janaaza, al-dubbaa', some duals. Each row gives pos, lemma,
    root and features as QAC writes them; 07's link_words links them. Add the
    rows' analyses to form_reuse's index so wa-/fa-/bi- forms and other case
    endings follow (fa-ayyumaa, bi-janaazatin).

Measured (2026-12-11, code/pipeline/review/gap_rules_check.py; guide 2.3d), on the
5,009 tokens h02 v1.4 leaves (names h01 marks left out), in this order:
    word list               387 tokens
    form reuse with it      1,405 tokens
    after an introducer     271 tokens; judged by hand, all names (30 person, 42 tribe,
                            every place hit). In the isnad the next token is a name h01
                            marks after bin 96.4%, abuu 94.7%, ibn 92.5%, abii 82.5%
    name list               29 tokens, 29 of 29 names
    CAMeL proper noun       72 tokens, 48 of 50 names; agrees with QAC on 7,246 of
                            7,294 Quran-analysed hadith tokens (99.3%)
    left                    2,845
"""

from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import common
from arabic import from_buckwalter
import form_reuse as fr

WORD_LIST_FILE = common.OVERRIDES_DIR / "hadith_word_list.csv"
SOURCE_NAME = "name 1.0"
SOURCE_LIST = "hadith_word_list 1.0"

# letters (spelling() and no marks) -> kind
_INTRODUCERS = {
    "\u0627\u0628\u0646": "person", "\u0628\u0646": "person", "\u0628\u0646\u062A": "person",       # ibn bin bint
    "\u0627\u0628\u0648": "person", "\u0627\u0628\u064A": "person", "\u0627\u0628\u0627": "person",  # abuu abii abaa
    "\u0627\u0645": "person",                                                                        # umm
    "\u0628\u0646\u0648": "group", "\u0628\u0646\u064A": "group", "\u0627\u0644": "group",           # banuu banii aal
    "\u0630\u0648": "place", "\u0630\u064A": "place", "\u0630\u0627\u062A": "place",                 # dhuu dhii dhaat
}


def introducer(prev: str | None) -> str | None:
    """'person', 'group' or 'place' when the previous token introduces a name."""
    if not prev:
        return None
    l = fr.letters(prev)
    if l[:1] in ("\u0648", "\u0641") and len(l) > 2 and l[1:] in _INTRODUCERS:
        l = l[1:]
    return _INTRODUCERS.get(l)


_TANWEEN_END = re.compile("[\u064B\u064C\u064D]\\W*$")
_DUAL_END = re.compile("\u064E\u064A\u0652?\u0646\u0650?$")


def after_introducer(token: str, prev: str | None) -> bool:
    """The token is a name by context. After dhuu/dhii/dhaat the word must have no
    tanween and no dual ending: dhii Humatin (any creature with venom) and dhuu
    l-Tufyatayn (the snake with two stripes) describe; names there are definite or
    diptote (dhuu l-Hulayfa, bi'r dhii Arwaana)."""
    kind = introducer(prev)
    if kind == "place":
        s = fr.spelling(token)
        return not (_TANWEEN_END.search(s) or _DUAL_END.search(s))
    return kind is not None


def name_key(token: str) -> str:
    """The vowelled form, case ending and spelling evened, without wa/fa or bi/li/ka."""
    s = fr.spelling(token)
    s = re.sub("^[\u0648\u0641]\u064E(?=..)", "", s)
    s = re.sub("^[\u0628\u0644]\u0650(?=..)|^\u0643\u064E(?=..)", "", s)
    return fr.caseless(s)


class NameList:
    def __init__(self) -> None:
        self.names: set[str] = set()
        self.words: set[str] = set()

    def add_context(self, token: str, prev: str | None, quran_word: bool = False) -> None:
        """Call for every token of the text. quran_word: the token's analysis comes from
        the Quran and is not a proper noun (then its form is never collected)."""
        kind = introducer(prev)
        if kind in ("person", "group"):
            (self.words if quran_word else self.names).add(name_key(token))

    def has(self, token: str) -> bool:
        k = name_key(token)
        return k in self.names and k not in self.words and len(fr.letters(k)) >= 3


@dataclass
class ListEntry:
    form_bw: str
    pos: str
    lemma_bw: str
    lemma_ar: str
    root_bw: str | None
    features: list[str]


def word_list(path: Path = WORD_LIST_FILE) -> tuple[dict[str, ListEntry], str | None]:
    """{Arabic form (NFC): entry}, or an error for a bad or repeated row."""
    out: dict[str, ListEntry] = {}
    if not path.exists():
        return out, None
    with path.open(encoding="utf-8", newline="") as f:
        for i, row in enumerate(csv.DictReader(f), 2):
            form_bw, pos, lemma = (row.get(c, "").strip() for c in ("form_bw", "pos", "lemma_bw"))
            if not (form_bw and pos and lemma):
                return {}, f"{path.name} line {i}: form_bw, pos and lemma_bw are needed"
            form = unicodedata.normalize("NFC", from_buckwalter(form_bw)[0])
            if form in out:
                return {}, f"{path.name} line {i}: {form_bw} repeated"
            out[form] = ListEntry(form_bw, pos, lemma, from_buckwalter(lemma)[0],
                                  row.get("root_bw", "").strip() or None, row.get("features", "").split())
    return out, None
