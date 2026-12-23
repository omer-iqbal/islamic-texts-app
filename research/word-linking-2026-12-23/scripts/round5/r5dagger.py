"""r5dagger: research only. Lisan places for lemmas with a dagger alif: d05 1.0 against 'alif first, then without'
(a reliable place under either reading, the alif reading tried first). Writes r5lisan_changes_dagger2.jsonl.
Usage: r5dagger.py CONTENT.sqlite OUTDIR"""
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import d05_lisan_words as d05  # noqa: E402
import r5lisan as R5  # noqa: E402

con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
out = Path(sys.argv[2])
lem, pos, roots = d05.lemmas(con)
entries = defaultdict(list)
for r, place, text in con.execute("SELECT l.root_bw, l.place, r.text FROM lisan_root_link l JOIN lisan_record r "
                                  "USING (place) ORDER BY l.root_bw, l.rank"):
    entries[r].append((place, text))
REL = {"head", "verb"}


def first_hit(records, lemma, p, root_ar, variant):
    for place, text in records:
        found = R5.place_of(text, lemma, p, root_ar, frozenset(), variant)
        for rule in R5.order(p == "V", frozenset()):
            if rule in found:
                return (place, found[rule][0], found[rule][1], rule)
    return None


st = Counter()
with open(out / "r5lisan_changes_dagger2.jsonl", "w", encoding="utf-8") as f:
    for (root, lemma), n in lem.items():
        if "\u0670" not in lemma or root not in entries:
            continue
        p = pos.get((root, lemma), "")
        old = first_hit(entries[root], lemma, p, roots.get(root, ""), None)
        a = first_hit(entries[root], lemma, p, roots.get(root, ""), "alif")
        d = first_hit(entries[root], lemma, p, roots.get(root, ""), "drop")
        new = a if a and a[3] in REL else (d if d and d[3] in REL else (a or d))
        st["lemmas"] += 1
        o_rel, n_rel = bool(old) and old[3] in REL, bool(new) and new[3] in REL
        k = ("same" if (old and old[:2]) == (new and new[:2]) else
             "moved" if o_rel and n_rel else "gained" if n_rel else "lost" if o_rel else "other")
        st[k] += 1
        st[k + " uses"] += n
        if k != "same":
            f.write(json.dumps({"root": root, "lemma": lemma, "pos": p, "n": n, "old": old, "new": new},
                               ensure_ascii=False) + "\n")
print(dict(st))
