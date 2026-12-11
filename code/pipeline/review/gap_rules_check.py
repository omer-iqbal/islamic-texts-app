"""Measures hadith_gap_rules.py with form_reuse.py, in h02's order. Count-only.

Run with the project's .venv (CAMeL for the proper-noun test), from the root:
    .venv/Scripts/python.exe -I code/pipeline/review/gap_rules_check.py [--list N]

On the tokens with no hadith_morph row that h01 does not mark as names:
  6 the word list (data/overrides/hadith_word_list.csv), exact forms
  7 form reuse, its index holding every analysed token and the word list's rows
  8 names: after an introducer, then the name list, then CAMeL's proper nouns
Benchmarks: in the isnad (h01 marks narrators), how often the token after each
introducer is a marked name; on Quran-analysed tokens, how often CAMeL's
proper-noun test agrees with QAC. --list N prints N tokens per rule with two
words of context each side, in Buckwalter, to judge by hand.
"""

from __future__ import annotations

import argparse
import random
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import analyser_vote as av  # noqa: E402
import common  # noqa: E402
import form_reuse as fr  # noqa: E402
import hadith_gap_rules as gr  # noqa: E402
import lane_headword_lookup as lhl  # noqa: E402

SEED = 20261211


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", type=int, default=0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="ascii", errors="backslashreplace")
    bw = lambda s: "".join(lhl.TOBW.get(c, "?") for c in s or "")  # noqa: E731
    con = sqlite3.connect(f"file:{common.CONTENT_DB.as_posix()}?mode=ro", uri=True)
    words, seq = {}, defaultdict(dict)
    for k, p, t, n, part in con.execute("SELECT hadith_key, position, text, narrator, part FROM hadith_word"):
        words[(k, p)] = (t, n, part)
        seq[k][p] = t
    stem = {}
    for k, p, root, lem, pos, src in con.execute(
            "SELECT hadith_key, position, root_bw, lemma_ar, pos, source FROM hadith_morph "
            "WHERE segment_type = 'STEM' ORDER BY hadith_key, position, segment_no"):
        stem.setdefault((k, p), (root, lem, pos, src))
    prev = lambda key: seq[key[0]].get(key[1] - 1)  # noqa: E731
    ctx = lambda key: " ".join(bw(seq[key[0]].get(key[1] + d, "")) for d in (-2, -1)) + " [" + \
        bw(seq[key[0]][key[1]]) + "] " + " ".join(bw(seq[key[0]].get(key[1] + d, "")) for d in (1, 2))  # noqa: E731
    vote = av.Voter()

    # benchmarks
    b = defaultdict(Counter)
    for (k, p), (t, n, part) in words.items():
        pk = (k, p - 1)
        if part == "isnad" and pk in words and words[pk][2] == "isnad":
            kind = gr.introducer(words[pk][0])
            if kind:
                key = fr.letters(words[pk][0])
                b[key]["n"] += 1
                b[key]["name"] += bool(n)
    print("benchmark 1: in the isnad, the token after an introducer is a name h01 marks")
    for key, c in sorted(b.items(), key=lambda x: -x[1]["n"])[:8]:
        print(f"    {bw(key):6} {c['name']:7,d} of {c['n']:7,d}  {100 * c['name'] / c['n']:5.1f}%")
    gold = sorted(k for k, a in stem.items() if a[3] == "quran_form")
    random.Random(SEED).shuffle(gold)
    c = Counter()
    for key in gold[:60000]:
        if vote.proper_noun(words[key][0]):
            c["n"] += 1
            c["PN"] += stem[key][2] == "PN"
    print(f"benchmark 2: CAMeL proper noun on 60,000 quran_form tokens: {c['n']:,}; QAC PN {c['PN']:,} "
          f"({100 * c['PN'] / max(1, c['n']):.1f}%)")

    # the steps
    forms = lhl.name_forms([t for t, n, _ in words.values() if n])
    gaps = [k for k, (t, n, _) in sorted(words.items()) if k not in stem and not n and not lhl.is_name(t, forms)]
    listed, err = gr.word_list()
    if err:
        print("FAIL", err)
        return 1
    idx = fr.FormIndex()
    for key, (root, lem, pos, _) in stem.items():
        idx.add(words[key][0], root, lem, pos)
    done, by = {}, Counter()
    for key in gaps:
        e = listed.get(fr.nfc(words[key][0]))
        if e:
            done[key] = "6 word list"
    for f, e in listed.items():
        idx.add(f, e.root_bw, e.lemma_ar, e.pos)
    for key in gaps:
        if key not in done and idx.lookup(words[key][0]):
            done[key] = "7 form reuse"
    names = gr.NameList()
    for key, (t, n, part) in words.items():
        a = stem.get(key)
        names.add_context(t, prev(key), quran_word=bool(a and a[3] == "quran_form" and a[2] != "PN"))
    for key in gaps:
        if key in done:
            continue
        t = words[key][0]
        if gr.after_introducer(t, prev(key)):
            done[key] = "8a name: after an introducer"
        elif names.has(t):
            done[key] = "8b name: name list"
        elif vote.proper_noun(t):
            done[key] = "8c name: CAMeL proper noun"
    unused = [e.form_bw for f, e in listed.items() if not any(fr.nfc(words[k][0]) == f for k in gaps)]
    print(f"\n{len(gaps):,} tokens unanalysed (names h01 marks left out)")
    parts = defaultdict(Counter)
    for key, s in done.items():
        parts[s][words[key][2] or "-"] += 1
    for s in sorted(parts):
        n = sum(parts[s].values())
        print(f"    {s:30} {n:6,d}   " + ", ".join(f"{p} {v:,}" for p, v in parts[s].most_common()))
    print(f"    {'left':30} {len(gaps) - len(done):6,d}")
    if unused:
        print(f"    word-list forms not found among them: {', '.join(unused)}")
    for s in sorted(parts):
        if s.startswith("8") and args.list:
            print(f"\n  {s}")
            keys = [k for k, v in done.items() if v == s]
            for key in random.Random(SEED).sample(keys, min(args.list, len(keys))):
                print(f"      {ctx(key)}")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
