"""t07 - The Arabic tafsir's prints on archive.org: find the scans, test them, map their pages.

The method is code/docs/print-scans-method.md (made for the hadith); the results are in
code/docs/tafsir-scans.md. This script holds only what is the tafsir's own: the seven prints and
where our printed pages are (the <page n="V:P"/> markers in data/text/tafsir/<edition>/). The work
is done by scan_find.py (search), scan_align.py (OCR test) and scan_map.py (page map).

    find    search archive.org for each print; report the candidates
    align   test the best candidates with archive.org's OCR text against our printed pages
    map     match every printed page to the chosen items (CHOICES) and write, once,
            data/text/tafsir/<edition>/scans.csv, in scan_map.py's form: printed page P of a volume is
            scan page P + gap. A file that differs is never overwritten without --replace (the user's
            yes). A print whose volumes are separate items (al-Tabari) has all of them in CHOICES.

Arabic is written here in Buckwalter, and never printed. Downloaded files are untrusted data:
parsed as JSON or text and kept in output/scans/ia/.

Usage (from the project root)
    python code/pipeline/t07_tafsir_scans.py find  [--only <edition>,...] [--refresh]
    python code/pipeline/t07_tafsir_scans.py align [--only ...] [--items N] [--samples N] [--item <identifier>,...]
    python code/pipeline/t07_tafsir_scans.py map   [--only ...] [--dry-run] [--replace]

Writes
    output/scans/ia/...                                     archive.org's answers (cache)
    output/reports/tafsir-scan-candidates.md, .json         find: identifiers, links, counts
    output/reports/tafsir-scan-align.md, .json              align: counts and gaps
    data/text/tafsir/<edition>/scans.csv                    map
    output/reports/tafsir-scan-map.md, .json                map: volumes, gaps, what was left out
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scan_align as sa  # noqa: E402
import scan_find as sf  # noqa: E402
import scan_map as sm  # noqa: E402
from common import PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402

VERSION = "0.1"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "tafsir"
PAGE_MARK = re.compile(r'<page n="([^":<>]*):(\d+)"/>')

# As scan_find.PRINTS: title words (any one list must all be in the title), the publisher's and
# editors' phrases, the years. The id is the edition's folder.
PRINTS = [
    {"id": "tabari-hajr-1422", "label": "al-Tabari: al-Turki, Dar Hajr, Cairo 1422/2001, 24 vols",
     "title": [["tfsyr", "AlTbry"], ["jAmE", "AlbyAn"]],
     "publisher": ["dAr hjr", "hjr"], "editor": ["Altrky"], "years": ["1422", "2001"]},
    {"id": "ibnkathir-tayba-1420", "label": "Ibn Kathir: Salama, Dar Tayba, Riyadh 1420/1999, 8 vols",
     "title": [["tfsyr", "kvyr"], ["tfsyr", "AlqrAn", "AlEZym"]],
     "publisher": ["dAr Typp", "Typp"], "editor": ["slAmp"], "years": ["1420", "1999"]},
    {"id": "kashshaf-kitabarabi-1407", "label": "al-Kashshaf: Dar al-Kitab al-Arabi, Beirut 1407/1987, 4 vols",
     "title": [["Alk$Af"], ["tfsyr", "Alzmx$ry"]],
     "publisher": ["AlktAb AlErby"], "editor": ["mSTfY Hsyn"], "years": ["1407", "1987", "1986"]},
    {"id": "razi-ihya-1420", "label": "al-Razi: Dar Ihya' al-Turath al-Arabi, Beirut 1420, 32 vols",
     "title": [["Altfsyr", "Alkbyr"], ["mfAtyH", "Algyb"], ["tfsyr", "AlrAzy"], ["tfsyr", "Alfxr"]],
     "publisher": ["<HyA' AltrAv", "AHyA' AltrAv"], "editor": [], "years": ["1420", "1999"]},
    {"id": "baghawi-tayba-1417", "label": "al-Baghawi: al-Nimr and others, Dar Tayba, Riyadh 1417/1997, 8 vols",
     "title": [["tfsyr", "Albgwy"], ["mEAlm", "Altnzyl"]],
     "publisher": ["dAr Typp", "Typp"], "editor": ["Alnmr", "Dmyryp", "AlHr$"], "years": ["1417", "1997", "1409", "1411"]},
    {"id": "qurtubi-misriyya-1384", "label": "al-Qurtubi: Dar al-Kutub al-Misriyya, Cairo 1384/1964, 20 parts",
     "title": [["tfsyr", "AlqrTby"], ["AljAmE", "l>HkAm"], ["AljAmE", ">HkAm", "AlqrAn"]],
     "publisher": ["Alktb AlmSryp"], "editor": ["Albrdwny", "ATfy$"], "years": ["1384", "1964"]},
    {"id": "bahr-fikr-1420", "label": "Abu Hayyan: Sidqi Jamil, Dar al-Fikr, Beirut 1420, 10 vols",
     "title": [["AlbHr", "AlmHyT"]],
     "publisher": ["dAr Alfkr"], "editor": ["Sdqy", "jEyd"], "years": ["1420", "2000", "1412", "1992"]},
]

# The scans the user said yes to (2026-12-24; code/docs/tafsir-scans.md): the archive.org items of each
# print, and the column that says which printing they are when not ours (scan_map.LABELS).
CHOSEN = {"chosen_by": "omer-Iqbal", "chosen_on": "2026-12-24"}
CHOICES: dict[str, dict] = {
    # Imprint page (taftabry01p): 1st printing, Cairo 1422/2001: ours.
    "tabari-hajr-1422": {"items": ["TafsirTabariTurki"], "labels": {}},
    # Imprint page (tqa01p): 1st printing 1418/1997, 2nd 1420/1999: ours.
    "ibnkathir-tayba-1420": {"items": ["tafsir-ibn-kathir-tayba"], "labels": {}},
    # Our publisher; no year on the title pages. A library's copy, catalogued as 1947 (its call number), so
    # earlier than ours (3rd printing, 1407/1987).
    "kashshaf-kitabarabi-1407": {"items": ["2_20210301_20210301_0738"], "labels": {
        sm.EARLIER: "Dar al-Kitab al-Arabi, undated; catalogued as 1947"}},
    # Imprint page: 1409 AH; ours is the 4th printing, 1417. The only scan of this edition found.
    "baghawi-tayba-1417": {"items": ["quran-tafsir-baghawi-pdf"], "labels": {sm.EARLIER: "1409 AH / 1989"}},
    # Imprint page (01_156604p): 3rd printing, photographed from Dar al-Kutub al-Misriyya's 2nd (ours);
    # title pages: the General Egyptian Book Organization, 1987. (20230628_20230628_1537 is an older copy
    # of the 2nd printing itself, vol. 1 dated 1353/1935, but its vol. 2 is out of order.)
    "qurtubi-misriyya-1384": {"items": ["156609"], "labels": {
        sm.REPRINT: "3rd printing, General Egyptian Book Organization, 1987"}},
    # Title and imprint pages: prepared by Sidqi Muhammad Jamil, Dar al-Fikr, 1431-1432 / 2010.
    "bahr-fikr-1420": {"items": ["20260628_20260628_1047"], "labels": {
        sm.REPRINT: "Dar al-Fikr, 1431\u20131432 AH / 2010"}},
}


# ---------------------------------------------------------------- our printed pages (tested)

def pages_of(md: str) -> list[tuple[int, int, str]]:
    """(vol, page, text) for each page marker of a surah file: from the marker to the next one. A
    page of an unnumbered volume (the Kashshaf's preface) is left out. The passage headings and the
    copy's own tags are not text."""
    marks = list(PAGE_MARK.finditer(md))
    out = []
    for i, m in enumerate(marks):
        if not m[1].isdigit():
            continue
        end = marks[i + 1].start() if i + 1 < len(marks) else len(md)
        out.append((int(m[1]), int(m[2]), sa.TAG.sub(" ", re.sub(r"(?m)^## .*$", " ", md[m.end():end]))))
    return out


def our_pages(edition: str, root: Path = TEXT_DIR) -> list[tuple[int, int, str]]:
    """Every printed page we have, in the print's order; a page the copy splits is joined."""
    rows: dict[tuple[int, int], str] = {}
    for f in sorted((root / edition).glob("[0-9][0-9][0-9].md")):
        for v, p, t in pages_of(f.read_bytes().decode("utf-8")):
            rows[v, p] = f"{rows[v, p]} {t}" if (v, p) in rows else t
    return [(v, p, t) for (v, p), t in sorted(rows.items())]


def samples(rows: list[tuple[int, int, str]], n: int, seed: int = 1) -> list[tuple[int, int, str]]:
    """n of the pages with enough words, spread by chance, in order."""
    rows = [r for r in rows if len(sa.words(r[2])) >= sa.MIN_WORDS]
    random.Random(seed).shuffle(rows)
    return sorted(rows[:n], key=lambda r: (r[0], r[1]))


# ---------------------------------------------------------------- find

def find(prints: list[dict], refresh: bool) -> None:
    results = []
    for pr in prints:
        docs = sf.search(pr, refresh)
        scored = []
        for ident, doc in docs.items():
            s = sf.score(doc, pr)
            if s["title"]:
                scored.append({"identifier": ident, **s, "title_numbers": sf.numbers_in_title(doc),
                               "imagecount": doc.get("imagecount")})
        scored.sort(key=lambda x: (-x["score"], x["identifier"]))
        for c in scored[:sf.TOP]:
            meta = sf.fetch_json(sf.METADATA + urllib.parse.quote(c["identifier"]), sf.CACHE / f"{c['identifier']}.json",
                                 refresh)
            c.update(sf.files_summary(meta))
            c["link"] = f"https://archive.org/details/{c['identifier']}"
        last: dict[int, int] = {}
        for v, p, _ in our_pages(pr["id"]):
            last[v] = max(last.get(v, 0), p)
        results.append({"id": pr["id"], "label": pr["label"], "found": len(docs), "title_matches": len(scored),
                        "with_publisher": sum(1 for c in scored if c["publisher"]), "volumes": len(last),
                        "our_pages": last, "candidates": scored[:sf.TOP]})
        print(f"{pr['id']}: {len(docs)} items, {len(scored)} title matches, "
              f"{results[-1]['with_publisher']} name the publisher; best score {scored[0]['score'] if scored else '-'}",
              flush=True)
    sf.write_report(results, REPORTS_DIR / "tafsir-scan-candidates.md")
    (REPORTS_DIR / "tafsir-scan-candidates.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print("report output/reports/tafsir-scan-candidates.md")


# ---------------------------------------------------------------- align

def items(pr: dict, want: int, lookups: int, named: list[str]) -> list[tuple[dict, dict]]:
    """The items to test: those named, else the best-ranked with OCR text."""
    if not named:
        return sa.items_with_ocr(pr, want, lookups)
    out = []
    for ident in named:
        meta = sf.fetch_json(sf.METADATA + urllib.parse.quote(ident), sf.CACHE / f"{ident}.json", False)
        out.append(({"identifier": ident, "score": 0}, meta))
    return out


def align(prints: list[dict], want: int, n: int, lookups: int, named: list[str], out: str) -> None:
    path = REPORTS_DIR / f"{out}.json"
    results = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    for pr in prints:
        ours = {pr["id"]: samples(our_pages(pr["id"]), n)}
        old = next((r for r in results if r["id"] == pr["id"]), None)
        res = old or {"id": pr["id"], "label": pr["label"], "main": pr["id"], "samples": {}, "items": []}
        if old is None:
            results.append(res)
        res["samples"] = {pr["id"]: len(ours[pr["id"]])}
        print(pr["id"], flush=True)
        for s, meta in items(pr, want, lookups, named):
            if not sa.ocr_files(meta):
                print(f"  {s['identifier']}: no OCR text", flush=True)
                continue
            try:
                r = sa.test_item(s["identifier"], meta, ours)
            except (OSError, ValueError) as e:
                print(f"  {s['identifier']}: could not be read ({type(e).__name__})", flush=True)
                continue
            r["score"] = s["score"]
            src = r["sources"][pr["id"]]
            src["verdict"] = sa.verdict(src)
            res["items"] = [x for x in res["items"] if x["identifier"] != r["identifier"]] + [r]
            print(f"  {r['identifier']}: {r['files']} PDFs, {r['leaves']} scan pages, {src['clear']}/{src['tried']} "
                  f"clear, {src['verdict']}", flush=True)
            path.write_text(json.dumps(results, indent=1), encoding="utf-8")
            sa.write_report(results, REPORTS_DIR / f"{out}.md")
    print(f"report output/reports/{out}.md")


# ---------------------------------------------------------------- map

def rows_of(pages: list[tuple[int, int, str]], tests: list[tuple[str, dict, list[dict]]],
            labels: dict) -> tuple[list[dict], list[tuple[int, str]]]:
    """scans.csv's rows from each item's test: (item, its catalogue record, scan_align's volumes). A
    volume's rows reach from its first page to its last, those with too few words to test included.
    Each volume is taken from the item whose pages agree with it best, if it passes
    scan_map.accept; the volumes left out come with the reason."""
    span: dict[int, list[int]] = {}
    for v, p, _ in pages:
        span.setdefault(v, []).append(p)
    best: dict[int, tuple] = {}
    for ident, meta, volumes in tests:
        for v in volumes:
            good = (not sm.accept(v), v["covered"] * v["alone"])
            if v["vol"] not in best or good > best[v["vol"]][0]:
                best[v["vol"]] = (good, ident, meta, v)
    rows, left = [], []
    for vol in sorted(span):
        if vol not in best:
            left.append((vol, "no clear match"))
            continue
        _, ident, meta, v = best[vol]
        why = sm.accept(v)
        if why:
            left.append((vol, why))
            continue
        file = sm.pdf_name(meta, v["file"]) if sm.pdfs(meta) > 1 else ""
        for r in sm.volume_rows(vol, min(span[vol]), max(span[vol]), v["stretches"]):
            rows.append({**r, "item": ident, "file": file, "how": "ocr", **labels})
    return rows, left


def map_pages(prints: list[dict], replace: bool, dry: bool) -> None:
    report = []
    for pr in prints:
        choice = CHOICES.get(pr["id"])
        if not choice:
            print(f"{pr['id']}: no item chosen")
            continue
        pages = our_pages(pr["id"])
        full = [r for r in pages if len(sa.words(r[2])) >= sa.MIN_WORDS]
        tests = []
        for ident in choice["items"]:
            meta = sf.fetch_json(sf.METADATA + urllib.parse.quote(ident), sf.CACHE / f"{ident}.json", False)
            tests.append((ident, meta, sa.test_item(ident, meta, {"ours": full})["sources"]["ours"]["volumes"]))
        rows, left = rows_of(pages, tests, {**CHOSEN, **choice["labels"]})
        path = TEXT_DIR / pr["id"] / "scans.csv"
        state = ("nothing to write" if not rows else "dry run: not written" if dry
                 else sm.write_once(path, sm.to_csv(rows), replace))
        tested, agree = (sum(r[k] for r in rows) for k in ("pages_tested", "pages_agreeing"))
        print(f"{pr['id']}: {len({r['vol'] for r in rows})} volumes, {len(rows)} rows, {agree}/{tested} pages agree, "
              f"{len(left)} left out: {state}", flush=True)
        report.append({"id": pr["id"], "items": choice["items"], "state": state, "agree": agree, "tested": tested,
                       "rows": [[r["vol"], r["first_page"], r["last_page"], r["gap"], r["pages_agreeing"],
                                 r["pages_tested"]] for r in rows], "left_out": left})
    L = [f"# The tafsir's scans.csv (t07_tafsir_scans.py v{VERSION})", "",
         "Printed page P of a volume is scan page P + gap, counted from 0. Counts only.", ""]
    for r in report:
        L += [f"## {r['id']} ({r['state']})", "", f"{', '.join(r['items'])}; {r['agree']:,} of {r['tested']:,} pages "
              "had their own best scan page at the gap. Left out: "
              + ("; ".join(f"vol. {v} ({w})" for v, w in r["left_out"]) or "none") + ".", "",
              "| Vol | Pages | Gap | Agreeing |", "|---:|---|---:|---:|"]
        L += [f"| {v} | {a}-{b} | {g:+d} | {n} / {t} |" for v, a, b, g, n, t in r["rows"]] + [""]
    (REPORTS_DIR / "tafsir-scan-map.md").write_text("\n".join(L), encoding="utf-8")
    (REPORTS_DIR / "tafsir-scan-map.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("report output/reports/tafsir-scan-map.md")


# ---------------------------------------------------------------- run

def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["find", "align", "map"])
    ap.add_argument("--only", help="editions, comma-separated")
    ap.add_argument("--refresh", action="store_true", help="find: ask archive.org again instead of the cache")
    ap.add_argument("--items", type=int, default=6, help="align: candidates with OCR tested per print")
    ap.add_argument("--samples", type=int, default=400, help="align: our pages tested per print")
    ap.add_argument("--lookups", type=int, default=sa.MAX_LOOKUPS, help="align: catalogue records read per print")
    ap.add_argument("--item", help="align: test these items only, comma-separated")
    ap.add_argument("--replace", action="store_true", help="map: overwrite a different scans.csv (the user's yes)")
    ap.add_argument("--dry-run", action="store_true", help="map: the report only, no scans.csv")
    ap.add_argument("--out", default="tafsir-scan-align", help="align: report name in output/reports/")
    args = ap.parse_args(argv)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    prints = [p for p in PRINTS if not args.only or p["id"] in args.only.split(",")]
    if args.step == "find":
        find(prints, args.refresh)
    elif args.step == "map":
        map_pages(prints, args.replace, args.dry_run)
    else:
        align(prints, args.items, args.samples, args.lookups, args.item.split(",") if args.item else [], args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
