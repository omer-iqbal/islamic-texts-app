"""Counts and Buckwalter only: why vowelled forms keep several readings."""
import pickle, random, sys
sys.path.insert(0, "code/pipeline"); sys.path.insert(0, sys.argv[1])
import eval_lookup as ev, word_forms as wf, l2core as L
from farahidi.translit import arabic_to_bw as bw
from collections import Counter
st = pickle.load(open(sys.argv[2], "rb"))
lex = L.Lexicon(); reg = L.Registry(lex); reg.entries = st["entries"]; reg.groups.update(st["groups"])
T = L.Tools()
import sqlite3
c = sqlite3.connect(f"{ev.ASSETS}/commentary.sqlite")
toks = []
for (t,) in c.execute("SELECT text FROM hadith_commentary WHERE edition_id LIKE 'fath%' LIMIT 400"):
    toks += ev.TOK.findall(ev.TAG.sub("", t))
forms = [w for w, n in Counter(toks).most_common() if len(wf.bare(w)) >= 3 and ev.VOW.search(w)]
random.Random(3).shuffle(forms)
nid = Counter()
shown = 0
for w in forms[:400]:
    m = reg.merge(T.raw(w))
    nid[min(len(m), 6)] += 1
    if len(m) > 1 and shown < 25:
        shown += 1
        print(bw(w), "|", "; ".join(f"{bw(reg.entries[i]['lemma'])}/{bw(reg.entries[i]['root'])}/{reg.entries[i]['pc']}/"
              + ",".join(sorted(x['src'])) + (f"/ex{x['ex']}" if x['ex'] else "") + (f"/lt{x['lt']}" if x['lt'] else "")
              for i, x in m.items()))
print("readings per vowelled form", sorted(nid.items()))
