"""r4fix2_excerpts: research only. One excerpt file (CLAUDE.md limits: at most 600 characters of source text per
excerpt, 100 excerpts and 30,000 characters per file) of fix 2's corpus-wide moves: for each moved (lemma, root), one
hadith sentence where an analysis of it is used, the Lane paragraph it opens today and the twin root's paragraph it
would open, each from its start, to judge which explains the word.
Usage: r4fix2_excerpts.py MOVES.jsonl HADITH.sqlite LANE.sqlite DICT.sqlite OUT.txt"""
import html
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r2rules as R2  # noqa: E402

TAG = re.compile(r"<[^<>]*>")
PAR = 150


def text_of(body):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", body or ""))).strip()


def main():
    moves = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
    h = sqlite3.connect(f"file:{sys.argv[2]}?mode=ro", uri=True)
    lane = sqlite3.connect(f"file:{sys.argv[3]}?mode=ro", uri=True)
    dct = sqlite3.connect(f"file:{sys.argv[4]}?mode=ro", uri=True)
    want = {m["aid"] for m in moves}
    old = {}
    for aid, no, sid in lane.execute("SELECT analysis_id, segment_no, segment_id FROM hadith_analysis_link "
                                     "ORDER BY analysis_id, segment_no, rank"):
        if aid in want:
            old.setdefault(aid, sid)
    ctx = {}
    for key, words in h.execute("SELECT hadith_key, words FROM hadith_text"):
        lines = [x.split("\t") for x in words.split("\n")]
        for i, f in enumerate(lines):
            if len(f) >= 5 and f[4].isdigit() and int(f[4]) in want and int(f[4]) not in ctx:
                before = " ".join(x[0] for x in lines[max(0, i - 6):i])
                after = " ".join(x[0] for x in lines[i + 1:i + 7])
                ctx[int(f[4])] = f"{before} [[{f[0]}]] {after}"
        if len(ctx) == len(want):
            break
    seg = {i: (hw or "", body) for i, hw, body in dct.execute("SELECT id, headword_ar, body_html FROM dict_segment")}
    blocks, total = [], 0
    for n, m in enumerate(moves, 1):
        o = old.get(m["aid"])
        o_txt = text_of(seg[o][1])[:PAR] if o in seg else "(none)"
        n_txt = text_of(seg[m["sid"]][1])[:PAR]
        ex = f"{ctx.get(m['aid'], '(no example)')} || OLD: {o_txt} || NEW: {n_txt}"
        total += len(ex)
        blocks.append(f"== M{n:02d} {R2.bw(m['lemma'])} [{m['root']} -> {m['twin']}] {m['pos']} | tokens {m['tokens']} | "
                      f"old seg {o} {R2.bw(seg[o][0]) if o in seg else '-'} | new seg {m['sid']} {R2.bw(m['hw'])}"
                      f"{' | one-word heading' if m.get('one_word') else ''}\n{ex}\n")
    assert len(blocks) <= 100 and total <= 30000, (len(blocks), total)
    Path(sys.argv[5]).write_text("\n".join(blocks), encoding="utf-8")
    print("excerpts", len(blocks), "source chars", total, "with example", sum(1 for m in moves if m["aid"] in ctx))


if __name__ == "__main__":
    main()
