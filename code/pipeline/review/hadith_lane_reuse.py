"""How many hadith words could reuse a Quran word's Lane links (code/docs/lane-linking-guide.md).

Usage (from the project root):
    python -I code/pipeline/review/hadith_lane_reuse.py [--db PATH]

A hadith token (hadith_word.text) can take over a Quran word's analysis and Lane passages when
its whole vowelled form, clitics and case ending included, equals the form of a Quran word, and
the Quran gives that form only one analysis (lemma and root for each stem) and one set of
linked passages. Both sides are first brought to one spelling (Uthmani signs, hamza seats,
alif maqsura, the alif after tanween). Also counted: the same on letters only (no vowels),
which is what an unvowelled text could use, and how often a letters-only form is ambiguous.

Reads content.sqlite read-only. Output: ASCII, counts only.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lane_review_data import ascii_console, connect_ro, db_argument  # noqa: E402

MARKS = "[\u064B-\u0652]"
# KFGQPC's own vowel marks for a reading rule -> the plain mark a standard text writes
KFGQPC_MARKS = str.maketrans({
    "\u065E": "\u064C",   # dammatan before idgham or ikhfa
    "\u0657": "\u064F",   # inverted damma: the -hu of silah
    "\u0656": "\u0650",   # subscript alif: the -hi of silah
})


def norm(s: str, letters_only: bool = False) -> str:
    """A whole word in one spelling, Uthmani and standard alike."""
    s = unicodedata.normalize("NFD", s or "").strip()
    s = s.translate(KFGQPC_MARKS)
    s = re.sub("\u0640(" + MARKS + "*)[\u0654\u0655]", "\u0621\\1", s)                        # hamza on tatweel
    s = re.sub("[\u0627\u0648\u064A\u0649](" + MARKS + "*)[\u0654\u0655]", "\u0621\\1", s)    # hamza seats
    s = re.sub("[\u0640\u06D6-\u06ED]", "", s).replace("\u0671", "\u0627")                     # tatweel, Quran signs, wasl
    s = re.sub("(?<=.)\u0627\u0653(?=" + MARKS + "*(?:\u0621|.[\u064B-\u0650]*\u0651))", "\u0627", s)  # madd sign
    s = s.replace("\u0627\u0653", "\u0621\u064E\u0627").replace("\u0653", "")                  # alif madda
    s = re.sub("\u0648(?!" + MARKS + "*\u064E)(" + MARKS + "*)\u0670", "\\1\u064E\u0627", s)   # salaat written with waw
    s = re.sub("\u0649(" + MARKS + "*)\u0670", "\u0649\\1", s)                                 # small alif on maqsura
    s = s.replace("\u0670", "\u064E\u0627").replace("\u0652", "")                              # small alif, sukun
    s = unicodedata.normalize("NFD", unicodedata.normalize("NFC", s))
    s = re.sub("\u064E+", "\u064E", s).replace("\u0627\u0627", "\u0627").replace("\u0649", "\u064A")
    s = re.sub("\u064B\u0627$", "\u064B", s)                                                  # -an with or without alif
    if letters_only:
        s = re.sub(MARKS, "", s)
    return s


def defective(s: str) -> str:
    """norm() of a Quran word with each dagger alif after a vowel mark left out: the long a that
    standard spelling does not write in a few function words (haadhaa, dhaalika, haadhihi,
    laakin, ulaa'ika). h02 uses it only for words whose stems are all particles, pronouns or
    demonstratives, and only where the result is no Quran word's own form."""
    return norm(re.sub("(?<=[\u064B-\u0652])\u0670", "", unicodedata.normalize("NFD", s or "")))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    db_argument(ap)
    a = ap.parse_args()
    ascii_console()
    con = connect_ro(a.db)
    stem_of = defaultdict(list)
    for k, n, lb, r in con.execute("SELECT word_key, segment_no, lemma_bw, root_bw FROM morph WHERE segment_type = 'STEM'"):
        stem_of[k].append((n, lb, r))
    links = defaultdict(set)
    for k, n, sid in con.execute("SELECT word_key, segment_no, segment_id FROM lane_word_link"):
        links[(k, n)].add(sid)
    form_an, form_lk, let_an = defaultdict(set), defaultdict(set), defaultdict(set)
    for k, text in con.execute("SELECT key, text FROM word WHERE kind = 'word'"):
        st = sorted(stem_of.get(k, []))
        an = tuple((lb, r) for _, lb, r in st)
        form_an[norm(text)].add(an)
        form_lk[norm(text)].add(tuple(frozenset(links.get((k, n), ())) for n, _, _ in st))
        let_an[norm(text, True)].add(an)
    print(f"Quran: {len(form_an):,} distinct vowelled forms, {sum(len(v) == 1 for v in form_an.values()):,} with one analysis, "
          f"{sum(len(v) == 1 for v in form_lk.values()):,} with one set of linked passages")
    print(f"       {len(let_an):,} distinct letter forms, {sum(len(v) == 1 for v in let_an.values()):,} with one analysis")
    tok, found = Counter(), set()
    for text, vf in con.execute("SELECT text, vowels_from FROM hadith_word"):
        f, l = norm(text), norm(text, True)
        for g in ("all", vf or "-"):
            tok[(g, "tokens")] += 1
            if f in form_an:
                tok[(g, "vowelled form is a Quran form")] += 1
                if len(form_an[f]) == 1 and len(form_lk[f]) == 1:
                    tok[(g, "... with one analysis and one link set")] += 1
                    if any(s for lk in form_lk[f] for s in lk):
                        tok[(g, "... which has a Lane passage")] += 1
            if l in let_an:
                tok[(g, "letters are a Quran letter form")] += 1
                if len(let_an[l]) == 1:
                    tok[(g, "... with one analysis")] += 1
        if f in form_an:
            found.add(f)
    con.close()
    groups = sorted({g for g, _ in tok}, key=lambda g: (g != "all", g))
    for g in groups:
        total = tok[(g, "tokens")]
        print(f"\nhadith tokens, vowels from {g}: {total:,}")
        for kind in ("vowelled form is a Quran form", "... with one analysis and one link set", "... which has a Lane passage",
                     "letters are a Quran letter form", "... with one analysis"):
            print(f"  {kind:42} {tok[(g, kind)]:9,} ({100 * tok[(g, kind)] / total:5.1f}%)")
    print(f"\ndistinct hadith vowelled forms that are Quran forms: {len(found):,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
