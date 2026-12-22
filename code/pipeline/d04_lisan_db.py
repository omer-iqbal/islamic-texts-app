"""d04 - Lisan al-'Arab from data/text/ copied into the database, with its root links.

data/text/dictionaries/lisan-al-arab/dar-sadir-1414/ is the text, its entry list, its pages and its
root links (written by d01, d02 and d03, tracked by Git). This script only copies and checks them,
and decides nothing (CLAUDE.md: the database is rebuilt from data/text alone). Each record is one
row, its text exactly as in its file (page markers, note marks, the copies' own markup: the app hides
what should not be seen).

Tables (in output/content/content.sqlite; app_bundle.py copies what the app reads to lane.sqlite)
    lisan_edition    edition_id, book, about: edition.json as it is (the edition and every copy used)
    lisan_record     place (the key's last part: the root as printed, 'head:V:P', 'vol:V'), seq (the
                     book's order), key, kind (entry | head | volume), root_bw, vol, page, last_vol,
                     last_page, copies, text: entries.csv with each record's text
    lisan_note       place ('editor:V:P'), vol, page, text: the editors' footnotes of a page
    lisan_page       seq, vol, page, copy, letters, vowel_marks, footnotes, note: pages.csv as it is
    lisan_root_link  root_bw (QAC's key), rank, place, rule: roots.csv as it is
    lisan_word       root_bw, lemma_ar, place, occurrence, word, rule: words.csv as it is (d05: where
                     Lisan explains a word); empty when there is no words.csv

Checks (any failure: nothing is committed)
    the records of the volume files, in order, are the rows of entries.csv that have a seq, place by
    place and file by file; no place twice; the notes are keyed editor:V:P; roots.csv passes d03's
    checks against the entries; words.csv: one row a word, each place one of its root's linked
    entries, and the word's text there as often as its occurrence says; edition.json reads; the database's text, read back, is the files'.

Usage (from the project root, after d01..d03)
    python code/pipeline/d04_lisan_db.py

Writes
    the tables above; output/reports/d04_lisan_db.md, .json (counts and keys only, never text)
"""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d01_lisan_import as d01  # noqa: E402
import d03_lisan_roots as d03  # noqa: E402
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, record_provenance, utf8_console  # noqa: E402
from hc_import import read_records  # noqa: E402

SCRIPT = "d04_lisan_db.py"
VERSION = "0.2"
EDITION_ID = f"{d01.BOOK}:{d01.EDITION['id']}"
TABLES = ["lisan_edition", "lisan_record", "lisan_note", "lisan_page", "lisan_root_link", "lisan_word"]
WORD_FIELDS = ["root_bw", "lemma_ar", "place", "occurrence", "word", "rule"]
NOTE = re.compile(r"^editor:(\d+):(\d+)$")

SCHEMA = """
CREATE TABLE lisan_edition (edition_id TEXT PRIMARY KEY, book TEXT NOT NULL, about TEXT NOT NULL);
CREATE TABLE lisan_record (
    place TEXT PRIMARY KEY, seq INTEGER NOT NULL UNIQUE, key TEXT NOT NULL, kind TEXT NOT NULL,
    root_bw TEXT, vol INTEGER NOT NULL, page INTEGER, last_vol INTEGER, last_page INTEGER,
    copies TEXT NOT NULL, text TEXT NOT NULL);
CREATE TABLE lisan_note (
    place TEXT PRIMARY KEY, vol INTEGER NOT NULL, page INTEGER NOT NULL, text TEXT NOT NULL);
CREATE TABLE lisan_page (
    seq INTEGER PRIMARY KEY, vol INTEGER NOT NULL, page INTEGER, copy TEXT NOT NULL, letters INTEGER NOT NULL,
    vowel_marks REAL NOT NULL, footnotes INTEGER NOT NULL, note TEXT NOT NULL);
CREATE TABLE lisan_root_link (
    root_bw TEXT NOT NULL, rank INTEGER NOT NULL, place TEXT NOT NULL, rule TEXT NOT NULL,
    PRIMARY KEY (root_bw, rank));
CREATE TABLE lisan_word (
    root_bw TEXT NOT NULL, lemma_ar TEXT NOT NULL, place TEXT NOT NULL, occurrence INTEGER NOT NULL,
    word TEXT NOT NULL, rule TEXT NOT NULL, PRIMARY KEY (root_bw, lemma_ar)) WITHOUT ROWID;
"""


# ---------------------------------------------------------------- reading (tested)

def csv_rows(content: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(content)))


def num(s: str) -> int | None:
    return int(s) if s else None


def record_rows(entries: list[dict], files: list[tuple[str, str]]) -> tuple[list[tuple], list[str]]:
    """One row per record of the volume files [(name, content)], with its entries.csv row; errors
    where the files and entries.csv disagree."""
    listed = [e for e in entries if e["seq"]]
    records = [(name, place, text) for name, content in files for place, text in read_records(content)]
    errors = []
    if [(e["file"], e["place"]) for e in listed] != [(n, p) for n, p, _ in records]:
        errors.append(f"the records of the files ({len(records)}) are not entries.csv's ({len(listed)}), "
                      "place by place")
        return [], errors
    if [int(e["seq"]) for e in listed] != list(range(1, len(listed) + 1)):
        errors.append("entries.csv: seq does not run 1, 2, ...")
    rows = [(e["place"], int(e["seq"]), e["key"], e["kind"], e["root_bw"] or None, int(e["vol"]), num(e["page"]),
             num(e["last_vol"]), num(e["last_page"]), e["copies"], text)
            for e, (_, _, text) in zip(listed, records)]
    if len({r[0] for r in rows}) != len(rows):
        errors.append("a place is used twice")
    return rows, errors


def note_rows(files: list[tuple[str, str]]) -> tuple[list[tuple], list[str]]:
    rows, errors = [], []
    for _name, content in files:
        for place, text in read_records(content):
            m = NOTE.match(place)
            if not m:
                errors.append(f"not a note key: {place}")
                continue
            rows.append((place, int(m[1]), int(m[2]), text))
    if len({r[0] for r in rows}) != len(rows):
        errors.append("a note place is used twice")
    return rows, errors


def page_rows(pages: list[dict]) -> list[tuple]:
    return [(int(p["seq"]), int(p["vol"]), num(p["page"]), p["copy"], int(p["letters"]), float(p["vowel_marks"]),
             int(p["footnotes"]), p["note"]) for p in pages]


def link_rows(links: list[dict], records: list[tuple]) -> tuple[list[tuple], list[str]]:
    if links and list(links[0].keys()) != d03.FIELDS:
        return [], [f"roots.csv: the columns are not {d03.FIELDS}"]
    rows = [dict(r, rank=int(r["rank"])) for r in links]
    entries = {r[0] for r in records if r[3] == "entry"}
    return [(r["root_bw"], r["rank"], r["place"], r["rule"]) for r in rows], d03.check(rows, entries)


def word_rows(words: list[dict], links: list[tuple], records: list[tuple]) -> tuple[list[tuple], list[str]]:
    """words.csv's rows, checked: the columns; each place one of its root's entries; the word's text in
    that entry at least as often as its occurrence; a word once."""
    if words and list(words[0].keys()) != WORD_FIELDS:
        return [], [f"words.csv: the columns are not {WORD_FIELDS}"]
    linked = {(r[0], r[2]) for r in links}
    texts = {r[0]: r[10] for r in records}
    rows, errors = [], []
    for w in words:
        n = int(w["occurrence"])
        if (w["root_bw"], w["place"]) not in linked:
            errors.append(f"words.csv: {w['root_bw']} -> {w['place']} is not one of the root's entries")
        elif not w["word"] or n < 1 or texts.get(w["place"], "").count(w["word"]) < n:
            errors.append(f"words.csv: {w['root_bw']} in {w['place']}: the word is not there {n} times")
        rows.append((w["root_bw"], w["lemma_ar"], w["place"], n, w["word"], w["rule"]))
    if len({r[:2] for r in rows}) != len(rows):
        errors.append("words.csv: a word is listed twice")
    return rows, errors


def volume_files(folder: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(name, content) of the volume files and of the editor files, in order."""
    read = lambda p: (p.name, p.read_bytes().decode("utf-8"))  # noqa: E731
    vols = [read(p) for p in sorted(folder.glob("vol-*.md")) if not p.name.endswith("-editor.md")]
    return vols, [read(p) for p in sorted(folder.glob("vol-*-editor.md"))]


# ---------------------------------------------------------------- run

def run(folder: Path = d01.TEXT_DIR, db: Path = CONTENT_DB) -> dict:
    text = lambda name: (folder / name).read_bytes().decode("utf-8")  # noqa: E731
    vols, editors = volume_files(folder)
    about = text("edition.json")
    json.loads(about)
    records, errors = record_rows(csv_rows(text("entries.csv")), vols)
    notes, e2 = note_rows(editors)
    links, e3 = link_rows(csv_rows(text("roots.csv")), records)
    pages = page_rows(csv_rows(text("pages.csv")))
    has_words = (folder / "words.csv").exists()
    words, e4 = word_rows(csv_rows(text("words.csv")), links, records) if has_words else ([], [])
    errors += e2 + e3 + e4
    if errors:
        raise SystemExit("data/text fails the checks, nothing written:\n  " + "\n  ".join(errors[:20]))
    con = sqlite3.connect(db)
    try:
        for t in TABLES:
            con.execute(f"DROP TABLE IF EXISTS {t}")
        con.executescript(SCHEMA)
        con.execute("INSERT INTO lisan_edition VALUES (?,?,?)", (EDITION_ID, d01.BOOK, about))
        con.executemany("INSERT INTO lisan_record VALUES (?,?,?,?,?,?,?,?,?,?,?)", records)
        con.executemany("INSERT INTO lisan_note VALUES (?,?,?,?)", notes)
        con.executemany("INSERT INTO lisan_page VALUES (?,?,?,?,?,?,?,?)", pages)
        con.executemany("INSERT INTO lisan_root_link VALUES (?,?,?,?)", links)
        con.executemany("INSERT INTO lisan_word VALUES (?,?,?,?,?,?)", words)
        # Read back: the database's text is the files' text.
        back = "".join(t for (t,) in con.execute("SELECT text FROM lisan_record ORDER BY seq"))
        if back != "".join(t for _, c in vols for _, t in read_records(c)):
            raise SystemExit("the database's records are not the files' text: nothing written")
        back = "".join(t for (t,) in con.execute("SELECT text FROM lisan_note ORDER BY vol, page"))
        if back != "".join(t for _, c in editors for _, t in read_records(c)):
            raise SystemExit("the database's notes are not the files' text: nothing written")
        sources = [folder / n for n in ("edition.json", "entries.csv", "pages.csv", "roots.csv")]
        sources += [folder / "words.csv"] if has_words else []
        sources += [folder / n for n, _ in vols + editors]
        root = PROJECT_ROOT if folder.resolve().is_relative_to(PROJECT_ROOT) else folder
        record_provenance(con, TABLES, sources, root, SCRIPT, VERSION)
        con.commit()
    finally:
        con.close()
    kinds = Counter(r[3] for r in records)
    return {"script": SCRIPT, "version": VERSION, "edition": EDITION_ID, "records": len(records),
            "records_by_kind": dict(kinds), "notes": len(notes), "pages": len(pages),
            "pages_by_copy": dict(Counter(p[3] for p in pages)), "root_links": len(links),
            "root_keys": len({r[0] for r in links}), "links_by_rule": dict(Counter(r[3] for r in links)),
            "entries_linked": len({r[2] for r in links}),
            "word_places": len(words), "words_by_rule": dict(Counter(r[5] for r in words)),
            "text_characters": sum(len(r[10]) for r in records), "note_characters": sum(len(r[3]) for r in notes)}


def write_report(r: dict, path: Path) -> None:
    lines = [f"# {SCRIPT} v{VERSION}", "", f"Edition `{r['edition']}`, from data/text as it is.", "",
             "| what | count |", "|---|---:|"]
    lines += [f"| {k.replace('_', ' ')} | {v} |" for k, v in r.items()
              if isinstance(v, int) and k not in ("version",)]
    for k in ("records_by_kind", "pages_by_copy", "links_by_rule", "words_by_rule"):
        lines += ["", f"{k.replace('_', ' ')}: " + ", ".join(f"{a} {b}" for a, b in sorted(r[k].items()))]
    lines += ["", "The database's records and notes were read back and equal the files' text. The links are "
              "roots.csv as it is, checked: every place an entry, ranks in order, keys in QAC's letters. The word "
              "places are words.csv as it is, checked: each in one of its root's entries, the word there."]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(r, indent=1), encoding="utf-8")


def main() -> int:
    utf8_console()
    r = run()
    write_report(r, REPORTS_DIR / "d04_lisan_db.md")
    print(f"{r['edition']}: {r['records']} records {r['records_by_kind']}; {r['notes']} note pages; "
          f"{r['pages']} pages; {r['root_links']} root links ({r['root_keys']} keys)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
