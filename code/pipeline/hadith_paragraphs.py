"""Where the print starts a new line inside a hadith: paragraphs.csv beside the Shamela copy (issue 78).

The user (2026-12-27): al-Tirmidhi's grading ("hadha hadith hasan ...") starts a new line in the print, and
our text runs it on; mark it, after a scan check, in the volumes where the print does it. The scans of the
Halabi print (hadith-sources.md, "Issue 78: numbers the print sets apart, and the gradings' new lines")
show every grading on a new line or paragraph, none run on, in the volumes of VOLUMES.

The mark is the first word of each grading: "hadha" followed by an indefinite "hadith" (not "hadha
al-hadith"), or "qala" of "qala Abu Isa" right before it. The words are hadith_db's (h01.tokens on the
copy's hadith text), so the positions are the ones the database and the app use. The text is not
changed: hadith_db copies the marks into hadith_paragraph and the app starts a paragraph at each.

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

VERSION = "0.1"
NAME = "paragraphs.csv"
COLUMNS = ["key", "position", "why"]
VOLUMES = {"tirmidhi": {1, 2, 3, 4, 5}}    # the volumes whose scans show the gradings on new lines
MARKS = re.compile("[\u064b-\u0652\u0670\u0640]")
ALIFS = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627"})
HADHA = "\u0647\u0630\u0627"
HADITH = "\u062d\u062f\u064a\u062b"
QALA, ABU, ISA = "\u0642\u0627\u0644", "\u0627\u0628\u0648", "\u0639\u064a\u0633\u0649"


def letters(word: str) -> str:
    """A word's letters: no vowel marks or tatweel, one alif."""
    return MARKS.sub("", word).translate(ALIFS)


def grading_starts(words: list[str]) -> list[int]:
    """The positions (1-based) where a grading starts in a hadith of these words (their print letters):
    "hadha" + an indefinite "hadith...", moved back to "qala" when "qala Abu Isa" stands right before it.
    Never the first word."""
    w = [letters(x) for x in words]
    out = []
    for i in range(1, len(w) - 1):
        if w[i] == HADHA and w[i + 1].startswith(HADITH):
            at = i - 3 if i >= 3 and w[i - 3:i] == [QALA, ABU, ISA] else i
            if at > 0 and (not out or out[-1] != at + 1):
                out.append(at + 1)
    return out


def rows(coll: str, h01, root: Path = ht.HADITH_DIR, st: Counter | None = None) -> list[tuple]:
    """paragraphs.csv's rows for a collection: each grading's first word, in the volumes of VOLUMES."""
    _, _, units = hr.read(coll, hr.copy_files(coll, root))
    out = []
    for u in units:
        if u.vol not in VOLUMES.get(coll, set()):
            continue
        key = f"{coll}:{u.n}"
        ws = [w.core_print for w in h01.tokens(u.text, coll, key, [], Counter())]
        for p in grading_starts(ws):
            out.append((key, p, "grading"))
            if st is not None:
                st[f"gradings marked: vol {u.vol}"] += 1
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
