"""08 - Translations import (plan section 5, script 08).

Stores each Tanzil translation file verbatim, one row per ayah, in a
normalized pair of tables (decided 2026-12-10: rows, not one column per
translation):
    translation(id, language, direction, name, translator, year, license,
                license_status, license_note, source_url, source_updated, attribution)
    translation_text(translation_id, surah, ayah, text)     primary key on all three but text

Reads
    data/raw/tanzil/<lang>.<name>.xml       every Tanzil translation file
    data/overrides/translations.csv         licence per translation (yours to edit);
                                            a file without a row here stops the run
    output/content/content.sqlite           ayah keys (built by 01)

Checks (any failure: exit code 1, nothing written)
    every file has the ayahs of the ayah table, no more, no fewer, no
    duplicates, no empty text; header has Translator, Language and ID, and
    the ID matches the file name.

Text is stored exactly as in the file (XML entities decoded, nothing else).
Leading or trailing spaces are counted in the report, not removed.

Reports
    output/reports/08_translations.md     counts only

Usage (from the project root, after 01)
    python code/pipeline/08_translations_import.py
    python code/pipeline/08_translations_import.py --samples
"""

from __future__ import annotations

import csv
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

SCRIPT = "08_translations_import.py"
VERSION = "1.1"

TANZIL_DIR = Path("tanzil")
FILE_NAME = re.compile(r"^([a-z]{2,3})\.([a-z0-9_]+)\.xml$")
LICENSE_FILE = "translations.csv"
RTL_LANGUAGES = {"ar", "ur", "fa", "ps", "sd", "ug", "dv", "he", "ku"}
LANGUAGE_NAMES = {"English": "en", "Urdu": "ur"}
COMMENT = re.compile(r"<!--(.*?)-->", re.S)
HEADER_FIELD = re.compile(r"^#\s*([A-Za-z ]+):\s*(.*?)\s*$", re.M)

Key = tuple[int, int]


def read_file(path: Path) -> tuple[dict[str, str], list[tuple[int, int, str]]]:
    raw = path.read_text(encoding="utf-8")
    comments = COMMENT.findall(raw)
    header = dict(HEADER_FIELD.findall(comments[0])) if comments else {}
    root = ET.fromstring(COMMENT.sub("", raw))
    rows = []
    for sura in root.iter("sura"):
        s = int(sura.get("index"))
        for aya in sura.iter("aya"):
            rows.append((s, int(aya.get("index")), aya.get("text") or ""))
    return header, rows


def load_licenses(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def run(raw: Path, db: Path, reports: Path, partial: bool,
        license_file: Path = common.OVERRIDES_DIR / LICENSE_FILE) -> int:
    files = sorted(p for p in (raw / TANZIL_DIR).glob("*.xml") if FILE_NAME.match(p.name))
    if not db.exists() or not files:
        print(f"Missing input: {db if not db.exists() else raw / TANZIL_DIR}" + (" (run 01 first)" if not db.exists() else ""))
        return 1
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    keys = {(s, a) for s, a in con.execute("SELECT surah_no, ayah_no FROM ayah")}
    con.close()
    licenses = load_licenses(license_file)

    errors: list[str] = []
    stats: dict[str, Counter] = {}
    translations, texts = [], []
    for path in files:
        tid = path.stem
        header, rows = read_file(path)
        c = stats.setdefault(tid, Counter())
        if tid not in licenses:
            errors.append(f"{tid}: no row in {license_file.name} (add its licence first)")
            continue
        for field in ("Translator", "Language", "ID"):
            if not header.get(field):
                errors.append(f"{tid}: header has no {field}")
        if header.get("ID") and header["ID"] != tid:
            errors.append(f"{tid}: header ID is {header['ID']}")
        lang = FILE_NAME.match(path.name).group(1)
        if LANGUAGE_NAMES.get(header.get("Language", ""), lang) != lang:
            errors.append(f"{tid}: header language {header.get('Language')} does not match the file name")

        seen = Counter((s, a) for s, a, _ in rows)
        dupes = [k for k, n in seen.items() if n > 1]
        missing = sorted(keys - set(seen))
        extra = sorted(set(seen) - keys)
        empty = [(s, a) for s, a, t in rows if not t.strip()]
        for what, ks in (("repeated", dupes), ("missing", missing), ("not in the ayah table", extra), ("empty", empty)):
            if ks:
                errors.append(f"{tid}: {len(ks)} ayahs {what}, first {ks[0][0]}:{ks[0][1]}")
        c["ayahs"] = len(rows)
        c["characters"] = sum(len(t) for _, _, t in rows)
        c["texts with leading/trailing spaces (kept)"] = sum(1 for _, _, t in rows if t != t.strip())
        c["texts with square brackets"] = sum(1 for _, _, t in rows if "[" in t)
        c["texts with parentheses"] = sum(1 for _, _, t in rows if "(" in t)
        c["texts with angle brackets or braces"] = sum(1 for _, _, t in rows if re.search(r"[<>{}]", t))
        lic = licenses[tid]
        translations.append((
            tid, lang, "rtl" if lang in RTL_LANGUAGES else "ltr", header.get("Name", ""), header.get("Translator", ""),
            int(lic["year"]) if lic.get("year") else None, lic["license"], lic["license_status"], lic.get("note", ""),
            "https://tanzil.net/trans/" + tid, header.get("Last Update", ""),
            f"Translation by {header.get('Translator', '')}, from Tanzil.net (https://tanzil.net)"))
        texts.extend((tid, s, a, t) for s, a, t in rows)
    stale = sorted(set(licenses) - {p.stem for p in files})
    if stale and not partial:
        errors.append(f"{license_file.name} lists translations with no file: {', '.join(stale)}")

    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    if errors:
        for e in errors:
            print(f"  FAIL {e}")
        print("Nothing written.")
        return 1

    con = common.connect(db)
    try:
        with con:
            con.executescript("""
                DROP TABLE IF EXISTS translation_text;
                DROP TABLE IF EXISTS translation;
                CREATE TABLE translation (id TEXT PRIMARY KEY, language TEXT NOT NULL, direction TEXT NOT NULL,
                    name TEXT, translator TEXT NOT NULL, year INTEGER, license TEXT NOT NULL,
                    license_status TEXT NOT NULL, license_note TEXT, source_url TEXT NOT NULL,
                    source_updated TEXT, attribution TEXT NOT NULL);
                CREATE TABLE translation_text (translation_id TEXT NOT NULL, surah INTEGER NOT NULL,
                    ayah INTEGER NOT NULL, text TEXT NOT NULL,
                    PRIMARY KEY (translation_id, surah, ayah)) WITHOUT ROWID;
            """)
            con.executemany("INSERT INTO translation VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", translations)
            con.executemany("INSERT INTO translation_text VALUES (?,?,?,?)", texts)
            sources = files + ([license_file] if license_file.exists() else [])
            common.record_provenance(con, ["translation", "translation_text"], sources,
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
    finally:
        con.close()

    write_report(reports, stats, translations, files, partial)
    for tid, c in stats.items():
        print(f"  {tid:15} {c['ayahs']:5d} ayahs  {c['characters']:9,d} characters")
    print(f"Report: {reports / '08_translations.md'}")
    return 0


def write_report(reports: Path, stats: dict[str, Counter], translations: list[tuple],
                 files: list[Path], partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    root = common.PROJECT_ROOT
    measures = sorted({k for c in stats.values() for k in c})
    lines = [
        "# 08 Translations import", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run** (data/samples)." if partial else "Full run on data/raw."), "",
        "All checks passed: every translation has exactly the ayahs of the ayah table, none empty.", "",
        "## Translations", "",
        "| ID | Language | Direction | Licence | Status | Source updated |",
        "| --- | --- | --- | --- | --- | --- |",
        *[f"| {t[0]} | {t[1]} | {t[2]} | {t[6]} | {t[7]} | {t[10]} |" for t in translations], "",
        "## Counts", "",
        "| Measure | " + " | ".join(stats) + " |",
        "| --- | " + " | ".join("---:" for _ in stats) + " |",
        *[f"| {m} | " + " | ".join(f"{stats[t][m]:,}" for t in stats) + " |" for m in measures], "",
        "## Sources", "", "| File | SHA-256 |", "| --- | --- |",
        *[f"| `{p.relative_to(root).as_posix()}` | `{common.sha256_of(p)}` |" for p in files],
    ]
    (reports / "08_translations.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(common.SAMPLES_DIR, out / "content.sqlite", out / "reports", partial=True)
    return run(common.RAW_DIR, common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
