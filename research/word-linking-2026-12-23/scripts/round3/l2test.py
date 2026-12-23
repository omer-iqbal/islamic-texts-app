"""l2test: research only (scratchpad). Passages (whole sentences) from every text; every word in them read by
the app's lookup today (A: its first reading; for the hadith, the stored analysis) and by l2 (C), written for
judging: at most 3 files of at most 30,000 characters, each passage at most 600 characters of source text
(the excerpt rule). A key file (JSON lines, for scoring) is written beside them. Prints counts only.
Round 2: the reading is r2analyse's (small-word table, names from the narrator tags and the words around them,
the word before); a hadith word's stored analysis is a candidate. The key also records which rule decided a word.
Usage: .venv\\Scripts\\python.exe -I l2test.py STATS.pkl NAMES.pkl OUTDIR [SEED]
"""
import json
import pickle
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_lookup as ev  # noqa: E402
import word_forms as wf  # noqa: E402
import pilot as pl  # noqa: E402
import l2core as L  # noqa: E402
import r2rules as R2  # noqa: E402
import r2analyse as RA  # noqa: E402

TAFSIRS = ("tabari-hajr-1422", "razi-ihya-1420", "ibnkathir-tayba-1420", "kashshaf-kitabarabi-1407",
           "baghawi-tayba-1417", "qurtubi-misriyya-1384", "bahr-fikr-1420")     # the last three: new in round 2
PLAN = [("fath", 12), ("other", 12), ("tafsir", 14), ("lisan", 12), ("hadith", 4)]
B = wf.bare
INTRO = {B(x) for x in ["\u0627\u0628\u0646", "\u0628\u0646", "\u0628\u0646\u062A", "\u0627\u0628\u0646\u0629",
                        "\u0623\u0628\u0648", "\u0623\u0628\u064A", "\u0623\u0628\u0627"]}
UMM = B("\u0623\u0645")
BEN = {B("\u0627\u0628\u0646"), B("\u0628\u0646")}
CITE = {B(x) for x in ["\u0639\u0646", "\u062D\u062F\u062B\u0646\u0627", "\u0623\u062E\u0628\u0631\u0646\u0627",
                       "\u062D\u062F\u062B\u0646\u064A", "\u0623\u062E\u0628\u0631\u0646\u064A",
                       "\u0633\u0645\u0639\u062A", "\u062B\u0646\u0627", "\u0623\u0646\u0628\u0623\u0646\u0627",
                       "\u0631\u0648\u0627\u0647", "\u0623\u062E\u0631\u062C\u0647"]}
ALLAH = {B(x) for x in ["\u0627\u0644\u0644\u0647", "\u0644\u0644\u0647", "\u0627\u0644\u0644\u0647\u0645",
                        "\u0628\u0627\u0644\u0644\u0647", "\u062A\u0627\u0644\u0644\u0647",
                        "\u0627\u0644\u0631\u062D\u0645\u0646"]}
MAX_FILE, MAX_FILES = 30000, 3


class Names:
    def __init__(self, st):
        self.total, self.ctx, self.isnad, self.nisba = st["total"], st["namectx"], st["isnad"], st["nisba"]

    def ratio(self, b):
        t = self.total.get(b, 0)
        return self.ctx.get(b, 0) / t if t >= 3 else 0.0

    def known(self, b):
        return self.ratio(b) >= 0.5 or b in self.isnad or self.nisba.get(b, 0) >= 0.5

    def strong(self, b):
        r = self.ratio(b)
        return (r >= 0.75 and self.total.get(b, 0) >= 5) or (b in self.isnad and r >= 0.3)

    def decide(self, b, pb, nb, prev_name, merged, top):
        if b in ALLAH or L.strip_wa(b) in ALLAH or len(b) < 3:
            return False
        k = self.known(b)
        if (pb in INTRO and k) or (pb == UMM and self.strong(b)) or (pb in CITE and k) or (nb in BEN and k):
            return True
        nis = len(b) >= 5 and b.startswith("\u0627\u0644") and b.endswith("\u064A")
        if nis and (prev_name or not merged or self.nisba.get(b, 0) >= 0.5):
            return True
        return bool(self.strong(b) and top is not None and top[1]["pn"])


def analyse(tokens, T, reg, lex, prior, names):
    ctx = [None] * len(tokens)
    try:
        res = T.dis.analyze_text(" ".join(L.shadda_first(w) for w in tokens))
        if len(res) == len(tokens):
            for i, r in enumerate(res):
                if getattr(r, "analyzed", False) and r.lemma:
                    ctx[i] = reg.get(r.lemma, r.root or "", L.fa_class(r)[0])
    except Exception:  # noqa: BLE001
        pass
    out, prev_name = [], False
    for i, w in enumerate(tokens):
        b = B(w)
        if len(b) < 2:
            out.append(None)
            continue
        m = reg.merge(T.raw(w))
        ranked = sorted(m.items(), key=lambda kv: -L.score(kv[0], kv[1], ctx[i], prior, reg, lex))
        top = ranked[0] if ranked else None
        pb = L.strip_wa(B(tokens[i - 1])) if i else ""
        nb = B(tokens[i + 1]) if i + 1 < len(tokens) else ""
        nm = names.decide(L.strip_wa(b), pb, nb, prev_name, m, top)
        prev_name = nm
        out.append({"name": nm, "top": top[0] if top else None,
                    "cands": [(k, round(L.score(k, v, ctx[i], prior, reg, lex), 2)) for k, v in ranked[:4]]})
    return out


def show_c(r, reg):
    if r["name"]:
        return "NAME"
    if r["top"] is None:
        return "none"
    e = reg.entries[r["top"]]
    return e.get("shown", e["lemma"]) + (f" [{e['root']}]" if e["root"] else "") + f" {e['pc']}"


def a_reading(aid, ana):
    if aid is None:
        return None
    src, pos, lem, root, rbw = ev.stem(ana, aid)
    pc, pn = L.qac_class(pos)
    return {"lemma": lem, "root": root or "", "pc": pc, "pn": pn}


def show_a(a):
    if a is None:
        return "none"
    return a["lemma"] + (f" [{a['root']}]" if a["root"] else "") + (" PN" if a["pn"] else f" {a['pc']}")


def same(a, r, reg, lex):
    if a is None or r["top"] is None:
        return a is None and r["top"] is None and not r["name"]
    if r["name"]:
        return a["pn"]
    e = reg.entries[r["top"]]
    ar = lex.fix(L.letters(a["root"])) if a["root"] else ""
    return pl.lemma_key(a["lemma"]) == e["lemma"] and L.root_compat(ar, e["root"]) and not a["pn"]


def span(t, rng):
    ends = [0] + [m.end() for m in re.finditer("[.!?\u061F:\n]\\s*", t)]
    starts = [s for s in ends if len(t) - s >= 230]
    if not starts:
        return None
    s = rng.choice(starts)
    cut = None
    m = re.search("[.!?\u061F\n]", t[s + 220: s + 420])
    if m:
        cut = s + 220 + m.end()
    else:
        sp = t.rfind(" ", s + 200, s + 380)
        cut = sp if sp > 0 else s + 380
    return t[s:cut].strip()


def main():
    st = pickle.load(open(sys.argv[1], "rb"))
    narr = pickle.load(open(sys.argv[2], "rb"))
    out_dir = Path(sys.argv[3])
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 20261223
    rng = random.Random(seed)
    lex = L.Lexicon()
    reg = L.Registry(lex)
    reg.entries = st["entries"]
    reg.groups = defaultdict(list, st["groups"])
    prior = Counter(st["prior"]) + Counter(st["hprior"])
    names = R2.Names(narr, st)
    T = L.Tools()
    forms, ana = T.forms, T.ana
    c = sqlite3.connect(f"{ev.ASSETS}/commentary.sqlite")
    t = sqlite3.connect(f"{ev.ASSETS}/tafsir.sqlite")
    lane = sqlite3.connect(f"{ev.ASSETS}/lane.sqlite")
    h = sqlite3.connect(f"{ev.ASSETS}/hadith.sqlite")
    others = [e for (e,) in c.execute("SELECT DISTINCT edition_id FROM hadith_commentary WHERE edition_id NOT LIKE 'fath%'")]
    pools = {
        "fath": [("fath", list(c.execute("SELECT key, text FROM hadith_commentary WHERE edition_id LIKE 'fath%'")))],
        "other": [(e, list(c.execute("SELECT key, text FROM hadith_commentary WHERE edition_id = ?", (e,))))
                  for e in sorted(others)],
        "tafsir": [(e, list(t.execute("SELECT place, text FROM tafsir_passage WHERE edition_id = ?", (e,))))
                   for e in TAFSIRS],
        "lisan": [("lisan", list(lane.execute("SELECT place, text FROM lisan_record")))],
    }
    passages = defaultdict(list)
    for group, n in PLAN:
        if group == "hadith":
            rows = list(h.execute("SELECT hadith_key, words FROM hadith_text"))
            while len(passages[group]) < n:
                key, words = rng.choice(rows)
                lines = [x.split("\t") for x in words.split("\n")]
                if len(lines) < 30:
                    continue
                s = rng.randrange(0, len(lines) - 25)
                sel, size = [], 0
                for f in lines[s:]:
                    size += len(f[0]) + 1
                    if size > 380:
                        break
                    sel.append(f)
                text = " ".join((f[1] if len(f) > 1 else "") + f[0] + (f[2] if len(f) > 2 else "") for f in sel)
                toks = [(f[0], int(f[4]) if len(f) > 4 and f[4] else None) for f in sel if ev.TOK.fullmatch(f[0])]
                passages[group].append({"key": key, "text": text, "toks": toks})
            continue
        k = 0
        while len(passages[group]) < n:
            ed, recs = pools[group][k % len(pools[group])]
            key, raw = rng.choices(recs, weights=[len(x[1]) for x in recs])[0]
            p = span(ev.TAG.sub("", raw), rng)
            if not p or len(ev.TOK.findall(p)) < 25 or len(p) > 600:
                continue
            k += 1
            passages[group].append({"key": f"{ed}|{key}" if group != "fath" else key, "text": p,
                                    "toks": [(w, None) for w in ev.TOK.findall(p)]})
    order = []
    for i in range(max(n for _, n in PLAN)):
        for group, n in PLAN:
            if i < n:
                order.append((group, passages[group][i]))
    files, cur, keys, pid = [[]], 0, [], 0
    links = []      # per word: C's registry id and A's analysis id (written with --links, for the second link)
    stats = Counter()
    for group, p in order:
        pid += 1
        tokens = [w for w, _ in p["toks"]]
        stored = [aid for _, aid in p["toks"]] if group == "hadith" else None
        er = ""
        if group == "lisan" and re.fullmatch(r"[A-Za-z$*<>'&}|{`~]+", p["key"].split("|", 1)[1]):
            er = RA.entry_root_of(p["key"].split("|", 1)[1])
        res = RA.analyse(tokens, T, reg, lex, prior, names, stored, entry_root=er)
        lines, n = [f"== P{pid:02d} {group} {p['key']}", p["text"]], 0
        for (w, aid), r in zip(p["toks"], res):
            if r is None:
                continue
            n += 1
            if group == "hadith":
                a = RA.a_reading(aid, ana)
                a_aid = aid
            else:
                kind, al = ev.look_up(forms, w)
                a = RA.a_reading(al[0][0], ana) if al else None
                a_aid = al[0][0] if al else None
            links.append({"pid": f"P{pid:02d}", "n": n, "top": r["top"], "a_aid": a_aid, "name": r["name"],
                          "fb": r.get("fb", False)})
            sm = RA.same(a, r, reg, lex)
            lines.append(f"{n} {w}: C {RA.show_c(r, reg)}" + ("" if sm else f" | A {RA.show_a(a)}"))
            keys.append({"pid": f"P{pid:02d}", "n": n, "group": group, "tok": w, "same": sm,
                         "C": RA.show_c(r, reg), "A": RA.show_a(a),
                         "C_pc": reg.entries[r["top"]]["pc"] if r["top"] is not None else "",
                         "cue": r["cue"], "func": r["func"],
                         "cands": [(RA.show_c({"name": False, "top": k2}, reg), s2) for k2, s2 in r["cands"]]})
            stats[group, "tokens"] += 1
            stats[group, "differ"] += not sm
        block = "\n".join(lines) + "\n\n"
        if len(block) + sum(len(x) for x in files[cur]) > MAX_FILE or len(files[cur]) >= 100:
            if cur + 1 >= MAX_FILES:
                print("stopped: file limit reached at passage", pid)
                keys = [x for x in keys if x["pid"] != f"P{pid:02d}"]
                break
            files.append([])
            cur += 1
        files[cur].append(block)
    for i, blocks in enumerate(files):
        (out_dir / f"l2judge{i + 1}.txt").write_text("".join(blocks), encoding="utf-8")
        print("file", i + 1, "passages", len(blocks), "chars", sum(len(x) for x in blocks))
    with open(out_dir / "l2key.jsonl", "w", encoding="utf-8") as f:
        for x in keys:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    if "--links" in sys.argv:
        # after the run (the key above is unchanged): which hadith analyses give each word's reading
        tops = {x["top"] for x in links if x["top"] is not None}
        by_top = defaultdict(list)
        for aid_, (src, segs) in ana.items():
            for f in segs:
                if f[0] == "STEM" and len(f) > 3 and f[3]:
                    pc, _ = L.qac_class(f[1])
                    rid = reg.get(f[3], f[5] if len(f) > 5 else "", pc)
                    if rid in tops:
                        by_top[rid].append(aid_)
                    break
        with open(out_dir / "l2links.jsonl", "w", encoding="utf-8") as f:
            for x in links:
                e = reg.entries[x["top"]] if x["top"] is not None else None
                f.write(json.dumps({**x, "lemma": e["lemma"] if e else "", "root": e["root"] if e else "",
                                    "pc": e["pc"] if e else "", "aids": by_top.get(x["top"], [])},
                                   ensure_ascii=False) + "\n")
        print("links written:", len(links), "with analyses:", sum(1 for x in links if by_top.get(x["top"])))
    for group, _ in PLAN:
        print(group, "tokens", stats[group, "tokens"], "A differs from C", stats[group, "differ"])


if __name__ == "__main__":
    main()
