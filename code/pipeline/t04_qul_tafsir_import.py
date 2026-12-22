"""t04 - The QUL tafsirs (English and Urdu) copied into data/text/tafsir/, unchanged, with their ayah links.

QUL (qul.tarteel.ai, Tarteel) gives each tafsir as an SQLite file: one row per ayah (ayah_key 's:a'),
the ayah's group (group_ayah_key, the group's first ayah) and, on the group's first row only, the
group's ayahs (ayah_keys) and its text (HTML: <p>, <br>, and in Tazkirul Quran <quran ref=...> around
a quotation). The user downloaded the files on 2026-12-22 to data/raw/tafsir/tarteel/.

What this script writes, in the format of t01_tafsir_import.py (t02_tafsir_db.py reads both alike):

    data/text/tafsir/<edition>/NNN.md   one record per QUL group, headed by its key, holding QUL's text
                                        exactly as it is (the HTML included: the app hides the tags)
    data/text/tafsir/<edition>/links.csv  every ayah with its group's passage: how 'passage' when the
                                        ayah is in the key's range, 'continued' for the ayahs QUL puts
                                        in a group that started in the surah before (the key cannot
                                        cross a surah; see KEY below)
    data/text/tafsir/<edition>/edition.json  the record for readers (language included, for the app)
    data/text/tafsir/editions.csv       this script's rows; the rows of other scripts are kept

KEY: a group's key is its range in the surah where it starts ('2:1-5', or '2:5' for one ayah). QUL
puts a few groups across a surah's end (Tazkirul Quran English 57:29 with 58:1); the ayahs after
the surah's end are listed in links.csv as 'continued' and are not in the key.

The proof (the import stops if it fails): reading the files back gives every group's text, character
for character, and links.csv gives every ayah of QUL's table its own group. A run that would change a
text or links file already there stops; --replace overrides it, and only with the user's yes.

Usage (from the project root)
    python code/pipeline/t04_qul_tafsir_import.py [--replace]
    then t02_tafsir_db.py, then app_bundle.py

Writes
    the files above; output/reports/t04_qul_tafsir_import.md (counts and keys only, never text)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PROJECT_ROOT, RAW_DIR, REPORTS_DIR, utf8_console  # noqa: E402
from t01_tafsir_import import LINK_FIELDS, csv_text, merge_editions, read_records, write_folder, write_records  # noqa: E402

VERSION = "1.0"
SCRIPT = "t04_qul_tafsir_import.py"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "tafsir"
QUL_DIR = RAW_DIR / "tafsir" / "tarteel"
DOWNLOADED = "2026-12-22"

EDITIONS = [
    {
        "id": "tazkirulquran-en-qul", "file": "tazkirul-quran-en.db", "language": "en",
        "work": "tazkirulquran", "title": "Tazkirul Quran", "author": "Maulana Wahiduddin Khan (d. 2021 CE)",
        "author_name": "Maulana Wahiduddin Khan", "author_died": "1442 AH (2021 CE)",
        "print": "English; as QUL gives it (the print it was typed from is not stated)",
        "qul_slug": "tazkirul-quran-maulana-wahiduddin-khan-english", "qul_version": "1697223362",
        "qul_licence": "Copyright free",
    },
    {
        "id": "tazkirulquran-ur-qul", "file": "tazkiru-quran-ur.db", "language": "ur",
        "work": "tazkirulquran", "title": "Tazkirul Quran", "author": "Maulana Wahiduddin Khan (d. 2021 CE)",
        "author_name": "Maulana Wahiduddin Khan", "author_died": "1442 AH (2021 CE)",
        "print": "Urdu; as QUL gives it (the print it was typed from is not stated)",
        "qul_slug": "tazkirul-quran-maulana-wahiduddin-khan-urdu", "qul_version": "1697223906",
        "qul_licence": "Copyright free",
    },
    {
        "id": "maarifulquran-en-qul", "file": "en-tafsir-maarif-ul-quran.db", "language": "en",
        "work": "maarifulquran", "title": "Maariful Quran", "author": "Mufti Muhammad Shafi (d. 1396 AH)",
        "author_name": "Mufti Muhammad Shafi", "author_died": "1396 AH (1976 CE)",
        "print": "English translation; as QUL gives it (the print it was typed from is not stated)",
        "qul_slug": "maarif-ul-quran", "qul_version": "1697223421",
        "qul_licence": "Permission required",
    },
]

KEY = re.compile(r"^([1-9]\d*):([1-9]\d*)$")


# ---------------------------------------------------------------- reading QUL (tested)

def ayah_key(key: str) -> tuple[int, int]:
    m = KEY.match(key)
    if not m:
        raise ValueError(f"not an ayah key: {key!r}")
    return int(m[1]), int(m[2])


def qul_groups(rows: list[tuple]) -> list[dict]:
    """QUL's groups from its rows (ayah_key, group_ayah_key, from_ayah, to_ayah, ayah_keys, text), in
    order: {'ayahs': [(s, a), ...], 'text': ...}. Stops on anything the format does not allow: rows out
    of order, a group whose text is not on its first row, whose ayah_keys are not its rows, or whose
    rows are not consecutive ayahs."""
    order = [ayah_key(r[0]) for r in rows]
    if order != sorted(order) or len(set(order)) != len(order):
        raise ValueError("the rows are not in the Quran's order, once each")
    groups: list[dict] = []
    by_key: dict[str, dict] = {}
    for r in rows:
        key, group, text = r[0], r[1], r[5] or ""
        g = by_key.get(group)
        if g is None:
            if key != group:
                raise ValueError(f"{key}: its group {group} has not started")
            if not text:
                raise ValueError(f"{key}: a group's first row has no text")
            g = {"key": group, "ayahs": [], "text": text, "listed": (r[4] or "").split(","),
                 "from": r[2], "to": r[3]}
            by_key[group] = g
            groups.append(g)
        elif text:
            raise ValueError(f"{key}: text on a row that is not its group's first")
        elif groups[-1] is not g:
            raise ValueError(f"{key}: its group {group} is not the one before it")
        g["ayahs"].append(ayah_key(key))
    for g in groups:
        keys = [f"{s}:{a}" for s, a in g["ayahs"]]
        if g["listed"] != keys or (g["from"], g["to"]) != (keys[0], keys[-1]):
            raise ValueError(f"{g['key']}: ayah_keys, from_ayah or to_ayah are not the group's rows")
    return [{"ayahs": g["ayahs"], "text": g["text"]} for g in groups]


def place_of(ayahs: list[tuple[int, int]]) -> str:
    """A group's key: its range in the surah where it starts."""
    s, a = ayahs[0]
    b = max(x for t, x in ayahs if t == s)
    return f"{s}:{a}" if a == b else f"{s}:{a}-{b}"


def links_of(groups: list[dict]) -> list[dict]:
    """links.csv rows: each ayah with its group's key; 'continued' past the end of the key's surah."""
    rows = []
    for g in groups:
        place = place_of(g["ayahs"])
        first = g["ayahs"][0][0]
        for s, a in g["ayahs"]:
            rows.append({"surah": s, "ayah": a, "place": place, "how": "passage" if s == first else "continued"})
    return rows


def edition_files(groups: list[dict]) -> dict[str, str]:
    """{file name: content}: one NNN.md per surah of the keys, and links.csv."""
    by_surah: dict[int, list[tuple[str, str]]] = {}
    for g in groups:
        if "\n" in g["text"] or "\r" in g["text"]:
            raise ValueError(f"{place_of(g['ayahs'])}: a line break in QUL's text (the format has none)")
        by_surah.setdefault(g["ayahs"][0][0], []).append((place_of(g["ayahs"]), g["text"]))
    files = {f"{s:03d}.md": write_records(recs) for s, recs in sorted(by_surah.items())}
    files["links.csv"] = csv_text(LINK_FIELDS, links_of(groups))
    return files


def prove(groups: list[dict], files: dict[str, str]) -> list[str]:
    """Problems: the files must give back every group's text, and every ayah its group."""
    errors = []
    records = [rec for n in sorted(files) if re.fullmatch(r"\d{3}\.md", n) for rec in read_records(files[n])]
    want = [(place_of(g["ayahs"]), g["text"]) for g in groups]
    if records != want:
        errors.append(f"the records ({len(records)}) are not QUL's groups ({len(want)}), key and text")
    links = list(csv.DictReader(io.StringIO(files["links.csv"])))
    got = [(int(r["surah"]), int(r["ayah"]), r["place"]) for r in links]
    want_links = [(s, a, place_of(g["ayahs"])) for g in groups for s, a in g["ayahs"]]
    if got != want_links:
        errors.append("links.csv does not give each of QUL's ayahs its own group")
    return errors


# ---------------------------------------------------------------- the record

def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(ed: dict, groups: list[dict], path: Path) -> dict:
    tags = Counter(m.lower() for g in groups for m in re.findall(r"<([a-zA-Z]+)", g["text"]))
    continued = sum(1 for g in groups for s, _ in g["ayahs"] if s != g["ayahs"][0][0])
    crossing = [place_of(g["ayahs"]) for g in groups if len({s for s, _ in g["ayahs"]}) > 1]
    url = f"https://qul.tarteel.ai/resources/tafsir/{ed['qul_slug']}"
    lang = {"en": "English", "ur": "Urdu"}[ed["language"]]
    return {
        "edition_id": ed["id"],
        "language": ed["language"],
        "work": {"title": ed["title"], "author": ed["author_name"], "author_died": ed["author_died"]},
        "print": ed["print"],
        "source": {
            "name": "QUL (Quranic Universal Library, Tarteel)", "url": url, "qul_version": ed["qul_version"],
            "qul_licence": ed["qul_licence"], "downloaded": DOWNLOADED, "downloaded_by": "the user",
            "files": [{"file": f"data/raw/tafsir/tarteel/{path.name}", "bytes": path.stat().st_size,
                       "sha256": sha256_of(path)}],
        },
        "left_out": [],
        "import": {
            "script": SCRIPT, "version": VERSION, "unchanged": "QUL's text, character for character, its HTML included",
            "added": ["a heading per group: its ayahs"], "proof": "passed: the stored files give back every group's text",
            "tags": dict(sorted(tags.items())),
        },
        "ayah_links": {
            "method": "qul_groups", "explained": "QUL gives each comment with the group of ayahs it explains.",
            "passages": len(groups), "on_one_ayah": sum(1 for g in groups if len(g["ayahs"]) == 1),
            "groups_across_a_surah_end": crossing, "ayahs_continued": continued,
        },
        "checked_by_a_person": None,
        "about": [
            f"{ed['title']} by {ed['author_name']} (d. {ed['author_died']}), in {lang}.",
            f"The text is QUL's copy ({url}, version {ed['qul_version']}), downloaded on {DOWNLOADED}. It is stored "
            "exactly as QUL gives it; the app hides its markup. Which printed edition it was typed from is not stated, "
            "and no one has compared it with a print yet.",
            f"QUL gives each comment with the ayahs it explains: {len(groups):,} comments. "
            + (f"{len(crossing)} of QUL's groups run on into the next surah; those ayahs open the comment where it "
               "starts." if crossing else ""),
        ],
    }


# ---------------------------------------------------------------- run

def read_qul(path: Path) -> list[tuple]:
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute("SELECT ayah_key, group_ayah_key, from_ayah, to_ayah, ayah_keys, text FROM tafsir "
                           "ORDER BY rowid").fetchall()
    finally:
        con.close()


def import_edition(ed: dict, replace: bool) -> dict:
    path = QUL_DIR / ed["file"]
    rows = read_qul(path)
    groups = qul_groups(rows)
    if len(rows) != 6236:
        raise SystemExit(f"{ed['id']}: {len(rows)} rows, not the Quran's 6,236 ayahs")
    files = edition_files(groups)
    errors = prove(groups, files)
    if errors:
        raise SystemExit(f"{ed['id']}: the proof failed:\n  " + "\n  ".join(errors))
    folder = TEXT_DIR / ed["id"]
    changed = write_folder(folder, files, replace)
    back = {p.name: p.read_bytes().decode("utf-8") for p in folder.iterdir() if p.name != "edition.json"}
    errors = prove(groups, back)
    if errors:
        raise SystemExit(f"{ed['id']}: the files on disk fail the proof:\n  " + "\n  ".join(errors))
    about = record(ed, groups, path)
    (folder / "edition.json").write_bytes((json.dumps(about, indent=1, ensure_ascii=True) + "\n").encode("utf-8"))
    links = links_of(groups)
    return {
        "edition": ed["id"], "sha256": about["source"]["files"][0]["sha256"], "rows": len(rows),
        "passages": len(groups), "on_one_ayah": about["ayah_links"]["on_one_ayah"],
        "largest_group": max(len(g["ayahs"]) for g in groups), "ayahs_linked": len(links),
        "ayahs_continued": about["ayah_links"]["ayahs_continued"],
        "groups_across_a_surah_end": len(about["ayah_links"]["groups_across_a_surah_end"]),
        "chars": sum(len(g["text"]) for g in groups), "files": len(files), "files_replaced": len(changed),
        "crossing": about["ayah_links"]["groups_across_a_surah_end"],
    }


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description="Import the QUL tafsirs into data/text/tafsir.")
    ap.add_argument("--replace", action="store_true",
                    help="replace text or link files that differ from what is there (only with the user's yes)")
    args = ap.parse_args(argv)
    results = [import_edition(ed, args.replace) for ed in EDITIONS]
    rows = [{"edition_id": ed["id"], "work": ed["work"], "title": ed["title"], "author": ed["author"],
             "print": ed["print"], "source": f"qul-{ed['qul_slug']}", "shamela_id": "", "pages_sha256": r["sha256"],
             "ayahs_by": "qul_groups", "left_out": ""} for ed, r in zip(EDITIONS, results)]
    path = TEXT_DIR / "editions.csv"
    old = path.read_bytes().decode("utf-8") if path.exists() else ""
    new = merge_editions(old, rows)
    if new != old:
        path.write_bytes(new.encode("utf-8"))
    write_report(results, REPORTS_DIR / "t04_qul_tafsir_import.md")
    for r in results:
        print(f"{r['edition']}: {r['passages']} passages ({r['on_one_ayah']} on one ayah), {r['ayahs_linked']} ayahs "
              f"linked, {r['ayahs_continued']} continued past a surah's end; {r['files']} files")
    print("Proof passed. Report: output/reports/t04_qul_tafsir_import.md")
    return 0


def write_report(results: list[dict], path: Path) -> None:
    cols = [k for k in results[0] if k not in ("edition", "crossing", "sha256")]
    lines = [f"# {SCRIPT} v{VERSION}", "", "| edition | " + " | ".join(c.replace("_", " ") for c in cols) + " |",
             "|---|" + "---:|" * len(cols)]
    lines += [f"| {r['edition']} | " + " | ".join(str(r[c]) for c in cols) + " |" for r in results]
    lines += ["", "Groups that run on into the next surah (their key is the range in the first surah):", ""]
    lines += [f"- {r['edition']}: {', '.join(r['crossing'])}" for r in results]
    lines += ["", "The stored files were read back and give every group's text and every ayah's group."]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
