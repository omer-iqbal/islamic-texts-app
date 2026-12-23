"""r08 - al-Kashif: vol. 2's title pages from Shamela's copy of the same print; the copies' page numbers.

The user's decision (omer-Iqbal, 2026-12-23; code/docs/rijal-sources.md, "Round 2"), a commit of its
own: "Add them, moving the marker". Vol. 2's title pages (pp. 1, 3, 4), which JK000111 (the base,
r05) lacks, are added from Shamela 4's copy (book 1616) as one record front:2:1 at the start of
vol-02.md, each page as r06 writes one (<page n="2:P"/> at its start, then its text with CR as LF).
The marker that opens vol. 2's text (<page n="2:5"/>) moves from the end of vol. 1's last record, where
JK ends vol. 1, to the end of the new record, after the title pages; the line break after it stays
where it was. Nothing else changes.

The proof: every record's text without page markers is as before and the new record's is the title
pages' text; the markers are as before with 2:1, 2:3, 2:4 before 2:5; each record's pages
(entries.csv: the pages of its first and last letters, as r05 and r06 count them) are counted again
and must be as before. pages.csv says Shamela for pp. 2:1-2:4 and JK for 2:5; edition.json ("added")
says what came from where. A second run checks and changes nothing.

--compare writes nothing to data/text: it places each of Shamela's text pages in JK's text (by its
first letters) and lists where the two copies number a page differently (the user decided before
this was known that JK lacked 9 page turns; it does not: see code/docs/rijal-sources.md).

--renumber (v0.2), the user's decision "Renumber, add the 9 empty pages" (omer-Iqbal, 2026-12-23),
a commit of its own: at the 8 places where JK and Shamela number a page differently, a scan of the
print (archive.org Alkashif_fi_Marifat_Thahabi; PRINT_EVIDENCE) gives Shamela's numbers, and the print
has 9 pages that hold only notes, which no copy types. Each of JK's 8 markers there is replaced, where
JK put it, by the markers of the notes-only page(s) and then the print's page (PRINT_PAGES): the marker
JK names 1:223, for one, becomes <page n="1:223"/><page n="1:224"/>. No word changes. The proof: every
record's text without markers is as before; the markers are as before with each of the 8 replaced by
its group; a record's pages change only from JK's number to the print's. pages.csv gives no copy for
the notes-only pages; edition.json ("print_pages") says what changed and why.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r08_kashif_pages.py [--check | --compare | --renumber [--check]]
Writes vol-01.md, vol-02.md, entries.csv, pages.csv, edition.json in the edition folder;
output/reports/r08_kashif_pages.md, .json (counts and places only, never text).
"""

from __future__ import annotations

import argparse
import bisect
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r05_kashif_import as r05  # noqa: E402
import r06_kashif_study as r06  # noqa: E402
from common import REPORTS_DIR, utf8_console  # noqa: E402
from dict_text import csv_bytes, json_bytes, read_csv  # noqa: E402
from hc_import import read_records, write_records  # noqa: E402

VERSION = "0.2"
SCRIPT = "r08_kashif_pages.py"
COPY = r06.COPY
BASE_COPY = r06.BASE_COPY
MARK = r05.OUR_MARK
LETTER = r05.LETTER
TITLE_PAGES = (1, 3, 4)
OPENER = '<page n="2:5"/>'
PLACE = "front:2:1"
NOTE = f"from {COPY}: vol. 2's title pages"
WHAT = "vol. 2's title pages"
TEXT_STARTS = {1: 187, 2: 5}      # the first page of al-Dhahabi's text in each volume
PROBE = 14
# JK's marker -> the print's pages at that place: the notes-only page(s), then the page whose text follows
PRINT_PAGES = {"1:223": ("1:223", "1:224"), "1:323": ("1:323", "1:324"), "1:354": ("1:354", "1:355"),
               "1:524": ("1:524", "1:525"), "2:179": ("2:179", "2:180"), "2:217": ("2:217", "2:218", "2:219"),
               "2:220": ("2:220", "2:221"), "2:292": ("2:292", "2:293")}
SCAN = {"item": "Alkashif_fi_Marifat_Thahabi", "files": ["kashif1", "kashif2"], "site": "archive.org"}
PRINT_EVIDENCE = (
    "Scan leaf = printed page - 1 for 643 of the 649 pages of vol. 1 and 497 of the 505 of vol. 2 that matched "
    "one leaf clearly by their OCR words (scan_align's rare-word score). At each of the 8 places the text JK "
    "numbers N is on the leaf of the print's page, and the leaf before it holds notes only (4-10% of its OCR words "
    "in our text). Seen on the scan: pp. 1:223 (notes only), 1:224 (entries 198-200), 2:217 (notes only), 2:219 "
    "(entries 5150-5152). archive.org's OCR read the printed numbers 180 and 221 on the leaves holding JK's 2:179 "
    "and 2:220. JK's own text notes '@ 324' and '@ 293' after its markers 1:323 and 2:292, its only two such notes.")
WHAT_PAGES = "the print's page numbers at 8 places"
FOLD = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
                      "\u0649": "\u064A", "\u0629": "\u0647", "\u0624": "\u0648", "\u0626": "\u064A"})


# ---------------------------------------------------------------- the title pages (tested)

def title_text(pages: list[dict]) -> str:
    return "".join(r06.marker(p) + r06.page_text(p) for p in pages) + OPENER


def with_title(files: dict[str, list[tuple[str, str]]], pages: list[dict]) -> dict[str, list[tuple[str, str]]]:
    """The folder's records with the title pages added and the marker that opens vol. 2 moved."""
    if [(int(p["part"]), p["page_num"]) for p in pages] != [(2, n) for n in TITLE_PAGES]:
        raise ValueError(f"the title pages are not vol. 2 pp. {TITLE_PAGES}")
    v1, v2 = list(files["vol-01.md"]), list(files["vol-02.md"])
    place, text = v1[-1]
    if not text.endswith(OPENER + "\n") or text.count(OPENER) != 1:
        raise ValueError("vol. 1's last record does not end with the marker that opens vol. 2")
    v1[-1] = (place, text[:-len(OPENER) - 1] + "\n")
    return files | {"vol-01.md": v1, "vol-02.md": [(PLACE, title_text(pages))] + v2}


def record_pages(recs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """(page, last_page) of each record in reading order: the pages of its first and last letters (a
    marker naming a page before the record's first page is left out, as r05 does)."""
    out, page = [], ""
    for _, text in recs:
        first = LETTER.search(text)
        before = MARK.findall(text[:first.start()] if first else text)
        start = before[-1] if before else page
        last = start
        for m in MARK.finditer(text):
            if LETTER.search(text, m.end()) and start and r05.order(m[1]) >= r05.order(start):
                last = m[1]
        out.append((start, last))
        for m in MARK.finditer(text):
            page = m[1]
    return out


def in_order(files: dict[str, list[tuple[str, str]]]) -> list[tuple[str, str]]:
    return [rec for name in sorted(files) for rec in files[name]]


def prove(old: dict, new: dict, pages: list[dict]) -> list[str]:
    errors = []
    a, b = in_order(old), in_order(new)
    plain = [MARK.sub("", t) for _, t in a]
    k = len(old["vol-01.md"])
    want = plain[:k] + [MARK.sub("", title_text(pages))] + plain[k:]
    if [MARK.sub("", t) for _, t in b] != want:
        errors.append("the text without markers is not the old text with the title pages before vol. 2")
    marks = [pg for _, t in a for pg in MARK.findall(t)]
    i = marks.index("2:5")
    if [pg for _, t in b for pg in MARK.findall(t)] != marks[:i] + [f"2:{n}" for n in TITLE_PAGES] + marks[i:]:
        errors.append("the markers are not the old ones with the title pages' before 2:5")
    old_pages = dict(zip([p for p, _ in a], record_pages(a)))
    moved = [p for p, pg in zip([p for p, _ in b], record_pages(b)) if p in old_pages and old_pages[p] != pg]
    if moved:
        errors.append(f"{len(moved)} records' pages changed, e.g. {moved[:3]}")
    return errors


def renumbered(files: dict[str, list[tuple[str, str]]], groups: dict[str, tuple[str, ...]] = PRINT_PAGES
               ) -> dict[str, list[tuple[str, str]]]:
    """Each marker named in groups replaced, where it is, by the markers of its group's pages."""
    found = Counter(pg for recs in files.values() for _, t in recs for pg in MARK.findall(t))
    wrong = [old for old in groups if found[old] != 1]
    if wrong:
        raise ValueError(f"markers not found exactly once: {wrong}")
    def one(t: str) -> str:
        return MARK.sub(lambda m: "".join(f'<page n="{p}"/>' for p in groups.get(m[1], (m[1],))), t)
    return {name: [(place, one(t)) for place, t in recs] for name, recs in files.items()}


def prove_renumber(old: dict, new: dict, groups: dict[str, tuple[str, ...]] = PRINT_PAGES) -> list[str]:
    errors = []
    a, b = in_order(old), in_order(new)
    if [p for p, _ in a] != [p for p, _ in b] or [MARK.sub("", t) for _, t in a] != [MARK.sub("", t) for _, t in b]:
        errors.append("the records or their text without markers changed")
    want = [q for _, t in a for pg in MARK.findall(t) for q in groups.get(pg, (pg,))]
    if [pg for _, t in b for pg in MARK.findall(t)] != want:
        errors.append("the markers are not the old ones with each renumbered one replaced by its group")
    to = {old: g[-1] for old, g in groups.items()}
    for (place, _), x, y in zip(a, record_pages(a), record_pages(b)):
        if any(to.get(o, o) != n for o, n in zip(x, y)):
            errors.append(f"{place}: pages {x} -> {y}, not JK's number to the print's")
    return errors


def page_rows(files: dict, kinds: dict[str, str], notes_only: set[str] = frozenset()) -> list[dict]:
    """r06's pages list, with JK as the copy of 2:5 (its marker sits in the title pages' record) and no
    copy for a page that holds only notes."""
    rows = r06.page_rows(files, kinds)
    for r in rows:
        if r["page"] == "2:5":
            r["copy"] = BASE_COPY
        if r["page"] in notes_only:
            r["copy"] = ""
    return rows


def notes_only_pages(edition: dict) -> set[str]:
    return set(edition.get("print_pages", {}).get("notes_only", []))


# ---------------------------------------------------------------- the copies' page numbers (tested)

def letters_of(text: str) -> tuple[str, list[int]]:
    """The letters of text for matching another typing (hamza seats, alif maqsura and ta marbuta
    folded, a hamza on the line left out), and the index of each in text."""
    places = [m.start() for m in LETTER.finditer(text) if m[0] != "\u0621"]
    return "".join(text[i] for i in places).translate(FOLD), places


def compare(joined: str, pages: list[dict], starts: dict[int, int] = TEXT_STARTS) -> dict:
    """Place each Shamela text page in our text by its first letters (searched in its volume), and
    compare its number with the nearest marker's (of markers in one place, the last: the others are
    pages with no text)."""
    stretch, places = letters_of(joined)
    jk = [(bisect.bisect_left(places, m.start()), m[1]) for m in MARK.finditer(joined)]
    jk = [(at, pg) for at, pg in jk if int(pg.split(":")[1]) >= starts.get(int(pg.split(":")[0]), 1)]
    jk = list({at: (at, pg) for at, pg in jk}.values())     # markers in one place: the last (a page with text)
    bounds = {}
    for at, pg in jk:
        v = int(pg.split(":")[0])
        lo, hi = bounds.get(v, (at, at))
        bounds[v] = (min(lo, at), max(hi, at))
    agree, offsets, differ, no_text = 0, Counter(), [], []
    for p in pages:
        v, n = int(p["part"]), p["page_num"]
        if n < starts.get(v, 1) or v not in bounds:
            continue
        tag = f"{v}:{n}"
        page_letters = letters_of(r06.page_text(p))[0]
        lo = bounds[v][0]
        hi = bounds.get(v + 1, (len(stretch), 0))[0]
        found = None
        for skip in range(0, 160, 4):
            want = page_letters[skip:skip + PROBE]
            if len(want) < PROBE:
                break
            hits = [m.start() for m in re.finditer(re.escape(want), stretch[lo:hi])]
            if len(hits) == 1 and hits[0] >= skip:
                found = lo + hits[0] - skip
                break
        if found is None:
            no_text.append({"page": tag, "letters": len(page_letters)})
            continue
        at, pg = min(jk, key=lambda c: abs(c[0] - found))
        if pg == tag:
            agree += 1
            offsets[min(abs(at - found) // 50 * 50, 300)] += 1
        else:
            differ.append({"page": tag, "jk_page": pg, "jk_marker_offset": at - found})
    have = {f"{int(p['part'])}:{p['page_num']}" for p in pages}
    return {"agree": agree, "offsets_by_50_letters": dict(sorted(offsets.items())), "differ": differ,
            "shamela_pages_without_text": no_text, "jk_pages_not_in_shamela": [pg for _, pg in jk if pg not in have]}


# ---------------------------------------------------------------- the run

def read_folder(folder: Path) -> dict[str, list[tuple[str, str]]]:
    return {f.name: read_records(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("vol-*.md"))}


def run(check_only: bool, folder: Path = r05.OUT_DIR, pages: list[dict] | None = None, pin: dict | None = None) -> dict:
    if pages is None:
        pages, pin = r06.pinned_pages()
    pages = sorted(pages, key=lambda p: p["page_id"])
    title = [p for p in pages if int(p["part"]) == 2 and p["page_num"] < TEXT_STARTS[2]]
    files = read_folder(folder)
    rows = read_csv(folder / "entries.csv")
    edition = json.loads((folder / "edition.json").read_text(encoding="utf-8"))
    base = {"script": SCRIPT, "version": VERSION, "errors": []}
    if any(a.get("what") == WHAT for a in edition.get("added", [])):
        ok = files["vol-02.md"][0] == (PLACE, title_text(title))
        return base | {"written": "unchanged: added already" if ok else "not written: the folder differs",
                       "errors": [] if ok else [f"{WHAT} recorded as added, but vol-02.md does not open with them"]}
    try:
        new = with_title(files, title)
    except ValueError as e:
        return base | {"written": "not written: errors", "errors": [str(e)]}
    errors = prove(files, new, title)
    recs = in_order(new)
    old_rows = {r["place"]: r for r in rows}
    new_rows = []
    for seq, ((place, _), (page, last)) in enumerate(zip(recs, record_pages(recs)), 1):
        name = next(f for f in new if any(p == place for p, _ in new[f]))
        r = old_rows.get(place) or {"key": f"{r05.EDITION_ID}:{place}", "place": place, "kind": r06.KIND,
                                    "number": "", "heads": "", "note": NOTE}
        new_rows.append({**r, "seq": seq, "page": page, "last_page": last, "file": name})
    pages_csv = page_rows(new, {r["place"]: r["kind"] for r in new_rows}, notes_only_pages(edition))
    letters = len(LETTER.findall(title_text(title)))
    info = {"what": WHAT, "copy": COPY, "pages": [f"2:{n}" for n in TITLE_PAGES], "records": 1, "letters": letters,
            "file": pin, "decided_by": "omer-Iqbal", "decided_on": "2026-12-23", "script": f"{SCRIPT} {VERSION}",
            "note": NOTE, "how": f"Shamela's pages as they are, as record {PLACE} before vol. 2's first record: "
            "<page n=\"2:P\"/> where each page starts, then its text with CR as LF; the marker that opens vol. 2 "
            "(<page n=\"2:5\"/>) moved from the end of vol. 1's last record to the end of this record"}
    edition["added"].append(info)
    edition["text"]["changed"].append(f"{WHAT} (pp. 2:1, 2:3, 2:4) added from {COPY}, and the marker that opens "
                                      f"vol. 2 moved after them ({SCRIPT}; edition.json 'added'; pages.csv)")
    edition["text"]["records"] += f"; {PLACE} (vol. 2's title pages, from Shamela)"
    contents = {name: write_records(r).encode("utf-8") for name, r in new.items()}
    contents |= {"entries.csv": csv_bytes(r05.ENTRY_FIELDS, new_rows), "edition.json": json_bytes(edition),
                 "pages.csv": csv_bytes(r06.PAGE_FIELDS, pages_csv)}
    written = "not written: errors" if errors else "checked, not written" if check_only else "written"
    if not errors and not check_only:
        for name, b in contents.items():
            (folder / name).write_bytes(b)
    return base | {"written": written, "errors": errors, "added": info, "entry_rows": len(new_rows),
                   "pages_csv_by_copy": dict(Counter(r["copy"] for r in pages_csv))}


def run_renumber(check_only: bool, folder: Path = r05.OUT_DIR, groups: dict[str, tuple[str, ...]] = PRINT_PAGES) -> dict:
    files = read_folder(folder)
    rows = read_csv(folder / "entries.csv")
    edition = json.loads((folder / "edition.json").read_text(encoding="utf-8"))
    base = {"script": SCRIPT, "version": VERSION, "errors": []}
    notes = sorted({p for g in groups.values() for p in g[:-1]}, key=r05.order)
    if edition.get("print_pages"):
        have = Counter(pg for recs in files.values() for _, t in recs for pg in MARK.findall(t))
        ok = all(have[p] == 1 for g in groups.values() for p in g)
        return base | {"written": "unchanged: renumbered already" if ok else "not written: the folder differs",
                       "errors": [] if ok else ["recorded as renumbered, but the markers are not the print's"]}
    try:
        new = renumbered(files, groups)
    except ValueError as e:
        return base | {"written": "not written: errors", "errors": [str(e)]}
    errors = prove_renumber(files, new, groups)
    recs = in_order(new)
    by_place = dict(zip([p for p, _ in recs], record_pages(recs)))
    new_rows, changed = [], []
    for r in rows:
        page, last = by_place[r["place"]]
        if (r["page"], r["last_page"]) != (page, last):
            changed.append({"place": r["place"], "from": [r["page"], r["last_page"]], "to": [page, last]})
        new_rows.append({**r, "page": page, "last_page": last})
    edition["print_pages"] = {"what": WHAT_PAGES, "scan": SCAN, "markers": {k: list(v) for k, v in groups.items()},
                              "notes_only": notes, "evidence": PRINT_EVIDENCE, "records_with_other_pages": len(changed),
                              "decided_by": "omer-Iqbal", "decided_on": "2026-12-23", "script": f"{SCRIPT} {VERSION}"}
    edition["text"]["changed"].append(f"{WHAT_PAGES}: JK's markers given the print's numbers, and the print's "
                                      f"{len(notes)} notes-only pages added as empty pages ({SCRIPT} --renumber; "
                                      "edition.json 'print_pages')")
    pages_csv = page_rows(new, {r["place"]: r["kind"] for r in new_rows}, set(notes))
    contents = {name: write_records(r).encode("utf-8") for name, r in new.items()}
    contents |= {"entries.csv": csv_bytes(r05.ENTRY_FIELDS, new_rows), "edition.json": json_bytes(edition),
                 "pages.csv": csv_bytes(r06.PAGE_FIELDS, pages_csv)}
    written = "not written: errors" if errors else "checked, not written" if check_only else "written"
    if not errors and not check_only:
        for name, b in contents.items():
            (folder / name).write_bytes(b)
    return base | {"written": written, "errors": errors, "renumbered": {k: list(v) for k, v in groups.items()},
                   "notes_only": notes, "records_with_other_pages": changed,
                   "pages_csv_by_copy": dict(Counter(r["copy"] for r in pages_csv))}


def write_report(r: dict, path: Path) -> None:
    L = [f"# r08 al-Kashif: {WHAT} from Shamela; the copies' page numbers (v{VERSION})", "",
         f"data/text: {r.get('written', 'not touched (--compare)')}. Counts and places only; no text.", ""]
    if "added" in r:
        a = r["added"]
        L += [f"- added {a['pages']} as {PLACE}: {a['letters']} letters, from {a['copy']}",
              f"- entry rows: {r['entry_rows']}; pages.csv by copy: {r['pages_csv_by_copy']}"]
    if "compare" in r:
        c = r["compare"]
        L += ["", "## The copies' page numbers", "",
              f"- Shamela text pages placed at JK's marker of the same number: {c['agree']} "
              f"(JK's marker this many letters away: {c['offsets_by_50_letters']})",
              f"- Shamela pages with too few letters to place: {c['shamela_pages_without_text']}",
              f"- our pages with text that Shamela has no page for: {c['jk_pages_not_in_shamela']}"]
        L += [f"- {d['page']}: Shamela's page begins where JK's {d['jk_page']} does "
              f"({d['jk_marker_offset']:+d} letters)" for d in c["differ"]]
    if "renumbered" in r:
        L += [f"- JK's {old} -> {', '.join(g)}" for old, g in r["renumbered"].items()]
        L += [f"- notes-only pages added: {r['notes_only']}; pages.csv by copy: {r['pages_csv_by_copy']}",
              f"- records whose pages changed: {len(r['records_with_other_pages'])}"]
        L += [f"  - {c['place']}: {'-'.join(c['from'])} -> {'-'.join(c['to'])}" for c in r["records_with_other_pages"]]
    L += [f"- error: {e}" for e in r["errors"]]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(r, indent=1, ensure_ascii=True) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="everything but the writing")
    g.add_argument("--compare", action="store_true", help="only compare the copies' page numbers")
    ap.add_argument("--renumber", action="store_true", help="give JK's markers at the 8 places the print's numbers")
    args = ap.parse_args(argv)
    if args.renumber:
        r = run_renumber(args.check)
        if "renumbered" in r:
            write_report(r, REPORTS_DIR / "r08_kashif_pages_renumber.md")
        print(f"kashif page numbers: {len(r.get('records_with_other_pages', []))} records' pages changed; "
              f"data/text {r['written']}; errors {len(r['errors'])}")
        for e in r["errors"][:10]:
            print("  error:", e)
        return 1 if r["errors"] else 0
    if args.compare:
        pages, _ = r06.pinned_pages()
        files = read_folder(r05.OUT_DIR)
        joined = "".join(t for _, t in in_order(files))
        r = {"script": SCRIPT, "version": VERSION, "errors": [], "compare": compare(joined, pages)}
        write_report(r, REPORTS_DIR / "r08_kashif_pages_compare.md")
        c = r["compare"]
        print(f"kashif pages: {c['agree']} agree; {len(c['differ'])} numbered differently; "
              f"{len(c['shamela_pages_without_text'])} Shamela pages without text; "
              f"our text pages not in Shamela {c['jk_pages_not_in_shamela']}")
        return 0
    r = run(args.check)
    if "added" in r:
        write_report(r, REPORTS_DIR / "r08_kashif_pages.md")
    print(f"kashif {WHAT}: data/text {r['written']}; errors {len(r['errors'])}")
    for e in r["errors"][:10]:
        print("  error:", e)
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
