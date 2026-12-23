"""r4fix3: research only. Fix 3: in a long Lane paragraph, mark every place that writes the word with agreeing
vowels (a verb also with an object pronoun), as the Lisan view marks its word, and rank them by how many words near
each place also stand near the word in its own sentence (a preposition, an object). Counts over every right word the
sample links to Lane (second-link check and fix 1); then excerpts of a seeded sample of long paragraphs: the sentence,
the paragraph's start, and each marked place, to judge where the sense that fits the sentence is.
Usage: r4fix3.py ROWS.jsonl FIX1ROWS.jsonl KEY.jsonl DICT.sqlite OUTDIR [SAMPLE_N] [SEED]"""
import html
import json
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r2rules as R2  # noqa: E402
import r3link as R3  # noqa: E402
import word_forms as wf  # noqa: E402

TAG = re.compile(r"<[^<>]*>")
AR_WORD = re.compile("[\u0621-\u0652\u0670\u0671]+")
START, WINDOW, BEFORE = 260, 200, 40
NEAR = 4          # words either side, for the context score


def text_of(body):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", body or ""))).strip()


def places(text, lemma, verb):
    """[(offset, word)] where the text writes the word with vowels that agree with the lemma."""
    out = []
    for m in AR_WORD.finditer(text):
        w = m.group(0)
        if not any(c in R3.VOWELS for c in w):
            continue
        if R3.compatible(w, lemma) or (verb and R3.PRONOUN.search(w) and R3.compatible(R3.PRONOUN.sub("", w), lemma)):
            out.append((m.start(), w))
    return out


def bare_words(ws):
    return {wf.bare(w) for w in ws if len(wf.bare(w)) >= 2}


def score(text, off, ctx_words):
    """Words within NEAR of the place, after it first, that also stand near the word in its sentence."""
    before = [m.group(0) for m in AR_WORD.finditer(text[max(0, off - 120):off])][-NEAR:]
    after = [m.group(0) for m in AR_WORD.finditer(text[off:off + 160])][1:NEAR + 1]
    return len(bare_words(before + after) & ctx_words)


PREP = {"\u0639\u0646", "\u0641\u064A", "\u0639\u0644\u064A", "\u0645\u0646", "\u0627\u0644\u064A",
        "\u062D\u062A\u064A", "\u0645\u0639"}       # bare: Ean, fii, Ealaa, min, ilaa, Hattaa, maEa
STOP = {"\u0630\u0644\u0643", "\u0647\u0630\u0627", "\u0647\u0630\u0647", "\u0627\u0644\u0630\u064A",
        "\u0627\u0644\u062A\u064A", "\u0643\u0627\u0646", "\u0642\u0627\u0644", "\u0627\u0646",
        "\u0645\u0627", "\u0644\u0627", "\u0642\u062F", "\u0644\u0645", "\u0627\u0648", "\u062B\u0645",
        "\u0643\u0644", "\u0628\u0639\u0636", "\u0647\u0648", "\u0647\u064A", "\u0647\u0645",
        "\u0627\u0644\u0644\u0647", "\u0641\u0644\u0627\u0646", "\u0634\u064A\u0621"} | PREP


def prep(w):
    """The preposition a word is or begins with (bi, li attached to a pronoun or an article), bare."""
    b = wf.bare(w)
    b = b[1:] if b[:1] in ("\u0648", "\u0641") and len(b) > 2 and wf.bare(b[1:]) not in ("", ) and b not in PREP else b
    if b in PREP:
        return b
    if b[:1] in ("\u0628", "\u0644") and (len(b) <= 3 or b[1:3] == "\u0627\u0644" or b[:2] == "\u0644\u0644"):
        return b[0]
    return None


def content(ws):
    out = set()
    for w in ws:
        b = wf.bare(w)
        b = b[2:] if b.startswith("\u0627\u0644") and len(b) > 4 else b
        if len(b) >= 3 and b not in STOP:
            out.add(b)
    return out


def score2(text, off, ctx_after, ctx_near):
    """Prepositions among the three words after the place that are also among the three after the word in its
    sentence; and, twice, content words (not the article, not common words) within NEAR of both."""
    before = [m.group(0) for m in AR_WORD.finditer(text[max(0, off - 120):off])][-NEAR:]
    after = [m.group(0) for m in AR_WORD.finditer(text[off:off + 160])][1:NEAR + 1]
    p1 = {prep(w) for w in after[:3]} - {None}
    p2 = {prep(w) for w in ctx_after[:3]} - {None}
    return len(p1 & p2) + 2 * len(content(before + after) & content(ctx_near))


def main():
    rows = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
    rows = [r for r in rows if r.get("who") == "C" and "none" not in r]
    rows += [json.loads(x) for x in open(sys.argv[2], encoding="utf-8")]
    toks = defaultdict(dict)
    for k in map(json.loads, open(sys.argv[3], encoding="utf-8")):
        toks[k["pid"]][k["n"]] = k["tok"]
    d = sqlite3.connect(f"file:{sys.argv[4]}?mode=ro", uri=True)
    body = dict(d.execute("SELECT id, body_html FROM dict_segment"))
    out_dir = Path(sys.argv[5])
    n_sample = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    seed = int(sys.argv[7]) if len(sys.argv) > 7 else 777301

    st, out = Counter(), []
    for r in rows:
        sid = r["lane"].get("sid")
        if sid is None:
            continue
        verb = r["pos"] == "V"
        text = text_of(body.get(sid, ""))
        ps = places(text, r["lemma"], verb)
        pid, i = r["key"]
        ctx_before = [toks[pid].get(j, "") for j in range(i - NEAR, i)]
        ctx_after = [toks[pid].get(j, "") for j in range(i + 1, i + NEAR + 1)]
        ctx = bare_words(ctx_before + ctx_after)
        scores = [score(text, off, ctx) for off, _ in ps]
        scores2 = [score2(text, off, ctx_after, ctx_before + ctx_after) for off, _ in ps]
        n = len(text)
        st["links"] += 1
        st["length", "<600" if n < 600 else "600-1500" if n < 1500 else "1500-4000" if n < 4000 else "4000+"] += 1
        st["places", "0" if not ps else "1" if len(ps) == 1 else "2-3" if len(ps) <= 3 else "4+"] += 1
        if ps:
            st["first place", "in the first 260" if ps[0][0] < START else "deeper"] += 1
        if n >= 600:
            st["long", "verb" if verb else "noun"] += 1
            st["long", "places", "0" if not ps else "1" if len(ps) == 1 else "2-3" if len(ps) <= 3 else "4+"] += 1
            if ps and max(scores) > 0:
                st["long", "a place shares a near word"] += 1
        out.append({"key": r["key"], "group": r["group"], "tok": r["tok"], "lemma": r["lemma"], "root": r["root"],
                    "pos": r["pos"], "sid": sid, "len": n, "places": [p[0] for p in ps], "scores": scores, "scores2": scores2,
                    "ctx": " ".join(ctx_before) + " [[" + r["tok"] + "]] " + " ".join(ctx_after)})
    (out_dir / "r4fix3_rows.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out),
                                               encoding="utf-8")
    for k in sorted(st, key=str):
        print(k, st[k])
    if not n_sample:
        return
    # the sample: long paragraphs, one per (lemma, paragraph), seeded; links of an earlier sample file left out
    skip = set()
    if len(sys.argv) > 8:
        for line in open(sys.argv[8], encoding="utf-8"):
            m = re.match(r"== (P\d+)\.(\d+) ", line)
            if m:
                skip.add((m.group(1), int(m.group(2))))
    seen, pool = set(), []
    for x in out:
        if x["len"] >= 600 and (x["lemma"], x["sid"]) not in seen and tuple(x["key"]) not in skip:
            seen.add((x["lemma"], x["sid"]))
            pool.append(x)
    random.Random(seed).shuffle(pool)

    def best_of(sc):
        if not sc or max(sc) == 0:
            return None
        return max(range(len(sc)), key=lambda j: (sc[j], -j))

    items, total = [], 0
    for x in pool:
        text = text_of(body[x["sid"]])
        chunk = [("S", x["ctx"].strip() + " || START: " + text[:START])]
        b1, b2 = best_of(x["scores"]), best_of(x["scores2"])
        # the places past the start (the start shows the others): the first three, and each score's best
        later = [j for j, off in enumerate(x["places"]) if off >= START - BEFORE]
        show = later[:3]
        for b in (b1, b2):
            if b is not None and b in later and b not in show:
                show.append(b)
        for j in show:
            off = x["places"][j]
            mark = (" best1" if j == b1 else "") + (" best2" if j == b2 else "")
            chunk.append((f"P{j + 1}{mark}", "..." + text[max(0, off - BEFORE):off + WINDOW - BEFORE]))
        size = sum(len(t) for _, t in chunk)
        if len(items) + len(chunk) > 100 or total + size > 30000 or len({it[0] for it in items}) >= n_sample:
            break
        tag = (f"{x['key'][0]}.{x['key'][1]} {x['group']} | {R2.bw(x['lemma'])} [{x['root']}] {x['pos']} | seg "
               f"{x['sid']} len {x['len']} | places {len(x['places'])} at {x['places'][:8]} | scores1 "
               f"{x['scores'][:8]} best1 {'P' + str(b1 + 1) if b1 is not None else '-'} | scores2 {x['scores2'][:8]} "
               f"best2 {'P' + str(b2 + 1) if b2 is not None else '-'}")
        for label, t in chunk:
            items.append((tag, label, t))
        total += size
    path = out_dir / (sys.argv[9] if len(sys.argv) > 9 else "r4fix3_sample.txt")
    blocks, last = [], None
    for tag, label, t in items:
        if tag != last:
            blocks.append(f"\n== {tag}")
            last = tag
        blocks.append(f"-- {label}: {t}")
    path.write_text("\n".join(blocks) + "\n", encoding="utf-8")
    print("sample links", len({it[0] for it in items}), "excerpts", len(items), "source chars", total)


if __name__ == "__main__":
    main()
