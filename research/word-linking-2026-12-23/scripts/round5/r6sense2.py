"""r6sense2: research only. Fix 6, second try: pick the sense inside a long Lane paragraph by the hadith's English
translation AND its Arabic, for matn words of hadith that open a paragraph with several senses.

Each sense of the paragraph (cut at Lane's sense marks) has
    head      its Arabic before the first italics (the phrase Lane explains: dhahaba bihi, ata 'alayhi)
    gloss     the English of its first two italic spans (Lane's signification)
    arabic    all its Arabic words
A later sense is ruled out when its head asks for a construction the hadith does not have: a preposition that is not
among the three words after the word, or a content word (not a form of the root, not a placeholder such as kadha,
fulan, al-shay', al-amr) that is not within six words. The others are scored:
    + idf of each gloss stem found in the translation near the word's place (rare stems only, at most three)
    + 5 for each Arabic content word of the sense found within six words of the word (not among the corpus's most
      frequent words; at most two)
The first sense starts with a prior; a later sense is picked only when it beats the first by a margin.
Usage: r6sense2.py HADITH.sqlite LANE.sqlite OUTDIR N_HADITH SEED [N_EXCERPTS JUDGED.json]"""
import json
import math
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r2rules as R2  # noqa: E402
import r6sense as R6  # noqa: E402
from word_forms import bare  # noqa: E402

AR = re.compile("[\u0621-\u063A\u0641-\u0652\u0670\u0671]+")
PRON = {"", "\u0647", "\u0647\u0627", "\u0647\u0645", "\u0647\u0645\u0627", "\u0647\u0646", "\u0643", "\u0643\u0645",
        "\u0643\u0645\u0627", "\u0643\u0646", "\u064A", "\u0646\u0627", "\u0646\u064A"}
PLACEHOLDER = {bare(w) for w in ("\u0643\u0630\u0627", "\u0643\u0630\u0644\u0643", "\u0641\u0644\u0627\u0646",
                                 "\u0641\u0644\u0627\u0646\u0627", "\u0634\u064A\u0621", "\u0627\u0644\u0634\u064A\u0621",
                                 "\u0627\u0645\u0631", "\u0627\u0644\u0627\u0645\u0631", "\u0647\u0630\u0627",
                                 "\u0630\u0644\u0643", "\u0647\u0648", "\u0647\u064A", "\u0627\u0646\u0647",
                                 "\u0627\u064A")}   # kadha, kadhalika, fulan(an), shay', al-shay', amr, al-amr, hadha,
#                                                     dhalika, huwa, hiya, innahu, ay
PARTICLES = {bare(w) for w in ("\u0648", "\u0641", "\u0644\u0627", "\u0645\u0627", "\u0627\u0648", "\u0627\u0646",
                               "\u0642\u062F", "\u0644\u0645", "\u0644\u0646", "\u064A\u0627", "\u062B\u0645",
                               "\u0648\u0644\u0627", "\u0641\u0644\u0627")}
FATHA, KASRA = "\u064E", "\u0650"
WEAK = set("\u0627\u0648\u064A\u0621\u0623\u0625\u0622\u0624\u0626\u0649")
NEAR, AFTER = 6, 3
GENERIC = {R6.stem(w) for w in """made make makes making took take takes taking put puts putting came come comes coming
went go goes going gave give gives giving became become becomes did done doing brought bring brings found find finds
left let held hold holds got get gets set sets thing things time times way ways part parts kind state case""".split()}
PRIOR, MARGIN, T, ENGLISH_MIN_IDF = 4.0, 4.0, 6.0, 2.5


def letter_vowel(w, k):
    """The short vowel on the k-th letter of the vowelled word w ('' when none)."""
    n = -1
    for i, ch in enumerate(w):
        if not (0x064B <= ord(ch) <= 0x0652 or ch in "\u0670\u0640"):
            n += 1
            if n == k:
                j = i + 1
                while j < len(w) and (0x064B <= ord(w[j]) <= 0x0652):
                    if w[j] in (FATHA, KASRA, "\u064F", "\u0652"):
                        return w[j]
                    j += 1
                return ""
    return ""


def prep_of(w):
    """The preposition a vowelled word is or starts with: ala, an, min, ila, fi, bi, li; None."""
    b = bare(w)
    if b[:1] in "\u0648\u0641" and len(b) > 2 and bare(w[1:])[:2] in ("\u0639\u0644", "\u0639\u0646", "\u0645\u0646",
                                                                         "\u0641\u064A", "\u0627\u0644"):
        b = b[1:]
        w = w[1:] if not (0x064B <= ord(w[1]) <= 0x0652) else w[2:]
    if b.startswith("\u0639\u0644") and (b[2:] in ("\u0649", "\u064A") or (b[2:3] == "\u064A" and b[3:] in PRON)):
        return None if letter_vowel(w, 1) == KASRA else "ala"
    if b.startswith("\u0639\u0646") and b[2:] in PRON:
        return "an"
    if b.startswith("\u0645\u0646") and b[2:] in PRON:
        return None if letter_vowel(w, 0) == FATHA else "min"
    if b.startswith("\u0627\u0644") and b[2:3] in ("\u0649", "\u064A") and b[3:] in PRON:
        return "ila"
    if b.startswith("\u0641\u064A") and b[2:] in PRON:
        return "fi"
    if b[:1] == "\u0628" and len(b) > 1 and letter_vowel(w, 0) == KASRA:
        return "bi"
    if b[:1] == "\u0644" and len(b) > 1 and (b[1:] in PRON or letter_vowel(w, 0) == KASRA):
        return "li"
    return None


def core(w):
    b = bare(w)
    if len(b) > 3 and b[0] in "\u0648\u0641":
        b = b[1:]
    if len(b) > 3 and b[0] in "\u0628\u0644\u0643" and not b.startswith("\u0644\u0627"):
        b = b[1:]
    if len(b) > 4 and b.startswith("\u0627\u0644"):
        b = b[2:]
    return b


SUFFIXES = sorted(["\u0647\u0645\u0627", "\u0647\u0645", "\u0647\u0646", "\u0647\u0627", "\u0643\u0645",
                   "\u0643\u0645\u0627", "\u0646\u0627", "\u0647", "\u0643", "\u064A"], key=len, reverse=True)
STRICT = [False]


def _stemish(c):
    for x in SUFFIXES:
        if c.endswith(x) and len(c) - len(x) >= 3:
            return c[:-len(x)]
    return c


def same_word(a, b):
    if len(a) < 3 or len(b) < 3:
        return False
    if not STRICT[0]:
        return a[:3] == b[:3] and abs(len(a) - len(b)) <= 2
    a, b = _stemish(a), _stemish(b)
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 3 and len(long_) == len(short) + 1 and long_.startswith(short) and long_[-1] in \
        "\u0627\u064A\u0648\u0629\u0647"


def root_form(w, root):
    """Whether w carries the root's strong letters in order (a form of the headword)."""
    strong = [c for c in bare(root.replace(" ", "")) if c not in WEAK]
    it = iter(bare(w))
    return bool(strong) and all(c in it for c in strong)


def sense_parts(body):
    """Per sense: (head Arabic words, gloss stems, all Arabic words), cut as R6.sense_glosses cuts."""
    cuts = [0] + [m.start() for m in R6.SENSE_HTML.finditer(body)] + [len(body)]
    out = []
    for a, b in zip(cuts, cuts[1:]):
        part = body[a:b]
        if not R6.text_of(part).strip():
            continue
        first_i = part.find("<i>")
        head = AR.findall(R6.text_of(part[:first_i] if first_i >= 0 else part))[:6]
        gloss = set()
        for m in list(R6.ITALIC.finditer(part))[:2]:
            gloss |= {x for x, _ in R6.en_stems(R6.html.unescape(R6.TAG.sub(" ", m.group(1))))}
        out.append((head, gloss, AR.findall(R6.text_of(part))))
    return out


def main():
    h = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
    lane = sqlite3.connect(f"file:{sys.argv[2]}?mode=ro", uri=True)
    out_dir = Path(sys.argv[3])
    n_hadith, seed = int(sys.argv[4]), int(sys.argv[5])
    n_ex = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    judged = json.load(open(sys.argv[7], encoding="utf-8")) if len(sys.argv) > 7 else {}
    P = {"prior": PRIOR, "margin": MARGIN, "t": T, "minidf": ENGLISH_MIN_IDF, "win": 0.3, "verbs": 0, "fastop": 0,
         "after": AFTER, "aronly": 0}
    for a in sys.argv[8:]:
        k, v = a.split("=")
        P[k] = float(v)
    print("params", P)
    STRICT[0] = bool(P.get("strict", 0))
    link = {}
    for aid, sid in lane.execute("SELECT analysis_id, segment_id FROM hadith_analysis_link ORDER BY analysis_id, "
                                 "segment_no, rank"):
        link.setdefault(aid, sid)
    root_of = dict(lane.execute("SELECT s.id, e.root_ar FROM dict_segment s JOIN dict_entry e ON e.id = s.entry_id"))
    body = {i: (hw or "", b) for i, hw, b in lane.execute("SELECT id, headword_ar, body_html FROM dict_segment")}
    df, n_senses, par = Counter(), 0, {}
    for sid, (hw, b) in body.items():
        t = R6.text_of(b)
        if len(t) < 600:
            continue
        parts = sense_parts(b)
        if len(parts) < 2 or len(parts) != len(R6.senses(t)):
            continue
        par[sid] = parts
        for _, g, _ in parts:
            df.update(g)
            n_senses += 1
    idf = {k: math.log(n_senses / v) for k, v in df.items()}
    first_gloss = {}
    for sid, (hw, b) in body.items():
        m = R6.SENSE_HTML.search(b or "")
        part = (b or "")[:m.start()] if m else (b or "")
        g = set()
        for mm in list(R6.ITALIC.finditer(part))[:2]:
            g |= {x for x, _ in R6.en_stems(R6.html.unescape(R6.TAG.sub(" ", mm.group(1))))}
        first_gloss[sid] = g
    words = dict(h.execute("SELECT hadith_key, words FROM hadith_text"))
    freq = Counter()
    for w in words.values():
        for line in w.split("\n"):
            f = line.split("\t")
            if len(f) == 5 and f[3] == "m":
                freq[core(f[0])] += 1
    common = {k for k, _ in freq.most_common(300)}
    trans = defaultdict(list)
    for key, t in h.execute("SELECT hadith_key, text FROM hadith_translation_text ORDER BY hadith_key, seq"):
        trans[key].append(t)
    keys = sorted(trans)
    random.Random(seed).shuffle(keys)
    st, rows, by_seg, jt, seen_j = Counter(), [], Counter(), Counter(), set()
    for key in keys[:n_hadith]:
        if key not in words:
            continue
        toks = [x.split("\t") for x in words[key].split("\n")]
        matn = [i for i, f in enumerate(toks) if len(f) == 5 and f[3] == "m"]
        if not matn:
            continue
        en = " ".join(trans[key])
        ens = R6.en_stems(en)
        st["hadith"] += 1
        sids_here = {}
        for j in matn:
            if toks[j][4].isdigit() and link.get(int(toks[j][4])) is not None:
                sids_here[j] = link[int(toks[j][4])]
        picked_here = set()
        rank_of = {j: r for r, j in enumerate(matn)}
        for rank, i in enumerate(matn):
            f = toks[i]
            if not f[4].isdigit():
                continue
            sid = link.get(int(f[4]))
            if sid is None or sid not in par:
                continue
            st["words in a long paragraph with senses"] += 1
            parts = par[sid]
            root = root_of.get(sid) or ""
            at = rank / max(1, len(matn) - 1)
            claimed, claim_at = set(), defaultdict(list)
            if P.get("claim", 0):
                for j, s2 in sids_here.items():
                    if s2 != sid:
                        claimed |= first_gloss.get(s2, set())
                        for x in first_gloss.get(s2, ()):
                            claim_at[x].append(rank_of[j] / max(1, len(matn) - 1))
            near_en, near_first = {}, {}
            for x, p in ens:
                pe = p / max(1, len(en))
                if abs(pe - at) <= P["win"] and not (P["verbs"] and x in GENERIC):
                    near_first.setdefault(x, p)
                    if P.get("claim", 0) == 2:
                        if not claim_at[x] or abs(pe - at) <= min(abs(pe - y) for y in claim_at[x]):
                            near_en.setdefault(x, p)
                    elif x not in claimed:
                        near_en.setdefault(x, p)
            ctx = [toks[j][0] for j in range(max(0, i - NEAR), min(len(toks), i + NEAR + 1)) if j != i]
            ctx_core = [core(w) for w in ctx]
            after_preps = set()
            for j in range(i + 1, min(len(toks), i + 1 + int(P["after"]))):
                if P["fastop"] and j > i + 1 and toks[j][0][:2] in ("\u0641\u064E", "\u0648\u064E") and \
                        not prep_of(toks[j][0]):
                    break
                after_preps.add(prep_of(toks[j][0]))
            after_preps -= {None}
            scores, why, ev = [], [], []
            for n, (head, gloss, arabic) in enumerate(parts):
                ruled = ""
                if n:
                    for w in head:
                        p = prep_of(w)
                        c = core(w)
                        if root_form(w, root) and not p:
                            continue
                        if p:
                            if p not in after_preps:
                                ruled = "prep"
                                break
                            continue
                        if c in PLACEHOLDER or c in PARTICLES or len(c) < 3:
                            continue
                        if not any(same_word(c, x) for x in ctx_core):
                            ruled = "word"
                            break
                if ruled:
                    scores.append(None)
                    why.append(ruled)
                    ev.append(([], []))
                    continue
                pool = near_first if n == 0 else near_en
                e_items = sorted(((idf.get(x, 0), x) for x in gloss if x in pool and idf.get(x, 0) >= P["minidf"]),
                                 reverse=True)[:3]
                e = [v for v, _ in e_items]
                shared_ar = set()
                for w in arabic:
                    c = core(w)
                    if len(c) < 3 or c in common or c in PLACEHOLDER or prep_of(w) or root_form(w, root):
                        continue
                    if any(same_word(c, x) for x in ctx_core):
                        shared_ar.add(c)
                s = (0 if P["aronly"] and n else sum(e)) + 5 * min(2, len(shared_ar)) + (P["prior"] if n == 0 else 0)
                if P["aronly"] and n and not shared_ar:
                    s = 0
                scores.append(s)
                ev.append(([x for _, x in e_items], sorted(shared_ar)))
                why.append(f"en {sum(e):.1f} ar {len(shared_ar)}")
            cand = [n for n in range(1, len(parts)) if scores[n] is not None]
            best = max(cand, key=lambda n: (scores[n], -n)) if cand else 0
            pick = best if best and scores[best] >= P["t"] and scores[best] >= scores[0] + P["margin"] else 0
            st["ruled out: preposition"] += why.count("prep")
            st["ruled out: word"] += why.count("word")
            st["picked: first sense" if pick == 0 else "picked: a later sense"] += 1
            # the earlier judged picks: what the new picker does with them
            if pick:
                picked_here.add((sid, pick))
                if judged.get(f"{key} {sid} {pick}", "better") != "better":
                    print("   kept", judged[f"{key} {sid} {pick}"], key, sid, pick, ev[pick][0],
                          [R2.bw(c) for c in ev[pick][1]])
            for n in range(1, len(parts)):
                if f"{key} {sid} {n}" in judged:
                    seen_j.add((key, sid, n))
            if pick:
                by_seg[R2.bw(body[sid][0])] += 1
                rows.append({"key": key, "i": i, "sid": sid, "pick": pick, "score": round(scores[pick], 1),
                             "first": round(scores[0], 1), "n_senses": len(parts), "why": why[pick],
                             "en_words": ev[pick][0], "ar_words": [R2.bw(c) for c in ev[pick][1]],
                             "ctx": " ".join(t[0] for t in toks[max(0, i - 5):i]) + " [[" + f[0] + "]] "
                             + " ".join(t[0] for t in toks[i + 1:i + 6]),
                             "en_at": min((near_en[x] for x in parts[pick][1] if x in near_en), default=0)})
        for k2, sid2, n2 in [x for x in seen_j if x[0] == key]:
            v = judged[f"{k2} {sid2} {n2}"]
            if (sid2, n2) in picked_here:
                jt[(v, "kept")] += 1
            elif any(s3 == sid2 for s3, _ in picked_here):
                jt[(v, "another later sense")] += 1
            else:
                jt[(v, "first sense")] += 1
    for k in sorted(st):
        print(k, st[k])
    for k in sorted(jt):
        print("judged:", k, jt[k])
    print("later-sense picks by headword:", ", ".join(f"{k} {v}" for k, v in by_seg.most_common(25)))
    (out_dir / "r6sense2_rows.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows),
                                                 encoding="utf-8")
    if not n_ex:
        return
    random.Random(seed + 1).shuffle(rows)
    seen, items, total = set(), [], 0
    for x in rows:
        if (x["sid"], x["pick"]) in seen or f"{x['key']} {x['sid']} {x['pick']}" in judged:
            continue
        seen.add((x["sid"], x["pick"]))
        t = R6.text_of(body[x["sid"]][1])
        ss = R6.senses(t)
        en = " ".join(trans[x["key"]])
        a = max(0, x["en_at"] - 80)
        ex = (x["ctx"] + " || EN: " + ("..." if a else "") + en[a:a + 170] + " || FIRST: " + ss[0][1][:120] +
              " || PICKED: " + ss[x["pick"]][1][:180])[:590]
        if len(items) >= n_ex or total + len(ex) > 29000:
            break
        items.append((x, ex))
        total += len(ex)
    with open(out_dir / "r6sense2_sample.txt", "w", encoding="utf-8") as f:
        for n, (x, ex) in enumerate(items, 1):
            f.write(f"== T{n:02d} {x['key']} | seg {x['sid']} | sense {x['pick'] + 1} of {x['n_senses']} | score "
                    f"{x['score']} vs first {x['first']} | {x['why']}\n{ex}\n\n")
    print("excerpts", len(items), "source chars", total, "max", max(len(e) for _, e in items) if items else 0)


if __name__ == "__main__":
    main()
