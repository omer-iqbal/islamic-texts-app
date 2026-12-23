"""Counts only: how many words need a choice in context, per text.

For every text: tokens, distinct written forms. For a random sample of N tokens per text (all words, the
frequent ones included): the candidate readings from every local analyser (as pilot.py merges them, the
vowels kept), and how many distinct roots and lemmas remain. Prints ASCII counts only.

Usage: .venv\\Scripts\\python.exe -I ambiguity.py [N]
"""
import random
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_lookup as ev  # noqa: E402
import pilot as pl  # noqa: E402
import word_forms as wf  # noqa: E402
import analyser_vote as av  # noqa: E402


def all_texts():
    yield from ev.texts()
    c = sqlite3.connect(f"{ev.ASSETS}/commentary.sqlite")
    yield "other commentaries", [(k, t) for k, t in c.execute(
        "SELECT key, text FROM hadith_commentary WHERE edition_id NOT LIKE 'fath%'")]
    h = sqlite3.connect(f"{ev.ASSETS}/hadith.sqlite")
    yield "hadith", [(k, " ".join(l.split("\t")[0] for l in w.split("\n"))) for k, w in
                     h.execute("SELECT hadith_key, words FROM hadith_text")]


def readings(w, forms, ana, an, voter):
    cands = []
    kind, al = ev.look_up(forms, w)
    for aid, _ in al:
        src, pos, lem, root, rbw = ev.stem(ana, aid)
        cands.append((lem, root))
    try:
        for c in an.analyze(w):
            cands.append((c.lemma, c.root or ""))
    except Exception:  # noqa: BLE001
        pass
    for a in voter._camel.analyze(w):
        if a.get("diac") and av.compatible(w, a["diac"]):
            cands.append((a.get("lex") or "", (a.get("root") or "").replace(".", "")))
    try:
        for q in voter._qalsadi.check_word(w) or []:
            d = vars(q)
            if d.get("type") != "unknown" and d.get("vocalized") and av.compatible(w, d["vocalized"]):
                cands.append((d.get("lemma") or d.get("original") or "", d.get("root") or ""))
    except Exception:  # noqa: BLE001
        pass
    lemmas, roots = set(), set()
    for lem, root in cands:
        if not lem:
            continue
        lemmas.add(pl.lemma_key(lem))
        r = pl.root_letters(root)
        if r and "#" not in r and r != "NTWS":
            roots.add(r.replace("\u0627", "\u0621") if len(r) <= 4 else r)
    return len(lemmas), len(roots)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 400
    forms, ana = ev.load()
    import farahidi
    an = farahidi.Analyzer()
    voter = av.Voter()
    rng = random.Random(7)
    for name, recs in all_texts():
        toks, distinct = [], Counter()
        for key, text in recs:
            for m in ev.TOK.finditer(ev.TAG.sub("", text)):
                toks.append(m.group())
                distinct[m.group()] += 1
        stats = Counter()
        cache = {}
        for _ in range(n):
            w = toks[rng.randrange(len(toks))]
            if len(wf.bare(w)) < 2:
                stats["one or two letters"] += 1
                continue
            if w not in cache:
                cache[w] = readings(w, forms, ana, an, voter)
            nl, nr = cache[w]
            stats["no reading" if nl == 0 else "one lemma" if nl == 1 else "lemmas differ, one root" if nr <= 1
                  else "roots differ"] += 1
        print(f"== {name}: {len(toks):,} tokens, {len(distinct):,} distinct written forms; sample {n}:")
        for k in ("one or two letters", "one lemma", "lemmas differ, one root", "roots differ", "no reading"):
            print(f"   {k}: {stats[k]} ({stats[k] / n:.0%})")


if __name__ == "__main__":
    main()
