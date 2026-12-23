"""r09 - Tahdhib al-Kamal: Shamela's copy of Bashshar 'Awwad Ma'ruf's edition, cut into entries, with the
editor's footnotes, written to data/text/.

The user's decisions (omer-Iqbal, 2026-12-23; code/docs/rijal-sources.md, "Round 2"):
  - the third rijal book is al-Mizzi's Tahdhib al-Kamal fi Asma' al-Rijal, ed. Bashshar 'Awwad Ma'ruf,
    Beirut: Mu'assasat al-Risala, 1st ed. 1400-1413 AH / 1980-1992, 35 volumes;
  - the base is Shamela 4's copy (book 1716 = Shamela 3722) as it is, vowel marks and the editor's
    footnotes kept, and it ships in the app;
  - keys are book:edition:place, tahdhib-al-kamal:al-risala-1400:<place>, the place being Bashshar's
    entry number as the sequence needs it (the number between the entries before and after it), and a
    number the print gives to a second entry <n>-2, -3 (the rule set for the Taqrib; the doubled entries
    were compared: each pair names two narrators). Where the copy or the print gives another number, the
    text keeps what the copy typed, the note says what the copy and the print have, and the app shows it
    ("show that it differs from the print and was corrected": a principle for every correction).

The odd numbers were checked against a scan of the print (archive.org, tkar01_202105): PRINT_CHECK lists
the 35 entries whose number differs from the sequence (19 typed differently in the copy, 16 misprinted in
the print itself), PRINT_AGAIN the numbers the print gives twice, SECOND_RUN the run 3400-3999 printed a
second time (vols. 18-20). The script stops if what it finds differs from these.

What a page holds (pages.jsonl): part (the volume), page_num (the print's page), body (lines separated
by CR; the only tags are the copy's headings, <span data-type="title" id=toc-N>), footnotes (the
editor's notes of the page, each starting "(N)", which the body cites as "(N)"). Pages are read in
Shamela 4's page_id order.

Records, each cut at the start of a line (or where an entry's number stands inside a line):
    <n>             an entry: a line that starts with Bashshar's number n ("12 - ", "(412) - ", or "932 "
                    with no hyphen, as vols. 3 and 5 print it), when n follows the last entry's number:
                    the next number; the number needed, one slip from n (a digit dropped, added, changed,
                    two swapped), when the next line goes on from it; a number up to MAX_SKIP further on,
                    or the same number again, when the line has the colon that follows the book symbols
                    ("12 - kh m: ..."); or a number lower than the last when the next RUN numbered lines go
                    on from it, each with that colon (the numbers go back: vol. 18 repeats 3400-3999
                    after 3999). Then, where one number is still missing between two found, the one line
                    between them that starts with a number one slip from it (a space typed inside it
                    too), or else the one place inside a line where the number stands ("inside a line",
                    as the Taqrib's 1070). The entries start at the first "1" with that colon whose next
                    RUN numbers have it too (the editor's introduction numbers its lists from 1 again and
                    again, without it). Other numbered lines (lists inside an entry) start no record. A
                    number used again: <n>-2, -3
    ref:<p>:<k>     an entry Bashshar does not number, which the copy starts with a bullet (U+2022);
                    p is the place of the last numbered entry before it, k counts from 1 after it
                    (a bullet inside a heading tag opened on an earlier line starts nothing, nor
                    does a line of bullets alone, the copy's separator: r09 0.2, the user's yes)
    head:<v>:<p>    a line that starts with one of the copy's heading tags and starts no entry or ref;
                    head:<v>:<p>-2, -3 when a page has several
    vol:<v>         a volume's opening, from its first line to its first record, when no record starts
                    there (vol:1 holds the start of the editor's introduction)
    editor:<v>:<p>  the editor's footnotes of one page, as Shamela gives them, in vol-<vv>-editor.md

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
    .venv\\Scripts\\python.exe -I code/pipeline/r09_kamal_import.py [--check] [--replace]

Writes (tracked by Git) in data/text/rijal/tahdhib-al-kamal/
    al-risala-1400/vol-NN.md          the records of volume NN
    al-risala-1400/vol-NN-editor.md   the editor's footnotes of volume NN, one record per page
    al-risala-1400/entries.csv        one row per record (not the footnotes): seq, key, place, kind, ...
    al-risala-1400/edition.json       the edition, the copy (pinned), what was added, facts
    corrections.csv                   the user's corrections (empty at first; apply_edits.py adds rows)
and output/reports/r09_kamal_import.md, .json (counts and places only, never text).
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
BOOK, EDITION = "tahdhib-al-kamal", "al-risala-1400"
EDITION_ID = f"{BOOK}:{EDITION}"
COPY = "shamela4-1716"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "rijal"
OUT_DIR = TEXT_DIR / BOOK / EDITION
SOURCE = RAW_DIR / "rijal" / "shamela4" / "1716" / "pages.jsonl"
MANIFEST = RAW_DIR / "rijal" / "manifest.json"
OWN_FILES = re.compile(r"^(vol-\d\d(-editor)?\.md|entries\.csv|edition\.json)$")
ENTRY_FIELDS = ["seq", "key", "place", "kind", "number", "page", "last_page", "heads", "note", "file"]

DIGIT = "[0-9\u0660-\u0669]"
TITLE_TAG = r"""<span data-type=['"]title['"][^>]*>"""
NUMBER = re.compile(r"^\s*(?:" + TITLE_TAG + r"\s*)?(\(?)(" + DIGIT + r"{1,5})(\)?)\s*(-?)\s*(?=\S)")
COLON = re.compile(r"^[^:.\n]{0,30}:")
BULLET = re.compile("^\\s*\u2022")
LEAD_TITLE = re.compile(r"^\s*" + TITLE_TAG)
TAG = re.compile(r"<[^>]+>")
PAGE_MARK = re.compile(r'<page n="[^"<>]*"/>')
LETTER = re.compile("[\u0621-\u064A\u0671]")
TO_ASCII = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")
MAX_SKIP = 30
RUN = 3

# The entries whose number the copy gives differently from the sequence (the number between the entries
# before and after it), each checked against a scan of the print (the user's choice, 2026-12-23: the key is
# the number the sequence needs, and the app says that it was corrected). page: (as the copy types it, the
# number the sequence needs, "copy" if the print has that number, "print" if the print has the copy's).
PRINT_CHECK = {
    "1:526": ("31", 131, "copy"), "6:287": ("1295", 1259, "copy"), "6:465": ("1320", 1330, "copy"),
    "7:194": ("456", 1456, "copy"), "8:29": ("1956", 1596, "print"), "8:337": ("1782", 1728, "copy"),
    "12:430": ("1721", 2721, "print"), "12:602": ("2887", 2787, "print"), "13:303": ("2032", 2932, "copy"),
    "13:309": ("2034", 2934, "copy"), "13:311": ("2035", 2935, "copy"), "16:27": ("3222", 3522, "copy"),
    "16:120": ("4563", 3563, "print"), "16:257": ("3236", 3636, "print"), "16:539": ("6761", 3761, "print"),
    "17:316": ("3819", 3919, "print"), "19:60": ("3746", 3646, "print"), "21:66": ("1406", 4106, "print"),
    "21:313": ("4233", 4223, "copy"), "22:408": ("5431", 4531, "print"), "23:53": ("4469", 4669, "print"),
    "23:585": ("4783", 4873, "copy"), "24:469": ("15060", 5060, "copy"), "25:485": ("5448", 5348, "copy"),
    "27:125": ("2730", 5730, "print"), "28:281": ("6069", 6096, "copy"), "28:392": ("6410", 6140, "copy"),
    "30:105": ("652 5", 6525, "copy"), "30:320": ("6620", 6610, "print"), "31:415": ("6885", 6865, "print"),
    "31:524": ("9614", 6914, "print"), "32:177": ("7051", 7015, "copy"), "32:261": ("7016", 7061, "copy"),
    "35:145": ("7807", 7808, "copy"), "35:245": ("8798", 7898, "print"),
}
# Numbers the print itself gives to more than one entry (seen in the scan; the entries differ): the
# second run of 3400-3999, which starts after 3999 at 18:25 and ends at 20:239, and these doubles.
SECOND_RUN = ("18:25", 3400, 3999)
PRINT_AGAIN = {"8:407": ["1767"], "12:5": ["2531"], "15:440": ["3487"], "26:518": ["5636"], "28:353": ["6123", "6123"]}
SCAN = {"site": "archive.org", "item": "tkar01_202105", "files": "tkar01 .. tkar35 (one per volume)",
        "leaf": "the print's page minus 1", "viewer": "https://archive.org/details/tkar01_202105/tkar<vv>/page/n<p-1>/mode/1up",
        "checked_by": "Claude, by eye, 2026-12-23: every page in print_check and print_again, and 18:23-29"}


# ---------------------------------------------------------------- pages and cuts (tested)

def text_pages(pages: list[dict]) -> tuple[list[dict], int]:
    """The pages with text, in print order (Shamela 4's page_id), and how many were empty."""
    ps = sorted(pages, key=lambda p: p["page_id"])
    kept = [p for p in ps if (p.get("body") or "").strip()]
    return kept, len(ps) - len(kept)


def vol(p: dict) -> int:
    return int(p["part"])


def marker(p: dict) -> str:
    return f'<page n="{vol(p)}:{p["page_num"]}"/>'


def body(p: dict) -> str:
    return p["body"].replace("\r", "\n")


def lines(pages: list[dict]):
    """(page index, offset, line) for every line of every page, in reading order."""
    for i, p in enumerate(pages):
        for m in re.finditer(r"[^\n]+", body(p)):
            yield i, m.start(), m[0]


def numbered(pages: list[dict]) -> list[dict]:
    """Every line that starts with a number: where it is, the number, and whether the book symbols'
    colon follows it."""
    out = []
    for i, off, line in lines(pages):
        m = NUMBER.match(line)
        if m:
            out.append({"page": i, "offset": off, "n": int(m[2].translate(TO_ASCII)),
                        "colon": bool(COLON.match(TAG.sub("", line[m.end():]))), "paren": bool(m[1]),
                        "hyphen": bool(m[4])})
    return out


def goes_on(cands: list[dict], k: int, n: int, run: int = RUN, colon: bool = True) -> bool:
    """Whether the numbered lines after cands[k] go on from n: n+1 .. n+run (each with the colon, if
    colon), among the next 2 * run numbered lines."""
    want = n + 1
    for c in cands[k + 1:k + 1 + 2 * run]:
        if c["n"] == want and (c["colon"] or not colon):
            want += 1
            if want > n + run:
                return True
    return False


def near(n: int, e: int) -> bool:
    """Whether n is e misprinted: as many digits, and one digit different or two neighbouring digits
    swapped."""
    a, b = str(n), str(e)
    if len(a) != len(b) or a == b:
        return False
    diff = [i for i in range(len(a)) if a[i] != b[i]]
    return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]]
                              and a[diff[1]] == b[diff[0]])


def misprint(cands: list[dict], k: int, last: int) -> int | None:
    """The number the sequence needs, if cands[k] (with the colon) is it misprinted: e is last + 1 or
    last + 2, the line's number is near e, and the next numbered line is e + 1, or is itself e + 1
    misprinted with e + 2 after it."""
    c = cands[k]
    if not c["colon"] or k + 1 >= len(cands):
        return None
    nxt = cands[k + 1]["n"]
    after = cands[k + 2]["n"] if k + 2 < len(cands) else None
    for e in (last + 1, last + 2):
        if near(c["n"], e) and nxt != e and (nxt == e + 1 or (near(nxt, e + 1) and nxt not in (last, e)
                                                                and after == e + 2)):
            return e
    return None


def chain(cands: list[dict], start: int) -> dict[int, tuple[str, int]]:
    """The numbered lines that are entries, from cands[start] on: index -> (how, number). how is 'next';
    'misprint' (the number is the one the sequence needs, see misprint); 'skip' (up to MAX_SKIP on, with
    the colon or with the next numbers going on from it); 'again' (the same number, with the colon); or
    'back' (a lower number, with the colon, the next RUN numbers going on from it)."""
    out, last = {}, cands[start]["n"] - 1
    for k in range(start, len(cands)):
        c, n = cands[k], cands[k]["n"]
        if n == last + 1:
            how, number = "next", n
        elif (m := misprint(cands, k, last)) is not None:
            how, number = "misprint", m
        elif last + 1 < n <= last + MAX_SKIP and (c["colon"] or goes_on(cands, k, n, 2, colon=False)):
            how, number = "skip", n
        elif n == last and c["colon"]:
            how, number = "again", n
        elif 10 < n < last and c["colon"] and goes_on(cands, k, n):
            how, number = "back", n
        else:
            continue
        out[k] = (how, number)
        last = number
    return out


def one_edit(a: str, b: str) -> bool:
    """Whether digit strings a and b differ by one digit added, dropped or changed, or two neighbouring
    digits swapped."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]]
                                  and a[diff[1]] == b[diff[0]])
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


GAP_NUMBER = re.compile(r"^\s*(?:" + TITLE_TAG + r"\s*)?\(?(" + DIGIT + r"(?:" + DIGIT + r"| (?=" + DIGIT + r")){0,6})\)?\s*-")


def in_gap(pages: list[dict], a: tuple[int, int], b: tuple[int, int], e: int) -> tuple[int, int, str, str] | None:
    """Where entry e starts, when the entries before and after it (at a and b) are found and e is not:
    the one line between them that starts with a number one slip from e (a digit added, dropped,
    changed or swapped, or a space inside it) and a hyphen; else the one place inside a line where e
    itself stands, outside a tag, after a space or a tag, followed by a hyphen or by the symbols' colon.
    (page, offset, how, the number as printed), or None."""
    starts, inside = [], []
    want = str(e)
    for i, off, line in lines(pages):
        if not a < (i, off) < b:
            continue
        m = GAP_NUMBER.match(line)
        if m:
            got = m[1].translate(TO_ASCII)
            if got.replace(" ", "") == want or one_edit(got, want):
                starts.append((i, off, "misprint", got))
        for h in re.finditer(r"(?<=[\s>])(" + DIGIT + r"{1,5})(?!" + DIGIT + ")", line):
            if (h[1].translate(TO_ASCII) == want and line.rfind("<", 0, h.start()) <= line.rfind(">", 0, h.start())
                    and (re.match(r"\s*-", line[h.end():]) or COLON.match(TAG.sub("", line[h.end():])))):
                inside.append((i, off + h.start(), "inside a line", want))
    return starts[0] if len(starts) == 1 else inside[0] if len(inside) == 1 and not starts else None


def fill_gaps(pages: list[dict], cands: list[dict], entries: dict[int, tuple[str, int]]) -> list[dict]:
    """The entries the chain did not find, where exactly one number is missing between two it found."""
    found = [(cands[k]["page"], cands[k]["offset"], n) for k, (_, n) in sorted(entries.items())]
    out = []
    for (pa, oa, na), (pb, ob, nb) in zip(found, found[1:]):
        if nb == na + 2:
            hit = in_gap(pages, (pa, oa), (pb, ob), na + 1)
            if hit:
                out.append({"page": hit[0], "offset": hit[1], "how": hit[2], "number": na + 1, "printed": hit[3]})
    return out


def best_start(cands: list[dict]) -> int:
    """The index of the first "1" whose line has the book symbols' colon, as do the next RUN numbers
    (the editor's introduction numbers its lists from 1 again and again, without that colon)."""
    for k, c in enumerate(cands):
        if c["n"] == 1 and c["colon"] and goes_on(cands, k, 1):
            return k
    raise ValueError("no line starts entry 1")


def entry_starts(pages: list[dict]) -> tuple[list[dict], dict]:
    """Every entry's start, in reading order: page, offset, how it was found, the number the sequence
    needs, and the number as printed; and what the numbering showed."""
    cands = numbered(pages)
    start = best_start(cands)
    entries = chain(cands, start)
    found = [{"page": cands[k]["page"], "offset": cands[k]["offset"], "how": how, "number": n,
              "printed": str(cands[k]["n"])} for k, (how, n) in entries.items()]
    gaps = fill_gaps(pages, cands, entries)
    out = sorted(found + gaps, key=lambda e: (e["page"], e["offset"]))
    hows = Counter(e["how"] for e in out)
    info = {"numbered_lines": len(cands), "entries": len(out), "first_entry": marker(pages[cands[start]["page"]]),
            "found_by": dict(hows),
            "numbers_go_back": [f"{e['number']} after {p['number']} at {marker(pages[e['page']])}"
                                for p, e in zip(out, out[1:]) if e["how"] == "back"],
            "numbers_not_in_sequence": [f"{e['printed']} for {e['number']} at {marker(pages[e['page']])}"
                                 for e in out if e["how"] == "misprint"],
            "inside_a_line": [f"{e['number']} at {marker(pages[e['page']])}" for e in out if e["how"] == "inside a line"],
            "forms": dict(Counter(("(n)" if cands[k]["paren"] else "n") + (" -" if cands[k]["hyphen"] else " no hyphen")
                                  for k in entries))}
    return out, info


def entry_place(e: dict, seen: Counter, second_run: bool = False) -> tuple[str, str, list[str]]:
    """The place, the number and the notes of an entry. The place is the number the sequence needs (the
    user's choice for this book); a number used again gets -2, -3. The number is the same, ASCII digits.
    PRINT_CHECK says, for a corrected number, what the copy and the print have."""
    n = str(e["number"])
    seen[n] += 1
    place = n if seen[n] == 1 else f"{n}-{seen[n]}"
    notes = []
    if seen[n] > 1:
        notes.append(f"second run of {SECOND_RUN[1]}-{SECOND_RUN[2]} in the print" if second_run
                     else "number used again in the print")
    if e["how"] == "misprint":
        typed, _, who = e["check"]
        notes.append(f"number corrected: the copy types {typed}; the print has {n}" if who == "copy"
                     else f"number corrected: the print has {typed}, a misprint")
    if e["how"] == "inside a line":
        notes.append("inside a line")
    return place, n, notes


def checked(pages: list[dict], starts: list[dict]) -> None:
    """Stops unless the numbers found differently from the sequence are those checked against the print:
    the corrected ones (PRINT_CHECK: page, the number as typed, the number needed), the numbers used again
    (PRINT_AGAIN) and where the numbers go back (SECOND_RUN). Adds e["check"] to each corrected entry."""
    check, again = PRINT_CHECK, PRINT_AGAIN
    found, used, back = {}, {}, []
    for e in starts:
        pg = marker(pages[e["page"]])[9:-3]
        if e["how"] == "misprint":
            found[pg] = (e["printed"], e["number"])
            e["check"] = check.get(pg, (e["printed"], e["number"], "?"))
        elif e["how"] == "again":
            used.setdefault(pg, []).append(str(e["number"]))
        elif e["how"] == "back":
            back.append((pg, e["number"]))
    want = {pg: (typed, n) for pg, (typed, n, _) in check.items()}
    errors = []
    if found != want:
        errors.append(f"corrected numbers {sorted(set(found.items()) ^ set(want.items()))[:6]} differ from those "
                      "checked against the print")
    if used != again:
        errors.append(f"numbers used again {used} are not those checked against the print {again}")
    if back != ([SECOND_RUN[:2]] if SECOND_RUN else []):
        errors.append(f"the numbers go back at {back}, not only at {SECOND_RUN and SECOND_RUN[:2]}")
    if errors:
        raise SystemExit("; ".join(errors) + ": nothing written (check the print's scan, then PRINT_CHECK)")


def separator(line: str) -> bool:
    """A line of bullets alone (the copy's separator, "* * *"): it starts no record."""
    return not re.sub("[\u2022*\\s]", "", TAG.sub("", line))


def inside_headings(pages: list[dict]) -> set[tuple[int, int]]:
    """The line starts inside a heading tag opened on an earlier line (its <span> not yet closed)."""
    out, depth = set(), 0
    for i, off, line in lines(pages):
        if depth:
            out.add((i, off))
        for t in re.finditer(r"<span[^>]*>|</span>", line):
            depth = max(0, depth + (1 if t[0] != "</span>" else -1))
    return out


def cuts(pages: list[dict]) -> tuple[list[dict], dict]:
    """One cut per record (page index, offset, kind, place, number, notes), in reading order; and what
    the numbering showed."""
    starts, info = entry_starts(pages)
    checked(pages, starts)
    at = {(e["page"], e["offset"]): (k, e) for k, e in enumerate(starts)}
    run_from = next((k for k, e in enumerate(starts) if e["how"] == "back"), len(starts))
    run_to = next((k for k in range(run_from, len(starts)) if SECOND_RUN and starts[k]["number"] == SECOND_RUN[2]),
                  len(starts))
    first = (starts[0]["page"], starts[0]["offset"])
    events = sorted(set(at) | {(i, off) for i, off, _ in lines(pages)})
    text = {(i, off): line for i, off, line in lines(pages)}
    held = inside_headings(pages)
    out: list[dict] = []
    seen: Counter = Counter()
    heads: Counter = Counter()
    last_entry, refs_after = "0", 0
    for i, off in events:
        p, line = pages[i], text.get((i, off), "")
        if off == 0 and (i == 0 or vol(pages[i - 1]) != vol(p)) and (i, 0) not in at and not LEAD_TITLE.match(line):
            out.append({"page": i, "offset": 0, "kind": "vol", "place": f"vol:{vol(p)}", "number": "", "notes": []})
        if (i, off) in at:
            k, e = at[(i, off)]
            place, n, notes = entry_place(e, seen, run_from <= k <= run_to)
            last_entry, refs_after = place, 0
            out.append({"page": i, "offset": off, "kind": "entry", "place": place, "number": n, "notes": notes})
        elif (i, off) > first and BULLET.match(line) and (i, off) not in held and not separator(line):
            refs_after += 1
            out.append({"page": i, "offset": off, "kind": "ref", "place": f"ref:{last_entry}:{refs_after}",
                        "number": "", "notes": []})
        elif LEAD_TITLE.match(line):
            key = f"{vol(p)}:{p['page_num']}"
            heads[key] += 1
            out.append({"page": i, "offset": off, "kind": "head",
                        "place": f"head:{key}" + ("" if heads[key] == 1 else f"-{heads[key]}"), "number": "", "notes": []})
    return out, info


def segments(pages: list[dict], cs: list[dict]) -> list[dict]:
    """The records in reading order: each cut's text up to the next cut, the page markers in it. A cut
    at a page's first line takes the page's marker with it."""
    full = [marker(p) + body(p) for p in pages]
    if not cs or (cs[0]["page"], cs[0]["offset"]) != (0, 0):
        raise ValueError("the first page does not start a record")

    def pos(i: int, off: int) -> int:
        return 0 if off == 0 else len(marker(pages[i])) + off

    out = []
    for k, c in enumerate(cs):
        i, off = c["page"], c["offset"]
        j, off2 = (cs[k + 1]["page"], cs[k + 1]["offset"]) if k + 1 < len(cs) else (len(pages) - 1, None)
        end = None if off2 is None else pos(j, off2)
        text = full[i][pos(i, off):end] if i == j else full[i][pos(i, off):] + "".join(full[i + 1:j]) + full[j][:end]
        out.append({**c, "text": text, "volume": vol(pages[i])})
    return out


def record_pages(records: list[dict]) -> list[tuple[str, str]]:
    """(first page, last page) of each record: the page it starts on, and the last page marker in it."""
    out, current = [], ""
    for r in records:
        marks = re.findall(r'<page n="([^"<>]*)"/>', r["text"])
        first = marks[0] if marks and r["text"].startswith("<page ") else current
        if marks:
            current = marks[-1]
        out.append((first, current))
    return out


def editor_records(pages: list[dict]) -> dict[str, list[tuple[str, str]]]:
    """vol-NN-editor.md: the footnotes of each page that has them, as Shamela gives them (CR as LF)."""
    out: dict[str, list[tuple[str, str]]] = {}
    for p in pages:
        f = p.get("footnotes") or ""
        if f.strip():
            out.setdefault(f"vol-{vol(p):02d}-editor.md", []).append((f"editor:{vol(p)}:{p['page_num']}",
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
    want = {k: [(pl, t) for pl, t in v] for k, v in editor_records(pages).items()}
    if {n: texts[n] for n in texts if n.endswith("-editor.md")} != want:
        errors.append("the editor records are not the pages' footnotes")
    places = [pl for recs in texts.values() for pl, _ in recs]
    if len(set(places)) != len(places):
        errors.append("a place is used twice")
    for n, c in contents.items():
        if write_records(texts[n]) != c:
            errors.append(f"{n}: reading and writing it again does not give the same text")
    return errors


def page_gaps(pages: list[dict]) -> dict[str, list[int]]:
    """Printed pages the copy skips between a volume's first and last page."""
    out: dict[str, list[int]] = {}
    for a, b in zip(pages, pages[1:]):
        if vol(a) == vol(b) and b["page_num"] > a["page_num"] + 1:
            out.setdefault(str(vol(a)), []).extend(range(a["page_num"] + 1, b["page_num"]))
    return out


def ranges(numbers: list[int]) -> list[str]:
    out, run = [], []
    for n in sorted(numbers):
        if run and n == run[-1] + 1:
            run.append(n)
        else:
            if run:
                out.append(str(run[0]) if len(run) == 1 else f"{run[0]}-{run[-1]}")
            run = [n]
    if run:
        out.append(str(run[0]) if len(run) == 1 else f"{run[0]}-{run[-1]}")
    return out


# ---------------------------------------------------------------- corrections (as r01 and r05)

def corrections_path(out_dir: Path) -> Path:
    return out_dir.parent / "corrections.csv"


def stored_records(out_dir: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for f in sorted(out_dir.glob("vol-*.md")):
        if re.fullmatch(r"vol-\d\d\.md", f.name):
            out.update(read_records(f.read_text(encoding="utf-8")))
    return out


def with_corrections(out_dir: Path, records: list[tuple[str, str]], replace: bool, counts: Counter) -> list[tuple[str, str]]:
    """The import's records, each record the corrections list names taken from data/text. Stops if the
    list names a record either side lacks, or (without replace) if data/text differs elsewhere."""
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


def build(raw_pages: list[dict], out_dir: Path, replace: bool, counts: Counter) -> tuple[dict[str, bytes], dict]:
    pages, empty = text_pages(raw_pages)
    cs, info = cuts(pages)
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
    numbers = {int(r["number"]) for r in entries}
    bodies = "".join(p["body"] for p in pages)
    notes = "".join(p.get("footnotes") or "" for p in pages)
    again = sorted({int(r["number"]) for r in entries if "-" in r["place"]})
    notes_count = Counter(n.split(":")[0] if n.startswith("number corrected") else n
                          for r in records for n in r["notes"])
    facts = {
        "pages": len(pages), "empty_pages": empty, "volumes": len({vol(p) for p in pages}),
        "pages_by_volume": dict(Counter(str(vol(p)) for p in pages)),
        "pages_the_copy_skips": {v: ranges(g) for v, g in page_gaps(pages).items()},
        "records": dict(sorted(kinds.items())),
        "records_by_file": {n: len(r) for n, r in sorted(files.items()) if not n.endswith("-editor.md")},
        "entries_numbered": len(entries), "highest_number": max(numbers),
        "numbers_used_again": ranges(again),
        "notes": dict(sorted(notes_count.items())),
        "numbers_missing": ranges([n for n in range(1, max(numbers) + 1) if n not in numbers]),
        "numbering": info,
        "editor_pages": sum(len(v) for k, v in files.items() if k.endswith("-editor.md")),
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
            "title": "Tahdhib al-Kamal fi Asma' al-Rijal",
            "author": "al-Mizzi (d. 742 AH)",
            "editor": "Bashshar 'Awwad Ma'ruf",
            "publisher": "Mu'assasat al-Risala, Beirut",
            "printing": "1st, 1400-1413 AH / 1980-1992", "pages": "35 volumes",
            "cite_as": "al-Mizzi, Tahdhib al-Kamal, ed. Bashshar 'Awwad Ma'ruf (Beirut: Mu'assasat al-Risala, "
                       "1400-1413 AH), <page>, no. <number>",
            "decided_by": "omer-Iqbal", "decided_on": "2026-12-23",
        },
        "copy": {
            "id": COPY, "source": "Shamela 4 (Hugging Face dataset)", "dataset": pin["dataset"],
            "revision": pin["revision"], "file": pin["path"], "sha256": pin["sha256"],
            "what": "Shamela 4 book 1716 (= Shamela 3722): the print's text with its vowel marks, its pages, and the "
                    "editor's footnotes of each page (the body cites them as (N))",
        },
        "text": {
            "changed": ["<page n=\"V:P\"/> where each page starts", "Shamela's line break (CR) written as LF",
                        "the record headings ## <place>", "the editor's footnotes in vol-NN-editor.md, one record per "
                        "page (editor:V:P)"],
            "records": "vol:<v>, head:<v>:<p>, entries <n> (a number printed again: <n>-2), ref:<p>:<k>; "
                       "editor:<v>:<p> (the footnotes)",
        },
        "keys": {
            "rule": "the place of an entry is Bashshar's number as the sequence needs it (the number between the "
                    "entries before and after it); a number the print gives to a second entry: <n>-2, -3",
            "corrected": "where the copy or the print gives another number, the key is the number the sequence "
                         "needs, the text keeps what the copy typed, and the note says what the copy and the print "
                         "have; the app shows it (the user: show that it differs from the print and was corrected)",
            "decided_by": "omer-Iqbal", "decided_on": "2026-12-23",
        },
        "print_check": {
            "scan": SCAN,
            "typed_differently_in_the_copy": {pg: {"copy": t, "print": n} for pg, (t, n, w) in PRINT_CHECK.items()
                                              if w == "copy"},
            "misprinted_in_the_print": {pg: {"print": t, "sequence": n} for pg, (t, n, w) in PRINT_CHECK.items()
                                        if w == "print"},
            "second_run": {"from": SECOND_RUN[0], "numbers": f"{SECOND_RUN[1]}-{SECOND_RUN[2]}",
                           "what": "after 3999 at 18:23 the print starts again at 3400 (18:25); 4000 follows the "
                                   "second 3999 (20:239-240); every entry of the second run differs from the first's"},
            "used_again": {pg: ns for pg, ns in PRINT_AGAIN.items()},
            "used_again_marks": "the print marks them 1767 (alif), 3487 (mukarrar), 5636 (ba), 6123 (ba, jim); 2531 "
                                "is unmarked; each pair names two different narrators",
            "no_entry": {"2084": "the print has no 2084: vol. 9 ends with 2083 (p. 536), vol. 10 starts with 2085"},
        },
        "facts": facts,
        "other_copies": {
            "openiti-JK000144": "OpenITI's typing for al-Jami' al-Kabir: the same print's pages, no vowel marks, no "
                                "footnote text, few entry numbers",
        },
    }


def write_report(facts: dict, status: str, counts: Counter, path: Path) -> None:
    L = [f"# r09 Tahdhib al-Kamal import (v{VERSION})", "",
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
    report = REPORTS_DIR / "r09_kamal_import.md"
    write_report(facts, status, counts, report)
    print(f"{EDITION_ID}: {facts['records']} records, {facts['entries_numbered']} numbered entries; folder {status}")
    print(f"report: {report.relative_to(PROJECT_ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
