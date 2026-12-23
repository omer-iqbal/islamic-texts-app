"""twin_roots - w/y twin roots: which of a root with w or y and its twin (w and y swapped) explains a
machine-analysed hadith word (h02 1.13).

Research fix 2 (research/word-linking-2026-12-23/; the user's yes, 2026-12-23). The analysers often
give a hollow or defective word the root with w where the dictionaries file it under y, or the
reverse: ma'na "meaning" is E-n-y, sara "became" S-y-r. Lane writes a weak verb's forms in their root
spelling (abawtu for aba, aTwafa for aTaafa), so a test on headings alone misleads; the rules, in order:

hollow_moves   a Form I hollow verb (C1, alif, C3) filed under both twin roots: the forms that show
               the middle letter decide, when one side has 3 or more and the other none:
               the imperfect (yasiru y, yaqulu w), the imperative (qulu w), the first-person perfect
               (qultu w; bi'tu shows nothing, since khiftu has a w root)
Decider.decide, for each stem:
    1 final letter  a Form I verb of three letters, without shadda, shows its root by its last letter:
                    alif maqsura y, alif w (aba "refused": '-b-y), when the twin has a verb paragraph
    2 a verb stays when its own root has a paragraph of its form
    3 a word stays when its own root has a paragraph headed by it (a verb's heading may carry an object
      pronoun or -at)
    4 headings      otherwise it moves to the twin root, if a paragraph of the twin is headed by it
"Headed by the word": the paragraph's first heading word has the word's letters and agreeing vowels,
as it stands (Lane heads sarahu "inclined it" under S-w-r, sara "became" under S-y-r); a verb's
paragraph has a form number (or is the entry's first, the bare verb, as 07 reads it), a noun's none.

Measured in the research on the whole hadith: 54 (lemma, root) pairs move, 1,954 uses: 29 for the
better (1,088 uses), 9 for the worse (91 uses, 82 of them from a wrong analysis), 11 names, 5 others;
the hollow rule moves 3 more (sara, 125 uses, right).
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Callable, Iterable

from word_forms import bare

SWAP = {"w": "y", "y": "w"}
BW2AR = {"A": "\u0621", "b": "\u0628", "t": "\u062A", "v": "\u062B", "j": "\u062C", "H": "\u062D", "x": "\u062E",
         "d": "\u062F", "*": "\u0630", "r": "\u0631", "z": "\u0632", "s": "\u0633", "$": "\u0634", "S": "\u0635",
         "D": "\u0636", "T": "\u0637", "Z": "\u0638", "E": "\u0639", "g": "\u063A", "f": "\u0641", "q": "\u0642",
         "k": "\u0643", "l": "\u0644", "m": "\u0645", "n": "\u0646", "h": "\u0647", "w": "\u0648", "y": "\u064A"}
HAMZA_LETTERS = set("\u0621\u0623\u0625\u0624\u0626\u0622\u0627\u0671")
FATHA, DAMMA, KASRA, SHADDA, SUKUN, DAGGER = "\u064E", "\u064F", "\u0650", "\u0651", "\u0652", "\u0670"
MARKS = "[\u064B-\u0652]*"
# an object pronoun at the end of a verb heading (raabanii, Eanaahu), and the feminine ending (Haadat)
OBJECT = re.compile("(?:\u0647" + MARKS + "(?:\u0645" + MARKS + "(?:\u0627)?|\u0627|\u0646\u0651" + MARKS + ")?|\u0643"
                    + MARKS + "(?:\u0645" + MARKS + ")?|\u0646" + MARKS + "[\u064A\u0627\u0649])" + MARKS + "$")
FEM = re.compile("\u064E?\u062A\u0652?$")

# Words whose dagger alif ordinary spelling leaves out (ilah, Allah, hadha, dhalika, lakin, rahman, ha'ula'i,
# ula'ika, samawat), as bare letters: every other dagger alif is an alif.
DAGGER_DROPPED = {"\u0627\u0644\u0647", "\u0627\u0644\u0644\u0647", "\u0647\u0630\u0627", "\u0630\u0644\u0643",
                  "\u0644\u0643\u0646", "\u0631\u062D\u0645\u0646", "\u0647\u0648\u0644\u0627\u0621",
                  "\u0627\u0648\u0644\u0627\u064A\u0643", "\u0633\u0645\u0648\u062A"}
HAMZAS = str.maketrans({"\u0621": "\u0627", "\u0624": "\u0627", "\u0626": "\u0627"})
VOWELS = set("\u064B\u064C\u064D\u064E\u064F\u0650\u0651\u0652")      # sukun kept: Hasob is not Hasib
CASE = set("\u064B\u064C\u064D\u064E\u064F\u0650\u0652")             # what a last letter may carry: dropped
SEATS = str.maketrans({"\u0623": "\u0621", "\u0625": "\u0621", "\u0624": "\u0621", "\u0626": "\u0621",
                       "\u0649": "\u0627"})


def twins(root: str) -> list[str]:
    """The root with each w or y swapped, and with all swapped when it has two."""
    idx = [i for i, c in enumerate(root) if c in SWAP]
    out = [root[:i] + SWAP[root[i]] + root[i + 1:] for i in idx]
    if len(idx) > 1:
        out.append("".join(SWAP.get(c, c) for c in root))
    return out


def _dagger_variants(s: str) -> set[str]:
    """The word as written in full (waHidah with its alif), and for the few words spelt without it, also so."""
    s = (s or "").split(" ")[0].replace("\u0671", "\u0627")
    full = s.replace("\u0648" + DAGGER, "\u0627").replace(DAGGER, "\u0627")
    short = s.replace(DAGGER, "")
    b = bare(short)
    if b.startswith("\u0627\u0644") and b not in DAGGER_DROPPED:
        b = b[2:]
    dropped = DAGGER_DROPPED | {x[2:] for x in DAGGER_DROPPED if x.startswith("\u0627\u0644")}
    return {full, short} if DAGGER in s and b.lstrip("\u0648\u0641") in dropped else {full}


def _loose(b: str) -> str:
    """Bare letters with a final alif as ya, every hamza as alif, a doubled alif once."""
    if b.endswith("\u0627") and len(b) > 2:
        b = b[:-1] + "\u064A"
    return b.translate(HAMZAS).replace("\u0627\u0627", "\u0627")


def _letters_only(s: str) -> set[str]:
    """A heading or lemma reduced for comparison (each dagger-alif reading): its first word, letters only,
    without the article."""
    out = set()
    for v in _dagger_variants(s):
        b = _loose(bare(v))
        if b.startswith("\u0627\u0644") and len(b) > 3:
            b = b[2:]
        out.add(b)
    return out


def _units(s: str) -> list[list[tuple[str, set[str]]]]:
    """The word as (letter, marks) units, each dagger-alif reading: short vowels, sukun and shadda kept; without
    the article, the last letter's vowel or tanween, or a fatha before alif; hamza seats alike."""
    out = []
    for v in _dagger_variants(s):
        v = ("\u0621\u0627" + v[1:] if v[:1] == "\u0622" else v).replace("\u0622", "\u0627").translate(SEATS)
        us: list[tuple[str, set[str]]] = []
        for c in v:
            if c in VOWELS and us:
                us[-1][1].add(c)
            elif "\u0621" <= c <= "\u064A":
                us.append((c, set()))
        if len(us) > 3 and us[0][0] == "\u0627" and us[1][0] == "\u0644":
            us = us[2:]
            us[0][1].discard(SHADDA)                       # a sun letter takes the article's lam
        for i in range(len(us) - 1):
            if us[i + 1][0] == "\u0627":
                us[i][1].discard(FATHA)
        if us:
            us[-1][1].difference_update(CASE)
        out.append(us)
    return out


def compatible(head: str, lemma: str) -> bool:
    """The same letters, and the same short vowels, sukun and shadda wherever both words write them."""
    for ua in _units(head):
        for ub in _units(lemma):
            if len(ua) == len(ub) and all(x[0] == y[0] and (x[1] <= y[1] or y[1] <= x[1]) for x, y in zip(ua, ub)):
                return True
    return False


def same_word(a: str, lemma: str) -> bool:
    """Same letters (a madda alif inside a word as alif, a first hamzated or wasla alif as alif) and agreeing
    vowels."""
    def norm(x: str) -> str:
        x = x[:1] + x[1:].replace("\u0622", "\u0627")
        return re.sub("^[\u0623\u0625\u0671]", "\u0627", x)
    a, lemma = norm(a), norm(lemma)
    return bool(_letters_only(a) & _letters_only(lemma)) and compatible(a, lemma)


def heads_word(hw: str | None, lemma: str) -> bool:
    """The heading's first word is the word itself, as it stands."""
    first = (hw or "").split(" ")[0]
    return bool(first) and same_word(first, lemma)


def heads_verb(hw: str | None, lemma: str) -> bool:
    """A verb heading's first word is the verb, with an object pronoun or the feminine ending taken off."""
    first = (hw or "").split(" ")[0]
    if not first:
        return False
    forms = {first, OBJECT.sub("", first), FEM.sub("", first), FEM.sub("", OBJECT.sub("", first))}
    return any(f and len(bare(f)) >= 2 and same_word(f, lemma) for f in forms)


def _letter(ar: str, c: str) -> bool:
    """The Arabic letter [ar] is the root's letter [c] (QAC's key: any hamza A)."""
    return ar in HAMZA_LETTERS if c == "A" else BW2AR.get(c) == ar


def final_letter(token: str, root: str, form: str = "1") -> str | None:
    """'y' or 'w' when [token] is a Form I defective verb in the perfect, third person masculine singular
    (ramaa, da'aa) of [root]: a last alif maqsura shows y, a last alif w. Only a word of three letters
    (wa or fa taken off), without shadda."""
    if root[-1:] not in SWAP or len(root) != 3 or form != "1" or SHADDA in token:
        return None
    b = re.sub("[\u064B-\u0652\u0670\u0640]", "", token)     # vowels only: alif maqsura stays itself
    if len(b) == 4 and b[0] in "\u0648\u0641":
        b = b[1:]
    if len(b) != 3 or not (_letter(b[0], root[0]) and _letter(b[1], root[1])):
        return None
    return {"\u0649": "y", "\u0627": "w"}.get(b[2])


class Decider:
    """Rules 1-4: which of a w/y root and its twin a stem is linked under.

    passages: Lane's passages by entry (07's Passage: id, entry, seq, itype, bw); headword_ar: each
    passage's Arabic heading; root_links: root -> [(entry, passage or None)]; link_root: the links of a
    root root_links lacks ([] when it has none); first_verb: 07's first_verb_passage."""

    def __init__(self, passages: dict, headword_ar: dict[int, str], root_links: dict,
                 link_root: Callable[[str], list], first_verb: Callable):
        self.passages, self.headword_ar = passages, headword_ar
        self.root_links, self.link_root, self.first_verb = root_links, link_root, first_verb
        self._cand: dict[str, list] = {}
        self._memo: dict[tuple, tuple[str | None, str]] = {}

    def cand(self, root: str) -> list:
        if root not in self._cand:
            links = self.root_links.get(root) or self.link_root(root)
            self._cand[root] = [p for e, s in links for p in self.passages.get(e, []) if s is None or p.id == s]
        return self._cand[root]

    def is_verb(self, p) -> bool:
        return p.itype != "" or self.first_verb(p, self.passages[p.entry])

    def headed(self, root: str, lemma: str, verb: bool) -> bool:
        return any(self.is_verb(p) == verb and heads_word(self.headword_ar.get(p.id), lemma) for p in self.cand(root))

    def headed_loose(self, root: str, lemma: str) -> bool:
        return any(self.is_verb(p) and heads_verb(self.headword_ar.get(p.id), lemma) for p in self.cand(root))

    def has_form(self, root: str, form: str) -> bool:
        return any(p.itype == form or (form == "1" and self.first_verb(p, self.passages[p.entry]))
                   for p in self.cand(root))

    def decide(self, lemma: str, root: str, verb: bool, form: str, token: str) -> tuple[str | None, str]:
        """(the twin root or None, why)."""
        if verb:
            ev = final_letter(token, root, form)
            if ev and ev != root[-1]:
                twin = root[:-1] + ev
                if any(self.is_verb(p) for p in self.cand(twin)):
                    return twin, "final letter"
            elif ev:
                return None, "kept: the final letter is the root's"
        k = (lemma, root, verb, form)
        if k not in self._memo:
            self._memo[k] = self._decide(lemma, root, verb, form)
        return self._memo[k]

    def _decide(self, lemma: str, root: str, verb: bool, form: str) -> tuple[str | None, str]:
        if verb and self.has_form(root, form):
            return None, "kept: the root has a paragraph of the verb's form"
        if self.headed(root, lemma, verb) or (verb and self.headed_loose(root, lemma)):
            return None, "kept: the root has a paragraph headed by the word"
        for t in twins(root):
            if self.headed(t, lemma, verb):
                return t, "headings"
        return None, "kept: no paragraph headed by the word in either root"


def middle_letter(token: str, root_ar: str) -> str | None:
    """What a Form I hollow verb's [token] shows of its middle letter: 'w', 'y', 'a' (an alif: nothing) or
    None. The imperative (qulu) and the first-person perfect (qultu) show w; the imperfect shows its
    middle letter (yasiru y, yaqulu w)."""
    w = token
    if bare(w)[:1] in "\u0648\u0641" and len(bare(w)) > 3:
        w = re.sub("^[\u0648\u0641][\u064B-\u0652]*", "", w)
    c1 = bare(root_ar.replace(" ", ""))[:1]
    if bare(w)[:1] == c1 and re.match("^." + DAMMA + "\u0648", w):
        return "w"
    if bare(w)[:1] == c1 and re.match("^." + DAMMA + "[^\u0627\u0648\u064A]" + SUKUN + "\u062A", w):
        return "w"
    m = re.match("^[\u064A\u062A\u0646\u0623]" + FATHA + "(.)([\u064E\u064F\u0650\u0652]?)([\u0627\u0648\u064A])"
                 "([\u064B-\u0652]*)(.)", w)
    if not m or bare(m.group(1)) != c1:
        return None
    v, mid, after = m.group(2), m.group(3), m.group(4)
    if mid == "\u064A" and v in (KASRA, "") and SUKUN not in after:
        return "y"
    if mid == "\u0648" and v in (DAMMA, "") and SUKUN not in after:
        return "w"
    return "a" if mid == "\u0627" else None


def hollow_moves(stems: Iterable[tuple[str, str, str, str]]) -> tuple[dict[tuple[str, str], str], dict]:
    """The Form I hollow verbs filed under both twin roots whose forms decide: (lemma_ar, root) -> the
    root to move to. [stems]: (lemma_ar, root_bw, root_ar, token) of every verb stem, one per token.
    Also, for the report, each moved lemma's counts of the forms: {(lemma_ar, root): Counter}."""
    ev: dict[tuple[str, str], Counter] = defaultdict(Counter)
    filed: dict[tuple[str, str], set[str]] = defaultdict(set)
    for lemma, root, root_ar, token in stems:
        if not lemma or len(root) != 3 or root[1] not in SWAP:
            continue
        lb = bare(lemma)
        if len(lb) != 3 or lb[1] != "\u0627":
            continue
        filed[(lemma, root[0] + root[2])].add(root)
        shown = middle_letter(token, root_ar or "".join(BW2AR.get(c, "") for c in root))
        if shown:
            ev[(lemma, root)][shown] += 1
    moves, why = {}, {}
    for (lemma, ends), roots in filed.items():
        if len(roots) < 2:
            continue
        tot = Counter()
        for r in roots:
            tot.update(ev[(lemma, r)])
        win = "y" if tot["y"] >= 3 and tot["w"] == 0 else ("w" if tot["w"] >= 3 and tot["y"] == 0 else None)
        if not win:
            continue
        for r in roots:
            if r[1] != win:
                moves[(lemma, r)] = r[0] + win + r[2]
                why[(lemma, r)] = tot
    return moves, why
