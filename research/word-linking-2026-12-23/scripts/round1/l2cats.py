"""l2cats: research only. Buckets C's non-OK verdicts (judge file 1) by cause, from the judge's English gloss and the
key's class fields; also the two judges' disagreement pairs. Prints counts and English only."""
import json, re, sys
from collections import Counter, defaultdict
keys = {(k["pid"], k["n"]): k for k in map(json.loads, open(sys.argv[1], encoding="utf-8"))}
print("key fields:", sorted(next(iter(keys.values())).keys()))
def load(p):
    out = {}
    for line in open(p, encoding="utf-8"):
        f = [x.strip() for x in line.rstrip("\n").split("\t")]
        if len(f) >= 4 and f[0].startswith("P"):
            try:
                out[f[0], int(f[1])] = (f[2].split("=")[-1].upper(), f[3].split("=")[-1].upper(), f[4] if len(f) > 4 else "")
            except ValueError:
                pass
    return out
j1, j2 = load(sys.argv[2]), load(sys.argv[3])
RULES = [
    ("kana shown as ka'anna/ka'ad/ma'all/sa'ir (hamza spelling merge)", r"^(kana|kada|mal|sara)$"),
    ("illa read as in [root 'wn]", r"^illa$"),
    ("hadha read as verb [hdhw]", r"^hadha$"),
    ("la-hu/la-ha read as wali", r"^la-h"),
    ("pronoun read as verb (hiya/huma/hum)", r"^(hiya|huma|hum)$"),
    ("an/anna/in/inna/imma confusion", r"^(an|anna|in|inna|in \(if\)|imma|ka-anna|lakinna|ala)"),
    ("ay vs ayy / kadha / la'alla / mata / ayyan", r"^(ay|kadha|la'alla|mata|ayyan)"),
    ("min vs man", r"^(min|man)"),
    ("abbreviation haddathana", r"haddathana"),
    ("two words joined in print", r"joined"),
    ("NAME read as ordinary word / wrong name", r"^NAME"),
    ("ab in a kunya read as aba (refuse)", r"^ab "),
    ("ab (his father) read as NAME", r"^ab \(his"),
    ("verb form wrong (I/II/IV/V...)", r"form (I|II|III|IV|V|VI|VIII)|passive|ata \(form"),
    ("elative read as verb or other", r"elative"),
    ("verbal noun / noun read as verb or other noun", r"verbal noun|\(noun\)|^jam'|^qat'|^dhikr|^tamazzuq|^taqatta|^wuqu|^zuhur|^rukub|^man'|^mulamasa|^munabadha|^musahaba|^muqarana|^waqi'a|^libsa|^shuhba|^humra|^basira|^akthariyya|^hujja|^riqqa|^tawali|^'ada'|^hawa|^'umum|^ma'na|^shibh|^nasaba|^asra'a|^'alima|^sajada|^walagha"),
    ("plural or different noun", r"pl\.|^sura|^'azm|^'idw|^alif|^fi'la|^mu'adhdhab"),
]
def bucket(g):
    for name, rx in RULES:
        if re.search(rx, g):
            return name
    return "other: " + g
for judge, jj in (("me", j1),):
    for verdict in ("WRONG", "ROOT"):
        c = Counter(); ex = defaultdict(list)
        for k, (cv, av, g) in jj.items():
            if cv == verdict:
                b = bucket(g); c[b] += 1
                if len(ex[b]) < 6: ex[b].append(f"{k[0]}.{k[1]} {g}")
        print(f"\nC={verdict} by cause (judge {judge}), total {sum(c.values())}")
        for b, n in c.most_common():
            print(f"  {n:4d}  {b}" + ("" if not b.startswith("other") else ""))
        others = [b for b in c if b.startswith("other")]
# disagreement pairs on C
pairs = Counter()
for k in keys:
    a = j1.get(k, ("OK", "-", ""))[0]; b = j2.get(k, ("OK", "-", ""))[0]
    if a != b: pairs[a, b] += 1
print("\nC disagreements (me, sonnet):", dict(pairs))
pairs = Counter()
for k in keys:
    if keys[k]["same"]: continue
    a = j1.get(k, ("OK", "OK", ""))[1]; b = j2.get(k, ("OK", "OK", ""))[1]
    a = "OK" if a not in ("OK", "ROOT", "WRONG") else a; b = "OK" if b not in ("OK", "ROOT", "WRONG") else b
    if a != b: pairs[a, b] += 1
print("A disagreements (me, sonnet):", dict(pairs))
# my C non-OK that sonnet called OK, by my bucket
c = Counter()
for k, (cv, av, g) in j1.items():
    if cv in ("ROOT", "WRONG") and j2.get(k, ("OK",))[0] == "OK":
        c[bucket(g)] += 1
print("\nmy C non-OK that sonnet called OK, by cause:")
for b, n in c.most_common(): print(f"  {n:4d}  {b}")
c = Counter()
for k in keys:
    s = j2.get(k)
    if s and s[0] in ("ROOT", "WRONG") and j1.get(k, ("OK",))[0] == "OK":
        c[k[0][:1]] += 1
print("sonnet C non-OK that I called OK:", sum(c.values()))
