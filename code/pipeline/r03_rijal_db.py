"""r03 - The rijal books of data/text/rijal/ copied into the database.

data/text/rijal/ is the text (r01 writes it; the user may correct it in the app, apply_edits.py lists
each correction). This script only copies and checks: each record is one row, its text exactly as in
its file (page markers included: the app hides what should not be seen). Nothing is matched or linked
here. Sources and decisions: code/docs/rijal-sources.md.

Keys (the user, 2026-12-23): book:edition:place, e.g. taqrib-al-tahdhib:dar-al-rashid-1406:622.

Tables (in output/content/content.sqlite; app_bundle.py ships them as rijal.sqlite)
    rijal_edition  one row per edition folder: edition_id, book, edition, title, author, editor,
                   publisher, printing, cite_as, copy_id, doc (edition.json as it is)
    rijal_entry    one row per record: key, edition_id, place, seq (reading order), kind (entry, ref,
                   head, intro), number (the printed number, ASCII digits), page and last_page (as
                   text: a page, 73, or in a book of volumes volume:page, 1:189), heads, note, text
    rijal_name     the name forms beside the entries (names.csv, r02): edition_id, place, n, part,
                   kind, text, match
    rijal_fact     an entry's grade, generation, death and book symbols (facts.csv, r02): edition_id,
                   place, grade, tabaqa, tabaqa_text, death, books, books_text
    rijal_editor   the footnotes of one page (vol-NN-editor.md, records editor:V:P as Tahdhib al-Kamal
                   has them, or vV:pP:editor as Tahdhib al-Tahdhib, 0.4): edition_id, page ('6:287'), text
                   as stored

The script stops, writing nothing, if entries.csv and the records differ (a place missing on either
side, another order, a key that is not edition:place), a key repeats, a name or fact row names a place
that is not an entry, or the database's text read back is not the files' text.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r03_rijal_db.py
Writes the tables above; output/reports/r03_rijal_db.md, .json (counts and keys only, never text).
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, record_provenance, utf8_console  # noqa: E402
from dict_text import read_csv  # noqa: E402
from hc_import import read_records  # noqa: E402

VERSION = "0.4"
SCRIPT = "r03_rijal_db.py"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "rijal"
TABLES = ["rijal_edition", "rijal_entry", "rijal_name", "rijal_fact", "rijal_editor"]
ENTRY_FIELDS = ["seq", "key", "place", "kind", "number", "page", "last_page", "heads", "note", "file"]
NAME_FIELDS = ["place", "n", "part", "kind", "text", "match"]
FACT_FIELDS = ["place", "grade", "tabaqa", "tabaqa_text", "death", "books", "books_text"]

SCHEMA = """
CREATE TABLE rijal_edition (
    edition_id TEXT PRIMARY KEY, book TEXT NOT NULL, edition TEXT NOT NULL, title TEXT NOT NULL,
    author TEXT NOT NULL, editor TEXT NOT NULL, publisher TEXT NOT NULL, printing TEXT NOT NULL,
    cite_as TEXT NOT NULL, copy_id TEXT NOT NULL, doc TEXT NOT NULL);
CREATE TABLE rijal_entry (
    key TEXT PRIMARY KEY, edition_id TEXT NOT NULL, place TEXT NOT NULL, seq INTEGER NOT NULL,
    kind TEXT NOT NULL, number TEXT, page TEXT, last_page TEXT, heads TEXT, note TEXT,
    text TEXT NOT NULL, UNIQUE (edition_id, place), UNIQUE (edition_id, seq));
CREATE TABLE rijal_name (
    edition_id TEXT NOT NULL, place TEXT NOT NULL, n INTEGER NOT NULL, part TEXT NOT NULL,
    kind TEXT NOT NULL, text TEXT NOT NULL, match TEXT NOT NULL, PRIMARY KEY (edition_id, place, n));
CREATE TABLE rijal_fact (
    edition_id TEXT NOT NULL, place TEXT NOT NULL, grade TEXT, tabaqa INTEGER, tabaqa_text TEXT,
    death TEXT, books TEXT, books_text TEXT, PRIMARY KEY (edition_id, place));
CREATE TABLE rijal_editor (
    edition_id TEXT NOT NULL, page TEXT NOT NULL, text TEXT NOT NULL, PRIMARY KEY (edition_id, page));
CREATE INDEX rijal_name_kind ON rijal_name (edition_id, kind);
"""


def none(v: str) -> str | None:
    return v if v != "" else None


def number(v: str) -> int | None:
    return int(v) if v != "" else None


def edition_folders(root: Path) -> list[Path]:
    """Every book/edition folder that holds an edition.json, in name order."""
    return sorted(p.parent for p in root.glob("*/*/edition.json"))


def editor_rows(folder: Path, eid: str) -> tuple[list[tuple], list[str], list[Path]]:
    """The editor's footnotes of an edition folder (vol-NN-editor.md), one row per page; problems; files."""
    rows, errors, files = [], [], []
    for f in sorted(folder.glob("vol-*-editor.md")):
        if not re.fullmatch(r"vol-\d\d-editor\.md", f.name):
            continue
        files.append(f)
        for place, text in read_records(f.read_text(encoding="utf-8")):
            m = re.fullmatch(r"editor:(\d+):(\d+)|v(\d+):p(\d+):editor", place)
            v, pg = (m[1] or m[3], m[2] or m[4]) if m else ("", "")
            if not m or int(v) != int(f.name[4:6]):
                errors.append(f"{eid}: {f.name}: {place} is not editor:<its volume>:<page> or "
                              "v<its volume>:p<page>:editor")
            else:
                rows.append((eid, f"{v}:{pg}", text))
    return rows, errors, files


def edition_rows(folder: Path) -> tuple[tuple, list[tuple], list[tuple], list[tuple], list[str], list[Path]]:
    """The rows of one edition folder, the problems found, and the files read."""
    doc_text = (folder / "edition.json").read_text(encoding="utf-8")
    doc = json.loads(doc_text)
    ed = doc["edition"]
    eid = ed["id"]
    errors: list[str] = []
    if eid != f"{folder.parent.name}:{folder.name}" or eid != f"{ed['book']}:{ed['edition']}":
        errors.append(f"{eid}: the id is not book:edition of its folder")
    edition = (eid, ed["book"], ed["edition"], ed["title"], ed["author"], ed["editor"], ed["publisher"],
               ed["printing"], ed["cite_as"], doc["copy"]["id"], doc_text)
    rows = read_csv(folder / "entries.csv")
    files = [folder / "edition.json", folder / "entries.csv"]
    texts: dict[str, list[tuple[str, str]]] = {}
    for name in dict.fromkeys(r["file"] for r in rows):
        files.append(folder / name)
        texts[name] = read_records((folder / name).read_text(encoding="utf-8"))
    by_file = Counter(r["file"] for r in rows)
    record_places = [p for name in texts for p, _ in texts[name]]
    if [r["place"] for r in rows] != record_places or sum(by_file.values()) != len(record_places):
        missing = sorted(set(record_places) ^ {r["place"] for r in rows})
        errors.append(f"{eid}: entries.csv and the records differ ({len(missing)} places on one side only, "
                      f"e.g. {missing[:3]}; or another order)")
    text_of = {p: t for name in texts for p, t in texts[name]}
    entries, seen = [], set()
    for n, r in enumerate(rows, 1):
        if r["key"] != f"{eid}:{r['place']}":
            errors.append(f"{r['key']}: not {eid}:<place>")
        if r["key"] in seen:
            errors.append(f"{r['key']}: repeated")
        seen.add(r["key"])
        if int(r["seq"]) != n:
            errors.append(f"{r['key']}: seq {r['seq']} is not row {n}")
        entries.append((r["key"], eid, r["place"], int(r["seq"]), r["kind"], none(r["number"]), none(r["page"]),
                        none(r["last_page"]), none(r["heads"]), none(r["note"]), text_of.get(r["place"], "")))
    places = {r["place"] for r in rows}
    names, facts = [], []
    if (folder / "names.csv").exists():
        files.append(folder / "names.csv")
        for r in read_csv(folder / "names.csv"):
            names.append((eid, r["place"], int(r["n"]), r["part"], r["kind"], r["text"], r["match"]))
    if (folder / "facts.csv").exists():
        files.append(folder / "facts.csv")
        for r in read_csv(folder / "facts.csv"):
            facts.append((eid, r["place"], none(r["grade"]), number(r["tabaqa"]), none(r["tabaqa_text"]),
                          none(r["death"]), none(r["books"]), none(r["books_text"])))
    for what, rs in (("names.csv", names), ("facts.csv", facts)):
        stray = sorted({x[1] for x in rs} - places)
        if stray:
            errors.append(f"{eid}: {what}: {len(stray)} places that are not records, e.g. {stray[:3]}")
    return edition, entries, names, facts, errors, files


def load(con: sqlite3.Connection, root: Path) -> tuple[list[dict], list[str], list[Path]]:
    """Drop and fill the tables from the folders under root; read the text back. (report, problems, files)"""
    for t in TABLES:
        con.execute(f"DROP TABLE IF EXISTS {t}")
    con.executescript(SCHEMA)
    report, errors, sources = [], [], []
    for folder in edition_folders(root):
        edition, entries, names, facts, errs, files = edition_rows(folder)
        eid = edition[0]
        editor, eerrs, efiles = editor_rows(folder, eid)
        errors += errs + eerrs
        sources += files + efiles
        con.execute("INSERT INTO rijal_edition VALUES (?,?,?,?,?,?,?,?,?,?,?)", edition)
        try:
            con.executemany("INSERT INTO rijal_entry VALUES (?,?,?,?,?,?,?,?,?,?,?)", entries)
            con.executemany("INSERT INTO rijal_name VALUES (?,?,?,?,?,?,?)", names)
            con.executemany("INSERT INTO rijal_fact VALUES (?,?,?,?,?,?,?,?)", facts)
            con.executemany("INSERT INTO rijal_editor VALUES (?,?,?)", editor)
        except sqlite3.IntegrityError as e:
            errors.append(f"{eid}: {e}")
            continue
        back = [t for (t,) in con.execute("SELECT text FROM rijal_entry WHERE edition_id = ? ORDER BY seq", (eid,))]
        if back != [e[10] for e in entries]:
            errors.append(f"{eid}: the database's text is not the files' text")
        notes = [t for (t,) in con.execute("SELECT text FROM rijal_editor WHERE edition_id = ? ORDER BY rowid", (eid,))]
        if notes != [e[2] for e in editor]:
            errors.append(f"{eid}: the database's editor notes are not the files' text")
        report.append({"edition": eid, "records": len(entries), "kinds": dict(Counter(e[4] for e in entries)),
                       "name_rows": len(names), "name_kinds": dict(sorted(Counter(n[4] for n in names).items())),
                       "fact_rows": len(facts), "with_tabaqa": sum(1 for f in facts if f[3] is not None),
                       "editor_pages": len(editor), "files": [f.relative_to(root).as_posix() for f in files],
                       "editor_files": len(efiles)})
    return report, errors, sources


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    con = sqlite3.connect(CONTENT_DB)
    try:
        report, errors, sources = load(con, TEXT_DIR)
        if errors:
            con.rollback()
            for x in errors[:50]:
                print(x)
            raise SystemExit(f"{len(errors)} problems: nothing written to the database")
        record_provenance(con, TABLES, sources, PROJECT_ROOT, SCRIPT, VERSION)
        con.commit()
    finally:
        con.close()
    path = REPORTS_DIR / "r03_rijal_db.md"
    L = [f"# {SCRIPT} v{VERSION}", "", "The rijal books of `data/text/rijal/` in the database. Counts and keys only. "
         "The database's text was read back and equals the files' text.", ""]
    for r in report:
        L += [f"## {r['edition']}", "", f"- Records: {r['records']:,}: {r['kinds']}.",
              f"- Name rows: {r['name_rows']:,}: {r['name_kinds']}.",
              f"- Fact rows: {r['fact_rows']:,}; with a generation: {r['with_tabaqa']:,}.",
              f"- Editor's footnotes: {r['editor_pages']:,} pages in {r['editor_files']} files.",
              f"- Files: {', '.join(r['files'])}.", ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L), encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps({"version": VERSION, "editions": report}, indent=1) + "\n",
                                         encoding="utf-8")
    for r in report:
        print(f"{r['edition']}: {r['records']:,} records, {r['name_rows']:,} name rows, {r['fact_rows']:,} facts, "
              f"{r['editor_pages']:,} editor pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
