"""r2dev: research only. The round-1 passages (their words, from the round-1 key) read again with round 2. For every
word whose reading changed: the old and new readings, my round-1 verdict and right reading, Sonnet's right reading,
in Buckwalter (ASCII), with the word before and after. Counts to the console, the list to OUT.
Usage: .venv\\Scripts\\python.exe -I r2dev.py STATS.pkl NAMES.pkl KEY.jsonl JUDGE_ME.txt JUDGE_SONNET.txt OUT
"""
import json
import re
import pickle
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import l2core as L  # noqa: E402
import r2rules as R2  # noqa: E402
import r2analyse as RA  # noqa: E402


def load_judge(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        f = [x.strip() for x in line.rstrip("\n").split("\t")]
        if len(f) < 3 or not f[0].startswith("P"):
            continue
        try:
            n = int(f[1])
        except ValueError:
            continue
        out[f[0], n] = (f[2].split("=")[-1].upper(), f[4] if len(f) > 4 else "", f[5] if len(f) > 5 else "")
    return out


def parse(s):
    if s in ("NAME", "none"):
        return (s, "", "")
    pc = s.rsplit(" ", 1)[-1]
    head = s.rsplit(" ", 1)[0]
    if " [" in head:
        lem, root = head.split(" [", 1)
        root = root.rstrip("]")
    else:
        lem, root = head, ""
    return (R2.bare_h(lem).replace("\u0649", "\u064A"), L.letters(root) if root else "", pc)


def main():
    st = pickle.load(open(sys.argv[1], "rb"))
    narr = pickle.load(open(sys.argv[2], "rb"))
    keys = [json.loads(x) for x in open(sys.argv[3], encoding="utf-8")]
    me, so = load_judge(sys.argv[4]), load_judge(sys.argv[5])
    lex = L.Lexicon()
    reg = L.Registry(lex)
    reg.entries = st["entries"]
    reg.groups = defaultdict(list, st["groups"])
    prior = Counter(st["prior"]) + Counter(st["hprior"])
    names = R2.Names(narr, st)
    T = L.Tools()
    by_p = defaultdict(list)
    for k in keys:
        by_p[k["pid"]].append(k)
    stats = Counter()
    lines = []
    roots = {}      # dictionary passages: the entry's root, from the judge files' headers (optional 7th arg)
    if len(sys.argv) > 7:
        for f in sorted(Path(sys.argv[7]).glob("l2judge[0-9].txt")):
            for line in open(f, encoding="utf-8"):
                if line.startswith("== P") and " lisan " in line:
                    pid_, _, key = line.split()[1:4]
                    place = key.split("|", 1)[1]
                    if re.fullmatch(r"[A-Za-z$*<>'&}|{`~]+", place):
                        roots[pid_] = RA.entry_root_of(place)
    for pid in sorted(by_p):
        ks = sorted(by_p[pid], key=lambda k: k["n"])
        toks = [k["tok"] for k in ks]
        res = RA.analyse(toks, T, reg, lex, prior, names, entry_root=roots.get(pid, ""))
        for j, (k, r) in enumerate(zip(ks, res)):
            if r is None:
                continue
            new = RA.show_c(r, reg)
            old = k["C"]
            v, right, gloss = me.get((pid, k["n"]), ("OK", "", ""))
            stats["words"] += 1
            stats["new NAME"] += new == "NAME"
            stats["old NAME"] += old == "NAME"
            if parse(new) == parse(old):
                stats["same", v] += 1
                continue
            stats["changed", v] += 1
            sv, sright, _ = so.get((pid, k["n"]), ("OK", "", ""))
            tag = "CHK"
            if v == "OK":
                tag = "REG?"
            elif right.startswith("NAME") and new == "NAME":
                tag = "FIX"
            elif sright and parse(new)[0] and R2.bare_h(sright.split(" [")[0]) == parse(new)[0]:
                tag = "FIX~"
            stats["tag", tag] += 1
            prev = toks[j - 1] if j else ""
            nxt = toks[j + 1] if j + 1 < len(toks) else ""
            lines.append(f"{pid}.{k['n']} {k['group']} {tag} | {R2.bw(prev)} [{R2.bw(k['tok'])}] {R2.bw(nxt)} | "
                         f"old {R2.bw(old)} (C={v}) | new {R2.bw(new)} {r['cue'] or r['func']} | me: {right} {gloss}"
                         f" | so: {R2.bw(sright)}")
    Path(sys.argv[6]).write_text("\n".join(lines) + "\n", encoding="utf-8")
    for k in sorted(stats, key=str):
        print(k, stats[k])


if __name__ == "__main__":
    main()
