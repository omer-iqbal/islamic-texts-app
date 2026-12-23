"""r2raw: research only. Every analyser's readings of a word (Buckwalter in and out) and which checks pass."""
import sys
from pathlib import Path
sys.path.insert(0, "code/pipeline"); sys.path.insert(0, str(Path(__file__).resolve().parent))
import l2core as L, r2rules as R2, eval_lookup as ev
import builtins
_p = builtins.print
def print(*a): _p(" ".join(str(x) for x in a).encode("ascii", "replace").decode())
T = L.Tools()
bw = R2.bw
for x in sys.argv[1:]:
    w = R2.ar(x)
    print("==", x)
    lb = T.forms.get(("b", L.wf.bare(w)))
    if lb:
        for aid, n in L.parse_index(lb)[:8]:
            d = ev.whole(T.ana, aid)
            print(f"   index {bw(d)} n={n} cells={L.compat_cells(L.av.cells(w), L.av.cells(d), set()) if hasattr(L,'compat_cells') else '?'} compat={L.compat(w, d)}")
    for a in T.fa.analyze(L.shadda_first(w)):
        print(f"   farahidi {bw(a.lemma)} [{bw(a.root or '')}]")
    for a in T.camel.analyze(w)[:10]:
        d = a.get("diac") or ""
        print(f"   camel {bw(d)} lex={bw(a.get('lex') or '')} root={bw(a.get('root') or '')} seat={L.seat_ok(w, d)} compat={L.compat(w, d)}")
    for q in (T.qal.check_word(w) or [])[:10]:
        d = vars(q)
        v = d.get("vocalized") or ""
        print(f"   qalsadi {bw(v)} lemma={bw(d.get('lemma') or '')} root={bw(d.get('root') or '')} type={d.get('type')} seat={L.seat_ok(w, v)} compat={L.compat(w, v) if v else None}")
