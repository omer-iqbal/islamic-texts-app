"""d13 - al-Mufradat and al-Nihaya from data/text/ copied into the database, with their links.

data/text/dictionaries/mufradat/dar-al-qalam-1412/ and nihaya/ilmiyya-1399/ are the text, its entry
list and its links (written by d11/d12 and d21/d22, tracked by Git). This script only copies and
checks them, and decides nothing (CLAUDE.md: the database is rebuilt from data/text alone). Each
record is one row, its text exactly as in its file (page markers, title tags, note marks: the app hides
what should not be seen).

Tables (in output/content/content.sqlite; app_bundle.py copies what the app reads to lane.sqlite),
one set for both books, a book column telling them apart:
    shamela_dict_edition    book, edition_id, about: edition.json as it is
    shamela_dict_record     book, place, seq, kind (entry | head | intro), root_bw (the heading as printed,
                            Buckwalter), vol, page, last_vol, last_page, text_in, text: entries.csv with each
                            record's text
    shamela_dict_note       book, place ('editor:V:P'), vol, page, text: the editors' footnotes of a page
    shamela_dict_root_link  book, root_bw (QAC's key), rank, place, rule: roots.csv as it is
    shamela_dict_quran_word book, word_key ('surah:ayah:word', the app's key, from the word table), place,
                            ref: quran.csv (al-Mufradat), one row per word it locates
    shamela_dict_hadith_word book, hadith_key, position, place, quote, rule: hadith.csv (al-Nihaya), one row
                            per word it locates

Checks (any failure: nothing is committed)
    the records of the text files, in order, are the rows of entries.csv, place by place and file by
    file; no place twice; a text_in names a record; the notes are keyed editor:V:P; roots.csv passes
    dict_links' checks against the entries; each link names an entry; edition.json reads; the database's
    text, read back, is the files'.

Usage (from the project root, after d11, d12, d21 and d22)
    python code/pipeline/d13_mufradat_nihaya_db.py

Writes
    the tables above; output/reports/d13_mufradat_nihaya_db.md, .json (counts and keys only, never text)
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dict_links  # noqa: E402
import dict_text  # noqa: E402
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, record_provenance, utf8_console  # noqa: E402
from d11_mufradat_import import WORK as MUFRADAT  # noqa: E402
from d21_nihaya_import import WORK as NIHAYA  # noqa: E402
from hc_import import read_records  # noqa: E402

SCRIPT = "d13_mufradat_nihaya_db.py"
VERSION = "1.0"
TABLES = ["shamela_dict_edition", "shamela_dict_record", "shamela_dict_note", "shamela_dict_root_link",
          "shamela_dict_quran_word", "shamela_dict_hadith_word"]
NOTE = re.compile(r"^editor:(\d+):(\d+)$")
SCHEMA = """
CREATE TABLE shamela_dict_edition (book TEXT PRIMARY KEY, edition_id TEXT NOT NULL, about TEXT NOT NULL);
CREATE TABLE shamela_dict_record (
    book TEXT NOT NULL, place TEXT NOT NULL, seq INTEGER NOT NULL, kind TEXT NOT NULL, root_bw TEXT,
    vol INTEGER NOT NULL, page INTEGER, last_vol INTEGER, last_page INTEGER, text_in TEXT, text TEXT NOT NULL,
    PRIMARY KEY (book, place));
CREATE TABLE shamela_dict_note (
    book TEXT NOT NULL, place TEXT NOT NULL, vol INTEGER NOT NULL, page INTEGER NOT NULL, text TEXT NOT NULL,
    PRIMARY KEY (book, place));
CREATE TABLE shamela_dict_root_link (
    book TEXT NOT NULL, root_bw TEXT NOT NULL, rank INTEGER NOT NULL, place TEXT NOT NULL, rule TEXT NOT NULL,
    PRIMARY KEY (book, root_bw, rank));
CREATE TABLE shamela_dict_quran_word (
    book TEXT NOT NULL, word_key TEXT NOT NULL, place TEXT NOT NULL, ref INTEGER NOT NULL,
    PRIMARY KEY (book, word_key, place, ref)) WITHOUT ROWID;
CREATE TABLE shamela_dict_hadith_word (
    book TEXT NOT NULL, hadith_key TEXT NOT NULL, position INTEGER NOT NULL, place TEXT NOT NULL,
    quote INTEGER NOT NULL, rule TEXT NOT NULL,
    PRIMARY KEY (book, hadith_key, position, place, quote)) WITHOUT ROWID;
"""


def num(s: str) -> int | None:
    return int(s) if s else None


def files(folder: Path, prefix: str) -> list[tuple[str, str]]:
    return [(p.name, p.read_bytes().decode("utf-8")) for p in sorted(folder.glob(f"{prefix}-*.md"))]


def record_rows(book: str, entries: list[dict], texts: list[tuple[str, str]]) -> tuple[list[tuple], list[str]]:
    records = [(name, place, text) for name, content in texts for place, text in read_records(content)]
    errors = []
    if [(e["file"], e["place"]) for e in entries] != [(n, p) for n, p, _ in records]:
        return [], [f"{book}: the records of the files ({len(records)}) are not entries.csv's ({len(entries)})"]
    if [int(e["seq"]) for e in entries] != list(range(1, len(entries) + 1)):
        errors.append(f"{book}: entries.csv: seq does not run 1, 2, ...")
    places = {e["place"] for e in entries}
    if len(places) != len(entries):
        errors.append(f"{book}: a place is used twice")
    errors += [f"{book}: {e['place']}: text_in {e['text_in']} is not a record" for e in entries
               if e["text_in"] and e["text_in"] not in places]
    rows = [(book, e["place"], int(e["seq"]), e["kind"], e["root_bw"] or None, int(e["vol"]), num(e["page"]),
             num(e["last_vol"]), num(e["last_page"]), e["text_in"] or None, text)
            for e, (_, _, text) in zip(entries, records)]
    return rows, errors


def note_rows(book: str, editors: list[tuple[str, str]]) -> tuple[list[tuple], list[str]]:
    rows, errors = [], []
    for _name, content in editors:
        for place, text in read_records(content):
            m = NOTE.match(place)
            if not m:
                errors.append(f"{book}: not a note key: {place}")
                continue
            rows.append((book, place, int(m[1]), int(m[2]), text))
    return rows, errors


def book_rows(work, folder: Path, word_keys: dict[int, str]) -> tuple[dict[str, list], list[str], list[Path]]:
    book = work.book
    text = lambda name: (folder / name).read_bytes().decode("utf-8")  # noqa: E731
    about = text("edition.json")
    json.loads(about)
    entries = dict_text.read_csv(folder / "entries.csv")
    texts, editors = files(folder, "text"), files(folder, "editor")
    records, errors = record_rows(book, entries, texts)
    notes, e2 = note_rows(book, editors)
    links = [dict(r, rank=int(r["rank"])) for r in dict_text.read_csv(folder / "roots.csv")]
    entry_places = {e["place"] for e in entries if e["kind"] == "entry"}
    errors += e2 + [f"{book}: {e}" for e in dict_links.check(links, entry_places)]
    out = {"shamela_dict_edition": [(book, work.edition["id"], about)], "shamela_dict_record": records,
           "shamela_dict_note": notes,
           "shamela_dict_root_link": [(book, r["root_bw"], r["rank"], r["place"], r["rule"]) for r in links],
           "shamela_dict_quran_word": [], "shamela_dict_hadith_word": []}
    sources = [folder / n for n in ("edition.json", "entries.csv", "roots.csv")] + [folder / n for n, _ in texts + editors]
    if (folder / "quran.csv").exists():
        sources.append(folder / "quran.csv")
        for r in dict_text.read_csv(folder / "quran.csv"):
            if r["place"] not in entry_places:
                errors.append(f"{book}: quran.csv: {r['place']} is not an entry")
            for w in filter(None, r["word_ids"].split(";")):
                if int(w) not in word_keys:
                    errors.append(f"{book}: quran.csv: word {w} is not in the word table")
                    continue
                out["shamela_dict_quran_word"].append((book, word_keys[int(w)], r["place"], int(r["ref"])))
    if (folder / "hadith.csv").exists():
        sources.append(folder / "hadith.csv")
        seen = set()
        for r in dict_text.read_csv(folder / "hadith.csv"):
            if r["place"] not in entry_places:
                errors.append(f"{book}: hadith.csv: {r['place']} is not an entry")
            for p in filter(None, r["positions"].split(";")):
                k = (book, r["hadith_key"], int(p), r["place"], int(r["quote"]))
                if k not in seen:
                    seen.add(k)
                    out["shamela_dict_hadith_word"].append(k + (r["rule"],))
    return out, errors, sources


def run(db: Path = CONTENT_DB, folders: dict | None = None) -> dict:
    folders = folders or {w.book: w.text_dir() for w in (MUFRADAT, NIHAYA)}
    works = {w.book: w for w in (MUFRADAT, NIHAYA)}
    rows: dict[str, list] = {t: [] for t in TABLES}
    errors, sources = [], []
    con = sqlite3.connect(db)
    try:
        word_keys = {w: f"{s}:{a}:{p}" for w, s, a, p in con.execute(
            "SELECT word_id, surah_no, ayah_no, word_position FROM word")}
    finally:
        con.close()
    for book, folder in folders.items():
        r, e, s = book_rows(works[book], folder, word_keys)
        for t, v in r.items():
            rows[t] += v
        errors += e
        sources += s
    if errors:
        raise SystemExit("data/text fails the checks, nothing written:\n  " + "\n  ".join(errors[:20]))
    con = sqlite3.connect(db)
    try:
        for t in TABLES:
            con.execute(f"DROP TABLE IF EXISTS {t}")
        con.executescript(SCHEMA)
        for t in TABLES:
            if rows[t]:
                con.executemany(f"INSERT INTO {t} VALUES ({','.join('?' * len(rows[t][0]))})", rows[t])
        for book, folder in folders.items():
            back = "".join(t for (t,) in con.execute(
                "SELECT text FROM shamela_dict_record WHERE book = ? ORDER BY seq", (book,)))
            if back != "".join(t for _, c in files(folder, "text") for _, t in read_records(c)):
                raise SystemExit(f"{book}: the database's records are not the files' text: nothing written")
        root = PROJECT_ROOT if all(f.resolve().is_relative_to(PROJECT_ROOT) for f in folders.values()) else \
            next(iter(folders.values())).parent.parent
        record_provenance(con, TABLES, sources, root, SCRIPT, VERSION)
        con.commit()
    finally:
        con.close()
    by_book = lambda t: dict(Counter(r[0] for r in rows[t]))  # noqa: E731
    return {"script": SCRIPT, "version": VERSION, **{t: by_book(t) for t in TABLES},
            "records_by_kind": {b: dict(Counter(r[3] for r in rows["shamela_dict_record"] if r[0] == b))
                                for b in folders}}


def write_report(r: dict, path: Path) -> None:
    lines = [f"# {SCRIPT} v{VERSION}", "", "From data/text as it is. Rows by book:", "",
             "| table | rows |", "|---|---|"]
    lines += [f"| {t} | {r[t]} |" for t in TABLES]
    lines += ["", f"records by kind: {r['records_by_kind']}", "",
              "The database's records were read back and equal the files' text."]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(r, indent=1), encoding="utf-8")


def main() -> int:
    utf8_console()
    r = run()
    write_report(r, REPORTS_DIR / "d13_mufradat_nihaya_db.md")
    print("; ".join(f"{t} {r[t]}" for t in TABLES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
