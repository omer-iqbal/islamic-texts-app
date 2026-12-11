"""Lane headword lookup: a fallback analysis for words no analyser knows.

Not a pipeline step: a helper for scripts that link a text other than the
Quran to Lane (h02 for hadith; guide code/docs/lane-linking-guide.md). When
neither the Quran's analysis nor a morphological analyser gives a token a
lemma and root (farahidi has no khulla, so it returns nothing for khullatu),
this looks the token up among Lane's own headwords. Lane is a classical
dictionary, so it holds many words a modern analyser's lexicon lacks.

How a token is looked up
    1 Split it: optional prefixes (wa/fa, then bi/li/ka/la/sa, then the
      article al-, or l- after li-), optional pronoun suffixes (-hu, -haa,
      -hum, -humaa, -hunna, -ka, -kum, -kumaa, -kunna, -naa, -nii; not -ii,
      which mostly cut real words short). Before a suffix a ta is also tried
      as ta marbuta (khullatuhu). Verb endings (-at, -tu, -tum, -uu, -naa,
      -na) are also tried as the 3rd person perfect (ra-aytum as ra-aa). A
      noun in a sound plural or dual ending (-uuna, -iina, -aani, -ayni,
      -aat) is also tried as its singular. A pausal -ah (ha with sukun) is
      read as ta marbuta. Splits are tried from the fewest affixes stripped;
      the first split with a match wins.
    2 Read what the token says it is (kind()): a noun if it has the article,
      bi/li/ka, tanween, ta marbuta, or a damma or kasra ending; a verb if
      it has sa-, ends in a sukun, or has no vowel before a pronoun suffix;
      more likely a verb if it ends in a bare fatha; else either. sa- is
      read only before a verb (sariihata is not sa + riiha).
    3 Compare each stem with Lane's headwords by 07's headword_form (07's
      spelling rules: hamza seats, case endings, ...). Verb headwords are also
      compared without their object pronoun (xatamahu as xatama). A phrase
      headword's first word counts only if it holds the entry's root.
        headword          the same vowelled form, and the same final shadda
                          (rabb is not rab)
        headword_letters  the same letters and no letter vowelled differently
                          on both sides (07's compatible()); only with
                          allow_letters, as it is mostly wrong (on Quran
                          words it gives one of 07's passages 15% of the time)
      A noun takes only noun passages, a verb only verb passages (numbered,
      or the first passage of a verb entry). Then:
        - a headword Lane ends in a sukun (aw, man: indeclinable) does not
          match a token with a final vowel (awa);
        - a token with no prefix but wa/fa and no suffix that ends in a sukun
          takes no verb passage (lam azal is not azala);
        - such a token ending in -a, or one ending in -a after bi/li/ka
          (where a triptote has -i), takes no passage whose headword has
          tanween: a diptote use of a triptote word is most likely a name
          (Fuhayrata, li-Qutaybata, wa-Usayyata).
    4 The matched passages must all lie in entries of one root, else the token
      is ambiguous and gets nothing. Of several entries under that root only
      the one with most passages is kept (07's rule). The passages are ranked:
      the exact form first, single words before phrases, then for a bare
      final fatha verb passages first, but before a pronoun suffix noun
      passages first (rabba-ka, your Lord), then Lane's order.

The result is a Match: the stem, its affixes, the root (Lane's Arabic letters,
and a QAC-style key: any hamza A, alif maqsura y, a doubled root in three
letters, xll), the passages and the rule name. Rule names are 07's, so an app
labels the links the same way. Store the analysis with SOURCE as its source,
so it can be told apart and counted.

Names: Lane explains the word a personal name comes from (Qutayba, a dim. of
qitb), not the person, so callers should skip names:
is_name(token, name_forms(tokens the text marks as names)). Tribe and place
names the text does not mark (Ghifaar, al-Rabadha) still get through.

Measured (code/pipeline/review/lane_lookup_check.py, 2026-12-11)
    Quran words 07 links, looked up from their text alone: 17,359 of 48,780
    match a headword; the first passage is one of 07's for 93.2% [92.8-93.6].
    Hadith tokens h02 left unanalysed: 20,616; 12,488 are names; of the other
    8,128, 2,162 (26.6%) match, 280 are ambiguous. A random 100 of the
    matches judged by hand: 84 right or acceptable, 6 partly right, 10
    wrong (5 of them the tribe Ghifaar).

Usage
    idx = HeadwordIndex(passages, lane_ar, headword_ar)   # from 07's load()
    if not is_name(token, forms): ...
    m = idx.lookup(token)                                  # Match or None
    idx.last_reason                                        # why None: 'no match', 'ambiguous'
"""

from __future__ import annotations

import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
from arabic import BUCKWALTER  # noqa: E402

t07 = common.load_script("07_lane_links.py")

SOURCE = "lane_headword 1.0"
M = "[\u064B-\u0652]*"        # vowel marks after a letter
A = "\u064E?"                 # an optional fatha
I = "\u0650?"                 # an optional kasra
SUK = "\u0652?"               # an optional sukun
VOWELS = "[\u064B-\u0652]"
SM = "[\u064E-\u0652]*"     # marks inside a pronoun suffix: no tanween

CONJ = ["", "\u0648" + A, "\u0641" + A]                                    # wa-, fa-
BI, LI, KA, LA, SA = "\u0628" + I, "\u0644" + I, "\u0643" + A, "\u0644" + A, "\u0633" + A
PREP = ["", BI, LI, KA, LA, SA]
ARTICLE = "\u0627\u0644" + SUK                                             # al-
ARTICLE_AFTER_LI = "\u0644" + SUK                                          # li-l-
# pronoun suffixes, longest first; the vowel before them belongs to the stem
SUFFIXES = [
    "\u0647" + SM + "\u0645" + SM + "\u0627",   # -humaa
    "\u0643" + SM + "\u0645" + SM + "\u0627",   # -kumaa
    "\u0647" + SM + "\u0645" + SM,              # -hum
    "\u0647" + SM + "\u0646" + SM,              # -hunna
    "\u0643" + SM + "\u0645" + SM,              # -kum
    "\u0643" + SM + "\u0646" + SM,              # -kunna
    "\u0647" + SM + "\u0627",                  # -haa
    "\u0646" + SM + "\u0627",                  # -naa
    "\u0646" + SM + "\u064A" + SM,              # -nii
    "\u0647" + SM,                             # -hu, -hi
    "\u0643" + SM,                             # -ka, -ki
]
# endings of an inflected perfect verb -> its 3rd person masculine singular (waDaEat -> waDaEa)
VERB_ENDINGS = [
    "(?<=\u064E)\u062A\u0652?$",                                            # -at
    "\u0652\u062A[\u064F\u064E\u0650]?(?:\u0645[\u064F\u0652]?\u0627?)?$",    # -tu -ta -ti -tum -tumaa
    "\u064F\u0648\u0627?$",                                                 # -uu(A)
    "\u0652\u0646\u064E?\u0627?$",                                          # -naa, -na
]
# sound plural and dual endings of a noun -> the singular's ending
PLURAL = [
    ("\u064F?\u0648\u0646" + M + "$", ""),                    # -uuna
    ("\u0650?\u064A\u0646" + M + "$", ""),                    # -iina
    ("\u064E?\u064A" + SUK + "\u0646" + M + "$", ""),         # -ayni
    ("\u064E?\u0627\u0646" + M + "$", ""),                    # -aani
    ("\u064E?\u0627\u062A" + M + "$", "\u064E\u0629"),        # -aat -> -a + ta marbuta
]
TA = "\u062A"
TA_MARBUTA = "\u0629"
HA = "\u0647"
HAMZAS = re.compile("[\u0621\u0623\u0624\u0625\u0626\u0622]")
TOBW = {chr(v): k for k, v in BUCKWALTER.items()}


@dataclass
class Match:
    stem: str                  # the stem as compared (Arabic, from the token)
    prefixes: str              # what was stripped before it
    suffix: str                # and after it
    root_ar: str               # Lane's root letters
    root_bw: str               # QAC-style root key
    passages: list[int]        # dict_segment ids, best first
    rule: str                  # 'headword' or 'headword_letters'
    pos: str                   # 'V' for a verb passage, else 'N'
    lemma_ar: str = ""         # the first passage's headword as Lane writes it
    singular: bool = False     # matched through a sound plural or dual ending
    entries: set[int] = field(default_factory=set)


def qac_root_key(root_ar: str) -> str | None:
    """Lane's Arabic root letters as a QAC-style key: any hamza A, alif maqsura y."""
    r = HAMZAS.sub("\u0627", unicodedata.normalize("NFC", root_ar or ""))
    r = re.sub("[\u064B-\u0655\u0670\\s]", "", r).replace("\u0649", "\u064A")
    key = "".join(TOBW.get(c, "?") for c in r)
    return key if key and not set(key) - t07.QAC_CONSONANTS else None


def letters(s: str) -> str:
    return re.sub(VOWELS, "", s)


def clean(token: str) -> str:
    t = unicodedata.normalize("NFD", token or "").strip()
    return re.sub("[\u0640\u06D6-\u06ED]", "", t).replace("\u0671", "\u0627")


def kind(pre: str, stem: str, suffix: str) -> str:
    """'N' if the token is plainly a noun, 'V' if plainly a verb, 'v' if more likely a verb
    (verb passages first, nouns not excluded), else ''."""
    body = re.sub("[\u064B-\u0652\u0654\u0655]+$", "", stem)
    end = re.sub("[\u0651\u0654\u0655]", "", stem[len(body):])   # a shadda or hamza mark says nothing
    if re.match("\u0627\u0644", stem):                  # the article, not stripped as a prefix
        return "N"
    after_conj = re.sub("^[\u0648\u0641]\u064E?", "", pre)
    if ("\u0627\u0644" in pre or re.match("\u0644\u0650?\u0644", after_conj) or re.match("[\u0628\u0643]", after_conj)
            or re.match("\u0644\u0650", after_conj) or re.search("[\u064B-\u064D\u064F\u0650]", end)
            or body.endswith(TA_MARBUTA)):
        return "N"
    if after_conj.startswith("\u0633") or "\u0652" in end or (suffix and not end):
        return "V"
    # a final fatha: a perfect verb, or a diptote or construct noun in the accusative
    return "v" if end == "\u064E" and not re.search("[\u0648\u064A]\u0646$", body) else ""


def splits(token: str) -> list[tuple[int, str, str, str, bool]]:
    """(affixes stripped, prefixes, stem, suffix, singular) for every reading of the token."""
    t = clean(token)
    # pausal -ah: a ta marbuta written as ha with sukun (al-aakhirah)
    t = re.sub("(?<=\u064E)\u0647\u0652$", TA_MARBUTA, t)
    heads: list[tuple[int, str, str]] = [(0, "", t)]
    for c in CONJ:
        for p in PREP:
            # li- takes the article as l- (lil-); sa- (future) is a verb prefix: no article
            arts = ["", ARTICLE_AFTER_LI] if p == LI else [""] if p == SA else ["", ARTICLE]
            for a in arts:
                if not (c or p or a):
                    continue
                m = re.match(c + p + a, t)
                if m and m.end() and len(letters(t[m.end():])) >= 2:
                    heads.append(((c != "") + (p != "") + (a != ""), t[:m.end()], t[m.end():]))
    out: list[tuple[int, str, str, str, bool]] = []
    seen = set()
    for n, pre, rest in heads:
        cands = [(n, pre, rest, "")]
        for sfx in SUFFIXES:
            m = re.search(sfx + "$", rest)
            if m and m.start() > 0 and len(letters(rest[:m.start()])) >= 2:
                stem = rest[:m.start()]
                cands.append((n + 1, pre, stem, rest[m.start():]))
                body = re.sub(VOWELS + "+$", "", stem)
                if body.endswith(TA):
                    cands.append((n + 1, pre, body[:-1] + TA_MARBUTA + stem[len(body):], rest[m.start():]))
        more = []
        for k, pr, stem, sf in cands:
            for pat in VERB_ENDINGS:
                if re.search(pat, stem):
                    v = re.sub(VOWELS + "*$", "", re.sub(pat, "", stem)) + "\u064E"
                    if len(letters(v)) >= 2:
                        more.append((k + 1, pr, v, sf + "|verb"))
        for k, pr, stem, sf in cands + more:
            if (pr, stem, sf, False) not in seen:
                seen.add((pr, stem, sf, False))
                out.append((k, pr, stem, sf, False))
            if sf.endswith("|verb"):
                continue
            for pat, rep in PLURAL:
                if re.search(pat, stem) and len(letters(re.sub(pat, "", stem))) >= 2:
                    sing = re.sub(pat, rep, stem)
                    if (pr, sing, sf, True) not in seen:
                        seen.add((pr, sing, sf, True))
                        out.append((k + 1, pr, sing, sf, True))
    out.sort(key=lambda x: x[0])
    return out


def _bare(token: str) -> str:
    return letters(re.sub("[\u0654\u0655\u0670\u0651]", "", clean(token)))


def name_forms(names: list[str]) -> set[str]:
    """Letter forms of tokens a text marks as personal names (h01's narrator > 0),
    each also without a leading wa- or fa-."""
    out = set()
    for t in names:
        b = _bare(t)
        out.add(b)
        if b[:1] in ("\u0648", "\u0641") and len(b) > 3:
            out.add(b[1:])
    return out


def is_name(token: str, forms: set[str]) -> bool:
    """The token's letters (without a leading wa- or fa-, then bi-, li- or ka-) are a
    marked name's. The
    fallback should skip these: Lane explains the word a name comes from (Qutayba,
    a dim. of qitb), not the person."""
    b = _bare(token)
    for c in (b, b[1:] if b[:1] in ("\u0648", "\u0641") else ""):
        if c and (c in forms or (c[:1] in ("\u0628", "\u0644", "\u0643") and c[1:] in forms)):
            return True
    return False


class HeadwordIndex:
    """Every Lane passage by its headwords: exact forms and letters only."""

    def __init__(self, passages: dict[int, list], lane_ar: dict[int, set[str]],
                 headword_ar: dict[int, str] | None = None):
        self.passages = passages
        self.lane_ar = lane_ar
        self.headword_ar = headword_ar or {}
        self.size = {e: len(ps) for e, ps in passages.items()}
        self.verb: set[int] = set()
        self.final_sukun: set[int] = set()   # headword ends in sukun: indeclinable (A^awo, mano)
        self.heads: dict[int, set[str]] = {}
        self.sharp: dict[int, set[str]] = {}
        self.exact: dict[str, list] = defaultdict(list)
        self.by_letters: dict[str, list[tuple[object, str]]] = defaultdict(list)
        for e, ps in passages.items():
            for p in ps:
                heads, sharp = set(p.heads), set(p.sharp_heads)
                head1 = unicodedata.normalize("NFD", (self.headword_ar.get(p.id) or "").strip().split(" ")[0])
                if head1.endswith("\u0652"):
                    self.final_sukun.add(p.id)
                if "`" in p.bw:      # a long a only Lane writes, as a small alif (Allah): 07's long_a_ok
                    heads |= p.loose
                    sharp |= p.loose
                if p.itype != "" or (t07.first_verb_passage(p, ps) and not t07.noun_head(p)):
                    self.verb.add(p.id)
                    first = unicodedata.normalize("NFD", (self.headword_ar.get(p.id) or "").split(" ")[0])
                    bare = re.sub(HA + VOWELS + "*$", "", first)    # xatamahu -> xatama
                    if bare != first and len(letters(bare)) >= 2:
                        heads.add(t07.headword_form(bare))
                        sharp.add(t07.headword_form(bare, keep_final_shadda=True))
                # a phrase's first word counts only when it holds the entry's root letters
                # (yawomN $amisN, under $ms, is not a passage on yawm)
                hw = (self.headword_ar.get(p.id) or "").strip()
                word = hw.split(" ")[0]
                if " " in hw and not self._has_root(e, word):
                    parts = {t07.headword_form(x) for x in re.split("[,\u060C]| \u0648 ", hw) if x.strip()}
                    if t07.headword_form(word) not in parts:
                        heads.discard(t07.headword_form(word))
                        sharp.discard(t07.headword_form(word, keep_final_shadda=True))
                self.heads[p.id], self.sharp[p.id] = heads, sharp
                for h in heads:
                    self.exact[h].append(p)
                for h in p.marked_heads:
                    self.by_letters[letters(h)].append((p, h))
        self.last_reason = ""

    def _has_root(self, entry: int, word: str) -> bool:
        """The word holds the strong letters of one of the entry's roots, in order (weak
        letters and hamza may change or drop: qaala, root qwl)."""
        w = "".join(TOBW.get(c, "") for c in letters(HAMZAS.sub("\u0627", unicodedata.normalize("NFD", word))))
        roots = self._roots(entry)
        for r in roots:
            it = iter(w)
            if all(c in it for c in r if c not in "wyA"):
                return True
        return not roots

    def _hits(self, stem: str, allow_letters: bool) -> tuple[str, list]:
        form = t07.headword_form(stem)
        if not form:
            return "", []
        hits = list({q.id: q for q in self.exact.get(form, [])}.values())
        if hits:
            sharp = t07.headword_form(stem, keep_final_shadda=True)
            vowel_end = bool(re.search("[\u064E\u064F\u0650][\u0651\u0654\u0655]*$", stem))
            return "headword", [p for p in hits if sharp in self.sharp[p.id]
                                and not (vowel_end and p.id in self.final_sukun)]
        if not allow_letters:
            return "", []
        marked = t07.headword_form(stem, keep_sukun=True)
        loose = [p for p, h in self.by_letters.get(letters(marked), []) if t07.compatible(marked, h)]
        return ("headword_letters", list({q.id: q for q in loose}.values())) if loose else ("", [])

    def _roots(self, entry: int) -> set[str]:
        return {r for r in (qac_root_key(a) for a in self.lane_ar.get(entry, set())) if r}

    def lookup(self, token: str, allow_letters: bool = False) -> Match | None:
        """allow_letters: also match by letters when no vowel contradicts (headword_letters).
        Off by default: on Quran words it gives one of 07's passages only 15% of the time."""
        self.last_reason = "no match"
        for _, pre, stem, sfx, singular in splits(token):
            verb_reading = sfx.endswith("|verb")
            sfx = sfx.removesuffix("|verb")
            k = "V" if verb_reading else kind(pre, stem, sfx)
            if (singular and k != "N") or len(letters(t07.headword_form(stem))) < 2:
                continue
            after_conj = re.sub("^[\u0648\u0641]\u064E?", "", pre)
            if re.fullmatch(SA, after_conj) and after_conj and k != "V":
                continue        # sa- only before an imperfect verb (sariyHata is not sa + riyHa)
            rule, hits = self._hits(stem, allow_letters)
            if k == "N":
                hits = [p for p in hits if p.id not in self.verb]
            elif k == "V":
                hits = [p for p in hits if p.id in self.verb]
            bare_stem = not after_conj and not sfx and not verb_reading    # wa-/fa- allowed
            if bare_stem and stem.endswith("\u0652"):
                # no noun (but a pausal one) and no perfect verb ends in a sukun: lam azal is
                # not the verb azala
                hits = [p for p in hits if p.id not in self.verb]
            after_prep = (not sfx and not verb_reading and after_conj != ""
                          and any(re.fullmatch(x, after_conj) for x in (BI, LI, KA)))
            if (bare_stem or after_prep) and re.search("\u064E$", stem) and not re.match("\u0627\u0644", stem):
                # a bare -a on a word Lane gives tanween: a diptote, so most likely a name
                # (ibn Fuhayrata, Abu Awanata); Lane explains the word, not the name
                hits = [p for p in hits if not re.search("[NKF]~?$", p.bw.split(" ")[0])]
            if not hits:
                continue
            roots = {e: self._roots(e) for e in {p.entry for p in hits}}
            keys = set().union(*roots.values())
            if len(keys) != 1:
                self.last_reason = "ambiguous"
                return None
            main = max(roots, key=lambda e: (self.size.get(e, 0), -e))
            hits = [p for p in hits if p.entry == main]
            form = t07.headword_form(stem)
            # a final fatha alone: a perfect verb first; before a pronoun suffix, a noun first
            # (rab~a-ka, your Lord: a noun's case vowel; a verb's object is no likelier)
            verb_first = k == "v" and not sfx
            hits.sort(key=lambda p: (form not in self.heads[p.id], " " in p.bw.strip(),
                                     verb_first == (p.id not in self.verb), p.seq))
            key = keys.pop()
            first = hits[0]
            root_ar = next((a for a in sorted(self.lane_ar.get(main, set())) if qac_root_key(a) == key), "")
            # Lane writes a doubled root with two letters (xl); QAC with three (xll)
            root_bw = key + key[-1] if len(key) == 2 else key
            return Match(stem, pre, sfx, root_ar, root_bw, [p.id for p in hits], rule,
                         "V" if first.id in self.verb else "N", self.headword_ar.get(first.id, ""), singular,
                         {main})
        return None
