"""Measures analyser_vote.py (CAMeL and Qalsadi as second opinions). Count-only.

Run with the project's .venv (it has camel-tools and qalsadi), from the root:
    .venv/Scripts/python.exe -I code/pipeline/review/analyser_vote_check.py [--list N]

1 Against the Quran: hadith tokens h02 analysed from the Quran (quran_form,
  the QAC root), a fixed sample: how often agreed() answers and is right,
  how often camel_root() answers and is right.
2 farahidi's roots (h02, with context), a fixed sample: how often CAMeL
  contradicts them, and how often CAMeL and Qalsadi agree on another root.
  --list N prints N of those (token and roots in Buckwalter) to judge by hand.
3 Tokens no source analysed (names left out): the Lane headword fallback's
  matches that CAMeL contradicts, and the tokens the fallback misses where
  CAMeL and Qalsadi agree.
Prints counts, ids and Buckwalter only.
"""

from __future__ import annotations

import argparse
import math
import random
import sqlite3
import sys
from collections import Counter
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import analyser_vote as av  # noqa: E402
import common  # noqa: E402
import lane_headword_lookup as lhl  # noqa: E402

SEED = 20261211


def wilson(k: int, n: int) -> tuple[float, float]:
    if not n:
        return 0.0, 0.0
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * (c - h), 100 * (c + h)


def pct(k: int, n: int) -> str:
    lo, hi = wilson(k, n)
    return f"{k:,} of {n:,} ({100 * k / max(n, 1):.1f}% [{lo:.1f}-{hi:.1f}])"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=3000)
    ap.add_argument("--list", type=int, default=0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="ascii", errors="backslashreplace")
    bw = lambda s: "".join(lhl.TOBW.get(c, "?") for c in s or "")  # noqa: E731
    vote = av.Voter()
    con = sqlite3.connect(f"file:{common.CONTENT_DB.as_posix()}?mode=ro", uri=True)
    words = {(k, p): (t, n) for k, p, t, n in con.execute("SELECT hadith_key, position, text, narrator FROM hadith_word")}
    stems: dict[str, dict] = {"quran_form": {}, "farahidi": {}}
    for k, p, root, src in con.execute(
            "SELECT hadith_key, position, root_bw, source FROM hadith_morph WHERE segment_type = 'STEM'"):
        s = "farahidi" if src.startswith("farahidi") else src
        if s in stems and root:
            stems[s].setdefault((k, p), root)

    # 1
    gold = stems["quran_form"]
    pick = random.Random(SEED).sample(sorted(gold), min(args.n, len(gold)))
    c = Counter()
    for key in pick:
        t, g = words[key][0], gold[key]
        o = vote.agreed(t)
        if o:
            c["agreed"] += 1
            c["agreed exact"] += o.root_bw == g
            c["agreed weak"] += av.weak_eq(o.root_bw, g)
        r = vote.camel_root(t)
        if r:
            c["camel"] += 1
            c["camel right"] += av.weak_eq(r, g)
    print(f"1 against the Quran's root, {len(pick):,} tokens (seed {SEED})")
    print(f"    agreed() answers       {pct(c['agreed'], len(pick))}")
    print(f"      root exact           {pct(c['agreed exact'], c['agreed'])}")
    print(f"      weak letters equal   {pct(c['agreed weak'], c['agreed'])}")
    print(f"    camel_root() answers   {pct(c['camel'], len(pick))}")
    print(f"      right (weak equal)   {pct(c['camel right'], c['camel'])}")

    # 2
    far = stems["farahidi"]
    pick = random.Random(SEED).sample(sorted(far), min(5000, len(far)))
    c, listed = Counter(), []
    for key in pick:
        t, f = words[key][0], far[key]
        if not vote.camel_root(t):
            continue
        c["camel"] += 1
        if vote.contradicts(t, f):
            c["contradicts"] += 1
            o = vote.agreed(t)
            if o:
                c["camel and qalsadi agree on another root"] += 1
                listed.append((f"{key[0]}#{key[1]}", bw(t), f, o.root_bw))
    print(f"\n2 farahidi's root (h02), {len(pick):,} tokens; CAMeL has one root for {c['camel']:,}")
    print(f"    CAMeL contradicts      {pct(c['contradicts'], c['camel'])}")
    print(f"      and Qalsadi agrees with CAMeL: {c['camel and qalsadi agree on another root']:,}")
    for row in random.Random(SEED).sample(listed, min(args.list, len(listed))):
        print("     ", "  ".join(row))

    # 3
    analysed = {(k, p) for k, p in con.execute("SELECT DISTINCT hadith_key, position FROM hadith_morph")}
    forms = lhl.name_forms([t for t, n in words.values() if n])
    gaps = [k for k, (t, n) in sorted(words.items()) if k not in analysed and not n and not lhl.is_name(t, forms)]
    data, _ = lhl.t07.load(common.CONTENT_DB)
    _r, _w, _l, lane_ar, _h, _s, passages, _b = data
    idx = lhl.HeadwordIndex(passages, lane_ar, dict(con.execute("SELECT id, headword_ar FROM dict_segment")))
    c, lane_listed = Counter(), []
    for key in gaps:
        t = words[key][0]
        m = idx.lookup(t)
        if m:
            c["lane"] += 1
            c["lane, CAMeL contradicts"] += vote.contradicts(t, m.root_bw)
            o = vote.overruled(t, m.root_bw)
            if o:
                c["lane, overruled"] += 1
                lane_listed.append((f"{key[0]}#{key[1]}", bw(t), m.root_bw, o.root_bw))
        elif vote.agreed(t):
            c["no lane match, agreed"] += 1
    print(f"\n3 tokens no source analysed, names left out: {len(gaps):,}")
    print(f"    Lane fallback matches  {c['lane']:,}; CAMeL contradicts {c['lane, CAMeL contradicts']:,}")
    print(f"      CAMeL and Qalsadi agree on another root: {c['lane, overruled']:,}")
    for row in lane_listed[:args.list]:
        print("     ", "  ".join(row))
    print(f"    no Lane match, CAMeL and Qalsadi agree: {c['no lane match, agreed']:,}")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
