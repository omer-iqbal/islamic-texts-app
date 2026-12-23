"""Counts only: farahidi with the marks in stored order vs shadda first, and each analyser's speed per word."""
import random, re, sqlite3, sys, time, unicodedata
sys.path.insert(0, "code/pipeline"); sys.path.insert(0, sys.argv[1])
import eval_lookup as ev
import analyser_vote as av
import farahidi
SH = "\u0651"
def shadda_first(w):
    return re.sub("([\u064B-\u0650\u0652])" + SH, SH + r"\1", w)
an = farahidi.Analyzer(); voter = av.Voter()
c = sqlite3.connect(f"{ev.ASSETS}/commentary.sqlite")
toks = []
for (t,) in c.execute("SELECT text FROM hadith_commentary WHERE edition_id LIKE 'fath%' LIMIT 3000"):
    toks += ev.TOK.findall(ev.TAG.sub("", t))
forms = sorted(set(toks)); random.Random(7).shuffle(forms); forms = forms[:2000]
sh = [w for w in forms if SH in w]
print("forms", len(forms), "with shadda", len(sh), "NFC==stored", sum(unicodedata.normalize("NFC", w) == w for w in forms))
def n_ok(ws, f):
    ok = 0
    for w in ws:
        try:
            ok += bool(an.analyze(f(w)))
        except Exception:
            pass
    return ok
print("farahidi readings found, shadda words: stored order", n_ok(sh, lambda w: w), "shadda first", n_ok(sh, shadda_first), "of", len(sh))
for name, f in [("farahidi", lambda w: an.analyze(shadda_first(w))), ("camel", lambda w: voter._camel.analyze(w)),
                ("qalsadi", lambda w: voter._qalsadi.check_word(w))]:
    t = time.perf_counter(); bad = 0
    for w in forms[:500]:
        try: f(w)
        except Exception: bad += 1
    print(name, "ms per word %.1f" % ((time.perf_counter() - t) * 2), "errors", bad)
