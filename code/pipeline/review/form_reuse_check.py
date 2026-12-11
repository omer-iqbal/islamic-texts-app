"""Measures form_reuse.py. Count-only; prints counts, ids and Buckwalter.

Run from the project root:
    python -I code/pipeline/review/form_reuse_check.py [--list N]

1 Benchmark: hadith tokens analysed from the Quran (source quran_form), a fixed
  sample; each token's own form is hidden from the index, and the form the rule
  reaches gives the root and lemma, compared with the token's QAC analysis.
2 The tokens no source analysed (names left out, as lane_headword_lookup's
  name_forms / is_name): how many the rule answers, by step and part.
  --list N prints N of them (token, step, form, root, pos) to judge by hand.
"""

from __future__ import annotations

import argparse
import math
import random
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402
import form_reuse as fr  # noqa: E402
import lane_headword_lookup as lhl  # noqa: E402

SEED = 20261211


def wilson(k: int, n: int) -> str:
    if not n:
        return "-"
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{k:,} of {n:,} ({100 * p:.1f}% [{100 * (c - h):.1f}-{100 * (c + h):.1f}])"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40000)
    ap.add_argument("--list", type=int, default=0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="ascii", errors="backslashreplace")
    bw = lambda s: "".join(lhl.TOBW.get(c, "?") for c in s or "")  # noqa: E731
    con = sqlite3.connect(f"file:{common.CONTENT_DB.as_posix()}?mode=ro", uri=True)
    words = {(k, p): (t, n, part) for k, p, t, n, part in
             con.execute("SELECT hadith_key, position, text, narrator, part FROM hadith_word")}
    stem = {}
    for k, p, root, lem, pos, src in con.execute(
            "SELECT hadith_key, position, root_bw, lemma_ar, pos, source FROM hadith_morph "
            "WHERE segment_type = 'STEM' ORDER BY hadith_key, position, segment_no"):
        stem.setdefault((k, p), (root, lem, pos, src))
    idx = fr.FormIndex()
    for key, (root, lem, pos, _) in stem.items():
        idx.add(words[key][0], root, lem, pos)

    # 1
    gold = sorted(k for k, a in stem.items() if a[3] == "quran_form" and a[0])
    random.Random(SEED).shuffle(gold)
    c, by = Counter(), defaultdict(Counter)
    for key in gold[:args.n]:
        saved = idx.remove(words[key][0])
        r = idx.lookup(words[key][0])
        idx.restore(saved)
        if not r:
            continue
        root, lem, _, _ = stem[key]
        first = r.step.split("+")[0] or r.step.lstrip("+").split("+")[0]
        c["n"] += 1
        c["root"] += r.root_bw == root
        c["lemma"] += fr.letters(r.lemma_ar) == fr.letters(lem or "")
        by[first]["n"] += 1
        by[first]["root"] += r.root_bw == root
    print(f"1 benchmark: {min(args.n, len(gold)):,} quran_form tokens, own form hidden (seed {SEED}); "
          f"answered {c['n']:,}")
    print(f"    root right   {wilson(c['root'], c['n'])}")
    print(f"    lemma right  {wilson(c['lemma'], c['n'])}")
    for s, v in sorted(by.items(), key=lambda x: -x[1]["n"]):
        print(f"    first step {s:10} root right {wilson(v['root'], v['n'])}")

    # 2
    forms = lhl.name_forms([t for t, n, _ in words.values() if n])
    gaps = [k for k, (t, n, _) in sorted(words.items()) if k not in stem and not n and not lhl.is_name(t, forms)]
    hits, steps, parts = [], Counter(), Counter()
    for key in gaps:
        r = idx.lookup(words[key][0])
        if r:
            hits.append((key, r))
            steps[r.step] += 1
            parts[words[key][2] or "-"] += 1
    print(f"\n2 tokens no source analysed, names left out: {len(gaps):,}; the rule answers {len(hits):,} "
          f"({100 * len(hits) / max(1, len(gaps)):.1f}%)")
    print("    by part: " + ", ".join(f"{p} {v:,}" for p, v in parts.most_common()))
    print("    by step: " + ", ".join(f"{s} {v:,}" for s, v in steps.most_common()))
    for key, r in random.Random(SEED).sample(hits, min(args.list, len(hits))):
        print(f"      {key[0]}#{key[1]}  {bw(words[key][0])}  {r.step}  {bw(r.form)}  {r.root_bw}  {r.pos}")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
