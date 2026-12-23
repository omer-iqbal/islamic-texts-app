"""r4fix2_all: research only. Fix 2 (w/y twin roots, r4fix2.Decider) over every hadith analysis with a w or y in
its root, per written form, weighted by how often the form is used: which (lemma, root) pairs move, how many tokens,
and the Lane paragraph 07 picks under the twin. Moves already judged (JUDGED.json: "lemma_bw root" -> better, worse,
same, name or doubtful) are tallied; the others are listed for judging.
Usage: r4fix2_all.py HADITH.sqlite LANE.sqlite DICT.sqlite OUTDIR [JUDGED.json]"""
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import arabic  # noqa: E402
import r2rules as R2  # noqa: E402
import r4feat as FE  # noqa: E402
import r4fix1 as F1  # noqa: E402
import r4fix2 as F2  # noqa: E402

t07 = F1.t07


def main():
    h = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
    lane = sqlite3.connect(f"file:{sys.argv[2]}?mode=ro", uri=True)
    d = F1.Dicts(sys.argv[3])
    out_dir = Path(sys.argv[4])
    judged = json.load(open(sys.argv[5], encoding="utf-8")) if len(sys.argv) > 5 else {}
    stem = {}
    for aid, segs in h.execute("SELECT id, segments FROM hadith_analysis"):
        for line in segs.split("\n"):
            f = line.split("\t")
            if f[0] == "STEM" and len(f) >= 7:
                stem[aid] = f
                break
    forms = defaultdict(Counter)
    for form, a in h.execute("SELECT form, analyses FROM word_form WHERE kind = 'v'"):
        for x in a.split(" "):
            i, n = x.split("*")
            forms[int(i)][form] += int(n)
    old = {}
    for aid, sid in lane.execute("SELECT analysis_id, segment_id FROM hadith_analysis_link ORDER BY analysis_id, "
                                 "segment_no, rank"):
        old.setdefault(aid, sid)
    dec = F2.Decider(d)
    st = Counter()
    moved = defaultdict(lambda: {"tokens": 0, "forms": Counter(), "aids": Counter(), "why": Counter()})
    for aid, f in stem.items():
        _, pos, _, lemma, root, _, fs = f[:7]
        if pos not in ("N", "V", "ADJ") or not any(c in F2.SWAP for c in root) or not lemma or "#" in root:
            continue
        verb = pos == "V"
        feats = fs.split("|")
        form_no = t07.verb_form(feats) if t07.form_tagged(feats) or not verb else t07.verb_form(
            FE.derive(R2.bw(lemma), root, "V")[1])
        for form, n in forms[aid].items():
            st["tokens"] += n
            twin, why = dec.decide(lemma, root, verb, form_no, form)
            st[why if not twin else "moved by " + why, "tokens"] += n
            if twin:
                m = moved[lemma, root, twin, "V" if verb else "N"]
                m["tokens"] += n
                m["forms"][form] += n
                m["aids"][aid] += n
                m["why"][why] += n
                m.setdefault("feats", feats)
    rows = []
    for (lemma, root, twin, pos), m in moved.items():
        aid = m["aids"].most_common(1)[0][0]
        new = d.lane(f"h{aid}#1", lemma, twin, pos, m["feats"], arabic.from_buckwalter(twin.replace("A", "'"))[0])
        key = f"{R2.bw(lemma)} {root}"
        rows.append({"lemma": lemma, "root": root, "twin": twin, "pos": pos, "tokens": m["tokens"], "aid": aid,
                     "why": dict(m["why"]), "old": old.get(aid), "sid": new.get("sid"), "hw": new.get("hw", ""),
                     "rule": new.get("rule", new.get("none")), "judged": judged.get(key), "key": key})
    rows.sort(key=lambda x: -x["tokens"])
    for x in rows:
        j = x["judged"] or ("unchanged" if x["sid"] == x["old"] else "to judge")
        st["moved pairs", j] += 1
        st["moved tokens", j] += x["tokens"]
    (out_dir / "r4fix2_all.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows),
                                              encoding="utf-8")
    with open(out_dir / "r4fix2_all_bw.txt", "w", encoding="ascii", errors="replace") as f:
        for x in rows:
            f.write(f"{x['tokens']:6d} {x['key']} -> {x['twin']} {x['pos']} {x['why']} | {x['judged']} | old {x['old']}"
                    f" new {x['sid']} {R2.bw(x['hw'])} ({x['rule']})\n")
    for k in sorted(st, key=str):
        print(k, st[k])


if __name__ == "__main__":
    main()
