"""The pages of a translation's print on which each ayah stands (the user, 2026-12-27; code/docs/translation-editions.md).

    data/text/quran-pages/<edition_id>.csv         at ("2:255"), page (the number printed on the page, "890"; or
                                                   "890-891" for an ayah that goes on to a later page: page_spans.py)
    data/text/quran-note-pages/<edition_id>.csv    at, note ("298"), page: the same for the translation's notes

Written once, by the script that reads the print (15 to 18, with --init). After that only the user's corrections
change them: a page is checked with the verse and corrected in the app, and apply_edits.py writes it here. 14_text.py
copies the files into the tables quran_translation_page and quran_note_page; the app shows the page beside the
translator's name. The links to the scans will use it.

Every ayah has a page. A note may have none: one that the user added in the app, until its page is typed in too.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from page_spans import Span, parse

FOLDER = "quran-pages"
FIELDS = ["at", "page"]
TABLE = """CREATE TABLE quran_translation_page (
    edition_id TEXT NOT NULL,
    surah_no   INTEGER NOT NULL,
    ayah_no    INTEGER NOT NULL,
    page       INTEGER NOT NULL,       -- of the edition's print, where the ayah's translation starts
    last_page  INTEGER NOT NULL,       -- where it ends
    PRIMARY KEY (edition_id, surah_no, ayah_no)) WITHOUT ROWID"""

NOTE_FOLDER = "quran-note-pages"
NOTE_FIELDS = ["at", "note", "page"]
NOTE_TABLE = """CREATE TABLE quran_note_page (
    edition_id TEXT NOT NULL,          -- the edition that has the note
    surah_no   INTEGER NOT NULL,
    ayah_no    INTEGER NOT NULL,
    note_no    TEXT NOT NULL,          -- quran_commentary.note_no
    page       INTEGER NOT NULL,       -- of the edition's print, where the note starts
    last_page  INTEGER NOT NULL,       -- where it ends
    PRIMARY KEY (edition_id, surah_no, ayah_no, note_no)) WITHOUT ROWID"""

Pages = dict[tuple[int, int], Span]     # (surah, ayah): its pages
NoteKey = tuple[int, int, str]          # surah, ayah, the note's number
NotePages = dict[NoteKey, Span]


def starts(pages: dict) -> dict:
    """The page on which each passage starts."""
    return {k: p.first for k, p in pages.items()}


def write_new(root: Path, edition: str, pages: Pages) -> str:
    """The edition's file, if it has none. A file that is there is never changed."""
    path = root / FOLDER / f"{edition}.csv"
    if path.exists():
        return "nothing, it is there" if read(path)[0] == pages else "NOTHING: the file that is there has other pages"
    write(root, edition, pages)
    return f"{len(pages):,} pages"


def add_ends(root: Path, edition: str, pages: Pages, write_them: bool) -> str:
    """Adds to the edition's file the page on which an ayah ends, read in the print, where it has only the one on which it
    starts. That one is never changed, and a page that a person corrected to one outside [pages] is left as it is."""
    now = read(root / FOLDER / f"{edition}.csv")[0]
    new = {k: p._replace(last=pages[k].last) if p.first == p.last and k in pages and pages[k].first <= p.first <= pages[k].last else p
           for k, p in now.items()}
    if write_them:
        write(root, edition, new)
    added = sum(p != now[k] for k, p in new.items())
    return f"{added:,} last pages {'added' if write_them else 'could be added (--ends)'}, of {len(now):,} ayahs"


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
    errors, before = [], 0
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != FIELDS:
            return {}, [f"{path.name}: the columns must be {', '.join(FIELDS)}"]
        for i, r in enumerate(rows, 2):
            m = re.fullmatch(r"(\d+):(\d+)", r["at"] or "")
            page = parse(r["page"])
            if not m or page is None or page.volume:
                errors.append(f"{path.name} line {i}: needs an ayah and a page")
                continue
            at = (int(m[1]), int(m[2]))
            if at in pages or (pages and at < next(reversed(pages))) or page.first < before:
                errors.append(f"{path.name} line {i}: {r['at']} is out of order")
            pages[at], before = page, page.last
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


# ---------------------------------------------------------------- the notes

def write_new_notes(root: Path, edition: str, pages: NotePages) -> str:
    """The edition's file of its notes, if it has none. A file that is there is never changed."""
    path = root / NOTE_FOLDER / f"{edition}.csv"
    if path.exists():
        same = read_notes(path)[0] == pages
        return "nothing, it is there" if same else "NOTHING: the file that is there has other pages"
    write_notes(root, edition, pages)
    return f"{len(pages):,} pages"


def write_notes(root: Path, edition: str, pages: NotePages) -> None:
    """The edition's file of its notes, in the order of [pages]."""
    path = root / NOTE_FOLDER / f"{edition}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(NOTE_FIELDS)
        w.writerows((f"{s}:{a}", no, p) for (s, a, no), p in pages.items())


def read_notes(path: Path) -> tuple[NotePages, list[str]]:
    """The pages of one edition's notes, and what is wrong in the file."""
    pages: NotePages = {}
    errors, before = [], 0
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != NOTE_FIELDS:
            return {}, [f"{path.name}: the columns must be {', '.join(NOTE_FIELDS)}"]
        for i, r in enumerate(rows, 2):
            m = re.fullmatch(r"(\d+):(\d+)", r["at"] or "")
            page = parse(r["page"])
            if not m or not r["note"] or page is None or page.volume:
                errors.append(f"{path.name} line {i}: needs an ayah, a note and a page")
                continue
            key = (int(m[1]), int(m[2]), r["note"])
            if key in pages or (pages and key[:2] < next(reversed(pages))[:2]) or page.first < before:
                errors.append(f"{path.name} line {i}: {r['at']} note {r['note']} is out of order")
            pages[key], before = page, page.last
    return pages, errors


def read_all_notes(root: Path, notes: dict[str, set[NoteKey]]) -> tuple[dict[str, NotePages], list[str]]:
    """Every edition's pages of its notes. [notes]: the notes each edition of data/text/ has."""
    out, errors = {}, []
    for path in sorted((root / NOTE_FOLDER).glob("*")):
        if path.suffix != ".csv" or path.stem not in notes:
            errors.append(f"{NOTE_FOLDER}/{path.name}: not a file of an edition with notes")
            continue
        out[path.stem], wrong = read_notes(path)
        errors += wrong
        if not wrong and (other := set(out[path.stem]) - notes[path.stem]):
            s, a, no = min(other)
            errors.append(f"{NOTE_FOLDER}/{path.name}: {len(other)} notes are not the edition's, first {s}:{a} note {no}")
    return out, errors
