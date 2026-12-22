"""The word-form index: every analysed hadith word, by its spelling, so that the app can look up a
word of a text that has no analysis of its own (the tafsirs, Fath al-Bari, Lisan) when the reader
taps it. Called by app_bundle.py after pack_hadith; reads and writes the packed hadith.sqlite.

    word_form(kind, form, analyses)   kind 'v': the whole word as written, with its vowels;
                                      kind 'b': the whole word, bare (bare() below);
                                      kind 's': a stem alone, bare (the word's STEM segment);
                                      analyses: hadith_analysis ids with the times each was
                                      given to the form, "id*n id*n", most often first, at
                                      most MAX_ANALYSES.

Nothing here reads or stores the texts being looked up: the app peels and matches a tapped word
at the moment it is tapped (lib/src/lookup.dart). The two spellings below must stay the same as
the app's (normalized and bare in lookup.dart); the tests of both check the same cases.
"""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

MAX_ANALYSES = 8

# Marks dropped from a bare form: the vowels, shadda, sukun, the dagger alif, tatweel, the madda
# and hamza marks written above or below, and the Quran's small high signs.
_DROP = dict.fromkeys([*range(0x064B, 0x0656), 0x0670, 0x0640, 0x06E1, 0x06E5, 0x06E6], None)
# An alif or ya with a combining madda or hamza mark, as one letter.
_COMPOSE = [("\u0627\u0653", "\u0622"), ("\u0627\u0654", "\u0623"), ("\u0627\u0655", "\u0625"),
            ("\u0648\u0654", "\u0624"), ("\u064A\u0654", "\u0626")]
_ALIFS = dict.fromkeys(map(ord, "\u0622\u0623\u0625\u0671"), "\u0627")


def normalized(word: str) -> str:
    """The word with its vowels, spelled one way: no tatweel, wasla alif as alif, alif maqsura as
    ya, a letter with a combining madda or hamza as the one letter."""
    w = word.replace("\u0640", "").replace("\u0671", "\u0627").replace("\u0649", "\u064A")
    for a, b in _COMPOSE:
        w = w.replace(a, b)
    return w


def bare(word: str) -> str:
    """The letters alone: no vowels or marks, every alif with hamza or madda as a plain alif,
    alif maqsura as ya."""
    return normalized(word).translate(_DROP).translate(_ALIFS)


def _pack(c: Counter) -> str:
    return " ".join(f"{a}*{n}" for a, n in sorted(c.items(), key=lambda x: (-x[1], x[0]))[:MAX_ANALYSES])


def build(hadith_db: Path) -> dict[str, int]:
    """Add word_form to the packed hadith.sqlite; returns its counts by kind."""
    con = sqlite3.connect(hadith_db)
    try:
        forms: dict[tuple[str, str], Counter] = defaultdict(Counter)
        stems: dict[int, set[str]] = {}
        for aid, segs in con.execute("SELECT id, segments FROM hadith_analysis"):
            stems[aid] = {bare(f[2]) for f in (s.split("\t") for s in segs.split("\n")) if f[0] == "STEM"}
        for (words,) in con.execute("SELECT words FROM hadith_text"):
            for line in words.split("\n"):
                f = line.split("\t")
                if len(f) < 5 or not f[4]:
                    continue
                a = int(f[4])
                forms[("v", normalized(f[0]))][a] += 1
                forms[("b", bare(f[0]))][a] += 1
                for s in stems[a]:
                    if s:
                        forms[("s", s)][a] += 1
        con.execute("CREATE TABLE word_form (kind TEXT NOT NULL, form TEXT NOT NULL, analyses TEXT NOT NULL, "
                    "PRIMARY KEY (kind, form)) WITHOUT ROWID")
        con.executemany("INSERT INTO word_form VALUES (?, ?, ?)",
                        ((k, f, _pack(c)) for (k, f), c in sorted(forms.items()) if f))
        con.commit()
        con.execute("VACUUM")
    finally:
        con.close()
    by_kind = Counter(k for k, f in forms if f)
    return {f"hadith.word_form.{k}": by_kind[k] for k in "vbs"}
