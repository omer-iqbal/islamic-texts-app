"""r4fix2_hollow: research only. For Form I hollow verbs (C1 + alif + C3) in the hadith analyses, the imperfect's
middle letter shows the root: yaSiru (kasra + ya) for a y root, yaquwlu (damma + waw) for a w root. Counts, per
(lemma, root), the imperfect forms of each kind and lists where they disagree with the filed root.
Usage: r4fix2_hollow.py HADITH.sqlite DICT.sqlite"""
import re
import sqlite3
import sys
from collections import Counter, defaultdict

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import r2rules as R2  # noqa: E402
from word_forms import bare  # noqa: E402

h = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
d = sqlite3.connect(f"file:{sys.argv[2]}?mode=ro", uri=True)
FATHA, DAMMA, KASRA, SUKUN = "\u064E", "\u064F", "\u0650", "\u0652"
lem_of = {}
for aid, segs in h.execute("SELECT id, segments FROM hadith_analysis"):
    for line in segs.split("\n"):
        f = line.split("\t")
        if len(f) >= 7 and f[0] == "STEM" and (f[1] == "V" or "POS:V" in f[6]) and f[4]:
            lem_of[aid] = (f[3], f[4], f[5], f[6])
ev = defaultdict(Counter)
uses = Counter()
for kind, form, analyses in h.execute("SELECT kind, form, analyses FROM word_form WHERE kind = 'v'"):
    for x in analyses.split():
        aid, _, n = x.partition("*")
        k = lem_of.get(int(aid))
        if not k:
            continue
        lemma, root, root_ar, feats = k
        if len(root) != 3 or root[1] not in "wy":
            continue
        lb = bare(lemma)
        if len(lb) != 3 or lb[1] != "\u0627":
            continue
        n = int(n or 1)
        uses[(lemma, root)] += n
        w = form
        if bare(w)[:1] in "\u0648\u0641" and len(bare(w)) > 3:
            w = re.sub("^[\u0648\u0641][\u064B-\u0652]*", "", w)
        c1 = bare(root_ar.replace(" ", ""))[:1]
        if bare(w)[:1] == c1 and re.match("^." + DAMMA + "\u0648", w):
            ev[(lemma, root)]["w"] += n          # imperative qulu, kunu, shubu
            continue
        if bare(w)[:1] == c1 and re.match("^." + DAMMA + "[^\u0627\u0648\u064A]" + SUKUN + "\u062A", w):
            ev[(lemma, root)]["w"] += n          # qultu, kuntu, shubtu
            continue
        m = re.match("^[\u064A\u062A\u0646\u0623]" + FATHA + "(.)" + "([\u064E\u064F\u0650\u0652]?)" +
                     "([\u0627\u0648\u064A])([\u064B-\u0652]*)(.)", w)
        if not m or not R2.bw(m.group(1)) or bare(m.group(1)) != bare(root_ar.replace(" ", ""))[:1]:
            continue
        v, mid, after = m.group(2), m.group(3), m.group(4)
        if mid == "\u064A" and v in (KASRA, "") and SUKUN not in after:
            ev[(lemma, root)]["y"] += n
        elif mid == "\u0648" and v in (DAMMA, "") and SUKUN not in after:
            ev[(lemma, root)]["w"] += n
        elif mid == "\u0627":
            ev[(lemma, root)]["a"] += n
twin = {"w": "y", "y": "w"}
roots = {r for (r,) in d.execute("SELECT DISTINCT root_bw FROM lane_root_link")} | \
    {r for (r,) in d.execute("SELECT DISTINCT root_bw FROM hadith_lane_root_link")}
st = Counter()
for (lemma, root) in sorted(uses):
    if R2.bw(lemma) in ("SaAra", "TaAfa", "jaA'a", "baAEa", "naAma", "xaAfa"):
        print("  check", R2.bw(lemma), root, dict(ev[(lemma, root)]), uses[(lemma, root)])
for (lemma, root), c in sorted(ev.items(), key=lambda x: -uses[x[0]]):
    own, other = c[root[1]], c[twin[root[1]]]
    st["lemmas with evidence"] += 1
    if other > own and other >= 3:
        t = root[0] + twin[root[1]] + root[2]
        st["imperfect says the twin root"] += 1
        st["uses so filed"] += uses[(lemma, root)]
        print(f"  {R2.bw(lemma)} filed {root}, imperfects {dict(c)}, uses {uses[(lemma, root)]}, twin {t} "
              f"{'has a Lane entry' if t in roots else 'no Lane entry'}")
print(dict(st))
# across twin roots: the same lemma filed under both; the imperfects of both decide
by_lemma = defaultdict(dict)
for (lemma, root), n in uses.items():
    by_lemma[(lemma, root[0] + root[2])][root] = n
moves = Counter()
for (lemma, _), filed in sorted(by_lemma.items()):
    if len(filed) < 2:
        continue
    tot = Counter()
    for root in filed:
        tot.update(ev[(lemma, root)])
    y, w = tot["y"], tot["w"]
    win = "y" if y >= 3 and w == 0 else ("w" if w >= 3 and y == 0 else None)
    line = f"  {R2.bw(lemma)}: " + ", ".join(f"{r} {n} uses {dict(ev[(lemma, r)])}" for r, n in filed.items())
    if win:
        for root, n in filed.items():
            if root[1] != win:
                moves[(R2.bw(lemma), root, root[0] + win + root[2])] += n
        print(line, "-> imperfects say", win)
    else:
        print(line, "-> no decision")
print("moves:", dict(moves), "uses", sum(moves.values()))
