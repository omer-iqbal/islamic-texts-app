"""local1: the reading of a word in context from local tools only (no language model), compared on a fresh
sample with the app's current lookup (A) and farahidi in context (B).

C = local1:
  candidates   the hadith word index (exact vowelled form, and letters with vowels that agree), farahidi,
               CAMeL and Qalsadi (readings the written vowels allow);
  roots        put in one spelling; a root no dictionary has is replaced by the one dictionary root that
               differs only in a weak letter or hamza;
  names        after ibn/bin/abu/abi/aba/umm/bint, or a form the hadith isnads leave unanalysed (a narrator's
               name) after an isnad word or before ibn/bin: NAME;
  choice       fixed weights, set before looking at this sample: the times the hadith and Quran give the
               reading to this exact vowelled form (strongest), farahidi's choice in this sentence, the reading
               being a headword of its root in Lane, Salmone or Lisan, the number of analysers giving it, and
               the times the hadith give it to these letters.

Writes the sample (context; A, B, C; C's candidates) to OUT for judging; prints ASCII counts only.
Usage: .venv\\Scripts\\python.exe -I local1.py OUT [PER_STRATUM] [SEED]
"""
import math
import random
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_lookup as ev  # noqa: E402
import pilot as pl  # noqa: E402
import word_forms as wf  # noqa: E402
import analyser_vote as av  # noqa: E402
from arabic import BUCKWALTER  # noqa: E402

HAMZA_ALIF = set("\u0621\u0623\u0625\u0622\u0624\u0626\u0627\u0671")
INTRO = {wf.bare(x) for x in ["\u0627\u0628\u0646", "\u0628\u0646", "\u0628\u0646\u062A", "\u0627\u0628\u0646\u0629",
                              "\u0623\u0628\u0648", "\u0623\u0628\u064A", "\u0623\u0628\u0627", "\u0623\u0645"]}
ISNAD = {wf.bare(x) for x in ["\u0639\u0646", "\u062D\u062F\u062B\u0646\u0627", "\u0623\u062E\u0628\u0631\u0646\u0627",
                              "\u062D\u062F\u062B\u0646\u064A", "\u0623\u062E\u0628\u0631\u0646\u064A",
                              "\u0633\u0645\u0639\u062A", "\u062B\u0646\u0627", "\u0623\u0646\u0628\u0623\u0646\u0627"]}
BEN = {wf.bare("\u0627\u0628\u0646"), wf.bare("\u0628\u0646")}
ALLAH = {wf.bare("\u0627\u0644\u0644\u0647"), wf.bare("\u0627\u0644\u0631\u062D\u0645\u0646")}
W = {"\u0648", "\u064A", "\u0621", "#"}


def letters(root):
    """Root letters, one spelling: any hamza or alif as hamza, alif maqsura as ya; a two-letter root doubled."""
    r = unicodedata.normalize("NFC", root or "")
    if r and r.isascii() and r not in ("NTWS", "-"):
        r = "".join(chr(BUCKWALTER[c]) if c in BUCKWALTER else c for c in r)
    out = []
    for c in r:
        if c in HAMZA_ALIF:
            out.append("\u0621")
        elif c == "\u0649":
            out.append("\u064A")
        elif c == "#" or "\u0628" <= c <= "\u064A" or c == "\u0629":
            out.append(c)
    k = "".join(out)
    return k + k[-1] if len(k) == 2 else k


def wkey(k):
    return "".join("W" if c in W else c for c in k)


def strip_wa(b):
    return b[1:] if len(b) > 3 and b[0] in "\u0648\u0641" else b


class Lexicon:
    def __init__(self):
        lane = sqlite3.connect(f"{ev.ASSETS}/lane.sqlite")
        content = sqlite3.connect(f"{ev.ASSETS}/content.sqlite")
        self.exact = set()
        for (r,) in lane.execute("SELECT DISTINCT root_ar FROM dict_entry_root"):
            self.exact.add(letters(r))
        for (r,) in lane.execute("SELECT DISTINCT root_ar FROM salmone_entry"):
            self.exact.add(letters(r))
        for (r,) in content.execute("SELECT root_ar FROM root"):
            self.exact.add(letters(r))
        self.by_w = defaultdict(set)
        for k in self.exact:
            self.by_w[wkey(k)].add(k)
        for (r,) in lane.execute("SELECT DISTINCT root_bw FROM lisan_record WHERE root_bw IS NOT NULL"):
            self.by_w[wkey(letters(r))]
        self.heads = set()
        q = ("SELECT r.root_ar, s.headword_ar FROM dict_segment s JOIN dict_entry_root r ON r.entry_id = s.entry_id "
             "WHERE s.headword_ar IS NOT NULL")
        rows = list(lane.execute(q))
        rows += list(lane.execute("SELECT e.root_ar, s.headword_ar FROM salmone_segment s "
                                  "JOIN salmone_entry e ON e.id = s.entry_id"))
        rows += [(r, l) for r, l in lane.execute("SELECT root_bw, lemma_ar FROM lisan_word")]
        for r, h in rows:
            k = wkey(letters(r))
            for t in ev.TOK.findall(h or ""):
                b = wf.bare(t)
                self.heads.add((k, b))
                if b.startswith("\u0627\u0644") and len(b) > 3:
                    self.heads.add((k, b[2:]))

    def fix(self, k):
        """The root as the dictionaries spell it, when one differs only in a weak letter or hamza."""
        if not k or k in self.exact:
            return k
        same = self.by_w.get(wkey(k), set())
        return next(iter(same)) if len(same) == 1 else k

    def known(self, k):
        return bool(k) and wkey(k) in self.by_w

    def headword(self, k, lemma):
        return (wkey(k), wf.bare(lemma)) in self.heads


def name_forms():
    h = sqlite3.connect(f"{ev.ASSETS}/hadith.sqlite")
    pn = {i for i, segs in h.execute("SELECT id, segments FROM hadith_analysis")
          if any(s.split("\t")[0] == "STEM" and s.split("\t")[1] == "PN" for s in segs.split("\n"))}
    c = Counter()
    for (w,) in h.execute("SELECT words FROM hadith_text"):
        for line in w.split("\n"):
            f = line.split("\t")
            if f[3] == "i" and (not f[4] or int(f[4]) in pn):
                c[strip_wa(wf.bare(f[0]))] += 1
    return {b for b, n in c.items() if n >= 2 and len(b) >= 3}


def candidates(w, forms, ana, an, voter, lex):
    """{(root, lemma key): [lemma, root, pos, evidence]} for a word out of context."""
    out = {}

    def add(lem, root, pos, src, n=0):
        if not lem:
            return
        k = lex.fix(letters(root)) if root and root not in ("NTWS", "-") else ""
        key = None
        lk = pl.lemma_key(lem)
        for (rk, lk2), v in out.items():
            if wf.bare(lk2) == wf.bare(lk) and (rk == k or not rk or not k or "#" in rk or "#" in k
                                                 or wkey(rk) == wkey(k)) and av.compatible(lk2, lk):
                key = (rk, lk2)
                break
        if key is None:
            key = (k, lk)
            out[key] = [lem, k, pos, Counter()]
        v = out[key]
        if (not v[1] or "#" in v[1]) and k and "#" not in k:
            v[1] = k
        v[3][src] += n or 1
    kind, al = ev.look_up(forms, w)
    if kind in ("v", "b"):
        for aid, n in al:
            if kind == "v" or av.compatible(w, ev.whole(ana, aid)):
                src, pos, lem, root, rbw = ev.stem(ana, aid)
                add(lem, root, pos, "exact" if kind == "v" else "letters", n)
    try:
        for c in an.analyze(w):
            add(c.lemma, c.root or "", pl.POS_AR.get(c.pos, c.pos or ""), "farahidi")
    except Exception:  # noqa: BLE001
        pass
    for a in voter._camel.analyze(w):
        if a.get("diac") and av.compatible(w, a["diac"]):
            p = a.get("pos") or ""
            p = "V" if p == "verb" else "PN" if p == "noun_prop" else "N" if p.startswith("noun") or p == "adj" else "P"
            add(re.sub(r"_\d+$", "", a.get("lex") or ""), (a.get("root") or "").replace(".", ""), p, "camel")
    try:
        for q in voter._qalsadi.check_word(w) or []:
            d = vars(q)
            if d.get("type") != "unknown" and d.get("vocalized") and av.compatible(w, d["vocalized"]):
                add(d.get("lemma") or d.get("original") or "", d.get("root") or "", "V" if d.get("type") == "Verb" else "N",
                    "qalsadi")
    except Exception:  # noqa: BLE001
        pass
    if kind == "s":   # a stem match only when nothing else read the word
        if not out:
            for aid, n in al:
                src, pos, lem, root, rbw = ev.stem(ana, aid)
                add(lem, root, pos, "stem", n)
    return out


def score(v, ctx_lemma, lex):
    lem, k, pos, e = v
    s = 3.0 * math.log1p(e["exact"]) + 1.0 * math.log1p(e["letters"]) + 0.5 * math.log1p(e["stem"])
    if ctx_lemma and wf.bare(pl.lemma_key(ctx_lemma)) == wf.bare(pl.lemma_key(lem)) and av.compatible(
            pl.lemma_key(ctx_lemma), pl.lemma_key(lem)):
        s += 2.0
    if k and lex.headword(k, lem):
        s += 1.5
    if k and not lex.known(k):
        s -= 1.0
    s += 0.5 * len({x for x in e if x in ("farahidi", "camel", "qalsadi")})
    return s


def choose(w, prev, nxt, ctx_lemma, cands, lex, names):
    b = strip_wa(wf.bare(w))
    pb, nb = strip_wa(wf.bare(prev or "")), wf.bare(nxt or "")
    if b not in ALLAH and (pb in INTRO or (b in names and (pb in ISNAD or pb in BEN or nb in BEN))):
        return "NAME", "name rule"
    if not cands:
        return None, "no reading"
    ranked = sorted(cands.values(), key=lambda v: -score(v, ctx_lemma, lex))
    best = ranked[0]
    if best[2] == "PN" and b not in ALLAH:
        return "NAME", "proper noun reading"
    return best, f"{score(best, ctx_lemma, lex):.1f}"


def main():
    out_path = sys.argv[1]
    per = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 4242
    forms, ana = ev.load()
    import farahidi
    an = farahidi.Analyzer()
    dis = farahidi.Disambiguator(analyzer=an)
    voter = av.Voter()
    lex = Lexicon()
    names = name_forms()
    print("dictionary roots", len(lex.exact), "headword keys", len(lex.heads), "name forms", len(names))
    rng = random.Random(seed)
    c = sqlite3.connect(f"{ev.ASSETS}/commentary.sqlite")
    groups = {}
    for name, recs in ev.texts():
        groups[name] = recs
    groups["other"] = [(k, t) for k, t in c.execute(
        "SELECT key, text FROM hadith_commentary WHERE edition_id NOT LIKE 'fath%'")]
    items = []
    for name in ("fath", "other", "tafsir", "lisan"):
        recs = groups[name]
        cleaned = [ev.TAG.sub("", t) for _, t in recs]
        toks, freq = [], Counter()
        for ri, t in enumerate(cleaned):
            for m in ev.TOK.finditer(t):
                toks.append((ri, m.start(), m.end()))
                freq[wf.bare(m.group())] += 1
        common = {b for b, _ in freq.most_common(150)}
        picked = 0
        while picked < per:
            ri, s, e = toks[rng.randrange(len(toks))]
            t = cleaned[ri]
            w = t[s:e]
            if wf.bare(w) in common or len(wf.bare(w)) < 3:
                continue
            if name == "tafsir" and ev.VOW.search(w):
                continue   # the hard case: words written without vowels
            picked += 1
            a0, a1 = max(0, s - 85), min(len(t), e + 85)
            left = t[a0:s].split("\n")[-1]
            right = t[e:a1].split("\n")[0]
            left = left[left.find(" ") + 1:] if a0 > 0 and " " in left else left
            right = right[: right.rfind(" ")] if a1 < len(t) and " " in right else right
            lt, rt = ev.TOK.findall(left), ev.TOK.findall(right)
            ctx_toks = lt + [w] + rt
            try:
                res = dis.analyze_text(" ".join(ctx_toks))
                ctx_lemma = res[len(lt)].lemma if len(res) == len(ctx_toks) and res[len(lt)].analyzed else None
            except Exception:  # noqa: BLE001
                ctx_lemma = None
            kind, al = ev.look_up(forms, w)
            a_ans = "none"
            if al:
                src, pos, lem, root, rbw = ev.stem(ana, al[0][0])
                a_ans = f"{lem}/{root or '-'}"
            b_ans = "none"
            try:
                fc = an.analyze(w)
            except Exception:  # noqa: BLE001
                fc = []
            pick = next((x for x in fc if ctx_lemma and x.lemma == ctx_lemma), fc[0] if fc else None)
            if pick:
                b_ans = f"{pick.lemma}/{pick.root or '-'}"
            cands = candidates(w, forms, ana, an, voter, lex)
            best, why = choose(w, lt[-1] if lt else "", rt[0] if rt else "", ctx_lemma, cands, lex, names)
            c_ans = best if isinstance(best, str) else ("none" if best is None else f"{best[0]}/{best[1] or '-'}")
            ranked = sorted(cands.values(), key=lambda v: -score(v, ctx_lemma, lex))[:5]
            cl = "; ".join(f"{v[0]}/{v[1] or '-'}/{v[2]}" for v in ranked)
            items.append(f"[{name} {picked}] {recs[ri][0]}\n  ctx: {left}\u27e6{w}\u27e7{right}\n"
                         f"  A: {a_ans} | B: {b_ans} | C: {c_ans} ({why})\n  cands: {cl}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(items) + "\n")
    print("written", len(items), "items,", sum(len(x) for x in items), "chars")


if __name__ == "__main__":
    main()
