"""r4feat: research only. A word's part-of-speech features from its lemma's pattern, where the analysis that read it
gives none: the verb form (II..X, Q2) of a verb; whether a noun is a participle (active or passive) or a verbal noun of
a derived form, or a Form I participle (faaEil, mafEuul). Only shapes that are unambiguous are tagged; anything else
is left as a plain verb (Form I) or noun.
Run alone: checks the rules against the Quran's analyses (QAC), counts only.
Usage: r4feat.py CONTENT.sqlite"""
import re
import sys
from collections import Counter, defaultdict

ROMAN = {"2": "II", "3": "III", "4": "IV", "5": "V", "6": "VI", "7": "VII", "8": "VIII", "9": "IX", "10": "X"}
CONS = "btvjHxd*rzs$SDTZEgfqklmnhwy'><&}|"
C = "[" + re.escape(CONS) + "]"
ROOT_HAMZA = set("'A")   # the hamza in a root: QAC writes A, the hadith tables '
CONS_HAMZA = "'><&}|"


def norm(lemma_bw):
    """The lemma in one spelling: wasl alif as A, madda alif as |, no final case vowel or tanween, dagger alif as A."""
    s = (lemma_bw or "").replace("A^", "|").replace("{", "A").replace("`", "A").replace("^", "").replace("_#", "'")
    s = re.sub("_[0-9]+$", "", s)
    s = re.sub("^'aA", "|", s)
    s = re.sub("^(.)~", "\\1", s)   # QAC: a shadda from the word before (m~uqiym)
    return re.sub("[aiuoFNK]+$", "", s)


def r1_re(root):
    """The first root letter as the lemma may write it (a hamza on any seat)."""
    r1 = root[:1]
    return "[" + re.escape(CONS_HAMZA) + "]" if r1 in ROOT_HAMZA else re.escape(r1)


def verb_form(v, root):
    r1, R1 = root[:1], r1_re(root)
    if len(root) == 4 or (len(root) == 3 and "#" in root):
        return "Q2" if v.startswith("ta") and r1 != "t" else "Q1"
    if re.match(r"^Ai?sota" + R1, v):
        return "10"
    if r1 != "n" and re.match(r"^Ai?no?" + C + "a", v):
        return "7"
    if re.match(r"^Ai?" + C + "o?[tTd][au]", v) or re.match(r"^Ai?[tdT*z]~[au]", v):
        return "8"
    if re.match(r"^Ai?" + C + "o" + C + "a" + C + "~$", v):
        return "9"
    if (v.startswith(">a") and r1 not in ROOT_HAMZA) or (v.startswith("|") and r1 in ROOT_HAMZA):
        return "4"
    if r1 != "t" and re.match(r"^ta" + C + "aA" + C, v):
        return "6"
    if r1 != "t" and re.match(r"^ta" + C + "a" + C + "~a", v):
        return "5"
    if re.match(r"^" + C + "aA" + C + "(?:a" + C + "|~|a[Yy])$", v):
        return "3"
    if re.match(r"^" + C + "a" + C + "~a" + C + "$", v) or re.match(r"^" + C + "u" + C + "~i" + C + "$", v) or \
            (re.match(r"^" + C + "a" + C + "~a[yY]?$", v) and root[1:2] != root[2:3]):
        return "2"
    return "1"


def noun_rules(root):
    R1 = r1_re(root)
    return [  # (features, pattern), first match wins: longer prefixes first
        ("ACT PCPL 10", r"^musota" + R1 + "(?:o?" + C + "i|iy" + C + "|i" + C + "~$)"),
        ("PASS PCPL 10", r"^musota" + R1 + "(?:o?" + C + "a|aA" + C + ")"),
        ("ACT PCPL 6", r"^muta" + C + "aA" + C + "i"),
        ("PASS PCPL 6", r"^muta" + C + "aA" + C + "a"),
        ("ACT PCPL 5", r"^muta" + C + "a" + C + "~i"),
        ("PASS PCPL 5", r"^muta" + C + "a" + C + "~a"),
        ("ACT PCPL 7", r"^muno?(?!t)" + C + "a" + C + "i"),
        ("PASS PCPL 7", r"^muno?(?!t)" + C + "a" + C + "a"),
        ("ACT PCPL 8", r"^mu" + C + "o?[tTd]a" + C + "i"),
        ("PASS PCPL 8", r"^mu" + C + "o?[tTd]a" + C + "a"),
        ("ACT PCPL 8", r"^mu[tTd]~a" + C + "i"),
        ("PASS PCPL 8", r"^mu[tTd]~a" + C + "a"),
        ("ACT PCPL 2", r"^mu" + C + "a" + C + "~i"),
        ("PASS PCPL 2", r"^mu" + C + "a" + C + "~a"),
        ("ACT PCPL 3", r"^mu" + C + "aA" + C + "i"),
        ("VN 3", r"^mu" + C + "aA" + C + "(?:a" + C + "ap|aAp)$"),
        ("PASS PCPL 3", r"^mu" + C + "aA" + C + "a" + C + "$"),
        ("ACT PCPL 9", r"^mu" + C + "o" + C + "a" + C + "~$"),
        ("ACT PCPL 4", r"^mu" + C + "o?" + C + "i"),
        ("PASS PCPL 4", r"^mu" + C + "o" + C + "a"),
        ("ACT PCPL 4", r"^mu" + C + "iy" + C + "$"),
        ("ACT PCPL 4", r"^mu" + C + "i" + C + "~$"),
        ("PASS PCPL 4", r"^mu" + C + "aA" + C + "$"),
        ("VN 10", r"^Ai?soti" + R1 + "o?" + C + "aA" + C),
        ("VN 7", r"^Ai?no?(?!t)" + C + "i" + C + "aA" + C),
        ("VN 8", r"^Ai?" + C + "o?[tTd]i" + C + "aA" + C),
        ("VN 8", r"^Ai?[tTd]~i" + C + "aA" + C),
        ("VN 9", r"^Ai?" + C + "o" + C + "i" + C + "aA" + C),
        ("VN 4", r"^<i" + C + "o?" + C + "aA" + C),
        ("VN 4", r"^<i" + C + "aA" + C + "ap$"),
        ("VN 2", r"^ta" + C + "o?" + C + "iy" + C),
        ("VN 2", r"^ta" + C + "o?" + C + "i[y}]ap$"),
        ("VN 5", r"^ta" + C + "a" + C + "~u" + C),
        ("VN 6", r"^ta" + C + "aA" + C + "u" + C),
        ("ACT PCPL 1", r"^" + C + "aA" + C + "(?:i" + C + "|~)$"),
        ("PASS PCPL 1", r"^ma" + C + "(?:o?" + C + "uw|iy|uw)" + C + "$"),
    ]


def derive(lemma_bw, root, pc):
    """(pos, features) for 07's Stem and 09's word_kind."""
    v = norm(lemma_bw)
    if pc == "V":
        f = verb_form(v, root)
        feats = ["STEM", "POS:V"] + ([f"({ROMAN[f]})"] if f in ROMAN else [])
        return "V", feats
    for tags, pat in noun_rules(root):
        if re.match(pat, v):
            *kind, form = tags.split(" ")
            feats = ["STEM", "POS:N"] + kind + ([f"({ROMAN[form]})"] if form in ROMAN else [])
            return "N", feats
    return "N", ["STEM", "POS:N"]


def summary(feats):
    """The features the rules use: the form, and VN/PCPL/ACT/PASS."""
    keep = [f for f in feats if f in ("VN", "PCPL", "PASS") or (f.startswith("(") and f[1:-1] in ROMAN.values())]
    return " ".join(sorted(keep))


def check(db):
    """Against QAC: verbs whose lemma is a perfect (QAC gives some as an imperfect), nouns whose lemma is singular
    and masculine (QAC gives some as the plural or feminine found)."""
    import sqlite3
    d = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    st, bad = Counter(), defaultdict(set)
    for lb, root, pos, feats, n in d.execute(
            "SELECT lemma_bw, root_bw, pos, features, count(*) FROM morph WHERE segment_type = 'STEM' AND "
            "root_bw IS NOT NULL AND root_bw <> '' AND pos IN ('V', 'N', 'ADJ') GROUP BY 1, 2, 3, 4"):
        f = [t for t in feats.split("|") if not (pos == "V" and t == "PASS")]
        v = norm(lb)
        if pos == "V" and (not re.search("(?:a|aY|aA)$", lb.replace("`", "").replace("^", ""))
                           or re.match("^(?:yu|ya|nu|>u|tu)", lb)):
            st["V", "skipped: not a perfect lemma"] += 1
            continue
        if pos != "V" and re.search("(?:ap|aAt|uwn|iyn|ayn|aAn)$", v):
            st["N", "skipped: plural, dual or feminine lemma"] += 1
            continue
        want = summary(f)
        cls = "V" if pos == "V" else "N"
        got = summary(derive(lb, root, cls)[1])
        if cls == "N" and want == "VN":
            st[cls, "Form I verbal noun (left plain)", "plain" if got == "" else "tagged"] += 1
            continue
        ok = got == want
        st[cls, "lemmas", "agree" if ok else "differ"] += 1
        st[cls, "uses", "agree" if ok else "differ"] += n
        if not ok:
            bad[cls, want or "-", got or "-"].add(f"{lb}[{root}]")
    for k in sorted(st):
        print(k, st[k])
    for k, v in sorted(bad.items(), key=lambda kv: -len(kv[1]))[:25]:
        print("differ", k, len(v), " ".join(sorted(v)[:8]))


if __name__ == "__main__":
    check(sys.argv[1])
