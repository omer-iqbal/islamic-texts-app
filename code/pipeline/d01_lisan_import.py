"""d01 - Lisan al-'Arab: the Dar Sadir text cut into root entries, as files (no database yet).

Step 1 of the Lisan import (code/docs/arabic-dictionary-sources.md). The user's decisions
(2026-12-20):
  - the edition is Dar Sadir, Beirut, 3rd printing 1414 AH, 15 volumes (edition id sadir-1414);
    Bulaq may come later as a second edition the reader can switch to;
  - each entry records its volume and page in this edition, so a scholar can cite it;
  - the text is Shamela 4's copy (book 1462 = Shamela 1687) as it is: vowelled, the print's pages,
    the editors' footnotes apart. OpenITI's copy of the same typing (Shamela0001687, unvowelled)
    is a second witness to where the entries start.

Where an entry starts. Lisan opens each root on a new line with the root and a colon. The script
cuts there when:
    both        Shamela's line starts with a word of 2-6 letters and a colon, and OpenITI tags an
                entry with those letters on the same page; and the root keeps the book's order
                (its last letter is the chapter's, its first letter the section's) among the other
                headings both copies give (the longest run in order);
    both-out    both copies give it and it is out of that order, but written bare, as Lisan writes
                its roots (listed);
    shamela     only Shamela, written bare (no vowel marks), and in order between its neighbours;
    openiti     only OpenITI tags it, and a line of that page starts with those letters.
In the last chapter (alif layyina, particles), which keeps no root order, both copies must agree.
Not cut (each listed with its reason): a vowelled word in one copy only, which is how Lisan writes
"qala:" and a speaker's name before his words; anything out of order in one copy only; anything
before the first entry. Cut entries that break the order inside their section (by the middle
letters) are marked order=breaks for review.

Records, each cut at the start of a line:
    <root>          an entry: the root's letters as printed, in Buckwalter (hamza seat kept,
                    doubled roots in full); a repeated heading gets -2, -3
    head:<v>:<p>    one of the copy's own headings (chapter, section, the letter articles), up to the
                    next record; head:<v>:<p>-2 when a page has several
    vol:<v>         a volume's opening, up to its first record
    editor:<v>:<p>  the editors' footnotes of one page, as Shamela gives them

Added, and nothing else: <page n="V:P"/> where each page starts (n="V:" for the four pages the
source leaves unnumbered), and the record headings. Shamela's line break (CR) is written as LF.
The script proves, by reading its files back, that the records with the page markers removed give
the pages' text in order, character for character, and that the editor records give the
footnotes; it stops if not.

Keys: the full key is lisan:<root>:sadir-1414 (book:place:edition, reviewed-edits.md). The spelling
of <root> becomes permanent only when the entries go into the database (step 2).

Usage (from the project root)
    python code/pipeline/d01_lisan_import.py

Writes (generated, not committed)
    output/dictionaries/text/lisan/sadir-1414/vol-NN.md, vol-NN-editor.md
    output/dictionaries/text/lisan/sadir-1414/entries.csv     one row per record: place, kind, root,
                                                              how it was found, first and last page
    output/dictionaries/text/lisan/sadir-1414/not_cut.csv     heading-like lines not cut, and why
    output/reports/d01_lisan_import.md, .json                 counts and keys only, never text
"""

from __future__ import annotations

import bisect
import csv
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arabic import BUCKWALTER  # noqa: E402
from common import PROJECT_ROOT, RAW_DIR, REPORTS_DIR, utf8_console  # noqa: E402
from hc_import import read_records, vol_label, write_records  # noqa: E402

VERSION = "0.1"
SCRIPT = "d01_lisan_import.py"
BOOK = "lisan"
EDITION = {
    "id": "sadir-1414",
    "book": BOOK,
    "title": "Lisan al-'Arab",
    "author": "Ibn Manzur (Muhammad b. Mukarram, d. 711 AH)",
    "publisher": "Dar Sadir",
    "place": "Beirut",
    "printing": "3rd",
    "year": "1414 AH",
    "volumes": 15,
    "notes": "footnotes by al-Yaziji and a group of linguists",
    "copy": "Shamela 4, book 1462 (Shamela 1687); its card: numbering as the print",
}
SRC = RAW_DIR / "dictionaries" / "lisan"
SHAMELA = SRC / "shamela4" / "1462"
OPENITI = SRC / "openiti" / "0711IbnManzurIfriqi.LisanCarab.Shamela0001687-ara1.mARkdown"
JK = SRC / "openiti" / "0711IbnManzurIfriqi.LisanCarab.JK000880-ara1"     # another typing of Dar Sadir
OUT_DIR = PROJECT_ROOT / "output" / "dictionaries" / "text" / BOOK / EDITION["id"]

LET = "\u0621-\u063A\u0641-\u064A"
MARKS = "\u0640\u064B-\u0652\u0670"
HEAD = re.compile(f"(?:^|(?<=[\r\n]))[ \t]*(\\.[ \t]*)?([{LET}][{LET}{MARKS}]*)[ \t]*:")
NOT_LETTER = re.compile(f"[^{LET}]")
TITLE = re.compile(r"<span data-type=['\"]title['\"] id=toc-(\d+)>")
PAGE_MARK = re.compile(r'<page n="[^"<>]*"/>')
OI_PAGE = re.compile(r"PageV(\d+)P(\d+)")
OI_ENTRY = re.compile(f"^### \\$ ?[ \t]*([{LET}]+)", re.M)
OI_HEADER_END = "#META#Header#End#"
MIN_LETTERS, MAX_LETTERS = 2, 6

ALIF = "\u0627"
HAMZAS = "\u0621\u0623\u0625\u0622\u0624\u0626"
WEAK_END = "\u0627\u0648\u064A\u0649"          # alif, waw, ya, alif maqsura: the last chapter
ALPHABET = ("\u0621\u0628\u062A\u062B\u062C\u062D\u062E\u062F\u0630\u0631\u0632\u0633\u0634\u0635"
            "\u0636\u0637\u0638\u0639\u063A\u0641\u0642\u0643\u0644\u0645\u0646\u0647\u0648\u064A")
WEAK_RANK = ALPHABET.index("\u0648")
TO_BW = {chr(cp): a for a, cp in BUCKWALTER.items()} | {"\u0622": "|"}   # QAC writes alif madda as A + ^
RANK = {"entry": 0, "head": 1, "volume": 2}     # two cuts on one line: the entry keeps it
FIELDS = ["seq", "place", "kind", "root_bw", "vowelled", "found_by", "order", "vol", "page", "last_vol",
          "last_page", "file", "merged_into"]
NOT_CUT_FIELDS = ["vol", "page", "root_bw", "vowelled", "in_openiti", "reason"]
CUT = {"both", "both-out", "shamela", "openiti"}


# ---------------------------------------------------------------- letters and order (tested)

def letters(s: str) -> str:
    """The Arabic letters of s: vowel marks, tatweel and anything else left out."""
    return NOT_LETTER.sub("", s)


def bw(s: str) -> str:
    return "".join(TO_BW.get(c, f"<U+{ord(c):04X}>") for c in s)


def rank(c: str, last: bool) -> int:
    """A letter's place in the alphabet as Lisan orders its chapters (last letter) and sections
    (first letter). Every hamza seat is hamza; a final alif, waw, ya or alif maqsura is the one weak
    chapter; ta marbuta is ta."""
    if c in HAMZAS or (c == ALIF and not last):
        return 0
    if last and c in WEAK_END:
        return WEAK_RANK
    if c == "\u0629":
        c = "\u062A"
    return ALPHABET.index(c) if c in ALPHABET else len(ALPHABET)


def order_key(root: str) -> tuple[int, int]:
    return rank(root[-1], True), rank(root[0], False)


def full_key(root: str) -> tuple[int, ...]:
    """Chapter, section, then the middle letters: the book's order inside a section."""
    return order_key(root) + tuple(rank(c, False) for c in root[1:-1])


def longest_in_order(keys: list[tuple[int, int]]) -> set[int]:
    """Indexes of the longest non-decreasing run (not necessarily adjacent), the earliest on ties."""
    tails: list[tuple[int, int]] = []
    tail_at: list[int] = []
    prev = [-1] * len(keys)
    for j, k in enumerate(keys):
        p = bisect.bisect_right(tails, k)
        if p == len(tails):
            tails.append(k)
            tail_at.append(j)
        else:
            tails[p] = k
            tail_at[p] = j
        prev[j] = tail_at[p - 1] if p else -1
    keep, j = set(), tail_at[-1] if tail_at else -1
    while j >= 0:
        keep.add(j)
        j = prev[j]
    return keep


# ---------------------------------------------------------------- the copies (tested)

def page_label(p: dict) -> str:
    return f"{p['part']}:{'' if p['page_num'] is None else p['page_num']}"


def marker(p: dict) -> str:
    return f'<page n="{page_label(p)}"/>'


@dataclass
class Cand:
    i: int            # page index
    off: int          # start of the line in the page's body
    root: str         # letters before the colon
    vowelled: bool
    in_openiti: bool = False
    alif: bool = False
    decision: str = ""


def candidates(pages: list[dict]) -> list[Cand]:
    """Every line that starts with a word of 2-6 letters (marks allowed) and a colon. Some lines start
    with the full stop that ends the line before (". root:"): the cut is then after it, so the stop
    stays with the sentence it ends."""
    out = []
    for i, p in enumerate(pages):
        for m in HEAD.finditer(p["body"]):
            root = letters(m[2])
            if MIN_LETTERS <= len(root) <= MAX_LETTERS:
                out.append(Cand(i, m.start(2) if m[1] else m.start(), root, m[2] != root))
    return out


def openiti_entries(text: str) -> list[tuple[str, int | None, str]]:
    """(volume, page, letters) of each entry OpenITI tags '### $'. An OpenITI page marker closes its
    page, so an entry is on the page of the next marker."""
    body = text.split(OI_HEADER_END, 1)[-1]
    marks = [(m.start(), str(int(m[1])), int(m[2])) for m in OI_PAGE.finditer(body)]
    at = [m[0] for m in marks]
    out = []
    for m in OI_ENTRY.finditer(body):
        k = bisect.bisect_left(at, m.start())
        out.append((marks[k][1], marks[k][2], m[1]) if k < len(marks) else ("", None, m[1]))
    return out


def openiti_page_letters(text: str) -> dict[tuple[str, int], int]:
    """Letters on each page of an OpenITI copy (its marker closes the page)."""
    body = text.split(OI_HEADER_END, 1)[-1]
    out, last = {}, 0
    for m in OI_PAGE.finditer(body):
        out[(str(int(m[1])), int(m[2]))] = len(letters(body[last:m.start()]))
        last = m.end()
    return out


def copy_gaps(pages: list[dict], witness: dict[tuple[str, int], int]) -> list[dict]:
    """Where the copy's page numbers skip inside a volume: the letters on the copy's two pages either
    side, and the witness's letters on the same pages and on the ones skipped. Similar sums mean the
    copy only lost a page marker; a smaller sum means text is missing from the copy."""
    out = []
    for a, b in zip(pages, pages[1:]):
        if a["part"] != b["part"] or a["page_num"] is None or b["page_num"] is None:
            continue
        if b["page_num"] == a["page_num"] + 1:
            continue
        v, skipped = a["part"], list(range(a["page_num"] + 1, b["page_num"]))
        ours = len(letters(a["body"])) + len(letters(b["body"]))
        theirs = [witness.get((v, n)) for n in [a["page_num"], *skipped, b["page_num"]]]
        out.append({"vol": v, "skipped": skipped, "copy_letters": ours,
                    "witness_letters": sum(x or 0 for x in theirs), "witness_has_pages": all(x is not None for x in theirs)})
    return out


def mark_openiti(pages: list[dict], cands: list[Cand],
                 tags: list[tuple[str, int | None, str]]) -> list[tuple[str, int | None, str]]:
    """Sets in_openiti on candidates OpenITI tags on the same page; returns the tags left over."""
    left = Counter(tags)
    for c in cands:
        k = (pages[c.i]["part"], pages[c.i]["page_num"], c.root)
        if left[k]:
            c.in_openiti = True
            left[k] -= 1
    out = []
    for t in tags:
        if left[t] > 0:
            out.append(t)
            left[t] -= 1
    return out


def chapters(pages: list[dict], toc: dict[int, dict]) -> list[tuple[int, int, str]]:
    """(page index, offset, letters) of each top-level heading of the copy's table of contents."""
    out = []
    for i, p in enumerate(pages):
        for m in TITLE.finditer(p["body"]):
            t = toc.get(int(m[1]))
            if t and t.get("parent_id") is None:
                out.append((i, m.start(), letters(t["title_text"])))
    return out


def decide(cands: list[Cand], alif_at: tuple[int, int] | None) -> None:
    """Sets each candidate's decision: a found_by value (cut) or a reason (not cut)."""
    for c in cands:
        c.alif = alif_at is not None and (c.i, c.off) >= alif_at
    anchors = [c for c in cands if c.in_openiti and not c.alif]
    in_order = longest_in_order([order_key(c.root) for c in anchors])
    kept = [c for j, c in enumerate(anchors) if j in in_order]
    kept_at = [(c.i, c.off) for c in kept]
    for c in cands:
        if c.alif:
            c.decision = "both" if c.in_openiti else "one copy, last chapter"
            continue
        n = bisect.bisect_left(kept_at, (c.i, c.off))
        on = n < len(kept_at) and kept_at[n] == (c.i, c.off)
        if not on and n == 0:
            c.decision = "before the first entry"
        elif on:
            c.decision = "both"
        elif c.in_openiti:
            c.decision = "out of order, vowelled" if c.vowelled else "both-out"
        elif c.vowelled:
            c.decision = "one copy, vowelled"
        else:
            lo = order_key(kept[n - 1].root)
            hi = order_key(kept[n].root) if n < len(kept) else (len(ALPHABET), len(ALPHABET))
            c.decision = "shamela" if lo <= order_key(c.root) <= hi else "one copy, out of order"


def order_breaks(cands: list[Cand]) -> set[int]:
    """Indexes (into cands) of cut entries outside the last chapter that break the order inside their
    section while the entries either side of them keep it: listed for review, still cut."""
    cut = [n for n, c in enumerate(cands) if c.decision in CUT and not c.alif]
    out = set()
    for a, n, z in zip(cut, cut[1:], cut[2:]):
        ka, kn, kz = (full_key(cands[k].root) for k in (a, n, z))
        if ka[:2] == kn[:2] == kz[:2] and ka <= kz and not ka <= kn <= kz:
            out.add(n)
    return out


def find_line(page: dict, root: str) -> int | None:
    """Start of the first line of the page whose first word's letters are root."""
    for m in re.finditer(r"[^\r\n]+", page["body"]):
        w = re.match(f"[ \t]*([{LET}{MARKS}]+)", m[0])
        if w and letters(w[1]) == root:
            return m.start()
    return None


def openiti_only(pages: list[dict], left: list[tuple[str, int | None, str]],
                 taken: set[tuple[int, int]]) -> tuple[list[Cand], list[tuple[str, int | None, str]]]:
    """Cuts for entries only OpenITI tags, where a line of that page starts with the word."""
    where = {(p["part"], p["page_num"]): i for i, p in enumerate(pages)}
    found, missing = [], []
    for v, pg, root in left:
        i = where.get((v, pg))
        off = find_line(pages[i], root) if i is not None else None
        if off is None or (i, off) in taken:
            missing.append((v, pg, root))
        else:
            found.append(Cand(i, off, root, False, True, False, "openiti"))
            taken.add((i, off))
    return found, missing


# ---------------------------------------------------------------- records (tested)

def heading_cuts(pages: list[dict]) -> list[tuple[int, int, str, str]]:
    out = []
    for i, p in enumerate(pages):
        for n, m in enumerate(TITLE.finditer(p["body"]), 1):
            off = max(p["body"].rfind("\r", 0, m.start()), p["body"].rfind("\n", 0, m.start())) + 1
            out.append((i, off, "head", f"head:{page_label(p)}" + (f"-{n}" if n > 1 else "")))
    return out


def volume_cuts(pages: list[dict]) -> list[tuple[int, int, str, str]]:
    return [(i, 0, "volume", f"vol:{p['part']}") for i, p in enumerate(pages)
            if i == 0 or p["part"] != pages[i - 1]["part"]]


def entry_cuts(cands: list[Cand]) -> list[tuple[int, int, str, str]]:
    """(page index, offset, 'entry', place); a repeated root gets -2, -3."""
    seen: Counter = Counter()
    out = []
    for c in sorted((c for c in cands if c.decision in CUT), key=lambda c: (c.i, c.off)):
        key = bw(c.root)
        seen[key] += 1
        out.append((c.i, c.off, "entry", key if seen[key] == 1 else f"{key}-{seen[key]}"))
    return out


def merge_cuts(cuts: list[tuple[int, int, str, str]]) -> tuple[list[tuple[int, int, str, str]], dict[str, str]]:
    """One cut per line, in print order: the entry keeps a line it shares with a heading, and a
    volume's opening needs no record when a record starts on its first line."""
    best: dict[tuple[int, int], tuple[int, int, str, str]] = {}
    merged = {}
    for c in cuts:
        k = (c[0], c[1])
        if k not in best:
            best[k] = c
            continue
        keep, drop = (best[k], c) if RANK[best[k][2]] <= RANK[c[2]] else (c, best[k])
        best[k] = keep
        if drop[2] != "volume":
            merged[drop[3]] = keep[3]
    return [best[k] for k in sorted(best)], merged


def segments(pages: list[dict], cuts: list[tuple[int, int, str, str]]) -> list[tuple[str, int, str]]:
    """(place, page index where it starts, text). Each page's text is its marker and its body (CR as
    LF); a cut at a page's first line takes the page's marker with it."""
    full = [marker(p) + p["body"].replace("\r", "\n") for p in pages]
    cs = ([(0, 0, "volume", "intro")] if not cuts or (cuts[0][0], cuts[0][1]) != (0, 0) else []) + cuts

    def pos(i: int, off: int) -> int:
        return 0 if off == 0 else len(marker(pages[i])) + off

    out = []
    for k, (i, off, _kind, place) in enumerate(cs):
        j, off2 = (cs[k + 1][0], cs[k + 1][1]) if k + 1 < len(cs) else (len(pages) - 1, None)
        end = None if off2 is None else pos(j, off2)
        text = full[i][pos(i, off):end] if i == j else full[i][pos(i, off):] + "".join(full[i + 1:j]) + full[j][:end]
        out.append((place, i, text))
    return out


def prove(pages: list[dict], files: list[tuple[str, str]], editor_files: list[tuple[str, str]]) -> list[str]:
    """Problems, if the files do not give the pages back."""
    errors = []
    records = [r for _, content in files for r in read_records(content)]
    text = "".join(t for _, t in records)
    if PAGE_MARK.sub("", text) != "".join(p["body"].replace("\r", "\n") for p in pages):
        errors.append("the records without the page markers are not the pages' text")
    if PAGE_MARK.findall(text) != [marker(p) for p in pages]:
        errors.append("the page markers are not the pages in order")
    places = [pl for pl, _ in records]
    if len(set(places)) != len(places):
        errors.append("a place is used twice")
    ed = [r for _, content in editor_files for r in read_records(content)]
    want = [(f"editor:{page_label(p)}", p["footnotes"].replace("\r", "\n"))
            for p in pages if (p.get("footnotes") or "").strip()]
    if ed != want:
        errors.append("the editor records are not the pages' footnotes")
    for name, content in files + editor_files:
        if write_records(read_records(content)) != content:
            errors.append(f"{name}: reading and writing again does not give the same text")
    return errors


def last_page(text: str, first: str) -> str:
    marks = PAGE_MARK.findall(text)
    return marks[-1][9:-3] if marks else first


# ---------------------------------------------------------------- the import

def load_pages() -> tuple[list[dict], int]:
    raw = [json.loads(x) for x in open(SHAMELA / "pages.jsonl", encoding="utf-8") if x.strip()]
    ps = sorted(raw, key=lambda p: p["page_id"])
    kept = [p for p in ps if (p.get("body") or "").strip()]
    return kept, len(ps) - len(kept)


def run() -> dict:
    pages, empty = load_pages()
    toc = {t["shamela_title_id"]: t for t in (json.loads(x) for x in open(SHAMELA / "toc.jsonl", encoding="utf-8"))}
    tags = openiti_entries(OPENITI.read_text(encoding="utf-8"))
    cands = candidates(pages)
    left = mark_openiti(pages, cands, tags)
    alif = [(i, off) for i, off, t in chapters(pages, toc) if t == ALIF]
    decide(cands, alif[0] if alif else None)
    extra, missing = openiti_only(pages, left, {(c.i, c.off) for c in cands if c.decision in CUT})
    cands = sorted(cands + extra, key=lambda c: (c.i, c.off))
    breaks = {id(cands[n]) for n in order_breaks(cands)}
    ecuts = entry_cuts(cands)
    cuts, merged = merge_cuts(ecuts + heading_cuts(pages) + volume_cuts(pages))
    segs = segments(pages, cuts)
    by_cut = {(c.i, c.off): c for c in cands if c.decision in CUT}
    kind_of = {pl: kind for _i, _o, kind, pl in cuts}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for f in OUT_DIR.glob("*"):
        f.unlink()
    order: dict[str, int] = {}
    for p in pages:
        order.setdefault(p["part"], len(order))
    by_file: dict[str, list[tuple[str, str]]] = {}
    rows = []
    cut_at = {pl: (i, off) for i, off, _k, pl in cuts}
    for seq, (place, i, text) in enumerate(segs, 1):
        p = pages[i]
        name = vol_label(p["part"], order[p["part"]]) + ".md"
        by_file.setdefault(name, []).append((place, text))
        c = by_cut.get(cut_at.get(place, (-1, -1)))
        last = last_page(text, page_label(p))
        rows.append({"seq": seq, "place": place, "kind": kind_of.get(place, "volume"),
                     "root_bw": bw(c.root) if c else "", "vowelled": int(c.vowelled) if c else "",
                     "found_by": c.decision if c else "",
                     "order": ("breaks" if id(c) in breaks else "") if c else "", "vol": p["part"],
                     "page": p["page_num"] or "", "last_vol": last.split(":")[0], "last_page": last.split(":")[1],
                     "file": name, "merged_into": ""})
    for place, kept in merged.items():
        rows.append({**{f: "" for f in FIELDS}, "place": place, "kind": "head", "merged_into": kept})
    ed_files: dict[str, list[tuple[str, str]]] = {}
    for p in pages:
        if (p.get("footnotes") or "").strip():
            name = vol_label(p["part"], order[p["part"]]) + "-editor.md"
            ed_files.setdefault(name, []).append((f"editor:{page_label(p)}", p["footnotes"].replace("\r", "\n")))
    for name, recs in {**by_file, **ed_files}.items():
        (OUT_DIR / name).write_bytes(write_records(recs).encode("utf-8"))
    with open(OUT_DIR / "entries.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    not_cut = [c for c in cands if c.decision not in CUT]
    with open(OUT_DIR / "not_cut.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, NOT_CUT_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows({"vol": pages[c.i]["part"], "page": pages[c.i]["page_num"] or "", "root_bw": bw(c.root),
                     "vowelled": int(c.vowelled), "in_openiti": int(c.in_openiti), "reason": c.decision}
                    for c in not_cut)

    def back(names):
        return [(nm, (OUT_DIR / nm).read_bytes().decode("utf-8")) for nm in names]
    errors = prove(pages, back(by_file), back(ed_files))

    entries = [r for r in rows if r["kind"] == "entry"]
    roots = Counter(r["root_bw"] for r in entries)
    gaps = copy_gaps(pages, openiti_page_letters(JK.read_text(encoding="utf-8")))
    return {
        "script": SCRIPT, "version": VERSION, "edition": EDITION,
        "pages": len(pages) + empty, "pages_empty": empty, "pages_with_text": len(pages),
        "pages_unnumbered": [page_label(p) + f" (after {page_label(pages[i - 1]) if i else '-'})"
                             for i, p in enumerate(pages) if p["page_num"] is None],
        "copy_gaps": gaps,
        "openiti_entries": len(tags), "candidates": len(cands) - len(extra),
        "decisions": dict(sorted(Counter(c.decision for c in cands).items())),
        "not_cut_vowelled_top": Counter(bw(c.root) for c in not_cut if c.vowelled).most_common(20),
        "listed": {d: [(pages[c.i]["part"], pages[c.i]["page_num"], bw(c.root)) for c in cands if c.decision == d]
                   for d in ("both-out", "openiti", "one copy, out of order", "out of order, vowelled")},
        "order_breaks": {k: [(pages[c.i]["part"], pages[c.i]["page_num"], bw(c.root))
                             for c in cands if id(c) in breaks and c.vowelled == (k == "vowelled")]
                         for k in ("vowelled", "bare")},
        "openiti_not_found": [(v, p, bw(k)) for v, p, k in missing],
        "records": len(segs), "records_by_kind": dict(Counter(r["kind"] for r in rows if not r["merged_into"])),
        "entries": len(entries), "distinct_roots": len(roots),
        "repeated_roots": sorted((k, n) for k, n in roots.items() if n > 1),
        "entries_by_letters": dict(sorted(Counter(len(k) for k in roots).items())),
        "entries_over_pages": dict(sorted(Counter(min(int(r["last_page"] or 0) - int(r["page"] or 0), 5)
                                                  for r in entries if r["vol"] == r["last_vol"]).items())),
        "headings_merged_into_entries": len(merged),
        "files": sorted(by_file), "editor_files": sorted(ed_files),
        "editor_records": sum(len(v) for v in ed_files.values()),
        "bytes": {nm: (OUT_DIR / nm).stat().st_size for nm in sorted(by_file) + sorted(ed_files)},
        "cr_written_as_lf": sum(p["body"].count("\r") for p in pages),
        "errors": errors,
    }


def write_report(r: dict, path: Path) -> None:
    e = r["edition"]
    L = [f"# Lisan al-'Arab: entries of the {e['publisher']} edition ({e['id']})", "",
         f"Script `{r['script']}` v{r['version']}. Counts and keys (Buckwalter) only, never text. Files: "
         f"`output/dictionaries/text/{e['book']}/{e['id']}/`.", "",
         "**Proof:** " + ("passed. The records, page markers removed, give back every page's text in order, "
                          "character for character; the editor records give back every page's footnotes; "
                          "every file reads and writes back to the same bytes." if not r["errors"]
                          else "FAILED: " + "; ".join(r["errors"])), "",
         "## The edition", "",
         f"{e['author']}, *{e['title']}*, {e['printing']} printing ({e['place']}: {e['publisher']}, {e['year']}), "
         f"{e['volumes']} vols; {e['notes']}. Copy: {e['copy']}. Every entry has its first and last volume and page "
         "in `entries.csv`.", "",
         f"- Pages: {r['pages']:,}; with text {r['pages_with_text']:,}; empty {r['pages_empty']}.",
         f"- Pages the source leaves unnumbered (marker `n=\"V:\"`): {', '.join(r['pages_unnumbered']) or 'none'}.",
         "", "### Pages the copy skips", "",
         "Page numbers the copy skips inside a volume, compared with JK's typing of the same edition (unvowelled). "
         "Letters on the copy's pages either side of the gap, against JK's letters on those pages and the skipped "
         "ones: a much smaller figure for the copy means its text is missing there. Nothing is filled in.", "",
         "| Vol. | Pages skipped | Copy's letters | JK's letters | JK has every page |", "|---:|---|---:|---:|---|"]
    L += [f"| {g['vol']} | {', '.join(map(str, g['skipped']))} | {g['copy_letters']:,} | {g['witness_letters']:,} | "
          f"{'yes' if g['witness_has_pages'] else 'no'} |" for g in r["copy_gaps"]]
    L += ["",
         "## What was added or changed (nothing else)", "",
         f"- Page markers: {r['pages_with_text']:,}. Record headings: {r['records']:,}, and "
         f"{r['editor_records']:,} for the editor records.",
         f"- Shamela's CR written as LF: {r['cr_written_as_lf']:,}.", "",
         "## Where entries start", "",
         f"- Shamela lines that start with a word of 2-6 letters and a colon: {r['candidates']:,}. "
         f"OpenITI's tagged entries: {r['openiti_entries']:,}.",
         "- Decisions: " + ", ".join(f"{k} {v:,}" for k, v in r["decisions"].items()) + ".",
         "- Not cut, vowelled (most are *qala* and speakers' names): "
         + ", ".join(f"{k} {n}" for k, n in r["not_cut_vowelled_top"]) + ".",
         "- OpenITI entries not found at a line start in Shamela: "
         + (", ".join(f"{v}:{p} `{k}`" for v, p, k in r["openiti_not_found"]) or "none") + ".", ""]
    for d, items in r["listed"].items():
        L += [f"### {d} ({len(items)})", "", ", ".join(f"{v}:{p} `{k}`" for v, p, k in items) or "none", ""]
    L += ["### Cut, but out of order inside their section (`order` = breaks in entries.csv)", ""]
    L += [f"- {k} ({len(v)}): " + ", ".join(f"{a}:{b} `{c}`" for a, b, c in v) for k, v in r["order_breaks"].items()]
    L += ["", "## Records", "",
          f"- {r['records']:,} records: " + ", ".join(f"{k} {v:,}" for k, v in sorted(r["records_by_kind"].items()))
          + f"; headings that share a line with an entry: {r['headings_merged_into_entries']} (inside the entry).",
          f"- Entries: {r['entries']:,}; distinct roots {r['distinct_roots']:,}; by number of letters "
          + ", ".join(f"{k}: {v:,}" for k, v in r["entries_by_letters"].items()) + ".",
          "- Pages an entry runs on past its first (5 = 5 or more): "
          + ", ".join(f"{k}: {v:,}" for k, v in r["entries_over_pages"].items()) + ".",
          f"- Repeated headings ({len(r['repeated_roots'])}): "
          + ", ".join(f"`{k}` {n}" for k, n in r["repeated_roots"]) + ".", "",
          "## Files", "", "| File | MB |", "|---|---:|"]
    L += [f"| {nm} | {b / 1e6:.1f} |" for nm, b in r["bytes"].items()]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> int:
    utf8_console()
    r = run()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "d01_lisan_import.md"
    write_report(r, path)
    (REPORTS_DIR / "d01_lisan_import.json").write_text(json.dumps(r, indent=1, ensure_ascii=True), encoding="utf-8")
    print(f"lisan {EDITION['id']}: {r['entries']:,} entries ({r['distinct_roots']:,} roots), {r['records']:,} records, "
          f"errors {len(r['errors'])}; wrote {path.relative_to(PROJECT_ROOT).as_posix()}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
