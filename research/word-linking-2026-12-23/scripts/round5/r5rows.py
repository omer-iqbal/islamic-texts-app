"""r5rows: research only. For the test sample's right words (round 3 rows, C's readings, plus fix 1's rows), the Lisan
place d05 1.0 gives and the place with the switches; writes the changed words. Fast: only the sample's roots.
Usage: r5rows.py CONTENT.sqlite ROWS.jsonl FIX1ROWS.jsonl OUT.jsonl SWITCH..."""
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import d05_lisan_words as d05  # noqa: E402
import r5lisan as R5  # noqa: E402

con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
rows = [json.loads(x) for x in open(sys.argv[2], encoding="utf-8")]
rows = [r for r in rows if r.get("who") == "C" and "none" not in r]
rows += [json.loads(x) for x in open(sys.argv[3], encoding="utf-8")]
opts = frozenset(sys.argv[5:])
_, _, roots = d05.lemmas(con)
need = {re.sub("['><&}|]", "A", r["root"]) if not r["root"].isascii() else r["root"] for r in rows}
entries = defaultdict(list)
for r, place, text in con.execute(
        "SELECT l.root_bw, l.place, r.text FROM lisan_root_link l JOIN lisan_record r USING (place) "
        "ORDER BY l.root_bw, l.rank"):
    if r in need:
        entries[r].append((place, text))
old_rel, new_rel = {"head", "verb"}, R5.reliable(opts)
st = Counter()
with open(sys.argv[4], "w", encoding="utf-8") as f:
    for r in rows:
        root = re.sub("['><&}|]", "A", r["root"]) if not r["root"].isascii() else r["root"]
        if root not in entries:
            st["no entry"] += 1
            continue
        p = "V" if r["pos"] == "V" else "N"
        b = R5.choose(entries[root], r["lemma"], p, roots.get(root, ""), frozenset())
        h = R5.choose(entries[root], r["lemma"], p, roots.get(root, ""), opts)
        b_rel = b is not None and b[3] in old_rel
        n_rel = h is not None and h[3] in new_rel
        st["words"] += 1
        st["old reliable"] += b_rel
        st["new reliable"] += n_rel
        k = None
        if b_rel and n_rel and b[:2] != h[:2]:
            k = "moved"
        elif n_rel and not b_rel:
            k = "gained"
        elif b_rel and not n_rel:
            k = "lost"
        if k:
            st[k] += 1
            f.write(json.dumps({"key": r["key"], "group": r.get("group"), "lemma": r["lemma"], "root": root,
                                "pos": p, "n": 1, "kind": k, "old": b, "new": h}, ensure_ascii=False) + "\n")
print("sample:", dict(st))
