"""Precision sample of the Lane word links, as drawn in code/docs/lane-linking-review.md.

Usage (from the project root):
    python -I code/pipeline/review/lane_link_sample.py [--db PATH] [--seed 20261211] [--part A|B|C]
    python -I code/pipeline/review/lane_link_sample.py --judgments FILE.tsv [--seed 20261211]

Without --judgments: prints one evidence block per sampled link, for a person to judge it
R (right passage), A (acceptable: the verb passage for a participle or verbal noun, or a phrase
passage that uses the word), P (partly: the right passage after a wrong one, or with an
unrelated one) or W (wrong). Each block gives the stem's lemma, part of speech and features,
and for each linked passage its id, entry key, sequence, itype, Buckwalter headword, its first
words of English and the English just before the first mention of the word.

    Part A: per rule (headword 60, verb_form 50, 40 each for the other rules, verb_headword
            all), drawn with random.Random(seed) over the sorted stem keys of each rule.
    Part B: 30 per word group (DET, PART, PCPL, PL, PN, V2-12, VN), seed + 1.
    Part C: 90 more headword and 60 more verb_form links not in A or B, seed + 2.

With --judgments FILE.tsv (lines: id <TAB> R|A|P|W <TAB> note; ids as printed, e.g. A12):
prints precision per rule (parts A and C) and per group (part B) with Wilson 95% intervals,
and the estimate over all linked stems, weighting each rule by its number of stems.

Output: ASCII only; Buckwalter, ids, counts and English snippets of at most 40 characters.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lane_review_data import ascii_console, db_argument, load, snip, t07  # noqa: E402

A_SIZES = {"headword": 60, "verb_form": 50, "participle_verb_form": 40, "headword_letters": 40,
           "in_passage_text": 40, "listed_in_text": 40, "verb_headword": 1000}
FEATS = ("PCPL", "VN", "ACT", "PASS", "MP", "FP", "MD", "FD", "MS", "FS", "INDEF")


def groups(st, det: set) -> list[str]:
    f, g = set(st.features), []
    if "PCPL" in f:
        g.append("PCPL")
    if "VN" in f:
        g.append("VN")
    if st.pos != "V" and ("MP" in f or "FP" in f):
        g.append("PL")
    if st.pos == "V" and t07.verb_form(st.features) != "1":
        g.append("V2-12")
    if st.pos in ("N", "ADJ") and st.key in det:
        g.append("DET")
    if st.pos == "PN":
        g.append("PN")
    if st.pos not in ("N", "V", "PN", "ADJ"):
        g.append("PART")
    return g


def draw(d, seed: int):
    st_of = {(s.key, s.segment_no): s for s in d.stems}
    keys = sorted(k for k in d.links if k in st_of)
    by_rule = defaultdict(list)
    for k in keys:
        by_rule[d.links[k][0][1]].append(k)
    rng = random.Random(seed)
    A = [(rule, k) for rule in sorted(A_SIZES)
         for k in rng.sample(by_rule[rule], min(A_SIZES[rule], len(by_rule[rule])))]
    by_group = defaultdict(list)
    for k in keys:
        for g in groups(st_of[k], d.det):
            by_group[g].append(k)
    rng = random.Random(seed + 1)
    B = [(g, k) for g in sorted(by_group) for k in rng.sample(by_group[g], min(30, len(by_group[g])))]
    done = {k for _, k in A} | {k for _, k in B}
    rest = defaultdict(list)
    for k in keys:
        if k not in done:
            rest[d.links[k][0][1]].append(k)
    rng = random.Random(seed + 2)
    C = [("headword", k) for k in rng.sample(rest["headword"], min(90, len(rest["headword"])))] + \
        [("verb_form", k) for k in rng.sample(rest["verb_form"], min(60, len(rest["verb_form"])))]
    items = [(f"A{i}", r, k) for i, (r, k) in enumerate(A)] + [(f"B{i}", g, k) for i, (g, k) in enumerate(B)] + \
            [(f"C{i}", r, k) for i, (r, k) in enumerate(C)]
    return items, {r: len(v) for r, v in by_rule.items()}, {g: len(v) for g, v in by_group.items()}, st_of


def evidence(d, st, links) -> list[str]:
    feats = ",".join(x for x in st.features if x in FEATS or x.startswith("("))
    out = [f"{st.key}#{st.segment_no} lemma={st.lemma_bw} {st.pos} [{feats}] root={st.root}"
           f"{' DET' if st.key in d.det else ''}"]
    la = t07.headword_form(st.lemma_ar or "")
    for pid, rule in links[:4]:
        e, seq, itype, hw = d.seg[pid]
        text, spans = t07.linear(d.bodies.get(pid, ""))
        cue = ""
        for m in re.finditer(r"@(\d+)@", text):
            if la and la in {t07.headword_form(w) for w in spans[int(m[1])][1].split()}:
                cue = snip(text, m.start() - 40, m.start())
                break
        out.append(f"   -> {rule} {pid}:{d.entry_key.get(e)}#{seq} itype={itype or '-'} hw={hw[:30]}"
                   f" | opens: {snip(text, 0, 200, 28)!r} | before the word: {cue!r}")
    if len(links) > 4:
        out.append(f"   ... {len(links)} passages")
    return out


def wilson(x: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return 0.0, 0.0
    p = x / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, c - h), min(1.0, c + h)


def report(items, pop, gpop, judgments: Path) -> None:
    J = {}
    with judgments.open(encoding="utf-8") as f:
        for row in csv.reader(f, delimiter="\t"):
            if row and row[0] != "id":
                J[row[0]] = row[1].strip().upper()
    rule_v, group_v = defaultdict(Counter), defaultdict(Counter)
    for i, r, _ in items:
        if i in J:
            (group_v if i.startswith("B") else rule_v)[r][J[i]] += 1
    print(f"{'rule':22} {'stems':>7} {'n':>4} {'R':>4} {'A':>4} {'P':>4} {'W':>4}  wrong % [95% CI]  wrong+P/2 %")
    N = sum(pop.values())
    w = p = var = 0.0
    for rule in sorted(rule_v, key=lambda r: -pop.get(r, 0)):
        v = rule_v[rule]
        n = sum(v.values())
        lo, hi = wilson(v["W"], n)
        print(f"{rule:22} {pop.get(rule, 0):7,} {n:4} {v['R']:4} {v['A']:4} {v['P']:4} {v['W']:4}"
              f"  {100 * v['W'] / n:5.1f} [{100 * lo:4.1f}-{100 * hi:4.1f}]  {100 * (v['W'] + v['P'] / 2) / n:5.1f}")
        w += pop.get(rule, 0) * v["W"] / n
        p += pop.get(rule, 0) * v["P"] / n
        q = v["W"] / n
        var += (pop.get(rule, 0) / N) ** 2 * q * (1 - q) / max(n - 1, 1)
    print(f"linked stems {N:,}: estimated wrong {w:,.0f} ({100 * w / N:.2f}%), partly {p:,.0f} ({100 * p / N:.2f}%)")
    print(f"precision {100 * (1 - w / N):.1f}% (+-{100 * 1.96 * math.sqrt(var):.1f}); "
          f"counting partly right as half wrong {100 * (1 - (w + p / 2) / N):.1f}%")
    if group_v:
        print("\ngroup   stems   n   R   A   P   W  wrong % [95% CI]")
        for g, v in sorted(group_v.items()):
            n = sum(v.values())
            lo, hi = wilson(v["W"], n)
            print(f"{g:6} {gpop.get(g, 0):6,} {n:3} {v['R']:3} {v['A']:3} {v['P']:3} {v['W']:3}"
                  f"  {100 * v['W'] / n:4.0f} [{100 * lo:.0f}-{100 * hi:.0f}]")
    missing = [i for i, _, _ in items if i not in J]
    if missing:
        print(f"\nnot judged: {len(missing)} items ({', '.join(missing[:8])}{' ...' if len(missing) > 8 else ''})")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    db_argument(ap)
    ap.add_argument("--seed", type=int, default=20261211)
    ap.add_argument("--part", choices=["A", "B", "C"], help="print one part only")
    ap.add_argument("--judgments", type=Path, help="TSV of id, verdict: print the precision table")
    a = ap.parse_args()
    ascii_console()
    d = load(a.db)
    items, pop, gpop, st_of = draw(d, a.seed)
    if a.judgments:
        report(items, pop, gpop, a.judgments)
        return 0
    print(f"seed {a.seed}; linked stems by rule: {dict(sorted(pop.items()))}")
    for i, r, k in items:
        if a.part and not i.startswith(a.part):
            continue
        print(f"[{i}] {r}")
        print("\n".join(evidence(d, st_of[k], d.links[k])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
