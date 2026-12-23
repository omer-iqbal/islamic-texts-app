"""r2why: research only. For words of the round-1 passages (P01.5 ...): the evidence behind round 2's decision,
in Buckwalter. Usage: r2why.py STATS.pkl NAMES.pkl KEY.jsonl PID.N ..."""
import json, pickle, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, "code/pipeline"); sys.path.insert(0, str(Path(__file__).resolve().parent))
import l2core as L, r2rules as R2, r2analyse as RA
st = pickle.load(open(sys.argv[1], "rb")); narr = pickle.load(open(sys.argv[2], "rb"))
keys = [json.loads(x) for x in open(sys.argv[3], encoding="utf-8")]
lex = L.Lexicon(); reg = L.Registry(lex); reg.entries = st["entries"]; reg.groups = defaultdict(list, st["groups"])
prior = Counter(st["prior"]) + Counter(st["hprior"]); names = R2.Names(narr, st); T = L.Tools()
by_p = defaultdict(list)
for k in keys: by_p[k["pid"]].append(k)
first = narr.get("first", {})
for want in sys.argv[4:]:
    pid, n = want.split("."); n = int(n)
    ks = sorted(by_p[pid], key=lambda k: k["n"]); toks = [k["tok"] for k in ks]
    res = RA.analyse(toks, T, reg, lex, prior, names)
    j = next(x for x, k in enumerate(ks) if k["n"] == n); r = res[j]; w = toks[j]
    print(f"== {want} {R2.bw(' '.join(toks[max(0, j - 3):j]))} [{R2.bw(w)}] {R2.bw(' '.join(toks[j + 1:j + 3]))}")
    print("   C:", R2.bw(RA.show_c(r, reg)), "| func", r["func"], "| cue", r["cue"])
    e = names.best(R2.bare_y(w))
    if e:
        v = e["v"]
        print(f"   name ev: v={R2.bw(v)} nn={e['nn']} tot_h={e['tot_h']} nr={e['nr']:.2f} cr={e['cr']:.2f} qr={e['qr']:.2f}"
              f" cq={e['cq']} t={e['t']} first={first.get(v, 0)} spell=" + ",".join(R2.bw(s) for s in list(names.spell.get(v, {}))[:3]))
    m = reg.merge(T.raw(w))
    for k2, c in sorted(m.items(), key=lambda kv: -L.score(kv[0], kv[1], None, prior, reg, lex))[:5]:
        en = reg.entries[k2]
        print(f"   cand {R2.bw(en['lemma'])} [{R2.bw(en['root'])}] {en['pc']} src={sorted(c['src'])} ex={c['ex']} lt={c['lt']} st={c['st']} pn={c['pn']}"
              f" prior={prior.get(k2, 0)} score={L.score(k2, c, None, prior, reg, lex):.2f}")
