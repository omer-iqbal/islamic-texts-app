"""Second opinions on a token's root: CAMeL Tools and Qalsadi, used with farahidi.

Not a pipeline step: a helper for scripts that analyse a text other than the
Quran (h02 for hadith). It needs the project's .venv (camel-tools 1.6.0 and
qalsadi 0.5.1; code/docs/source-files.md), and CAMeL's database in
data/raw/camel_tools (set here as CAMELTOOLS_DATA unless already set).

What each analyser gives, on one token without its context
    CAMeL   (calima-msa-r13) every reading of the letters; the token's vowels
            are not used, so readings the vowels contradict are dropped here
            (compatible()). Roots write a weak or hamza radical as '#'
            (qaala: q.#.l), so a CAMeL root alone cannot name a Lane entry.
    Qalsadi every reading it knows, with the root's letters written out;
            type 'unknown' marks a guess and is dropped.
    A reading's root counts when every kept reading has the same root (one
    root left); otherwise the analyser has no opinion.

Measured (2026-12-11) on 3,000 hadith tokens whose analysis comes from the
Quran (h02's quran_form: the QAC lemma and root), seed 20261211:
    one root left        CAMeL 90.0%, right 99.7% (weak letters as equal)
                         Qalsadi 62.0%, right 95.6% (exact 94.1%)
                         farahidi (no context) 42.8%, right 99.8%
    two agree            1,905 of 1,906 right
    CAMeL = Qalsadi      1,593 tokens; Qalsadi's letters exact for 1,566 (98.3%;
                         the rest differ in a weak letter)

Uses
    agreed(token)        CAMeL and Qalsadi agree: an Opinion with Qalsadi's root
                         letters, a lemma and pos; for tokens farahidi misses
    camel_root(token)    CAMeL's one root (with '#'), or None
    contradicts(token, root)
                         True when CAMeL has one root and it is not `root` (weak
                         letters and '#' as equal, bx as bxx, DHDH as DHH)
    proper_noun(token)   every CAMeL reading is a proper noun: a name (hadith_gap_rules)
    overruled(token, root)
                         an Opinion when CAMeL and Qalsadi agree on a root that is
                         not `root`, else None

Store an agreed() analysis with source = SOURCE, so it can be told apart.
"""

from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
os.environ.setdefault("CAMELTOOLS_DATA", str(ROOT_DIR / "data" / "raw" / "camel_tools"))

SOURCE = "camel 1.6.0 + qalsadi 0.5.1"

# Arabic letters -> QAC Buckwalter consonants for roots (hamza and alif as A, alif maqsura y)
_ROOT_BW = {
    "\u0621": "A", "\u0622": "A", "\u0623": "A", "\u0624": "A", "\u0625": "A", "\u0626": "A", "\u0627": "A",
    "\u0671": "A", "\u0628": "b", "\u062A": "t", "\u062B": "v", "\u062C": "j", "\u062D": "H", "\u062E": "x",
    "\u062F": "d", "\u0630": "*", "\u0631": "r", "\u0632": "z", "\u0633": "s", "\u0634": "$", "\u0635": "S",
    "\u0636": "D", "\u0637": "T", "\u0638": "Z", "\u0639": "E", "\u063A": "g", "\u0641": "f", "\u0642": "q",
    "\u0643": "k", "\u0644": "l", "\u0645": "m", "\u0646": "n", "\u0647": "h", "\u0648": "w", "\u0649": "y",
    "\u064A": "y", "\u0629": "t",
}
_HAMZA = set("\u0621\u0622\u0623\u0624\u0625\u0626\u0627\u0671")
_VOWEL = {"\u064B": "F", "\u064C": "N", "\u064D": "K", "\u064E": "a", "\u064F": "u", "\u0650": "i", "\u0652": "o"}
_SHADDA = "\u0651"
_WEAK = str.maketrans("wyA#", "WWWW")


def _cls(c: str) -> str:
    if c in _HAMZA:
        return "A"
    if c in ("\u0649", "\u064A"):
        return "y"
    if c in ("\u0629", "\u0647"):
        return "h"
    return c


def cells(s: str) -> list[list]:
    """[letter class, vowel or '', shadda] for each Arabic letter; other marks ignored."""
    out: list[list] = []
    for c in unicodedata.normalize("NFC", s or ""):
        if c in _VOWEL:
            if out:
                out[-1][1] = _VOWEL[c]
        elif c == _SHADDA:
            if out:
                out[-1][2] = True
        elif ("\u0621" <= c <= "\u064A" and c != "\u0640") or c == "\u0671":
            out.append([_cls(c), "", False])
    return out


def compatible(token: str, reading: str) -> bool:
    """No vowel or shadda of the token contradicts the reading. A reading with no marks
    is compared by its letters; a long-a alif one side lacks is let pass."""
    a, b = cells(token), cells(reading)
    if not any(v or sh for _, v, sh in b):
        return [x[0] for x in a] == [x[0] for x in b]
    if [x[0] for x in a] != [x[0] for x in b]:
        return [x[0] for x in a if x[0] != "A"] == [x[0] for x in b if x[0] != "A"]
    for (_, v1, s1), (_, v2, s2) in zip(a, b):
        if v1 and v2 and v1 != v2 and not {v1, v2} <= {"o", ""}:
            return False
        if s1 and not s2:
            return False
        if s2 and not s1 and v1 and v1 != "o":
            return False
    return True


def root_key(root_ar: str | None) -> str | None:
    """Arabic root letters -> QAC-style key; a doubled root in three letters (rbb)."""
    r = re.sub("[^\u0621-\u064A\u0671]", "", unicodedata.normalize("NFC", root_ar or ""))
    k = "".join(_ROOT_BW.get(c, "?") for c in r)
    if not k or "?" in k:
        return None
    return k + k[-1] if len(k) == 2 else k


def camel_root_key(root: str | None) -> str | None:
    """CAMeL's 'k.t.b' -> 'ktb', keeping '#' for a weak or hamza radical."""
    parts = (root or "").split(".")
    if len(parts) < 2:
        return None
    out = "".join("#" if p == "#" else (root_key(p) or "?")[:1] for p in parts)
    return None if "?" in out else out


def _shape(r: str) -> str:
    """A doubled root in three letters (bx -> bxx), a reduplicated one as Lane files it
    (DHDH -> DHH)."""
    if len(r) == 2:
        return r + r[-1]
    if len(r) == 4 and r[:2] == r[2:]:
        return r[:2] + r[1]
    return r


def weak_eq(a: str | None, b: str | None) -> bool:
    """The same root, a weak letter, hamza or CAMeL's '#' matching any of them."""
    return bool(a and b) and _shape(a).translate(_WEAK) == _shape(b).translate(_WEAK)


@dataclass
class Opinion:
    root_bw: str         # QAC-style root key (Qalsadi's letters)
    lemma_ar: str        # vowelled lemma: CAMeL's when it has one for this root, else Qalsadi's
    pos: str             # 'V' or 'N'
    camel_root: str      # CAMeL's root, with '#'


class Voter:
    """CAMeL and Qalsadi loaded once; results cached per token."""

    def __init__(self) -> None:
        from camel_tools.morphology.analyzer import Analyzer
        from camel_tools.morphology.database import MorphologyDB
        import qalsadi.analex
        self._camel = Analyzer(MorphologyDB.builtin_db("calima-msa-r13"))
        self._qalsadi = qalsadi.analex.Analex()
        self.camel_readings = lru_cache(maxsize=200_000)(self._camel_readings)
        self.qalsadi_readings = lru_cache(maxsize=200_000)(self._qalsadi_readings)

    def _camel_readings(self, token: str) -> tuple:
        """(root with '#', lemma, is verb) of each reading the token's vowels allow."""
        out = []
        for a in self._camel.analyze(token):
            if a.get("diac") and compatible(token, a["diac"]):
                r = camel_root_key(a.get("root"))
                if r:
                    out.append((r, re.sub(r"_\d+$", "", a.get("lex") or ""), a.get("pos") == "verb"))
        return tuple(out)

    def _qalsadi_readings(self, token: str) -> tuple:
        out = []
        try:
            found = self._qalsadi.check_word(token) or []
        except Exception:   # noqa: BLE001 - a token it cannot read: no opinion
            found = []
        for a in found:
            d = vars(a)
            if d.get("type") == "unknown" or not d.get("vocalized") or not compatible(token, d["vocalized"]):
                continue
            r = root_key(d.get("root"))
            if r:
                out.append((r, d.get("lemma") or d.get("original") or "", d.get("type") == "Verb"))
        return tuple(out)

    @staticmethod
    def _one(readings: tuple) -> str | None:
        roots = {r for r, _, _ in readings}
        return next(iter(roots)) if len(roots) == 1 else None

    def camel_root(self, token: str) -> str | None:
        return self._one(self.camel_readings(token))

    def qalsadi_root(self, token: str) -> str | None:
        return self._one(self.qalsadi_readings(token))

    def proper_noun(self, token: str) -> bool:
        """Every CAMeL reading of the token's letters (its vowels not used) is a proper
        noun. On 60,000 Quran-analysed hadith tokens: a proper noun in QAC for 7,246
        of 7,294 (99.3%); hadith_gap_rules uses it to mark names."""
        found = self._camel.analyze(token)
        return bool(found) and all(a.get("pos") == "noun_prop" for a in found)

    def contradicts(self, token: str, root_bw: str | None) -> bool:
        c = self.camel_root(token)
        return bool(c and root_bw) and not weak_eq(c, root_bw)

    def overruled(self, token: str, root_bw: str | None) -> Opinion | None:
        o = self.agreed(token)
        return o if o and root_bw and not weak_eq(o.root_bw, root_bw) else None

    def agreed(self, token: str) -> Opinion | None:
        cam, qal = self.camel_readings(token), self.qalsadi_readings(token)
        c, q = self._one(cam), self._one(qal)
        if not (c and q and weak_eq(c, q)):
            return None
        lemmas = {lex for _, lex, _ in cam if lex}
        if len(lemmas) != 1:
            lemmas = {lex for _, lex, _ in qal if lex}
        verb = {v for _, _, v in cam} | {v for _, _, v in qal}
        return Opinion(q, next(iter(lemmas)) if len(lemmas) == 1 else "",
                       "V" if verb == {True} else "N", c)
