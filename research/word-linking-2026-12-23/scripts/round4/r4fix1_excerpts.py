"""r4fix1_excerpts: research only. Excerpt files (CLAUDE.md limits: at most 600 characters of source text per excerpt,
100 excerpts and 30,000 characters per file) of the places fix 1 gives: each distinct (dictionary, lemma, place),
with a few words of the passage around the word, to judge whether the place explains the word in that sense.
File 1: Lane. File 2: Salmone and Lisan.
Usage: r4fix1_excerpts.py ROWS.jsonl KEY.jsonl DICT.sqlite OUT1.txt OUT2.txt"""
import html
import json
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r2rules as R2  # noqa: E402

TAG = re.compile(r"<[^<>]*>")
SIZES = {"lane": 330, "sal": 230, "lis": 300}


def text_of(body):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", body or ""))).strip()


def main():
    rows = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
    toks = defaultdict(dict)
    for k in map(json.loads, open(sys.argv[2], encoding="utf-8")):
        toks[k["pid"]][k["n"]] = k["tok"]
    d = sqlite3.connect(f"file:{sys.argv[3]}?mode=ro", uri=True)
    body = {"lane": dict(d.execute("SELECT id, body_html FROM dict_segment")),
            "sal": dict(d.execute("SELECT id, body_html FROM salmone_segment"))}
    lis_text = dict(d.execute("SELECT place, text FROM lisan_record"))
    files = {"lane": [], "other": []}
    seen = set()
    for r in rows:
        for dk in ("lane", "sal", "lis"):
            x = r[dk]
            if "none" in x:
                continue
            at = x.get("sid", x.get("place"))
            if (dk, r["lemma"], at) in seen:
                continue
            seen.add((dk, r["lemma"], at))
            pid, i = r["key"]
            ctx = " ".join(toks[pid].get(j, "") for j in range(i - 5, i)) + " [[" + r["tok"] + "]] " + \
                " ".join(toks[pid].get(j, "") for j in range(i + 1, i + 6))
            if dk == "lis":
                t = lis_text[x["place"]]
                start = max(0, x["off"] - 80)
                par = ("..." if start else "") + re.sub(r"\s+", " ", t[start:start + SIZES["lis"]])
                head = f"rule {x['rule']} | word {R2.bw(x['word'])} #{x['occ']}"
            else:
                par = text_of(body[dk].get(x["sid"], ""))[:SIZES[dk]]
                head = f"rule {x['rule']} | head {R2.bw(x['hw'])} | seg {x['sid']}" + \
                    (f" | word at Arabic span {x['inside']}" if dk == "lane" else "")
            ex = ctx.strip() + " || " + par
            files["lane" if dk == "lane" else "other"].append(
                (ex, f"{dk} | lemma {R2.bw(r['lemma'])} [{r['root']}] {r['pos']} {r['feats'] or '-'} | {head} | "
                     f"{r['group']} {pid}.{i}"))
    for path, key in ((sys.argv[4], "lane"), (sys.argv[5], "other")):
        items = files[key]
        total = sum(len(ex) for ex, _ in items)
        assert len(items) <= 100 and total <= 30000, (key, len(items), total)
        Path(path).write_text("\n".join(f"== F{n:02d} {h}\n{ex}\n" for n, (ex, h) in enumerate(items, 1)),
                              encoding="utf-8")
        print(key, "excerpts", len(items), "source chars", total)


if __name__ == "__main__":
    main()
