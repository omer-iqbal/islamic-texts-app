import re, sys
from collections import Counter
sys.path.insert(0, "code/pipeline"); sys.path.insert(0, sys.argv[1])
import r2rules as R2
c = Counter(); shown = Counter()
for line in open(sys.argv[2], encoding="utf-8"):
    if " REG? " not in line: continue
    parts = [p.strip() for p in line.split(" | ")]
    old = re.match(r"old (.*) \(C=(\w+)\)", parts[2]).group(1)
    new = parts[3][4:]
    ol, nl = old.split(" ")[0], new.split(" ")[0]
    if ol == "NAME" or nl == "NAME": continue
    lo = R2.bare_h(R2.ar(ol)).replace("\u0649", "\u064A").replace("\u0671", "\u0627")
    ln = R2.bare_h(R2.ar(nl)).replace("\u0649", "\u064A").replace("\u0671", "\u0627")
    k = "letters same" if lo == ln else "letters differ"
    pair = f"{ol} -> {nl}"
    c[k] += 1
    shown[k, pair] += 1
for k in c: print(k, c[k])
for (k, pair), n in sorted(shown.items(), key=lambda x: (x[0][0], -x[1])):
    print(f"  {k[:7]} {n:3d}  {pair}")
