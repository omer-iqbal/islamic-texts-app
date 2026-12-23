"""Score the pilot answers against my judgments (candidate numbers in pilotB.txt; NAME; NONE).

Usage: python -I score.py answers_x.txt [...]
Prints ASCII only: per file, right / lenient / wrong, and the ids of the wrong ones.
"""
import sys

# id: (right answers, also acceptable)
G = {
    "fath-1": ({1}, ()), "fath-2": ({1, 2}, ()), "fath-3": ({"NAME"}, {1}), "fath-4": ({1}, ()),
    "fath-5": ({1}, ()), "fath-6": ({1}, ()), "fath-7": ({1}, ()), "fath-8": ({1}, ()),
    "fath-9": ({2, 3}, ()), "fath-10": ({1, 2}, ()), "fath-11": ({1}, ()), "fath-12": ({1, 2}, ()),
    "fath-13": ({1, 2}, ()), "fath-14": ({1}, ()), "fath-15": ({1}, ()), "fath-16": ({1, 2}, ()),
    "fath-17": ({1}, ()), "fath-18": ({"NAME"}, {1, 2}), "fath-19": ({1}, ()), "fath-20": ({4}, ()),
    "fath-21": ({4}, ()), "fath-22": ({2}, ()), "fath-23": ({1, 2, 3}, ()), "fath-24": ({1}, ()),
    "fath-25": ({2, 3}, {1}),
    "tafsir-1": ({1}, ()), "tafsir-2": ({"NAME", 1, 2}, ()), "tafsir-3": ({1, 2}, ()), "tafsir-4": ({4}, ()),
    "tafsir-5": ({2, 3}, ()), "tafsir-6": ({1}, ()), "tafsir-7": ({"NAME", 2}, {1}), "tafsir-8": ({1, 2, 3}, ()),
    "tafsir-9": ({1}, ()), "tafsir-10": ({1, 2, 3}, ()), "tafsir-11": ({1}, ()), "tafsir-12": ({2}, ()),
    "tafsir-13": ({1, 2}, ()), "tafsir-14": ({1, 2}, ()), "tafsir-15": ({"NAME", 1, 2}, ()), "tafsir-16": ({4}, ()),
    "tafsir-17": ({1}, ()), "tafsir-18": ({2, 13}, {1}), "tafsir-19": ({"NAME", 1, 2}, ()), "tafsir-20": ({1}, ()),
    "tafsir-21": ({1, 2, 3}, ()), "tafsir-22": ({2}, ()), "tafsir-23": ({2}, ()), "tafsir-24": ({1}, ()),
    "tafsir-25": ({1}, ()),
    "lisan-1": ({1}, ()), "lisan-2": ({1}, ()), "lisan-3": ({2}, ()), "lisan-4": ({1}, ()), "lisan-5": ({2}, ()),
    "lisan-6": ({1}, ()), "lisan-7": ({1, 2}, ()), "lisan-8": ({1, 3}, ()), "lisan-9": ({1}, ()),
    "lisan-10": ({1}, ()), "lisan-11": ({1}, ()), "lisan-12": ({1}, ()), "lisan-13": ({1}, ()),
    "lisan-14": ({1}, ()), "lisan-15": ({1}, ()), "lisan-16": ({7}, ()), "lisan-17": ({1, 2}, ()),
    "lisan-18": ({1}, ()), "lisan-19": ({1}, ()), "lisan-20": ({2}, ()), "lisan-21": ({3}, {2}),
    "lisan-22": ({1, 2, 3}, ()), "lisan-23": ({1}, ()), "lisan-24": ({"NONE"}, ()), "lisan-25": ({1}, ()),
}


def parse(ans):
    a = ans.strip()
    if a.upper().startswith("NAME"):
        return "NAME"
    if a.upper().startswith("NONE"):
        return "NONE"
    try:
        return int(a.split()[0].strip(".:"))
    except ValueError:
        return "?"


for path in sys.argv[1:]:
    got = {}
    for line in open(path, encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if len(f) >= 2 and f[0].strip() in G:
            got[f[0].strip()] = parse(f[1])
    right = lenient = 0
    wrong, none_ids = [], []
    by_text = {}
    for k, (ok, also) in G.items():
        a = got.get(k, "missing")
        t = k.split("-")[0]
        by_text.setdefault(t, [0, 0])
        by_text[t][1] += 1
        if a in ok:
            right += 1
            by_text[t][0] += 1
            if a == "NONE":
                none_ids.append(k)
        elif a in also:
            lenient += 1
        else:
            wrong.append(f"{k}={a}")
    print(f"{path.split(chr(92))[-1].split('/')[-1]}: {len(got)} answers; right {right}/75, "
          f"acceptable {lenient}, wrong {len(wrong)}; by text "
          + ", ".join(f"{t} {r}/{n}" for t, (r, n) in by_text.items()))
    print("   wrong:", " ".join(wrong))
    if none_ids:
        print("   NONE answers to check by hand:", " ".join(none_ids))
