"""The references in Yusuf Ali's notes as the print of 1938 has them (the user, 2026-12-27).

The typed notes are a later revision's: "2:255" where the print has "ii. 255", "Matt. 5:17" for "Matt. v. 17". The table
lists, note by note, the references that the scan of 1938 has at the same words; only these change. The others keep their
digits: references that the revisers added, and places that the machine's reading of the scan does not settle.
code/docs/translation-editions.md.

    data/overrides/yusuf_ali_1938_references.csv    ayah, note, typed ("2:255"), print ("ii. 255")

The print numbers the verses of surah 5 otherwise: its v. 85 is 5:82. There the note keeps both, in the markup agreed for
references: "[v. 85](quran:5:82)", the print's words and then the verse that the typed copy names. Such a row can cover
several verses ("5:94-96").

Used by 16_yusuf_ali_1934.py (the import) and apply_edits.py (an edit begun before the change).
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import common

EDITION = "en.yusuf-ali-commentary-1938"
TABLE = common.OVERRIDES_DIR / "yusuf_ali_1938_references.csv"
FIELDS = ["ayah", "note", "typed", "print"]
REFERENCE = re.compile(r"(?<![\d:])(\d{1,3}):(\d{1,3})(?![\d:])(-\d{1,3}(?![\d:]))?")
CHAPTERS = 150      # the Psalms; a surah is at most 114

Refs = dict[tuple[str, str], dict[str, str]]    # (ayah, note): typed -> print


def roman(n: int) -> str:
    out = ""
    for value, sign in ((100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= value:
            out, n = out + sign, n - value
    return out


def printed(typed: str) -> str:
    """'2:255' as the print writes it."""
    surah, ayah = typed.split(":")
    return f"{roman(int(surah))}. {ayah}"


def fits(typed: str, print_: str) -> bool:
    """Whether [print_] is [typed] as the print writes it, or the print's other verse with the typed address."""
    m = REFERENCE.fullmatch(typed)
    if not m or not 1 <= int(m[1]) <= CHAPTERS:
        return False
    other = rf"\[{roman(int(m[1]))}\. \d{{1,3}}(-\d{{1,3}})?\]\(quran:{re.escape(typed)}\)"
    return (print_ == printed(typed) and not m[3]) or (int(m[1]) <= 114 and re.fullmatch(other, print_) is not None)


def read(table: Path = TABLE) -> Refs:
    refs: Refs = {}
    with table.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if not fits(r["typed"], r["print"]):
                raise ValueError(f"{table.name}: {r['ayah']} note {r['note']}: {r['typed']} is not {r['print']}")
            refs.setdefault((r["ayah"], r["note"]), {})[r["typed"]] = r["print"]
    return refs


def found(text: str) -> set[str]:
    """The references of a note, each with and without the end of its range."""
    return {x for m in REFERENCE.finditer(text) for x in (m[0], f"{m[1]}:{m[2]}")}


def restyle(text: str, note: dict[str, str]) -> str:
    """A note's text with its listed references as printed."""
    def one(m: re.Match) -> str:
        if m[0] in note:
            return note[m[0]]
        start = f"{m[1]}:{m[2]}"
        return note[start] + (m[3] or "") if start in note else m[0]
    return REFERENCE.sub(one, text)
