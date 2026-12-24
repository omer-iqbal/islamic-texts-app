"""scan_db - Where each print's scans are: the scans.csv files of data/text/ copied into the database.

The scans.csv files (written once by scan_map.py, tracked by Git; the user may correct them) say, for
each volume of a print, which archive.org item and PDF hold its scan and how far the scan's page
numbers are from the printed ones. This script copies them as they are, one row per row, and checks
them; it decides nothing. The plan: code/docs/print-scans-plan.md.

    data/text/hadith-commentary/<work>/<edition>/scans.csv   a commentary's print (print_id: its
                                                             edition_id, 'fath-al-bari:salafiyya-1380')
    data/text/scans/hadith/<collection>/scans.csv            a hadith collection's print (print_id:
                                                             the collection, 'malik')
    data/text/tafsir/<edition>/scans.csv                     a tafsir's print (print_id: its edition_id,
                                                             'tabari-hajr-1422'; t07_tafsir_scans.py)

Tables (in output/content/content.sqlite; app_bundle.py ships print_scan in hadith.sqlite,
commentary.sqlite and tafsir.sqlite, print_scan_page in hadith.sqlite)
    print_scan  print_id, kind ('commentary', 'hadith' or 'tafsir'), and the file's columns: vol, first_page,
                last_page, item, file, gap, evidence_first, evidence_last, pages_tested,
                pages_agreeing, how, chosen_by, chosen_on; and reprint: which printing the scan is, when
                it is a later photographic reprint with our print's pages ('4th printing, 1414 AH /
                1994'), else ''; and earlier_printing: the same for a scan of an earlier printing with our
                print's pages. Only the file of such a print has the column (scan_map.py).
                Printed page P of volume vol (first_page <= P <= last_page) is the scan's page P + gap,
                counted from 0. The link (the app makes it; no link is stored):
                    https://archive.org/details/<item>/<file>/page/n<P + gap>
                (file is the PDF's path in the item, its folders included, without .pdf), or, when
                file is empty (an item with one PDF; with the file name the viewer opens at
                the first page), https://archive.org/details/<item>/page/n<P + gap>.
    print_scan_page  print_id, key, vol, page, how: from data/text/scans/hadith/<collection>/pages.csv
                (scan_hadith.py): the page each hadith starts on as the scan shows it ('ocr': the scan
                pins it; 'order': our page data kept). The app takes a hadith's page from here when it
                has a row, else from the hadith table; a page outside every print_scan row gets no link.

The script stops, writing nothing, if a file's columns are not scan_map.py's, a number is not a
whole number, a row's pages run backwards or overlap another row of the same volume, its evidence or
counts lie outside it, item is empty, how is not a known way, a commentary or tafsir edition is not in
editions.csv or a collection not in the database, a pages.csv key is not a hadith of its collection
or not in its volume, a page is in no row of its volume, or the tables read back are not the files.

Usage (from the project root, after h01, hc_db.py and t02)
    python code/pipeline/scan_db.py

Writes
    print_scan, print_scan_page; output/reports/scan_db.md, .json (counts and keys only: how many of each print's
    records, hadith or passages fall on a page with a scan)
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, record_provenance, utf8_console  # noqa: E402

VERSION = "0.5"
SCRIPT = "scan_db.py"
TEXT = PROJECT_ROOT / "data" / "text"
COMMENTARY_DIR = TEXT / "hadith-commentary"
HADITH_SCANS = TEXT / "scans" / "hadith"
TAFSIR_DIR = TEXT / "tafsir"
# The columns scan_map.py writes; a file with others stops the script.
FIELDS = ["vol", "first_page", "last_page", "item", "file", "gap", "evidence_first", "evidence_last",
          "pages_tested", "pages_agreeing", "how", "chosen_by", "chosen_on"]
NO_PAGE = (0, 0)
REPRINT, EARLIER = "reprint", "earlier_printing"
LABELS = [REPRINT, EARLIER]    # one more column, last, only in the file of a print whose scan is another printing
NUMBERS = ["vol", "first_page", "last_page", "gap", "evidence_first", "evidence_last", "pages_tested",
           "pages_agreeing"]
HOW = {"ocr", "anchors", "page_data"}  # matched by OCR, read off the scan by the user, the item's page labels
PAGE_FIELDS = ["key", "vol", "page", "how"]   # pages.csv (scan_hadith.py)
PAGE_HOW = {"ocr", "order"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WHOLE = re.compile(r"^-?\d+$")

SCHEMA = """
CREATE TABLE print_scan (
    print_id TEXT NOT NULL, kind TEXT NOT NULL, vol INTEGER NOT NULL, first_page INTEGER NOT NULL,
    last_page INTEGER NOT NULL, item TEXT NOT NULL, file TEXT NOT NULL, gap INTEGER NOT NULL,
    evidence_first INTEGER NOT NULL, evidence_last INTEGER NOT NULL, pages_tested INTEGER NOT NULL,
    pages_agreeing INTEGER NOT NULL, how TEXT NOT NULL, chosen_by TEXT NOT NULL, chosen_on TEXT NOT NULL,
    reprint TEXT NOT NULL, earlier_printing TEXT NOT NULL,
    PRIMARY KEY (print_id, vol, first_page)) WITHOUT ROWID;
CREATE TABLE print_scan_page (
    print_id TEXT NOT NULL, key TEXT NOT NULL, vol INTEGER NOT NULL, page INTEGER NOT NULL, how TEXT NOT NULL,
    PRIMARY KEY (key)) WITHOUT ROWID;
"""
TABLES = ["print_scan", "print_scan_page"]


# ---------------------------------------------------------------- checking (tested)

def check_rows(name: str, rows: list[dict]) -> list[str]:
    """The problems of one file's rows (see the module's docstring)."""
    errors = []
    for i, r in enumerate(rows, start=2):
        at = f"{name} line {i}"
        bad = [f for f in NUMBERS if not WHOLE.match(r[f])]
        if bad:
            errors.append(f"{at}: not a whole number: {', '.join(bad)}")
            continue
        n = {f: int(r[f]) for f in NUMBERS}
        if not 0 < n["first_page"] <= n["last_page"]:
            errors.append(f"{at}: pages {n['first_page']}-{n['last_page']} run backwards")
        if not n["first_page"] <= n["evidence_first"] <= n["evidence_last"] <= n["last_page"]:
            errors.append(f"{at}: evidence {n['evidence_first']}-{n['evidence_last']} is not inside the row")
        if not 0 <= n["pages_agreeing"] <= n["pages_tested"] <= n["last_page"] - n["first_page"] + 1:
            errors.append(f"{at}: pages tested {n['pages_tested']}, agreeing {n['pages_agreeing']} do not fit")
        if n["first_page"] + n["gap"] < 0:
            errors.append(f"{at}: gap {n['gap']} puts page {n['first_page']} before the scan's first page")
        if not r["item"].strip() or r["item"] != r["item"].strip() or "/" in r["item"]:
            errors.append(f"{at}: item {r['item']!r} is not an archive.org identifier")
        if r["file"].lower().endswith(".pdf") or r["file"].startswith("/"):
            errors.append(f"{at}: file is the PDF's path in the item without .pdf")
        if r["how"] not in HOW:
            errors.append(f"{at}: how {r['how']!r} is not one of {sorted(HOW)}")
        if not r["chosen_by"].strip() or not DATE.match(r["chosen_on"]):
            errors.append(f"{at}: chosen_by and chosen_on (YYYY-MM-DD) are needed")
        for c in LABELS:
            if c in r and (not r[c].strip() or r[c] != r[c].strip()):
                errors.append(f"{at}: the {c} column says which printing the scan is; a scan of our own printing has none")
    good = sorted((int(r["vol"]), int(r["first_page"]), int(r["last_page"])) for r in rows
                  if all(WHOLE.match(r[f]) for f in NUMBERS))
    for (v1, _a1, b1), (v2, a2, _b2) in zip(good, good[1:]):
        if v1 == v2 and a2 <= b1:
            errors.append(f"{name}: volume {v1}: page {a2} is in two rows")
    return errors


def check_pages(name: str, rows: list[dict], hadith_vol: dict[str, int], spans: list[tuple]) -> list[str]:
    """The problems of one pages.csv: a key that is not a hadith of the collection (hadith_vol: key ->
    its volume), a volume that is not the hadith's, a page in no row of its volume (spans: the
    collection's table rows), a how that is not known, a key twice."""
    errors, seen = [], set()
    for i, r in enumerate(rows, start=2):
        at = f"{name} line {i}"
        if r["key"] in seen:
            errors.append(f"{at}: {r['key']} twice")
        seen.add(r["key"])
        if not (WHOLE.match(r["vol"]) and WHOLE.match(r["page"])):
            errors.append(f"{at}: vol and page must be whole numbers")
            continue
        v, p = int(r["vol"]), int(r["page"])
        if r["key"] not in hadith_vol:
            errors.append(f"{at}: {r['key']} is not a hadith of the collection")
        elif hadith_vol[r["key"]] != v:
            errors.append(f"{at}: {r['key']} is in volume {hadith_vol[r['key']]}, not {v}")
        if not any(s[2] == v and s[3] <= p <= s[4] for s in spans):
            errors.append(f"{at}: page {v}:{p} is in no row of scans.csv")
        if r["how"] not in PAGE_HOW:
            errors.append(f"{at}: how {r['how']!r} is not one of {sorted(PAGE_HOW)}")
    return errors


def table_rows(print_id: str, kind: str, rows: list[dict]) -> list[tuple]:
    """The table's rows, in the file's order: the file's text as it is, numbers as numbers; reprint
    and earlier_printing are empty when the file has no such column."""
    return [(print_id, kind, *(int(r[f]) if f in NUMBERS else r[f] for f in FIELDS), *(r.get(c, "") for c in LABELS))
            for r in rows]


def on_a_scan(pages: list[tuple[int, int]], rows: list[tuple]) -> int:
    """How many of [pages] ((vol, page)) fall inside a row of the table's [rows]."""
    spans = [(r[2], r[3], r[4]) for r in rows]
    return sum(1 for v, p in pages if any(v == sv and a <= p <= b for sv, a, b in spans))


# ---------------------------------------------------------------- run

def read_file(path: Path, *allowed: list[str]) -> list[dict]:
    """The file's rows; stops unless its columns are one of [allowed]."""
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        if rd.fieldnames not in allowed:
            raise SystemExit(f"{path.relative_to(PROJECT_ROOT).as_posix()}: columns are not {allowed[0]}")
        return list(rd)


def sources(con: sqlite3.Connection) -> tuple[list[tuple[str, str, Path]], list[str]]:
    """(print_id, kind, path) of every scans.csv file, and the problems: a folder that is no edition or
    collection of ours."""
    editions = {f"{w}/{e}": eid for eid, w, e in con.execute(
        "SELECT edition_id, work, edition FROM hadith_commentary_edition")}
    collections = {c for (c,) in con.execute("SELECT id FROM hadith_collection")}
    out, errors = [], []
    for p in sorted(COMMENTARY_DIR.glob("*/*/scans.csv")):
        folder = f"{p.parent.parent.name}/{p.parent.name}"
        if folder in editions:
            out.append((editions[folder], "commentary", p))
        else:
            errors.append(f"{folder}/scans.csv: not an edition of editions.csv")
    for p in sorted(HADITH_SCANS.glob("*/scans.csv")):
        if p.parent.name in collections:
            out.append((p.parent.name, "hadith", p))
        else:
            errors.append(f"scans/hadith/{p.parent.name}/scans.csv: not one of our collections")
    tafsir = sorted(TAFSIR_DIR.glob("*/scans.csv"))
    works = {e for (e,) in con.execute("SELECT edition_id FROM tafsir_edition")} if tafsir else set()
    for p in tafsir:
        if p.parent.name in works:
            out.append((p.parent.name, "tafsir", p))
        else:
            errors.append(f"tafsir/{p.parent.name}/scans.csv: not an edition of editions.csv")
    return out, errors


def our_pages(con: sqlite3.Connection, print_id: str, kind: str) -> list[tuple[int, int]]:
    """(vol, page) of each record of a commentary or passage of a tafsir (its first page) or each hadith of
    a collection: as the app finds it, its page in print_scan_page, or the hadith table's when the collection has no pages
    there. A hadith left out of a collection's pages has no link: it is NO_PAGE, on no scan."""
    if kind == "hadith":
        if con.execute("SELECT 1 FROM print_scan_page WHERE print_id = ?", (print_id,)).fetchone():
            return list(con.execute("SELECT coalesce(s.vol, ?), coalesce(s.page, ?) FROM hadith h LEFT JOIN "
                                    "print_scan_page s ON s.key = h.key WHERE h.collection = ?",
                                    (*NO_PAGE, print_id)))
        return list(con.execute("SELECT vol, page FROM hadith WHERE collection = ? AND page IS NOT NULL",
                                (print_id,)))
    out = []
    table = "tafsir_passage" if kind == "tafsir" else "hadith_commentary"
    for (fp,) in con.execute(f"SELECT first_page FROM {table} WHERE edition_id = ? AND first_page "
                             "GLOB '[0-9]*:[0-9]*'", (print_id,)):
        v, _, p = fp.partition(":")
        if v.isdigit() and p.isdigit():
            out.append((int(v), int(p)))
    return out


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    con = sqlite3.connect(CONTENT_DB)
    try:
        files, errors = sources(con)
        for t in TABLES:
            con.execute(f"DROP TABLE IF EXISTS {t}")
        con.executescript(SCHEMA)
        page_files = []
        report = []
        for print_id, kind, path in files:
            name = path.relative_to(TEXT).as_posix()
            rows = read_file(path, FIELDS, *(FIELDS + [c] for c in LABELS))
            errs = check_rows(name, rows)
            errors += errs
            if errs:
                continue
            tr = table_rows(print_id, kind, rows)
            con.executemany(f"INSERT INTO print_scan VALUES ({','.join('?' * (2 + len(FIELDS) + len(LABELS)))})", tr)
            back = con.execute("SELECT * FROM print_scan WHERE print_id = ?", (print_id,)).fetchall()
            if sorted(back) != sorted(tr):
                errors.append(f"{name}: the table read back is not the file")
            pfile = path.with_name("pages.csv")
            by_how: Counter = Counter()
            if kind == "hadith" and pfile.exists():
                page_files.append(pfile)
                prows = read_file(pfile, PAGE_FIELDS)
                vols = dict(con.execute("SELECT key, vol FROM hadith WHERE collection = ?", (print_id,)))
                errs = check_pages(pfile.relative_to(TEXT).as_posix(), prows, vols, tr)
                errors += errs
                if not errs:
                    pr = [(print_id, r["key"], int(r["vol"]), int(r["page"]), r["how"]) for r in prows]
                    con.executemany("INSERT INTO print_scan_page VALUES (?,?,?,?,?)", pr)
                    if sorted(con.execute("SELECT * FROM print_scan_page WHERE print_id = ?", (print_id,))) \
                            != sorted(pr):
                        errors.append(f"{pfile.name}: the table read back is not the file")
                    by_how = Counter(r["how"] for r in prows)
            pages = our_pages(con, print_id, kind)
            report.append({
                "print": print_id, "kind": kind, "file": name, "rows": len(tr),
                "volumes": len({r[2] for r in tr}), "items": sorted({r[5] for r in tr}),
                "gaps": sorted({r[7] for r in tr}),
                "pages_tested": sum(r[10] for r in tr), "pages_agreeing": sum(r[11] for r in tr),
                "ours": len(pages), "ours_on_a_scan": on_a_scan(pages, tr),
                "what": {"commentary": "records", "hadith": "hadith", "tafsir": "passages"}[kind],
                "pages_csv": dict(by_how), "printing": sorted({f"{c}: {v}" for r in tr for c, v in zip(LABELS, r[-len(LABELS):]) if v}),
            })
        if errors:
            con.rollback()
            for x in errors[:50]:
                print(x)
            raise SystemExit(f"{len(errors)} problems: nothing written to the database")
        record_provenance(con, ["print_scan"], [p for _, _, p in files], PROJECT_ROOT, SCRIPT, VERSION)
        record_provenance(con, ["print_scan_page"], page_files, PROJECT_ROOT, SCRIPT, VERSION)
        con.commit()
    finally:
        con.close()
    write_report(report, REPORTS_DIR / "scan_db.md")
    for r in report:
        print(f"{r['print']}: {r['rows']} rows, {r['volumes']} volumes; {r['ours_on_a_scan']:,} of "
              f"{r['ours']:,} {r['what']} on a page with a scan")
    return 0


def write_report(report: list[dict], path: Path) -> None:
    L = [f"# {SCRIPT} v{VERSION}", "",
         "Where each print's scans are: the `scans.csv` files of `data/text/` in the table `print_scan`, "
         "read back and equal to the files. Counts and keys only. \"On a page with a scan\": the record's "
         "first page, or the hadith's page (from pages.csv where it has one), lies inside a row. pages.csv: "
         "the hadith whose page the scan pins (ocr) or whose page data is kept (order).", "",
         "| Print | Kind | Rows | Volumes | Gaps | Pages agreeing | On a page with a scan | pages.csv | Another printing |",
         "|---|---|---:|---:|---|---:|---:|---|---|"]
    for r in report:
        L.append(f"| {r['print']} | {r['kind']} | {r['rows']} | {r['volumes']} | "
                 f"{', '.join(f'{g:+d}' for g in r['gaps'])} | {r['pages_agreeing']:,} / {r['pages_tested']:,} | "
                 f"{r['ours_on_a_scan']:,} of {r['ours']:,} {r['what']} | "
                 f"{', '.join(f'{k} {v:,}' for k, v in sorted(r['pages_csv'].items())) or '-'} | "
                 f"{', '.join(r['printing']) or '-'} |")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(report, indent=1, ensure_ascii=True), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
