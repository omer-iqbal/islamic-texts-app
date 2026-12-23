"""r05 - al-Kashif: JK's typing of al-Dhahabi's text (Dar al-Qibla print), cut into entries, written to data/text/.

The user's decisions (omer-Iqbal, 2026-12-23; code/docs/rijal-sources.md, "Round 2"):
  - the second rijal book is al-Dhahabi's al-Kashif fi Ma'rifat man lahu Riwaya fi al-Kutub al-Sitta,
    with Sibt Ibn al-'Ajami's Hashiya, ed. Muhammad 'Awwama and Ahmad Muhammad Nimr al-Khatib,
    Jeddah: Dar al-Qibla and Mu'assasat 'Ulum al-Qur'an, 1st ed. 1413 AH / 1992, 2 vols;
  - the base of al-Dhahabi's text is OpenITI's JK000111 as it is (vol. 1 p. 187 to vol. 2 p. 531);
    the editors' study (vol. 1 pp. 1-186), which JK lacks, comes from Shamela 4's copy in a commit of
    its own (r06);
  - keys are al-kashif-al-sitta:dar-al-qibla-1413:<place>: the place of an entry is the print's
    number; an entry the print leaves unnumbered is ref:<place of the numbered entry before it>:<k>;
    a number printed a second time is <n>-2; pages are vol:page.

What JK's text holds (after the OpenITI header): lines starting "# " (a paragraph) or "~~" (the
paragraph's line, wrapped); "# <n> " opens entry n (the number in ASCII digits, no hyphen); "# | <k>
( ... )" is a heading (the letters); OpenITI's page markers PageV<vv>P<ppp> follow the text of the
page they end; milestones msN; the typist's bars " | ".

Records, each cut at the start of a line:
    intro           the text before the first heading or entry: al-Dhahabi's preface (p. 187)
    head:<v>:<p>    a heading line "# | <k> ( ... )", up to the next record; -2, -3 when a page has more
    <n>             an entry: a line "# <n> ...", up to the next record; a number again: <n>-2
    ref:<p>:<k>     after the first entry, a line "# ..." with letters and no number: an entry the
                    print leaves unnumbered (mostly a cross-reference)

Changed, and nothing else: each of JK's page markers is written as ours, <page n="v:q"/>, naming
the page that begins there (JK's next marker), in the same place; <page n="1:187"/> is added at the
start, where JK's first page begins, and JK's last marker (the end of the book) is left out. The
proof: the records' text, our markers removed, is JK's text with its markers removed, character for
character; our markers name JK's pages in JK's order; the source is the file the manifest pinned.

data/text/ is the text once written. Corrections are made in the app (code/docs/text-corrections.md):
corrections.csv beside the edition folder lists them. A record may differ from this import only where
that list names it. Any other difference stops the run, unless --replace (only after the user's yes).
A run that would write the same bytes changes nothing. Once r06 has added the study, rerunning this
script stops: the folder holds more than JK's text.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r05_kashif_import.py [--replace]

Writes (tracked by Git) in data/text/rijal/al-kashif-al-sitta/
    dar-al-qibla-1413/vol-01.md, vol-02.md   the records of each volume
    dar-al-qibla-1413/entries.csv            seq, key, place, kind, number, page, last_page, heads, note, file
    dar-al-qibla-1413/edition.json           the edition, the copy (pinned), what was changed, what it lacks
    corrections.csv                          the user's corrections (empty at first)
and output/reports/r05_kashif_import.md, .json (counts and places only, never text).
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

VERSION = "0.1"
BOOK, EDITION = "al-kashif-al-sitta", "dar-al-qibla-1413"
EDITION_ID = f"{BOOK}:{EDITION}"
COPY = "openiti-JK000111"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "rijal"
OUT_DIR = TEXT_DIR / BOOK / EDITION
MANIFEST = RAW_DIR / "rijal" / "manifest.json"
OWN_FILES = re.compile(r"^(vol-\d\d\.md|entries\.csv|edition\.json)$")
ENTRY_FIELDS = ["seq", "key", "place", "kind", "number", "page", "last_page", "heads", "note", "file"]
HEADER_END = "#META#Header#End#"

JK_MARK = re.compile(r"PageV(\d+)P(\d+)")
OUR_MARK = re.compile(r'<page n="([^"<>]*)"/>')
ENTRY = re.compile(r"^# (\d{1,5}) ")
HEAD = re.compile(r"^# \| \d+ \(")
PARAGRAPH = re.compile(r"^# (?!\|)")
LETTER = re.compile("[\u0621-\u064A\u0671]")


# ---------------------------------------------------------------- the text and its pages (tested)

def jk_text(raw: str) -> str:
    """The text of an OpenITI file: what follows its header, the blank lines after it left out."""
    i = raw.find(HEADER_END)
    if i < 0:
        raise SystemExit("the OpenITI file has no header end")
    return raw[i + len(HEADER_END):].lstrip("\n")


def jk_pages(text: str) -> list[str]:
    """JK's page markers in order, as v:p (no leading zeros)."""
    return [f"{int(m[1])}:{int(m[2])}" for m in JK_MARK.finditer(text)]


def with_our_markers(text: str) -> str:
    """JK's text with each page marker written as ours, naming the page that begins there; the first
    page's marker added at the start; the last marker (the end of the book) left out."""
    pages = jk_pages(text)
    if not pages:
        raise SystemExit("JK's text has no page markers")
    k = iter(pages[1:] + [None])

    def mine(_m: re.Match) -> str:
        nxt = next(k)
        return "" if nxt is None else f'<page n="{nxt}"/>'

    return f'<page n="{pages[0]}"/>' + JK_MARK.sub(mine, text)


def cuts(text: str) -> list[dict]:
    """One cut per record that starts at a line of the text (our markers in it): offset, kind, place,
    number, notes, and the page of the line's first letter, in reading order."""
    out: list[dict] = []
    seen: Counter = Counter()
    heads: Counter = Counter()
    page, last_entry, refs_after, entries_begun = "", "0", 0, False
    for m in re.finditer(r"[^\n]*\n?", text):
        line = m[0]
        if not line:
            break
        first = LETTER.search(line)
        at = (OUR_MARK.findall(line[:first.start()] if first else line) or [page])[-1]
        e = ENTRY.match(line)
        kind = place = number = ""
        notes: list[str] = []
        if e:
            number = e[1]
            seen[number] += 1
            place = number if seen[number] == 1 else f"{number}-{seen[number]}"
            if seen[number] > 1:
                notes.append("number printed again")
            kind, last_entry, refs_after, entries_begun = "entry", place, 0, True
        elif HEAD.match(line):
            heads[at] += 1
            kind, place = "head", f"head:{at}" + ("" if heads[at] == 1 else f"-{heads[at]}")
        elif entries_begun and PARAGRAPH.match(line) and LETTER.search(OUR_MARK.sub("", line)):
            refs_after += 1
            kind, place = "ref", f"ref:{last_entry}:{refs_after}"
        if kind:
            out.append({"offset": m.start(), "kind": kind, "place": place, "number": number, "page": at,
                        "notes": notes})
        for mk in OUR_MARK.finditer(line):
            page = mk[1]
    return out


def segments(text: str, cs: list[dict]) -> list[dict]:
    """The records: each cut's text up to the next cut; the text before the first cut is the intro."""
    if not cs or cs[0]["offset"] != 0:
        first = OUR_MARK.match(text)
        cs = [{"offset": 0, "kind": "intro", "place": "intro", "number": "", "page": first[1] if first else "",
               "notes": []}] + cs
    out = []
    for k, c in enumerate(cs):
        end = cs[k + 1]["offset"] if k + 1 < len(cs) else len(text)
        out.append({**c, "text": text[c["offset"]:end]})
    return out


def order(page: str) -> tuple[int, ...]:
    return tuple(int(x) for x in page.split(":"))


def last_pages(records: list[dict]) -> list[str]:
    """The page of each record's last letter: the last marker in it with a letter after it, or the page
    it starts on. (A marker at the end of a record begins the next page, with none of its text.) A
    marker naming a page before the record's first is left out: see out_of_order."""
    out = []
    for r in records:
        page = r["page"]
        for m in OUR_MARK.finditer(r["text"]):
            if LETTER.search(r["text"], m.end()) and order(m[1]) >= order(r["page"]):
                page = m[1]
        out.append(page)
    return out


def out_of_order(records: list[dict]) -> list[str]:
    """The places of the records holding a page marker that names a page before the one marked before it."""
    out, last = [], None
    for r in records:
        for m in OUR_MARK.finditer(r["text"]):
            if last is not None and order(m[1]) < last and r["place"] not in out:
                out.append(r["place"])
            last = order(m[1])
    return out


def volume_of(page: str) -> int:
    return int(page.split(":")[0])


def prove(text: str, files: dict[str, str]) -> list[str]:
    """Problems, if the files do not give back JK's text: the records in file order, our markers
    removed, equal the text with its markers removed; our markers name JK's pages in order; no place
    repeats; reading and writing again gives the same files."""
    errors = []
    records = [rec for name in sorted(files) for rec in read_records(files[name])]
    joined = "".join(t for _, t in records)
    if OUR_MARK.sub("", joined) != JK_MARK.sub("", text):
        errors.append("the records without our page markers are not JK's text without its markers")
    if OUR_MARK.findall(joined) != jk_pages(text):
        errors.append("our page markers do not name JK's pages in order")
    places = [p for p, _ in records]
    if len(set(places)) != len(places):
        errors.append("a place is used twice")
    for name, content in files.items():
        if write_records(read_records(content)) != content:
            errors.append(f"{name}: reading and writing again does not give the same text")
    return errors


def missing_numbers(records: list[dict]) -> list[int]:
    nums = {int(r["number"]) for r in records if r["kind"] == "entry"}
    return sorted(set(range(1, max(nums) + 1)) - nums) if nums else []


def page_gaps(pages: list[str]) -> list[str]:
    """Pages of a volume JK has no marker for, between its lowest and highest page so far, and the
    pages out of order ("1:1 after 1:187")."""
    out, high = [], {}
    for page in pages:
        v, p = map(int, page.split(":"))
        if v in high and p <= high[v]:
            out.append(f"{page} after {v}:{high[v]}")
            continue
        if v in high:
            out += [f"{v}:{n}" for n in range(high[v] + 1, p)]
        high[v] = p
    return out


# ---------------------------------------------------------------- corrections (tested)

def corrections_path(out_dir: Path) -> Path:
    return out_dir.parent / "corrections.csv"


def stored_records(out_dir: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for f in sorted(out_dir.glob("vol-*.md")):
        out.update(read_records(f.read_text(encoding="utf-8")))
    return out


def with_corrections(out_dir: Path, records: list[tuple[str, str]], replace: bool, counts: Counter) -> list[tuple[str, str]]:
    """The import's records, each record the corrections list names taken from data/text. Stops if
    the list names a record either side lacks, or (without replace) if data/text differs elsewhere."""
    path = corrections_path(out_dir)
    rows = read_csv(path) if path.exists() else []
    if path.exists() and path.read_text(encoding="utf-8").split("\n", 1)[0] != ",".join(CORRECTIONS_FIELDS):
        raise SystemExit(f"{path.as_posix()}: the columns are not {CORRECTIONS_FIELDS}")
    mine, theirs = stored_records(out_dir), dict(records)
    listed, errors = {}, []
    for i, r in enumerate(rows, 2):
        if r["edition_id"] != out_dir.name:
            continue
        at = r["at"]
        if r["kind"] != "corrected":
            errors.append(f"line {i}: kind {r['kind']!r}; an entry can only be corrected so far")
        elif at in listed:
            errors.append(f"line {i}: {at} listed twice")
        elif at not in mine or at not in theirs:
            errors.append(f"line {i}: {at} is not in data/text and the import")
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

def source_file() -> tuple[Path, dict]:
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entry = man["openiti"]["copies"][COPY]
    f = next(f for f in entry["files"] if not f["path"].endswith(".yml"))
    path = RAW_DIR / "rijal" / f["path"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]:
        raise SystemExit(f"{f['path']}: not the file the download manifest pinned")
    return path, {"repo": entry["repo"], "commit": entry["commit"], "path": f["path"], "sha256": f["sha256"]}


def build(raw: str, out_dir: Path, replace: bool, counts: Counter) -> tuple[dict[str, bytes], dict]:
    text = jk_text(raw)
    ours = with_our_markers(text)
    records = segments(ours, cuts(ours))
    final = with_corrections(out_dir, [(r["place"], r["text"]) for r in records], replace, counts)
    for r, (_, t) in zip(records, final):
        r["text"] = t
    backwards = out_of_order(records)
    for r in records:
        if r["place"] in backwards:
            r["notes"].append("page out of order")
    ends = last_pages(records)
    files: dict[str, list[tuple[str, str]]] = {}
    rows = []
    for seq, (r, last) in enumerate(zip(records, ends), 1):
        name = f"vol-{volume_of(r['page']):02d}.md"
        files.setdefault(name, []).append((r["place"], r["text"]))
        rows.append({"seq": seq, "key": f"{EDITION_ID}:{r['place']}", "place": r["place"], "kind": r["kind"],
                     "number": r["number"], "page": r["page"], "last_page": last, "heads": "",
                     "note": "; ".join(r["notes"]), "file": name})
    contents = {name: write_records(recs) for name, recs in files.items()}
    if [t for _, t in final] == [r["text"] for r in segments(ours, cuts(ours))]:
        errors = prove(text, contents)
        if errors:
            raise SystemExit("proof failed: " + "; ".join(errors))
    kinds = Counter(r["kind"] for r in records)
    entries = [r for r in records if r["kind"] == "entry"]
    pages = jk_pages(text)
    facts = {
        "pages": len(pages), "pages_by_volume": dict(Counter(p.split(":")[0] for p in pages)),
        "first_page": pages[0], "last_page": pages[-1],
        "pages_jk_has_no_marker_for": page_gaps(pages),
        "records_with_a_page_out_of_order": backwards,
        "records": dict(sorted(kinds.items())),
        "records_by_file": {n: len(r) for n, r in sorted(files.items())},
        "entries_numbered": len(entries),
        "highest_number": max(int(r["number"]) for r in entries),
        "numbers_printed_again": sorted((r["place"] for r in entries if r["notes"]), key=lambda p: int(p.split("-")[0])),
        "numbers_missing": missing_numbers(records),
        "headings": kinds["head"],
        "milestones": len(re.findall(r"\bms\d+", text)),
        "wrapped_lines": text.count("\n~~"),
        "bars": len(re.findall(r" \|(?= |$)", text, re.M)),
        "vowel_marks": sum(1 for ch in text if 0x64B <= ord(ch) <= 0x652),
        "letters": len(LETTER.findall(text)),
    }
    out = {name: c.encode("utf-8") for name, c in contents.items()}
    out["entries.csv"] = csv_bytes(ENTRY_FIELDS, rows)
    return out, facts


def edition_doc(facts: dict, pin: dict) -> dict:
    return {
        "edition": {
            "id": EDITION_ID, "book": BOOK, "edition": EDITION,
            "title": "al-Kashif fi Ma'rifat man lahu Riwaya fi al-Kutub al-Sitta",
            "author": "al-Dhahabi (d. 748 AH)",
            "editor": "Muhammad 'Awwama and Ahmad Muhammad Nimr al-Khatib",
            "publisher": "Dar al-Qibla li-l-Thaqafa al-Islamiyya and Mu'assasat 'Ulum al-Qur'an, Jeddah",
            "printing": "1st, 1413 AH / 1992", "pages": "2 volumes",
            "with": "the Hashiya of Sibt Ibn al-'Ajami (d. 841 AH), printed with the text (not in any copy used)",
            "cite_as": "al-Dhahabi, al-Kashif, ed. Muhammad 'Awwama and Ahmad Muhammad Nimr al-Khatib (Jeddah: Dar "
                       "al-Qibla, 1413 AH), <page>, no. <number>",
            "decided_by": "omer-Iqbal", "decided_on": "2026-12-23",
        },
        "copy": {
            "id": COPY, "source": "OpenITI", "repo": pin["repo"], "commit": pin["commit"], "file": pin["path"],
            "sha256": pin["sha256"],
            "what": "al-Dhahabi's text (vol. 1 p. 187 to vol. 2 p. 531) as typed for al-Jami' al-Kabir (JK), in "
                    "OpenITI's markup; the print's pages; no vowel marks, no footnotes; the editors' study is not in it",
            "markup": "'# ' a paragraph, '~~' its wrapped line, '# <n> ' entry n, '# | <k> ( ... )' a heading, "
                      "PageV<vv>P<ppp> the end of a page, msN a milestone, ' | ' the typist's bars; the app hides it",
        },
        "text": {
            "changed": ["JK's page markers written as ours, <page n=\"v:q\"/>, naming the page that begins there, in "
                        "the same place", "<page n=\"1:187\"/> added at the start", "JK's last page marker (the end of "
                        "the book) left out", "the record headings ## <place>"],
            "records": "intro, head:<v>:<p>, entries <n> (a number again: <n>-2), ref:<p>:<k>",
        },
        "facts": facts,
        "other_copies": {
            "shamela4-1616": "Shamela 4 book 1616 (= Shamela 2171), the same print with its card; the source of the "
                             "editors' study (r06). Its typing of the text has faults JK lacks (code/docs/rijal-sources.md)",
            "openiti-Shia003276Vols": "OpenITI's primary version: the same print's pages; numbers missing in many places",
            "openiti-Shamela0002171": "OpenITI's copy of the Shamela book",
        },
    }


def write_report(facts: dict, status: str, counts: Counter, path: Path) -> None:
    L = [f"# r05 al-Kashif import (v{VERSION})", "",
         f"Edition `{EDITION_ID}`, copy `{COPY}`. Folder: `{OUT_DIR.relative_to(PROJECT_ROOT).as_posix()}` ({status}).", "",
         "Counts and places only; no text.", ""]
    L += [f"- {k.replace('_', ' ')}: {v}" for k, v in facts.items()]
    L += [f"- {k}: {v}" for k, v in sorted(counts.items())]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps({"version": VERSION, "status": status, "facts": facts,
                                                     "counts": dict(counts)}, indent=1) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="store_true", help="overwrite a different text (only after the user's yes)")
    args = ap.parse_args(argv)
    path, pin = source_file()
    counts: Counter = Counter()
    files, facts = build(path.read_text(encoding="utf-8"), OUT_DIR, args.replace, counts)
    files["edition.json"] = json_bytes(edition_doc(facts, pin))
    status = write_files(OUT_DIR, files, args.replace, OWN_FILES)
    cpath = corrections_path(OUT_DIR)
    if not cpath.exists():
        cpath.write_bytes(csv_bytes(CORRECTIONS_FIELDS, []))
    report = REPORTS_DIR / "r05_kashif_import.md"
    write_report(facts, status, counts, report)
    print(f"{EDITION_ID}: {facts['records']} records, {facts['entries_numbered']} numbered entries; folder {status}")
    print(f"report: {report.relative_to(PROJECT_ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
