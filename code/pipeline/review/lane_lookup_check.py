"""Check lane_headword_lookup.py (the Lane headword fallback) against the Quran
and measure it on the hadith tokens no analyser covers. Counts, ids and
Buckwalter only.

1 Quran: every Quran word whose stem 07 links to a passage through QAC's
  analysis is looked up from its text alone, as if no analysis existed. The
  share whose first passage is 07's first passage (or among 07's passages)
  estimates the lookup's precision on words it can match, with Wilson 95%.
2 Hadith: the tokens without a hadith_morph row (h02 found no analysis) and
  not a narrator's name (h01's narrator = 0), by outcome, part (isnad / matn)
  and vowel source; the most frequent matched stems.
3 --sample FILE: a fixed-seed sample of hadith matches for judging by hand
  (TSV: id, token and stem in Buckwalter, the first passage's id, headword_bw
  and the first 40 ASCII characters of its text).

Usage (from the project root)
    python -I code/pipeline/review/lane_lookup_check.py [--sample FILE] [--seed N] [--n N]
"""

from __future__ import annotations

import argparse
import math
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))
import common  # noqa: E402
import lane_headword_lookup as lhl  # noqa: E402

t07 = lhl.t07


def bw(s: str) -> str:
    return "".join(lhl.TOBW.get(c, "?") for c in s or "")


def wilson(x: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return 0.0, 0.0
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * (c - h), 100 * (c + h)


def opening(body: str) -> str:
    text = re.sub(r"<[^>]+>", " ", body or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text.encode("ascii", "replace").decode()[:40]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample")
    ap.add_argument("--seed", type=int, default=20261211)
    ap.add_argument("--n", type=int, default=60)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="ascii", errors="backslashreplace")
    data, err = t07.load(common.CONTENT_DB)
    if err:
        print("FAIL", err)
        return 1
    _r, _w, _lane, lane_ar, _heads, _stems, passages, bodies = data
    con = sqlite3.connect(f"file:{common.CONTENT_DB.as_posix()}?mode=ro", uri=True)
    hw_ar = dict(con.execute("SELECT id, headword_ar FROM dict_segment"))
    hw_bw = dict(con.execute("SELECT id, headword_bw FROM dict_segment"))
    idx = lhl.HeadwordIndex(passages, lane_ar, hw_ar)

    # 1 Quran
    first, alls = {}, defaultdict(set)
    for k, n, sid in con.execute("SELECT word_key, segment_no, segment_id FROM lane_word_link ORDER BY rank"):
        first.setdefault(k, sid)
        alls[k].add(sid)
    out, by_rule = Counter(), defaultdict(Counter)
    for k, text in con.execute("SELECT key, text FROM word WHERE kind = 'word'"):
        if k not in first:
            continue
        m = idx.lookup(text)
        if not m:
            out[idx.last_reason] += 1
            continue
        v = "same first" if m.passages[0] == first[k] else "among 07's" if m.passages[0] in alls[k] else "other"
        out[v] += 1
        by_rule[m.rule][v] += 1
    n = sum(out.values())
    print(f"1 Quran words with a 07 passage: {n:,}")
    for k, v in out.most_common():
        print(f"    {k:12} {v:7,d} {100 * v / n:5.1f}%")
    for rule, c in sorted(by_rule.items()):
        tot = sum(c.values())
        ok = c["same first"] + c["among 07's"]
        lo, hi = wilson(ok, tot)
        print(f"    {rule:17} matched {tot:6,d}: first passage one of 07's {100 * ok / tot:5.1f}% "
              f"[{lo:.1f}-{hi:.1f}]; 07's first {100 * c['same first'] / tot:5.1f}%")

    # 2 hadith: names are left out, both those h01 marks (narrator > 0) and tokens whose
    # letters are a marked name's: Lane explains the common word a name comes from
    # (Qutayba, Adiyy), not the person
    analysed = {(k, p) for k, p in con.execute("SELECT DISTINCT hadith_key, position FROM hadith_morph")}
    toks = [r for r in con.execute("SELECT hadith_key, position, text, part, vowels_from, narrator FROM hadith_word")
            if (r[0], r[1]) not in analysed]
    forms = lhl.name_forms([t for (t,) in con.execute("SELECT text FROM hadith_word WHERE narrator > 0")])
    names = sum(1 for r in toks if r[5])
    toks = [r for r in toks if not r[5]]
    like = sum(1 for r in toks if lhl.is_name(r[2], forms))
    toks = [r for r in toks if not lhl.is_name(r[2], forms)]
    names += like
    res, by_part, stems, matches = Counter(), defaultdict(Counter), Counter(), []
    for k, p, text, part, vf, _ in toks:
        m = idx.lookup(text)
        o = m.rule if m else idx.last_reason
        res[o] += 1
        by_part[f"{part or '-'} / {vf}"][o] += 1
        if m:
            stems[(bw(m.stem), hw_bw.get(m.passages[0]))] += 1
            matches.append((k, p, text, m, part or "-"))
    print(f"\n2 hadith tokens without an analysis: {len(toks) + names:,}; names left out: {names:,} ({like:,} by letters); "
          f"looked up: {len(toks):,}")
    for k, v in res.most_common():
        print(f"    {k:17} {v:7,d} {100 * v / len(toks):5.1f}%")
    for part, c in sorted(by_part.items()):
        print(f"    {part:20} " + ", ".join(f"{k} {v:,}" for k, v in c.most_common()))
    print("    most frequent matched stems (stem -> first headword):")
    for (st, h), v in stems.most_common(40):
        print(f"      {v:4} {st} -> {h}")

    # 3 sample
    if args.sample:
        rnd = random.Random(args.seed)
        matches.sort(key=lambda x: (x[0], x[1]))
        pick = rnd.sample(matches, min(args.n, len(matches)))
        with open(args.sample, "w", encoding="ascii", errors="replace", newline="\n") as f:
            f.write("id\tkey\tpart\ttoken\tstem\trule\tpassage\theadword_bw\topening\n")
            for i, (k, p, text, m, part) in enumerate(pick):
                sid = m.passages[0]
                f.write(f"L{i}\t{k}#{p}\t{part}\t{bw(text)}\t{bw(m.prefixes)}+{bw(m.stem)}+{bw(m.suffix)}\t"
                        f"{m.rule}\t{sid}\t{hw_bw.get(sid)}\t{opening(bodies.get(sid, ''))}\n")
        print(f"\n3 sample of {len(pick)} written to {args.sample}")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
