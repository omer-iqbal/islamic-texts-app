"""Known-form reuse: a token no analyser reads takes the analysis of a form the text
already analyses, once its clitics are stripped or its spelling normalised.

Not a pipeline step: a helper for scripts that analyse a text other than the
Quran (h02 for hadith), run after the analysers, on the tokens they leave.
farahidi does not strip the question a- (a-tadruuna), misses some clitic
stacks (wa-bi-..., hunaa-kum), and reads a form with a pronoun only in the
hamza seat that form takes alone (nisaa'u, not nisaa'ihi). When the stripped
or normalised form is analysed elsewhere in the text with one root and lemma,
the token takes that analysis.

How a token is tried, the first answer winning
    1 strip: the question a- (also aa- for a-a, aa-ntum), then wa/fa/bi/li/ka/la/sa,
      then a pronoun suffix; a pausal -ah (ha with sukun) as ta marbuta
    2 for each form so made (the token itself first): the form as it is (only
      if something was stripped), the form with any other case ending, the
      form with hamza seats, alif forms, alif maqsura / ya and ta marbuta / ha
      made the same
    3 the forms found must all have one analysis (or one root and lemma), and
      all the same root

Measured (2026-12-11, code/pipeline/review/form_reuse_check.py)
    Benchmark: 40,000 hadith tokens analysed from the Quran, each with its own
    form hidden: the rule answers 29,130; root right 99.5% [99.4-99.5], lemma
    (letters) 97.3% [97.1-97.5]. With the question a- first: 91 of 96 roots; the
    misses are words that begin with a- themselves (afaa'a, amina, abadan)
    whose remainder is also a form (faa'a, mina, badaa).
    h02 v1.4's 5,009 unanalysed tokens (names left out): it answers 1,331
    (682 by the question a- alone); 59 of 60 judged by hand have the right root
    (the doubtful one: lawa as law).

Usage
    idx = FormIndex()
    idx.add(form, root_bw, lemma_ar, pos)          # every analysed token (its first stem)
    r = idx.lookup(token)                          # Reuse or None
    r.form                                         # copy the analysis and links of a token with this form
    r.step                                         # e.g. 'a-', 'pro+enc', 'spelling'
    r.proclitics, r.enclitic                       # what was stripped, for PREFIX / SUFFIX rows
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass

SOURCE = "form_reuse 1.0"

FATHA, KASRA, SUKUN = "\u064E", "\u0650", "\u0652"
HAMZA_ALIF, MADDA, ALIF = "\u0623", "\u0622", "\u0627"
MARKS = re.compile("[\u064B-\u0652\u0670]")
LETTER = re.compile("[\u0621-\u064A\u0671]")
PROCLITICS = ["\u0648" + FATHA, "\u0641" + FATHA, "\u0628" + KASRA, "\u0644" + KASRA, "\u0643" + FATHA,
              "\u0644" + FATHA, "\u0633" + FATHA]                       # wa fa bi li ka la sa
_H, _K, _N, _M = "\u0647", "\u0643", "\u0646", "\u0645"
_U, _A, _SH, _Y = "\u064F", "\u064E", "\u0651", "\u064A"
ENCLITICS = [_H + _U, _H + KASRA, _H + _A + ALIF, _H + _U + _M + SUKUN, _H + KASRA + _M + SUKUN, _H + _U + _M + _U,
             _H + KASRA + _M + _U, _H + _U + _N + _SH + _A, _H + KASRA + _N + _SH + _A, _K + _A, _K + KASRA,
             _K + _U + _M + SUKUN, _K + _U + _M + _U, _N + _A + ALIF, _N + KASRA + _Y, _Y,
             _H + _U + _M + _A + ALIF, _H + KASRA + _M + _A + ALIF, _K + _U + _M + _A + ALIF, _K + _U + _N + _SH + _A,
             _Y + _A]                                                    # -hu -hi -haa -hum ... -naa -nii -ii -ya


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def spelling(s: str) -> str:
    """Hamza seats, alif forms, alif maqsura / ya, ta marbuta / ha made the same."""
    s = re.sub("[\u0622\u0623\u0625\u0671]", ALIF, nfc(s))
    s = re.sub("[\u0624\u0626]", "\u0621", s)
    return s.replace("\u0649", _Y).replace("\u0629", _H).replace("\u0670", "")


def caseless(s: str) -> str:
    return re.sub("[\u064B-\u0650]$", "", nfc(s))


def letters(s: str) -> str:
    return MARKS.sub("", spelling(s))


def strips(token: str) -> list[tuple[str, str, str, str]]:
    """(step, proclitics, form, enclitic) from the token itself on, the question a- first."""
    t = nfc(token)
    heads = [("", "", t)]
    if t.startswith(HAMZA_ALIF + FATHA):
        heads += [("a-", HAMZA_ALIF + FATHA, t[2:]), ("a-", HAMZA_ALIF + FATHA, HAMZA_ALIF + t[2:])]
    if t.startswith(MADDA):
        heads += [("a-", HAMZA_ALIF + FATHA, HAMZA_ALIF + FATHA + t[1:]), ("a-", HAMZA_ALIF + FATHA, ALIF + t[1:])]
    for step, pre, s in list(heads):
        for p in PROCLITICS:
            if s.startswith(p):
                heads.append((step + "pro", pre + p, s[len(p):]))
    out = []
    for step, pre, s in heads:
        out.append((step, pre, s, ""))
        for e in ENCLITICS:
            if s.endswith(e) and len(LETTER.findall(s)) - len(LETTER.findall(e)) >= 2:
                out.append((step + "+enc", pre, s[:-len(e)], e))
    full = []
    for step, pre, s, e in out:
        full.append((step, pre, s, e))
        if re.search(FATHA + _H + SUKUN + "$", s):               # pausal -ah
            for v in (_U, KASRA, FATHA, ""):
                full.append((step + "+pausal", pre, re.sub(_H + SUKUN + "$", "\u0629" + v, s), e))
    return full


_TAGS = {"\u0648": "CONJ", "\u0641": "CONJ", "\u0628": "P", "\u0643": "P", "\u0633": "FUT"}


def clitic_tags(proclitics: str) -> str:
    """QAC tags of stripped proclitics, as h02 tags farahidi's (a- INTG, wa-/fa- CONJ,
    bi-/li-/ka- P, la- EMPH, sa- FUT): wa-bi -> CONJ+P."""
    tags, s = [], proclitics
    if s.startswith(HAMZA_ALIF + FATHA):
        tags.append("INTG")
        s = s[2:]
    while s:
        c, v = s[0], s[1:2]
        tags.append("EMPH" if c == "\u0644" and v == FATHA else "P" if c == "\u0644" else _TAGS.get(c, "P"))
        s = s[2:]
    return "+".join(tags)


def split(token: str, r: "Reuse") -> tuple[str, str, str]:
    """(proclitics, stem, enclitic) as written in the token itself. A question a- fused with
    a madda (aamantum) cannot be cut out of the letter: the stem is then the whole token."""
    t = nfc(token)
    pre = r.proclitics if t.startswith(r.proclitics) else ""
    rest = t[len(pre):]
    enc = r.enclitic if r.enclitic and rest.endswith(r.enclitic) else ""
    return pre, rest[:len(rest) - len(enc)], enc


@dataclass
class Reuse:
    form: str            # an analysed form: copy the analysis (and links) of a token with it
    step: str            # how it was reached
    proclitics: str      # stripped from the front (the question a- first)
    enclitic: str        # stripped pronoun suffix, or ''
    root_bw: str | None
    lemma_ar: str
    pos: str


class FormIndex:
    def __init__(self) -> None:
        self.by_form: dict[str, Counter] = defaultdict(Counter)
        self.lemma: dict[tuple, Counter] = defaultdict(Counter)
        self._caseless: dict[str, set[str]] = defaultdict(set)
        self._spelling: dict[str, set[str]] = defaultdict(set)

    def add(self, form: str, root_bw: str | None, lemma_ar: str | None, pos: str) -> None:
        f = nfc(form)
        key = (root_bw, letters(lemma_ar or ""), pos)
        self.by_form[f][key] += 1
        self.lemma[key][lemma_ar or ""] += 1
        self._caseless[caseless(f)].add(f)
        self._spelling[spelling(f)].add(f)

    def remove(self, form: str):
        """Take a form out (for the benchmark: hide a token's own form); returns what to restore."""
        f = nfc(form)
        return f, self.by_form.pop(f, None)

    def restore(self, saved) -> None:
        f, c = saved
        if c is not None:
            self.by_form[f] = c

    def _one(self, form: str):
        c = self.by_form.get(form)
        if not c:
            return None
        if len(c) == 1 or (len({k[0] for k in c}) == 1 and len({k[1] for k in c}) == 1):
            return c.most_common(1)[0][0]
        return "several"

    def lookup(self, token: str) -> Reuse | None:
        t = nfc(token)
        for step, pre, s, enc in strips(t):
            tries = []
            if step:
                tries.append((step, [s]))
            tries.append(((step + "+case").lstrip("+"), sorted(self._caseless.get(caseless(s), set()) - {t})))
            tries.append(((step + "+spelling").lstrip("+"), sorted(self._spelling.get(spelling(s), set()) - {t})))
            for name, forms in tries:
                found = {f: self._one(f) for f in forms}
                got = {a for a in found.values() if a}
                if not got or "several" in got or len({a[0] for a in got}) != 1:
                    continue
                key = sorted(got, key=str)[0]
                form = next(f for f in forms if found[f] == key)
                lemma = self.lemma[key].most_common(1)[0][0]
                return Reuse(form, name, pre, enc, key[0], lemma, key[2])
        return None
