"""d01 - Lisan al-'Arab: Shamela's copy of the Dar Sadir text, cut into root entries, written to data/text/.

The Lisan import (code/docs/arabic-dictionary-sources.md). The user's decisions (2026-12-20, 2026-12-21):
  - the edition is Dar Sadir, Beirut, 3rd printing 1414 AH, 15 volumes: book lisan-al-arab,
    edition lisan-al-arab:dar-sadir-1414; Bulaq may come later as a second edition the reader can
    switch to;
  - each entry records its volume and page in this edition, so a scholar can cite it;
  - the text is Shamela 4's copy (book 1462 = Shamela 1687) as it is: vowelled, the print's pages,
    the editors' footnotes apart. OpenITI's copy of the same typing (Shamela0001687, unvowelled)
    is a second witness to where the entries start;
  - Shamela's copy lacks text in 10 places (about 17 printed pages). This script writes the copy as
    it is and lists those places; a separate, later commit fills them from JK's typing (Shia's as the
    check), with page markers at the print's page turns, so every change shows in Git;
  - data/text/ holds the text and everything about it (records, entries, pages, the copies used):
    the database is built from it alone, without running this script again.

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
the pages' text in order, character for character, that the editor records give the footnotes,
and that every source file is the one the download manifest pinned; it stops if not.

Keys (user, 2026-12-21): book:edition:place for a dictionary, so the full key of an entry is
lisan-al-arab:dar-sadir-1414:<root>, the root in Buckwalter as printed. The spelling becomes
permanent when the entries go into the database.

data/text/ is the text once written: later commits change it (the filled places, the user's
corrections). So a run that would write anything different from what the folder holds stops,
unless --replace is given (only after the user's yes). A run that would write the same bytes
changes nothing.

Usage (from the project root)
    python code/pipeline/d01_lisan_import.py [--replace]

Writes (tracked by Git) in data/text/dictionaries/lisan-al-arab/dar-sadir-1414/
    vol-NN.md, vol-NN-editor.md   the records
    entries.csv                   one row per record: key, place, kind, root, how it was found, first
                                  and last page, the copies its pages come from
    pages.csv                     one row per page: which copy it comes from, letters, vowel marks
    edition.json                  the edition, every copy (what it is, where it is pinned, what it is
                                  used for, measured vowels), the places Shamela's copy lacks text
and (generated) output/dictionaries/lisan-al-arab/not_cut.csv, heading-like lines not cut and why;
output/reports/d01_lisan_import.md, .json: counts and keys only, never text.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import hashlib
import io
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

VERSION = "0.2"
SCRIPT = "d01_lisan_import.py"
BOOK = "lisan-al-arab"
EDITION = {
    "id": "dar-sadir-1414",
    "book": BOOK,
    "key": f"{BOOK}:dar-sadir-1414",          # an entry's key: <this>:<root>
    "title": "Lisan al-'Arab",
    "author": "Ibn Manzur (Muhammad b. Mukarram, d. 711 AH)",
    "publisher": "Dar Sadir",
    "place": "Beirut",
    "printing": "3rd",
    "year": "1414 AH",
    "volumes": 15,
    "notes": "footnotes by al-Yaziji and a group of linguists",
    "citation": "Ibn Manzur, Lisan al-'Arab, 3rd printing (Beirut: Dar Sadir, 1414 AH), <vol>:<page>",
}
DICT_RAW = RAW_DIR / "dictionaries"
SRC = DICT_RAW / "lisan"
SHAMELA = SRC / "shamela4" / "1462"
OPENITI = SRC / "openiti" / "0711IbnManzurIfriqi.LisanCarab.Shamela0001687-ara1.mARkdown"
SHIA = SRC / "openiti" / "0711IbnManzurIfriqi.LisanCarab.Shia003936Vols-ara1"
JK = SRC / "openiti" / "0711IbnManzurIfriqi.LisanCarab.JK000880-ara1"
MANIFEST = DICT_RAW / "manifest.json"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "dictionaries" / BOOK / EDITION["id"]
REVIEW_DIR = PROJECT_ROOT / "output" / "dictionaries" / BOOK
OWN_FILES = re.compile(r"^(vol-[0-9p]+(-editor)?\.md|entries\.csv|pages\.csv|edition\.json)$")
BASE = "shamela4"

# What the app shows about each copy: facts from the copies' own metadata and from the comparison of
# 2026-12-20 and 2026-12-21 (arabic-dictionary-sources.md). Pages used and vowel marks are measured on
# every run.
COPIES = {
    "shamela4": {
        "name": "al-Maktaba al-Shamela 4, book 1462 (Shamela 1687)",
        "use": "the text: every page it has",
        "typing": "Shamela's typing of the Dar Sadir edition; typed, not scanned",
        "from": "Hugging Face dataset AuthenticIlm/Shamela4_Full_DB",
        "manifest": "lisan/shamela4-1462", "files": [SHAMELA / "pages.jsonl", SHAMELA / "toc.jsonl"],
        "vowels": "as printed",
        "footnotes": "the editors' footnotes, kept apart, page by page",
        "checked": "no review stated; its card says the numbering is the print's",
        "gaps": "text missing in 10 places, about 17 printed pages (see missing_text)",
    },
    "jk": {
        "name": "OpenITI 0711IbnManzurIfriqi.LisanCarab.JK000880-ara1",
        "use": "the text Shamela's copy lacks (a later commit)",
        "typing": "a separate typing of the Dar Sadir edition, from al-Jami' al-Kabir",
        "from": "OpenITI, repository 0725AH",
        "manifest": "lisan/openiti-JK000880", "files": [JK],
        "vowels": "none: OpenITI's copy has no vowel marks, so text taken from it lacks the print's",
        "footnotes": "removed by OpenITI (2023): the text is the author's alone",
        "checked": "not reviewed by OpenITI",
        "gaps": "short of text in 27 places, among them 15:427-494; none where Shamela's copy lacks text",
    },
    "shia": {
        "name": "OpenITI 0711IbnManzurIfriqi.LisanCarab.Shia003936Vols-ara1",
        "use": "a check on the text taken from JK and on its page turns (a later commit)",
        "typing": "a separate typing of the Dar Sadir edition, from the Shia online library",
        "from": "OpenITI, repository 0725AH",
        "manifest": "lisan/openiti-Shia003936Vols", "files": [SHIA],
        "vowels": "none",
        "footnotes": "the editors' footnotes inside the running text",
        "checked": "not reviewed by OpenITI (tagging begun and stopped)",
        "gaps": "none found against the other copies",
    },
    "openiti-shamela": {
        "name": "OpenITI 0711IbnManzurIfriqi.LisanCarab.Shamela0001687-ara1.mARkdown",
        "use": "a check on where entries start: its tagged entries",
        "typing": "the same typing as Shamela 4's",
        "from": "OpenITI, repository 0725AH",
        "manifest": "lisan/openiti-Shamela0001687", "files": [OPENITI],
        "vowels": "none",
        "footnotes": "note marks kept, notes not",
        "checked": "reviewed by OpenITI (2020): collated with the 1st printing, the pagination is the same",
        "gaps": "the same as Shamela 4's",
    },
}
# Where Shamela's copy lacks text (found 2026-12-20; the user's decision of 2026-12-21: fill them from JK
# in a later commit). Given as the pages its page numbers skip; the text lost runs from inside the page
# before. The script finds them itself, and stops if what it finds is not this list.
MISSING = [("10", [218]), ("11", [173, 174]), ("11", [380, 381]), ("11", [699]), ("12", [194]),
           ("12", [255, 256]), ("13", [97, 98]), ("15", [162]), ("15", [316, 317]), ("15", [394, 395])]
MISSING_RATIO = 0.75   # a skip is missing text when the copy has under this share of the witness's letters

LET = "\u0621-\u063A\u0641-\u064A"
MARKS = "\u0640\u064B-\u0652\u0670"
HEAD = re.compile(f"(?:^|(?<=[\r\n]))[ \t]*(\\.[ \t]*)?([{LET}][{LET}{MARKS}]*)[ \t]*:")
NOT_LETTER = re.compile(f"[^{LET}]")
VOWEL = re.compile("[\u064B-\u0652]")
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
FIELDS = ["seq", "key", "place", "kind", "root_bw", "vowelled", "found_by", "order", "vol", "page", "last_vol",
          "last_page", "copies", "file", "merged_into"]
PAGE_FIELDS = ["seq", "vol", "page", "copy", "letters", "vowel_marks", "footnotes", "note"]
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


def openiti_pages(text: str) -> dict[tuple[str, int], str]:
    """Each page of an OpenITI copy: the text between the marker before it and its own (a marker
    closes its page), character for character."""
    body = text.split(OI_HEADER_END, 1)[-1]
    out, last = {}, 0
    for m in OI_PAGE.finditer(body):
        out[(str(int(m[1])), int(m[2]))] = body[last:m.start()]
        last = m.end()
    return out


def openiti_page_letters(text: str) -> dict[tuple[str, int], int]:
    """Letters on each page of an OpenITI copy."""
    return {k: len(letters(t)) for k, t in openiti_pages(text).items()}


def vol_key(part: str) -> str:
    return str(int(part)) if str(part).isdigit() else str(part)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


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


def pinned(errors: list[str]) -> dict[str, dict]:
    """Each copy's pin in the download manifest (repository, commit or dataset revision), with every
    file checked against its recorded sha256: data/raw never changes."""
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    out = {}
    for cid, c in COPIES.items():
        entry = m["copies"][c["manifest"]]
        recorded = {f["path"]: f["sha256"] for f in entry["files"]}
        files = []
        for f in c["files"]:
            rel = f.relative_to(DICT_RAW).as_posix()
            ok = recorded.get(rel) == sha256(f)
            if not ok:
                errors.append(f"{rel}: not the file the manifest pinned")
            files.append({"path": f"data/raw/dictionaries/{rel}", "sha256": recorded.get(rel), "checked": ok})
        pin = ({"repository": f"OpenITI/{entry['repo']}", "commit": entry["commit"]} if entry.get("repo")
               else {"dataset": m["hf_dataset"], "revision": m["hf_revision"]})
        out[cid] = {**pin, "files": files}
    return out


def missing_text(gaps: list[dict]) -> list[tuple[str, list[int]]]:
    """The skips in the copy's page numbers where its text is missing: the witness has every page, and
    the copy's letters on the pages either side are under MISSING_RATIO of the witness's on those and
    the skipped ones. Otherwise only a page marker was lost."""
    return [(vol_key(g["vol"]), g["skipped"]) for g in gaps
            if g["witness_has_pages"] and g["copy_letters"] < MISSING_RATIO * g["witness_letters"]]


def write_folder(out_dir: Path, contents: dict[str, bytes], replace: bool) -> str:
    """Write the edition's files: 'unchanged' if the folder already holds exactly these bytes,
    'written' otherwise. Stops if the folder holds anything else and replace is False: it is the
    text, and may hold later commits' changes. Only this script's files count (OWN_FILES)."""
    old = {f.name: f.read_bytes() for f in out_dir.glob("*") if OWN_FILES.match(f.name)} if out_dir.exists() else {}
    if old == contents:
        return "unchanged"
    if old and not replace:
        raise SystemExit(f"{out_dir.as_posix()} holds a different text (later commits may "
                         "have changed it): nothing written. Run with --replace only after the user's yes.")
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in sorted(old.keys() - contents.keys()):
        (out_dir / name).unlink()
    for name, b in contents.items():
        (out_dir / name).write_bytes(b)
    return "written"


def csv_bytes(fields: list[str], rows: list[dict]) -> bytes:
    out = io.StringIO()
    w = csv.DictWriter(out, fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


def vowel_ratio(bodies: list[str]) -> float:
    t = "".join(bodies)
    return round(100 * len(VOWEL.findall(t)) / max(len(letters(t)), 1), 1)


def run(replace: bool = False) -> dict:
    errors: list[str] = []
    pins = pinned(errors)
    loaded, empty = load_pages()
    pages = [{**p, "copy": BASE} for p in loaded]
    toc = {t["shamela_title_id"]: t for t in (json.loads(x) for x in open(SHAMELA / "toc.jsonl", encoding="utf-8"))}
    shia = openiti_pages(SHIA.read_text(encoding="utf-8"))
    jk = openiti_pages(JK.read_text(encoding="utf-8"))
    gaps = copy_gaps(pages, {k: len(letters(t)) for k, t in shia.items()})
    missing = missing_text(gaps)
    if missing != MISSING:
        errors.append(f"the places where the copy lacks text are not the known ones: found {missing}")
    for g in gaps:
        g["jk_letters"] = sum(len(letters(jk.get((vol_key(g["vol"]), x), ""))) for x in g["skipped"])
        g["text_missing"] = (vol_key(g["vol"]), g["skipped"]) in missing

    tags = openiti_entries(OPENITI.read_text(encoding="utf-8"))
    cands = candidates(pages)
    left = mark_openiti(pages, cands, tags)
    alif = [(i, off) for i, off, t in chapters(pages, toc) if t == ALIF]
    decide(cands, alif[0] if alif else None)
    extra, not_found = openiti_only(pages, left, {(c.i, c.off) for c in cands if c.decision in CUT})
    cands = sorted(cands + extra, key=lambda c: (c.i, c.off))
    breaks = {id(cands[n]) for n in order_breaks(cands)}
    cuts, merged = merge_cuts(entry_cuts(cands) + heading_cuts(pages) + volume_cuts(pages))
    segs = segments(pages, cuts)
    by_cut = {(c.i, c.off): c for c in cands if c.decision in CUT}
    kind_of = {pl: kind for _i, _o, kind, pl in cuts}
    cut_at = {pl: (i, off) for i, off, _k, pl in cuts}
    copy_of = {marker(p): p["copy"] for p in pages}       # the unnumbered pages share labels: all one copy's
    order: dict[str, int] = {}
    for p in pages:
        order.setdefault(p["part"], len(order))

    by_file: dict[str, list[tuple[str, str]]] = {}
    rows = []
    for seq, (place, i, text) in enumerate(segs, 1):
        p = pages[i]
        name = vol_label(p["part"], order[p["part"]]) + ".md"
        by_file.setdefault(name, []).append((place, text))
        c = by_cut.get(cut_at.get(place, (-1, -1)))
        last = last_page(text, page_label(p))
        rows.append({"seq": seq, "key": f"{EDITION['key']}:{place}", "place": place,
                     "kind": kind_of.get(place, "volume"),
                     "root_bw": bw(c.root) if c else "", "vowelled": int(c.vowelled) if c else "",
                     "found_by": c.decision if c else "",
                     "order": ("breaks" if id(c) in breaks else "") if c else "", "vol": p["part"],
                     "page": p["page_num"] or "", "last_vol": last.split(":")[0], "last_page": last.split(":")[1],
                     "copies": ";".join(sorted({p["copy"]} | {copy_of[m] for m in PAGE_MARK.findall(text)})),
                     "file": name, "merged_into": ""})
    for place, kept in merged.items():
        rows.append({**{f: "" for f in FIELDS}, "place": place, "kind": "head", "merged_into": kept})
    ed_files: dict[str, list[tuple[str, str]]] = {}
    for p in pages:
        if (p.get("footnotes") or "").strip():
            name = vol_label(p["part"], order[p["part"]]) + "-editor.md"
            ed_files.setdefault(name, []).append((f"editor:{page_label(p)}", p["footnotes"].replace("\r", "\n")))

    page_rows = []
    for seq, p in enumerate(pages, 1):
        n = len(letters(p["body"]))
        page_rows.append({"seq": seq, "vol": p["part"], "page": p["page_num"] or "", "copy": p["copy"], "letters": n,
                          "vowel_marks": round(100 * len(VOWEL.findall(p["body"])) / n, 1) if n else 0,
                          "footnotes": int(bool((p.get("footnotes") or "").strip())),
                          "note": "unnumbered in the source" if p["page_num"] is None else ""})
    unnumbered = [page_label(p) + f" (after {page_label(pages[i - 1]) if i else '-'})"
                  for i, p in enumerate(pages) if p["page_num"] is None]
    measured = {
        "shamela4": {"pages_used": len(pages), "vowel_marks_per_100_letters": vowel_ratio([p["body"] for p in pages])},
        "jk": {"pages_used": 0, "vowel_marks_per_100_letters": vowel_ratio(list(jk.values()))},
        "shia": {"pages_used": 0, "vowel_marks_per_100_letters": vowel_ratio(list(shia.values()))},
        "openiti-shamela": {"pages_used": 0,
                            "vowel_marks_per_100_letters": vowel_ratio(list(openiti_pages(OPENITI.read_text(encoding="utf-8")).values()))},
    }
    edition = {
        "edition": EDITION,
        "text": "Each page as its copy has it, character for character; Shamela's line break (CR) as LF. Added: page "
                "markers and record headings. Which copy each page comes from: pages.csv; each entry: entries.csv.",
        "copies": {cid: {k: v for k, v in c.items() if k not in ("files", "manifest")} | pins[cid] | measured[cid]
                   for cid, c in COPIES.items()},
        "missing_text": [{"vol": g["vol"], "pages_skipped": g["skipped"], "shamela_letters_either_side": g["copy_letters"],
                          "shia_letters": g["witness_letters"], "jk_letters_skipped_pages": g["jk_letters"],
                          "filled": False} for g in gaps if g["text_missing"]],
        "skips_only_a_marker_lost": [f"{g['vol']}:{','.join(map(str, g['skipped']))}" for g in gaps if not g["text_missing"]],
        "pages_unnumbered": unnumbered,
    }
    contents = {name: write_records(recs).encode("utf-8") for name, recs in {**by_file, **ed_files}.items()}
    contents["entries.csv"] = csv_bytes(FIELDS, rows)
    contents["pages.csv"] = csv_bytes(PAGE_FIELDS, page_rows)
    contents["edition.json"] = (json.dumps(edition, indent=1, ensure_ascii=True) + "\n").encode("utf-8")

    def back(names):
        return [(nm, contents[nm].decode("utf-8")) for nm in names]
    errors += prove(pages, back(by_file), back(ed_files))
    written = "not written: errors" if errors else write_folder(TEXT_DIR, contents, replace)

    not_cut = [c for c in cands if c.decision not in CUT]
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    (REVIEW_DIR / "not_cut.csv").write_bytes(csv_bytes(NOT_CUT_FIELDS, [
        {"vol": pages[c.i]["part"], "page": pages[c.i]["page_num"] or "", "root_bw": bw(c.root),
         "vowelled": int(c.vowelled), "in_openiti": int(c.in_openiti), "reason": c.decision} for c in not_cut]))

    entries = [r for r in rows if r["kind"] == "entry"]
    roots = Counter(r["root_bw"] for r in entries)
    return {
        "script": SCRIPT, "version": VERSION, "edition": EDITION, "copies": edition["copies"], "written": written,
        "pages": len(pages) + empty, "pages_empty": empty, "pages_with_text": len(pages),
        "pages_unnumbered": unnumbered,
        "copy_gaps": gaps,
        "openiti_entries": len(tags), "candidates": len(cands) - len(extra),
        "decisions": dict(sorted(Counter(c.decision for c in cands).items())),
        "not_cut_vowelled_top": Counter(bw(c.root) for c in not_cut if c.vowelled).most_common(20),
        "listed": {d: [(pages[c.i]["part"], pages[c.i]["page_num"], bw(c.root)) for c in cands if c.decision == d]
                   for d in ("both-out", "openiti", "one copy, out of order", "out of order, vowelled")},
        "order_breaks": {k: [(pages[c.i]["part"], pages[c.i]["page_num"], bw(c.root))
                             for c in cands if id(c) in breaks and c.vowelled == (k == "vowelled")]
                         for k in ("vowelled", "bare")},
        "openiti_not_found": [(v, p, bw(k)) for v, p, k in not_found],
        "records": len(segs), "records_by_kind": dict(Counter(r["kind"] for r in rows if not r["merged_into"])),
        "entries": len(entries), "distinct_roots": len(roots),
        "repeated_roots": sorted((k, n) for k, n in roots.items() if n > 1),
        "entries_by_letters": dict(sorted(Counter(len(k) for k in roots).items())),
        "entries_over_pages": dict(sorted(Counter(min(int(r["last_page"] or 0) - int(r["page"] or 0), 5)
                                                  for r in entries if r["vol"] == r["last_vol"]).items())),
        "headings_merged_into_entries": len(merged),
        "editor_records": sum(len(v) for v in ed_files.values()),
        "bytes": {nm: len(b) for nm, b in sorted(contents.items())},
        "cr_written_as_lf": sum(p["body"].count("\r") for p in pages),
        "errors": errors,
    }


def write_report(r: dict, path: Path) -> None:
    e = r["edition"]
    L = [f"# Lisan al-'Arab: entries of the {e['publisher']} edition ({e['key']})", "",
         f"Script `{r['script']}` v{r['version']}. Counts and keys (Buckwalter) only, never text. Files: "
         f"`{TEXT_DIR.relative_to(PROJECT_ROOT).as_posix()}/` ({r['written']}).", "",
         "**Proof:** " + ("passed. The records, page markers removed, give back every page's text in order, "
                          "character for character; the editor records give back every page's footnotes; "
                          "every file reads and writes back to the same bytes; every source file is the one the "
                          "download manifest pinned." if not r["errors"]
                          else "FAILED: " + "; ".join(r["errors"])), "",
         "## The edition", "",
         f"{e['author']}, *{e['title']}*, {e['printing']} printing ({e['place']}: {e['publisher']}, {e['year']}), "
         f"{e['volumes']} vols; {e['notes']}. Key of an entry: `{e['key']}:<root>`. Every entry has its first and "
         "last volume and page in `entries.csv`; `pages.csv` and `edition.json` say which copy each page comes from.",
         "",
         f"- Pages: {r['pages']:,}; with text {r['pages_with_text']:,}; empty {r['pages_empty']}.",
         f"- Pages the source leaves unnumbered (marker `n=\"V:\"`): {', '.join(r['pages_unnumbered']) or 'none'}.",
         "", "### The copies", "",
         "| Copy | Used for | Pages used | Vowel marks per 100 letters | Pinned |", "|---|---|---:|---:|---|"]
    L += [f"| {cid} | {c['use']} | {c['pages_used']:,} | {c['vowel_marks_per_100_letters']} | "
          f"{c.get('commit', c.get('revision', ''))[:12]}, files checked: "
          f"{'yes' if all(f['checked'] for f in c['files']) else 'NO'} |" for cid, c in r["copies"].items()]
    L += ["", "### Pages Shamela's copy skips", "",
          "Page numbers Shamela's copy skips inside a volume. Letters on its pages either side of the skip, against "
          "the Shia typing's letters on those pages and the skipped ones, and JK's on the skipped ones. Where the copy "
          f"has under {MISSING_RATIO:.0%} of the Shia figure its text is missing (the loss starts inside the page "
          "before); otherwise only a page marker was lost. Nothing is filled in here: a later commit fills the missing "
          "text from JK.", "",
          "| Vol. | Pages skipped | Shamela's letters | Shia's letters | JK's letters (skipped pages) | Text missing |",
          "|---:|---|---:|---:|---:|---|"]
    L += [f"| {g['vol']} | {', '.join(map(str, g['skipped']))} | {g['copy_letters']:,} | {g['witness_letters']:,} | "
          f"{g['jk_letters']:,} | {'yes' if g['text_missing'] else 'no'} |" for g in r["copy_gaps"]]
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
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--replace", action="store_true", help="overwrite a different text in data/text (user's yes)")
    r = run(ap.parse_args().replace)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "d01_lisan_import.md"
    write_report(r, path)
    (REPORTS_DIR / "d01_lisan_import.json").write_text(json.dumps(r, indent=1, ensure_ascii=True), encoding="utf-8")
    print(f"lisan {EDITION['id']}: {r['entries']:,} entries ({r['distinct_roots']:,} roots), {r['records']:,} records, "
          f"errors {len(r['errors'])}; data/text {r['written']}; wrote {path.relative_to(PROJECT_ROOT).as_posix()}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
