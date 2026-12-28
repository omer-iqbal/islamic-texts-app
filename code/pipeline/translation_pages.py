"""The page of a translation's print on which each ayah starts (the user, 2026-12-27; code/docs/translation-editions.md).

    data/text/quran-pages/<edition_id>.csv      at ("2:255"), page (the number printed on the page)

Written once, by the script that reads the print (15 and 16, with --init). After that only the user's corrections
change them: a page is checked with the verse and corrected in the app, and apply_edits.py writes it here. 14_text.py copies the files into the table quran_translation_page; the app shows the page beside
the translator's name. The links to the scans will use it.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

FOLDER = "quran-pages"
FIELDS = ["at", "page"]
TABLE = """CREATE TABLE quran_translation_page (
    edition_id TEXT NOT NULL,
    surah_no   INTEGER NOT NULL,
    ayah_no    INTEGER NOT NULL,
    page       INTEGER NOT NULL,       -- of the edition's print, where the ayah's translation starts
    PRIMARY KEY (edition_id, surah_no, ayah_no)) WITHOUT ROWID"""

Pages = dict[tuple[int, int], int]      # (surah, ayah): page


def write_new(root: Path, edition: str, pages: Pages) -> str:
    """The edition's file, if it has none. A file that is there is never changed."""
    path = root / FOLDER / f"{edition}.csv"
    if path.exists():
        same = read(path)[0] == pages
        return "nothing, it is there" if same else "NOTHING: the file that is there has other pages"
    write(root, edition, pages)
    return f"{len(pages):,} pages"


def write(root: Path, edition: str, pages: Pages) -> None:
    """The edition's file, with these pages."""
    path = root / FOLDER / f"{edition}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FIELDS)
        w.writerows((f"{s}:{a}", p) for (s, a), p in sorted(pages.items()))


def read(path: Path) -> tuple[Pages, list[str]]:
    """The pages of one edition, and what is wrong in the file."""
    pages: Pages = {}
    errors, last = [], 0
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != FIELDS:
            return {}, [f"{path.name}: the columns must be {', '.join(FIELDS)}"]
        for i, r in enumerate(rows, 2):
            m = re.fullmatch(r"(\d+):(\d+)", r["at"] or "")
            if not m or not re.fullmatch(r"[1-9]\d*", r["page"] or ""):
                errors.append(f"{path.name} line {i}: needs an ayah and a page")
                continue
            at, page = (int(m[1]), int(m[2])), int(r["page"])
            if at in pages or (pages and at < next(reversed(pages))) or page < last:
                errors.append(f"{path.name} line {i}: {r['at']} is out of order")
            pages[at], last = page, page
    return pages, errors


def read_all(root: Path, ayahs: dict[str, set[tuple[int, int]]]) -> tuple[dict[str, Pages], list[str]]:
    """Every edition's pages. [ayahs]: the ayahs each edition of data/text/ has; a file must have the same."""
    out, errors = {}, []
    for path in sorted((root / FOLDER).glob("*")):
        if path.suffix != ".csv" or path.stem not in ayahs:
            errors.append(f"{FOLDER}/{path.name}: not a file of an edition")
            continue
        out[path.stem], wrong = read(path)
        errors += wrong
        if not wrong and (other := set(out[path.stem]) ^ ayahs[path.stem]):
            s, a = min(other)
            errors.append(f"{FOLDER}/{path.name}: {len(other)} ayahs are not the edition's, first {s}:{a}")
    return out, errors
