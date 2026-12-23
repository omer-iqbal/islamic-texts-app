"""r4fix1: research only. Fix 1 of the second-link check: the words C reads right whose reading no hadith analysis
gives (so the app finds no place for them). C's own lemma is linked with the pipeline's rules, unchanged: 07's
link_words (Lane), 09's passages_of (Salmone), d05's place_of (Lisan). The features a rule needs (verb form,
participle, verbal noun) come from the lemma's pattern (r4feat). Reads the dictionaries from a frozen copy of the
pipeline's tables; changes nothing. Counts on the console (ASCII); the rows (for the excerpt writer) and a Buckwalter
table in OUTDIR.
Usage: r4fix1.py ROWS.jsonl LINKS.jsonl DICT.sqlite OUTDIR"""
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import d05_lisan_words as d05  # noqa: E402
import r2rules as R2  # noqa: E402
import r3link as R3  # noqa: E402
import r4feat as F  # noqa: E402

t07 = common.load_script("07_lane_links.py")
t09 = common.load_script("09_salmone_word_links.py")


class Dicts:
    """The three dictionaries' passages and root links, as the pipeline's linkers read them."""

    def __init__(self, path):
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self.passages, self.bodies, self.lane_seg = defaultdict(list), {}, {}
        for s, e, seq, itype, hw, har, body in con.execute(
                "SELECT id, entry_id, seq, itype, headword_bw, headword_ar, body_html FROM dict_segment"):
            self.passages[e].append(t07.make_passage(s, e, seq, itype or "", har, hw or ""))
            self.bodies[s] = body or ""
            self.lane_seg[s] = (e, har or "", seq, itype or "")
        self.lane_entry = defaultdict(list)
        for i, (e, hw, seq, it) in self.lane_seg.items():
            self.lane_entry[e].append((seq, i, hw, it))
        # Lane's entries by key, for roots no text has yet (h02 links a new root the same way)
        fixed, _ = t07.entry_roots()
        self.lane_keys, self.lane_ar, self.heads = defaultdict(set), defaultdict(set), defaultdict(set)
        for e, bw, ar in con.execute("SELECT entry_id, root_bw, root_ar FROM dict_entry_root"):
            if e in fixed:
                for k in fixed[e][1]:
                    self.lane_keys[t07.lane_key(k)].add(e)
                    self.lane_ar[e].add(t07.lane_root_ar(t07.lane_key(k)))
                continue
            self.lane_keys[t07.lane_key(bw)].add(e)
            self.lane_ar[e].add(ar)
        for s, e, hw in con.execute("SELECT id, entry_id, headword_bw FROM dict_segment WHERE headword_bw <> ''"):
            self.heads[t07.lane_key(hw)].add((e, s))
        self.new_roots = Counter()
        self.root_links = defaultdict(list)
        for r, e, s in con.execute("SELECT root_bw, entry_id, segment_id FROM lane_root_link UNION ALL "
                                   "SELECT root_bw, entry_id, segment_id FROM hadith_lane_root_link"):
            if (e, s) not in self.root_links[r]:
                self.root_links[r].append((e, s))
        self.sal_roots, _ = t09.load_segments(con)
        self.sal_seg = {i: (e, hw or "") for i, e, hw in con.execute(
            "SELECT id, entry_id, headword_ar FROM salmone_segment")}
        self.sal_entry = defaultdict(list)
        for i, (e, hw) in self.sal_seg.items():
            self.sal_entry[e].append((i, hw))
        self.sal_body = dict(con.execute("SELECT id, body_html FROM salmone_segment"))
        self.lis = defaultdict(list)
        for r, place, text in con.execute(
                "SELECT l.root_bw, l.place, r.text FROM lisan_root_link l JOIN lisan_record r USING (place) "
                "ORDER BY l.root_bw, l.rank"):
            self.lis[r].append((place, text))
        con.close()

    def link_root(self, root, root_ar):
        """A root no text has: 07's link(), as h02 does for the hadith's new roots."""
        res = t07.link({root: root_ar}, self.lane_keys, self.lane_ar, self.heads)
        if res.errors:
            self.new_roots["new root: check failed"] += 1
            return
        for r, e, s, rule, _ in res.links:
            self.root_links[r].append((e, s))
        self.new_roots["new root: " + (res.rule_of.get(root) or ("ambiguous" if root in res.ambiguous
                                                                  else "unlinked"))] += 1

    def lane(self, key, lemma, root, pos, feats, root_ar=""):
        """{sid, rule, hw, n, match, better, vowels, inside} or {none: why}, as r3link's places() gives them."""
        if root not in self.root_links and root_ar:
            self.link_root(root, root_ar)
        if root not in self.root_links:
            return {"none": "root not linked"}
        st = t07.Stem(key, 1, pos, feats, R2.bw(lemma), lemma, root)
        rows, stats, _ = t07.link_words([st], self.root_links, self.passages, self.bodies)
        if not rows:
            return {"none": "no passage: " + ",".join(stats)}
        rows.sort(key=lambda r: r[4])
        _, _, sid, rule, _ = rows[0]
        e, hw, _, _ = self.lane_seg[sid]
        v = pos == "V"
        better = [i for _, i, h, it in sorted(self.lane_entry[e]) if i != sid and R3.compatible(h, lemma)
                  and (it != "") == v]
        return {"sid": sid, "rule": rule, "hw": hw, "n": len(rows), "match": R3.same_word(hw, lemma, v),
                "better": better[:3], "vowels": R3.compatible(hw, lemma),
                "inside": R3.inside(self.bodies.get(sid), lemma, v)}

    def salmone(self, lemma, root, pos, feats):
        kind = t09.word_kind(pos, feats)
        segs = self.sal_roots.get(root, [])
        if not segs:
            return {"none": "root not linked"}, kind
        got = [x for x in t09.passages_of(t09.Word(root, lemma, kind, R2.bw(lemma)), segs) if x[1] != "phrase"]
        if not got:
            return {"none": "no passage"}, kind
        sid, rule, _ = got[0]
        e, hw = self.sal_seg[sid]
        v = pos == "V"
        better = [i for i, h in sorted(self.sal_entry[e]) if i != sid and R3.compatible(h, lemma)]
        return {"sid": sid, "rule": rule, "hw": hw, "n": len(got), "match": R3.same_word(hw, lemma, v),
                "better": better[:3], "vowels": R3.compatible(hw, lemma)}, kind

    def lisan(self, lemma, root, pos, root_ar):
        if root not in self.lis:
            return {"none": "no entry"}
        for place, text in self.lis[root]:
            p = d05.place_of(text, lemma, pos, root_ar)
            if p:
                off, word, rule = p
                x = {"place": place, "occ": d05.occurrence(text, off, word), "rule": rule, "word": word,
                     "off": off, "match": R3.same_word(word, lemma, pos == "V", peel=True)}
                if rule not in d05.RELIABLE:
                    return {"none": f"only an unreliable place ({rule})", "weak": x}
                return x
        return {"none": "not found"}


def main():
    rows = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
    links = {(x["pid"], x["n"]): x for x in map(json.loads, open(sys.argv[2], encoding="utf-8"))}
    dicts = Dicts(sys.argv[3])
    out_dir = Path(sys.argv[4])
    st, out = Counter(), []
    for r in rows:
        if r.get("who") != "C" or r.get("none") != "analysis":
            continue
        lk = links[tuple(r["key"])]
        lemma, root_ar, pc = lk["lemma"], lk["root"], lk["pc"]     # C's root is in Arabic letters
        root = re.sub("['><&}|]", "A", R2.bw(root_ar))                # the tables' Buckwalter: hamza as A
        st["words"] += 1
        if pc not in ("N", "V") or not root or "#" in root:
            st["skipped: " + ("a letter's name" if pc == "L" else "no root" if not root else "root with #")] += 1
            continue
        pos, feats = F.derive(R2.bw(lemma), root, pc)
        res = {"who": "C", "key": r["key"], "group": r["group"], "tok": r["tok"], "lemma": lemma, "root": root,
               "pos": pos, "feats": F.summary(feats), "fix": 1}
        res["lane"] = dicts.lane(f"{r['key'][0]}#{r['key'][1]}", lemma, root, pos, feats, root_ar)
        res["sal"], res["kind"] = dicts.salmone(lemma, root, pos, feats)
        res["lis"] = dicts.lisan(lemma, root, pos, root_ar)
        out.append(res)
        st["linked words"] += 1
        for dk in ("lane", "sal", "lis"):
            x = res[dk]
            if "none" in x:
                st[dk, "none: " + x["none"].split(":")[0]] += 1
                continue
            st[dk, "placed"] += 1
            st[dk, "rule " + x["rule"], "match" if x["match"] else "other, better passage exists"
               if x.get("better") else "other"] += 1
            if dk == "lane":
                at = x["inside"]
                st[dk, "the word with its vowels in the paragraph", "no" if at is None else
                   "headword or first 3 Arabic words" if at < 3 else "further in"] += 1
    (out_dir / "r4fix1_rows.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out),
                                               encoding="utf-8")
    with open(out_dir / "r4fix1_bw.txt", "w", encoding="ascii", errors="replace") as f:
        for x in out:
            parts = [f"{x['key'][0]}.{x['key'][1]} {x['group']} {R2.bw(x['tok'])} | {R2.bw(x['lemma'])} [{x['root']}] "
                     f"{x['pos']} {x['feats'] or '-'} {x['kind']}"]
            for dk in ("lane", "sal", "lis"):
                y = x[dk]
                if "none" in y:
                    parts.append(f"{dk}: none ({y['none']})")
                elif dk == "lis":
                    parts.append(f"{dk}: {y['rule']} {R2.bw(y['word'])} #{y['occ']} {'=' if y['match'] else '~'}")
                else:
                    parts.append(f"{dk}: {y['rule']} {R2.bw(y['hw'])} {'=' if y['match'] else '~'}"
                                 f"{' in@' + str(y['inside']) if dk == 'lane' else ''}")
            f.write(" | ".join(parts) + "\n")
    for k in sorted(st, key=str):
        print(k, st[k])
    print(dict(dicts.new_roots))


if __name__ == "__main__":
    main()
