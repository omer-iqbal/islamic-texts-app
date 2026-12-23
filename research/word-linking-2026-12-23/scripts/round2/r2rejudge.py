"""r2rejudge: research only. Carries the judged verdicts of one run over to a re-run of the same passages: words
whose reading did not change keep their verdicts; changed words get the verdicts in NEW (pid.n=VERDICT, one per
line). The baseline (A) keeps the old run's reading and verdict. Writes a merged key and judge file.
Usage: r2rejudge.py OLDKEY NEWKEY JUDGE NEW_VERDICTS OUTKEY OUTJUDGE"""
import json, sys
from pathlib import Path
old = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
new = {(k["pid"], k["n"]): k for k in map(json.loads, open(sys.argv[2], encoding="utf-8"))}
J = {}
for line in open(sys.argv[3], encoding="utf-8"):
    f = [x.strip() for x in line.rstrip("\n").split("\t")]
    if len(f) >= 3 and f[0].startswith("P") and f[1].isdigit():
        J[f[0], int(f[1])] = f
NV = {}
for line in open(sys.argv[4], encoding="utf-8"):
    line = line.split("#")[0].strip()
    if line:
        key, v = line.split("=")
        pid, n = key.split(".")
        NV[pid, int(n)] = v.strip().upper()
keys, lines, missing = [], [], []
for o in old:
    key = (o["pid"], o["n"])
    n = new[key]
    f = J.get(key, [o["pid"], str(o["n"]), "C=OK", "A=-", "", ""])
    c_old = f[2].split("=")[-1].upper()
    a_old = f[3].split("=")[-1].upper() if len(f) > 3 else "-"
    if o["same"]:
        a_old = c_old                      # the baseline had the same reading as the old C
    elif a_old not in ("OK", "ROOT", "WRONG"):
        a_old = "OK"
    m = dict(o)
    if n["C"] != o["C"]:
        if key in NV:
            c = NV[key]
        elif o["func"] and o["func"] == n["func"] and c_old == "OK":
            c = "OK"                       # the same small word, shown in the table's spelling (fiy for fiY)
        else:
            missing.append(key)
            continue
        m.update({k: n[k] for k in ("C", "C_pc", "cue", "func", "cands")})
        m["same"] = False
    else:
        c = c_old
    keys.append(m)
    lines.append("\t".join([o["pid"], str(o["n"]), f"C={c}", f"A={a_old}"] + f[4:6]))
if missing:
    sys.exit(f"no verdict for {len(missing)} changed words: {missing[:10]}")
Path(sys.argv[5]).write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in keys), encoding="utf-8")
Path(sys.argv[6]).write_text("\n".join(lines) + "\n", encoding="utf-8")
print("words", len(keys), "changed", sum(1 for k in keys if not k["same"] and (k["pid"], k["n"]) in NV))
