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

Usage (from the project root)
    python code/pipeline/scan_map.py [--only <print id>,...] [--replace]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scan_align as sa  # noqa: E402
import scan_find as sf  # noqa: E402
from common import PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402

VERSION = "0.1"
HADITH_SCANS = PROJECT_ROOT / "data" / "text" / "scans" / "hadith"
FIELDS = ["vol", "first_page", "last_page", "item", "file", "gap", "evidence_first", "evidence_last",
          "pages_tested", "pages_agreeing", "how", "chosen_by", "chosen_on"]
CHOSEN = ("omer-Iqbal", "2026-12-23")

# The items the user said yes to (2026-12-23): print id -> archive.org identifier.
CHOICES = {
    "fath-al-bari": "08-2029_202601",
    "ibn-raslan": "sirsad20",
    "minhaj": "01_20220913_20220913",
    "abudawud": "04-8461-2",
    "malik": "16241406",
    "tuhfat-al-ahwadhi": "Tuhfatul-Ahwadhi_Bi_Sharh_Jami-At-Tirmidhi",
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


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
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


def target(pr: dict) -> Path:
    kind, key = pr["cites"]
    if kind == "hadith":
        return HADITH_SCANS / key / "scans.csv"
    book, edition = key.split(":")
    return sa.TEXT / book / edition / "scans.csv"


def build(pr: dict, ident: str) -> tuple[list[dict], list[tuple[int, str]]]:
    meta = sf.fetch_json(sf.METADATA + ident, sf.CACHE / f"{ident}.json", False)
    pages = sa.samples(*pr["cites"], 10 ** 9)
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
                         "chosen_by": CHOSEN[0], "chosen_on": CHOSEN[1]})
    return rows, left


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="print ids, comma-separated")
    ap.add_argument("--replace", action="store_true", help="overwrite a different scans.csv (the user's yes)")
    args = ap.parse_args(argv)
    report = []
    for pr in sf.PRINTS:
        ident = CHOICES.get(pr["id"])
        if not ident or (args.only and pr["id"] not in args.only.split(",")):
            continue
        rows, left = build(pr, ident)
        path = target(pr)
        state = write_once(path, to_csv(rows), args.replace) if rows else "nothing to write"
        vols = sorted({r["vol"] for r in rows})
        print(f"{pr['id']}: {len(vols)} volumes, {len(rows)} rows, {len(left)} left out: {state}", flush=True)
        report.append({"id": pr["id"], "item": ident, "file": str(path.relative_to(PROJECT_ROOT)), "state": state,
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
