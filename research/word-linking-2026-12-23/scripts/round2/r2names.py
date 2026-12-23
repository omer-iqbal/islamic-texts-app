"""r2names: research only. A name list from the hadith collections' narrator tags (Sanadset, carried onto our
words by h01): for every bare word form, how often it is a word of a narrator's name and how often it is not
(the rest of the isnad, and the matn), with the vowelled spellings it has as a name.
Writes a pickle; prints counts and Buckwalter only.
Usage: .venv\\Scripts\\python.exe -I r2names.py CONTENT_DB OUT.pkl [FORM_BW ...]
"""
import pickle
import sqlite3
import sys
from collections import Counter, defaultdict

sys.path.insert(0, "code/pipeline")
import word_forms as wf  # noqa: E402
from arabic import BUCKWALTER  # noqa: E402
sys.path.insert(0, __import__('os').path.dirname(__file__))
import r2rules as R2  # noqa: E402

TO_BW = {chr(v): k for k, v in BUCKWALTER.items()}
FROM_BW = {k: chr(v) for k, v in BUCKWALTER.items()}


def bw(s):
    return "".join(TO_BW.get(c, "?") for c in s or "")


def main():
    con = sqlite3.connect(sys.argv[1])
    name, isnad_other, matn = Counter(), Counter(), Counter()
    spell = defaultdict(Counter)
    first, last = Counter(), Counter()
    n = 0
    prev_key, prev_nar = None, 0
    for key, text, part, nar in con.execute("SELECT hadith_key, text, part, narrator FROM hadith_word "
                                            "ORDER BY hadith_key, position"):
        n += 1
        b = R2.bare_y(text)
        if nar:
            name[b] += 1
            spell[b][wf.normalized(text)] += 1
            if not (key == prev_key and prev_nar == nar):
                first[b] += 1
        elif part == "isnad":
            isnad_other[b] += 1
        else:
            matn[b] += 1
        prev_key, prev_nar = key, nar
    print("words", n, "name words", sum(name.values()), "distinct name forms", len(name))
    with open(sys.argv[2], "wb") as f:
        pickle.dump({"name": dict(name), "isnad_other": dict(isnad_other), "matn": dict(matn),
                     "spell": {b: dict(c.most_common(6)) for b, c in spell.items()}, "first": dict(first)}, f)
    print("top name forms:", " ".join(f"{bw(b)}:{c}" for b, c in name.most_common(40)))
    for x in sys.argv[3:]:
        b = R2.bare_y("".join(FROM_BW.get(c, c) for c in x))
        t = name[b] + isnad_other[b] + matn[b]
        print(f"{x}: name {name[b]} isnad-other {isnad_other[b]} matn {matn[b]} ratio "
              f"{name[b] / t if t else 0:.2f} first {first[b]} spellings "
              + " ".join(f"{bw(s)}:{c}" for s, c in spell[b].most_common(3)))


if __name__ == "__main__":
    main()
