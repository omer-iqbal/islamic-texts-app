"""r01 - Taqrib al-Tahdhib: Shamela's copy of 'Awwama's edition, cut into entries, written to data/text/.

The user's decisions (omer-Iqbal, 2026-12-23; code/docs/rijal-sources.md):
  - the first rijal book is Ibn Hajar's Taqrib al-Tahdhib;
  - the base text is Shamela 4's copy (book 3076 = Shamela 8609) as it is: Muhammad 'Awwama's
    edition, Dar al-Rashid, Aleppo, 1st ed. 1406 AH, typed by al-Durar al-Saniyya. It has no vowel
    marks and no footnotes; its pages are the print's, 75-765;
  - keys are book:edition:place, taqrib-al-tahdhib:dar-al-rashid-1406:<place>, the place being
    'Awwama's printed entry number;
  - the 1,724 readings of Abu al-Ashbal's edition (Dar al-'Asima, 1416) that the copy sets in
    square brackets stay in the text; the app shows them as a variant.

What a page holds (pages.jsonl): page_num (the print's page; part is empty: one volume), body (lines
separated by CR; the only tags are the copy's headings, <span data-type="title" id=toc-N>).
Pages are read in Shamela 4's page_id order.

Records, each cut at the start of a line:
    <n>             an entry: a line that starts with 'Awwama's number n and a hyphen ("622- ...",
                    once "[7117- ..." inside a bracket), up to the next record. A number printed a
                    second time: <n>-2 (the user, 2026-12-23). Also an entry the copy runs on in the
                    line before: a number and hyphen after a space inside a line, when that number
                    starts no line and follows the entry before it (once, 1070; 0.2)
    ref:<p>:<k>     an entry 'Awwama does not number, which the copy starts with "[]" (mostly a
                    cross-reference: "Ibn Abi Awfa: he is 'Abd Allah"); p is the place of the
                    last numbered entry before it (0 before the first), k counts from 1 after it
    head:<page>     a line that starts with one of the copy's heading tags and holds no entry;
                    head:<page>-2, -3 when a page has several
    intro           the text before the first record (the end of Ibn Hajar's preface)
A heading tag at the start of an entry's own line stays in that entry; entries.csv names it.

Added, and nothing else: <page n="P"/> where each page starts, and the record headings. Shamela's
line break (CR) is written as LF. The script proves, by reading its files back, that the records
with the page markers removed give the pages' text in order, character for character, and that
the source file is the one the download manifest pinned; it stops if not.

data/text/ is the text once written. Corrections are made in the app (code/docs/text-corrections.md):
corrections.csv beside the edition folder lists them. A record may differ from this import only
where that list names it, and there the stored text is kept. Any other difference stops the run,
unless --replace is given (only after the user's yes). A run that would write the same bytes
changes nothing.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r01_taqrib_import.py [--replace]

Writes (tracked by Git) in data/text/rijal/taqrib-al-tahdhib/
    dar-al-rashid-1406/vol-01.md       the records
    dar-al-rashid-1406/entries.csv     one row per record: seq, key, place, kind, number, pages, notes
    dar-al-rashid-1406/edition.json    the edition, the copy (pinned), what was added, what the copy lacks
    corrections.csv                    the user's corrections (empty at first; apply_edits.py adds rows)
and output/reports/r01_taqrib_import.md, .json (counts and places only, never text).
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
from common import PROJECT_ROOT, RAW_DIR, REPORTS_DIR, utf8_console  # noqa: E402
from dict_text import CORRECTIONS_FIELDS, csv_bytes, json_bytes, read_csv, write_files  # noqa: E402
from hc_import import read_records, write_records  # noqa: E402

VERSION = "0.2"
BOOK, EDITION = "taqrib-al-tahdhib", "dar-al-rashid-1406"
EDITION_ID = f"{BOOK}:{EDITION}"
COPY = "shamela4-3076"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "rijal"
OUT_DIR = TEXT_DIR / BOOK / EDITION
SOURCE = RAW_DIR / "rijal" / "shamela4" / "3076" / "pages.jsonl"
METADATA = RAW_DIR / "rijal" / "shamela4" / "3076" / "book_metadata.json"
MANIFEST = RAW_DIR / "rijal" / "manifest.json"
FILE = "vol-01.md"
OWN_FILES = re.compile(r"^(vol-\d\d\.md|entries\.csv|edition\.json)$")
ENTRY_FIELDS = ["seq", "key", "place", "kind", "number", "page", "last_page", "heads", "note", "file"]

DIGIT = "[0-9\u0660-\u0669]"
TITLE = re.compile(r"""<span data-type=['"]title['"][^>]*>.*?</span>""")
LEAD_TITLES = re.compile(r"""^\s*(?:<span data-type=['"]title['"][^>]*>.*?</span>\s*)+""")
ENTRY = re.compile(r"^(\[?)(" + DIGIT + r"{1,5})-")
INSIDE = re.compile(r"(?<=\S) +(\[?)(" + DIGIT + r"{1,5})-")
REF = re.compile(r"^\[\]")
PAGE_MARK = re.compile(r'<page n="[^"<>]*"/>')
TO_ASCII = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")


# ---------------------------------------------------------------- pages and cuts (tested)

def text_pages(pages: list[dict]) -> tuple[list[dict], int]:
    """The pages with text, in print order (Shamela 4's page_id), and how many were empty."""
    ps = sorted(pages, key=lambda p: p["page_id"])
    kept = [p for p in ps if (p.get("body") or "").strip()]
    return kept, len(ps) - len(kept)


def marker(p: dict) -> str:
    return f'<page n="{p["page_num"]}"/>'


def line_kind(line: str) -> tuple[str, str, bool, bool, bool]:
    """(kind, number, has heading tags, bracketed, no text after the number) for one line of a page:
    kind is 'entry' (number in ASCII digits), 'ref', 'head', or '' for a line that starts no record."""
    m = LEAD_TITLES.match(line)
    rest = line[m.end():] if m else line.lstrip()
    e = ENTRY.match(rest)
    if e:
        return "entry", e[2].translate(TO_ASCII), bool(m), bool(e[1]), not rest[e.end():].strip()
    if REF.match(rest):
        return "ref", "", bool(m), False, False
    if m:
        return "head", "", True, False, False
    return "", "", False, False, False


def line_numbers(pages: list[dict]) -> set[str]:
    """The entry numbers that start a line somewhere in the copy."""
    return {k[1] for p in pages for m in re.finditer(r"[^\r]+", p["body"]) if (k := line_kind(m[0]))[0] == "entry"}


def inside(line: str, last_number: int, at_line_start: set[str]) -> list[tuple[int, str, bool]]:
    """(offset, number, bracketed) of the entries the copy runs on inside this line: a number and
    hyphen after a space, which starts no line anywhere and is the number after last_number."""
    out = []
    for m in INSIDE.finditer(line):
        n = m[2].translate(TO_ASCII)
        if n not in at_line_start and int(n) == last_number + 1:
            out.append((m.start(1), n, bool(m[1])))
            last_number += 1
    return out


def has_text(text: str) -> bool:
    """Whether a record holds anything after its number (page markers and heading tags aside)."""
    t = PAGE_MARK.sub("", text)
    m = LEAD_TITLES.match(t)
    t = (t[m.end():] if m else t).lstrip()
    e = ENTRY.match(t)
    return bool((t[e.end():] if e else t).strip())


def cuts(pages: list[dict]) -> list[dict]:
    """One cut per record: page index, offset in the body (a line's start, or the number of an entry
    the copy runs on inside a line), kind, place, number and notes, in reading order."""
    out: list[dict] = []
    seen: Counter = Counter()
    heads: Counter = Counter()
    last_entry, refs_after, last_number = "0", 0, 0
    at_line_start = line_numbers(pages)

    def entry(i: int, offset: int, number: str, notes: list[str]) -> None:
        nonlocal last_entry, refs_after, last_number
        seen[number] += 1
        place = number if seen[number] == 1 else f"{number}-{seen[number]}"
        if seen[number] > 1:
            notes.insert(0, "number printed again")
        last_entry, refs_after, last_number = place, 0, int(number)
        out.append({"page": i, "offset": offset, "kind": "entry", "place": place, "number": number,
                    "heads": [], "notes": notes})

    def line_start(i: int, p: dict, offset: int, kind: str, number: str, titled: bool, bracketed: bool,
                   bare: bool) -> None:
        nonlocal last_entry, refs_after, last_number
        notes = []
        if kind == "entry":
            seen[number] += 1
            place = number if seen[number] == 1 else f"{number}-{seen[number]}"
            if seen[number] > 1:
                notes.append("number printed again")
            if bracketed:
                notes.append("in brackets")
            if bare:
                notes.append("number without text")
            last_entry, refs_after, last_number = place, 0, int(number)
        elif kind == "ref":
            refs_after += 1
            place = f"ref:{last_entry}:{refs_after}"
        else:
            heads[p["page_num"]] += 1
            n = heads[p["page_num"]]
            place = f"head:{p['page_num']}" + ("" if n == 1 else f"-{n}")
        head_places = []
        if titled and kind != "head":
            heads[p["page_num"]] += 1
            n = heads[p["page_num"]]
            head_places.append(f"head:{p['page_num']}" + ("" if n == 1 else f"-{n}"))
        out.append({"page": i, "offset": offset, "kind": kind, "place": place, "number": number,
                    "heads": head_places, "notes": notes})

    for i, p in enumerate(pages):
        for m in re.finditer(r"[^\r]+", p["body"]):
            kind, number, titled, bracketed, bare = line_kind(m[0])
            if kind:
                line_start(i, p, m.start(), kind, number, titled, bracketed, bare)
            for off, n, br in inside(m[0], last_number, at_line_start):
                entry(i, m.start() + off, n, ["inside a line"] + (["in brackets"] if br else []))
    return out


def segments(pages: list[dict], cs: list[dict]) -> list[dict]:
    """The records in reading order: each cut's text up to the next cut, the page markers in it.
    A cut at a page's first line takes the page's marker with it; text before the first cut is the
    record 'intro'."""
    full = [marker(p) + p["body"].replace("\r", "\n") for p in pages]
    if not cs or (cs[0]["page"], cs[0]["offset"]) != (0, 0):
        cs = [{"page": 0, "offset": 0, "kind": "intro", "place": "intro", "number": "", "heads": [], "notes": []}] + cs

    def pos(i: int, off: int) -> int:
        return 0 if off == 0 else len(marker(pages[i])) + off

    out = []
    for k, c in enumerate(cs):
        i, off = c["page"], c["offset"]
        j, off2 = (cs[k + 1]["page"], cs[k + 1]["offset"]) if k + 1 < len(cs) else (len(pages) - 1, None)
        end = None if off2 is None else pos(j, off2)
        text = full[i][pos(i, off):end] if i == j else full[i][pos(i, off):] + "".join(full[i + 1:j]) + full[j][:end]
        out.append({**c, "text": text})
    return out


def record_pages(records: list[dict], pages: list[dict]) -> list[tuple[str, str]]:
    """(first page, last page) of each record: the page it starts on, and the last page marker in it."""
    out, current = [], str(pages[0]["page_num"]) if pages else ""
    for r in records:
        marks = re.findall(r'<page n="([^"<>]*)"/>', r["text"])
        first = marks[0] if marks and r["text"].startswith("<page ") else current
        if marks:
            current = marks[-1]
        out.append((first, current))
    return out


def prove(pages: list[dict], content: str) -> list[str]:
    """Problems, if the file does not give back the pages: the records with the page markers removed
    equal the bodies (CR as LF), the markers are the pages in order, no place repeats, and reading and
    writing the file again gives the same text."""
    errors = []
    records = read_records(content)
    text = "".join(t for _, t in records)
    if PAGE_MARK.sub("", text) != "".join(p["body"].replace("\r", "\n") for p in pages):
        errors.append("the records without the page markers are not the pages' text")
    if PAGE_MARK.findall(text) != [marker(p) for p in pages]:
        errors.append("the page markers are not the pages in order")
    places = [pl for pl, _ in records]
    if len(set(places)) != len(places):
        errors.append("a place is used twice")
    if write_records(records) != content:
        errors.append("reading and writing the file again does not give the same text")
    return errors


def page_gaps(pages: list[dict]) -> list[int]:
    """Printed pages the copy skips between its first and last page."""
    nums = [p["page_num"] for p in pages]
    return [n for a, b in zip(nums, nums[1:]) for n in range(a + 1, b)]


def missing_numbers(records: list[dict]) -> list[int]:
    nums = {int(r["number"]) for r in records if r["kind"] == "entry"}
    return sorted(set(range(1, max(nums) + 1)) - nums) if nums else []


# ---------------------------------------------------------------- corrections (tested)

def corrections_path(out_dir: Path) -> Path:
    return out_dir.parent / "corrections.csv"


def with_corrections(out_dir: Path, records: list[tuple[str, str]], replace: bool, counts: Counter) -> list[tuple[str, str]]:
    """The import's records, with each record the corrections list names taken from data/text.
    Stops if the list is wrong, if it names a record data/text or the import lacks, or (without
    replace) if data/text differs from the import anywhere else."""
    path = corrections_path(out_dir)
    rows = read_csv(path) if path.exists() else []
    if path.exists() and path.read_text(encoding="utf-8").split("\n", 1)[0] != ",".join(CORRECTIONS_FIELDS):
        raise SystemExit(f"{path.as_posix()}: the columns are not {CORRECTIONS_FIELDS}")
    stored_file = out_dir / FILE
    mine = dict(read_records(stored_file.read_text(encoding="utf-8"))) if stored_file.exists() else {}
    theirs = dict(records)
    listed, errors = {}, []
    for i, r in enumerate(rows, 2):
        if r["edition_id"] != out_dir.name:
            continue
        at = r["at"]
        if r["kind"] != "corrected":
            errors.append(f"line {i}: kind {r['kind']!r}; an entry can only be corrected so far")
        elif at in listed:
            errors.append(f"line {i}: {at} listed twice")
        elif at not in mine:
            errors.append(f"line {i}: {at} is not in data/text")
        elif at not in theirs:
            errors.append(f"line {i}: {at} is not in the import")
        listed[at] = r
    if errors:
        raise SystemExit(f"{path.as_posix()}: " + "; ".join(errors[:10]))
    if mine:
        unlisted = [k for k, t in theirs.items() if k in mine and k not in listed and mine[k] != t]
        unlisted += [k for k in mine if k not in theirs] + [k for k in theirs if k not in mine]
        counts["corrections: records corrected by the user"] = sum(mine[k] != theirs[k] for k in listed)
        counts["corrections: records that differ from the import and are not listed"] = len(unlisted)
        if unlisted and not replace:
            raise SystemExit(f"{out_dir.as_posix()}: {len(unlisted)} records differ from the import and are not in "
                             f"{path.name} (first {', '.join(unlisted[:5])}): nothing written. Corrections are made in "
                             "the app; run with --replace only after the user's yes.")
    return [(k, mine[k] if k in listed else t) for k, t in records]


# ---------------------------------------------------------------- the run

def manifest_entry() -> dict:
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sh = man["shamela4"]
    files = {f["path"]: f for f in sh["copies"][COPY]["files"]}
    return {"revision": sh["revision"], "dataset": sh["dataset"], "files": files}


def check_pinned(pin: dict) -> dict[str, str]:
    """The SHA-256 of each source file, checked against the download manifest."""
    out = {}
    for path in (SOURCE, METADATA):
        rel = path.relative_to(RAW_DIR / "rijal").as_posix()
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if pin["files"].get(rel, {}).get("sha256") != got:
            raise SystemExit(f"{rel}: not the file the download manifest pinned")
        out[rel] = got
    return out


def build(pages_raw: list[dict], out_dir: Path, replace: bool, counts: Counter) -> tuple[dict[str, bytes], dict]:
    pages, empty = text_pages(pages_raw)
    records = segments(pages, cuts(pages))
    for r in records:
        if "number without text" in r["notes"] and has_text(r["text"]):
            r["notes"].remove("number without text")       # the text follows on the next page
    import_records = [(r["place"], r["text"]) for r in records]
    final = with_corrections(out_dir, import_records, replace, counts)
    for r, (_, text) in zip(records, final):
        r["text"] = text
    content = write_records(final)
    errors = prove(pages, content) if final == import_records else []
    if errors:
        raise SystemExit("proof failed: " + "; ".join(errors))
    rows = []
    for seq, (r, (first, last)) in enumerate(zip(records, record_pages(records, pages)), 1):
        rows.append({"seq": seq, "key": f"{EDITION_ID}:{r['place']}", "place": r["place"], "kind": r["kind"],
                     "number": r["number"], "page": first, "last_page": last, "heads": ";".join(r["heads"]),
                     "note": "; ".join(r["notes"]), "file": FILE})
    kinds = Counter(r["kind"] for r in records)
    entries = [r for r in records if r["kind"] == "entry"]
    text = "".join(r["text"] for r in records)
    facts = {
        "pages": len(pages), "empty_pages": empty, "first_page": pages[0]["page_num"], "last_page": pages[-1]["page_num"],
        "pages_the_copy_skips": page_gaps(pages),
        "records": dict(sorted(kinds.items())),
        "entries_numbered": len(entries),
        "highest_number": max(int(r["number"]) for r in entries),
        "numbers_printed_again": sorted(r["place"] for r in entries if "number printed again" in r["notes"]),
        "numbers_missing": missing_numbers(records),
        "numbers_without_text": [r["place"] for r in entries if "number without text" in r["notes"]],
        "entries_in_brackets": [r["place"] for r in entries if "in brackets" in r["notes"]],
        "entries_inside_a_line": [r["place"] for r in entries if "inside a line" in r["notes"]],
        "headings": sum(1 for _ in TITLE.finditer(text)),
        "headings_inside_an_entry": sum(len(r["heads"]) for r in records),
        "brackets_empty": text.count("[]"),
        "brackets_with_text": len(re.findall(r"\[[^\[\]]+\]", text)),
        "page_markers": len(PAGE_MARK.findall(text)),
        "line_breaks_cr_as_lf": sum(p["body"].count("\r") for p in pages),
        "vowel_marks": sum(1 for ch in text if 0x64B <= ord(ch) <= 0x652),
    }
    return {FILE: content.encode("utf-8"), "entries.csv": csv_bytes(ENTRY_FIELDS, rows)}, facts


def edition_doc(facts: dict, shas: dict[str, str], pin: dict, card: str) -> dict:
    return {
        "edition": {
            "id": EDITION_ID, "book": BOOK, "edition": EDITION,
            "title": "Taqrib al-Tahdhib", "author": "Ibn Hajar al-'Asqalani (d. 852 AH)",
            "editor": "Muhammad 'Awwama", "publisher": "Dar al-Rashid, Aleppo (Syria)", "printing": "1st, 1406 AH / 1986",
            "pages": "765 in one volume", "cite_as": "Ibn Hajar, Taqrib al-Tahdhib, ed. Muhammad 'Awwama (Aleppo: Dar "
                                                     "al-Rashid, 1406 AH), p. <page>, no. <number>",
            "decided_by": "omer-Iqbal", "decided_on": "2026-12-23",
        },
        "copy": {
            "id": COPY, "source": "Shamela 4 export on Hugging Face", "dataset": pin["dataset"], "revision": pin["revision"],
            "book_id": 3076, "shamela_id": 8609, "files": shas, "print_card": card,
            "typed_by": "al-Durar al-Saniyya (dorar.net), as the print card says",
            "vowels": "none", "footnotes": "none",
            "brackets": "[text]: a reading of Abu al-Ashbal al-Bakistani's edition (Dar al-'Asima, 1st ed. 1416 AH), as "
                        "the print card says; [] at a line's start: an entry 'Awwama does not number",
        },
        "text": {
            "added": ['<page n="P"/> where each printed page starts', "the record headings ## <place>",
                      "Shamela's line break (CR) written as LF"],
            "records": "entries <n> (a number printed again: <n>-2), ref:<p>:<k>, head:<page>, intro",
        },
        "facts": facts,
        "other_copies": {
            "openiti-JK000121": "OpenITI's primary version (reviewed, cleaned 2023), a typing of the same print: the "
                                "same page for 8,818 of the 8,819 entries both have, the same skipped pages and numbers "
                                "printed twice; it has pp. 73-74 and the start of p. 75, which this copy lacks",
            "openiti-Shamela0008609": "OpenITI's copy of this Shamela book, no vowels",
            "openiti-ShamAY0034607": "another Shamela export", "openiti-Shia003326Vols": "the Shia typing; its numbers differ",
        },
    }


def write_report(facts: dict, status: str, counts: Counter, path: Path) -> None:
    L = [f"# r01 Taqrib al-Tahdhib import (v{VERSION})", "",
         f"Edition `{EDITION_ID}`, copy `{COPY}`. Folder: `{OUT_DIR.relative_to(PROJECT_ROOT).as_posix()}` ({status}).", "",
         "Counts and places only; no text.", ""]
    for k, v in facts.items():
        L.append(f"- {k.replace('_', ' ')}: {v}")
    for k, v in sorted(counts.items()):
        L.append(f"- {k}: {v}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps({"version": VERSION, "status": status, "facts": facts,
                                                     "counts": dict(counts)}, indent=1) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="store_true", help="overwrite a different text (only after the user's yes)")
    args = ap.parse_args(argv)
    pin = manifest_entry()
    shas = check_pinned(pin)
    pages_raw = [json.loads(line) for line in SOURCE.read_text(encoding="utf-8").splitlines() if line.strip()]
    card = json.loads(METADATA.read_text(encoding="utf-8"))["betaka_text"]
    counts: Counter = Counter()
    files, facts = build(pages_raw, OUT_DIR, args.replace, counts)
    files["edition.json"] = json_bytes(edition_doc(facts, shas, pin, card))
    status = write_files(OUT_DIR, files, args.replace, OWN_FILES)
    cpath = corrections_path(OUT_DIR)
    if not cpath.exists():
        cpath.write_bytes(csv_bytes(CORRECTIONS_FIELDS, []))
    report = REPORTS_DIR / "r01_taqrib_import.md"
    write_report(facts, status, counts, report)
    print(f"{EDITION_ID}: {facts['records']} records, {facts['entries_numbered']} numbered entries; folder {status}")
    print(f"report: {report.relative_to(PROJECT_ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
