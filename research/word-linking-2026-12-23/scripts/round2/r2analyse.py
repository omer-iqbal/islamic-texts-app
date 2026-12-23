"""r2analyse: round 2 (research only). The reading of every word of a passage, in four passes:
  1. candidates from the local tools (l2core: word index, farahidi, CAMeL, Qalsadi; the round-2 vowel and hamza
     checks), and for a hadith word its stored analysis as a strong candidate;
  2. small words from the fixed table (r2rules), the next or previous word deciding where the letters allow two;
  3. names (r2rules.Names), left to right, so a name can lean on the decision before it;
  4. the content words, scored with the small word before them (no verb after a preposition, ...) and, for a word
     ending in ta marbuta, a preference for a headword that ends in it too.
Nothing here prints Arabic.
"""
import sys
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_lookup as ev  # noqa: E402
import word_forms as wf  # noqa: E402
import pilot as pl  # noqa: E402
import l2core as L  # noqa: E402
import r2rules as R2  # noqa: E402

TA_MARBUTA = "\u0629"


def a_reading(aid, ana):
    if aid is None:
        return None
    src, pos, lem, root, rbw = ev.stem(ana, aid)
    pc, pn = L.qac_class(pos)
    return {"lemma": lem, "root": root or "", "pc": pc, "pn": pn}


def norm(x):
    return R2.bare_y(x).replace("\u0649", "\u064A")


def cover_len(tok_n, lem_n):
    """How many letters a reading leaves at the front of the word (its prefixes), or None if its headword is
    not the end of the word (with or without a final ta marbuta)."""
    if not lem_n:
        return None
    if tok_n.endswith(lem_n):
        return len(tok_n) - len(lem_n)
    if tok_n.endswith(lem_n + TA_MARBUTA):
        return len(tok_n) - len(lem_n) - 1
    return None


def analyse(tokens, T, reg, lex, prior, names, stored=None, entry_root=""):
    n = len(tokens)
    ctx = [None] * n
    try:
        res = T.dis.analyze_text(" ".join(L.shadda_first(w) for w in tokens))
        if len(res) == n:
            for i, r in enumerate(res):
                if getattr(r, "analyzed", False) and r.lemma:
                    ctx[i] = reg.get(r.lemma, r.root or "", L.fa_class(r)[0])
    except Exception:  # noqa: BLE001
        pass
    merged, top_class, top_key, top_score = [], [], [], []
    for i, w in enumerate(tokens):
        if len(wf.bare(w)) < 2:
            merged.append(None)
            top_class.append("")
            top_key.append(None)
            top_score.append(None)
            continue
        m = reg.merge(T.raw(w))
        if stored and stored[i] is not None:
            a = a_reading(stored[i], T.ana)
            if a and a["lemma"]:
                k = reg.get(a["lemma"], a["root"], a["pc"])
                if k is not None:
                    c = m.setdefault(k, {"ex": 0, "lt": 0, "st": 0, "src": set(), "pn": False, "joined": False})
                    c["stored"] = True
                    c["pn"] |= a["pn"]
        merged.append(m)
        if m:
            best = max(m.items(), key=lambda kv: L.score(kv[0], kv[1], ctx[i], prior, reg, lex))
            top_class.append(reg.entries[best[0]]["pc"])
            top_key.append(best[0])
            top_score.append(L.score(best[0], best[1], ctx[i], prior, reg, lex))
        else:
            top_class.append("")
            top_key.append(None)
            top_score.append(None)
    out, funcs, is_name = [], [None] * n, [False] * n
    name_ctx = [False] * n          # a name, or Allah in 'Abd Allah: what a nisba after it may follow
    for i, w in enumerate(tokens):
        m = merged[i]
        if m is None:
            out.append(None)
            continue
        nb = R2.bare_y(tokens[i + 1]) if i + 1 < n else ""
        nc = top_class[i + 1] if i + 1 < n else ""
        f = R2.decide_function(tokens, i, nc, nb, names.p(nb) if nb else 0.0, name_ctx[i - 1] if i else False)
        funcs[i] = f
        prev_func = funcs[i - 1] if i else None
        tn = norm(w)
        # a proper-noun reading counts only if it is not far behind the best reading (wa-yazidu fihi)
        has_pn = any(c["pn"] for c in m.values())
        pn_close = any(c["pn"] and L.score(k, c, ctx[i], prior, reg, lex) >= top_score[i] - PN_GAP
                       for k, c in m.items())
        plain = top_key[i] is not None and cover_len(tn, norm(reg.entries[top_key[i]]["lemma"])) is not None
        top_root = top_key[i] is None or bool(reg.entries[top_key[i]]["root"])
        nm, cue = names.decide(tokens, i, f, prev_func, name_ctx[i - 1] if i else False,
                               R2.bare_y(tokens[i - 1]) if i else "", has_pn, bool(m), top_class[i], plain,
                               pn_close, top_root)
        is_name[i] = nm
        name_ctx[i] = nm or (R2.bare_y(w) in R2.ALLAH and i > 0 and name_ctx[i - 1])
        fem = R2.bare_h(w).endswith(TA_MARBUTA)
        cover = {k: cover_len(tn, norm(reg.entries[k]["lemma"])) for k in m}
        least = min((x for x in cover.values() if x is not None), default=None)

        def sc(kv):
            e = reg.entries[kv[0]]
            extra = R2.context_bonus(prev_func, e["pc"])
            # a word ending in ta marbuta prefers a headword ending in it, unless that headword needs more
            # letters split off the front than another reading does (fa + 'illa against fi'la)
            if fem and e["lemma"].endswith(TA_MARBUTA) and cover[kv[0]] is not None and cover[kv[0]] == least:
                extra += L.W["fem"]
            return L.score(kv[0], kv[1], ctx[i], prior, reg, lex, extra=extra)

        ranked = sorted(m.items(), key=lambda kv: -sc(kv))
        fb = False
        if f is not None:
            top = reg.get(f["lemma"], f["root"], f["pc"])
        else:
            top = ranked[0][0] if ranked else None
            if not nm and entry_root:
                er = entry_fallback(w, entry_root, top, reg)
                if er is not None:
                    top, fb = er, True
        out.append({"name": nm, "cue": cue, "func": f["name"] if f else "", "top": top,
                    "flemma": f["lemma"] if f else "", "fb": fb,
                    "cands": [(k, round(sc((k, v)), 2)) for k, v in ranked[:4]]})
    return out


PN_GAP = 5.0
WEAK = set("\u0627\u0648\u064A\u0649\u0621\u0623\u0625\u0622\u0624\u0626#")


def stem_of(w):
    """A word's letters without wa/fa, bi/li/ka and the article."""
    b = R2.bare_h(w)
    if len(b) > 3 and b[0] in "\u0648\u0641":
        b = b[1:]
    if len(b) > 3 and b[0] in "\u0628\u0643":
        b = b[1:]
    if len(b) > 4 and b.startswith("\u0644\u0644"):
        b = b[2:]
    elif len(b) > 3 and b[0] == "\u0644":
        b = b[1:]
    if len(b) > 4 and b.startswith("\u0627\u0644"):
        b = b[2:]
    return b


def strong_in_order(stem, root):
    """The root's strong letters appear in the stem in order (weak root letters may be anything or missing)."""
    j = 0
    strong = [c for c in root if c not in WEAK]
    for c in stem:
        if j < len(strong) and c == strong[j]:
            j += 1
    return len(strong) >= 2 and j == len(strong)


def entry_root_of(key):
    """A dictionary entry's key (Buckwalter) as a root: its alif is a weak letter (Lisan's 'EdA' is E-d-w or E-d-y)."""
    return "".join("#" if c == "\u0627" else c for c in R2.ar(key) if "\u0621" <= c <= "\u064A")


def entry_fallback(w, root, top, reg):
    """In a dictionary entry: a word with no reading that is built on the entry's root letters belongs to the
    entry (khura' in kh-r-'); a four-letter root's letters in order beat a reading from another root (burshum)."""
    stem = stem_of(w)
    if stem.endswith("\u0627") and root[-1] not in WEAK and stem[:-1].endswith(root[-1]) \
            and len(stem) > len(root):
        stem = stem[:-1]          # the long a that ends a rhyming line (al-burshuma)
    if len(stem) > len(root) + 4 or not strong_in_order(stem, root):
        return None
    if top is not None:
        e = reg.entries[top]
        quad = len(root) == 4 and not any(c in WEAK for c in root)
        if not quad or L.root_same(e["root"], root) or not e["root"]:
            return None
    return reg.get(stem, root, "N")


def show_c(r, reg):
    if r["name"]:
        return "NAME"
    if r["top"] is None:
        return "none"
    e = reg.entries[r["top"]]
    if r.get("func") == "letter":      # a letter's name has its own entry (pc L), shown as a noun with no root
        return r["flemma"] + " N"
    if r.get("flemma"):      # a small word from the table: its own spelling, not the word list's (ay, not ayy)
        return r["flemma"] + (f" [{e['root']}]" if e["root"] else "") + f" {e['pc']}"
    return e.get("shown", e["lemma"]) + (f" [{e['root']}]" if e["root"] else "") + f" {e['pc']}"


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
    ar_ = lex.fix(L.letters(a["root"])) if a["root"] else ""
    return pl.lemma_key(a["lemma"]) == e["lemma"] and L.root_compat(ar_, e["root"]) and not a["pn"]
