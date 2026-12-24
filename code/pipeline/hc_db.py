"""hc_db - The hadith commentaries of data/text/hadith-commentary/ copied into the database.

data/text/hadith-commentary/ is the text (written by hc_import.py, tracked by Git; the user may
correct it to match the print). This script copies it as it is: each record is one row, its text
exactly as in its file (page markers and the copy's own tags included: the app hides what should
not be seen). Nothing is joined or cut. The log of the whole import, and what the app needs to
show it, is code/docs/hadith-commentary-import-log.md.

Keys (the user, 2026-12-21): book:edition:place, e.g. fath-al-bari:salafiyya-1380:52.

Tables (in output/content/content.sqlite; app_bundle.py leaves them out until the app reads them)
    hadith_commentary_edition  one row per edition, from editions.csv
    hadith_commentary          one row per record: key, edition_id ('fath-al-bari:salafiyya-1380'),
                               collection, place ('52', '1541-1542', 'text:5', 'head:6:12', 'vol:7',
                               'intro'), seq (reading order in the work), hadith_key, last_hadith_key,
                               other_hadith_key (a conflict: the hadith whose text the record
                               carries), number (as the copy prints it), linked_by, first_page and
                               last_page ('V:P': the print's pages the record is on, for citing),
                               text
    hadith_commentary_link     hadith_key, edition_id, place, how: the records to show under a hadith.
                                   record  the hadith the record is keyed to (every hadith of a
                                           range; a record merged into another points to that one)
                                   other   a conflicting record's other hadith (its text is this one's)
    hadith_commentary_editor   key, edition_id, place ('editor:6:629'), page ('6:629'), text: the
                               modern editor's footnotes of one page, as the source gives them
    hadith_commentary_chapter  edition_id, place (a heading: 'head:6:12'), record (the record that holds
                               it: the place itself, or the hadith record it shares a line with),
                               collection, book_no, chapter_no (NULL for a book), title_dice, hadith:
                               our book or chapter each heading is, from chapters.csv (hc_chapters.py)
    hadith_verification        key, edition_id, place, print, verifier, verified_at: from
                               data/text/hadith-commentary/verified.csv (key, print, verifier,
                               verified_at, seal); a seal is the SHA-256 of the record's text, and
                               one that no longer matches stops the script

The script stops if a record has no link row (or a link row no record), a hadith key is not one of
our hadith, a key repeats, a verification does not match, or the database's text read back is not
the files' text.

Usage (from the project root, after 14_text.py has written people.csv's table)
    python code/pipeline/hc_db.py

Writes
    the tables above; output/reports/hc_db.md, .json (counts and keys only, never text)
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, record_provenance, utf8_console  # noqa: E402
from hc_import import EDITION_FIELDS, LINK_FIELDS, PAGE_MARK, TEXT_DIR, read_records  # noqa: E402

VERSION = "0.3"
SCRIPT = "hc_db.py"
TABLES = ["hadith_commentary_edition", "hadith_commentary", "hadith_commentary_link", "hadith_commentary_editor",
          "hadith_commentary_chapter", "hadith_verification"]
CHAPTER_FIELDS = ["place", "record", "collection", "book_no", "chapter_no", "title_dice", "hadith"]
PAGE_N = re.compile(r'<page n="([^"<>]*)"/>')
EDITOR = re.compile(r"^editor:([^:]+:\d+)$")
NUMBERED = re.compile(r"^([a-z]+):(\d+)$")
VERIFIED_FIELDS = ["key", "print", "verifier", "verified_at", "seal"]

SCHEMA = """
CREATE TABLE hadith_commentary_edition (
    edition_id TEXT PRIMARY KEY, work TEXT NOT NULL, edition TEXT NOT NULL, collection TEXT NOT NULL,
    title TEXT NOT NULL, author TEXT NOT NULL, print TEXT NOT NULL, source TEXT NOT NULL,
    shamela_id TEXT NOT NULL, pages_sha256 TEXT NOT NULL, left_out TEXT NOT NULL);
CREATE TABLE hadith_commentary (
    key TEXT PRIMARY KEY, edition_id TEXT NOT NULL, collection TEXT NOT NULL, place TEXT NOT NULL,
    seq INTEGER NOT NULL, hadith_key TEXT, last_hadith_key TEXT, other_hadith_key TEXT, number TEXT,
    linked_by TEXT NOT NULL, first_page TEXT, last_page TEXT, text TEXT NOT NULL,
    UNIQUE (edition_id, place));
CREATE INDEX hadith_commentary_seq ON hadith_commentary (edition_id, seq);
CREATE INDEX hadith_commentary_hadith ON hadith_commentary (hadith_key, edition_id);
CREATE TABLE hadith_commentary_link (
    hadith_key TEXT NOT NULL, edition_id TEXT NOT NULL, place TEXT NOT NULL, how TEXT NOT NULL,
    PRIMARY KEY (hadith_key, edition_id, place)) WITHOUT ROWID;
CREATE TABLE hadith_commentary_editor (
    key TEXT PRIMARY KEY, edition_id TEXT NOT NULL, place TEXT NOT NULL, page TEXT NOT NULL,
    text TEXT NOT NULL);
CREATE TABLE hadith_commentary_chapter (
    edition_id TEXT NOT NULL, place TEXT NOT NULL, record TEXT NOT NULL, collection TEXT NOT NULL,
    book_no INTEGER NOT NULL, chapter_no INTEGER, title_dice REAL NOT NULL, hadith TEXT NOT NULL,
    PRIMARY KEY (edition_id, place));
CREATE INDEX hadith_commentary_chapter_ours ON hadith_commentary_chapter (collection, chapter_no);
CREATE TABLE hadith_verification (
    key TEXT NOT NULL, edition_id TEXT NOT NULL, place TEXT NOT NULL, print TEXT NOT NULL,
    verifier TEXT NOT NULL, verified_at TEXT NOT NULL);
CREATE INDEX hadith_verification_key ON hadith_verification (key);
"""


# ---------------------------------------------------------------- reading (tested)

def edition_files(folder: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[dict]]:
    """(name, content) of the volume files in reading order (the order links.csv names them), of the
    editor files, and the links.csv rows."""
    with open(folder / "links.csv", encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        if rd.fieldnames != LINK_FIELDS:
            raise SystemExit(f"{folder.name}/links.csv: columns are not {LINK_FIELDS}")
        links = list(rd)
    order = list(dict.fromkeys(r["file"] for r in links if r["file"]))
    vols = {p.name for p in folder.glob("vol-*.md") if not p.name.endswith("-editor.md")}
    if set(order) != vols:
        raise SystemExit(f"{folder.name}: links.csv names {sorted(order)}, the folder has {sorted(vols)}")

    def read(name: str) -> tuple[str, str]:
        return name, (folder / name).read_bytes().decode("utf-8")
    editors = [read(p.name) for p in sorted(folder.glob("vol-*-editor.md"))]
    return [read(n) for n in order], editors, links


def record_rows(edition_id: str, collection: str, files: list[tuple[str, str]],
                links: list[dict]) -> tuple[list[tuple], list[str]]:
    """One row per record, in file order, and the problems found. A record's first page is its own
    first marker when it starts with one, else the last marker before it; its last page is the last
    marker up to its end."""
    by_place = {r["place"]: r for r in links if not r["merged_into"]}
    rows, errors, page, seq = [], [], None, 0
    seen = set()
    for _name, content in files:
        for place, text in read_records(content):
            lk = by_place.get(place)
            if lk is None:
                errors.append(f"{place}: no row in links.csv")
                lk = {}
            marks = PAGE_N.findall(text)
            first = marks[0] if PAGE_MARK.match(text) else page
            if marks:
                page = marks[-1]
            seq += 1
            seen.add(place)
            rows.append((f"{edition_id}:{place}", edition_id, collection, place, seq,
                         lk.get("hadith_key") or None, lk.get("last_hadith_key") or None,
                         lk.get("other_hadith_key") or None, lk.get("number") or None,
                         lk.get("linked_by") or "", first, page, text))
    errors += [f"{p}: in links.csv, not in the files" for p in sorted(set(by_place) - seen)]
    return rows, errors


def span(first: str, last: str | None) -> list[str]:
    """The hadith keys from first to last: 'bukhari:1541' to 'bukhari:1543' gives three."""
    a, b = NUMBERED.match(first), NUMBERED.match(last or "")
    if not last or last == first:
        return [first]
    if not (a and b and a[1] == b[1] and int(a[2]) < int(b[2])):
        raise ValueError(f"not a range of hadith keys: {first} .. {last}")
    return [f"{a[1]}:{n}" for n in range(int(a[2]), int(b[2]) + 1)]


def link_rows(edition_id: str, links: list[dict]) -> list[tuple]:
    """(hadith_key, edition_id, place, how): every hadith a record speaks of, once per record. how 'matn': the
    hadith's own text, given apart from the commentary on it (hc_setout.py)."""
    out: dict[tuple[str, str], str] = {}
    for r in links:
        if not r["hadith_key"]:
            continue
        place = r["merged_into"] or r["place"]
        for k in span(r["hadith_key"], r["last_hadith_key"]):
            out[(k, place)] = "matn" if r["linked_by"] == "matn" else "record"
        if r["other_hadith_key"]:
            out.setdefault((r["other_hadith_key"], place), "other")
    return [(k, edition_id, place, how) for (k, place), how in out.items()]


def matn_errors(links: list[dict]) -> list[str]:
    """A hadith's text that stands apart (matn:<n>) is shown with the record on the same hadith: one that has no
    such record, or two such texts for one hadith, would be hidden."""
    has = {r["hadith_key"] for r in links if r["hadith_key"] and r["linked_by"] != "matn" and not r["merged_into"]}
    matns = [r for r in links if r["linked_by"] == "matn"]
    out = [f"{r['place']}: no record on {r['hadith_key']} to show it with" for r in matns if r["hadith_key"] not in has]
    out += [f"{r['place']}: merged into {r['merged_into']}" for r in matns if r["merged_into"]]
    keys = [r["hadith_key"] for r in matns]
    return out + [f"{k}: {keys.count(k)} texts apart" for k in sorted(set(keys)) if keys.count(k) > 1]


def editor_rows(edition_id: str, files: list[tuple[str, str]]) -> list[tuple]:
    rows = []
    for _name, content in files:
        for place, text in read_records(content):
            m = EDITOR.match(place)
            if not m:
                raise SystemExit(f"{edition_id}: not an editor key: {place}")
            rows.append((f"{edition_id}:{place}", edition_id, place, m[1], text))
    return rows


def verification_rows(rows: list[dict], texts: dict[str, tuple[str, str, str]],
                      people: set[str]) -> tuple[list[tuple], list[str]]:
    """(key, edition_id, place, print, verifier, verified_at) of verified.csv's rows, and the problems:
    a key that is no record, a verifier not in people.csv, a seal that is not the text's SHA-256."""
    out, errors = [], []
    for i, r in enumerate(rows, start=2):
        t = texts.get(r["key"])
        if t is None:
            errors.append(f"verified.csv line {i}: {r['key']} is no record")
            continue
        if r["verifier"] not in people:
            errors.append(f"verified.csv line {i}: verifier {r['verifier']!r} is not in people.csv")
        if hashlib.sha256(t[2].encode("utf-8")).hexdigest() != r["seal"]:
            errors.append(f"verified.csv line {i}: {r['key']}: the text changed since it was verified")
        out.append((r["key"], t[0], t[1], r["print"], r["verifier"], r["verified_at"]))
    return out, errors


def chapter_rows(edition_id: str, rows: list[dict], records: set[str], links: list[dict],
                 books: set[tuple[str, int]], chapters: set[tuple[str, int, int]]) -> tuple[list[tuple], list[str]]:
    """The rows of chapters.csv for the table, and the problems: a place that is not a heading of the
    edition, a record that does not hold it, a book or chapter that is not ours."""
    merged = {r["place"]: r["merged_into"] for r in links if r["merged_into"]}
    out, errors = [], []
    for r in rows:
        p, rec = r["place"], r["record"]
        if not p.startswith("head:") or not (p == rec and p in records or merged.get(p) == rec and rec in records):
            errors.append(f"chapters.csv: {p}: not a heading held by record {rec}")
        ch = int(r["chapter_no"]) if r["chapter_no"] else None
        b = int(r["book_no"])
        if (r["collection"], b) not in books or ch is not None and (r["collection"], b, ch) not in chapters:
            errors.append(f"chapters.csv: {p}: book {b} chapter {ch} is not ours")
        out.append((edition_id, p, rec, r["collection"], b, ch, float(r["title_dice"]), r["hadith"]))
    return out, errors


# ---------------------------------------------------------------- run

def read_csv(path: Path, fields: list[str]) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        if rd.fieldnames != fields:
            raise SystemExit(f"{path.relative_to(PROJECT_ROOT).as_posix()}: columns are not {fields}")
        return list(rd)


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    editions = read_csv(TEXT_DIR / "editions.csv", EDITION_FIELDS)
    verified = read_csv(TEXT_DIR / "verified.csv", VERIFIED_FIELDS)
    people = {r["person_id"] for r in read_csv(PROJECT_ROOT / "data" / "text" / "people.csv", ["person_id", "name"])}
    con = sqlite3.connect(CONTENT_DB)
    try:
        ours = {k for (k,) in con.execute("SELECT key FROM hadith")}
        sizes = dict(con.execute("SELECT collection, count(*) FROM hadith GROUP BY collection"))
        our_books = set(con.execute("SELECT collection, book_no FROM hadith_book"))
        our_chapters = set(con.execute("SELECT collection, book_no, chapter_no FROM hadith_chapter"))
        for t in TABLES:
            con.execute(f"DROP TABLE IF EXISTS {t}")
        con.executescript(SCHEMA)
        report, errors, texts = [], [], {}
        sources = [TEXT_DIR / "editions.csv", TEXT_DIR / "verified.csv"]
        for e in editions:
            eid = e["edition_id"]
            if eid != f"{e['work']}:{e['edition']}":
                raise SystemExit(f"editions.csv: {eid} is not work:edition")
            con.execute(f"INSERT INTO hadith_commentary_edition VALUES ({','.join('?' * len(EDITION_FIELDS))})",
                        [e[f] for f in EDITION_FIELDS])
            folder = TEXT_DIR / e["work"] / e["edition"]
            files, editors, links = edition_files(folder)
            sources += [folder / n for n, _ in files + editors] + [folder / "links.csv"]
            records, errs = record_rows(eid, e["collection"], files, links)
            errs += matn_errors(links)
            hl = link_rows(eid, links)
            ed = editor_rows(eid, editors)
            errs += [f"{k}: not one of our hadith" for k in sorted({r[0] for r in hl} - ours)]
            errors += [f"{eid}: {x}" for x in errs]
            con.executemany("INSERT INTO hadith_commentary VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", records)
            con.executemany("INSERT INTO hadith_commentary_link VALUES (?,?,?,?)", hl)
            con.executemany("INSERT INTO hadith_commentary_editor VALUES (?,?,?,?,?)", ed)
            chapters = []
            if (folder / "chapters.csv").exists():
                sources.append(folder / "chapters.csv")
                chapters, errs2 = chapter_rows(eid, read_csv(folder / "chapters.csv", CHAPTER_FIELDS),
                                               {r[3] for r in records}, links, our_books, our_chapters)
                errors += [f"{eid}: {x}" for x in errs2]
                con.executemany("INSERT INTO hadith_commentary_chapter VALUES (?,?,?,?,?,?,?,?)", chapters)
            # Read back: the database's text is the files' text.
            for table, fs in (("hadith_commentary", files), ("hadith_commentary_editor", editors)):
                order = "seq" if table == "hadith_commentary" else "rowid"
                back = [t for (t,) in con.execute(f"SELECT text FROM {table} WHERE edition_id = ? ORDER BY {order}",
                                                  (eid,))]
                if back != [t for _, c in fs for _, t in read_records(c)]:
                    errors.append(f"{eid}: {table}: the database's text is not the files' text")
            texts.update({r[0]: (eid, r[3], r[12]) for r in records})
            texts.update({r[0]: (eid, r[2], r[4]) for r in ed})
            linked = {r[0] for r in hl}
            report.append({
                "edition": eid, "collection": e["collection"], "records": len(records),
                "records_by_link": dict(sorted(Counter(r[9] for r in records).items())),
                "hadith_in_collection": sizes.get(e["collection"], 0),
                "hadith_with_a_record": len(linked & ours),
                "hadith_without": sizes.get(e["collection"], 0) - len(linked & ours),
                "hadith_with_two_or_more": sum(1 for v in Counter(r[0] for r in hl if r[3] != "matn").values() if v > 1),
                "links": dict(Counter(r[3] for r in hl)),
                "conflicts": [(r[3], r[5], r[7], r[10]) for r in records if r[9] == "conflict"],
                "records_without_page": sum(1 for r in records if r[10] is None),
                "records_over_several_pages": sum(1 for r in records if r[10] != r[11]),
                "records_over_two_volumes": sum(1 for r in records if r[10] and r[10].split(":")[0] != r[11].split(":")[0]),
                "editor_records": len(ed),
                "headings_linked_to_a_book": sum(1 for r in chapters if r[5] is None),
                "headings_linked_to_a_chapter": sum(1 for r in chapters if r[5] is not None),
                "chapters_linked": len({(r[3], r[5]) for r in chapters if r[5] is not None}),
                "chapters_in_collection": sum(1 for c in our_chapters if c[0] == e["collection"]),
            })
        ver, errs = verification_rows(verified, texts, people)
        errors += errs
        if errors:
            con.rollback()
            for x in errors[:50]:
                print(x)
            raise SystemExit(f"{len(errors)} problems: nothing written to the database")
        con.executemany("INSERT INTO hadith_verification VALUES (?,?,?,?,?,?)", ver)
        record_provenance(con, TABLES, sources, PROJECT_ROOT, SCRIPT, VERSION)
        con.commit()
    finally:
        con.close()
    write_report(report, len(ver), REPORTS_DIR / "hc_db.md")
    for r in report:
        print(f"{r['edition']}: {r['records']:,} records; {r['hadith_with_a_record']:,} of "
              f"{r['hadith_in_collection']:,} hadith have one; editor {r['editor_records']:,}")
    return 0


def write_report(report: list[dict], verified: int, path: Path) -> None:
    L = [f"# {SCRIPT} v{VERSION}", "",
         "The hadith commentaries of `data/text/hadith-commentary/` in the database. Counts and keys only. "
         "The database's text was read back and equals the files' text.", ""]
    for r in report:
        L += [f"## {r['edition']} ({r['collection']})", "",
              f"- Records: {r['records']:,}: " + ", ".join(f"{k} {v:,}" for k, v in r["records_by_link"].items()) + ".",
              f"- Our hadith with a record: {r['hadith_with_a_record']:,} of {r['hadith_in_collection']:,} "
              f"({r['hadith_without']:,} without); with two or more: {r['hadith_with_two_or_more']:,}.",
              f"- Links: {r['links']}.",
              f"- Pages: records without a page {r['records_without_page']}; over several pages "
              f"{r['records_over_several_pages']:,}; over two volumes {r['records_over_two_volumes']}.",
              f"- Editor records: {r['editor_records']:,}.",
              f"- Headings linked (chapters.csv): to a book {r['headings_linked_to_a_book']}, to a chapter "
              f"{r['headings_linked_to_a_chapter']:,}; our chapters with a heading {r['chapters_linked']:,} of "
              f"{r['chapters_in_collection']:,}.", "",
              "| Conflict: place | Its number names | Its text is | First page |", "|---|---|---|---|"]
        L += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in r["conflicts"]]
        L.append("")
    L.append(f"Verified records: {verified}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps({"verified": verified, "editions": report}, indent=1,
                                                    ensure_ascii=True), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
