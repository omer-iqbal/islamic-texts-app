"""r6sense: research only. Fix 6 pilot: pick the sense inside a long Lane paragraph by the hadith's English
translation. A paragraph's senses are its parts between Lane's sense marks (-b2-, -A2-); each sense is scored by the
English words it shares with the hadith's translation (stems, Lane's own terms and common words left out, rarer
words weigh more). The picker leaves the first sense unless another sense scores clearly higher.
Counts over a seeded sample of hadith (matn words that open a long paragraph with several senses); then one
excerpt file of the words where the picker leaves the first sense: the Arabic around the word, the translation
around the shared words, the first sense and the picked one.
Usage: r6sense.py HADITH.sqlite LANE.sqlite OUTDIR N_HADITH SEED [N_EXCERPTS T WINDOW]"""
import html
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

TAG = re.compile(r"<[^<>]*>")
SENSE_MARK = re.compile(r"(?:\u2015\s*)?-(?:[A-Z]|b)\d+-")
EN_WORD = re.compile(r"[A-Za-z]+")
STOP = set("""a an the and or but if of to in on at by for from with without as is are was were be been being am
it its it's he him his she her hers they them their theirs we us our you your i me my mine this that these those
there here which who whom whose what when where why how not no nor so than then too very can could shall should
will would may might must do does did done have has had having into onto upon about above below over under again
further once all any both each few more most other some such only own same just also one ones two said says say
saying like unto thee thou thy thine ye hath doth upon shall saw see seen narrated messenger allah prophet peace
blessings him upon apostle said saying told asked came come went go""".split())
LANE_TERMS = set("""inf aor pl sing fem masc dual dim syn accord art voce see seq app expl perhaps meaning means
signifies signify signification signifying said says say saying also thus termed term applied applies apply word
words phrase verb noun part act pass trans intrans quasi former latter first second third last next preceding
following above below paragraph mentioned mention ex example tropical assumed sense senses senseof
particle prep conj prov saying sayings trad lit literally rel rather instead whence hence
contr kur ham verse cited authority authorities different reading readings rendered rendering expression
used use uses usage use thing things anything something one person man men such therefore""".split())
SOURCES = set("S K TA Msb M A T L Mgh JK O IAar AA Lth As Az Fr Ks Lh Sb Kh Yz Th Zj Mbr IB ISd IKtt Har Jel Bd MF TK"
              .split())


def text_of(body):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", body or ""))).strip()


def stem(w):
    w = w.lower()
    for suf, rep in (("ies", "y"), ("ied", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("ly", ""), ("s", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[:-len(suf)] + rep
    return w


def en_stems(text):
    out = []
    for m in EN_WORD.finditer(text):
        w = m.group(0)
        if w in SOURCES or len(w) < 3:
            continue
        lw = w.lower()
        if lw in STOP or lw in LANE_TERMS:
            continue
        out.append((stem(w), m.start()))
    return out


def senses(text):
    """[(start offset, sense text)] between Lane's sense marks."""
    cuts = [0] + [m.start() for m in SENSE_MARK.finditer(text)] + [len(text)]
    return [(a, text[a:b]) for a, b in zip(cuts, cuts[1:]) if text[a:b].strip()]


ITALIC = re.compile(r"<i>(.*?)</i>", re.S)
SENSE_HTML = re.compile(r'<span class="sense"[^>]*>')


def sense_glosses(body):
    """[set of stems in the italics (Lane's significations and his translations of examples)] per sense, cut where
    the html has a sense mark; the same cuts as senses() on the plain text."""
    cuts = [0] + [m.start() for m in SENSE_HTML.finditer(body)] + [len(body)]
    out = []
    for a, b in zip(cuts, cuts[1:]):
        part = body[a:b]
        if not text_of(part).strip():
            continue
        st = set()
        for m in ITALIC.finditer(part):
            st |= {x for x, _ in en_stems(html.unescape(TAG.sub(" ", m.group(1))))}
        out.append(st)
    return out


def main():
    h = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
    lane = sqlite3.connect(f"file:{sys.argv[2]}?mode=ro", uri=True)
    out_dir = Path(sys.argv[3])
    n_hadith, seed = int(sys.argv[4]), int(sys.argv[5])
    n_ex = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    T = float(sys.argv[7]) if len(sys.argv) > 7 else 6.0
    WIN = float(sys.argv[8]) if len(sys.argv) > 8 else 0.3
    link = {}
    for aid, sid in lane.execute("SELECT analysis_id, segment_id FROM hadith_analysis_link ORDER BY analysis_id, "
                                 "segment_no, rank"):
        link.setdefault(aid, sid)
    body = {i: (hw or "", b) for i, hw, b in lane.execute("SELECT id, headword_ar, body_html FROM dict_segment")}
    df, n_senses, par = Counter(), 0, {}
    for sid, (hw, b) in body.items():
        t = text_of(b)
        if len(t) < 600:
            continue
        gl = sense_glosses(b)
        if len(gl) < 2 or len(gl) != len(senses(t)):
            continue
        par[sid] = gl
        for g in gl:
            df.update(g)
            n_senses += 1
    idf = {k: math.log(n_senses / v) for k, v in df.items()}
    trans = defaultdict(list)
    for key, t in h.execute("SELECT hadith_key, text FROM hadith_translation_text ORDER BY hadith_key, seq"):
        trans[key].append(t)
    keys = sorted(trans)
    random.Random(seed).shuffle(keys)
    words = dict(h.execute("SELECT hadith_key, words FROM hadith_text"))
    st, rows, by_seg = Counter(), [], Counter()
    for key in keys[:n_hadith]:
        if key not in words:
            continue
        toks = [x.split("\t") for x in words[key].split("\n")]
        matn = [i for i, f in enumerate(toks) if len(f) == 5 and f[3] == "m"]
        if not matn:
            continue
        en = " ".join(trans[key])
        ens = en_stems(en)
        st["hadith"] += 1
        for rank, i in enumerate(matn):
            f = toks[i]
            if not f[4].isdigit():
                continue
            sid = link.get(int(f[4]))
            if sid is None:
                continue
            st["matn words linked"] += 1
            if sid not in par:
                continue
            st["in a long paragraph with senses"] += 1
            gl = par[sid]
            at = rank / max(1, len(matn) - 1)
            near = {}
            for x, p in ens:
                if abs(p / max(1, len(en)) - at) <= WIN:
                    near.setdefault(x, p)
            scores = [sum(idf.get(x, 0) for x in g if x in near) for g in gl]
            best = max(range(len(gl)), key=lambda j: (scores[j], -j))
            pick = best if best != 0 and scores[best] >= T and scores[best] >= 2 * scores[0] + 2.0 else 0
            st["picked: first sense" if pick == 0 else "picked: a later sense"] += 1
            if pick:
                by_seg[R2.bw(body[sid][0])] += 1
                shared = sorted((x for x in gl[pick] if x in near), key=lambda x: -idf.get(x, 0))
                rows.append({"key": key, "i": i, "sid": sid, "pick": pick, "score": round(scores[pick], 1),
                             "first": round(scores[0], 1), "n_senses": len(gl), "shared": shared[:6],
                             "ctx": " ".join(t[0] for t in toks[max(0, i - 5):i]) + " [[" + f[0] + "]] "
                             + " ".join(t[0] for t in toks[i + 1:i + 6]),
                             "en_at": min(near[x] for x in shared[:3])})
    for k in sorted(st):
        print(k, st[k])
    print("later-sense picks by headword:", ", ".join(f"{k} {v}" for k, v in by_seg.most_common(25)))
    (out_dir / "r6sense_rows.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows),
                                                encoding="utf-8")
    if not n_ex:
        return
    random.Random(seed + 1).shuffle(rows)
    seen, items, total = set(), [], 0
    for x in rows:
        if (x["sid"], x["pick"]) in seen:
            continue
        seen.add((x["sid"], x["pick"]))
        t = text_of(body[x["sid"]][1])
        ss = senses(t)
        en = " ".join(trans[x["key"]])
        a = max(0, x["en_at"] - 80)
        ex = (x["ctx"] + " || EN: " + ("..." if a else "") + en[a:a + 170] + " || FIRST: " + ss[0][1][:120] +
              " || PICKED: " + ss[x["pick"]][1][:180])[:590]
        if len(items) >= n_ex or total + len(ex) > 29000:
            break
        items.append((x, ex))
        total += len(ex)
    with open(out_dir / "r6sense_sample.txt", "w", encoding="utf-8") as f:
        for n, (x, ex) in enumerate(items, 1):
            f.write(f"== S{n:02d} {x['key']} | seg {x['sid']} | sense {x['pick'] + 1} of {x['n_senses']} | score "
                    f"{x['score']} vs first {x['first']} | shared {' '.join(x['shared'])}\n{ex}\n\n")
    print("excerpts", len(items), "source chars", total, "max", max(len(e) for _, e in items) if items else 0)


if __name__ == "__main__":
    main()
