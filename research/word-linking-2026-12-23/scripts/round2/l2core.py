"""l2core: research only (scratchpad; nothing in the pipeline or the app changes).

Candidate readings of a word from the local tools, with the general fixes found on the 80-word sample:
  - farahidi gets the shadda before the vowel (it reads nothing the other way round);
  - the written vowels are compared without the case ending: the last letter, the letter before a pronoun
    suffix, the letter before a tanween alif;
  - a stem match is checked against the written vowels as well;
  - a function word keeps no root and never merges with a noun or a verb;
  - a word written as la/ma/ya joined to a known word is read as that word.
A Registry gives one id to one reading from any tool: same letters, vowels that do not contradict, same root.
Arabic constants are escapes; nothing here prints Arabic.
"""
import math
import unicodedata
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(HERE))
import eval_lookup as ev  # noqa: E402
import word_forms as wf  # noqa: E402
import analyser_vote as av  # noqa: E402
import pilot as pl  # noqa: E402
import r2rules as R2  # noqa: E402
from local1 import letters, wkey, Lexicon, strip_wa  # noqa: E402,F401

PRON = sorted(["\u0647", "\u0647\u0627", "\u0647\u0645\u0627", "\u0647\u0645", "\u0647\u0646", "\u0643",
               "\u0643\u0645\u0627", "\u0643\u0645", "\u0643\u0646", "\u064A", "\u0646\u0627", "\u0646\u064A"],
              key=len, reverse=True)
JOINED = ["\u0644\u0627", "\u0645\u0627", "\u064A\u0627"]   # la, ma, ya written onto the next word
FUNC_TYPES = ("\u0625\u0634\u0627\u0631\u0629", "\u0645\u0648\u0635\u0648\u0644", "\u0636\u0645\u064A\u0631",
              "\u0627\u0633\u062A\u0641\u0647\u0627\u0645", "\u0634\u0631\u0637", "\u062C\u0631",
              "\u0646\u0627\u0633\u062E", "\u062A\u0648\u0643\u064A\u062F", "\u0646\u0641\u064A")
PN_TYPE = "\u0627\u0633\u0645 \u0639\u0644\u0645"
FA_P, FA_V = "\u062D\u0631\u0641", "\u0641\u0639\u0644"
ANALYSERS = ("farahidi", "camel", "qalsadi")


def shadda_first(w):
    return re.sub("([\u064B-\u0650\u0652])\u0651", "\u0651\\1", w)


def free_positions(cells, bare):
    """Letters whose vowel is the case or mood ending, or may change with a pronoun suffix."""
    n = len(cells)
    free = {n - 1}
    if n >= 2 and cells[-1][0] == "A":
        free.add(n - 2)
    for s in PRON:
        if bare.endswith(s) and len(bare) - len(s) >= 2:
            free |= set(range(max(0, n - len(s) - 1), n))
            break
    return free


def compat_cells(a, b, free):
    """Round 2: a shadda is checked on every letter, the last included, and a written sukun is no shadda."""
    if not b:
        return False
    if not any(v or sh for _, v, sh in b):
        return [x[0] for x in a] == [x[0] for x in b]
    if [x[0] for x in a] != [x[0] for x in b]:
        return [x[0] for x in a if x[0] != "A"] == [x[0] for x in b if x[0] != "A"]
    for i, ((_, v1, s1), (_, v2, s2)) in enumerate(zip(a, b)):
        if s1 and not s2:
            return False
        if s2 and not s1 and v1 and (v1 == "o" or i not in free):
            return False
        if i in free:
            continue
        if v1 and v2 and v1 != v2:
            return False
    return True


SEATS = set("\u0623\u0625\u0622")


HAMZAS = set("\u0621\u0622\u0623\u0624\u0625\u0626")


def seat_ok(token, reading):
    """A hamza seat written on the first letter must be the reading's: in is never anna. Later seats vary with
    the case ending and the edition (al-sada'i, mas'ul), so they are not compared."""
    t, r = R2.bare_h(token), R2.bare_h(reading)
    if len(t) != len(r) or not t:
        return True
    x, y = t[0], r[0]
    if x in SEATS and y in SEATS and x != y:
        return False
    if x in ("\u0623", "\u0625") and y == "\u0627":
        return False
    # a hamza the text writes later in the word is a hamza in the reading too (ta'ama is not tamma); the
    # reverse is allowed, since texts often leave a hamza out
    for x, y in zip(t[1:], r[1:]):
        if x in HAMZAS and y not in HAMZAS:
            return False
    return True


def has_tanween(w):
    c = av.cells(w)
    return bool(c) and (c[-1][1] in ("F", "N", "K") or (len(c) >= 2 and c[-1][0] == "A" and c[-2][1] == "F"))


SUN = set("\u062A\u062B\u062F\u0630\u0631\u0632\u0633\u0634\u0635\u0636\u0637\u0638\u0644\u0646")


def sun_index(b):
    """The letter after the article when it is a sun letter (its shadda is written in some texts, not others)."""
    if len(b) > 2 and b.startswith("\u0627\u0644"):
        k = 2
    elif len(b) > 3 and b[0] in "\u0648\u0641\u0628\u0643" and b[1:3] == "\u0627\u0644":
        k = 3
    elif len(b) > 2 and b.startswith("\u0644\u0644"):
        k = 2
    else:
        return None
    return k if b[k] in SUN else None


def compat(token, reading):
    a, b = av.cells(token), av.cells(reading)
    k = sun_index(R2.bare_h(token))
    if k is not None and k < len(a) and k < len(b) and a[k][2] and not b[k][2]:
        a = list(a)
        a[k] = (a[k][0], a[k][1], 0)
    return compat_cells(a, b, free_positions(a, wf.bare(token))) and seat_ok(token, reading)


def after_letters(w, k):
    """The word without its first k letters (their marks go with them)."""
    n = 0
    for i, c in enumerate(w):
        if ("\u0621" <= c <= "\u064A" and c != "\u0640") or c == "\u0671":
            if n == k:
                return w[i:]
            n += 1
    return ""


def fa_class(x):
    t = str(getattr(x, "type", "") or "")
    if x.pos == FA_P or any(f in t for f in FUNC_TYPES):
        return "P", False
    if x.pos == FA_V:
        return "V", False
    return "N", t == PN_TYPE


def qac_class(tag):
    if tag == "V":
        return "V", False
    if tag in ("N", "ADJ"):
        return "N", False
    if tag == "PN":
        return "N", True
    return "P", False


def camel_class(p):
    p = p or ""
    if p.startswith("verb"):
        return "V", False
    if p == "noun_prop":
        return "N", True
    if p.startswith("noun") or p.startswith("adj"):
        return "N", False
    return "P", False


def parse_index(s):
    return [(int(x.split("*")[0]), int(x.split("*")[1])) for x in s.split(" ")]


class Tools:
    """The local tools, loaded once per process."""

    def __init__(self):
        import farahidi
        self.forms, self.ana = ev.load()
        self.fa = farahidi.Analyzer()
        self.dis = farahidi.Disambiguator(analyzer=self.fa)
        v = av.Voter()
        self.camel, self.qal = v._camel, v._qalsadi

    def _ana(self, aid, src, n):
        s, pos, lem, root, rbw = ev.stem(self.ana, aid)
        pc, pn = qac_class(pos)
        return (lem, root, pc, pn, src, n)

    def raw(self, w, depth=0):
        """[(lemma, raw root, class, proper noun, source, count)] for a word out of context."""
        out = []
        b = wf.bare(w)
        if len(b) < 2:
            return out
        v = self.forms.get(("v", wf.normalized(w)))
        if v:
            out += [self._ana(aid, "exact", n) for aid, n in parse_index(v)]
        lb = self.forms.get(("b", b))
        if lb:
            out += [self._ana(aid, "letters", n) for aid, n in parse_index(lb)
                    if compat(w, ev.whole(self.ana, aid))]
        try:
            for x in self.fa.analyze(shadda_first(w)):
                pc, pn = fa_class(x)
                out.append((x.lemma, x.root or "", pc, pn, "farahidi", 1))
        except Exception:  # noqa: BLE001
            pass
        try:
            for a in self.camel.analyze(w):
                if a.get("diac") and compat(w, a["diac"]):
                    pc, pn = camel_class(a.get("pos"))
                    out.append((re.sub(r"_\d+$", "", a.get("lex") or ""), (a.get("root") or "").replace(".", ""),
                                pc, pn, "camel", 1))
        except Exception:  # noqa: BLE001
            pass
        try:
            for q in self.qal.check_word(w) or []:
                d = vars(q)
                t = d.get("type") or ""
                if t != "unknown" and d.get("vocalized") and compat(w, d["vocalized"]):
                    pc = "V" if t.startswith("Verb") else "N" if t.startswith("Noun") else "P"
                    out.append((d.get("lemma") or d.get("original") or "", d.get("root") or "", pc, False,
                                "qalsadi", 1))
        except Exception:  # noqa: BLE001
            pass
        if not out:
            out = self.stem_matches(w, b)
        if out and has_tanween(w):
            out = [r for r in out if r[2] != "V"] or out
        if not out and depth == 0:
            for j in JOINED:
                if b.startswith(j) and len(b) - len(j) >= 3:
                    rest = after_letters(w, len(j))
                    out = [r[:4] + (r[4] + "+joined", r[5]) for r in self.raw(rest, 1)]
                    if out:
                        break
        return out

    def stem_matches(self, w, b):
        """The word index by stem (clitics stripped), only where the stem's written vowels agree."""
        cells = av.cells(w)
        if len(cells) != len(b):
            return []
        out = []
        for s in ev.stems_of(b)[1:]:
            a = self.forms.get(("s", s))
            if not a:
                continue
            probe = s if s in b else (s[:-1] + "\u062A" if s.endswith("\u0629") else s)
            i = b.find(probe)
            if i < 0:
                continue
            part = cells[i:i + len(s)]
            for aid, n in parse_index(a):
                segs = self.ana[aid][1]
                stem_form = next((f[2] for f in segs if f[0] == "STEM"), "")
                sc = av.cells(stem_form)
                free = {len(part) - 1} | ({len(part) - 2} if len(part) >= 2 and part[-1][0] == "A" else set())
                if len(sc) == len(part) and compat_cells(part, sc, free):
                    out.append(self._ana(aid, "stem", n))
            if out:
                break
        return out


def lemma_cells(lem):
    c = [list(x) for x in av.cells(lem)]
    if len(c) >= 2 and c[-1][0] in ("y", "A") and c[-2][1] == "a":
        c[-1][0] = "A"
    return c


def fine_key(lem, lc):
    """Round 2: the letter key keeps the hamza seats (plain alif, hamza on or under alif, madda, lone hamza,
    hamza on waw or ya): kana and ka'anna, ata and ata (gave), atla'a and ittala'a stay apart."""
    letters = [ch for ch in unicodedata.normalize("NFC", lem)
               if ("\u0621" <= ch <= "\u064A" and ch != "\u0640") or ch == "\u0671"]
    out = []
    for i, cell in enumerate(lc):
        ch = letters[i] if i < len(letters) else ""
        if cell[0] == "A" and ch in "\u0621\u0622\u0623\u0624\u0625\u0626" and not (i == len(lc) - 1 and ch in
                                                                                       "\u064A\u0649"):
            out.append(ch)
        else:
            out.append(cell[0])
    return "".join(out)


def agree(c1, c2):
    n = 0
    for (_, v1, s1), (_, v2, s2) in zip(c1, c2):
        if v1 and v2:
            if v1 != v2:
                return -1
            n += 1
            if s1 != s2:
                return -1
        if s1 and s2:
            n += 1
    return n


def root_compat(r1, r2):
    return not r1 or not r2 or r1 == r2 or wkey(r1) == wkey(r2)


def root_same(r1, r2):
    """For the word list: w and y are one letter, but a hamza is not a weak letter (sa'il 'asking' and sa'il
    'flowing' are two roots in the dictionaries)."""
    if not r1 or not r2 or r1 == r2:
        return True
    if len(r1) != len(r2):
        return False
    for x, y in zip(r1, r2):
        if x == y or (x in "\u0648\u064A" and y in "\u0648\u064A"):
            continue
        if "#" in (x, y) and x in "\u0648\u064A\u0621#" and y in "\u0648\u064A\u0621#":
            continue      # an unsure weak or hamza letter, never a consonant
        return False
    return True


class Registry:
    """One id per reading, whichever tool gave it."""

    def __init__(self, lex):
        self.lex = lex
        self.groups = defaultdict(list)
        self.entries = []

    def root(self, raw, pc):
        if pc == "P":
            return ""
        r = raw or ""
        if r in ("NTWS", "-", "None") or not r.strip("#"):
            return ""
        k = letters(r)
        return self.lex.fix(k) if k else ""

    def get(self, lemma, raw_root, pc):
        lem = pl.lemma_key(lemma)
        lc = lemma_cells(lem)
        if not lc:
            return None
        root = self.root(raw_root, pc)
        key = (pc, fine_key(lem, lc))
        best, best_agree = None, -1
        for e in self.groups[key]:
            if not root_same(e["root"], root):
                continue
            ag = agree(e["cells"], lc)
            if ag > best_agree:
                best, best_agree = e, ag
        shown = re.sub(r"_\d+$", "", lemma)
        if best is None:
            best = {"id": len(self.entries), "lemma": lem, "cells": lc, "root": root, "pc": pc, "shown": shown}
            self.entries.append(best)
            self.groups[key].append(best)
        else:
            if (not best["root"] or "#" in best["root"]) and root and "#" not in root:
                best["root"] = root
            if sum(bool(v) + s for _, v, s in lc) > sum(bool(v) + s for _, v, s in best["cells"]):
                best["cells"], best["lemma"], best["shown"] = lc, lem, shown
        return best["id"]

    def merge(self, raw):
        """Raw readings of one word -> {id: {ex, lt, st, src set, pn, joined}}."""
        out = {}
        for lem, root, pc, pn, src, n in raw:
            if not lem:
                continue
            i = self.get(lem, root, pc)
            if i is None:
                continue
            c = out.setdefault(i, {"ex": 0, "lt": 0, "st": 0, "src": set(), "pn": False, "joined": False})
            base = src.replace("+joined", "")
            c["joined"] |= src.endswith("+joined")
            if base == "exact":
                c["ex"] += n
            elif base == "letters":
                c["lt"] += n
            elif base == "stem":
                c["st"] += n
            else:
                c["src"].add(base)
            c["pn"] |= pn
        return out


W = {"ex": 1.0, "lt": 0.6, "st": 0.3, "an": 0.6, "ctx": 1.5, "prior": 0.5, "head": 1.0, "unk": -1.5,
     "fem": 0.8, "stored": 3.0}


def score(i, c, ctx_id, prior, reg, lex, w=W, extra=0.0):
    e = reg.entries[i]
    s = extra
    if c.get("stored"):
        s += w["stored"]
    s += _score(e, i, c, ctx_id, prior, lex, w)
    return s


def _score(e, i, c, ctx_id, prior, lex, w):
    s = w["ex"] * math.log1p(c["ex"]) + w["lt"] * math.log1p(c["lt"]) + w["st"] * math.log1p(c["st"])
    s += w["an"] * len(c["src"] & set(ANALYSERS))
    if ctx_id is not None and i == ctx_id:
        s += w["ctx"]
    s += w["prior"] * math.log1p(prior.get(i, 0))
    if e["root"] and lex.headword(e["root"], e["lemma"]):
        s += w["head"]
    if e["root"] and "#" not in e["root"] and not lex.known(e["root"]):
        s += w["unk"]
    return s
