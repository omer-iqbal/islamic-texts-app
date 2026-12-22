"""The hadith key map: every hadith key with its place in the print, its printed numbers and
a fingerprint of its letters (audit M5, 2026-12-22).

The keys muslim:N and malik:N follow the order of the print, and the commentaries link to
them (data/text/hadith-commentary). A parser change could shift them without an error; the
map is committed so that it cannot. h01 builds the map from its parse and stops before it
writes anything if the map differs from the committed one; hc_db can check the database
against the same file (check_db).

    data/text/hadith-keys.csv
        key           bukhari:1, muslim:1, ...
        vol, page     where the hadith starts in the print (empty: unknown)
        print_number  the number as printed (Bukhari, the Sunan: = the key; Muslim: in-book)
        abd_al_baqi   Muslim's Abd al-Baqi number, as printed
        letters       the number of Arabic letters (U+0621..U+064A) in the print's text
        head          the first 8 hex digits of SHA-1 over its first 30 letters
        fingerprint   the first 8 hex digits of SHA-1 over all its letters

No text is stored: the letters are counted and hashed, never written. A change is accepted
only by rewriting the file (h01 --update-key-map) after the differences have been seen and
explained in the commit.

Usage (from the project root): check the database against the map
    .venv\\Scripts\\python.exe -I code/pipeline/hadith_keys.py [--db PATH]
"""

from __future__ import annotations

import csv
import hashlib
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

KEY_MAP = common.PROJECT_ROOT / "data" / "text" / "hadith-keys.csv"
COLUMNS = ["key", "vol", "page", "print_number", "abd_al_baqi", "letters", "head", "fingerprint"]
HEAD = 30


def letters(text: str) -> str:
    return "".join(c for c in text if "\u0621" <= c <= "\u064a")


def _sha(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]


def entry(key: str, vol, page, print_number, abd_al_baqi, text_print: str) -> dict[str, str]:
    """One row of the map."""
    lt = letters(text_print)
    blank = lambda v: "" if v is None else str(v)  # noqa: E731
    return {"key": key, "vol": blank(vol), "page": blank(page), "print_number": blank(print_number),
            "abd_al_baqi": blank(abd_al_baqi), "letters": str(len(lt)), "head": _sha(lt[:HEAD]),
            "fingerprint": _sha(lt)}


def _sort_key(key: str) -> tuple:
    coll, _, n = key.partition(":")
    return (coll, int(n) if n.isdigit() else 0, n)


def write(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: _sort_key(r["key"])))


def read(path: Path = KEY_MAP) -> dict[str, dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return {r["key"]: r for r in csv.DictReader(f)}


def compare(old: dict[str, dict[str, str]], new: dict[str, dict[str, str]]) -> list[tuple[str, str]]:
    """[(key, what differs)]: 'missing' (in the map, not built), 'new' (built, not in the map),
    'moved' (head and letter count both differ: another hadith under this key), else the
    columns that differ, joined by '+'. Empty when the two agree."""
    out = []
    for k in sorted(set(old) | set(new), key=_sort_key):
        a, b = old.get(k), new.get(k)
        if b is None:
            out.append((k, "missing"))
        elif a is None:
            out.append((k, "new"))
        else:
            cols = [c for c in COLUMNS[1:] if (a.get(c) or "") != (b.get(c) or "")]
            if not cols:
                continue
            out.append((k, "moved" if {"head", "letters"} <= set(cols) else "+".join(cols)))
    return out


def summary(diffs: list[tuple[str, str]]) -> Counter:
    """Counts by collection and kind, for the report and the console."""
    return Counter(f"{k.split(':')[0]}: {kind}" for k, kind in diffs)


def from_db(con: sqlite3.Connection) -> dict[str, dict[str, str]]:
    """The map as the database has it (the hadith and hadith_ref tables h01 writes)."""
    refs: dict[tuple[str, str], str] = {}
    for k, scheme, value in con.execute(
            "SELECT hadith_key, scheme, value FROM hadith_ref WHERE scheme IN ('print_number', 'abd_al_baqi')"):
        refs.setdefault((k, scheme), value)
    return {k: entry(k, vol, page, refs.get((k, "print_number")), refs.get((k, "abd_al_baqi")), tp)
            for k, vol, page, tp in con.execute("SELECT key, vol, page, text_print FROM hadith")}


def check_db(con: sqlite3.Connection, path: Path = KEY_MAP) -> list[tuple[str, str]]:
    """The differences between the database's hadith and the committed map (empty: they agree)."""
    return compare(read(path), from_db(con))


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", type=Path, default=common.CONTENT_DB)
    ap.add_argument("--write", action="store_true",
                    help="write the map from the database (first time only; h01 --update-key-map after that)")
    a = ap.parse_args()
    con = sqlite3.connect(a.db)
    try:
        if a.write:
            rows = from_db(con)
            write(KEY_MAP, list(rows.values()))
            print(f"key map written: {len(rows):,} keys")
            return 0
        diffs = check_db(con)
    finally:
        con.close()
    for k, v in sorted(summary(diffs).items()):
        print(f"- {k}: {v:,}")
    print("key map: the database agrees" if not diffs else f"key map: {len(diffs):,} keys differ")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
