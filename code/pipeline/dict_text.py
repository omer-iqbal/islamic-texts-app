"""Lane's and Salmone's text in data/text/dictionaries/: the file formats, the rule against
overwriting, and the proof that a stored passage is the source's text.

The folders (CLAUDE.md: the dictionaries are rebuilt from data/text alone)
    data/text/dictionaries/lane/perseus/      05 writes the text; 07 and h02 their links
    data/text/dictionaries/salmone/perseus/   06 writes the text and its root links; 09 its word links
lane_salmone_db.py copies both into the database and checks them; it decides nothing.

Formats
    text-NN.md   passages as records, "## <passage id>", a blank line, the passage's HTML, a
                 blank line between records (the record format of data/text/hadith-commentaries)
    *.csv        UTF-8, LF, a header row
    edition.json the source files and their SHA-256, and what the import changes

A script writes its files once: a folder that already holds different bytes in one of its files
stops it, unless --replace (the user's yes): the links may have been reviewed by then.

Corrections (code/docs/text-corrections.md; the user, 2026-12-23)
    <dictionary>/corrections.csv   one row per passage the user corrected in the app, the Quran
                 translations' columns: edition_id (the edition folder, perseus), at (the passage
                 id, which passages.csv maps to the source's reference), note (empty), date, kind
                 (corrected), import_sha256 (of the import's text when it was corrected). It starts
                 empty; apply_edits.py adds rows, never a session by hand.
    05 and 06 compare data/text with their fresh import: a passage may differ only where the list
    names it, and there the stored text is kept, --replace or not. Any other difference stops them
    unless --replace; a listed passage the text or the import does not have always stops them.
"""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import common

DICT_DIR = common.PROJECT_ROOT / "data" / "text" / "dictionaries"
LANE_DIR = DICT_DIR / "lane" / "perseus"
SALMONE_DIR = DICT_DIR / "salmone" / "perseus"

HEAD = re.compile(r"^## (\S+)\n\n", re.M)


def folder_for(db: Path, which: str) -> Path:
    """The folder a script writes for the database db: the project's data/text for the project's
    database, else (a sample or test database) text/<which>/perseus beside it, never the project's."""
    if db.resolve() == common.CONTENT_DB.resolve():
        return {"lane": LANE_DIR, "salmone": SALMONE_DIR}[which]
    return db.parent / "text" / which / "perseus"


# ---- records -----------------------------------------------------------------------------------

def write_records(records: list[tuple[str, str]]) -> str:
    """'## id', a blank line, the text; records separated by a blank line."""
    for key, text in records:
        if HEAD.search(text) or text != text.strip():
            raise ValueError(f"record {key}: its text would not read back (a heading line, or space at an end)")
    return "\n".join(f"## {key}\n\n{text}\n" for key, text in records)


def read_records(content: str) -> list[tuple[str, str]]:
    ms = list(HEAD.finditer(content))
    if not ms or ms[0].start() != 0:
        raise ValueError("a file must start with a heading")
    out = []
    for n, m in enumerate(ms):
        end = ms[n + 1].start() if n + 1 < len(ms) else len(content)
        tail = "\n\n" if n + 1 < len(ms) else "\n"
        chunk = content[m.end():end]
        if not chunk.endswith(tail):
            raise ValueError(f"{m[1]}: the record does not end as the format says")
        out.append((m[1], chunk[:-len(tail)]))
    return out


# ---- csv and json ------------------------------------------------------------------------------

def csv_bytes(fields: list[str], rows: list[dict]) -> bytes:
    out = io.StringIO()
    w = csv.DictWriter(out, fields, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: ("" if r.get(k) is None else r[k]) for k in fields})
    return out.getvalue().encode("utf-8")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def json_bytes(doc) -> bytes:
    return (json.dumps(doc, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def write_files(out_dir: Path, contents: dict[str, bytes], replace: bool, own: re.Pattern | None = None) -> str:
    """Write a script's files into out_dir: 'unchanged' if they already hold these bytes,
    'written' otherwise. Raises SystemExit if a file there holds other bytes and replace is
    False. With own (a pattern of the script's file names), its files that are no longer made are
    removed; other scripts' files in the folder are never touched."""
    names = set(contents)
    if own is not None and out_dir.exists():
        names |= {f.name for f in out_dir.iterdir() if own.match(f.name)}
    old = {n: (out_dir / n).read_bytes() for n in names if (out_dir / n).exists()}
    if old == contents:
        return "unchanged"
    differ = sorted(n for n in old if old[n] != contents.get(n))
    if differ and not replace:
        raise SystemExit(f"{out_dir.as_posix()}: {len(differ)} files would change ({', '.join(differ[:5])}): "
                         "nothing written. They may hold the user's corrections or reviewed links: run with "
                         "--replace only after the user's yes.")
    out_dir.mkdir(parents=True, exist_ok=True)
    for n in sorted(names - set(contents)):
        (out_dir / n).unlink()
    for n, b in contents.items():
        if old.get(n) != b:
            (out_dir / n).write_bytes(b)
    return "written"


# ---- corrections ------------------------------------------------------------------------------

CORRECTIONS_FIELDS = ["edition_id", "at", "note", "date", "kind", "import_sha256"]


def corrections_path(out_dir: Path) -> Path:
    """The dictionary's list, beside its edition folders: lane/corrections.csv for lane/perseus/."""
    return out_dir.parent / "corrections.csv"


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stored_records(out_dir: Path) -> dict[str, str]:
    """Every passage the folder's text files hold, by id."""
    out: dict[str, str] = {}
    for f in sorted(out_dir.glob("text-*.md")) if out_dir.exists() else []:
        out.update(read_records(f.read_text(encoding="utf-8")))
    return out


def with_corrections(out_dir: Path, texts: dict[str, list[tuple[str, str]]], replace: bool,
                     counts: Counter) -> dict[str, list[tuple[str, str]]]:
    """The import's text files (file name -> records), with each passage the corrections list
    names taken from data/text instead. Raises SystemExit if the list is wrong, if it names a
    passage data/text or the import does not have, or (without replace) if data/text differs from
    the import at a passage it does not name. counts gets what the check found."""
    path, edition = corrections_path(out_dir), out_dir.name
    rows = read_csv(path) if path.exists() else []
    if rows and list(rows[0]) != CORRECTIONS_FIELDS:
        raise SystemExit(f"{path.as_posix()}: columns {list(rows[0])}, expected {CORRECTIONS_FIELDS}")
    mine = stored_records(out_dir)
    theirs = {k: t for records in texts.values() for k, t in records}
    listed: dict[str, dict] = {}
    errors = []
    for i, r in enumerate(rows, 2):
        if r["edition_id"] != edition:
            continue                       # another edition of the same dictionary
        at = r["at"]
        if r["kind"] != "corrected":
            errors.append(f"line {i}: kind {r['kind']!r}; a dictionary passage can only be corrected so far")
        elif at in listed:
            errors.append(f"line {i}: passage {at} listed twice")
        elif at not in mine:
            errors.append(f"line {i}: passage {at} is not in data/text")
        elif at not in theirs:
            errors.append(f"line {i}: passage {at} is not in the import")
        listed[at] = r
    if errors:
        raise SystemExit(f"{path.as_posix()}: " + "; ".join(errors[:10]))
    unlisted = [k for k, t in theirs.items() if k in mine and k not in listed and mine[k] != t]
    unlisted += [k for k in mine if k not in theirs]
    counts["corrections: passages corrected by the user"] = sum(mine[k] != theirs[k] for k in listed)
    counts["corrections: listed, same as the import"] = sum(mine[k] == theirs[k] for k in listed)
    counts["corrections: the import changed under a correction"] = sum(
        1 for k, r in listed.items() if r["import_sha256"] and r["import_sha256"] != sha256(theirs[k]))
    if mine:
        counts["corrections: passages that differ from the import and are not listed"] = len(unlisted)
    if unlisted and not replace:
        raise SystemExit(f"{out_dir.as_posix()}: {len(unlisted)} passages differ from the import and are not in "
                         f"{path.name} (first {', '.join(unlisted[:5])}): nothing written. Corrections are made "
                         "in the app; run with --replace only after the user's yes.")
    return {name: [(k, mine[k] if k in listed else t) for k, t in records] for name, records in texts.items()}


def start_corrections(out_dir: Path) -> None:
    """An empty list, the first time."""
    path = corrections_path(out_dir)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(csv_bytes(CORRECTIONS_FIELDS, []))


# ---- the proof ---------------------------------------------------------------------------------

def source_text(el: ET.Element | None) -> str:
    """All text of a TEI element without whitespace."""
    return "" if el is None else re.sub(r"\s+", "", "".join(el.itertext()))


TOKEN = re.compile(r'<span [^>]*?data-bw="([^"]*)"[^>]*>[^<]*</span>|<[^>]*>|[^<]+')


def stored_text(body: str, added: re.Pattern | None = None) -> str:
    """The source's text as a stored passage holds it: an element with data-bw stands for its
    source transliteration, what the app adds (added) is taken out, markup and whitespace go."""
    if added is not None:
        body = added.sub("", body)
    out = []
    for m in TOKEN.finditer(body):
        if m[1] is not None:
            out.append(html.unescape(m[1]))
        elif not m[0].startswith("<"):
            out.append(html.unescape(m[0]))
    return re.sub(r"\s+", "", "".join(out))
