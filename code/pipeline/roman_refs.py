"""The surahs' numbers in Yusuf Ali's notes, in Roman numerals as the print of 1938 has them (the user, 2026-12-27).

The typed notes are a later revision's: "2:255" where the print has "ii. 255". The table lists, note by note, the
references that the scan of 1938 has at the same words with the same verse number; only these change. The others keep
their digits: references that the revisers added, verses that the print numbers otherwise, and places that the machine's
reading of the scan does not settle. The verse number is never changed. code/docs/translation-editions.md.

    data/overrides/yusuf_ali_1938_references.csv    ayah, note, typed ("2:255"), print ("ii. 255")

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
REFERENCE = re.compile(r"(?<![\d:])(\d{1,3}):(\d{1,3})(?![\d:])")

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


def read(table: Path = TABLE) -> Refs:
    refs: Refs = {}
    with table.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if not REFERENCE.fullmatch(r["typed"]) or not 1 <= int(r["typed"].split(":")[0]) <= 114 or r["print"] != printed(r["typed"]):
                raise ValueError(f"{table.name}: {r['ayah']} note {r['note']}: {r['typed']} is not {r['print']}")
            refs.setdefault((r["ayah"], r["note"]), {})[r["typed"]] = r["print"]
    return refs


def restyle(text: str, note: dict[str, str]) -> str:
    """A note's text with its listed references as printed."""
    return REFERENCE.sub(lambda m: note.get(m[0], m[0]), text)
