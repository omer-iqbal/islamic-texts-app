"""hadith_shamela_scans - the scan maps of Musnad Ahmad and Sunan al-Darimi (issue 100): which archive.org scan
holds each volume and how far its pages are from the printed ones, written once to
data/text/scans/hadith/<collection>/scans.csv (scan_db.py's columns; code/docs/print-scans-plan.md).

The scans (code/docs/hadith-sources.md, "The copies checked against the scans"): archive.org `musnadahmed`,
one PDF a volume (ahmd_VV), and `SunanDarimiDarani`, one PDF (sdarmi) for the 4 volumes, whose pages are
numbered on from one volume to the next. In both, scan page n (counted from 0) is printed page n + 1: gap -1.

A volume gets a row only on evidence:
- Ahmad: the item's page labels (data/raw/hadith/scans/musnadahmed/ahmd_VV_page_numbers.json, archive.org's
  page numbers read off each leaf by machine: how 'page_data'): pages tested = the leaves holding the copy's
  pages that have a label, agreeing = those whose label is leaf + 1, or its last two digits or more (a 3-digit
  page read without its first digit: label_agrees). The labels are noisy (also an index's own numbers), so a
  row is written where at least MIN_AGREE labels agree and no other gap labels more leaves. The user said yes
  to downloading every volume's labels (2026-12-29); a volume whose labels show no gap (vol 8) gets no row.
- al-Darimi: the pages hadith_shamela.PRINT_CHECK pinned, each read on the scan at leaf page - 1 (P2,
  2026-12-24; how 'anchors'), per volume.
first_page and last_page are the copy's first and last page of the volume.

Written once (hadith_text.write_once): a different file there stops the run, unless --replace (the user's yes).

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/hadith_shamela_scans.py [--replace]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_shamela as hs  # noqa: E402
import hadith_text as ht  # noqa: E402

SCANS = common.PROJECT_ROOT / "data" / "text" / "scans" / "hadith"
RAW = common.RAW_DIR / "hadith" / "scans"
FIELDS = ["vol", "first_page", "last_page", "item", "file", "gap", "evidence_first", "evidence_last", "pages_tested",
          "pages_agreeing", "how", "chosen_by", "chosen_on"]
GAP = -1
MIN_AGREE = 30   # leaves whose label is their page at the gap; and no other gap labels more leaves
CHOSEN = ("P2's scan check", "2026-12-24")


def copy_pages(coll: str, root: Path = ht.HADITH_DIR) -> dict[int, tuple[int, int]]:
    """vol -> (first, last) printed page of the copy's page lines."""
    out: dict[int, tuple[int, int]] = {}
    for p in sorted(hc.print_dir(coll, root).glob("vol-[0-9][0-9].md")):
        pages = [(int(m.group(1)), int(m.group(2))) for m in hs.PAGE.finditer(ht.read(p)) if m.group(2)]
        for v in {v for v, _ in pages}:
            mine = [x for w, x in pages if w == v]
            out[v] = (min(mine), max(mine))
    return out


def label_agrees(page: int, label: int) -> bool:
    """A leaf's label agrees with the printed page the gap gives it: the page itself, or, for a page of 100 or more,
    its last two digits or more (the machine reading drops a three-digit page's first digit: leaf 250 of a
    volume, printed page 251, is labelled 51)."""
    return label == page or (page >= 100 and label >= 10 and str(page).endswith(str(label)))


def ahmad_rows(root: Path = ht.HADITH_DIR, raw: Path = RAW) -> tuple[list[list], list[int]]:
    rows, missing = [], []
    for v, (first, last) in sorted(copy_pages("musnad-ahmad", root).items()):
        f = raw / "musnadahmed" / f"ahmd_{v:02d}_page_numbers.json"
        if not f.exists():
            missing.append(v)
            continue
        leaves = json.loads(f.read_text(encoding="utf-8"))["pages"]
        tested = [(x["leafNum"], int(x["pageNumber"])) for x in leaves
                  if re.fullmatch(r"\d+", x["pageNumber"] or "") and first + GAP <= x["leafNum"] <= last + GAP]
        agree = [leaf - GAP for leaf, p in tested if label_agrees(leaf - GAP, p)]
        offsets = Counter(p - leaf for leaf, p in tested)
        if len(agree) < MIN_AGREE or offsets.most_common(1)[0][0] != -GAP or len(leaves) <= last + GAP:
            missing.append(v)
            continue
        rows.append([v, first, last, "musnadahmed", f"ahmd_{v:02d}", GAP, min(agree), max(agree), len(tested),
                     len(agree), "page_data", *CHOSEN])
    return rows, missing


def darimi_rows(root: Path = ht.HADITH_DIR) -> list[list]:
    pinned = [tuple(map(int, page.split(":"))) for _, page, _, _ in hs.PRINT_CHECK["sunan-darimi"].values()]
    rows = []
    for v, (first, last) in sorted(copy_pages("sunan-darimi", root).items()):
        mine = sorted(p for w, p in pinned if w == v)
        if not mine:
            continue
        rows.append([v, first, last, "SunanDarimiDarani", "sdarmi", GAP, mine[0], mine[-1], len(mine), len(mine),
                     "anchors", *CHOSEN])
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--replace", action="store_true", help="replace a different file (only with the user's yes)")
    a = ap.parse_args()
    ahmad, missing = ahmad_rows()
    for coll, rows in (("musnad-ahmad", ahmad), ("sunan-darimi", darimi_rows())):
        path = SCANS / coll / "scans.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"{coll}: {len(rows)} volumes: scans.csv {ht.write_once(path, ht.csv_text(FIELDS, rows), a.replace)}")
    print(f"musnad-ahmad: volumes with no row (no labels on disk, or labels that show no gap): {missing}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
