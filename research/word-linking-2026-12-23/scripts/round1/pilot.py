"""The pilot: the same 75 sampled words as eval_lookup.py (same seed), each with every candidate reading
the local analysers give (the hadith word index, farahidi, CAMeL, Qalsadi), for a model to choose from.

Writes:
  A  (for the models): context with the word marked, and the numbered candidates;
  B  (for the judge): the numbered candidates alone, no source text.

Usage: .venv\\Scripts\\python.exe -I pilot.py A.txt B.txt
"""
import random
import re
import sys
import unicodedata

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import eval_lookup as ev  # noqa: E402
import word_forms as wf  # noqa: E402
import analyser_vote as av  # noqa: E402

HAMZAS = "\u0621\u0623\u0625\u0624\u0626\u0622"
POS_AR = {"\u0627\u0633\u0645": "N", "\u0641\u0639\u0644": "V", "\u062d\u0631\u0641": "P"}


def root_letters(r):
    r = unicodedata.normalize("NFC", r or "")
    r = re.sub("[\u064B-\u0652\u0670\u0640 .]", "", r)
    return "".join("\u0621" if c in HAMZAS else "\u064A" if c == "\u0649" else c for c in r)


def lemma_key(lem):
    """The lemma with its vowels (they tell sihr from sahar), without tanween or a last short vowel."""
    w = wf.normalized(re.sub(r"_\d+$", "", lem or "")).replace("\u0670", "\u0627")
    w = re.sub("[\u064B-\u064D]", "", w)
    return re.sub("[\u064E-\u0650\u0652]$", "", w)


def main():
    a_path, b_path = sys.argv[1], sys.argv[2]
    forms, ana = ev.load()
    import farahidi
    an = farahidi.Analyzer()
    voter = av.Voter()
    rng = random.Random(20261222)
    out_a, out_b = [], []
    for name, recs in ev.texts():
        toks, freq, cleaned = [], {}, []
        for ri, (key, text) in enumerate(recs):
            t = ev.TAG.sub("", text)
            cleaned.append(t)
            for m in ev.TOK.finditer(t):
                b = wf.bare(m.group())
                freq[b] = freq.get(b, 0) + 1
                toks.append((ri, m.start(), m.end()))
        common = {b for b, _ in sorted(freq.items(), key=lambda x: -x[1])[:150]}
        picked = 0
        while picked < 25:
            ri, s, e = toks[rng.randrange(len(toks))]
            t = cleaned[ri]
            w = t[s:e]
            if wf.bare(w) in common or len(wf.bare(w)) < 3:
                continue
            picked += 1
            a0, a1 = max(0, s - 110), min(len(t), e + 110)
            left = t[a0:s].split("\n")[-1]
            right = t[e:a1].split("\n")[0]
            left = left[left.find(" ") + 1:] if a0 > 0 and " " in left else left
            right = right[: right.rfind(" ")] if a1 < len(t) and " " in right else right
            cands = []  # (lemma, root, pos)
            kind, al = ev.look_up(forms, w)
            for aid, _ in al:
                src, pos, lem, root, rbw = ev.stem(ana, aid)
                cands.append((lem, root, pos))
            try:
                for c in an.analyze(w):
                    cands.append((c.lemma, c.root or "", POS_AR.get(c.pos, c.pos or "")))
            except Exception:  # noqa: BLE001
                pass
            for a in voter._camel.analyze(w):
                if a.get("diac") and av.compatible(w, a["diac"]):
                    r = (a.get("root") or "").replace(".", "")
                    p = a.get("pos") or ""
                    p = "V" if p == "verb" else "PN" if p == "noun_prop" else "N" if p.startswith("noun") or p == "adj" else "P"
                    cands.append((re.sub(r"_\d+$", "", a.get("lex") or ""), r, p))
            try:
                for q in voter._qalsadi.check_word(w) or []:
                    d = vars(q)
                    if d.get("type") == "unknown" or not d.get("vocalized") or not av.compatible(w, d["vocalized"]):
                        continue
                    p = "V" if d.get("type") == "Verb" else "P" if d.get("type") in ("STOPWORD", "Stopword") else "N"
                    cands.append((d.get("lemma") or d.get("original") or "", d.get("root") or "", p))
            except Exception:  # noqa: BLE001
                pass
            merged = []  # [lemma, root, pos]
            for lem, root, pos in cands:
                if not lem:
                    continue
                lk, rk = lemma_key(lem), root_letters(root)
                hit = None
                for m in merged:
                    if lemma_key(m[0]) == lk and (root_letters(m[1]) == rk or "#" in rk or "#" in root_letters(m[1])
                                                  or not rk or not root_letters(m[1])):
                        hit = m
                        break
                if hit:
                    if "#" in root_letters(hit[1]) or not hit[1]:
                        hit[1] = root
                    continue
                merged.append([lem, root, pos])
            merged.sort(key=lambda m: (root_letters(m[1]), lemma_key(m[0])))
            lines = [f"{i}. {m[0]} ({root_letters(m[1]).replace('#', '?') or '-'}) {m[2]}" for i, m in enumerate(merged, 1)]
            tag = f"{name}-{picked}"
            out_a.append(f"### {tag}\n{left}\u27e6{w}\u27e7{right}\n" + ("\n".join(lines) or "(no candidates)"))
            out_b.append(f"### {tag}\n" + ("\n".join(lines) or "(no candidates)"))
    for path, items in ((a_path, out_a), (b_path, out_b)):
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n\n".join(items) + "\n")
        print(path[-10:], len(items), "items,", sum(len(x) for x in items), "chars")


if __name__ == "__main__":
    main()
