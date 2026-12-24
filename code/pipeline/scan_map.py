"""scan_map - Step 2 of the print-scans plan: write scans.csv, printed page to archive.org scan page.

The plan is code/docs/print-scans-plan.md. scan_align.py found which archive.org item is our
printing for each print; the user said yes to these (2026-12-23), listed in CHOICES (HELD: chosen,
but written by scan_hadith.py, see there). For each, this
script matches every printed page we have (not a sample) to the item's scan pages, reads the gap
per volume (scan_align.pool_volumes), and keeps the volumes that pass ACCEPT. It writes, once:

    data/text/hadith-commentary/<book>/<edition>/scans.csv     a commentary print
    data/text/scans/hadith/<collection>/scans.csv              a hadith print

One row per stretch of one gap. Printed page P of volume `vol` (first_page <= P <= last_page) is
scan page P + gap of the PDF `file` in the item (its name without ".pdf"), counted from 0 as
archive.org's viewer counts: https://archive.org/details/<item>/<file>/page/n<P + gap> (file and
item URL-quoted). `file` is empty when the item has one PDF: the viewer then needs
https://archive.org/details/<item>/page/n<P + gap> (with the file name it opens at the start).
Checked by eye 2026-12-23: Fath al-Bari vol. 1 n99 is printed p. 100; al-Minhaj part 15 n177 is
p. 180; Malik n631 opens book 30, which our data puts on p. 601. The stretches of a volume are made
contiguous: each runs to the page before the next one's first evidence; evidence_first and
evidence_last are the pages that showed the gap. A file that exists and differs is never
overwritten without --replace (the user's yes).

A print that serves more than one text (SHARED: al-Sindi's and al-Suyuti's glosses are printed under the
Sunan al-Nasa'i) is matched once, from the texts of all its glosses on each page, and each text gets
the same file. A scan of a later photographic reprint with the same pages (REPRINTS; the user allowed
these when every checked page matches, labelled "reprint") has one more column, reprint: which
printing the scan is. A scan of an earlier printing that ours was photographed from (EARLIER_PRINTINGS)
has the column earlier_printing instead. An item that holds other books too is read only for the files of ONLY_FILES.

Usage (from the project root)
    python code/pipeline/scan_map.py [--only <print id>,...] [--replace]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scan_align as sa  # noqa: E402
import scan_find as sf  # noqa: E402
from common import PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402

VERSION = "0.3"
HADITH_SCANS = PROJECT_ROOT / "data" / "text" / "scans" / "hadith"
FIELDS = ["vol", "first_page", "last_page", "item", "file", "gap", "evidence_first", "evidence_last",
          "pages_tested", "pages_agreeing", "how", "chosen_by", "chosen_on"]
REPRINT = "reprint"      # one more column, only in the file of a print whose scan is a reprint
EARLIER = "earlier_printing"    # the same for a scan of an earlier printing with our print's pages
LABELS = [REPRINT, EARLIER]
CHOSEN = ("omer-Iqbal", "2026-12-23")
CHOSEN_ON = {"01121201": "2026-12-24", "IslamSpirit-Mawsoaat-Hadith-PDF-01": "2026-12-24"}   # item -> date

# An item that is a whole library: the files that are our print.
ONLY_FILES = {"IslamSpirit-Mawsoaat-Hadith-PDF-01": r"0[1-8]_1066(36|37|38|39)[._]"}
# Its imprint page (01_106636p): 1st printing Cairo 1348/1930; 2nd, photographed from it, 1406/1986 (ours);
# 3rd 1409/1988; 4th 1414/1994 (this scan).
REPRINTS = {"IslamSpirit-Mawsoaat-Hadith-PDF-01": "4th printing, 1414 AH / 1994"}
# Its 18 title pages: 1st printing, al-Matba'a al-Misriyya, Cairo; parts 1-10 1347/1929, 11-18 1349/1930.
# Ours is Dar Ihya' al-Turath's of 1392 (the label: the user's yes, 2026-12-24).
EARLIER_PRINTINGS = {"01_20220913_20220913": "1st printing, 1347\u20131349 AH / 1929\u20131930"}
NASAI_GLOSSES = ["hashiyat-al-sindi-nasai:matbuat-islamiyya-1406", "zahr-al-ruba:matbuat-islamiyya-1406"]
SHARED = {"nasai-glosses": NASAI_GLOSSES}
# Copies that split a printed page into several (5,204 for 1,246): their pages are joined first. (The Tuhfa's
# copy gives one page twice; its file, written before this, counts that page twice: no link differs.)
SPLIT = {"kifayat-al-hajah:dar-al-jil"}

# The items the user said yes to (2026-12-23; the last two 2026-12-24): print id -> archive.org identifier.
CHOICES = {
    "fath-al-bari": "08-2029_202601",
    "ibn-raslan": "sirsad20",
    "minhaj": "01_20220913_20220913",
    "abudawud": "04-8461-2",
    "malik": "16241406",
    "tuhfat-al-ahwadhi": "Tuhfatul-Ahwadhi_Bi_Sharh_Jami-At-Tirmidhi",
    "kifayat-al-hajah": "01121201",
    "nasai-glosses": "IslamSpirit-Mawsoaat-Hadith-PDF-01",
}

# Chosen too, but not written: with every page tested, our hadith page data wobbles (where it says
# a hadith starts is a page or two off in places: Malik book 29 hadith 108 is on p. 598 in our data
# and p. 600 in the print) and these prints' volumes break into stretches that cannot be told from
# real scan changes. scan_hadith.py writes them instead, reading each hadith's page off the scan.
HELD = {
    "bukhari": "20201128_20201128_1851",
    "muslim": "20210123_202101",
    "tirmidhi": "SunanTirmithiHalabi",
    "ibnmajah": "SunanIbnMajaHalabi",
    "nasai": "IslamSpirit-Mawsoaat-Hadith-PDF-01",
}

# A volume is written when nearly all its pages fall in a few stretches of one gap, and enough of
# them had their own best scan page at that gap (chance is about 1 in 9).
ACCEPT = {"covered": 0.9, "stretches": 3, "alone": 0.4, "samples": 10}


def accept(v: dict) -> str:
    """'' when a volume passes, else why not."""
    if v["samples"] < ACCEPT["samples"]:
        return f"only {v['samples']} pages matched"
    if v["covered"] < ACCEPT["covered"]:
        return f"only {v['covered']:.0%} of its pages in a stretch"
    if len(v["stretches"]) > ACCEPT["stretches"]:
        return f"{len(v['stretches'])} stretches"
    if v["alone"] < ACCEPT["alone"]:
        return f"weak: {v['alone']:.0%} of pages agree on their own"
    return ""


def volume_rows(vol: int, first: int, last: int, stretches: list[dict]) -> list[dict]:
    """Contiguous rows for one volume: from its first page we have to its last."""
    rows = []
    for i, st in enumerate(stretches):
        rows.append({"vol": vol, "first_page": first if i == 0 else rows[-1]["last_page"] + 1,
                     "last_page": stretches[i + 1]["first"] - 1 if i + 1 < len(stretches) else max(last, st["last"]),
                     "gap": st["gap"], "evidence_first": st["first"], "evidence_last": st["last"],
                     "pages_tested": st["points"], "pages_agreeing": st["alone"]})
    return rows


def pdf_name(meta: dict, base: str) -> str:
    """The viewer's name for the book whose OCR is `base`: its PDF's name without ".pdf" (checked
    2026-12-23: /details/<item>/<that name>/page/n99 opens it; with ".pdf" it does not)."""
    names = {f.get("name", "") for f in meta.get("files", []) or []}
    if base + ".pdf" in names or base + ".PDF" in names:
        return base
    raise SystemExit(f"{meta.get('metadata', {}).get('identifier')}: no PDF for an OCR file")


def pdfs(meta: dict) -> int:
    return sum(1 for f in meta.get("files", []) or []
               if f.get("source") == "original" and f.get("name", "").lower().endswith(".pdf"))


def item_meta(ident: str) -> dict:
    """The item's catalogue record, with only our print's files when it holds other books too."""
    meta = sf.fetch_json(sf.METADATA + ident, sf.CACHE / f"{ident}.json", False)
    only = ONLY_FILES.get(ident)
    if not only:
        return meta
    return {**meta, "files": [f for f in meta.get("files", []) or [] if re.match(only, f.get("name", ""))]}


def chosen(ident: str) -> dict:
    """The columns that say who chose the item and when, and which printing it is when not ours."""
    out = {"chosen_by": CHOSEN[0], "chosen_on": CHOSEN_ON.get(ident, CHOSEN[1])}
    for column, printings in ((REPRINT, REPRINTS), (EARLIER, EARLIER_PRINTINGS)):
        if ident in printings:
            out[column] = printings[ident]
    return out


def merge_pages(texts: list[list[tuple[int, int, str]]]) -> list[tuple[int, int, str]]:
    """One row per printed page with all its words: the texts may be printed together on it, and a copy
    may split a printed page into several (al-Sindi on Ibn Majah: 5,204 for 1,246)."""
    out: dict[tuple[int, int], str] = {}
    for rows in texts:
        for v, p, t in rows:
            out[v, p] = f"{out[v, p]} {t}" if (v, p) in out else t
    return [(v, p, t) for (v, p), t in sorted(out.items())]


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    fields = FIELDS + [c for c in LABELS if any(r.get(c) for r in rows)]
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def write_once(path: Path, text: str, replace: bool) -> str:
    """'new', 'unchanged' or 'replaced'; stops when the file differs and replace is not given."""
    if path.exists():
        old = path.read_text(encoding="utf-8")
        if old == text:
            return "unchanged"
        if not replace:
            raise SystemExit(f"{path.relative_to(PROJECT_ROOT)} exists and differs: rerun with --replace "
                             "only on the user's yes")
        path.write_text(text, encoding="utf-8", newline="\n")
        return "replaced"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return "new"


def target(cites: tuple[str, str]) -> Path:
    kind, key = cites
    if kind == "hadith":
        return HADITH_SCANS / key / "scans.csv"
    book, edition = key.split(":")
    return sa.TEXT / book / edition / "scans.csv"


def build(cites: list[tuple[str, str]], ident: str) -> tuple[list[dict], list[tuple[int, str]]]:
    meta = item_meta(ident)
    texts = [sa.samples(*c, 10 ** 9) for c in cites]
    pages = merge_pages(texts) if len(cites) > 1 or cites[0][1] in SPLIT else texts[0]
    test = sa.test_item(ident, meta, {"ours": pages})["sources"]["ours"]
    span: dict[int, list[int]] = {}
    for v, p, _ in pages:
        span.setdefault(v, []).append(p)
    rows, left = [], []
    found = {v["vol"]: v for v in test["volumes"]}
    for vol in sorted(span):
        v = found.get(vol)
        why = accept(v) if v else "no clear match"
        if why:
            left.append((vol, why))
            continue
        for r in volume_rows(vol, min(span[vol]), max(span[vol]), v["stretches"]):
            rows.append({**r, "item": ident, "file": pdf_name(meta, v["file"]) if pdfs(meta) > 1 else "", "how": "ocr",
                         **chosen(ident)})
    return rows, left


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="print ids, comma-separated")
    ap.add_argument("--replace", action="store_true", help="overwrite a different scans.csv (the user's yes)")
    args = ap.parse_args(argv)
    report = []
    cites = {pr["id"]: [pr["cites"]] for pr in sf.PRINTS} | {
        k: [("commentary", e) for e in eds] for k, eds in SHARED.items()}
    for pid, ident in CHOICES.items():
        if args.only and pid not in args.only.split(","):
            continue
        rows, left = build(cites[pid], ident)
        paths = [target(c) for c in cites[pid]]
        state = ", ".join(write_once(p, to_csv(rows), args.replace) for p in paths) if rows else "nothing to write"
        vols = sorted({r["vol"] for r in rows})
        print(f"{pid}: {len(vols)} volumes, {len(rows)} rows, {len(left)} left out: {state}", flush=True)
        report.append({"id": pid, "item": ident,
                       "file": ", ".join(p.relative_to(PROJECT_ROOT).as_posix() for p in paths), "state": state,
                       "volumes": vols, "rows": len(rows), "left_out": left,
                       "changes": [(r["vol"], r["first_page"], r["gap"]) for r in rows
                                   if r["first_page"] != min(x["first_page"] for x in rows if x["vol"] == r["vol"])]})
    for pid, ident in HELD.items():
        print(f"{pid}: held ({ident}): our hadith page data is too uneven here; scan_hadith.py writes it")
    L = [f"# scans.csv written (scan_map.py v{VERSION})", "",
         "Held, written by scan_hadith.py instead (our hadith page data too uneven for this script): "
         + ", ".join(f"{k} ({v})" for k, v in HELD.items()) + ".", "",
         "| Print | Item | Volumes written | Rows | Gap changes within a volume | Volumes left out | File |",
         "|---|---|---|---:|---|---|---|"]
    for r in report:
        L.append(f"| {r['id']} | {r['item']} | {', '.join(map(str, r['volumes'])) or '-'} | {r['rows']} | "
                 f"{'; '.join(f'vol {v} from p. {p}: {g}' for v, p, g in r['changes']) or '-'} | "
                 f"{'; '.join(f'{v} ({w})' for v, w in r['left_out']) or '-'} | {r['file']} ({r['state']}) |")
    (REPORTS_DIR / "scan-map.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (REPORTS_DIR / "scan-map.json").write_text(json.dumps(report, indent=1, ensure_ascii=True), encoding="utf-8")
    print("report output/reports/scan-map.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
