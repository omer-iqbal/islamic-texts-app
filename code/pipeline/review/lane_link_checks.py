"""Counts of each problem class found in the Lane word links (code/docs/lane-linking-review.md).

Usage (from the project root):
    python -I code/pipeline/review/lane_link_checks.py [--db PATH] [--examples N]

Reads content.sqlite read-only (lane_word_link, lane_root_link, lane_passage_ref and their
inputs) and counts the symptoms of each class: Quran stems (word occurrences) and lemmas, with
the commonest lemmas as Buckwalter. Rerun it after a change to 07_lane_links.py: the counts of
the classes the change fixes should drop to zero or near it. A count is a symptom, not a
verdict: the review's sample says how many of them are wrong.

Output: ASCII only; Buckwalter, ids and counts; never Arabic.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lane_review_data import PLURAL, ascii_console, db_argument, load, noun_headed, t07  # noqa: E402

WEAK = {"whole entry", "headword_letters", "in_passage_text", "participle_verb_form"}


def line(title: str, stems: Counter, n: int) -> None:
    ex = ", ".join(f"{k} {v}" for k, v in stems.most_common(n))
    print(f"  {title:62} stems {sum(stems.values()):6,}  lemmas {len(stems):4}" + (f" | {ex}" if ex else ""))


def first_word(bw: str) -> str:
    return bw.split(" ")[0]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    db_argument(ap)
    ap.add_argument("--examples", type=int, default=5, help="lemmas shown per line")
    a = ap.parse_args()
    ascii_console()
    d = load(a.db)
    n = a.examples
    seg = d.seg
    by_id = {p.id: p for ps in d.passages.values() for p in ps}

    print("1. Stems by rule (first link of each Quran stem)")
    rules: dict[str, Counter] = defaultdict(Counter)
    for st in d.stems:
        rules[d.rule(st)][st.lemma_bw] += 1
    for r, c in sorted(rules.items(), key=lambda x: -sum(x[1].values())):
        line(r, c, 0)

    print("\n2. Symptoms of the word-link classes")
    shadda, verbhead, nounverb, verbfirst, singular, listed = (Counter() for _ in range(6))
    for st in d.stems:
        v = d.links.get((st.key, st.segment_no), [])
        if not v:
            continue
        rule, pids = v[0][1], [s for s, _ in v]
        hw = [seg[p][3] for p in pids]
        if rule == "headword" and st.pos != "V":
            if st.lemma_bw.endswith("~") and "~" not in first_word(hw[0]) and any("~" in first_word(h) for h in hw[1:]):
                shadda[st.lemma_bw] += 1
            if seg[pids[0]][2] != "" and not noun_headed(hw[0]):
                nounverb[st.lemma_bw] += 1
            if seg[pids[0]][2] == "" and not noun_headed(hw[0]) and any(noun_headed(h) for h in hw[1:]):
                verbfirst[st.lemma_bw] += 1
            la = t07.headword_form(st.lemma_ar or "")
            if la and la not in by_id[pids[0]].heads and any(la in by_id[p].heads for p in pids[1:]):
                singular[st.lemma_bw] += 1
        if rule == "verb_headword" and noun_headed(hw[0]):
            verbhead[st.lemma_bw] += 1
        if rule == "listed_in_text" and not set(st.features) & PLURAL:
            listed[st.lemma_bw] += 1
    line("final shadda: a passage without it ranked first (rab~)", shadda, n)
    line("headword_letters links (v1.5: half wrong in the review sample)", rules["headword_letters"], n)
    line("in_passage_text links (v1.5: a fifth wrong in the review sample)", rules["in_passage_text"], n)
    line("verb_headword to a passage headed by a noun or adjective", verbhead, n)
    line("noun linked to a numbered (verb form) passage", nounverb, n)
    line("noun: unnumbered passage not headed by a noun ranked first", verbfirst, n)
    line("noun: its own headword ranked after another (a singular)", singular, n)
    line("listed_in_text on a word QAC does not mark plural or dual", listed, n)

    print("\n3. Spellings 07 does not normalise: stems linked weakly (whole entry, letters only,")
    print("   mentioned in text, or the verb passage of a participle) whose lemma has the feature")
    pats = [("madd sign inside the word (daA^b~ap)", r".A\^"),
            ("alif maqsura or tanween at the end (hudFY, >unvaY`)", r"(?:F[AY]|aY`?)\d?$"),
            ("final -iy~ (Lane often writes -iY~)", r"iy~\d?$"),
            ("wasl alif with Lane's vowel (AisomN for {som)", r"^\{"),
            ("hamza on a tatweel (say~i_#aAt)", r"_#"),
            ("final hamza after a short vowel (naba>, mala>)", r"[aiu][>&}']\d?$")]
    for title, pat in pats:
        c = Counter(st.lemma_bw for st in d.stems if d.rule(st) in WEAK and re.search(pat, st.lemma_bw))
        line(title, c, n)

    print("\n4. Root links")
    stems_of = defaultdict(list)
    for st in d.stems:
        stems_of[st.root].append(st)
    by_rule = defaultdict(set)
    for r, v in d.root_links.items():
        by_rule[v[0][2]].add(r)
    for rule, roots in sorted(by_rule.items()):
        ss = [st for r in roots for st in stems_of[r]]
        withp = sum(1 for st in ss if (st.key, st.segment_no) in d.links)
        pct = f"{100 * withp / len(ss):.0f}%" if ss else "-"
        print(f"  {rule:20} roots {len(roots):5}  stems {len(ss):6,}  with a passage {pct}")
    for rule in ("weak_variant", "bare_root_passage"):
        for r in sorted(by_rule.get(rule, ())):
            es = sorted({e for e, _, _ in d.root_links[r]})
            ss = stems_of[r]
            withp = sum(1 for st in ss if (st.key, st.segment_no) in d.links)
            print(f"    {rule} {r}: entries {[(e, d.entry_key[e]) for e in es]} stems {len(ss)} with a passage {withp}")
    nolink = Counter(st.root for st in d.stems if st.root not in d.root_links)
    print(f"  QAC roots with no root link (ambiguous or not in Lane): {len(nolink)}, stems {sum(nolink.values())}"
          f" | {', '.join(f'{r} {c}' for r, c in nolink.most_common(n))}")
    two = {r for r, v in d.root_links.items() if len({e for e, _, _ in v}) > 1}
    both = Counter()
    for st in d.stems:
        v = d.links.get((st.key, st.segment_no), [])
        if st.root in two and len({seg[s][0] for s, _ in v}) > 1:
            both[st.lemma_bw] += 1
    print(f"  roots linked to two or more entries: {len(two)}")
    line("stems whose passages come from two entries", both, n)

    print("\n5. Lane keys")
    odd = sorted(k for k in d.entry_key.values() if "'" in k)
    print(f"  keys with an apostrophe (lane_key keeps the alif before it): {len(odd)} {odd[:8]}")
    worded = sorted(k for k in d.entry_key.values() if re.search(r"[aiu]", k))
    print(f"  keys written as a word, with vowels: {len(worded)} {worded[:8]}")
    letters = lambda w: re.sub(r"(.)~", r"\1\1", re.sub(r"[aiuoNKFV`=_@3^]", "", w.replace("A^", "'").replace(  # noqa: E731
        "A_", "'").replace("A@", "A").replace("w^", "'").replace("y^", "'")))
    bad = []
    for e, ps in d.passages.items():
        key = t07.lane_key(d.entry_key.get(e, ""))
        if re.search(r"[wyAY'^|]", key) or len(key) not in (2, 3) or (len(key) == 3 and len(set(key)) < 3):
            continue
        want = key + key[1] if len(key) == 2 else key
        f1 = sorted((p for p in ps if p.itype == "1"), key=lambda p: p.seq)
        if f1 and not any(letters(w).startswith((want, key)) for w in f1[0].bw.split(" ")):
            bad.append(f"{e}:{d.entry_key[e]}->{first_word(f1[0].bw)}")
    print(f"  sound or doubled keys whose Form I passage does not start with the key's letters: {len(bad)}")
    for i in range(0, len(bad), 6):
        print("    " + "  ".join(bad[i:i + 6]))

    print("\n6. Cross-references: 'see X' in the same entry, with several passages headed by X")
    stored = defaultdict(set)
    for s, r, k in d.refs:
        if k == "word":
            stored[s].add(r)
    order = {e: [p.id for p in sorted(ps, key=lambda p: p.seq)] for e, ps in d.passages.items()}
    heads = {p.id: t07.passage_heads(p, d.bodies.get(p.id, "")) for p in by_id.values()}
    amb = Counter()
    for p in by_id.values():
        text, spans = t07.linear(d.bodies.get(p.id, ""))
        for m in t07.SEE.finditer(text):
            if not m[1] or m[6]:
                continue
            cited_bw, cited = spans[int(m[2])]
            w = t07.headword_form(cited)
            targets = [q for q in order[p.entry] if w and w in heads[q] and q != p.id]
            if len(targets) < 2:
                continue
            c = re.sub("^Al", "", cited_bw.split(" ")[0])
            own = {q for q in targets if re.sub("^Al", "", first_word(by_id[q].bw)) == c}
            amb["a stored target has the cited Buckwalter" if own & stored[p.id] else
                "another candidate has it, no stored target does" if own else "no candidate has it exactly"] += 1
    for k, v in amb.most_common():
        print(f"  {k}: {v:,}")
    kinds = Counter(k for _, _, k in d.refs)
    print(f"  stored references: {len(d.refs):,} {dict(sorted(kinds.items()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
