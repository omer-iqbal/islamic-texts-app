"""Where the print starts a new line inside a hadith: paragraphs.csv beside the Shamela copy (issue 78).

The user (2026-12-27): al-Tirmidhi's comments start new lines in the print (1322 among them), and our text
runs them on; mark them, after a scan check, in the volumes where the print does it. The scans of the
Halabi print (hadith-sources.md, "Numbers set apart, the gradings' lines ...") show, in vols 1, 3, 4 and 5,
each comment of the compiler on a new indented line, none run on: "wa fi al-bab 'an ..." and the grading
("hadha hadith hasan", "hadith X hadith hasan sahih", "hadith X hasan sahih"), each with "qala Abu Isa:"
or "qala:" before it in the print, or nothing; and "wa fi al-hadith qissa". A sentence that goes on with
the same comment ("wa Abu 'Ubayda lam yasma' min abihi") runs on, and is not marked.

Shamela's copy has dropped the print's "qala Abu Isa" nearly everywhere (3 left in the work), so the mark
is the comment's own first word: "wa fi al-bab 'an" (or "fi al-bab 'an" after "qala"; a bare "fi
al-bab" can be "at the door"); "wa fi al-hadith qissa"; "hadha" with an indefinite
"hadith" (not "hadha al-hadith"); or a bare "hadith" that starts a sentence (after a full stop, a colon or
"qala") with a grade ("hasan", "sahih", "gharib") within the next seven words. Where the copy keeps
"qala Abu Isa", or a "qala:" that starts a sentence, right before it, the mark moves back to that "qala"
(not in "kama qala: hadha hadith ...", where "qala" ends the sentence before). The words are hadith_db's
(h01.tokens on the copy's hadith text), so the positions are the ones the database and the app use. The
text is not changed: hadith_db copies the marks into hadith_paragraph and the app starts a paragraph at
each. 0.1 (2026-12-27) marked only "hadha hadith"; the phone check showed 1322 run on.

Usage (from the project root, after hadith_copy_tags.py)
    python code/pipeline/hadith_paragraphs.py [--replace]

Writes data/text/hadith/<collection>/<print>/shamela4/paragraphs.csv once (key, position, why); a
different file stops the script unless --replace (the user's yes).
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hadith_copy as hc  # noqa: E402
import hadith_copy_read as hr  # noqa: E402
import hadith_text as ht  # noqa: E402

VERSION = "0.2"
NAME = "paragraphs.csv"
COLUMNS = ["key", "position", "why"]
VOLUMES = {"tirmidhi": {1, 2, 3, 4, 5}}    # the volumes whose scans show the comments on new lines
MARKS = re.compile("[\u064b-\u0652\u0670\u0640]")
ALIFS = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627"})
HADHA = "\u0647\u0630\u0627"
HADITH = "\u062d\u062f\u064a\u062b"
QALA, ABU, ISA = "\u0642\u0627\u0644", "\u0627\u0628\u0648", "\u0639\u064a\u0633\u0649"
WA_FI, FI = "\u0648\u0641\u064a", "\u0641\u064a"
AL_BAB, AL_HADITH = "\u0627\u0644\u0628\u0627\u0628", "\u0627\u0644\u062d\u062f\u064a\u062b"
QISSA, AN = "\u0642\u0635\u0629", "\u0639\u0646"
GRADES = {"\u062d\u0633\u0646", "\u0635\u062d\u064a\u062d", "\u063a\u0631\u064a\u0628"}   # hasan, sahih, gharib
SENTENCE_END = re.compile("[.:\u061f?!]")


def letters(word: str) -> str:
    """A word's letters: no vowel marks or tatweel, one alif."""
    return MARKS.sub("", word).translate(ALIFS)


def comment_starts(words: list[str], posts: list[str] | None = None) -> list[tuple[int, str]]:
    """The positions (1-based) where a comment of the compiler starts in a hadith of these words (their
    print letters; posts: the punctuation after each word), with what starts it: "wa fi al-bab",
    "wa fi al-hadith qissa" or "grading" (see the module's doc). Never the first word."""
    w = [letters(x) for x in words]
    posts = posts or [""] * len(w)
    n = len(w)

    def grading_at(i: int) -> bool:
        if w[i] == HADHA:
            return i + 1 < n and w[i + 1].startswith(HADITH)
        if w[i] != HADITH or not (SENTENCE_END.search(posts[i - 1]) or w[i - 1] == QALA):
            return False
        return any(w[j] in GRADES for j in range(i + 2, min(i + 8, n)))

    out: list[tuple[int, str]] = []
    for i in range(1, n):
        if (w[i] == WA_FI or w[i] == FI and w[i - 1] == QALA) and w[i + 1:i + 3] == [AL_BAB, AN]:
            why = "wa fi al-bab"
        elif w[i] == WA_FI and i + 2 < n and w[i + 1] == AL_HADITH and w[i + 2] == QISSA:
            why = "wa fi al-hadith qissa"
        elif grading_at(i):
            why = "grading"
        else:
            continue
        if i >= 3 and w[i - 3:i] == [QALA, ABU, ISA]:
            at = i - 3
        elif w[i - 1] == QALA and i >= 2 and SENTENCE_END.search(posts[i - 2]):   # not "kama qala: ..."
            at = i - 1
        else:
            at = i
        if at > 0 and all(abs(p - (at + 1)) > 1 for p, _ in out):
            out.append((at + 1, why))
    return out


def grading_starts(words: list[str]) -> list[int]:
    """The positions of comment_starts alone (0.1's name)."""
    return [p for p, _ in comment_starts(words)]


def rows(coll: str, h01, root: Path = ht.HADITH_DIR, st: Counter | None = None) -> list[tuple]:
    """paragraphs.csv's rows for a collection: each comment's first word, in the volumes of VOLUMES."""
    _, _, units = hr.read(coll, hr.copy_files(coll, root))
    out = []
    for u in units:
        if u.vol not in VOLUMES.get(coll, set()):
            continue
        key = f"{coll}:{u.n}"
        tw = h01.tokens(u.text, coll, key, [], Counter())
        for p, why in comment_starts([w.core_print for w in tw], [w.post for w in tw]):
            out.append((key, p, why))
            if st is not None:
                st[f"marked: {why}: vol {u.vol}"] += 1
                st[f"marked: {why}"] += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--replace", action="store_true", help="replace a different file (only with the user's yes)")
    a = ap.parse_args()
    import h01_hadith_import as h01
    for coll in VOLUMES:
        st: Counter = Counter()
        out = rows(coll, h01, st=st)
        path = hc.print_dir(coll) / NAME
        print(f"## {coll}: paragraphs.csv {ht.write_once(path, ht.csv_text(COLUMNS, out), a.replace)}")
        for k, v in sorted(st.items()):
            print(f"- {k}: {v:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
