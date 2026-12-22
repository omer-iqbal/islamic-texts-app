"""Precision sample of the Salmone word links (09_salmone_word_links.py), for a person to judge.

Usage (from the project root):
    python -I code/pipeline/review/salmone_link_sample.py --out FILE.tsv [--db PATH] [--seed 20261223]
    python -I code/pipeline/review/salmone_link_sample.py --judgments FILE.tsv

Without --judgments: writes FILE.tsv (it refuses a file that is already there, so a judged
sample is never overwritten). Per rule, 40 first-ranked links (all of a smaller rule), drawn with
random.Random(seed) over the sorted links of each rule. A link is one word (root, lemma, kind:
the Quran's and the hadith's words together) and the passage 09 gives it first. Each row has the
lemma in Buckwalter, the word's kind (V1.., N1.., A1.., P1.., M, W: see 09), the passage's id,
Buckwalter headword, kind and verb form, and its first 40 characters of English; the columns
judgment and note are for the judge: R (right passage), A (acceptable: the verb's passage for
a participle or verbal noun, or a phrase that uses the word), P (partly) or W (wrong).

With --judgments FILE.tsv (the same file, judged): precision per rule with Wilson 95% intervals.
Weighted by links, not by readers' taps.

Output: ASCII only; Buckwalter, ids, counts and English snippets of at most 40 characters.
"""

from __future__ import annotations

import argparse
import csv
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import arabic  # noqa: E402
from lane_link_sample import wilson  # noqa: E402
from lane_review_data import ascii_console, connect_ro, db_argument  # noqa: E402

PER_RULE = 40
FIELDS = ["id", "rule", "root_bw", "lemma_bw", "kind", "segment_id", "headword_bw", "passage_kind", "form",
          "english", "judgment", "note"]
TO_BW = {chr(cp): b for b, cp in arabic.BUCKWALTER.items()}


def bw(ar: str) -> str:
    """Arabic letters and marks as Buckwalter; anything else as '?'."""
    return "".join(TO_BW.get(c, "?") for c in ar or "")


def english(html: str, n: int = 40) -> str:
    """The passage's first n (<= 40) ASCII characters of English, tags and Arabic left out."""
    t = re.sub(r"<span [^>]*hidden[^>]*>[^<]*</span>|<[^>]*>", " ", html)
    t = re.sub(r"\s+", " ", "".join(c for c in t if c.isascii())).strip()
    return t[:min(n, 40)]


def draw(con, seed: int) -> list[dict]:
    seg = {r[0]: r[1:] for r in con.execute("SELECT id, headword_bw, kind, form, body_html FROM salmone_segment")}
    by_rule: dict[str, list[tuple]] = defaultdict(list)
    for root, lemma, kind, sid, rule, rank in con.execute(
            "SELECT root_bw, lemma_ar, kind, segment_id, rule, rank FROM salmone_word_link WHERE rank = 1"):
        by_rule[rule].append((root, bw(lemma), kind, sid))
    rows = []
    for rule in sorted(by_rule):
        items = sorted(by_rule[rule])
        for i, (root, lemma, kind, sid) in enumerate(random.Random(f"{seed}:{rule}").sample(
                items, min(PER_RULE, len(items))), 1):
            head, pkind, form, body = seg[sid]
            rows.append({"id": f"{rule[:4]}{i}", "rule": rule, "root_bw": root, "lemma_bw": lemma, "kind": kind,
                         "segment_id": sid, "headword_bw": head, "passage_kind": pkind, "form": form or "",
                         "english": english(body), "judgment": "", "note": ""})
    return rows


def report(path: Path) -> None:
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    by: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        if r["judgment"].strip():
            by[r["rule"]][r["judgment"].strip().upper()[0]] += 1
    print("rule                 judged   R+A    precision (Wilson 95%)")
    for rule, c in sorted(by.items()):
        n, ok = sum(c.values()), c["R"] + c["A"]
        lo, hi = wilson(ok, n)
        print(f"{rule:20} {n:6d} {ok:5d}    {100 * ok / n:5.1f}% ({100 * lo:.1f}-{100 * hi:.1f})  {dict(c)}")


def main() -> int:
    ascii_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    db_argument(ap)
    ap.add_argument("--seed", type=int, default=20261223)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--judgments", type=Path)
    a = ap.parse_args()
    if a.judgments:
        report(a.judgments)
        return 0
    if not a.out:
        ap.error("--out or --judgments")
    if a.out.exists():
        print(f"{a.out} is already there (it may be judged): nothing written")
        return 1
    con = connect_ro(a.db)
    try:
        rows = draw(con, a.seed)
    finally:
        con.close()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} links in {a.out}: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(r['rule'] for r in rows).items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
