"""r5lisan_excerpts: research only. An excerpt file of Lisan place changes from r5lisan_changes_<switch>.jsonl, for
judging: the lemma, then the text at the old place and at the new place (or 'none').
Usage: r5lisan_excerpts.py CONTENT.sqlite CHANGES.jsonl OUT.txt N SEED [KINDS]
KINDS: comma list of moved, lost, gained (default all). Drawn by weight (uses)."""
import json
import random
import sqlite3
import sys

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import r2rules as R2  # noqa: E402

RELIABLE = {"head", "verb", "vn", "phrase"}


def kind(c):
    o, n = c["old"], c["new"]
    o_rel = bool(o) and o[3] in RELIABLE
    n_rel = bool(n) and n[3] in RELIABLE
    if o_rel and n_rel:
        return "moved" if o[:2] != n[:2] else "renamed"
    if n_rel:
        return "gained"
    if o_rel:
        return "lost"
    return "other"


def main():
    con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
    rows = [json.loads(x) for x in open(sys.argv[2], encoding="utf-8")]
    out, n, seed = sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
    kinds = set(sys.argv[6].split(",")) if len(sys.argv) > 6 else {"moved", "lost", "gained"}
    rows = [r for r in rows if kind(r) in kinds]
    rng = random.Random(seed)
    rows.sort(key=lambda r: -rng.random() ** (1 / max(1, r["n"])))
    text = {}
    total, items = 0, []
    for r in rows:
        parts = []
        for label, hit in (("OLD", r["old"]), ("NEW", r["new"])):
            if not hit:
                parts.append(f"{label}: none")
                continue
            place, off = hit[0], hit[1]
            if place not in text:
                text[place] = con.execute("SELECT text FROM lisan_record WHERE place = ?", (place,)).fetchone()[0]
            t = text[place]
            a = max(0, off - 40)
            parts.append(f"{label} ({hit[3]}, place {place} at {off} of {len(t)}): " + ("..." if a else "") +
                         t[a:a + 230].replace("\n", " / "))
        ex = r["lemma"] + " || " + " || ".join(parts)
        ex = ex[:590]
        if len(items) >= n or total + len(ex) > 29000:
            break
        items.append((r, ex))
        total += len(ex)
    with open(out, "w", encoding="utf-8") as f:
        for i, (r, ex) in enumerate(items, 1):
            f.write(f"== L{i:02d} {r['root']} {R2.bw(r['lemma'])} pos {r['pos']} uses {r['n']} | {kind(r)}\n{ex}\n\n")
    print("excerpts", len(items), "chars", total, "of", len(rows), "changes of these kinds")


if __name__ == "__main__":
    main()
