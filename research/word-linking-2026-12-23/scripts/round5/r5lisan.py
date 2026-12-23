"""r5lisan: research only. Lisan word places (d05) with fixes 4 and 5 as switches, counted against d05 1.0 on every
(root, lemma) d05 places, and on the sample's right words. Nothing is written to data/text.

Switches (cumulative in the order given on the command line, or one at a time with --each):
    across   a reliable place in any of the root's records before an unreliable one in an earlier record
    dagger   the dagger alif read as an alif first; dropped only when that finds nothing
    phrase   a heading of the word with a following word with the article (a phrase heading) is "phrase", tried
             after a plain heading
    nounverb a noun is not placed at its verb (a clause-opening form followed by the ya- imperfect); an adverb
             (QAC LOC, T) never with the article
    name     a heading whose meaning opens with "ism" or "mawdi'" (a name, a place) is "name", tried after the rest
    vn       a noun given as the verbal noun of its verb (verb, ya- imperfect, then the noun with tanwin, in one
             clause) is "vn": tried after a plain heading, before a phrase heading
    name2    as name, but only a meaning that names: "ism" followed by a stop or a kind of thing named (a man,
             a poet, a place, a horse...), "mawdi'" followed by a stop, "bi-" or "fi", "asmaa'", "ismaan", "laqab".
             ism meaning "a noun" or "a term", mawdi' meaning "the place of" are definitions, not names
    rootlabel the record's first word before its colon is the root's label, even when the edition vowels it
    verbcase a noun is not placed at a form whose last letter has a fatha (a perfect verb),
             unless the lemma itself ends in a vowel (kayfa)
    verbcase2 as verbcase, but never for an adverb or interrogative (QAC LOC, T, INTG), a noun built on a fatha
             or always accusative ('inda, kayfa, subhana...), or a form followed by a genitive with the article
--final computes only the full set of switches (with the d05 1.0 baseline), not each step.
Usage: r5lisan.py CONTENT.sqlite OUTDIR SWITCH... [--rows ROWS.jsonl FIX1ROWS.jsonl]"""
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
import d05_lisan_words as d05  # noqa: E402
from word_forms import bare  # noqa: E402

DAGGER, ALIF = "\u0670", "\u0627"
ARTICLE = "\u0627\u0644"
NAME_WORDS = {bare(w) for w in ("\u0627\u0633\u0645", "\u0645\u0648\u0636\u0639")}   # ism, mawdi'
FATHATAN = "\u064B"
FATHA, TA_MARBUTA, KASRA = "\u064E", "\u0629", "\u0650"
# verbcase2: nouns built on a fatha, or always in the accusative (adverbs, kayfa, subhaana)
FATHA_BUILT = {bare(w) for w in (
    "\u0639\u0646\u062F", "\u0643\u064A\u0641", "\u0623\u064A\u0646", "\u062A\u062D\u062A", "\u0641\u0648\u0642",
    "\u0628\u064A\u0646", "\u062D\u064A\u0646", "\u062B\u0645", "\u0623\u064A\u0627\u0646", "\u0633\u0628\u062D\u0627\u0646",
    "\u0645\u0639", "\u0623\u0645\u0627\u0645", "\u062E\u0644\u0641", "\u0648\u0631\u0627\u0621", "\u062F\u0648\u0646",
    "\u0648\u0633\u0637", "\u0642\u0628\u0644", "\u0628\u0639\u062F")}
# 'inda, kayfa, ayna, tahta, fawqa, bayna, hina, thumma, ayyana, subhana, ma'a, amama, khalfa, wara'a, duna, wasta,
# qabla, ba'da
ORDER_OLD = ("head", "verb", "clause", "first")
# name2: asmaa', ismaan, laqab always name; ism and mawdi' only as below
NAME2_ALWAYS = {bare(w) for w in ("\u0623\u0633\u0645\u0627\u0621", "\u0627\u0633\u0645\u0627\u0646", "\u0644\u0642\u0628")}
ISM, MAWDI, MAWADI = (bare(w) for w in ("\u0627\u0633\u0645", "\u0645\u0648\u0636\u0639", "\u0645\u0648\u0627\u0636\u0639"))
NAME2_NEXT = {bare(w) for w in (
    "\u0631\u062C\u0644", "\u0627\u0645\u0631\u0623\u0629", "\u0634\u0627\u0639\u0631", "\u0641\u0631\u0633",
    "\u062C\u0628\u0644", "\u0648\u0627\u062F", "\u0648\u0627\u062F\u064A", "\u0645\u0627\u0621", "\u0628\u0644\u062F",
    "\u0628\u0644\u062F\u0629", "\u0642\u0628\u064A\u0644\u0629", "\u0645\u0648\u0636\u0639", "\u0631\u0645\u0644\u0629",
    "\u0623\u0631\u0636", "\u0628\u0626\u0631", "\u0646\u0627\u0642\u0629", "\u0643\u0644\u0628", "\u0630\u0626\u0628",
    "\u0635\u0646\u0645", "\u0642\u0631\u064A\u0629", "\u0645\u062F\u064A\u0646\u0629", "\u0646\u0647\u0631",
    "\u0623\u0628\u064A", "\u0623\u0628\u0648", "\u0639\u0644\u0645", "\u062C\u0627\u0631\u064A\u0629",
    "\u062D\u064A", "\u0628\u0637\u0646")}   # rajul, imra'a, sha'ir, faras, jabal, wad(i), maa', balad(a), qabila,
# mawdi', ramla, ard, bi'r, naqa, kalb, dhi'b, sanam, qarya, madina, nahr, abi, abu, 'alam, jariya, hayy, batn
STOPS = set(".\u060C\u061B,;:\n")


def is_name(text, colon):
    """name2: the meaning after this colon names a person, place or the like."""
    after = d05.TOKEN.search(text, colon + 1)
    if not after or text[colon + 1:after.start()].strip() != "":
        return False
    w = bare(after[0])
    if w in NAME2_ALWAYS:
        return True
    if w not in (ISM, MAWDI, MAWADI):
        return False
    rest = text[after.end():after.end() + 3].lstrip(" ")
    if not rest or rest[0] in STOPS:
        return True
    nxt = d05.TOKEN.search(text, after.end())
    if not nxt or text[after.end():nxt.start()].strip() != "":
        return False
    n = bare(nxt[0])
    if w == ISM:
        return n in NAME2_NEXT
    return n.startswith("\u0628") or n == d05.FI


def _vowels_agree(word, lemma, variant):
    """d05.vowels_agree with one reading of the dagger alif: 'alif' (as an alif) or 'drop'."""
    v = lemma.replace(DAGGER, ALIF) if variant == "alif" else lemma.replace(DAGGER, "")
    a, b = d05._letters(word), d05._letters(v)
    if [bare(x) for x, _ in a] != [bare(x) for x, _ in b]:
        return False
    for i, ((_, ma), (_, mb)) in enumerate(zip(a, b)):
        if i == len(a) - 1:
            break
        va, vb = [c for c in ma if c in d05.SHORT], [c for c in mb if c in d05.SHORT]
        if va and vb and va != vb:
            return False
        if va and vb and (d05.SHADDA in ma) != (d05.SHADDA in mb):
            return False
    return True


def place_of(text, lemma, pos="", root_ar="", opts=frozenset(), variant=None):
    """d05.place_of with the switches; variant: None (both readings of the dagger alif, as d05), 'alif' or 'drop'.
    Returns {rule: (offset, word)} for every rule found (the first of each), not one place."""
    lemma = d05.usual_spelling(lemma)
    if variant is None:
        target = {bare(lemma), bare(lemma.replace(DAGGER, ALIF))}
    elif variant == "alif":
        target = {bare(lemma.replace(DAGGER, ALIF))}
    else:
        target = {bare(lemma.replace(DAGGER, ""))}
    agree = (lambda p: d05.vowels_agree(p, lemma)) if variant is None else (lambda p: _vowels_agree(p, lemma, variant))
    toks = list(d05.TOKEN.finditer(text))
    quotes = d05.quotations(text)
    saying = bool(target & d05.SAYING)
    verb = pos == "V"
    lemma_letters = d05._letters(lemma)
    lemma_vowelled_end = bool(lemma_letters) and any(c in d05.SHORT for c in lemma_letters[-1][1])
    found = {}
    for i, m in enumerate(toks):
        w = m[0]
        if i == 0 and d05._after(text, m.end()) == ":" and ("rootlabel" in opts or not any(d05._mark(c) for c in w)):
            continue
        if any(a <= m.start() < b for a, b in quotes):
            continue
        forms = [p for p in d05.peel(w) if bare(p) in target]
        if verb:
            forms = [p for p in forms if not bare(p).startswith(ARTICLE)] or [
                p[:-len(x)] for p in d05.peel(w) for x in ("\u0647", "\u0647\u0627", "\u0647\u0645")
                if bare(p).endswith(bare(x)) and bare(p)[:-len(bare(x))] in target]
            if any(c in w for c in d05.TANWIN) or any(
                    bare(p).startswith(ARTICLE) and bare(p)[2:] in target for p in d05.peel(w)):
                continue
        elif "nounverb" in opts and pos in ("LOC", "T"):
            if any(bare(p).startswith(ARTICLE) and bare(p)[2:] in target for p in d05.peel(w)):
                continue
        forms = [p for p in forms if agree(p)]
        if "verbcase" in opts and not verb and not lemma_vowelled_end:
            forms = [p for p in forms if not _perfect_like(p)]
        if "verbcase2" in opts and not verb and not lemma_vowelled_end and pos not in ("LOC", "T", "INTG") \
                and not ({bare(lemma), bare(lemma.replace(DAGGER, ALIF))} & FATHA_BUILT) \
                and not _genitive_next(text, toks, i):
            forms = [p for p in forms if not _perfect_like(p)]
        if not forms:
            continue
        prev = bare(toks[i - 1][0]) if i else ""
        colon_next = d05._after(text, m.end()) == ":"
        colon_two = i + 1 < len(toks) and d05._after(text, toks[i + 1].end()) == ":"
        if prev == d05.FI or (saying and (colon_next or colon_two)) or (
                not saying and any(bare(p) in d05.SAYING for p in d05.peel(w))):
            continue
        k = i
        while k > 0 and k > i - 3 and bare(toks[k][0]).startswith("\u0648") \
                and text[toks[k - 1].end():toks[k].start()].strip() == "":
            k -= 1
        if k > 0 and bare(toks[k - 1][0]) in d05.OPENERS and text[toks[k - 1].end():toks[k].start()].strip() == "":
            k -= 1
        clause = d05._before(text, toks[k].start()) in d05.CLAUSE_END
        imperfect_next = bool(root_ar) and any(d05._imperfect(t[0], root_ar) for t in toks[i + 1:i + 5])
        if "nounverb" in opts and not verb and clause and imperfect_next and not any(c in w for c in d05.TANWIN) \
                and not any(bare(p).startswith(ARTICLE) for p in d05.peel(w)):
            continue                       # the noun's verb, not the noun
        j, colon, phrase = i, colon_next, False
        while not colon and j + 1 < len(toks) and j < i + 3 and bare(toks[j + 1][0]).startswith("\u0648") \
                and text[toks[j].end():toks[j + 1].start()].strip() == "":
            j += 1
            colon = d05._after(text, toks[j].end()) == ":"
        if not colon and not verb and i + 1 < len(toks) and bare(toks[i + 1][0]).startswith(ARTICLE) \
                and text[m.end():toks[i + 1].start()].strip() == "":
            colon = d05._after(text, toks[i + 1].end()) == ":"
            phrase = colon
        evidence = max(d05._evidence(p, lemma.replace(DAGGER, "") if variant == "drop" else lemma) for p in forms)
        rule = None
        if clause and colon:
            rule = "phrase" if phrase and "phrase" in opts else "head"
            if rule == "head" and "name" in opts and pos != "PN":
                c = text.find(":", m.end())
                after = d05.TOKEN.search(text, c + 1) if c >= 0 else None
                if after and bare(after[0]) in NAME_WORDS and text[c + 1:after.start()].strip() == "":
                    rule = "name"
            if rule == "head" and "name2" in opts and pos != "PN":
                c = text.find(":", m.end())
                if c >= 0 and is_name(text, c):
                    rule = "name"
        elif verb and clause and imperfect_next:
            rule = "verb"
        elif "vn" in opts and not verb and (FATHATAN in w or bare(w).endswith(ALIF)) and root_ar and \
                not any(bare(p).startswith(ARTICLE) for p in d05.peel(w)) and \
                any(d05._imperfect(t[0], root_ar) for t in toks[max(0, i - 3):i]):
            rule = "vn"
        elif clause and evidence:
            rule = "clause"
        elif evidence:
            rule = "first"
        if rule is None:
            continue
        found.setdefault(rule, (m.start(), w))
        if rule == ("verb" if verb else "head"):
            break
    return found


def order(verb, opts):
    out = ["verb", "head"] if verb else ["head", "verb"]
    if "vn" in opts and not verb:
        out.append("vn")
    if "phrase" in opts:
        out.append("phrase")
    out += ["clause", "first"]
    if "name" in opts or "name2" in opts:
        out.append("name")
    return out


def _genitive_next(text, toks, i):
    """verbcase2: the next word, with the article, ends in a kasra (a construct: subhaana llaahi)."""
    if i + 1 >= len(toks) or text[toks[i].end():toks[i + 1].start()].strip() != "":
        return False
    nxt = toks[i + 1][0]
    if not bare(nxt).startswith(ARTICLE):
        return False
    letters = d05._letters(nxt)
    return bool(letters) and KASRA in letters[-1][1]


def _perfect_like(form):
    """verbcase: the form's last letter has a fatha and no tanwin, and is not a ta marbuta (a perfect verb)."""
    if bare(form).startswith(ARTICLE):
        return False
    letters = d05._letters(form)
    if not letters:
        return False
    last, marks = letters[-1]
    return last != TA_MARBUTA and FATHA in marks and not any(c in d05.TANWIN for c in marks)


def reliable(opts):
    return {"head", "verb"} | ({"vn"} if "vn" in opts else set()) | ({"phrase"} if "phrase" in opts else set())


def _one(records, lemma, pos, root_ar, opts, variant):
    """The first record's best place for one reading of the dagger alif (None: d05's both readings)."""
    rel = reliable(opts)
    best = None
    for place, text in records:
        found = place_of(text, lemma, pos, root_ar, opts, variant)
        for rule in order(pos == "V", opts):
            if rule in found:
                hit = (place, found[rule][0], found[rule][1], rule)
                if "across" not in opts or rule in rel:
                    return hit
                best = best or hit
                break
    return best


def choose(records, lemma, pos, root_ar, opts):
    """(place, offset, word, rule) as d05.run chooses, with the switches. dagger: the alif reading's reliable
    place, else the dropped reading's (as r5dagger.py, the second design)."""
    if "dagger" in opts and DAGGER in lemma:
        rel = reliable(opts)
        a = _one(records, lemma, pos, root_ar, opts, "alif")
        if a and a[3] in rel:
            return a
        d = _one(records, lemma, pos, root_ar, opts, "drop")
        if d and d[3] in rel:
            return d
        return a or d
    return _one(records, lemma, pos, root_ar, opts, None)


def main():
    con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
    out_dir = Path(sys.argv[2])
    args = sys.argv[3:]
    rows_args = []
    if "--rows" in args:
        i = args.index("--rows")
        rows_args = args[i + 1:i + 3]
        args = args[:i] + args[i + 3:]
    each = "--each" in args
    final_only = "--final" in args
    switches = [a for a in args if not a.startswith("--")]
    lem, pos, roots = d05.lemmas(con)
    entries = defaultdict(list)
    for r, place, text in con.execute(
            "SELECT l.root_bw, l.place, r.text FROM lisan_root_link l JOIN lisan_record r USING (place) "
            "ORDER BY l.root_bw, l.rank"):
        entries[r].append((place, text))
    old_rel = {"head", "verb"}
    steps = [frozenset([s]) for s in switches] if each else [frozenset(switches[:k + 1]) for k in
                                                               range(len(switches))]
    if final_only:
        steps = [frozenset(switches)]
    results = {}
    for opts in [frozenset()] + steps:
        st, wst, res = Counter(), Counter(), {}
        for (root, lemma), n in lem.items():
            if root not in entries:
                continue
            hit = choose(entries[root], lemma, pos.get((root, lemma), ""), roots.get(root, ""), opts)
            rule = hit[3] if hit else "not found"
            res[root, lemma] = hit
            st[rule] += 1
            wst[rule] += n
        results[opts] = res
        rel = reliable(opts) if opts else old_rel
        name = "+".join(s for s in switches if s in opts) or "d05 1.0"
        print(f"== {name}: reliable {sum(st[k] for k in rel):,} lemmas, {sum(wst[k] for k in rel):,} uses | "
              + " ".join(f"{k} {st[k]:,}/{wst[k]:,}" for k in sorted(st)), flush=True)
        if opts:
            base = results[frozenset()]
            ch = Counter()
            for k, hit in res.items():
                b = base[k]
                b_rel = b is not None and b[3] in old_rel
                n_rel = hit is not None and hit[3] in rel
                if b_rel and n_rel:
                    ch["reliable, same place" if b[:2] == hit[:2] else "reliable, moved"] += 1
                elif n_rel:
                    ch["gained"] += 1
                elif b_rel:
                    ch["lost"] += 1
            print("   vs d05 1.0:", dict(ch), flush=True)
            if each:
                with open(out_dir / f"r5lisan_changes_{name}.jsonl", "w", encoding="utf-8") as f:
                    for k, hit in res.items():
                        b0 = base[k]
                        if (b0 and b0[:4]) != (hit and hit[:4]):
                            f.write(json.dumps({"root": k[0], "lemma": k[1], "pos": pos.get(k, ""), "n": lem[k],
                                                "old": b0, "new": hit}, ensure_ascii=False) + "\n")
    final = results[steps[-1]] if steps else results[frozenset()]
    base = results[frozenset()]
    with open(out_dir / "r5lisan_changes.jsonl", "w", encoding="utf-8") as f:
        for (root, lemma), hit in final.items():
            b = base[root, lemma]
            if (b and b[:4]) != (hit and hit[:4]):
                f.write(json.dumps({"root": root, "lemma": lemma, "pos": pos.get((root, lemma), ""), "n": lem[root, lemma],
                                    "old": b, "new": hit}, ensure_ascii=False) + "\n")
    if rows_args:
        rows = [json.loads(x) for x in open(rows_args[0], encoding="utf-8")]
        rows = [r for r in rows if r.get("who") == "C" and "none" not in r]
        rows += [json.loads(x) for x in open(rows_args[1], encoding="utf-8")]
        opts = steps[-1] if steps else frozenset()
        st = Counter()
        sample = []
        import re
        for r in rows:
            root = re.sub("['><&}|]", "A", r["root"]) if not r["root"].isascii() else r["root"]
            if root not in entries:
                st["no entry"] += 1
                continue
            p = "V" if r["pos"] == "V" else "N"
            b = choose(entries[root], r["lemma"], p, roots.get(root, ""), frozenset())
            h = choose(entries[root], r["lemma"], p, roots.get(root, ""), opts)
            b_rel = b is not None and b[3] in old_rel
            n_rel = h is not None and h[3] in reliable(opts)
            st["words"] += 1
            st["old reliable"] += b_rel
            st["new reliable"] += n_rel
            if b_rel and n_rel and b[:2] != h[:2]:
                st["moved"] += 1
            elif n_rel and not b_rel:
                st["gained"] += 1
            elif b_rel and not n_rel:
                st["lost"] += 1
            if (b_rel or n_rel) and (b and b[:2]) != (h and h[:2]):
                sample.append({"key": r["key"], "group": r["group"], "tok": r["tok"], "lemma": r["lemma"],
                               "root": root, "pos": p, "old": b, "new": h})
        print("sample:", dict(st))
        with open(out_dir / "r5lisan_sample_changes.jsonl", "w", encoding="utf-8") as f:
            for x in sample:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
