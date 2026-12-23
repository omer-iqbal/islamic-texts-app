import re, sys
from collections import Counter, defaultdict
sys.path.insert(0, "code/pipeline")
sys.path.insert(0, sys.argv[1])
import l2core as L
import r2rules as R2
def parse(s):
    s = s.strip()
    if s.startswith("NAME") or s.startswith("none"):
        return (s.split()[0], "", "")
    m = re.match(r"(\S+)(?: \[(\S*)\])? (\S+)$", s)
    if not m:
        return (s, "", "?")
    return (m.group(1), m.group(2) or "", m.group(3))
cats = Counter(); ex = defaultdict(list)
for line in open(sys.argv[2], encoding="utf-8"):
    parts = [p.strip() for p in line.split(" | ")]
    head = parts[0].split()
    tag = head[2]
    old = re.match(r"old (.*) \(C=(\w+)\)", parts[2])
    new = re.match(r"new (.*)", parts[3]).group(1)
    o = parse(old.group(1)); v = old.group(2)
    nw = new.rsplit(" ", 1)
    # new may end with the cue/func word
    n = parse(new) if parse(new)[2] in ("N", "V", "P") or new.startswith("NAME") or new.startswith("none") else parse(nw[0])
    rule = new.split()[-1] if not new.endswith((" N", " V", " P")) and not new in ("NAME", "none") else ""
    def rk(x): return L.letters(R2.ar(x)) if x else ""
    if n[0] == "NAME" and o[0] != "NAME": c = "to NAME (" + rule + ")"
    elif o[0] == "NAME" and n[0] != "NAME": c = "from NAME"
    elif rk(o[1]) == rk(n[1]) and o[2] == n[2]: c = "same root+class, lemma differs"
    elif rk(o[1]) == rk(n[1]): c = f"same root, class {o[2]}->{n[2]}"
    elif o[2] == "P" and n[2] == "P": c = "particle -> other particle"
    else: c = f"root differs ({o[2]}->{n[2]})"
    cats[tag, c] += 1
    if len(ex[tag, c]) < 8: ex[tag, c].append(f"{head[0]} {parts[1]} || {old.group(1)} -> {new}")
for k in sorted(cats, key=lambda k: (k[0], -cats[k])):
    print(f"{cats[k]:4d} {k[0]:5s} {k[1]}")
if len(sys.argv) > 3:
    for k in sorted(ex):
        if k[0] == sys.argv[3]:
            print("\n##", k[1])
            for e in ex[k]: print("  ", e)
