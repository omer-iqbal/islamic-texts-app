"""r3lane_excerpts: research only. The third excerpt file of the second-link check (CLAUDE.md limits: at most 600
characters of source text per excerpt, 100 excerpts and 30,000 characters per file), on Lane alone:
  F: the word is written with its vowels only further down the linked paragraph: the text around that place;
  B: the headword's vowels differ from the word's and another paragraph has the word's: both openings;
  N: the paragraph never writes the word with its vowels: its opening;
  T: links drawn by token (frequent words weigh more): the opening.
Each with four words of the passage on each side of the word.
Usage: r3lane_excerpts.py ROWS.jsonl KEY.jsonl OUT.txt SEED"""
import html
import json
import random
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r2rules as R2  # noqa: E402
import r3link as R3  # noqa: E402

ASSETS = __import__("os").environ.get("LOOKUP_ASSETS", "code/app/assets")
TAG = re.compile(r"<[^<>]*>")
PLAN = {"F": 15, "B": 15, "N": 15, "T": 15}


def text_of(body):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", body or ""))).strip()


def main():
    rows = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
    keys = [json.loads(x) for x in open(sys.argv[2], encoding="utf-8")]
    out_path, rng = Path(sys.argv[3]), random.Random(int(sys.argv[4]))
    toks = defaultdict(dict)
    for k in keys:
        toks[k["pid"]][k["n"]] = k["tok"]
    d = sqlite3.connect(f"file:{ASSETS}/lane.sqlite?mode=ro", uri=True)
    body = dict(d.execute("SELECT id, body_html FROM dict_segment"))
    head = {i: hw or "" for i, hw in d.execute("SELECT id, headword_ar FROM dict_segment")}

    lane = [r for r in rows if r.get("who") == "C" and "lane" in r and "none" not in r["lane"]]
    pools, seen = defaultdict(list), set()
    for r in lane:
        x = r["lane"]
        k = (r["lemma"], x["sid"])
        if k in seen:
            continue
        seen.add(k)
        if x["inside"] is not None and x["inside"] >= 3:
            pools["F"].append(r)
        if (x["match"] and not x["vowels"] and x["better"]) or (not x["match"] and x["better"]):
            pools["B"].append(r)
        if x["inside"] is None:
            pools["N"].append(r)
    picked = set()
    chosen = {}
    for g in ("B", "F", "N"):
        pool = [r for r in pools[g] if (r["lemma"], r["lane"]["sid"]) not in picked]
        chosen[g] = pool if len(pool) <= PLAN[g] else rng.sample(pool, PLAN[g])
        picked |= {(r["lemma"], r["lane"]["sid"]) for r in chosen[g]}
    tpool = [r for r in lane if (r["lemma"], r["lane"]["sid"]) not in picked]
    chosen["T"] = []
    while len(chosen["T"]) < PLAN["T"] and tpool:
        r = rng.choice(tpool)
        k = (r["lemma"], r["lane"]["sid"])
        tpool = [q for q in tpool if (q["lemma"], q["lane"]["sid"]) != k]
        chosen["T"].append(r)

    blocks, total, n = [], 0, 0
    for g in ("F", "B", "N", "T"):
        for r in chosen[g]:
            n += 1
            x = r["lane"]
            pid, i = r["key"]
            ctx = " ".join(toks[pid].get(j, "") for j in range(i - 4, i)) + " [[" + r["tok"] + "]] " + \
                " ".join(toks[pid].get(j, "") for j in range(i + 1, i + 5))
            b = body.get(x["sid"], "")
            if g == "F":
                m = list(R3.AR_SPAN.finditer(b))[x["inside"]]
                off = len(text_of(b[:m.start()]))
                t = text_of(b)
                par = "..." + t[max(0, off - 150): off + 190]
            elif g == "B":
                par = text_of(b)[:150] + " ## BETTER " + R2.bw(head.get(x["better"][0], "")) + ": " + \
                    text_of(body.get(x["better"][0], ""))[:200]
            else:
                par = text_of(b)[:280]
            ex = ctx.strip() + " || " + par
            assert len(ex) <= 600, len(ex)
            total += len(ex)
            blocks.append(f"== {g}{n:02d} lemma {R2.bw(r['lemma'])} [{r['root']}] {r['pos']} {r['kind']} | "
                          f"rule {x['rule']} | head {R2.bw(x['hw'])} | span {x['inside']} | {r['group']} {pid}.{i}"
                          f"\n{ex}\n")
    assert n <= 100 and total <= 30000, (n, total)
    out_path.write_text("\n".join(blocks), encoding="utf-8")
    print("excerpts", n, "source chars", total, {g: len(v) for g, v in pools.items()})


if __name__ == "__main__":
    main()
