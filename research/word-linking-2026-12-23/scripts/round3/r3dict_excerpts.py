"""r3dict_excerpts: research only. One excerpt file (CLAUDE.md limits: at most 600 characters of source text per
excerpt, 100 excerpts and 30,000 characters per file) of the Lane and Salmone paragraphs that right-read words open:
the words whose paragraph is not headed by the word, and a random sample of those that are, each with a few words
of the passage around it, to judge whether the paragraph explains the word in that sense.
Usage: r3dict_excerpts.py ROWS.jsonl KEY.jsonl OUT.txt SEED"""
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

ASSETS = __import__("os").environ.get("LOOKUP_ASSETS", "code/app/assets")
TAG = re.compile(r"<[^<>]*>")
PLAN = {  # (dictionary, kind of link) -> how many
    ("lane", "other"): 26, ("lane", "match"): 14,
    ("sal", "other"): 16, ("sal", "match"): 10,
}
SIZES = {"lane": 380, "sal": 260}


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
    body = {"lane": {i: b for i, b in d.execute("SELECT id, body_html FROM dict_segment")},
            "sal": {i: b for i, b in d.execute("SELECT id, body_html FROM salmone_segment")}}
    pools = defaultdict(list)
    seen = set()
    for r in rows:
        if r.get("who") != "C" or "lane" not in r:
            continue
        for dk in ("lane", "sal"):
            x = r[dk]
            if "none" in x or (dk, r["lemma"], x["sid"]) in seen:
                continue
            seen.add((dk, r["lemma"], x["sid"]))
            pools[dk, "match" if x["match"] else "other"].append(r)
    blocks, total, n = [], 0, 0
    for (dk, kind), want in PLAN.items():
        pool = pools[dk, kind]
        pick = pool if len(pool) <= want else rng.sample(pool, want)
        for r in pick:
            n += 1
            x = r[dk]
            pid, i = r["key"]
            ctx = " ".join(toks[pid].get(j, "") for j in range(i - 5, i)) + " [[" + r["tok"] + "]] " + \
                " ".join(toks[pid].get(j, "") for j in range(i + 1, i + 6))
            par = text_of(body[dk].get(x["sid"], ""))[:SIZES[dk]]
            ex = ctx.strip() + " || " + par
            total += len(ex)
            better = ""
            if x.get("better"):
                better = " | better: " + ",".join(str(b) for b in x["better"])
            blocks.append(f"== D{n:02d} {dk} {kind} | lemma {R2.bw(r['lemma'])} [{r['root']}] {r['pos']} {r['kind']}"
                          f" | rule {x['rule']} | head {R2.bw(x['hw'])} | seg {x['sid']}{better} | {r['group']} "
                          f"{pid}.{i}\n{ex}\n")
    assert n <= 100 and total <= 30000, (n, total)
    out_path.write_text("\n".join(blocks), encoding="utf-8")
    print("excerpts", n, "source chars", total, {f"{a}/{b}": len(v) for (a, b), v in pools.items()})


if __name__ == "__main__":
    main()
