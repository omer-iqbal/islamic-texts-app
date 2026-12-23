"""r06 - al-Kashif: the editors' study (vol. 1 pp. 1-185), which JK lacks, from Shamela 4's copy of the same print.

The user's decision (omer-Iqbal, 2026-12-23; code/docs/rijal-sources.md, "Round 2"): al-Dhahabi's text
comes from OpenITI's JK000111 as it is (r05); the editors' study, which JK lacks, from Shamela 4's
copy (book 1616, the same Dar al-Qibla print) as it is, in a commit of its own, with a list saying
which copy each page comes from. "The file represents the actual data our print would have."

What is added, before r05's first record (al-Dhahabi's preface, which opens with <page n="1:187"/>):
Shamela's pages of vol. 1 before p. 187, in its page order (pp. 1, 1, 3, 5, 7-185: the print's
blank pages are not in the copy), each as r01 writes a Shamela page: <page n="1:P"/> where the page
starts, then its text with Shamela's line break (CR) written as LF. Nothing else is changed.

Records, cut at the start of a line:
    front:1:1        the first page's text up to its first heading
    front:1:<p>      a heading line (Shamela's title tag) up to the next; -2, -3 when a page has more
A cut at a page's first line takes the page's marker with it.

The proof: the new records, our markers removed, are the pages' text (CR as LF) in order; their
markers name the pages in order; r05's records are kept as they are, after them; the source is the
file the download manifest pinned. pages.csv lists every page marker of the edition in reading
order, with the copy it comes from.

A run on a folder that holds the study already checks it and changes nothing ("unchanged"); a
folder that holds other front records, or does not open with r05's preface, stops the run.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r06_kashif_study.py [--check]
Writes in data/text/rijal/al-kashif-al-sitta/dar-al-qibla-1413/: vol-01.md (the study's records
first), entries.csv (their rows first, seq renumbered), edition.json ("added"), pages.csv (n, page,
copy, file); output/reports/r06_kashif_study.md, .json (counts and places only, never text).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r05_kashif_import as r05  # noqa: E402
from common import RAW_DIR, REPORTS_DIR, utf8_console  # noqa: E402
from dict_text import csv_bytes, json_bytes, read_csv  # noqa: E402
from hc_import import read_records, write_records  # noqa: E402

VERSION = "0.1"
SCRIPT = "r06_kashif_study.py"
COPY = "shamela4-1616"
BASE_COPY = r05.COPY
SOURCE = RAW_DIR / "rijal" / "shamela4" / "1616" / "pages.jsonl"
FIRST = '<page n="1:187"/>'            # r05's first record opens here: al-Dhahabi's preface
BEFORE = (1, 187)                     # the study: Shamela's pages of vol. 1 before p. 187
NOTE = f"from {COPY}: the editors' study"
KIND = "front"
TITLE = re.compile(r"""^<span data-type=['"]title['"]""")
PAGE_FIELDS = ["n", "page", "copy", "file"]
FILE = "vol-01.md"


# ---------------------------------------------------------------- pages, cuts, proof (tested)

def study_pages(pages: list[dict]) -> list[dict]:
    """Shamela's pages of vol. 1 before p. 187 that hold text, in its page order (page_id)."""
    ps = sorted(pages, key=lambda p: p["page_id"])
    return [p for p in ps if (int(p["part"]), p["page_num"]) < BEFORE and int(p["part"]) == 1
            and (p.get("body") or "").strip()]


def marker(p: dict) -> str:
    return f'<page n="{int(p["part"])}:{p["page_num"]}"/>'


def page_text(p: dict) -> str:
    return p["body"].replace("\r", "\n")


def study_records(pages: list[dict]) -> list[dict]:
    """The study's records: place, page, last_page, text, in reading order."""
    cuts = [(0, 0)]
    for i, p in enumerate(pages):
        for m in re.finditer(r"[^\r]+", p["body"]):
            if TITLE.match(m[0]) and (i, m.start()) != (0, 0):
                cuts.append((i, m.start()))
    full = [marker(p) + page_text(p) for p in pages]
    starts, total = [], 0
    for t in full:
        starts.append(total)
        total += len(t)
    joined = "".join(full)

    def pos(i: int, off: int) -> int:
        return starts[i] + (0 if off == 0 else len(marker(pages[i])) + off)

    out, seen = [], Counter()
    for k, (i, off) in enumerate(cuts):
        end = pos(*cuts[k + 1]) if k + 1 < len(cuts) else total
        page = f"{int(pages[i]['part'])}:{pages[i]['page_num']}"
        seen[page] += 1
        place = f"{KIND}:{page}" + ("" if seen[page] == 1 else f"-{seen[page]}")
        text = joined[pos(i, off):end]
        out.append({"place": place, "page": page, "text": text})
    for r, last in zip(out, r05.last_pages(out)):
        r["last_page"] = last
    return out


def prove(pages: list[dict], recs: list[dict], old: list[tuple[str, str]], new: list[tuple[str, str]]) -> list[str]:
    errors = []
    joined = "".join(r["text"] for r in recs)
    if r05.OUR_MARK.sub("", joined) != "".join(page_text(p) for p in pages):
        errors.append("the study's records without our markers are not Shamela's pages")
    if r05.OUR_MARK.findall(joined) != [f"{int(p['part'])}:{p['page_num']}" for p in pages]:
        errors.append("the study's markers do not name Shamela's pages in order")
    if new[len(recs):] != old:
        errors.append("r05's records are not kept as they were")
    places = [p for p, _ in new]
    if len(set(places)) != len(places):
        errors.append("a place is used twice")
    content = write_records(new)
    if read_records(content) != new:
        errors.append("reading the file back does not give the records")
    return errors


def page_rows(files: dict[str, list[tuple[str, str]]], kinds: dict[str, str]) -> list[dict]:
    """Every page marker of the edition in reading order, with the copy it comes from."""
    out = []
    for name in sorted(files):
        for place, text in files[name]:
            copy = COPY if kinds.get(place) == KIND else BASE_COPY
            for page in r05.OUR_MARK.findall(text):
                out.append({"n": len(out) + 1, "page": page, "copy": copy, "file": name})
    return out


def entry_rows(recs: list[dict], rows: list[dict]) -> list[dict]:
    """The study's rows first, then r05's rows, seq renumbered."""
    new = [{"seq": 0, "key": f"{r05.EDITION_ID}:{r['place']}", "place": r["place"], "kind": KIND, "number": "",
            "page": r["page"], "last_page": r["last_page"], "heads": "", "note": NOTE, "file": FILE} for r in recs]
    return [{**r, "seq": n} for n, r in enumerate(new + rows, 1)]


# ---------------------------------------------------------------- the run

def pinned_pages() -> tuple[list[dict], dict]:
    man = json.loads(r05.MANIFEST.read_text(encoding="utf-8"))
    files = {f["path"]: f for f in man["shamela4"]["copies"][COPY]["files"]}
    rel = SOURCE.relative_to(RAW_DIR / "rijal").as_posix()
    got = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if files.get(rel, {}).get("sha256") != got:
        raise SystemExit(f"{rel}: not the file the download manifest pinned")
    pages = [json.loads(line) for line in SOURCE.read_text(encoding="utf-8").splitlines() if line.strip()]
    return pages, {"path": rel, "sha256": got, "revision": man["shamela4"].get("revision", ""),
                   "dataset": man["shamela4"].get("dataset", "")}


def run(check_only: bool, folder: Path = r05.OUT_DIR, pages_raw: list[dict] | None = None,
        pin: dict | None = None) -> dict:
    if pages_raw is None:
        pages_raw, pin = pinned_pages()
    pages = study_pages(pages_raw)
    recs = study_records(pages)
    files = {f.name: read_records(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("vol-*.md"))}
    old = files[FILE]
    rows = read_csv(folder / "entries.csv")
    edition = json.loads((folder / "edition.json").read_text(encoding="utf-8"))
    base = {"script": SCRIPT, "version": VERSION, "errors": []}
    info = {"copy": COPY, "pages": len(pages), "first_page": recs[0]["page"], "last_page": recs[-1]["last_page"],
            "records": len(recs), "headings": len(recs) - 1, "letters": sum(len(r05.LETTER.findall(page_text(p)))
                                                                           for p in pages)}
    if edition.get("added"):
        mine = [(r["place"], r["text"]) for r in recs]
        ok = old[:len(recs)] == mine and [r["kind"] for r in rows[:len(recs)]] == [KIND] * len(recs)
        return base | {"written": "unchanged: added already" if ok else "not written: the study is not Shamela's",
                       "errors": [] if ok else ["the study in data/text is not Shamela's pages"], "added": info}
    if not old or old[0][0] != "intro" or not old[0][1].startswith(FIRST) or any(r["kind"] == KIND for r in rows):
        return base | {"written": "not written", "errors": ["the folder does not open with r05's preface"]}
    new = [(r["place"], r["text"]) for r in recs] + old
    errors = prove(pages, recs, old, new)
    rows2 = entry_rows(recs, rows)
    files2 = {**files, FILE: new}
    kinds = {r["place"]: r["kind"] for r in rows2}
    pages_csv = page_rows(files2, kinds)
    edition["added"] = [info | {"file": pin, "decided_by": "omer-Iqbal", "decided_on": "2026-12-23",
                                "script": f"{SCRIPT} {VERSION}", "note": NOTE,
                                "how": "Shamela's pages as they are, before r05's first record: <page n=\"1:P\"/> where "
                                       "each page starts, its line break (CR) written as LF; records cut at its "
                                       "headings"}]
    edition["text"]["changed"].append(f"vol. 1 pp. {info['first_page']}-{info['last_page']} (the editors' study) "
                                      f"added from {COPY} ({SCRIPT}; edition.json 'added'; pages.csv)")
    edition["text"]["records"] += "; front:1:<p> (the editors' study, from Shamela)"
    edition["other_copies"][COPY] = edition["other_copies"][COPY].replace(
        "the source of the editors' study (r06)", "the source of the editors' study, added by r06")
    contents = {FILE: write_records(new).encode("utf-8"), "entries.csv": csv_bytes(r05.ENTRY_FIELDS, rows2),
                "edition.json": json_bytes(edition), "pages.csv": csv_bytes(PAGE_FIELDS, pages_csv)}
    written = "not written: errors" if errors else "checked, not written" if check_only else "written"
    if not errors and not check_only:
        for name, b in contents.items():
            (folder / name).write_bytes(b)
    by_copy = Counter(r["copy"] for r in pages_csv)
    return base | {"written": written, "errors": errors, "added": info, "pages_csv_rows": len(pages_csv),
                   "pages_by_copy": dict(by_copy), "entry_rows": len(rows2),
                   "places": [r["place"] for r in recs]}


def write_report(r: dict, path: Path) -> None:
    L = [f"# r06 al-Kashif: the editors' study from Shamela (v{VERSION})", "",
         f"data/text: {r['written']}. Counts and places only; no text.", ""]
    for k, v in r.get("added", {}).items():
        L.append(f"- {k.replace('_', ' ')}: {v}")
    for k in ("pages_csv_rows", "pages_by_copy", "entry_rows", "places"):
        if k in r:
            L.append(f"- {k.replace('_', ' ')}: {r[k]}")
    L += [f"- error: {e}" for e in r["errors"]]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(r, indent=1, ensure_ascii=True) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="everything but the writing")
    r = run(ap.parse_args(argv).check)
    path = REPORTS_DIR / "r06_kashif_study.md"
    if "places" in r:                   # once added, the report of the run that added it stays
        write_report(r, path)
    a = r.get("added", {})
    print(f"kashif study: {a.get('pages', 0)} pages, {a.get('records', 0)} records; data/text {r['written']}; "
          f"errors {len(r['errors'])}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
