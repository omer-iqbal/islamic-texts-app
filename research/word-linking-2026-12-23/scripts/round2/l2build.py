"""l2build: research only (scratchpad). Corpus statistics for l2, from a sample of every text:
  - how common each reading is: EM over the word forms (a form the written vowels leave with one reading
    counts fully for it; an ambiguous form is shared by the current estimate), plus the hadith's own analyses;
  - which word forms are names: how often a form follows ibn/abu/umm or comes before ibn, the forms the hadith
    isnads leave unanalysed or read as proper nouns, and nisbas that follow names.
Prints counts only. Usage: .venv\\Scripts\\python.exe -I l2build.py OUT.pkl [TOKENS_PER_GROUP] [WORKERS]
"""
import multiprocessing as mp
import pickle
import random
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_lookup as ev  # noqa: E402
import word_forms as wf  # noqa: E402
import l2core as L  # noqa: E402
import r2rules as R2  # noqa: E402
import local1  # noqa: E402

TAFSIRS = ("tabari-hajr-1422", "razi-ihya-1420", "ibnkathir-tayba-1420", "kashshaf-kitabarabi-1407")
B = wf.bare
INTRO = {B(x) for x in ["\u0627\u0628\u0646", "\u0628\u0646", "\u0628\u0646\u062A", "\u0627\u0628\u0646\u0629",
                        "\u0623\u0628\u0648", "\u0623\u0628\u064A", "\u0623\u0628\u0627", "\u0623\u0645"]}
BEN = {B("\u0627\u0628\u0646"), B("\u0628\u0646")}

_T = None


def _init():
    global _T
    _T = L.Tools()


def _work(w):
    try:
        return w, _T.raw(w)
    except Exception:  # noqa: BLE001
        return w, []


def records():
    c = sqlite3.connect(f"{ev.ASSETS}/commentary.sqlite")
    t = sqlite3.connect(f"{ev.ASSETS}/tafsir.sqlite")
    lane = sqlite3.connect(f"{ev.ASSETS}/lane.sqlite")
    q = "SELECT text FROM tafsir_passage WHERE edition_id IN (%s)" % ",".join("?" * len(TAFSIRS))
    return {
        "fath": [x for (x,) in c.execute("SELECT text FROM hadith_commentary WHERE edition_id LIKE 'fath%'")],
        "other": [x for (x,) in c.execute("SELECT text FROM hadith_commentary WHERE edition_id NOT LIKE 'fath%'")],
        "tafsir": [x for (x,) in t.execute(q, TAFSIRS)],
        "lisan": [x for (x,) in lane.execute("SELECT text FROM lisan_record")],
    }


def is_nisba(b):
    return len(b) >= 5 and b.startswith("\u0627\u0644") and b.endswith("\u064A")


def main():
    out_path = sys.argv[1]
    per = int(sys.argv[2]) if len(sys.argv) > 2 else 400000
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    t0 = time.time()
    rng = random.Random(20261223)
    seqs = []
    for name, recs in records().items():
        idx = list(range(len(recs)))
        rng.shuffle(idx)
        n = 0
        for i in idx:
            toks = ev.TOK.findall(ev.TAG.sub("", recs[i]))
            seqs.append(toks)
            n += len(toks)
            if n >= per:
                break
        print(name, "records", len(recs), "tokens sampled", n)
    forms = Counter(w for s in seqs for w in s)
    print("tokens", sum(forms.values()), "distinct forms", len(forms))

    # names (round 2): every form as written (alif maqsura kept), how often it stands where names stand
    # (after ibn, abu, umm, bint, banu, or before ibn) and how often it follows a citing word (qala, 'an, ...)
    total, namectx, aftercue = Counter(), Counter(), Counter()
    for s in seqs:
        bs = [R2.bare_y(w) for w in s]
        for i, b in enumerate(bs):
            total[b] += 1
            pb = bs[i - 1] if i else ""
            pb2 = pb[1:] if len(pb) >= 3 and pb[0] in R2.WA else pb
            nb = bs[i + 1] if i + 1 < len(bs) else ""
            if pb in R2.INTRO or pb2 in R2.INTRO or nb in R2.BEN:
                namectx[b] += 1
            if pb in R2.SOFT_PREV:
                aftercue[b] += 1
    print("forms in name places (ratio >= .5)", sum(1 for b, n in namectx.items() if n >= 3 and n / total[b] >= 0.5),
          "forms after citing words (ratio >= .5)", sum(1 for b, n in aftercue.items() if n >= 3 and n / total[b] >= 0.5))

    # readings of every distinct form, on all workers
    lex = L.Lexicon()
    reg = L.Registry(lex)
    merged = {}
    todo = list(forms)
    t1 = time.time()
    with mp.Pool(workers, initializer=_init) as pool:
        for k, (w, raw) in enumerate(pool.imap_unordered(_work, todo, chunksize=256)):
            merged[w] = reg.merge(raw)
            if k and k % 50000 == 0:
                print("analysed", k, "forms, %.0f s" % (time.time() - t1), flush=True)
    print("analysed", len(merged), "forms in %.0f s" % (time.time() - t1), "readings", len(reg.entries))
    none = sum(n for w, n in forms.items() if not merged.get(w))
    print("tokens with no reading", none)

    # EM over forms
    p = defaultdict(lambda: 1.0)
    for it in range(6):
        cnt = defaultdict(float)
        for w, n in forms.items():
            ids = list(merged.get(w, {}))
            if not ids:
                continue
            z = sum(p[i] for i in ids)
            for i in ids:
                cnt[i] += n * p[i] / z
        p = defaultdict(float, cnt)
    one = sum(n for w, n in forms.items() if len(merged.get(w, {})) == 1)
    print("tokens whose vowels leave one reading", one)

    # the hadith's own analyses, counted by reading
    tools_forms, ana = ev.load()
    hcount = Counter()
    h = sqlite3.connect(f"{ev.ASSETS}/hadith.sqlite")
    per_aid = Counter()
    for (words,) in h.execute("SELECT words FROM hadith_text"):
        for line in words.split("\n"):
            f = line.split("\t")
            if len(f) > 4 and f[4]:
                per_aid[int(f[4])] += 1
    for aid, n in per_aid.items():
        src, pos, lem, root, rbw = ev.stem(ana, aid)
        pc, pn = L.qac_class(pos)
        i = reg.get(lem, root, pc) if lem else None
        if i is not None:
            hcount[i] += n
    print("hadith tokens counted", sum(hcount.values()))

    with open(out_path, "wb") as f:
        pickle.dump({"entries": reg.entries, "groups": dict(reg.groups), "prior": dict(p), "hprior": dict(hcount),
                     "total": dict(total), "namectx": dict(namectx), "aftercue": dict(aftercue)}, f)
    print("saved; %.0f s in all" % (time.time() - t0))


if __name__ == "__main__":
    main()
