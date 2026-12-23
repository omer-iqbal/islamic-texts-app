"""r2look: research only. Round-1 errors of C, with the previous and next word, in Buckwalter (ASCII), for the
kinds named on the command line (a regex over my English gloss). Prints ASCII only.
Usage: .venv\\Scripts\\python.exe -I r2look.py KEY.jsonl JUDGE_ME.txt REGEX [MAX]
"""
import json
import re
import sys
from collections import defaultdict

sys.path.insert(0, "code/pipeline")
from arabic import BUCKWALTER  # noqa: E402

TO_BW = {chr(v): k for k, v in BUCKWALTER.items()}


def bw(s):
    return "".join(TO_BW.get(c, c if c.isascii() else "?") for c in s or "")


def main():
    keys = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
    rx = re.compile(sys.argv[3])
    mx = int(sys.argv[4]) if len(sys.argv) > 4 else 60
    by_p = defaultdict(list)
    for k in keys:
        by_p[k["pid"]].append(k)
    pos = {}
    for pid, ks in by_p.items():
        ks.sort(key=lambda k: k["n"])
        for i, k in enumerate(ks):
            pos[pid, k["n"]] = (ks[i - 1]["tok"] if i else "", ks[i + 1]["tok"] if i + 1 < len(ks) else "")
    n = 0
    for line in open(sys.argv[2], encoding="utf-8"):
        f = [x.strip() for x in line.rstrip("\n").split("\t")]
        if len(f) < 5 or not f[0].startswith("P"):
            continue
        g = f[5] if len(f) > 5 else ""
        right = f[4]
        if not rx.search(right) and not rx.search(g):
            continue
        k = next((x for x in by_p[f[0]] if x["n"] == int(f[1])), None)
        if k is None:
            continue
        p, nx = pos[f[0], k["n"]]
        cands = "; ".join(f"{bw(c)}:{s}" for c, s in k["cands"][:4])
        print(f"{f[0]}.{f[1]} {k['group']} {f[2]} | {bw(p)} [{bw(k['tok'])}] {bw(nx)} | C {bw(k['C'])} | right {right}"
              f" | {g} | cands {cands}")
        n += 1
        if n >= mx:
            break
    print("shown", n)


if __name__ == "__main__":
    main()
