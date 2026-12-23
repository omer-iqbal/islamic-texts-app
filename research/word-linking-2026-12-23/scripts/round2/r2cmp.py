"""r2cmp: research only. Two runs of the same passages (same seed): which words' C readings changed, with the
judges' verdicts on the old reading. Buckwalter only. Usage: r2cmp.py OLDKEY NEWKEY JUDGE1 JUDGE2 OUT"""
import json, sys, importlib.util
from collections import Counter
from pathlib import Path
sys.path.insert(0, "code/pipeline"); sys.path.insert(0, str(Path(__file__).resolve().parent))
import r2rules as R2
spec = importlib.util.spec_from_file_location("sc", str(Path(__file__).resolve().parent / "l2score.py"))
sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
old = {(k["pid"], k["n"]): k for k in map(json.loads, open(sys.argv[1], encoding="utf-8"))}
new = {(k["pid"], k["n"]): k for k in map(json.loads, open(sys.argv[2], encoding="utf-8"))}
j1, j2 = sc.load_judge(sys.argv[3]), sc.load_judge(sys.argv[4])
st, lines = Counter(), []
for key in sorted(old):
    o, n = old[key], new.get(key)
    if n is None or n["tok"] != o["tok"]:
        st["misaligned"] += 1
        continue
    st["words"] += 1
    if n["C"] == o["C"]:
        continue
    v1 = j1.get(key, ("OK", "-", ""))
    v2 = j2.get(key, ("OK", "-", ""))
    disp = bool(o["func"]) and o["func"] == n["func"]
    st["changed", "display" if disp else "reading", v1[0]] += 1
    if disp and v1[0] == "OK":
        continue
    prev, nxt = old.get((key[0], key[1] - 1)), old.get((key[0], key[1] + 1))
    lines.append(f"{key[0]}.{key[1]} {o['group']} me={v1[0]} so={v2[0]} | {R2.bw(prev['tok']) if prev else ''} "
                 f"[{R2.bw(o['tok'])}] {R2.bw(nxt['tok']) if nxt else ''} | old {R2.bw(o['C'])} | new {R2.bw(n['C'])} "
                 f"{n['cue'] or n['func']} | right: {v1[2]}" + (" | DISPLAY" if disp else ""))
Path(sys.argv[5]).write_text("\n".join(lines) + "\n", encoding="utf-8")
print(dict(st))
