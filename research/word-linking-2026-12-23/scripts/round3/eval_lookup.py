"""How the app's tap lookup does on the texts it serves (counts), plus a judged sample (excerpts).

Counts: every Arabic token of Fath al-Bari, the four Arabic tafsirs and Lisan, matched as lookup.dart
does (whole vowelled form 'v', bare 'b', stem 's'); for vowelled tokens, whether the chosen analysis's
vowels agree with the token's.
Sample: N tokens per text (frequent function words skipped), with context, the lookup's answer,
farahidi's in-context answer and farahidi's candidate readings, written to a UTF-8 file for judging.

Usage: .venv\\Scripts\\python.exe -I eval_lookup.py OUT.txt [N] [SEED]
"""
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict

sys.path.insert(0, "code/pipeline")
import word_forms as wf  # noqa: E402
import analyser_vote as av  # noqa: E402

ASSETS = __import__("os").environ.get("LOOKUP_ASSETS", "code/app/assets")  # a frozen copy, when set
TAG = re.compile(r"<[^>]*>")
TOK = re.compile("[\u0621-\u0655\u0670\u0671\u06E1\u06E5\u06E6]+")
VOW = re.compile("[\u064B-\u0652]")

CONJ = ["\u0648", "\u0641"]
PREP = ["\u0628", "\u0644", "\u0643", "\u0633"]
SUFFIXES = ["\u0647\u0645\u0627", "\u0643\u0645\u0627", "\u0647\u0627", "\u0647\u0645", "\u0647\u0646", "\u0643\u0645",
            "\u0643\u0646", "\u0646\u0627", "\u0646\u064A", "\u0647", "\u0643", "\u064A"]


def stems_of(b):
    heads = [b]
    if len(b) > 3 and b[0] in CONJ:
        heads.append(b[1:])
    for x in list(heads):
        if len(x) > 3 and x[0] in PREP:
            heads.append(x[1:])
    for x in list(heads):
        if len(x) > 3 and (x.startswith("\u0627\u0644") or x.startswith("\u0644\u0644")):
            heads.append(x[2:])
    out = []
    for x in heads:
        out.append(x)
        for s in SUFFIXES:
            if x.endswith(s) and len(x) - len(s) >= 2:
                stem = x[: len(x) - len(s)]
                out.append(stem)
                if stem.endswith("\u062A"):
                    out.append(stem[:-1] + "\u0629")
    seen, res = set(), []
    for s in out:
        if s not in seen:
            seen.add(s)
            res.append(s)
    return res


def load():
    con = sqlite3.connect(f"{ASSETS}/hadith.sqlite")
    forms = {(k, f): a for k, f, a in con.execute("SELECT kind, form, analyses FROM word_form")}
    ana = {}
    for i, src, segs in con.execute("SELECT id, source, segments FROM hadith_analysis"):
        ana[i] = (src, [s.split("\t") for s in segs.split("\n")])
    return forms, ana


def look_up(forms, w):
    b = wf.bare(w)
    if len(b) < 2:
        return None, []
    for kind, form in [("v", wf.normalized(w)), ("b", b)] + [("s", s) for s in stems_of(b)]:
        a = forms.get((kind, form))
        if a:
            return kind, [(int(x.split("*")[0]), int(x.split("*")[1])) for x in a.split(" ")]
    return None, []


def stem(ana, aid):
    src, segs = ana[aid]
    for f in segs:
        if f[0] == "STEM":
            return src, f[1], f[3], f[5] if len(f) > 5 else "", f[4] if len(f) > 4 else ""
    return src, "", "", "", ""


def whole(ana, aid):
    return "".join(f[2] for f in ana[aid][1])


def texts():
    c = sqlite3.connect(f"{ASSETS}/commentary.sqlite")
    yield "fath", [(k, t) for k, t in c.execute(
        "SELECT key, text FROM hadith_commentary WHERE edition_id LIKE 'fath%'")]
    t = sqlite3.connect(f"{ASSETS}/tafsir.sqlite")
    yield "tafsir", [(e + ":" + p, x) for e, p, x in t.execute(
        "SELECT edition_id, place, text FROM tafsir_passage WHERE edition_id IN "
        "('tabari-hajr-1422','razi-ihya-1420','ibnkathir-tayba-1420','kashshaf-kitabarabi-1407')")]
    l = sqlite3.connect(f"{ASSETS}/lane.sqlite")
    yield "lisan", [(p, x) for p, x in l.execute("SELECT place, text FROM lisan_record")]


def main():
    out_path = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 25
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 20261222
    forms, ana = load()
    rng = random.Random(seed)
    import farahidi
    an = farahidi.Analyzer()
    dis = farahidi.Disambiguator(analyzer=an)
    out = []
    for name, recs in texts():
        stats = Counter()
        cache = {}
        toks = []  # (rec index, match start, match end)
        freq = Counter()
        cleaned = []
        for ri, (key, text) in enumerate(recs):
            t = TAG.sub("", text)
            cleaned.append(t)
            for m in TOK.finditer(t):
                w = m.group()
                if w not in cache:
                    kind, al = look_up(forms, w)
                    vow = bool(VOW.search(w))
                    agree = None
                    if vow and al:
                        top = whole(ana, al[0][0])
                        agree = ("top" if av.compatible(w, top) else
                                 "other" if any(av.compatible(w, whole(ana, a)) for a, _ in al[1:]) else "none")
                    cache[w] = (kind, vow, agree, len(al))
                kind, vow, agree, na = cache[w]
                stats["tokens"] += 1
                stats[f"match {kind}"] += 1
                stats[f"vowelled {vow}"] += 1
                if vow and kind:
                    stats[f"vowelled, {kind}: vowels agree with chosen={agree}"] += 1
                if not vow and kind:
                    stats[f"unvowelled, {kind}: readings {min(na, 3)}{'+' if na >= 3 else ''}"] += 1
                b = wf.bare(w)
                freq[b] += 1
                toks.append((ri, m.start(), m.end()))
        print(f"== {name}: {len(recs)} records")
        for k in sorted(stats):
            print(f"   {k}: {stats[k]:,} ({stats[k] / stats['tokens']:.1%})")
        common = {b for b, _ in freq.most_common(150)}
        picked = 0
        while picked < n:
            ri, s, e = toks[rng.randrange(len(toks))]
            t = cleaned[ri]
            w = t[s:e]
            if wf.bare(w) in common or len(wf.bare(w)) < 3:
                continue
            a0 = max(0, s - 110)
            a1 = min(len(t), e + 110)
            left = t[a0:s].split("\n")[-1]
            right = t[e:a1].split("\n")[0]
            left = left[left.find(" ") + 1:] if a0 > 0 and " " in left else left
            right = right[: right.rfind(" ")] if a1 < len(t) and " " in right else right
            ctx_toks = TOK.findall(left) + [w] + TOK.findall(right)
            idx = len(TOK.findall(left))
            kind, al = look_up(forms, w)
            lines = [f"[{name} {picked + 1}] {recs[ri][0]}  vowels={'yes' if VOW.search(w) else 'no'}",
                     f"  ctx: {left}\u27e6{w}\u27e7{right}"]
            if al:
                src, pos, lem, root, rbw = stem(ana, al[0][0])
                others = "; ".join(f"{stem(ana, a)[2]}/{stem(ana, a)[3]}/{stem(ana, a)[1]} x{c}" for a, c in al[1:5])
                lines.append(f"  lookup({kind}): {lem} / {root} / {pos} x{al[0][1]} [{src}]  | also: {others}")
            else:
                lines.append("  lookup: none")
            try:
                res = dis.analyze_text(" ".join(ctx_toks))
                ctx_lem = res[idx].lemma if len(res) == len(ctx_toks) and res[idx].analyzed else None
            except Exception:  # noqa: BLE001
                ctx_lem = None
            try:
                cands = an.analyze(w)
            except Exception:  # noqa: BLE001
                cands = []
            pick = None
            for c in cands:
                if ctx_lem and c.lemma == ctx_lem:
                    pick = c
                    break
            if pick is None and cands:
                pick = cands[0]
            distinct = []
            for c in cands:
                d = f"{c.lemma}/{c.root or '-'}/{c.pos}"
                if d not in distinct:
                    distinct.append(d)
            lines.append(f"  farahidi-ctx: {pick.lemma + '/' + (pick.root or '-') if pick else 'none'}"
                         f"{'' if ctx_lem else ' (no ctx)'}  | cands({len(distinct)}): {'; '.join(distinct[:6])}")
            out.append("\n".join(lines))
            picked += 1
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(out) + "\n")
    print("written", len(out), "items,", sum(len(x) for x in out), "chars")


if __name__ == "__main__":
    main()
