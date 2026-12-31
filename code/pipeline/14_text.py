"""14 - The text: data/text/ is the text of every Quran translation and its notes (code/docs/reviewed-edits.md).

data/text/ is tracked by Git and is the only place the text changes. The database's
quran_translation_text and quran_commentary rows of these editions are copied from it, character for
character. Scripts 08, 13, 15 and 16 still write their import first, so that this script can
compare: a passage may differ from the import only if data/text/corrections.csv lists it
(the user's own correction, to match the print).

Files
    data/text/books.csv                         edition_id, format (plain | markdown), notes_of (the edition
                                                whose notes its markers open; empty: its own)
    data/text/corrections.csv                   edition_id, at, note, date, kind (corrected | added),
                                                import_sha256 (of the import's text when corrected)
    data/text/verified.csv                      edition_id, at, note, print, verifier, verified_at, seal:
                                                one row per person, per print, per check. Every text's
                                                rows are here: a tafsir's are left to t02_tafsir_db.py
    data/text/people.csv                        person_id, name: who verifies (verifier is a person_id)
    data/text/quran/<edition_id>/<NNN>.md       one surah
    data/text/own.csv                           edition_id, language, direction, name: the user's own
                                                translations (no import: every passage is the user's)
    data/text/hadith/<edition_id>/<collection>.md   an own translation of one hadith collection, in the
                                                surah form with "## <number>" headings (the hadith key
                                                is <collection>:<number>)
    data/text/status.csv                        edition_id, at, note, status (draft | needs_look |
                                                complete), date: the state of each own passage
    data/text/quran-pages/<edition_id>.csv      at, page: the pages of the print on which each ayah stands
                                                (translation_pages.py)
    data/text/quran-note-pages/<edition_id>.csv at, note, page: the same for the edition's notes
    data/text/quran-groups/<edition_id>.csv     first, last: the verses that the print sets as one flowing text
                                                (translation_groups.py)

Tables written: quran_translation_text and quran_commentary (notes) of these editions, verification
(one row per verification in verified.csv: the app's "Verified" badge, its printed copy, who and when)
and person (people.csv), quran_translation_page and quran_note_page (the prints' pages), quran_translation_group (their groups of verses).
Own editions also get their edition and edition_name rows (source 'own'), their hadith
translations go into hadith_translation(_text) as <edition>.<collection>, their hadith notes
into hadith_translation_note, and status.csv into text_status.

A surah file (format plain: only the lines below are markup, the text is as stored):

    ## 2:255                one heading per ayah that has a translation or a note
                            blank line
    First line.             the translation; a line break of the text is written as a blank line
                            blank line
    \\                       a line with only a backslash: an empty line of the translation, before a new paragraph
                            blank line
    [^25a]: Note text.      a note, in reading order; later paragraphs after a blank line,
                            blank line              indented by four spaces
        Next paragraph.

The file ends with one newline. The text's own newline is written as a blank line: it ends a printed line
of Yusuf Ali's, and a paragraph of others. A new paragraph among printed lines is an empty line of the
text (the user, 2026-12-31, issue 136), only inside a translation, never two together. A file must be in exactly this form: reading it and writing it again must give
the same bytes, or the script stops.

Seals: a verse is verified as a whole, its translation and its notes (the user, 2026-12-25), so
verified.csv has one row for it, with an empty note column. Its notes are those its markers open, as
in the app: the ayah's own note of that number, or else the surah's first (verse_notes). The seal is
the SHA-256 (UTF-8) of the translation without its word-matching tags, followed by each note as the
file writes it (verse_seal). A seal that no longer matches stops the script.

Word matching (code/docs/word-matching.md): an ayah's translation may carry <w n="2">...</w>,
<w n="5"/>, <grammar>...</grammar>, <hadhf>...</hadhf> and <added>...</added> tags (word_tags.py). They are checked
(each n a word of that ayah), the text without them is what is compared with the import, and
the table word_match lists every tagged stretch. Notes carry no tags.
Italics: <i>...</i> comes from the import (15, 16) and is compared with it. A seal covers the words, not the italics.

Changes the text? Never. --init writes the files from the import, unchanged. A normal run
copies the files into the database and proves it by reading the rows back.

Usage (from the project root, after 08, 13, 15 and 16)
    python code/pipeline/14_text.py            check, then copy data/text/ into the database
    python code/pipeline/14_text.py --init     first run only: write data/text/ from the import

Reports
    output/reports/14_text.md                   counts and addresses only, never text
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hadith_text  # noqa: E402
import translation_groups  # noqa: E402
import translation_pages  # noqa: E402
import word_tags  # noqa: E402

SCRIPT = "14_text.py"
VERSION = "1.14"
TEXT_DIR = common.PROJECT_ROOT / "data" / "text"
FORMATS = ("plain", "markdown")
BOOKS_FIELDS = ["edition_id", "format", "notes_of"]
CORRECTIONS_FIELDS = ["edition_id", "at", "note", "date", "kind", "import_sha256"]
HADITH_PRINTS = set(hadith_text.PRINTS.values())   # the editions of the hadith's Arabic
VERIFIED_FIELDS = ["edition_id", "at", "note", "print", "verifier", "verified_at", "seal"]
PEOPLE_FIELDS = ["person_id", "name"]
PERSON_ID = re.compile(r"[a-z][a-z0-9-]{0,31}")
VERIFIED_AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z")  # UTC, ISO 8601
OWN_FIELDS = ["edition_id", "language", "direction", "name"]
STATUS_FIELDS = ["edition_id", "at", "note", "status", "date"]
STATUSES = ("draft", "needs_look", "complete")
HADITH_NOTE_TABLE = """CREATE TABLE hadith_translation_note (
    translation_id TEXT NOT NULL,      -- <own edition>.<collection>, as in hadith_translation
    hadith_key     TEXT NOT NULL,
    note_no        TEXT NOT NULL,
    seq            INTEGER NOT NULL,   -- reading order within the hadith
    text           TEXT NOT NULL,
    PRIMARY KEY (translation_id, hadith_key, note_no)) WITHOUT ROWID"""
STATUS_TABLE = """CREATE TABLE text_status (
    edition_id TEXT NOT NULL,          -- an own edition
    at         TEXT NOT NULL,          -- '2:255', or a hadith key 'bukhari:1'
    note_no    TEXT NOT NULL,          -- '' for the translation itself
    status     TEXT NOT NULL CHECK (status IN ('draft', 'needs_look', 'complete')),
    date       TEXT NOT NULL,
    PRIMARY KEY (edition_id, at, note_no)) WITHOUT ROWID"""
# The tables of the import this script compares with: (provenance table_name) written by 08, 13, 15 and 16.
IMPORT_PROVENANCE = ["edition.translation", "quran_translation_text", "edition.corpus", "quran_commentary.note",
                     "edition.print", "edition.yusuf-ali-1934"]

VERIFICATION_TABLE = """CREATE TABLE verification (
    edition_id TEXT NOT NULL,
    surah_no   INTEGER NOT NULL,
    ayah_no    INTEGER NOT NULL,
    note_no    TEXT NOT NULL,       -- always empty: a verse is verified with its notes
    print      TEXT NOT NULL,       -- the printed copy it was checked against
    verifier   TEXT NOT NULL,       -- person.person_id: who checked it
    verified_at TEXT NOT NULL)      -- when, UTC, ISO 8601 ('2026-12-19T02:31:06Z')"""
PERSON_TABLE = """CREATE TABLE person (
    person_id TEXT PRIMARY KEY,         -- short and permanent: 'omer'
    name      TEXT NOT NULL) WITHOUT ROWID"""
VERIFICATION_INDEX = "CREATE INDEX verification_passage ON verification (edition_id, surah_no, ayah_no, note_no)"
WORD_MATCH_TABLE = """CREATE TABLE word_match (
    edition_id    TEXT NOT NULL,
    surah_no      INTEGER NOT NULL,
    ayah_no       INTEGER NOT NULL,
    seq           INTEGER NOT NULL,    -- the stretch's order in the ayah (one row per Arabic word range)
    kind          TEXT NOT NULL CHECK (kind IN ('match', 'untranslated', 'added', 'grammar', 'hadhf')),
    first_word_id INTEGER,             -- word.word_id; NULL for added, grammar and hadhf
    last_word_id  INTEGER,
    start         INTEGER NOT NULL,    -- UTF-16 offsets into the text without its tags
    end           INTEGER NOT NULL,
    PRIMARY KEY (edition_id, surah_no, ayah_no, seq)) WITHOUT ROWID"""
WORD_MATCH_INDEX = "CREATE INDEX word_match_word ON word_match (first_word_id, edition_id)"
HEADING = re.compile(r"^## (\d+):(\d+)$")
NOTE = re.compile(r"^\[\^([^\]\s]+)\]: (.*)$")
INDENT = "    "
PARAGRAPH = "\\"         # an empty line of a translation
MARKER = re.compile(r"\[\^(\d+(?:-?[A-Za-z])?)\]")    # a note's marker in a translation, as the app reads it

# A reference's address, '[v. 85](quran:5:82)' (reviewed-edits.md, "The markup"): one ayah or several of a surah
REFERENCE = re.compile(r"\]\(quran:(\d+):(\d+)(?:-(\d+))?\)")

# A passage: (edition_id, surah, ayah, note_no); note_no is "" for the translation itself.
Key = tuple[str, int, int, str]
# A hadith passage of an own edition: (edition_id, hadith key 'bukhari:1', note_no).
HKey = tuple[str, str, str]


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def seal_of(text: str) -> str:
    """The SHA-256 of a text's words and punctuation, not of its matching tags."""
    return sha256(word_tags.plain(text))


def verse_notes(passages: dict[Key, str], notes_of: dict[str, str], eid: str, s: int, a: int,
                text: str | None = None) -> list[Key]:
    """The notes that the markers of a translation of [s]:[a] open, each once, in the text's order: the
    ayah's own note of that number, or else the first of the surah (the app's loadNote). A marker
    without a note is left out. [text]: the translation, when it is not yet the one in [passages]."""
    nid = notes_of.get(eid) or eid
    out: list[Key] = []
    for no in MARKER.findall(passages.get((eid, s, a, ""), "") if text is None else text):
        k = (nid, s, a, no)
        if k not in passages:
            k = min((x for x in passages if x[0] == nid and x[1] == s and x[3] == no), key=lambda x: x[2], default=None)
        if k is not None and k not in out:
            out.append(k)
    return out


def verse_seal(passages: dict[Key, str], notes_of: dict[str, str], eid: str, s: int, a: int) -> str:
    """The seal of a verified verse: its translation and the notes its markers open."""
    return sha256(word_tags.plain(passages[(eid, s, a, "")]) + "".join(
        f"\n\n[^{k[3]}]: {passages[k]}" for k in verse_notes(passages, notes_of, eid, s, a)))


@dataclass
class Ayah:
    surah: int
    ayah: int
    text: str | None = None                    # None: no translation (the source has none)
    notes: list[tuple[str, str]] = field(default_factory=list)


# ---------------------------------------------------------------- the surah file


def write_surah(ayahs: list[Ayah]) -> str:
    """The file for one surah. Inverse of read_surah."""
    out = []
    for a in ayahs:
        block = [f"## {a.surah}:{a.ayah}"]
        if a.text is not None:
            block += [line or PARAGRAPH for line in a.text.split("\n")]
        for no, t in a.notes:
            first, *rest = t.split("\n")
            block.append(f"[^{no}]: {first}")
            block += [INDENT + p for p in rest]
        out.append("\n\n".join(block))
    return "\n\n".join(out) + "\n" if out else ""


def read_surah(text: str, surah: int) -> tuple[list[Ayah], list[str]]:
    """The ayahs of a surah file, and its errors (line numbers only, never text)."""
    errors: list[str] = []
    ayahs: list[Ayah] = []
    if not text.endswith("\n") or text.endswith("\n\n"):
        errors.append("must end with exactly one newline")
    paragraphs = text.rstrip("\n").split("\n\n") if text.strip("\n") else []
    line = 1
    cur: Ayah | None = None
    in_note = False
    for p in paragraphs:
        at = line
        line += p.count("\n") + 2
        if "\n" in p or p == "" or p != p.strip(" ") and not p.startswith(INDENT):
            errors.append(f"line {at}: not one paragraph per line, or spaces at its ends")
            continue
        if m := HEADING.match(p):
            s, a = int(m[1]), int(m[2])
            if s != surah:
                errors.append(f"line {at}: heading of surah {s} in the file of surah {surah}")
            if ayahs and a <= ayahs[-1].ayah:
                errors.append(f"line {at}: ayah {s}:{a} out of order or twice")
            cur = Ayah(s, a)
            ayahs.append(cur)
            in_note = False
        elif cur is None:
            errors.append(f"line {at}: text before the first heading")
        elif m := NOTE.match(p):
            if m[2] == "" or m[2] != m[2].strip():
                errors.append(f"line {at}: note {m[1]} is empty or has spaces at its ends")
            if any(no == m[1] for no, _ in cur.notes):
                errors.append(f"line {at}: note {m[1]} twice in {cur.surah}:{cur.ayah}")
            cur.notes.append((m[1], m[2]))
            in_note = True
        elif p.startswith(INDENT):
            if not in_note or p[len(INDENT):] != p[len(INDENT):].strip():
                errors.append(f"line {at}: indented paragraph outside a note, or with spaces at its ends")
            else:
                no, t = cur.notes[-1]
                cur.notes[-1] = (no, t + "\n" + p[len(INDENT):])
        elif in_note:
            errors.append(f"line {at}: translation after a note in {cur.surah}:{cur.ayah}")
        elif p == PARAGRAPH and (cur.text is None or cur.text.endswith("\n")):
            errors.append(f"line {at}: an empty line at the start of {cur.surah}:{cur.ayah}, or two together")
        else:
            cur.text = "\n".join(([] if cur.text is None else [cur.text]) + ["" if p == PARAGRAPH else p])
    for a in ayahs:
        if a.text is not None and a.text.endswith("\n"):
            errors.append(f"{a.surah}:{a.ayah}: an empty line at its end")
        if a.text is None and not a.notes:
            errors.append(f"{a.surah}:{a.ayah}: a heading with nothing under it")
    if not errors and write_surah(ayahs) != text:
        errors.append("not in the one written form (read and written again, it differs)")
    return ayahs, errors


def write_collection(entries: list[Ayah]) -> str:
    """The file of one hadith collection: the surah form, hadith number N under "## N"
    (entries are Ayah(0, N, ...)). Inverse of read_collection."""
    return re.sub(r"(?m)^## 0:(\d+)$", r"## \1", write_surah(entries))


def read_collection(text: str) -> tuple[list[Ayah], list[str]]:
    """The hadith of a collection file, as Ayah(0, number, text, notes), and its errors."""
    entries, errors = read_surah(re.sub(r"(?m)^## (\d+)$", r"## 0:\1", text), 0)
    if not errors and write_collection(entries) != text:
        errors.append("not in the one written form (read and written again, it differs)")
    return entries, errors


# ---------------------------------------------------------------- data/text/


def read_csv(path: Path, fields: list[str]) -> tuple[list[dict[str, str]], list[str]]:
    if not path.exists():
        return [], [f"{path.name}: missing"]
    with path.open(encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        if r.fieldnames != fields:
            return [], [f"{path.name}: columns must be {', '.join(fields)}"]
        return list(r), []


def write_csv(path: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    path.write_bytes(buf.getvalue().encode("utf-8"))


def key_of(row: dict[str, str]) -> Key | None:
    m = re.fullmatch(r"(\d+):(\d+)", row.get("at", ""))
    return (row["edition_id"], int(m[1]), int(m[2]), row.get("note", "")) if m else None


@dataclass
class Text:
    books: dict[str, str]                       # edition_id -> format
    passages: dict[Key, str]                    # every passage's text
    order: dict[str, list[Key]]                 # per edition, in reading order
    corrections: dict[Key, dict[str, str]]
    verified: dict[Key, list[dict[str, str]]]
    files: int
    errors: list[str]
    own: dict[str, dict[str, str]] = field(default_factory=dict)       # own edition -> its own.csv row
    hadith: dict[HKey, str] = field(default_factory=dict)              # own hadith passages
    hadith_order: dict[str, list[HKey]] = field(default_factory=dict)  # per own edition, in file order
    status: dict[tuple[str, str, str], dict[str, str]] = field(default_factory=dict)
    people: dict[str, str] = field(default_factory=dict)              # person_id -> name
    notes_of: dict[str, str] = field(default_factory=dict)            # edition -> the edition whose notes it uses
    pages: dict[str, translation_pages.Pages] = field(default_factory=dict)    # edition -> its print's pages
    note_pages: dict[str, translation_pages.NotePages] = field(default_factory=dict)    # edition -> its notes' pages
    groups: dict[str, translation_groups.Groups] = field(default_factory=dict)  # edition -> its verses' groups


def tafsir_editions(root: Path) -> set[str]:
    """The editions of data/text/tafsir/: t02_tafsir_db.py checks and copies their verifications."""
    path = root / "tafsir" / "editions.csv"
    if not path.exists():
        return set()
    with path.open(encoding="utf-8", newline="") as f:
        return {r["edition_id"] for r in csv.DictReader(f)}


def read_text(root: Path) -> Text:
    errors: list[str] = []
    books_rows, e1 = read_csv(root / "books.csv", BOOKS_FIELDS)
    corr_rows, e2 = read_csv(root / "corrections.csv", CORRECTIONS_FIELDS)
    ver_rows, e3 = read_csv(root / "verified.csv", VERIFIED_FIELDS)
    errors += e1 + e2 + e3
    books = {}
    for r in books_rows:
        if r["format"] not in FORMATS:
            errors.append(f"books.csv: {r['edition_id']}: format must be one of {', '.join(FORMATS)}")
        if r["edition_id"] in books:
            errors.append(f"books.csv: {r['edition_id']} twice")
        books[r["edition_id"]] = r["format"]
    notes_of = {r["edition_id"]: r["notes_of"] for r in books_rows if r["notes_of"]}
    errors += [f"books.csv: {e}: notes_of {n!r} is no other edition of the list"
               for e, n in notes_of.items() if n not in books or n == e]
    own: dict[str, dict[str, str]] = {}
    if (root / "own.csv").exists():
        own_rows, e4 = read_csv(root / "own.csv", OWN_FIELDS)
        errors += e4
        for r in own_rows:
            if r["edition_id"] in books or r["edition_id"] in own:
                errors.append(f"own.csv: {r['edition_id']} twice, or also in books.csv")
            if r["edition_id"] != f"{r['language']}.own":     # the app knows own editions by this name
                errors.append(f"own.csv: {r['edition_id']}: an own edition is named <language>.own")
            if r["direction"] not in ("ltr", "rtl") or not r["language"] or not r["name"]:
                errors.append(f"own.csv: {r['edition_id']}: needs a language, a name and direction ltr or rtl")
            own[r["edition_id"]] = r
    passages: dict[Key, str] = {}
    order: dict[str, list[Key]] = defaultdict(list)
    files = 0
    for eid in [*books, *own]:
        folder = root / "quran" / eid
        if not folder.is_dir():
            if eid not in own:            # an own edition starts with no files
                errors.append(f"quran/{eid}/: missing")
            continue
        names = sorted(p.name for p in folder.iterdir())
        for name in names:
            if not re.fullmatch(r"\d{3}\.md", name) or not 1 <= int(name[:3]) <= 114:
                errors.append(f"quran/{eid}/{name}: not a surah file (001.md .. 114.md)")
                continue
            files += 1
            raw = (folder / name).read_bytes()
            try:
                content = raw.decode("utf-8")
            except UnicodeDecodeError:
                errors.append(f"quran/{eid}/{name}: not UTF-8")
                continue
            if "\r" in content or content.startswith("﻿"):
                errors.append(f"quran/{eid}/{name}: has a carriage return or a byte order mark")
                continue
            ayahs, errs = read_surah(content, int(name[:3]))
            errors += [f"quran/{eid}/{name}: {x}" for x in errs]
            for a in ayahs:
                if a.text is not None:
                    order[eid].append((eid, a.surah, a.ayah, ""))
                    passages[(eid, a.surah, a.ayah, "")] = a.text
                    if "<" in a.text:
                        errors += [f"quran/{eid}/{name}: {a.surah}:{a.ayah}: {x}"
                                   for x in sorted(set(word_tags.parse(a.text)[2]))]
                for no, t in a.notes:
                    if "<" in t:
                        errors.append(f"quran/{eid}/{name}: {a.surah}:{a.ayah} note {no}: notes carry no tags")
                    order[eid].append((eid, a.surah, a.ayah, no))
                    passages[(eid, a.surah, a.ayah, no)] = t
    hadith: dict[HKey, str] = {}
    hadith_order: dict[str, list[HKey]] = defaultdict(list)
    for eid in own:
        folder = root / "hadith" / eid
        if not folder.is_dir():
            continue
        for name in sorted(p.name for p in folder.iterdir()):
            if not re.fullmatch(r"[a-z]+\.md", name):
                errors.append(f"hadith/{eid}/{name}: not a collection file (<collection>.md)")
                continue
            files += 1
            try:
                content = (folder / name).read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                errors.append(f"hadith/{eid}/{name}: not UTF-8")
                continue
            if "\r" in content or content.startswith("\ufeff"):
                errors.append(f"hadith/{eid}/{name}: has a carriage return or a byte order mark")
                continue
            entries, errs = read_collection(content)
            errors += [f"hadith/{eid}/{name}: {x}" for x in errs]
            coll = name[:-3]
            for h in entries:
                key = f"{coll}:{h.ayah}"
                if h.text is not None:
                    hadith_order[eid].append((eid, key, ""))
                    hadith[(eid, key, "")] = h.text
                for no, t in h.notes:
                    hadith_order[eid].append((eid, key, no))
                    hadith[(eid, key, no)] = t
    status: dict[tuple[str, str, str], dict[str, str]] = {}
    if (root / "status.csv").exists():
        status_rows, e5 = read_csv(root / "status.csv", STATUS_FIELDS)
        errors += e5
        for i, r in enumerate(status_rows, 2):
            k = (r["edition_id"], r["at"], r["note"])
            m = re.fullmatch(r"(\d+):(\d+)", r["at"])
            exists = (k in hadith) if not m else ((r["edition_id"], int(m[1]), int(m[2]), r["note"]) in passages)
            if r["edition_id"] not in own or not exists:
                errors.append(f"status.csv line {i}: not a passage of an own edition")
            elif r["status"] not in STATUSES or k in status:
                errors.append(f"status.csv line {i}: status must be one of {', '.join(STATUSES)}, once a passage")
            else:
                status[k] = r
    corrections: dict[Key, dict[str, str]] = {}
    for i, r in enumerate(corr_rows, 2):
        k = key_of(r)
        if k is None or r["kind"] not in ("corrected", "added"):
            errors.append(f"corrections.csv line {i}: bad address or kind")
        elif k in corrections:
            errors.append(f"corrections.csv line {i}: listed twice")
        else:
            corrections[k] = r
    people: dict[str, str] = {}
    if (root / "people.csv").exists():
        people_rows, e6 = read_csv(root / "people.csv", PEOPLE_FIELDS)
        errors += e6
        for i, r in enumerate(people_rows, 2):
            if not PERSON_ID.fullmatch(r["person_id"]) or not r["name"].strip() or r["person_id"] in people:
                errors.append(f"people.csv line {i}: needs a new person_id (a-z, 0-9, -) and a name")
            people[r["person_id"]] = r["name"]
    verified: dict[Key, list[dict[str, str]]] = defaultdict(list)
    tafsir = tafsir_editions(root)
    for i, r in enumerate(ver_rows, 2):
        if r["edition_id"] in tafsir or r["edition_id"] in HADITH_PRINTS:
            continue                                  # t02_tafsir_db.py or hadith_db.py checks it
        k = key_of(r)
        if k is None:
            errors.append(f"verified.csv line {i}: bad address")
        elif k[3]:
            errors.append(f"verified.csv line {i}: a note is verified with its verse: the note column stays empty")
        elif r["verifier"] not in people:
            errors.append(f"verified.csv line {i}: verifier {r['verifier']!r} is not in people.csv")
        elif not VERIFIED_AT.fullmatch(r["verified_at"]):
            errors.append(f"verified.csv line {i}: verified_at must be a UTC time, 2026-12-19T02:31:06Z")
        elif any(x["print"] == r["print"] and x["verifier"] == r["verifier"] and x["verified_at"] == r["verified_at"]
                 for x in verified.get(k, [])):
            errors.append(f"verified.csv line {i}: listed twice")
        elif k not in passages:
            errors.append(f"verified.csv line {i}: {k[0]} {k[1]}:{k[2]} is not in data/text/")
        elif r["seal"] != verse_seal(passages, notes_of, *k[:3]):
            errors.append(f"verified.csv line {i}: {k[0]} {k[1]}:{k[2]}: the seal does not match the text and its notes")
        else:
            verified[k].append(r)
    ayahs_of = {e: {(k[1], k[2]) for k in order.get(e, []) if not k[3]} for e in books}
    pages, e7 = translation_pages.read_all(root, ayahs_of)
    groups, e8 = translation_groups.read_all(root, ayahs_of)
    note_pages, e9 = translation_pages.read_all_notes(root, {e: {k[1:] for k in order.get(e, []) if k[3]} for e in books})
    errors += e7 + e8 + e9
    return Text(books, passages, dict(order), corrections, dict(verified), files, errors,
                own, hadith, dict(hadith_order), status, people, notes_of, pages, note_pages, groups)


def write_text(root: Path, imp: dict[Key, str], editions: list[str]) -> int:
    """Writes data/text/ from the import (first run). Returns the number of surah files."""
    by: dict[tuple[str, int], dict[int, Ayah]] = defaultdict(dict)
    for (eid, s, a, no), t in imp.items():   # translations first, then notes in seq order
        ay = by[(eid, s)].setdefault(a, Ayah(s, a))
        if no == "":
            ay.text = t
        else:
            ay.notes.append((no, t))
    n = 0
    for (eid, s), ayahs in by.items():
        folder = root / "quran" / eid
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{s:03d}.md").write_bytes(write_surah([ayahs[a] for a in sorted(ayahs)]).encode("utf-8"))
        n += 1
    write_csv(root / "books.csv", BOOKS_FIELDS, [{"edition_id": e, "format": "plain", "notes_of": ""} for e in editions])
    write_csv(root / "corrections.csv", CORRECTIONS_FIELDS, [])
    write_csv(root / "verified.csv", VERIFIED_FIELDS, [])
    write_csv(root / "people.csv", PEOPLE_FIELDS, [])
    return n


# ---------------------------------------------------------------- the import


def import_state(con: sqlite3.Connection) -> list[tuple[str, str]]:
    if not con.execute("SELECT count(*) FROM sqlite_master WHERE name = 'provenance'").fetchone()[0]:
        return []
    marks = ",".join("?" * len(IMPORT_PROVENANCE))
    return sorted(set(con.execute(
        f"SELECT table_name, built_at FROM provenance WHERE table_name IN ({marks})", IMPORT_PROVENANCE)))


def read_import(con: sqlite3.Connection, editions: list[str] | None = None) -> dict[Key, str]:
    """The texts of the translation editions as the tables hold them; notes in seq order."""
    eds = editions or [e for e, in con.execute("SELECT edition_id FROM edition WHERE kind = 'translation'")]
    want = set(eds)
    out: dict[Key, str] = {}
    for e, s, a, t in con.execute("SELECT edition_id, surah_no, ayah_no, text FROM quran_translation_text "
                                  "ORDER BY edition_id, surah_no, ayah_no"):
        if e in want:
            out[(e, s, a, "")] = t
    for e, s, a, no, t in con.execute(
            "SELECT c.edition_id, w.surah_no, w.ayah_no, c.note_no, c.text FROM quran_commentary c "
            "JOIN word w ON w.word_id = c.first_word_id ORDER BY c.edition_id, c.seq"):
        if e in want:
            out[(e, s, a, no)] = t
    return out


def snapshot(con: sqlite3.Connection) -> dict[Key, str]:
    """The import, kept in text_import: taken again whenever 08, 13, 15 or 16 has run since the last time."""
    con.execute("CREATE TABLE IF NOT EXISTS text_import (edition_id TEXT, surah_no INTEGER, ayah_no INTEGER, "
                "note_no TEXT, ord INTEGER, text TEXT, PRIMARY KEY (edition_id, surah_no, ayah_no, note_no)) WITHOUT ROWID")
    con.execute("CREATE TABLE IF NOT EXISTS text_import_state (table_name TEXT, built_at TEXT)")
    state = import_state(con)
    if sorted(con.execute("SELECT table_name, built_at FROM text_import_state")) != state:
        imp = read_import(con)
        with con:
            con.execute("DELETE FROM text_import")
            con.executemany("INSERT INTO text_import VALUES (?,?,?,?,?,?)",
                            [(*k, i, t) for i, (k, t) in enumerate(imp.items())])
            con.execute("DELETE FROM text_import_state")
            con.executemany("INSERT INTO text_import_state VALUES (?,?)", state)
        return imp
    rows = con.execute("SELECT edition_id, surah_no, ayah_no, note_no, text FROM text_import ORDER BY ord")
    return {(e, s, a, no): t for e, s, a, no, t in rows}


# ---------------------------------------------------------------- the check


@dataclass
class Check:
    errors: list[str] = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    import_changed: list[Key] = field(default_factory=list)   # corrected passages whose import changed since


def addr(k: Key) -> str:
    return f"{k[0]} {k[1]}:{k[2]}" + (f" note {k[3]}" if k[3] else "")


def compare(text: Text, imp: dict[Key, str], editions: set[str]) -> Check:
    """Every passage of data/text/ against the import. Lists addresses, never text."""
    c = Check()
    if set(text.books) != editions:
        c.errors += [f"books.csv lacks the edition {e}" for e in sorted(editions - set(text.books))]
        c.errors += [f"books.csv has {e}, which is not a translation edition" for e in sorted(set(text.books) - editions)]
    imp = {k: t for k, t in imp.items() if k[0] in text.books}
    own = [k for k in text.passages if k[0] in text.own]
    if own or text.hadith:
        c.counts["your own translations and notes"] = len(own) + len(text.hadith)
    for k in sorted(set(text.passages) - set(own) | set(imp)):
        mine, theirs, corr = text.passages.get(k), imp.get(k), text.corrections.get(k)
        if mine is None:
            c.errors.append(f"{addr(k)}: in the import, not in data/text/")
        elif theirs is None:
            if corr and corr["kind"] == "added":
                c.counts["added by the user"] += 1
            else:
                c.errors.append(f"{addr(k)}: in data/text/, not in the import, and not listed as added")
        elif word_tags.without_matching(mine) == theirs:
            c.counts["same as the import"] += 1
            if corr:
                c.counts["listed as corrected, same as the import"] += 1
        elif corr:
            c.counts["corrected by the user"] += 1
            if corr["import_sha256"] and corr["import_sha256"] != seal_of(theirs):
                c.import_changed.append(k)
        else:
            c.errors.append(f"{addr(k)}: differs from the import, and no correction is listed")
    for k in text.corrections:
        if k not in text.passages:
            c.errors.append(f"corrections.csv: {addr(k)} is not in data/text/")
    c.counts["verified"] = len(text.verified)
    return c


# ---------------------------------------------------------------- into the database


def has_table(con: sqlite3.Connection, name: str) -> bool:
    return con.execute("SELECT count(*) FROM sqlite_master WHERE name = ?", (name,)).fetchone()[0] > 0


def word_ids(con: sqlite3.Connection) -> dict[tuple[int, int, int], int]:
    """(surah, ayah, word_position) -> word_id, for the words (not the ayah-end markers)."""
    return {(s, a, p): w for w, s, a, p in con.execute(
        "SELECT word_id, surah_no, ayah_no, word_position FROM word WHERE kind = 'word'")}


def match_rows(text: Text, ids: dict[tuple[int, int, int], int]) -> tuple[list[tuple], list[str], Counter]:
    """The word_match rows of every tagged translation, what is wrong, and counts."""
    rows, errors, counts = [], [], Counter()
    count = Counter((s, a) for s, a, _ in ids)
    for k, t in text.passages.items():
        eid, s, a, no = k
        if no or "<" not in t:
            continue
        _, spans, _ = word_tags.parse(t)
        if not spans:
            continue
        seq = 0
        for sp in spans:
            for lo, hi in sp.words or ((None, None),):
                if lo is not None and not (1 <= lo <= hi <= count[(s, a)]):
                    errors.append(f"{addr(k)}: n={lo}-{hi}: {s}:{a} has {count[(s, a)]} words")
                    continue
                seq += 1
                rows.append((eid, s, a, seq, sp.kind, ids.get((s, a, lo)), ids.get((s, a, hi)), sp.start, sp.end))
        counts["ayahs with word matches"] += 1
        if word_tags.matched_words(spans) >= set(range(1, count[(s, a)] + 1)):
            counts["ayahs matched completely"] += 1
    return rows, sorted(errors), counts


def check_places(con: sqlite3.Connection, text: Text) -> list[str]:
    """Every own passage is on an ayah or a hadith that exists; every word match on a word of its ayah."""
    ayahs = set(con.execute("SELECT DISTINCT surah_no, ayah_no FROM word"))
    errors = [f"{addr(k)}: there is no such ayah" for k in text.passages if k[0] in text.own and k[1:3] not in ayahs]
    errors += match_rows(text, word_ids(con))[1]
    for k, t in text.passages.items():
        for m in REFERENCE.finditer(t) if "](quran:" in t else ():
            s, a, b = int(m[1]), int(m[2]), int(m[3] or m[2])
            if (s, a) not in ayahs or (s, b) not in ayahs or b < a:
                errors.append(f"{addr(k)}: the reference to {m[0][8:-1]} points to no ayah")
    if text.hadith:
        if not has_table(con, "hadith") or not has_table(con, "hadith_translation"):
            return errors + ["own hadith translations, but the database has no hadith tables: run h01 first"]
        keys = {k for k, in con.execute("SELECT key FROM hadith")}
        errors += [f"{e} {k}: there is no such hadith" for e, k, _ in text.hadith if k not in keys]
    return sorted(set(errors))


def check_notes_of(con: sqlite3.Connection, text: Text) -> list[str]:
    """books.csv and the database's edition table say the same of whose notes an edition uses."""
    if "notes_edition_id" not in {r[1] for r in con.execute("PRAGMA table_info(edition)")}:
        return []
    want = dict(con.execute("SELECT edition_id, notes_edition_id FROM edition WHERE notes_edition_id IS NOT NULL "
                            "AND notes_edition_id <> edition_id"))
    return [f"books.csv: {e}: notes_of is {text.notes_of.get(e, '')!r}, the edition table has {want.get(e, '')!r}"
            for e in sorted(text.books) if text.notes_of.get(e, "") != want.get(e, "")]


def apply(con: sqlite3.Connection, text: Text, root: Path) -> int:
    """Replaces the rows of these editions with data/text/. Returns the rows written."""
    span = {(s, a): (lo, hi) for s, a, lo, hi in con.execute(
        "SELECT surah_no, ayah_no, min(word_id), max(word_id) FROM word GROUP BY surah_no, ayah_no")}
    own = list(text.own)
    eds = [*text.books, *own]
    t_rows, n_rows = [], []
    for eid in eds:
        seq = 0
        for k in text.order.get(eid, []):
            _, s, a, no = k
            if no == "":
                t_rows.append((eid, s, a, text.passages[k]))
            else:
                seq += 1
                n_rows.append((eid, seq, *span[(s, a)], no, text.passages[k]))
    v_rows = [(e, s, a, no, r["print"], r["verifier"], r["verified_at"])
              for (e, s, a, no), rs in text.verified.items() for r in rs]
    cols = [r[1] for r in con.execute("PRAGMA table_info(edition)")]
    def edition_row(eid: str) -> tuple:
        o = text.own[eid]
        known = {"edition_id": eid, "kind": "translation", "language": o["language"], "direction": o["direction"],
                 "source": "own", "license": "own", "license_status": "recorded", "source_url": "",
                 "attribution": o["name"]}
        return tuple(known.get(c) for c in cols)
    h_trans, h_text, h_notes = {}, [], []
    for eid in own:
        seq: Counter = Counter()
        for k in text.hadith_order.get(eid, []):
            _, key, no = k
            coll = key.split(":")[0]
            tid = f"{eid}.{coll}"
            o = text.own[eid]
            h_trans[tid] = (tid, coll, o["language"], o["name"], "own", "recorded", "", o["name"])
            if no == "":
                h_text.append((tid, key, 1, "", text.hadith[k]))
            else:
                seq[key] += 1
                h_notes.append((tid, key, no, seq[key], text.hadith[k]))
    s_rows = [(e, at, no, r["status"], r["date"]) for (e, at, no), r in text.status.items()]
    m_rows = match_rows(text, word_ids(con))[0]
    marks = ",".join("?" * len(eds))
    con.execute("BEGIN")
    with con:
        con.execute("DROP TABLE IF EXISTS verification")
        con.execute(VERIFICATION_TABLE)
        con.execute(VERIFICATION_INDEX)
        con.executemany("INSERT INTO verification VALUES (?,?,?,?,?,?,?)", v_rows)
        con.execute("DROP TABLE IF EXISTS person")
        con.execute(PERSON_TABLE)
        con.executemany("INSERT INTO person VALUES (?,?)", sorted(text.people.items()))
        con.execute(f"DELETE FROM quran_translation_text WHERE edition_id IN ({marks})", eds)
        con.execute(f"DELETE FROM quran_commentary WHERE edition_id IN ({marks})", eds)
        if own:
            om = ",".join("?" * len(own))
            if has_table(con, "edition_name"):
                con.execute(f"DELETE FROM edition_name WHERE edition_id IN ({om})", own)
            con.execute(f"DELETE FROM edition WHERE edition_id IN ({om})", own)
            con.executemany(f"INSERT INTO edition ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                            [edition_row(e) for e in own])
            if has_table(con, "edition_name"):
                con.executemany("INSERT INTO edition_name VALUES (?,?,?,?)",
                                [(e, "en", text.own[e]["name"], text.own[e]["name"]) for e in own])
        con.executemany("INSERT INTO quran_translation_text VALUES (?,?,?,?)", t_rows)
        con.executemany("INSERT INTO quran_commentary VALUES (?,?,?,?,?,?)", n_rows)
        if has_table(con, "hadith_translation"):
            for eid in own:
                con.execute("DELETE FROM hadith_translation_text WHERE substr(translation_id, 1, ?) = ?",
                            (len(eid) + 1, eid + "."))
                con.execute("DELETE FROM hadith_translation WHERE substr(id, 1, ?) = ?", (len(eid) + 1, eid + "."))
            con.executemany("INSERT INTO hadith_translation VALUES (?,?,?,?,?,?,?,?)", list(h_trans.values()))
            con.executemany("INSERT INTO hadith_translation_text VALUES (?,?,?,?,?)", h_text)
            con.execute("DROP TABLE IF EXISTS hadith_translation_note")
            con.execute(HADITH_NOTE_TABLE)
            con.executemany("INSERT INTO hadith_translation_note VALUES (?,?,?,?,?)", h_notes)
        con.execute("DROP TABLE IF EXISTS word_match")
        con.execute(WORD_MATCH_TABLE)
        con.execute(WORD_MATCH_INDEX)
        con.executemany("INSERT INTO word_match VALUES (?,?,?,?,?,?,?,?,?)", m_rows)
        con.execute("DROP TABLE IF EXISTS text_status")
        con.execute(STATUS_TABLE)
        con.executemany("INSERT INTO text_status VALUES (?,?,?,?,?)", s_rows)
        con.execute("DROP TABLE IF EXISTS quran_translation_page")
        con.execute(translation_pages.TABLE)
        con.executemany("INSERT INTO quran_translation_page VALUES (?,?,?,?,?)", page_rows(text))
        con.execute("DROP TABLE IF EXISTS quran_note_page")
        con.execute(translation_pages.NOTE_TABLE)
        con.executemany("INSERT INTO quran_note_page VALUES (?,?,?,?,?,?)", note_page_rows(text))
        con.execute("DROP TABLE IF EXISTS quran_translation_group")
        con.execute(translation_groups.TABLE)
        con.executemany("INSERT INTO quran_translation_group VALUES (?,?,?,?)", group_rows(text))
        if root.resolve().is_relative_to(common.PROJECT_ROOT) and con.execute(
                "SELECT count(*) FROM sqlite_master WHERE name = 'provenance'").fetchone()[0]:
            common.record_provenance(con, ["text.quran_translation_text", "text.quran_commentary", "verification",
                                           "person", "word_match", "text_status", "text.hadith_translation",
                                           "hadith_translation_note", "quran_translation_page", "quran_note_page",
                                           "quran_translation_group"],
                                     [f for f in (root / "books.csv", root / "corrections.csv", root / "verified.csv",
                                                  root / "people.csv", root / "own.csv", root / "status.csv",
                                                  *(root / translation_pages.FOLDER / f"{e}.csv" for e in text.pages),
                                                  *(root / translation_pages.NOTE_FOLDER / f"{e}.csv" for e in text.note_pages),
                                                  *(root / translation_groups.FOLDER / f"{e}.csv" for e in text.groups))
                                      if f.exists()],
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
            con.execute("DELETE FROM provenance WHERE table_name IN ('text.translation_text', 'text.commentary')")
    return len(t_rows) + len(n_rows) + len(v_rows) + len(h_text) + len(h_notes) + len(s_rows) + len(m_rows)


def page_rows(text: Text) -> list[tuple[str, int, int, int, int]]:
    return sorted((e, s, a, p.first, p.last) for e, pages in text.pages.items() for (s, a), p in pages.items())


def note_page_rows(text: Text) -> list[tuple[str, int, int, str, int, int]]:
    return sorted((e, *k, p.first, p.last) for e, pages in text.note_pages.items() for k, p in pages.items())


def group_rows(text: Text) -> list[tuple[str, int, int, int]]:
    return sorted((e, *g) for e, groups in text.groups.items() for g in groups)


def prove(con: sqlite3.Connection, text: Text) -> list[str]:
    """The database read back equals data/text/, character for character."""
    back = read_import(con, [*text.books, *text.own])
    want = sorted((*k, r["print"], r["verifier"], r["verified_at"]) for k, rs in text.verified.items() for r in rs)
    if sorted(con.execute("SELECT * FROM verification")) != want:
        return ["read back from the database, the verification table differs from verified.csv"]
    if sorted(con.execute("SELECT * FROM person")) != sorted(text.people.items()):
        return ["read back from the database, the person table differs from people.csv"]
    if sorted(con.execute("SELECT * FROM word_match")) != sorted(match_rows(text, word_ids(con))[0]):
        return ["read back from the database, word_match differs from the tags in data/text/"]
    want_s = sorted((e, at, no, r["status"], r["date"]) for (e, at, no), r in text.status.items())
    if (sorted(con.execute("SELECT * FROM text_status")) if has_table(con, "text_status") else []) != want_s:
        return ["read back from the database, text_status differs from status.csv"]
    if sorted(con.execute("SELECT * FROM quran_translation_page")) != page_rows(text):
        return ["read back from the database, quran_translation_page differs from data/text/"]
    if sorted(con.execute("SELECT * FROM quran_note_page")) != note_page_rows(text):
        return ["read back from the database, quran_note_page differs from data/text/"]
    if sorted(con.execute("SELECT * FROM quran_translation_group")) != group_rows(text):
        return ["read back from the database, quran_translation_group differs from data/text/"]
    if has_table(con, "hadith_translation_note"):
        h_back: dict[HKey, str] = {}
        for eid in text.own:
            n = len(eid) + 1
            for key, t in con.execute("SELECT hadith_key, text FROM hadith_translation_text "
                                      "WHERE substr(translation_id, 1, ?) = ?", (n, eid + ".")):
                h_back[(eid, key, "")] = t
            for key, no, t in con.execute("SELECT hadith_key, note_no, text FROM hadith_translation_note "
                                          "WHERE substr(translation_id, 1, ?) = ?", (n, eid + ".")):
                h_back[(eid, key, no)] = t
        if h_back != text.hadith:
            return ["read back from the database, the own hadith translations differ from data/text/"]
    elif text.hadith:
        return ["the own hadith translations were not written"]
    if back == text.passages:
        return []
    diff = [k for k in set(back) | set(text.passages) if back.get(k) != text.passages.get(k)]
    return [f"read back from the database, {len(diff):,} passages differ from data/text/, e.g. "
            + ", ".join(addr(k) for k in sorted(diff)[:5])]


# ---------------------------------------------------------------- run


def run(db: Path, root: Path, reports: Path, init: bool = False) -> int:
    print(f"{SCRIPT} v{VERSION}")
    if not db.exists():
        print(f"Missing input: {db}")
        return 1
    con = common.connect(db)
    try:
        imp = snapshot(con)
        editions = [e for e, in con.execute("SELECT edition_id FROM edition WHERE kind = 'translation' "
                                            "ORDER BY edition_id")]
        if init:
            if (root / "quran").exists() or (root / "books.csv").exists():
                print(f"  {root} already has text: --init writes it only once. Nothing written.")
                return 1
            root.mkdir(parents=True, exist_ok=True)
            n = write_text(root, imp, editions)
            print(f"  wrote {n:,} surah files for {len(editions)} editions")
        text = read_text(root)
        if text.errors:
            return fail(text.errors)
        check = compare(text, imp, set(editions) - set(text.own))
        if check.errors:
            return fail(check.errors)
        if errors := check_places(con, text) + check_notes_of(con, text):
            return fail(errors)
        rows = apply(con, text, root)
        check.counts.update(match_rows(text, word_ids(con))[2])
        errors = prove(con, text)
        if errors:
            return fail(errors)
    finally:
        con.close()
    write_report(reports, text, check, rows)
    for k, n in sorted(check.counts.items()):
        print(f"  {k}: {n:,}")
    print(f"  {len(text.books)} editions and {len(text.own)} of your own, {text.files:,} files, "
          f"{rows:,} rows written and read back equal")
    if check.import_changed:
        print(f"  The import changed under {len(check.import_changed)} of your corrections: see the report.")
    print(f"Report: {reports / '14_text.md'}")
    return 0


def fail(errors: list[str]) -> int:
    for x in errors[:50]:
        print(f"  FAIL {x}")
    if len(errors) > 50:
        print(f"  ... and {len(errors) - 50:,} more")
    print("Nothing written to the database.")
    return 1


def write_report(reports: Path, text: Text, check: Check, rows: int) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    per = Counter(k[0] for k in text.passages)
    notes = Counter(k[0] for k in text.passages if k[3])
    corr = Counter(k[0] for k in text.corrections)
    ver = Counter(k[0] for k in text.verified)
    lines = ["# 14 The text", "", f"Script `{SCRIPT}` v{VERSION}. All checks passed: the database's "
             "quran_translation_text and quran_commentary rows of these editions equal `data/text/`.", "",
             "| Edition | Format | Passages | Of them notes | Corrected | Verified |", "| --- | --- | --- | --- | --- | --- |",
             *[f"| {e} | {f} | {per[e]:,} | {notes[e]:,} | {corr[e]:,} | {ver[e]:,} |" for e, f in text.books.items()],
             *[f"| {e} (own) | plain | {per[e] + sum(1 for k in text.hadith if k[0] == e):,} | "
               f"{notes[e] + sum(1 for k in text.hadith if k[0] == e and k[2]):,} | - | - |" for e in text.own],
             "", "## Against the import", "", *[f"- {k}: {n:,}" for k, n in sorted(check.counts.items())],
             f"- rows written and read back: {rows:,}", ""]
    if check.import_changed:
        lines += ["## The import changed under these corrections", "",
                  *[f"- {addr(k)}" for k in check.import_changed], ""]
    (reports / "14_text.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--init", action="store_true", help="first run only: write data/text/ from the import")
    args = ap.parse_args()
    return run(common.CONTENT_DB, TEXT_DIR, common.REPORTS_DIR, init=args.init)


if __name__ == "__main__":
    sys.exit(main())
