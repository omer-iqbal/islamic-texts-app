import sys
sys.path.insert(0, sys.argv[1])
import r2rules as R2
ar, bw = R2.ar, R2.bw
cases = [
    # (tokens in Buckwalter, index, next class)
    (["qAl", "<in~a", "Allh"], 1, "N"), (["jAz", ">ano", "ykwn"], 1, "V"), (["yqwl", "<ino", "qAl"], 1, "V"),
    (["Eml", "An", "yqwm"], 1, "V"), (["Elm", "An", "Allh"], 1, "N"), (["qAl", "An", "Allh"], 1, "N"),
    (["wl>nhm"], 0, ""), (["fk>nh"], 0, ""), (["k>n"], 0, ""), (["kAn"], 0, ""), (["lAn"], 0, ""), (["l>n"], 0, ""),
    (["<lA"], 0, ""), (["AlA"], 0, ""), (["wa<ila~A"], 0, ""), ([">alaA"], 0, ""),
    (["h*A"], 0, ""), (["fh*A"], 0, ""), (["lh*A"], 0, ""), (["lh"], 0, ""), (["lhA"], 0, ""), (["whmA"], 0, ""),
    (["whm"], 0, ""), (["wahiya"], 0, ""), (["hm~"], 0, ""), (["ham~a"], 0, ""),
    (["bAb", "wmn", "swrp"], 1, "N"), (["wAHtj", "mn", "lm"], 1, "P"), (["mn", "Elm"], 0, "V"), (["man~"], 0, ""),
    (["AlbIAd", ">ay", "glt"], 1, "N"), ([">ayo"], 0, ""), ([">ay~u"], 0, ""), (["fy", ">y"], 1, "N"), ([">yhm"], 0, ""),
    (["k*A"], 0, ""), (["wk*A"], 0, ""), (["lEl~hm"], 0, ""), (["mtY"], 0, ""), (["lknhA"], 0, ""), (["AmA"], 0, ""),
    (["<mA"], 0, ""), ([">byh"], 0, ""), (["Abyh"], 0, ""), ([">bY"], 0, ""), ([">bw"], 0, ""), (["Elyh"], 0, ""),
    (["Ely"], 0, ""), (["ElY"], 0, ""), (["<lyhm"], 0, ""), (["fyh"], 0, ""), (["mnh"], 0, ""), (["Enh"], 0, ""),
    (["vnA"], 0, ""), (["Al*y"], 0, ""), (["ll*y"], 0, ""), (["wAl*yn"], 0, ""), (["hw"], 0, ""), ([">m", "slmp"], 0, ""),
    ([">m", "Almwmnyn"], 0, ""), ([">m"], 0, ""), (["qd"], 0, ""), (["qad~"], 0, ""), (["lm"], 0, ""), (["bl"], 0, ""),
    (["Hyv"], 0, ""), (["bHyv"], 0, ""), (["lA"], 0, ""), (["wlA"], 0, ""), (["fAn"], 0, ""), (["bAn"], 0, ""),
    (["b>n"], 0, ""), (["ln"], 0, ""), (["lnA"], 0, ""), (["hnA"], 0, ""), (["*lk"], 0, ""), (["k*lk"], 0, ""),
]
for toks, i, nc in cases:
    t = [ar(x) for x in toks]
    nb = R2.bare_y(t[i + 1]) if i + 1 < len(t) else ""
    f = R2.decide_function(t, i, nc, nb, 0.5 if toks[i + 1:i + 2] == ["slmp"] else 0.0, False)
    print(f"{' '.join(toks):28s} -> " + (f"{f['name']:10s} {bw(f['lemma'])} [{bw(f['root'])}] {f['pc']} {f['kind']}" if f else "None"))
