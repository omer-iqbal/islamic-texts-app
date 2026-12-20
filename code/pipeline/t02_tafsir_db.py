"""t02 - The tafsir of data/text/tafsir/ copied into the database, with its ayah links.

data/text/tafsir/ is the text and the links (written by t01_tafsir_import.py, tracked by Git); this
script only copies and checks them, and decides nothing (CLAUDE.md: the database is rebuilt from
data/text alone). Each passage is one row, its text exactly as in its file (page markers and the
copy's own tags included: the app hides what should not be seen). Nothing is joined or cut.

Tables (in output/content/content.sqlite; app_bundle.py decides later which app file holds them):
    tafsir_edition   one row per edition, from editions.csv
    tafsir_edition   ... and about: the edition's record for readers (edition.json: the source and its
                     checksums, what was left out, how the text was checked, a plain-English summary)
    tafsir_passage   edition_id, place (the file's key: '2:1-5', '2:intro', 'intro', '24:62#2'), seq
                     (the passage's order in the work), surah, first_ayah, last_ayah (0 for an opening
                     or ending; surah 0 for the work's opening), first_page and last_page ('V:P', the
                     print's pages the passage is on), text, kind (ayahs | surah_intro | surah_ending |
                     work_intro)
    tafsir_ayah      edition_id, surah, ayah, place, how: links.csv as it is (passage: the ayah is in
                     the passage's range; nearby: no range has it, so the import chose a passage
                     beside it). Checked: every place is a passage of the edition, every ayah of
                     the Quran has a link, each passage link is in its range, every ayah of every
                     range is listed, and a nearby link only where no range has the ayah.
    tafsir_margin    edition_id, place ('margin:V:P'), volume, page, text: the Kashshaf's margins

Usage (from the project root)
    python code/pipeline/t02_tafsir_db.py

Writes
    the tables above; output/reports/t02_tafsir_db.md, .json (counts and keys only, never text)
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
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, record_provenance, utf8_console  # noqa: E402
from t01_tafsir_import import LINK_FIELDS, PAGE_MARK, parse_place, read_records  # noqa: E402

VERSION = "0.3"
SCRIPT = "t02_tafsir_db.py"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "tafsir"
TABLES = ["tafsir_edition", "tafsir_passage", "tafsir_ayah", "tafsir_margin"]
PAGE_N = re.compile(r'<page n="([^"<>]*)"/>')
MARGIN = re.compile(r"^margin:([^:]+):(\d+)$")

SCHEMA = """
CREATE TABLE tafsir_edition (
    edition_id TEXT PRIMARY KEY, work TEXT NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL,
    print TEXT NOT NULL, source TEXT NOT NULL, shamela_id TEXT NOT NULL, ayahs_by TEXT NOT NULL,
    left_out TEXT NOT NULL, about TEXT NOT NULL);
CREATE TABLE tafsir_passage (
    edition_id TEXT NOT NULL, place TEXT NOT NULL, seq INTEGER NOT NULL, surah INTEGER NOT NULL,
    first_ayah INTEGER NOT NULL, last_ayah INTEGER NOT NULL, first_page TEXT, last_page TEXT,
    text TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY (edition_id, place));
CREATE INDEX tafsir_passage_seq ON tafsir_passage (edition_id, seq);
CREATE TABLE tafsir_ayah (
    edition_id TEXT NOT NULL, surah INTEGER NOT NULL, ayah INTEGER NOT NULL, place TEXT NOT NULL,
    how TEXT NOT NULL, PRIMARY KEY (edition_id, surah, ayah, place));
CREATE INDEX tafsir_ayah_surah ON tafsir_ayah (surah, ayah, edition_id);
CREATE TABLE tafsir_margin (
    edition_id TEXT NOT NULL, place TEXT NOT NULL, volume TEXT NOT NULL, page INTEGER NOT NULL,
    text TEXT NOT NULL, PRIMARY KEY (edition_id, place));
"""


# ---------------------------------------------------------------- reading (tested)

def passage_rows(edition_id: str, files: list[tuple[str, str]]) -> list[tuple]:
    """One row per passage of the surah files (in order): the page it starts on is the last marker
    before it or its own first marker."""
    rows = []
    page = None
    seq = 0
    for _name, content in files:
        for place, text in read_records(content):
            surah, first, last, kind = parse_place(place)
            marks = PAGE_N.findall(text)
            starts_with_mark = PAGE_MARK.match(text) is not None
            first_page = marks[0] if starts_with_mark else page
            if marks:
                page = marks[-1]
            seq += 1
            rows.append((edition_id, place, seq, surah, first, last, first_page, page, text, kind))
    return rows


def link_rows(edition_id: str, content: str) -> list[tuple]:
    """links.csv as rows (edition_id, surah, ayah, place, how), as it is."""
    reader = csv.DictReader(io.StringIO(content))
    if reader.fieldnames != LINK_FIELDS:
        raise ValueError(f"links.csv: the columns are not {LINK_FIELDS}")
    return [(edition_id, int(r["surah"]), int(r["ayah"]), r["place"], r["how"]) for r in reader]


def check_links(passages: list[tuple], links: list[tuple], ayahs: list[tuple[int, int]]) -> list[str]:
    """Problems with the links: checks only, nothing is chosen."""
    errors = []
    kinds = {r[1]: r[9] for r in passages}
    ranges = {r[1]: (r[3], r[4], r[5]) for r in passages if r[9] == "ayahs"}
    in_range = {(s, x) for s, a, b in ranges.values() for x in range(a, b + 1)}
    seen = Counter((r[1], r[2], r[3]) for r in links)
    if any(n > 1 for n in seen.values()):
        errors.append("a link is listed twice")
    listed = {(r[1], r[2]) for r in links}
    for _, s, a, place, how in links:
        if place not in kinds:
            errors.append(f"{s}:{a} -> {place}: no such passage")
        elif kinds[place] != "ayahs":
            errors.append(f"{s}:{a} -> {place}: not a passage on ayahs")
        elif how == "passage":
            ps, pa, pb = ranges[place]
            if not (ps == s and pa <= a <= pb):
                errors.append(f"{s}:{a} -> {place}: not in the passage's range")
        elif how == "nearby":
            if (s, a) in in_range:
                errors.append(f"{s}:{a} -> {place}: nearby, but a passage's range has the ayah")
            elif ranges[place][0] != s:
                errors.append(f"{s}:{a} -> {place}: nearby, but in another surah")
        else:
            errors.append(f"{s}:{a} -> {place}: how is {how!r}")
    for place, (s, a, b) in ranges.items():
        for x in range(a, b + 1):
            if (s, x, place) not in seen:
                errors.append(f"{s}:{x} is in {place} but not listed with it")
    if listed != set(ayahs):
        errors.append(f"{len(set(ayahs) - listed)} ayahs have no link; {len(listed - set(ayahs))} links are to no ayah")
    return errors


def margin_rows(edition_id: str, files: list[tuple[str, str]]) -> list[tuple]:
    rows = []
    for _name, content in files:
        for place, text in read_records(content):
            m = MARGIN.match(place)
            if not m:
                raise ValueError(f"not a margin key: {place}")
            rows.append((edition_id, place, m[1], int(m[2]), text))
    return rows


def edition_files(folder: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(name, content) of the surah files in order, and of the margin files in order."""
    read = lambda p: (p.name, p.read_bytes().decode("utf-8"))  # noqa: E731
    surahs = [read(p) for p in sorted(folder.glob("[0-9][0-9][0-9].md"))]
    margins = [read(p) for p in sorted(folder.glob("vol-*-margin.md"))]
    return surahs, margins


# ---------------------------------------------------------------- run

def main(argv: list[str] | None = None) -> int:
    utf8_console()
    with (TEXT_DIR / "editions.csv").open(encoding="utf-8", newline="") as f:
        editions = list(csv.DictReader(f))
    con = sqlite3.connect(CONTENT_DB)
    try:
        ayahs = [(s, a) for s, a in con.execute("SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no, ayah_no")]
        for t in TABLES:
            con.execute(f"DROP TABLE IF EXISTS {t}")
        con.executescript(SCHEMA)
        report = []
        sources = [TEXT_DIR / "editions.csv"]
        for e in editions:
            eid = e["edition_id"]
            folder = TEXT_DIR / eid
            about = (folder / "edition.json").read_text(encoding="utf-8")
            if json.loads(about).get("edition_id") != eid:
                raise SystemExit(f"{eid}: edition.json is not this edition's")
            con.execute("INSERT INTO tafsir_edition VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (eid, e["work"], e["title"], e["author"], e["print"], e["source"], e["shamela_id"],
                         e["ayahs_by"], e["left_out"], about))
            surah_files, margin_files = edition_files(folder)
            sources += [folder / "edition.json", folder / "links.csv"] + [folder / n for n, _ in surah_files + margin_files]
            passages = passage_rows(eid, surah_files)
            links = link_rows(eid, (folder / "links.csv").read_bytes().decode("utf-8"))
            errors = check_links(passages, links, ayahs)
            if errors:
                raise SystemExit(f"{eid}: links.csv fails the checks:\n  " + "\n  ".join(errors[:20]))
            margins = margin_rows(eid, margin_files)
            con.executemany("INSERT INTO tafsir_passage VALUES (?,?,?,?,?,?,?,?,?,?)", passages)
            con.executemany("INSERT INTO tafsir_ayah VALUES (?,?,?,?,?)", links)
            con.executemany("INSERT INTO tafsir_margin VALUES (?,?,?,?,?)", margins)
            # Read back: the database's text is the files' text.
            back = "".join(t for (t,) in con.execute(
                "SELECT text FROM tafsir_passage WHERE edition_id = ? ORDER BY seq", (eid,)))
            if back != "".join(t for _, c in surah_files for _, t in read_records(c)):
                raise SystemExit(f"{eid}: the database's passages are not the files' text")
            how = Counter(r[4] for r in links)
            linked = {(r[1], r[2]) for r in links}
            report.append({
                "edition": eid, "passages": len(passages),
                "surah_openings": sum(1 for r in passages if r[9] == "surah_intro"),
                "surah_endings": sum(1 for r in passages if r[9] == "surah_ending"),
                "intro": sum(1 for r in passages if r[9] == "work_intro"),
                "ayahs_linked": len(linked), "ayahs_not_linked": len(ayahs) - len(linked),
                "links_in_range": how["passage"], "links_nearby": how["nearby"],
                "ayahs_in_two_passages": sum(1 for v in Counter((r[1], r[2]) for r in links).values() if v > 1),
                "passages_without_page": sum(1 for r in passages if r[6] is None),
                "margin_records": len(margins),
            })
        record_provenance(con, TABLES, sources, PROJECT_ROOT, SCRIPT, VERSION)
        con.commit()
    finally:
        con.close()
    write_report(report, REPORTS_DIR / "t02_tafsir_db.md")
    for r in report:
        print(f"{r['edition']}: {r['passages']} passages; ayahs linked {r['ayahs_linked']} "
              f"({r['links_nearby']} by the nearest passage); margins {r['margin_records']}")
    return 0


def write_report(report: list[dict], path: Path) -> None:
    cols = [k for k in report[0] if k != "edition"]
    lines = [f"# {SCRIPT} v{VERSION}", "", "| edition | " + " | ".join(c.replace("_", " ") for c in cols) + " |",
             "|---|" + "---:|" * len(cols)]
    lines += [f"| {r['edition']} | " + " | ".join(str(r[c]) for c in cols) + " |" for r in report]
    lines += ["", "The database's passages were read back and equal the files' text. The links are links.csv as it is, "
              "checked: every ayah linked, every place a passage, every passage link in its range."]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
