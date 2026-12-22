"""Break down where fawazahmed0 and Sanadset disagree on vowel marks (plan 9.2).

Usage (from the project root):
    python code/pipeline/hadith_vowel_check.py

Pairs each Sanadset hadith with its fawazahmed0 hadith by content (similarity
>= 0.9), lines up their words by letters, and for every word with the same
letters compares the marks letter by letter. Each difference is classified:

* missing: one side marks a letter, the other leaves it bare (style of
  vowelling), by where it sits: case ending (last letter), sukun on a long
  vowel letter, fatha before alif, lam of the article, the letter after the
  article (shadda of a sun letter), first letter, other;
* conflict: both mark the letter, differently: case ending vs inside the word
  (inside the word can change the reading, e.g. active vs passive);
* known conventions (not reading differences), counted apart: a connecting
  vowel before alif wasla vs pausal sukun, tanween dropped on a name before
  ibn, wa-huwa vs wahwa, al-Musayyib vs al-Musayyab;
* hamza / alif form: the letters agree only after folding (e.g. alif with or
  without hamza), counted separately.

Output rules: counts and code points only, no source text.
Report: output/reports/hadith_vowel_check.md
"""

from __future__ import annotations

import difflib
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_script  # noqa: E402

chk = load_script("hadith_sources_check.py")
pc = load_script("hadith_print_check.py")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORT = PROJECT_ROOT / "output" / "reports" / "hadith_vowel_check.md"

ALIF, WAW, YA, MAQSURA, LAM = "\u0627", "\u0648", "\u064a", "\u0649", "\u0644"
ALIF_WASLA = "\u0671"
FATHA, DAMMA, KASRA, SUKUN, SHADDA = "\u064e", "\u064f", "\u0650", "\u0652", "\u0651"
TANWEEN = {"\u064b", "\u064c", "\u064d"}
NAMES = {"\u064b": "an", "\u064c": "un", "\u064d": "in", FATHA: "a", DAMMA: "u", KASRA: "i", SUKUN: "o", SHADDA: "~"}


def units(word: str) -> list[tuple[str, frozenset]]:
    """[(base character, set of marks on it)] for the Arabic letters of a word."""
    out: list[list] = []
    for c in unicodedata.normalize("NFC", word):
        if c in NAMES:
            if out:
                out[-1][1].add(c)
        elif "\u0621" <= c <= "\u064a" or c == ALIF_WASLA:
            out.append([c, set()])
    return [(b, frozenset(m)) for b, m in out]


def mk(m: frozenset) -> str:
    return "".join(sorted(NAMES[c] for c in m)) or "-"


def position(u: list, i: int) -> str:
    n = len(u)
    last = n - 1
    # a final alif or alif maqsura after tanween/fatha carries no case vowel itself
    if n > 1 and u[last][0] in (ALIF, MAQSURA) and not u[last][1]:
        last -= 1
    if i == last:
        return "case ending"
    b = u[i][0]
    if b in (ALIF, WAW, YA, MAQSURA) and i > 0:
        return "long vowel letter"
    if i + 1 < n and u[i + 1][0] == ALIF:
        return "before alif"
    if i == 1 and u[0][0] in (ALIF, ALIF_WASLA) and b == LAM:
        return "lam of article"
    if i == 2 and u[0][0] in (ALIF, ALIF_WASLA) and u[1][0] == LAM:
        return "after article"
    if i == 0:
        return "first letter"
    return "other"


HA, FA, BA, NUN = "\u0647", "\u0641", "\u0628", "\u0646"
SHORT = {FATHA, DAMMA, KASRA}
# Sa'id ibn al-Musayyib / al-Musayyab: a name with two accepted readings
MUSAYYAB = [ALIF, LAM, "\u0645", "\u0633", YA, BA]


def convention(pos: str, ua: list, p: int, ma: frozenset, mb: frozenset, next_letters: str | None) -> str | None:
    """Name the known writing convention behind a conflict, or None."""
    bases = [b for b, _ in ua]
    if pos == "case ending":
        # connecting vowel before alif wasla / the article: one side pausal sukun
        if next_letters and next_letters[0] in (ALIF, ALIF_WASLA) and (
                (ma == {SUKUN} and mb <= SHORT) or (mb == {SUKUN} and ma <= SHORT)):
            return "connecting vowel before wasla"
        # tanween dropped on a name followed by ibn (narrator chains)
        if next_letters in (BA + NUN, ALIF + BA + NUN) and ((ma & TANWEEN) or (mb & TANWEEN)):
            return "tanween before ibn"
    if len(bases) == 3 and bases[0] in (WAW, FA) and bases[1] == HA and bases[2] in (WAW, YA) and p == 1:
        return "wa-huwa / wahwa"
    if bases == MUSAYYAB and p == 4:
        return "al-Musayyib / al-Musayyab"
    return None


def main() -> None:
    raw = PROJECT_ROOT / "data" / "raw"
    out = ["# Vowel disagreements: fawazahmed0 vs Sanadset (counts only)", ""]

    def emit(s: str = "") -> None:
        print(s)
        out.append(s)

    sanad = pc.load_sanadset(raw)
    for coll in ("bukhari", "muslim"):
        fz = [(chk.num_key(h["hadithnumber"]), h["text"]) for h in chk.load_fawaz(raw, f"ara-{coll}") if h["text"].strip()]
        fzd = dict(fz)
        src = [(str(i), t) for i, (_, t) in enumerate(sanad[coll])]
        res = chk.align(src, fz)
        pairs = [(sanad[coll][int(k)][1], fzd[b]) for k, b, s in res if b is not None and s >= 0.9]
        words = Counter()
        missing = Counter()      # position -> count of letters (which side has the mark)
        conflict = Counter()     # position -> count
        conflict_kinds = Counter()
        per_word = Counter()
        convention_count = Counter()
        inside_words: set[str] = set()
        for st, ft in pairs:
            ta, tb = chk.tokens(st), chk.tokens(ft)
            la, lb = [chk.letters(w) for w in ta], [chk.letters(w) for w in tb]
            for i, j, n in difflib.SequenceMatcher(None, la, lb, autojunk=False).get_matching_blocks():
                for k in range(n):
                    ua, ub = units(ta[i + k]), units(tb[j + k])
                    nxt = lb[j + k + 1] if j + k + 1 < len(lb) else None
                    words["same letters"] += 1
                    if [b for b, _ in ua] != [b for b, _ in ub]:
                        words["hamza / alif / ya form differs"] += 1
                        if len(ua) != len(ub):
                            words["  of which different length (not compared)"] += 1
                            continue
                    if not any(m for _, m in ua) or not any(m for _, m in ub):
                        words["one side unmarked (not compared)"] += 1
                        continue
                    kinds = set()
                    for p in range(len(ua)):
                        ma, mb = ua[p][1], ub[p][1]
                        if ma == mb:
                            continue
                        pos = position(ua, p)
                        if not ma or not mb:
                            missing[(pos, "only Sanadset" if ma else "only fawaz")] += 1
                            kinds.add("missing")
                        elif ma < mb or mb < ma:
                            # e.g. shadda+fatha vs fatha: one side adds a mark
                            missing[(pos, f"subset {mk(ma)} / {mk(mb)}")] += 1
                            kinds.add("missing")
                        elif (conv := convention(pos, ua, p, ma, mb, nxt)):
                            convention_count[conv] += 1
                            kinds.add("convention")
                        else:
                            conflict[pos] += 1
                            if pos != "case ending":
                                inside_words.add(la[i + k])
                            conflict_kinds[(pos if pos == "case ending" else "inside word", mk(ma), mk(mb))] += 1
                            kinds.add("conflict end" if pos == "case ending" else "conflict inside")
                    if not kinds:
                        per_word["identical marks"] += 1
                    elif "conflict inside" in kinds:
                        per_word["conflict inside the word"] += 1
                    elif "conflict end" in kinds:
                        per_word["conflict only in the case ending (+ maybe missing marks)"] += 1
                    elif "convention" in kinds:
                        per_word["known convention (+ maybe missing marks)"] += 1
                    else:
                        per_word["only missing marks (style)"] += 1
        emit(f"## {coll}")
        emit(f"- hadith pairs (similarity >= 0.9): {len(pairs)}")
        emit(f"- words: {dict(words)}")
        tot = sum(per_word.values())
        emit(f"- compared words ({tot}):")
        for k, v in per_word.most_common():
            emit(f"  - {k}: {v} ({v / tot:.3f})")
        emit("- letters marked on one side only, by position (Sanadset / fawaz):")
        for (pos, side), v in sorted(missing.items(), key=lambda x: -x[1])[:24]:
            emit(f"  - {pos}, {side}: {v}")
        emit(f"- conflicts explained by a known convention: {dict(convention_count.most_common())}")
        emit(f"- remaining conflicting letters by position: {dict(conflict.most_common())}; distinct words (letters) with an inside-word conflict: {len(inside_words)}")
        emit("- most frequent conflicts (where, Sanadset marks, fawaz marks):")
        for (pos, a, b), v in conflict_kinds.most_common(20):
            emit(f"  - {pos}: {a} vs {b}: {v}")
        emit("")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"report: {REPORT.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
