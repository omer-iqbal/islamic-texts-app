"""l2score: research only. Scores the judged passages: for the app's lookup today (A) and l2 (C), the share of
words right (OK) and right at least in root (OK or ROOT), by text group, for all words and for content words
(not function words). With two judgement files, also their agreement; disagreements go to a file (ids only).
Prints counts only. Usage: .venv\\Scripts\\python.exe -I l2score.py KEY.jsonl JUDGE1.txt [JUDGE2.txt [DIFF_OUT]]
"""
import json
import sys
from collections import Counter

GROUPS = ["fath", "other", "tafsir", "lisan", "hadith"]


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
        c = f[2].split("=")[-1].upper()
        a = f[3].split("=")[-1].upper() if len(f) > 3 else "-"
        out[f[0], n] = (c, a, f[4] if len(f) > 4 else "")
    return out


def verdicts(keys, j):
    res = {}
    for k in keys:
        c, a, right = j.get((k["pid"], k["n"]), ("OK", "-", ""))
        if c not in ("OK", "ROOT", "WRONG"):
            c = "WRONG"
        if k["same"]:
            a = c
        elif a not in ("OK", "ROOT", "WRONG"):
            a = "OK"
        res[k["pid"], k["n"]] = (c, a)
    return res


def table(keys, res, title):
    print(title)
    print("%-7s %6s | %-15s | %-15s | %-15s | %-15s" % ("group", "words", "C right", "C right root",
                                                       "A right", "A right root"))
    for content in (False, True):
        tot = Counter()
        for g in GROUPS + ["all"]:
            sel = [k for k in keys if (g == "all" or k["group"] == g)
                   and (not content or k["C_pc"] != "P" or k["C"] == "NAME")]
            if not sel:
                continue
            n = len(sel)
            cr = sum(res[k["pid"], k["n"]][0] == "OK" for k in sel)
            crr = sum(res[k["pid"], k["n"]][0] in ("OK", "ROOT") for k in sel)
            ar = sum(res[k["pid"], k["n"]][1] == "OK" for k in sel)
            arr = sum(res[k["pid"], k["n"]][1] in ("OK", "ROOT") for k in sel)
            print("%-7s %6d | %5d %6.1f%%   | %5d %6.1f%%   | %5d %6.1f%%   | %5d %6.1f%%" % (
                g + ("*" if content else ""), n, cr, 100 * cr / n, crr, 100 * crr / n, ar, 100 * ar / n,
                arr, 100 * arr / n))
    print("(* = content words only: nouns, verbs and names)")


def names_table(keys, j, title):
    """Names both ways: C's NAMEs that are right, ordinary words C made names, names C read as words."""
    import re
    right_name = sum(1 for k in keys if k["C"] == "NAME" and j.get((k["pid"], k["n"]), ("OK",))[0] == "OK")
    false_name = sum(1 for k in keys if k["C"] == "NAME" and j.get((k["pid"], k["n"]), ("OK",))[0] != "OK")
    missed = sum(1 for k in keys if k["C"] != "NAME" and (k["pid"], k["n"]) in j
                 and re.search(r"\bNAME\b", j[k["pid"], k["n"]][2] or ""))
    p = right_name / (right_name + false_name) if right_name + false_name else 0
    r = right_name / (right_name + missed) if right_name + missed else 0
    print(f"{title}: names right {right_name}, words made names {false_name}, names read as words {missed}; "
          f"precision {100 * p:.1f}%, recall {100 * r:.1f}%")


def main():
    keys = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
    j1 = load_judge(sys.argv[2])
    r1 = verdicts(keys, j1)
    table(keys, r1, "judge 1")
    names_table(keys, j1, "names, judge 1")
    if len(sys.argv) > 3:
        j2 = load_judge(sys.argv[3])
        r2 = verdicts(keys, j2)
        table(keys, r2, "judge 2")
        names_table(keys, j2, "names, judge 2")
        agree_c = sum(r1[k["pid"], k["n"]][0] == r2[k["pid"], k["n"]][0] for k in keys)
        agree_a = sum(r1[k["pid"], k["n"]][1] == r2[k["pid"], k["n"]][1] for k in keys)
        print("agreement on C verdicts", agree_c, "of", len(keys), "; on A verdicts", agree_a)
        if len(sys.argv) > 4:
            with open(sys.argv[4], "w", encoding="utf-8") as f:
                for k in keys:
                    a, b = r1[k["pid"], k["n"]], r2[k["pid"], k["n"]]
                    if a != b:
                        f.write(f"{k['pid']}\t{k['n']}\tjudge1 C={a[0]} A={a[1]}\tjudge2 C={b[0]} A={b[1]}\t"
                                f"j1: {j1.get((k['pid'], k['n']), ('', '', ''))[2]}\t"
                                f"j2: {j2.get((k['pid'], k['n']), ('', '', ''))[2]}\n")


if __name__ == "__main__":
    main()
