"""The groups of verses that a translation's print sets as one flowing text (the user, 2026-12-30;
code/docs/translation-editions.md).

    data/text/quran-groups/<edition_id>.csv     first, last ("2:2", "2:5"): every ayah of the edition is in one group

Wahiduddin Khan translated some verses together: in English each paragraph of the translation is a group, in Urdu the
translation between two comments. Written once, by the script that reads the print (15, with --init). After that only
the user's corrections change them: a group is checked with its verses and corrected in the app, and apply_edits.py
writes it here. 14_text.py copies the files into the table quran_translation_group.

In the app a correction is kept by ayah: whether a group starts there (FIRST), or it goes on with the ayah before it
(JOINED). So the groups always cover every ayah once.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

FOLDER = "quran-groups"
FIELDS = ["first", "last"]
FIRST, JOINED = "first", "joined"
TABLE = """CREATE TABLE quran_translation_group (
    edition_id TEXT NOT NULL,
    surah_no   INTEGER NOT NULL,
    first_ayah INTEGER NOT NULL,       -- the ayahs that the edition's print sets as one flowing text
    last_ayah  INTEGER NOT NULL,
    PRIMARY KEY (edition_id, surah_no, first_ayah)) WITHOUT ROWID"""

Key = tuple[int, int]
Groups = list[tuple[int, int, int]]     # (surah, first ayah, last ayah), in order


def from_starts(starts: set[Key], ayahs: list[Key]) -> Groups:
    """The groups that start at [starts], over [ayahs] in order. A surah's first ayah always starts one."""
    out: Groups = []
    for s, a in ayahs:
        if out and out[-1][0] == s and (s, a) not in starts:
            out[-1] = (s, out[-1][1], a)
        else:
            out.append((s, a, a))
    return out


def starts_of(groups: Groups) -> set[Key]:
    return {(s, a) for s, a, _ in groups}


def write_new(root: Path, edition: str, groups: Groups) -> str:
    """The edition's file, if it has none. A file that is there is never changed."""
    path = root / FOLDER / f"{edition}.csv"
    if path.exists():
        same = read(path)[0] == groups
        return "nothing, it is there" if same else "NOTHING: the file that is there has other groups"
    write(root, edition, groups)
    return f"{len(groups):,} groups"


def write(root: Path, edition: str, groups: Groups) -> None:
    """The edition's file, with these groups."""
    path = root / FOLDER / f"{edition}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FIELDS)
        w.writerows((f"{s}:{a}", f"{s}:{b}") for s, a, b in groups)


def read(path: Path) -> tuple[Groups, list[str]]:
    """A file's groups, and what is wrong in it."""
    groups: Groups = []
    errors: list[str] = []
    with path.open(encoding="utf-8", newline="") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != FIELDS:
            return groups, [f"{path.name}: the columns must be {', '.join(FIELDS)}"]
        for i, r in enumerate(rows, 2):
            m = re.fullmatch(r"(\d+):(\d+) (\d+):(\d+)", f"{r['first']} {r['last']}")
            if not m or m[1] != m[3] or int(m[2]) > int(m[4]):
                errors.append(f"{path.name} line {i}: needs the first and the last ayah of a group in one surah")
                continue
            groups.append((int(m[1]), int(m[2]), int(m[4])))
    return groups, errors


def read_all(root: Path, ayahs: dict[str, set[Key]]) -> tuple[dict[str, Groups], list[str]]:
    """Every edition's groups. [ayahs]: the ayahs each edition of data/text/ has; its groups hold each of them once."""
    out, errors = {}, []
    for path in sorted((root / FOLDER).glob("*")):
        if path.suffix != ".csv" or path.stem not in ayahs:
            errors.append(f"{FOLDER}/{path.name}: not a file of an edition")
            continue
        out[path.stem], wrong = read(path)
        errors += wrong
        if not wrong and from_starts(starts_of(out[path.stem]), sorted(ayahs[path.stem])) != out[path.stem]:
            errors.append(f"{FOLDER}/{path.name}: the groups do not follow on, or are not of the edition's ayahs")
    return out, errors
