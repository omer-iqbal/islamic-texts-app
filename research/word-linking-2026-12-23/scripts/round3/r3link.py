"""r3link: research only. The second link: for the round-2 test words whose reading is right (judge 1), the place
each dictionary opens (Lane, Salmone, Lisan), taken from the app's link tables through the hadith analyses that
give the same reading (the way a looked-up word reaches them). Also the app today: the baseline (A) reading's own
analysis, for the words A reads right. Prints counts only; writes a Buckwalter table (ASCII) for inspection.
Usage: r3link.py LINKS.jsonl KEY.jsonl JUDGE.txt OUTDIR"""
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import word_forms as wf  # noqa: E402
import r2rules as R2  # noqa: E402

ASSETS = __import__("os").environ.get("LOOKUP_ASSETS", "code/app/assets")  # a frozen copy, when set
ROMANS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"]


def salmone_kind(pos, codes):
    """salmone.dart's salmoneKind: V<form>, A<form>/P<form> participles, N<form> verbal nouns, M names, W."""
    allc = codes.split("|")
    form = "1"
    for c in allc:
        m = re.fullmatch(r"\(([IVX]+)\)", c)
        if m and m.group(1) in ROMANS:
            form = str(ROMANS.index(m.group(1)) + 1)
            break
    if pos == "V":
        return "V" + form
    if "PCPL" in allc:
        return ("P" if "PASS" in allc else "A") + form
    if "VN" in allc:
        return "N" + form
    return "M" if pos == "PN" else "W"


DAGGER = "\u0670"
HAMZAS = str.maketrans({"\u0621": "\u0627", "\u0624": "\u0627", "\u0626": "\u0627"})


# Words whose dagger alif is left out in ordinary spelling (ilah, Allah, hadha, dhalika, lakin, rahman, ha'ula'i,
# ula'ika, samawat), as bare letters: every other dagger alif is an alif (wa`Hidap = waAHidap, not wHdp).
DAGGER_DROPPED = {"\u0627\u0644\u0647", "\u0627\u0644\u0644\u0647", "\u0647\u0630\u0627",
                  "\u0630\u0644\u0643", "\u0644\u0643\u0646", "\u0631\u062D\u0645\u0646",
                  "\u0647\u0648\u0644\u0627\u0621", "\u0627\u0648\u0644\u0627\u064A\u0643",
                  "\u0633\u0645\u0648\u062A"}


def dagger_variants(s):
    """The word as written in full (wa`Hidap = waAHidap), and for the few words spelt without it, also so."""
    s = (s or "").split(" ")[0].replace("\u0671", "\u0627")
    full = s.replace("\u0648" + DAGGER, "\u0627").replace(DAGGER, "\u0627")
    short = s.replace(DAGGER, "")
    b = wf.bare(short)
    if b.startswith("\u0627\u0644") and b not in DAGGER_DROPPED:
        b = b[2:]
    return {full, short} if DAGGER in s and b.lstrip("\u0648\u0641") in DAGGER_DROPPED | {
        x[2:] for x in DAGGER_DROPPED if x.startswith("\u0627\u0644")} else {full}


def loose(b):
    """Bare letters with final alif/ya alike, every hamza as alif and a doubled alif once (ra'aA = ra>aY)."""
    if b.endswith("\u0627") and len(b) > 2:
        b = b[:-1] + "\u064A"
    return b.translate(HAMZAS).replace("\u0627\u0627", "\u0627")


def nh(s, verb=False):
    """A headword or lemma reduced for comparison (each dagger-alif reading): its first word, letters only, without
    the article (and for a verb, without an object pronoun: Lane heads waSalahu)."""
    out = set()
    for v in dagger_variants(s):
        b = loose(wf.bare(v))
        if b.startswith("\u0627\u0644") and len(b) > 3:
            b = b[2:]
        if verb:
            for suf in ("\u0647\u0645", "\u0647\u0627", "\u0647"):
                if b.endswith(suf) and len(b) > len(suf) + 2:
                    b = b[:-len(suf)]
                    break
        out.add(b)
    return out


def same_word(head, lemma, verb=False, peel=False):
    a, b = nh(head, verb), nh(lemma, verb)
    a |= {x[:-1] for x in a if x.endswith("\u064A") and len(x) > 3}     # thaanin = thaanii
    b |= {x[:-1] for x in b if x.endswith("\u064A") and len(x) > 3}
    if a & b:
        return True
    if peel:                                                   # Lisan's wa-l-X, wa-X
        for x in a:
            if x[:1] in ("\u0648", "\u0641") and len(x) > 3:
                x2 = x[1:]
                if x2.startswith("\u0627\u0644") and len(x2) > 3:
                    x2 = x2[2:]
                if x2 in b:
                    return True
    return False


VOWELS = set("\u064B\u064C\u064D\u064E\u064F\u0650\u0651\u0652")   # sukun kept: Hasob is not Hasib


CASE = set("\u064B\u064C\u064D\u064E\u064F\u0650\u0652")     # what a word's last letter may carry: dropped
SEATS = str.maketrans({"\u0623": "\u0621", "\u0625": "\u0621", "\u0624": "\u0621", "\u0626": "\u0621",
                       "\u0649": "\u0627"})


def voc(s):
    """The word as (letter, marks) units, each dagger-alif reading: short vowels, sukun and shadda kept; without the
    article, the last letter's vowel or tanween, or a fatha before alif; hamza seats alike."""
    out = []
    for v in dagger_variants(s):
        v = ("\u0621\u0627" + v[1:] if v[:1] == "\u0622" else v).replace("\u0622", "\u0627").translate(SEATS)
        us = []
        for c in v:
            if c in VOWELS and us:
                us[-1][1].add(c)
            elif "\u0621" <= c <= "\u064A":
                us.append((c, set()))
        if len(us) > 3 and us[0][0] == "\u0627" and us[1][0] == "\u0644":
            us = us[2:]
            us[0][1].discard("\u0651")                          # a sun letter takes the article's lam
        for i in range(len(us) - 1):
            if us[i + 1][0] == "\u0627":
                us[i][1].discard("\u064E")
        if us:
            us[-1][1].difference_update(CASE)
        out.append(us)
    return out


def units(s):
    return voc(s)[0] if voc(s) else []


def compatible(head, lemma):
    """The same letters, and the same short vowels, sukun and shadda wherever both words write them."""
    for ua in voc(head):
        for ub in voc(lemma):
            if len(ua) == len(ub) and all(x[0] == y[0] and (x[1] <= y[1] or y[1] <= x[1])
                                          for x, y in zip(ua, ub)):
                return True
    return False


AR_SPAN = re.compile(r'<span class="ar[^"]*"[^>]*>(.*?)</span>', re.S)
PRONOUN = re.compile("(\u0647[\u064B-\u0652]*(\u0645|\u0627)?|\u0643[\u064B-\u0652]*)[\u064B-\u0652]*$")


def inside(body, lemma, verb=False):
    """Where the paragraph first writes the word with vowels that agree with it (a verb also with an object
    pronoun): the Arabic span's number, or None."""
    for i, m in enumerate(AR_SPAN.finditer(body or "")):
        for w in re.sub(r"<[^<>]*>", "", m.group(1)).split():
            if not any(c in VOWELS for c in w):
                continue
            if compatible(w, lemma) or (verb and PRONOUN.search(w) and compatible(PRONOUN.sub("", w), lemma)):
                return i
    return None


def load_judge(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        f = [x.strip() for x in line.rstrip("\n").split("\t")]
        if len(f) >= 4 and f[0].startswith("P") and f[1].isdigit():
            out[f[0], int(f[1])] = (f[2].split("=")[-1].upper(), f[3].split("=")[-1].upper())
    return out


def main():
    links = {(x["pid"], x["n"]): x for x in map(json.loads, open(sys.argv[1], encoding="utf-8"))}
    keys = [json.loads(x) for x in open(sys.argv[2], encoding="utf-8")]
    judge = load_judge(sys.argv[3])
    out_dir = Path(sys.argv[4])

    h = sqlite3.connect(f"file:{ASSETS}/hadith.sqlite?mode=ro", uri=True)
    stem = {}
    for aid, segs in h.execute("SELECT id, segments FROM hadith_analysis"):
        for line in segs.split("\n"):
            f = line.split("\t")
            if f[0] == "STEM" and len(f) >= 7:
                stem[aid] = f          # type, pos, form, lemma_ar, root_bw, root_ar, features
                break
    count = Counter()
    for (a,) in h.execute("SELECT analyses FROM word_form WHERE kind = 'v'"):
        for x in a.split(" "):
            i, n = x.split("*")
            count[int(i)] += int(n)

    d = sqlite3.connect(f"file:{ASSETS}/lane.sqlite?mode=ro", uri=True)
    lane_link = defaultdict(list)
    for aid, no, sid, rule, rank in d.execute(
            "SELECT analysis_id, segment_no, segment_id, rule, rank FROM hadith_analysis_link"):
        lane_link[aid].append((no, rank, sid, rule))
    lane_seg = {i: (e, hw or "", seq) for i, e, hw, seq in d.execute(
        "SELECT id, entry_id, headword_ar, seq FROM dict_segment")}
    lane_itype = dict(d.execute("SELECT id, coalesce(itype, '') FROM dict_segment"))
    lane_body = dict(d.execute("SELECT id, body_html FROM dict_segment"))
    lane_entry = defaultdict(list)
    for i, (e, hw, seq) in lane_seg.items():
        lane_entry[e].append((seq, i, hw))
    lane_roots = {r for (r,) in d.execute("SELECT root_bw FROM lane_root_link UNION SELECT root_bw FROM "
                                          "hadith_lane_root_link")}
    sal_link = defaultdict(list)
    for root, lemma, kind, sid, rule, rank in d.execute(
            "SELECT root_bw, lemma_ar, kind, segment_id, rule, rank FROM salmone_word_link"):
        sal_link[root, lemma, kind].append((rank, sid, rule))
    sal_seg = {i: (e, hw or "") for i, e, hw in d.execute("SELECT id, entry_id, headword_ar FROM salmone_segment")}
    sal_entry = defaultdict(list)
    for i, (e, hw) in sal_seg.items():
        sal_entry[e].append((i, hw))
    sal_roots = {r for (r,) in d.execute("SELECT root_bw FROM salmone_root_link")}
    lis_word = defaultdict(list)
    for root, lemma, place, occ, word, rule in d.execute(
            "SELECT root_bw, lemma_ar, place, occurrence, word, rule FROM lisan_word"):
        lis_word[root, lemma].append((place, occ, word, rule))
    lis_roots = {r for (r,) in d.execute("SELECT root_bw FROM lisan_root_link")}

    def places(aid):
        """The three places for one analysis: (lane, salmone, lisan), each a dict or None."""
        f = stem.get(aid)
        if f is None:
            return None
        _, pos, form, lemma, root, root_ar, feats = f[:7]
        lb = wf.bare(lemma)
        res = {"lemma": lemma, "root": root, "pos": pos, "kind": salmone_kind(pos, feats)}
        ll = sorted(lane_link.get(aid, []))
        if ll:
            _, _, sid, rule = ll[0]
            e, hw, _ = lane_seg[sid]
            v = pos == "V"
            better = [i for _, i, h in sorted(lane_entry[e]) if i != sid and compatible(h, lemma)
                      and (lane_itype[i] != "") == v]           # a verb's paragraph has a form number
            res["lane"] = {"sid": sid, "rule": rule, "hw": hw, "n": len(ll), "match": same_word(hw, lemma, v),
                           "better": better[:3], "vowels": compatible(hw, lemma),
                           "inside": inside(lane_body.get(sid), lemma, v)}
        else:
            res["lane"] = {"none": "root" if root in lane_roots else "no root"}
        sl = sorted(x for x in sal_link.get((root, lemma, res["kind"]), []) if x[2] != "phrase")
        if sl:
            _, sid, rule = sl[0]
            e, hw = sal_seg[sid]
            v = pos == "V"
            better = [i for i, h in sorted(sal_entry[e]) if i != sid and compatible(h, lemma)]
            res["sal"] = {"sid": sid, "rule": rule, "hw": hw, "n": len(sl), "match": same_word(hw, lemma, v),
                          "better": better[:3], "vowels": compatible(hw, lemma)}
        else:
            res["sal"] = {"none": "root" if root in sal_roots else "no root"}
        lw = lis_word.get((root, lemma), [])
        if lw:
            place, occ, word, rule = lw[0]
            res["lis"] = {"place": place, "occ": occ, "rule": rule, "word": word,
                          "match": same_word(word, lemma, pos == "V", peel=True)}
        else:
            res["lis"] = {"none": "root" if root in lis_roots else "no root"}
        return res

    rows, st = [], Counter()
    for k in keys:
        key = (k["pid"], k["n"])
        cv, av = judge.get(key, ("OK", "OK"))
        if k["same"]:
            av = cv
        lk = links.get(key)
        if lk is None or k["C"] == "NAME" or k["C_pc"] not in ("N", "V"):
            continue
        st["content words"] += 1
        for who, ok, aids in (("C", cv == "OK", lk["aids"]), ("A", av == "OK", [lk["a_aid"]] if lk["a_aid"] else [])):
            if not ok:
                continue
            st[who, "right"] += 1
            if not aids:
                st[who, "no analysis"] += 1
                rows.append({"who": who, "key": key, "group": k["group"], "tok": k["tok"], "none": "analysis"})
                continue
            aid = max(aids, key=lambda a: (count[a], -a))
            p = places(aid)
            if p is None:
                st[who, "no stem"] += 1
                continue
            alts = {sorted(lane_link.get(a, []))[0][2] for a in aids if lane_link.get(a)}
            p.update({"who": who, "key": key, "group": k["group"], "tok": k["tok"], "aid": aid, "naids": len(aids),
                      "lane_alts": len(alts)})
            rows.append(p)
            for dk in ("lane", "sal", "lis"):
                x = p[dk]
                if "none" in x:
                    st[who, dk, "none: " + x["none"]] += 1
                else:
                    st[who, dk, "rule " + x["rule"], "match" if x["match"] else
                       "other, better passage exists" if x.get("better") else "other"] += 1
                    st[who, dk, "placed"] += 1
                    if dk == "lane":
                        at = x["inside"]
                        st[who, dk, "the word with its vowels in the paragraph",
                           "no" if at is None else "headword or first 3 Arabic words" if at < 3
                           else "further in"] += 1
                    if dk != "lis" and x["match"]:
                        st[who, dk, "headed by the word's letters: vowels",
                           "agree" if x["vowels"] else "differ; a paragraph with its vowels exists" if x["better"]
                           else "differ; no paragraph with its vowels"] += 1
    (out_dir / "r3rows.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                          encoding="utf-8")
    with open(out_dir / "r3rows_bw.txt", "w", encoding="ascii", errors="replace") as f:
        for r in rows:
            if "none" in r:
                f.write(f"{r['who']} {r['key'][0]}.{r['key'][1]} {r['group']} {R2.bw(r['tok'])} | no analysis\n")
                continue
            parts = [f"{r['who']} {r['key'][0]}.{r['key'][1]} {r['group']} {R2.bw(r['tok'])} | {R2.bw(r['lemma'])} "
                     f"[{r['root']}] {r['pos']} {r['kind']} aids={r['naids']}"]
            for dk in ("lane", "sal", "lis"):
                x = r[dk]
                if "none" in x:
                    parts.append(f"{dk}: none ({x['none']})")
                elif dk == "lis":
                    parts.append(f"{dk}: {x['rule']} {R2.bw(x['word'])} #{x['occ']} {'=' if x['match'] else '~'}")
                else:
                    ents = lane_entry if dk == "lane" else sal_entry
                    segs = lane_seg if dk == "lane" else sal_seg
                    better = " better: " + ",".join(R2.bw(segs[i][1]) for i in x["better"]) if x["better"] else ""
                    parts.append(f"{dk}: {x['rule']} {R2.bw(x['hw'])} {'=' if x['match'] else '~'}{better}")
            f.write(" | ".join(parts) + "\n")
    for k in sorted(st, key=str):
        print(k, st[k])


if __name__ == "__main__":
    main()
