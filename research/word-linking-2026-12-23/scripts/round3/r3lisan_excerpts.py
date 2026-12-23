"""r3lisan_excerpts: research only. One excerpt file (CLAUDE.md limits: at most 600 characters of source text per
excerpt, 100 excerpts and 30,000 characters per file) of the places Lisan marks for right-read words: the marked
occurrence with the text around it, to judge whether that is where Lisan explains the word.
Usage: r3lisan_excerpts.py ROWS.jsonl OUT.txt N SEED"""
import json
import random
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r2rules as R2  # noqa: E402

ASSETS = __import__("os").environ.get("LOOKUP_ASSETS", "code/app/assets")
TAG = re.compile(r"<[^<>]*>")
WINDOW = 230


def main():
    rows = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
    out_path, n, seed = Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    d = sqlite3.connect(f"file:{ASSETS}/lane.sqlite?mode=ro", uri=True)
    text = dict(d.execute("SELECT place, text FROM lisan_record"))
    seen, pool = set(), []
    for r in rows:
        if r.get("who") != "C" or "lis" not in r or "none" in r["lis"]:
            continue
        x = r["lis"]
        k = (r["root"], r["lemma"], x["place"], x["occ"])
        if k in seen:
            continue
        seen.add(k)
        pool.append(r)
    rng = random.Random(seed)
    odd = [r for r in pool if not r["lis"]["match"]]
    sample = odd + rng.sample([r for r in pool if r["lis"]["match"]], n - len(odd))
    blocks, total = [], 0
    for i, r in enumerate(sample, 1):
        x = r["lis"]
        t = text.get(x["place"], "")
        at, k = -1, 0
        while k < x["occ"]:
            at = t.find(x["word"], at + 1)
            if at < 0:
                break
            k += 1
        if at < 0:
            blocks.append(f"== L{i:02d} {R2.bw(r['lemma'])} [{r['root']}] {r['pos']} rule={x['rule']}: NOT FOUND\n")
            continue
        a, b = max(0, at - WINDOW), min(len(t), at + len(x["word"]) + WINDOW)
        before, word, after = TAG.sub("", t[a:at]), t[at:at + len(x["word"])], TAG.sub("", t[at + len(x["word"]):b])
        ex = (before + "[[" + word + "]]" + after)[:600]
        total += len(ex)
        blocks.append(f"== L{i:02d} lemma {R2.bw(r['lemma'])} [{r['root']}] {r['pos']} | rule {x['rule']} | "
                      f"marked {R2.bw(x['word'])} #{x['occ']} | entry {x['place']}\n{ex}\n")
    body = "\n".join(blocks)
    assert total <= 30000 and len(sample) <= 100, (total, len(sample))
    out_path.write_text(body, encoding="utf-8")
    print("excerpts", len(sample), "source chars", total, "odd", len(odd), "pool", len(pool))


if __name__ == "__main__":
    main()
