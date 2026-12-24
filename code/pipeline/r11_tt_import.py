"""r11 - Tahdhib al-Tahdhib: Shamela's copy of the Hyderabad print, cut into entries, with the print's
footnotes, written to data/text/.

The user's decisions (omer-Iqbal, 2026-12-24; code/docs/rijal-sources.md, "Round 3"):
  - the fourth rijal book is Ibn Hajar's Tahdhib al-Tahdhib, the Hyderabad print (Matba'at Da'irat
    al-Ma'arif al-Nizamiyya, 1st ed. 1325-1327 AH, 12 volumes); the base is Shamela 4's copy (book 1689 =
    Shamela 3310) as it is, its footnotes kept, and it ships in the app;
  - keys are book:edition:place, and a place carries a volume or page only where the numbering needs it
    ("We use volume and page no only if necessary"): the print numbers its entries again from 1 in each
    volume, so an entry is v<vol>:<no.> (tahdhib-al-tahdhib:hyderabad-1325:v6:13), a number the print gives
    to a second entry v6:13-2;
  - an entry the print leaves unnumbered is v10:127:after (after no. 127), a heading v10:p5:head, a
    volume's opening v10:front: "going from more general to more specific" (the user). The page's
    footnotes are v6:p8:editor, by the same rule;
  - odd numbers are keyed by the number the sequence needs, as in Tahdhib al-Kamal, and the note says
    what the copy and the print have ("show that it differs from the print and was corrected").

Every place where the copy's number is not the one before + 1 was read on a scan of the print
(archive.org AAlexandrina-144997 .. 145002, two volumes each; output/reports/r11_tt_print_check.md):
PRINT_CHECK lists the numbers corrected, PRINT_AGAIN the numbers the print gives twice, SECOND_RUN the
run it numbers again, SKIPS the numbers it leaves out, ADDED the entries it gives no number although the
sequence needs one. The script stops if what it finds differs from these.

What a page holds (pages.jsonl): part (the volume), page_num (the print's page), body (lines separated
by CR; the only tags are the copy's headings, <span data-type='title' id=toc-N>), footnotes (the print's
footnotes of the page, cited in the body as "(¬N)"). Pages are read in Shamela 4's page_id order.

Records, each cut where one of the copy's heading tags opens (at the start of its line when only a
footnote mark stands before it), and at the few entries the copy gives no tag (UNTAGGED, INSIDE, and
UNNUMBERED_UNTAGGED: entries the print does not number, run by the copy into the entry before):
    v<v>:<n>          an entry: the heading starts with its number "(n)"; "(n -" or "(n (" (the bracket
                      left open) only when n is the next number, since "(4 - " is the book symbol of the
                      four Sunan. A number used again: v<v>:<n>-2
    v<v>:<p>:after    an entry the print does not number (its heading starts "(<symbols> - "), after the
                      entry with place p (v10:127:after; a second one after-2)
    v<v>:p<p>:head    any other heading tag (a chapter: "those named ..."); -2, -3 when a page has several
    v<v>:front        a volume's opening, from its first line to its first record, when no record starts
                      there
    v<v>:p<p>:editor  the print's footnotes of one page, as Shamela gives them, in vol-<vv>-editor.md

Added, and nothing else: <page n="V:P"/> where each page starts, and the record headings. Shamela's
line break (CR) is written as LF. The script proves, by reading its files back, that the records with
the page markers removed give the pages' text in order, character for character, that the editor
records give every page's footnotes, and that the source file is the one the download manifest
pinned; it stops if not.

data/text/ is the text once written. Corrections are made in the app (code/docs/text-corrections.md):
corrections.csv beside the edition folder lists them. A record may differ from this import only where
that list names it. Any other difference stops the run, unless --replace is given (only after the
user's yes). A run that would write the same bytes changes nothing.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r11_tt_import.py [--check] [--replace]

Writes (tracked by Git) in data/text/rijal/tahdhib-al-tahdhib/
    hyderabad-1325/vol-NN.md          the records of volume NN
    hyderabad-1325/vol-NN-editor.md   the print's footnotes of volume NN, one record per page
    hyderabad-1325/entries.csv        one row per record (not the footnotes): seq, key, place, kind, ...
    hyderabad-1325/edition.json       the edition, the copy (pinned), what was added, facts
    corrections.csv                   the user's corrections (empty at first; apply_edits.py adds rows)
and output/reports/r11_tt_import.md, .json (counts and places only, never text).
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
from dict_text import CORRECTIONS_FIELDS, csv_bytes, json_bytes, write_files  # noqa: E402
from hc_import import read_records, write_records  # noqa: E402
from r09_kamal_import import (  # noqa: E402
    PAGE_MARK, body, corrections_path, lines, marker, page_gaps, ranges, record_pages, segments, text_pages, vol,
    with_corrections)

VERSION = "0.4"
BOOK, EDITION = "tahdhib-al-tahdhib", "hyderabad-1325"
EDITION_ID = f"{BOOK}:{EDITION}"
COPY = "shamela4-1689"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "rijal"
OUT_DIR = TEXT_DIR / BOOK / EDITION
SOURCE = RAW_DIR / "rijal" / "shamela4" / "1689" / "pages.jsonl"
MANIFEST = RAW_DIR / "rijal" / "manifest.json"
OWN_FILES = re.compile(r"^(vol-\d\d(-editor)?\.md|entries\.csv|edition\.json)$")
ENTRY_FIELDS = ["seq", "key", "place", "kind", "number", "page", "last_page", "heads", "note", "file"]

DIGIT = "[0-9\u0660-\u0669]"
TITLE_TAG = re.compile(r"""<span data-type=['"]title['"][^<>]*>""")
TAG = re.compile(r"<[^<>]*>")
FOOTNOTE_MARK = re.compile(r"\(\u00ac" + DIGIT + r"+\)")
LEAD_MARKS = re.compile(r"^\s*(?:\(\u00ac" + DIGIT + r"+\)\s*)+")
CLOSED = re.compile(r"^\(\s*(" + DIGIT + r"+)\s*\)")
OPEN = re.compile(r"^\(\s*(" + DIGIT + r"+)\s*(?:-|(?=\())")
UNNUMBERED = re.compile(r"^\([^()]{0,25}-")
LETTER = re.compile("[\u0621-\u064A\u0671]")
TO_ASCII = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")
TO_ARABIC = str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")

# The entries whose number the copy gives differently from the sequence, each read on the scan.
# "vol:page": [(the number as the copy types it, the number the sequence needs, who)]; who is "copy" (the
# print has the needed number), "print" (the print has the copy's number, a misprint), "unclear", or "high"
# (HIGH below).
PRINT_CHECK = {
    "1:244": [(257, 457, "print")], "1:247": [(414, 464, "copy")], "1:356": [(250, 650, "print")],
    "1:357": [(654, 652, "copy")], "1:500": [(936, 926, "print")], "2:205": [(371, 381, "print")],
    "2:219": [(454, 404, "copy")], "2:221": [(459, 409, "print")], "2:390": [(677, 678, "print")],
    "3:145": [(268, 278, "print")], "3:146": [(289, 279, "print")], "3:171": [(424, 324, "print")],
    "3:367": [(684, 674, "print")], "3:429": [(774, 784, "print")], "4:92": [(158, 157, "print")],
    "5:382": [(606, 656, "print")], "6:123": [(556, 256, "print")], "6:426": [(875, 885, "print")],
    "7:401": [(450, 650, "copy")], "7:443": [(830, 730, "print")], "7:480": [(896, 796, "print")],
    "8:423": [(751, 752, "print")], "9:184": [(267, 276, "copy")], "9:322": [(633, 533, "print")],
    "9:462": [(743, 744, "print")], "10:48": [(78, 77, "print")], "10:196": [(367, 368, "unclear")],
    "10:348": [(623, 622, "print")], "10:439": [(977, 797, "print")], "10:456": [(826, 827, "print")],
    "10:465": [(387, 837, "print")], "10:473": [(750, 850, "print")],
    "11:264": [(309, 529, "print"), (52, 530, "print")], "11:272": [(545, 544, "print")],
    "11:374": [(274, 724, "copy")], "11:440": [(752, 852, "print")], "11:450": [(769, 869, "print")],
    "12:25": [(130, 129, "high")],
    "12:97": [(539, 439, "print")], "12:150": [(814, 714, "print")], "12:157": [(771, 751, "print")],
    "12:174": [(831, 821, "copy")], "12:181": [(748, 848, "print")], "12:184": [(754, 854, "print")],
    "12:204": [(646, 946, "print")], "12:295": [(1495, 1465, "print")],
    "12:323": [(1869, 1859, "print"), (1864, 1865, "print")], "12:352": [(2354, 2314, "print")],
    "12:418": [(2892, 2792, "print")], "12:427": [(2823, 2822, "print")], "12:446": [(2775, 2875, "print")],
}
# Numbers the print gives to a second entry (the scan shows both): "vol:page" of the second.
PRINT_AGAIN = {"2:439": [766], "2:452": [786], "3:415": [755], "3:487": [908], "4:103": [172], "4:246": [420],
               "6:95": [197], "6:161": [327], "7:143": [290], "9:120": [164], "10:23": [35]}
# After 370 at 4:215 the print goes back to 361 (4:216) and counts on: 361-370 a second time.
SECOND_RUN = ("4:216", 361, 370)
# Numbers no entry has, kept as printed: "vol:page" of the entry after the gap.
SKIPS = {"3:65": "122", "3:472": "878", "4:213": "366", "5:271": "466", "6:393": "741-840", "10:24": "38",
         "10:300": "519", "10:344": "607", "11:259": "418-517", "12:92": "404", "12:297": "1498",
         "12:343": "2172"}
# Three of them stand in the print's margin beside the last line of the entry before, where no entry starts:
# that entry's place, and the number (10:299, 12:297 and 12:343 on the scans; the user's yes 2026-12-24). The
# copy types 1498 and 2172 before that line's words, and leaves 519 out.
MARGIN = {"v10:518": 519, "v12:1497": 1498, "v12:2171": 2172}
# Entries without a number in the copy where the sequence needs one: "vol:page": (number, "none" if the
# scan shows none either, "print" if the print has it, "high": HIGH below).
ADDED = {"10:5": (3, "none"), "10:200": (373, "print"), "10:491": (883, "none"),
         "12:25": (130, "high")}
# At 12:25 the print sets 129 and 130, one under the other, a line high: beside the last line of 128 and the one
# line of the entry after it (Ibn Abi Sabra), where the entry after that (Ibn Abi Hathma) has none. The copy
# followed the lines: 129 typed in the end of 128, 130 for 129, no number or tag for 130. The entry with the
# typed number in its end, and that number (the user's yes 2026-12-24).
HIGH = {"v12:128": 129}
# Entries the copy gives no heading tag: at a line's start, or inside a line ("vol:page": number).
UNTAGGED: dict[str, int] = {}
INSIDE: dict[str, int] = {}
# Entries with no number and no tag in the copy, run into the entry before: a line that starts
# "(<symbols> - <name>)" ("vol:page": how many such lines start an entry there; seen on the scans, the user's
# yes 2026-12-24). The print does not number them either, but for 12:25 (HIGH).
UNNUMBERED_UNTAGGED = {"8:105": 1, "8:279": 1, "11:206": 1, "12:242": 1, "12:365": 1, "12:25": 1}
ITEMS = {1: ("144997", 3), 2: ("144997", 519), 3: ("144998", 3), 4: ("144998", 491), 5: ("144999", 3),
         6: ("144999", 395), 7: ("145000", 3), 8: ("145000", 511), 9: ("145001", 3), 10: ("145001", 549),
         11: ("145002", 3), 12: ("145002", 459)}
SCAN = {"site": "archive.org", "items": "AAlexandrina-144997 .. AAlexandrina-145002, two volumes each",
        "leaf": {str(v): f"AAlexandrina-{it}, the print's page + {off}" for v, (it, off) in ITEMS.items()},
        "viewer": "https://archive.org/details/AAlexandrina-<item>/page/n<leaf>/mode/1up",
        "checked_by": "Claude, by eye, 2026-12-24: every page in print_check, used_again, second_run, skips, "
                      "added and unnumbered"}
PINS = {"check": PRINT_CHECK, "again": PRINT_AGAIN, "second_run": SECOND_RUN, "skips": SKIPS, "added": ADDED,
        "untagged": UNTAGGED, "inside": INSIDE, "unnumbered_untagged": UNNUMBERED_UNTAGGED,
        "margin": MARGIN, "high": HIGH}


# ---------------------------------------------------------------- where records start (tested)

def page_key(p: dict) -> str:
    return f"{vol(p)}:{p['page_num']}"


def lead(text: str) -> str:
    """The words a heading starts with: tags and leading footnote marks taken away."""
    return LEAD_MARKS.sub("", TAG.sub("", text)).strip()


def tag_cuts(line: str) -> list[tuple[int, str]]:
    """Where records start in a line: each heading tag (offset in the line, the heading's words). When
    only footnote marks, or a mark's opening "(¬", stand before the line's first tag, it starts at the
    line's start (the copy splits a mark around a tag once)."""
    out = []
    for m in TITLE_TAG.finditer(line):
        before = TAG.sub("", line[:m.start()])
        at = 0 if not out and re.fullmatch(r"\s*(?:\(\u00ac" + DIGIT + r"*\)?\s*)*", before) else m.start()
        out.append((at, lead(line[at:])))
    return out


def heading_kind(words: str, last: int) -> tuple[str, int | None]:
    """('entry', n) for a numbered entry, ('unnumbered', None) for an entry the print does not number,
    ('head', None) for any other heading. "(n -" and "(n (" count as a number only when n is last + 1."""
    if m := CLOSED.match(words):
        return "entry", int(m[1].translate(TO_ASCII))
    if (m := OPEN.match(words)) and int(m[1].translate(TO_ASCII)) == last + 1:
        return "entry", last + 1
    if UNNUMBERED.match(words):
        return "unnumbered", None
    return "head", None


def starts(pages: list[dict], untagged: dict, inside: dict, unnumbered: dict | None = None) -> list[dict]:
    """Every record start but the volumes' openings, in reading order: page, offset, kind, the printed
    number. Entries without a tag are taken only where untagged / inside / unnumbered name them; stops if
    an unnumbered pin does not find its lines."""
    unnumbered = unnumbered or {}
    out, last, cur, plain = [], 0, None, Counter()
    for i, off, line in lines(pages):
        p = pages[i]
        if vol(p) != cur:
            cur, last = vol(p), 0
        pk = page_key(p)
        cuts = tag_cuts(line)
        m = CLOSED.match(lead(line))
        if not cuts and pk in untagged and m and int(m[1].translate(TO_ASCII)) == untagged[pk]:
            cuts = [(0, lead(line))]
        if not cuts and pk in unnumbered and not m and UNNUMBERED.match(lead(line)):
            cuts = [(0, lead(line))]
            plain[pk] += 1
        if pk in inside:
            at = max(line.find(f"({str(inside[pk]).translate(TO_ARABIC)})"), line.find(f"({inside[pk]})"))
            if at > 0:
                cuts = sorted(cuts + [(at, lead(line[at:]))])
        for at, words in cuts:
            kind, n = heading_kind(words, last)
            if kind == "entry":
                last = n
            out.append({"page": i, "offset": off + at, "kind": kind, "printed": n})
    if wrong := {pk: plain[pk] for pk in unnumbered if plain[pk] != unnumbered[pk]}:
        raise SystemExit(f"unnumbered entries without a tag: pinned {unnumbered}, found {wrong}: nothing written")
    return out


# ---------------------------------------------------------------- numbers and places (tested)

def number_entries(pages: list[dict], found: list[dict], pins: dict) -> dict:
    """Gives every entry its place, number and notes, by the number the sequence needs and the pinned
    readings of the print. Stops if the copy shows a number the pins do not explain, or a pin is not
    used. Returns what was used."""
    check = {(pg, t): (n, who) for pg, rows in pins["check"].items() for t, n, who in rows}
    again = {(pg, n) for pg, ns in pins["again"].items() for n in ns}
    run_page, run_from, run_to = pins["second_run"] or ("", 0, 0)
    margin, high = pins.get("margin", {}), pins.get("high", {})
    used: Counter = Counter()
    errors: list[str] = []
    last, last_place, cur, in_run, after = 0, "", None, False, Counter()
    for e in found:
        p = pages[e["page"]]
        pg, v = page_key(p), vol(p)
        if v != cur:
            cur, last, last_place, in_run = v, 0, "", False
        e["notes"] = []
        if e["kind"] == "head":
            continue
        t = e["printed"]
        if e["kind"] == "unnumbered":
            if pg in pins["added"]:
                n, who = pins["added"][pg]
                if n != last + 1:
                    errors.append(f"{pg}: added number {n} does not follow {last}")
                e["kind"], e["number"] = "entry", n
                e["notes"].append({"print": "number added from the print: the copy gives none",
                                   "none": "number added: the print and the copy give this entry none",
                                   "high": f"number corrected: the print sets {n} a line high; the copy gives this "
                                           "entry none"}[who])
                used["added", pg] += 1
            else:
                after[last_place] += 1
                k = after[last_place]
                e["place"] = f"{last_place or f'v{v}'}:after" + ("" if k == 1 else f"-{k}")
                e["number"] = ""
                e["notes"].append("the print gives no number")
                continue
        elif (pg, t) in check and t != last + 1:
            n, who = check[(pg, t)]
            used["check", pg, t] += 1
            if n != last + 1:
                errors.append(f"{pg}: {t} corrected to {n}, but {last} comes before it")
            e["number"] = n
            e["notes"].append({"copy": f"number corrected: the copy types {t}; the print has {n}",
                               "print": f"number corrected: the print has {t}, a misprint",
                               "high": f"number corrected: the print sets {n} a line high; the copy gives this "
                                       f"entry {t}",
                               "unclear": f"number corrected: the copy types {t}; the scan's last digit is unclear "
                                          f"({t} or {n})"}[who])
        elif t == last + 1:
            e["number"] = t
        elif t == last and (pg, t) in again:
            used["again", pg, t] += 1
            e["number"] = t
        elif pg == run_page and t == run_from and last == run_to:
            used["second_run"] += 1
            in_run = True
            e["number"] = t
        elif t > last + 1 and pins["skips"].get(pg) == ranges(list(range(last + 1, t)))[0]:
            used["skips", pg] += 1
            e["number"] = t
        else:
            errors.append(f"{pg}: {t} after {last}")
            e["number"] = t
        n = e["number"]
        if in_run and run_from <= n <= run_to:
            place = f"v{v}:{n}-2"
            e["notes"].append(f"second run of {run_from}-{run_to} in the print")
            in_run = n < run_to
        elif t == last and (pg, t) in again and n == t:
            place = f"v{v}:{n}-2"
            e["notes"].append("number used again in the print")
        else:
            place = f"v{v}:{n}"
        e["place"], last, last_place = place, n, place
        if pg in pins["inside"] and pins["inside"][pg] == n:
            e["notes"].append("inside a line")
        if margin.get(place) == n + 1:
            used["margin", place] += 1
            e["notes"].append(f"number {n + 1} printed beside the last line: no entry has it")
        if high.get(place) == n + 1:
            used["high", place] += 1
            e["notes"].append(f"number {n + 1} typed in the last line: it is the next entry's")
    if has := sorted({e.get("place") for e in found} & {f"{pl.split(':')[0]}:{n}" for pl, n in margin.items()}):
        errors.append(f"a number pinned as beside a last line has an entry: {has}")
    want = ({("check", pg, t) for pg, rows in pins["check"].items() for t, _, _ in rows}
            | {("again", pg, n) for pg, n in again} | {("skips", pg) for pg in pins["skips"]}
            | {("added", pg) for pg in pins["added"]} | {("margin", pl) for pl in margin}
            | {("high", pl) for pl in high} | ({("second_run",)} if pins["second_run"] else set()))
    got = {k if isinstance(k, tuple) else (k,) for k in used}
    if got != want:
        errors.append(f"pinned readings not found in the copy: {sorted(map(str, want - got))[:6]}; found "
                      f"unpinned: {sorted(map(str, got - want))[:6]}")
    if any(c > 1 for c in used.values()):
        errors.append(f"a pinned reading used twice: {[k for k, c in used.items() if c > 1][:6]}")
    if errors:
        raise SystemExit("; ".join(errors[:12]) + ": nothing written (check the print's scan, then the pins)")
    return dict(Counter(k[0] if isinstance(k, tuple) else k for k in used))


def cuts(pages: list[dict], pins: dict = PINS) -> tuple[list[dict], dict]:
    """One cut per record (page index, offset, kind, place, number, notes), in reading order; and what
    the numbering used."""
    found = starts(pages, pins["untagged"], pins["inside"], pins.get("unnumbered_untagged"))
    used = number_entries(pages, found, pins)
    heads: Counter = Counter()
    out: list[dict] = []
    at = {(e["page"], e["offset"]) for e in found}
    k = 0
    for i, p in enumerate(pages):
        if (i == 0 or vol(pages[i - 1]) != vol(p)) and (i, 0) not in at:
            out.append({"page": i, "offset": 0, "kind": "front", "place": f"v{vol(p)}:front", "number": "",
                        "notes": []})
        while k < len(found) and found[k]["page"] == i:
            e = found[k]
            k += 1
            if e["kind"] == "head":
                key = f"v{vol(p)}:p{p['page_num']}"
                heads[key] += 1
                out.append({**e, "place": f"{key}:head" + ("" if heads[key] == 1 else f"-{heads[key]}"),
                            "number": "", "notes": []})
            else:
                kind = "entry" if e["number"] != "" else "unnumbered"
                out.append({**e, "kind": kind, "number": str(e["number"])})
    return out, used


def editor_records(pages: list[dict]) -> dict[str, list[tuple[str, str]]]:
    """vol-NN-editor.md: the footnotes of each page that has them, as Shamela gives them (CR as LF)."""
    out: dict[str, list[tuple[str, str]]] = {}
    for p in pages:
        f = p.get("footnotes") or ""
        if f.strip():
            out.setdefault(f"vol-{vol(p):02d}-editor.md", []).append((f"v{vol(p)}:p{p['page_num']}:editor",
                                                                      f.replace("\r", "\n")))
    return out


def prove(pages: list[dict], contents: dict[str, str]) -> list[str]:
    """Problems, if the files do not give back the pages: the records without the page markers equal the
    bodies, the markers are the pages in order, each volume's file holds that volume's pages, the editor
    records give every page's footnotes, no place repeats, and every file reads and writes back the same."""
    errors = []
    texts = {n: read_records(c) for n, c in contents.items()}
    vols = sorted(n for n in texts if not n.endswith("-editor.md"))
    text = "".join(t for n in vols for _, t in texts[n])
    if PAGE_MARK.sub("", text) != "".join(body(p) for p in pages):
        errors.append("the records without the page markers are not the pages' text")
    if PAGE_MARK.findall(text) != [marker(p) for p in pages]:
        errors.append("the page markers are not the pages in order")
    for n in vols:
        v = int(n[4:6])
        if set(re.findall(r'<page n="(\d+):', "".join(t for _, t in texts[n]))) != {str(v)}:
            errors.append(f"{n} holds pages of another volume")
    if {n: texts[n] for n in texts if n.endswith("-editor.md")} != editor_records(pages):
        errors.append("the editor records are not the pages' footnotes")
    places = [pl for recs in texts.values() for pl, _ in recs]
    if len(set(places)) != len(places):
        errors.append("a place is used twice")
    for n, c in contents.items():
        if write_records(texts[n]) != c:
            errors.append(f"{n}: reading and writing it again does not give the same text")
    return errors


# ---------------------------------------------------------------- the run

def source_pages() -> tuple[list[dict], dict]:
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = {f["path"]: f for f in man["shamela4"]["copies"][COPY]["files"]}
    rel = SOURCE.relative_to(RAW_DIR / "rijal").as_posix()
    got = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if files.get(rel, {}).get("sha256") != got:
        raise SystemExit(f"{rel}: not the file the download manifest pinned")
    pages = [json.loads(line) for line in SOURCE.read_text(encoding="utf-8").splitlines() if line.strip()]
    return pages, {"path": rel, "sha256": got, "revision": man["shamela4"].get("revision", ""),
                   "dataset": man["shamela4"].get("dataset", "")}


def build(raw_pages: list[dict], out_dir: Path, replace: bool, counts: Counter,
          pins: dict = PINS) -> tuple[dict[str, bytes], dict]:
    pages, empty = text_pages(raw_pages)
    cs, used = cuts(pages, pins)
    records = segments(pages, cs)
    final = with_corrections(out_dir, [(r["place"], r["text"]) for r in records], replace, counts)
    corrected = any(t != r["text"] for (_, t), r in zip(final, records))
    for r, (_, t) in zip(records, final):
        r["text"] = t
    files: dict[str, list[tuple[str, str]]] = {}
    rows = []
    for seq, (r, (first, last)) in enumerate(zip(records, record_pages(records)), 1):
        name = f"vol-{r['volume']:02d}.md"
        files.setdefault(name, []).append((r["place"], r["text"]))
        rows.append({"seq": seq, "key": f"{EDITION_ID}:{r['place']}", "place": r["place"], "kind": r["kind"],
                     "number": r["number"], "page": first, "last_page": last, "heads": "",
                     "note": "; ".join(r["notes"]), "file": name})
    files |= editor_records(pages)
    contents = {name: write_records(recs) for name, recs in sorted(files.items())}
    if not corrected:
        errors = prove(pages, contents)
        if errors:
            raise SystemExit("proof failed: " + "; ".join(errors))
    kinds = Counter(r["kind"] for r in records)
    entries = [r for r in records if r["kind"] == "entry"]
    bodies = "".join(p["body"] for p in pages)
    notes = "".join(p.get("footnotes") or "" for p in pages)
    notes_count = Counter(n.split(":")[0] if n.startswith("number corrected") else n
                          for r in records for n in r["notes"])
    by_vol: dict[str, list[int]] = {}
    for r in entries:
        by_vol.setdefault(r["place"].split(":")[0][1:], []).append(int(r["number"]))
    facts = {
        "pages": len(pages), "empty_pages": empty, "volumes": len({vol(p) for p in pages}),
        "pages_by_volume": dict(Counter(str(vol(p)) for p in pages)),
        "pages_the_copy_skips": {v: ranges(g) for v, g in page_gaps(pages).items()},
        "records": dict(sorted(kinds.items())),
        "records_by_file": {n: len(r) for n, r in sorted(files.items()) if not n.endswith("-editor.md")},
        "entries_numbered": len(entries),
        "entries_by_volume": {v: len(ns) for v, ns in by_vol.items()},
        "highest_number_by_volume": {v: max(ns) for v, ns in by_vol.items()},
        "numbers_missing_by_volume": {v: ranges([n for n in range(1, max(ns) + 1) if n not in set(ns)])
                                      for v, ns in by_vol.items() if len(set(ns)) < max(ns)},
        "pins_used": used,
        "notes": dict(sorted(notes_count.items())),
        "editor_pages": sum(len(v) for k, v in files.items() if k.endswith("-editor.md")),
        "footnote_marks_in_text": len(FOOTNOTE_MARK.findall(bodies)),
        "footnote_letters": len(LETTER.findall(notes)),
        "vowel_marks": sum(1 for ch in bodies if 0x64B <= ord(ch) <= 0x652),
        "letters": len(LETTER.findall(bodies)),
    }
    out = {name: c.encode("utf-8") for name, c in contents.items()}
    out["entries.csv"] = csv_bytes(ENTRY_FIELDS, rows)
    return out, facts


def edition_doc(facts: dict, pin: dict) -> dict:
    return {
        "edition": {
            "id": EDITION_ID, "book": BOOK, "edition": EDITION,
            "title": "Tahdhib al-Tahdhib",
            "author": "Ibn Hajar al-'Asqalani (d. 852 AH)",
            "editor": "",
            "publisher": "Matba'at Da'irat al-Ma'arif al-Nizamiyya, Hyderabad (Deccan)",
            "printing": "1st, 1325-1327 AH", "pages": "12 volumes",
            "cite_as": "Ibn Hajar, Tahdhib al-Tahdhib (Hyderabad: Da'irat al-Ma'arif al-Nizamiyya, 1325-1327 AH), "
                       "<page>, no. <number>",
            "decided_by": "omer-Iqbal", "decided_on": "2026-12-24",
        },
        "copy": {
            "id": COPY, "source": "Shamela 4 (Hugging Face dataset)", "dataset": pin["dataset"],
            "revision": pin["revision"], "file": pin["path"], "sha256": pin["sha256"],
            "what": "Shamela 4 book 1689 (= Shamela 3310): the print's text, its pages, its entry numbers at the start "
                    "of the copy's headings, and the footnotes of each page (the body cites them as (¬N))",
        },
        "text": {
            "changed": ["<page n=\"V:P\"/> where each page starts", "Shamela's line break (CR) written as LF",
                        "the record headings ## <place>", "the print's footnotes in vol-NN-editor.md, one record per "
                        "page (vV:pP:editor)"],
            "records": "vV:front, vV:pP:head, entries vV:n (a number printed again: vV:n-2), vV:n:after (an entry "
                       "the print does not number); vV:pP:editor (the footnotes)",
        },
        "keys": {
            "rule": "the print numbers its entries again from 1 in each volume: the place of an entry is v<vol>:<no.> "
                    "as the sequence needs it; a number the print gives to a second entry: v<vol>:<no.>-2; an entry "
                    "the print does not number: v<vol>:<no. before>:after; places go from the general to the "
                    "specific (the user)",
            "corrected": "where the copy or the print gives another number, the key is the number the sequence "
                         "needs, the text keeps what the copy typed, and the note says what the copy and the print "
                         "have; the app shows it",
            "on_screen": "\"Vol. 6, no. 13\", cited \"6:8, no. 13\"",
            "decided_by": "omer-Iqbal", "decided_on": "2026-12-24",
        },
        "print_check": {
            "scan": SCAN,
            "typed_differently_in_the_copy": {pg: [{"copy": t, "print": n} for t, n, w in rows if w == "copy"]
                                              for pg, rows in PRINT_CHECK.items()
                                              if any(w == "copy" for *_, w in rows)},
            "misprinted_in_the_print": {pg: [{"print": t, "sequence": n} for t, n, w in rows if w == "print"]
                                        for pg, rows in PRINT_CHECK.items() if any(w == "print" for *_, w in rows)},
            "unclear": {pg: [{"copy": t, "sequence": n} for t, n, w in rows if w == "unclear"]
                        for pg, rows in PRINT_CHECK.items() if any(w == "unclear" for *_, w in rows)},
            "used_again": PRINT_AGAIN,
            "second_run": {"from": SECOND_RUN[0], "numbers": f"{SECOND_RUN[1]}-{SECOND_RUN[2]}",
                           "what": "after 370 (4:215) the print starts again at 361 (4:216) and counts on"},
            "skips": SKIPS,
            "skips_what": {"6:393": "740 is followed by 841", "11:259": "417 is followed by 518",
                           "10:300": "the print sets 519 beside the last line of 518 (10:299); no entry 519 starts",
                           "12:297": "the print sets 1498 beside the last line of 1497; no entry 1498 starts",
                           "12:343": "the print sets 2172 beside the last line of 2171; no entry 2172 starts"},
            "beside_the_last_line": MARGIN,
            "added": {pg: {"number": n, "print": "has it" if w == "print" else "has none"}
                      for pg, (n, w) in ADDED.items() if w != "high"},
            "a_line_high": {"12:25": "the print sets 129 and 130 a line high; 129 is Ibn Abi Sabra, 130 Abu Bakr ibn "
                                     "Sulayman ibn Abi Hathma; the copy types 129 in the last line of 128 and gives "
                                     "130 to Ibn Abi Sabra"},
            "no_tag_in_the_copy": {**UNTAGGED, **INSIDE, "12:25": 130},
            "unnumbered_no_tag_in_the_copy": {pg: f"{n} entry the print does not number, run into the entry "
                                                  "before" for pg, n in UNNUMBERED_UNTAGGED.items()
                                              if pg not in ADDED},
        },
        "facts": facts,
        "other_copies": {
            "shamela4-other prints": "Dar al-Ma'rifa 1417, al-Risala 1435, Dar al-Birr 1443: other prints, kept "
                                     "to compare",
        },
    }


def write_report(facts: dict, status: str, counts: Counter, path: Path) -> None:
    L = [f"# r11 Tahdhib al-Tahdhib import (v{VERSION})", "",
         f"Edition `{EDITION_ID}`, copy `{COPY}`. Folder: `{OUT_DIR.relative_to(PROJECT_ROOT).as_posix()}` ({status}).",
         "", "Counts and places only; no text.", ""]
    L += [f"- {k.replace('_', ' ')}: {v}" for k, v in facts.items()]
    L += [f"- {k}: {v}" for k, v in sorted(counts.items())]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps({"version": VERSION, "status": status, "facts": facts,
                                                     "counts": dict(counts)}, indent=1) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="everything but the writing")
    ap.add_argument("--replace", action="store_true", help="overwrite a different text (only after the user's yes)")
    args = ap.parse_args(argv)
    raw, pin = source_pages()
    counts: Counter = Counter()
    files, facts = build(raw, OUT_DIR, args.replace, counts)
    files["edition.json"] = json_bytes(edition_doc(facts, pin))
    if args.check:
        status = "checked, not written"
    else:
        status = write_files(OUT_DIR, files, args.replace, OWN_FILES)
        cpath = corrections_path(OUT_DIR)
        if not cpath.exists():
            cpath.write_bytes(csv_bytes(CORRECTIONS_FIELDS, []))
    report = REPORTS_DIR / "r11_tt_import.md"
    write_report(facts, status, counts, report)
    print(f"{EDITION_ID}: {facts['records']} records, {facts['entries_numbered']} numbered entries; folder {status}")
    print(f"report: {report.relative_to(PROJECT_ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
