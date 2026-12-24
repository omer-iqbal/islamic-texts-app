"""t01 - Seven Arabic tafsir imported as they are, into data/text/tafsir/ (tracked by Git).

The user's decisions (2026-12-20, code/docs/tafsir-sources.md):
  - the works and editions: al-Tabari, Jami' al-Bayan, ed. al-Turki (Hajr 1422/2001); Ibn Kathir,
    ed. Sami Salama (Tayba 1420/1999); al-Zamakhshari, al-Kashshaf (Dar al-Kitab al-'Arabi 1407);
    al-Razi, Mafatih al-Ghayb (Dar Ihya' al-Turath 1420). Ibn 'Ashur is not imported. Added
    (2026-12-22): al-Baghawi, Ma'alim al-Tanzil (Dar Tayba 1417/1997); al-Qurtubi, al-Jami' li-Ahkam
    al-Qur'an (Dar al-Kutub al-Misriyya 1384/1964); Abu Hayyan, al-Bahr al-Muhit (Dar al-Fikr 1420);
  - only text that is public domain: the authors' text, and the notes of authors who are public
    domain (the Kashshaf's margins: Ibn al-Munayyir d. 683, Ibn Hajar d. 852, al-Marzuqi
    d. 1355 AH / 1936). Left out: the editors' introductions and footnotes, and notes signed by an
    unnamed corrector (al-Razi's notes, 133 of the Kashshaf's);
  - an import is always unmodified; every later change is a Git commit of its own. The first
    import kept Shamela's line breaks (CR) as they are; the second writes them as LF.

The text is Shamela 4's copy (the Hugging Face export, data/raw/tafsir/shamela4/<book>/pages.jsonl).

Files, per edition (data/text/tafsir/<edition>/):
    NNN.md              one per surah (000.md: the work's opening): one record per passage, headed by
                        its key, holding the copy's text from where the passage starts to where the
                        next one does. A new page starts with its marker <page n="V:P"/>, then the
                        page's text as Shamela gives it (CR as LF). Keys:
                            2:5       the passage on ayah 2:5
                            2:1-5     one passage on ayahs 2:1 to 2:5
                            2:intro   a surah's opening: from its title to its first passage
                            2:ending  a surah's closing section after its last ayah (none so far)
                            intro     the work's opening, before its first passage
                            24:62#2   a key the copy gives twice (the Kashshaf's headings)
                        Where each passage starts is read from the copy (tafsir_places.py): Shamela's
                        ayah anchors (al-Tabari), the copy's ayah headings (Kashshaf, al-Razi,
                        al-Qurtubi, Abu Hayyan), or the ayahs as printed in full (Ibn Kathir,
                        al-Baghawi). The key is the copy's range as found.
    vol-NN-margin.md    the Kashshaf only: "## margin:V:P", the page's margin notes as Shamela gives
                        them, without the notes left out
    excluded.csv        the Kashshaf only: each margin note left out (volume, page, its number,
                        length, why); never text
    links.csv           surah, ayah, place, how: the passages that explain each ayah (ayah_links:
                        "passage" when the ayah is in the passage's range, "nearby" when no range
                        has it). Decided here once; the database only copies it.
    quotes.csv          written by t03_tafsir_quotes.py, never by this script (it is left alone here)
    scans.csv           written by t07_tafsir_scans.py, the same
data/text/tafsir/editions.csv   one row per edition: the print, the copy, its checksum, what is left out

Corrected: the volume number of a page the copy puts under the wrong volume, only where the user said yes
after the print's scan showed the right one: data/overrides/tafsir_page_labels.csv, one row per page
(al-Baghawi, 13 pages). Only the page marker changes. A row that is not the copy's page stops the import.

Left out besides footnotes: an editor's or publisher's introduction, as a part of its own (skip_parts) or as
the pages before the author's text in the first volume (start: the first page kept, "V:P").

Added, and nothing else: the page markers and the passage headings; Shamela's CR is written as LF. The script proves, by reading
its files back, that they give every kept page's text in order character for character, that the
margin records are the page's notes without the ones listed in excluded.csv and nothing more, and
that writing them again gives the same bytes. It stops if not.

The text and the links are decided once (CLAUDE.md, the user, 2026-12-21): a run that would change
or remove a file already there stops, unless --replace is given with the user's yes. edition.json
is a description of the edition and is rewritten on every run.

Usage (from the project root)
    python code/pipeline/t01_tafsir_import.py [--replace]

Writes
    data/text/tafsir/...                          (above)
    data/text/tafsir/<edition>/edition.json       what the app tells readers: the edition, the source
                                                  and its checksums, what was left out, how the text was
                                                  checked (tafsir_editions.py)
    output/reports/t01_tafsir_import.md, .json    counts and keys only, never text
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tafsir_editions  # noqa: E402
import tafsir_places as tp  # noqa: E402
from common import CONTENT_DB, PROJECT_ROOT, RAW_DIR, REPORTS_DIR, sha256_of, utf8_console  # noqa: E402

# 0.9 (2026-12-23, the user's yes): the printed-ayah finder places a refrain by its neighbours and
# reads the commentary's spelling (tafsir_places.find_ayahs): al-Baghawi and Ibn Kathir re-cut.
# 0.10 (2026-12-24, the user's yes): 13 of al-Baghawi's page markers take the print's volume.
VERSION = "0.10"
SCRIPT = "t01_tafsir_import.py"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "tafsir"
SHAMELA = RAW_DIR / "tafsir" / "shamela4"
PAGE_LABELS = PROJECT_ROOT / "data" / "overrides" / "tafsir_page_labels.csv"

# Shamela's line break, and what this import writes for it. The first import (2026-12-20) wrote CR as
# the source has it; the next commit, as the user decided, writes LF and changes nothing else.
SOURCE_BREAK = "\r"
WRITTEN_BREAK = "\n"

INTRO_PART = "\u0627\u0644\u0645\u0642\u062f\u0645\u0629"  # Shamela's part name for an introduction
CORRECTOR = "\u0645\u0635\u062d\u062d"                    # the word "corrector", as the notes sign

EDITIONS = [
    {
        "id": "tabari-hajr-1422", "work": "tabari", "ayahs_by": "anchor", "copy": "2839", "shamela_id": "7798",
        "title": "Jami' al-Bayan 'an Ta'wil Ay al-Qur'an", "author": "al-Tabari (d. 310 AH)",
        "print": "ed. 'Abd Allah al-Turki, Dar Hajr, Cairo, 1st printing 1422/2001, 24 vols + indexes",
        "skip_parts": [INTRO_PART], "margins": False,
        "left_out": "the editor's introduction (Shamela's introduction part); every footnote (the editor's)",
    },
    {
        "id": "ibnkathir-tayba-1420", "work": "ibnkathir", "ayahs_by": "text", "copy": "2994", "shamela_id": "8473",
        "title": "Tafsir al-Qur'an al-'Azim", "author": "Ibn Kathir (d. 774 AH)",
        "print": "ed. Sami b. Muhammad Salama, Dar Tayba, Riyadh, 2nd printing 1420/1999, 8 vols",
        "skip_parts": [INTRO_PART], "margins": False,
        "left_out": "the editor's introduction (Shamela's introduction part); every footnote (the editor's)",
    },
    {
        "id": "kashshaf-kitabarabi-1407", "work": "kashshaf", "ayahs_by": "heading", "copy": "6111", "shamela_id": "23627",
        "title": "al-Kashshaf 'an Haqa'iq Ghawamid al-Tanzil", "author": "al-Zamakhshari (d. 538 AH)",
        "print": "corrected by Mustafa Husayn Ahmad, Dar al-Kitab al-'Arabi, Beirut, 3rd printing 1407/1987, "
                 "4 vols; margins: Ibn al-Munayyir's al-Intisaf, Ibn Hajar's al-Kafi al-Shaf, "
                 "al-Marzuqi's notes and Mashahid al-Insaf",
        "skip_parts": [], "margins": True,
        "left_out": "margin notes signed by the corrector (excluded.csv)",
    },
    {
        "id": "razi-ihya-1420", "work": "razi", "ayahs_by": "heading", "copy": "6118", "shamela_id": "23635",
        "title": "Mafatih al-Ghayb (al-Tafsir al-Kabir)", "author": "Fakhr al-Din al-Razi (d. 606 AH)",
        "print": "Dar Ihya' al-Turath al-'Arabi, Beirut, 3rd printing 1420, 32 vols",
        # 6 headings voweled "ayatan" (6:1, 9:64, 24:1, 29:25, 34:1, 35:1): read since 2026-12-23 (the user's yes).
        "skip_parts": [], "margins": False, "heading_marks": True,
        "left_out": "every footnote (an unnamed corrector's)",
    },
    # Added 2026-12-22 (the user's word). Options: start (the first page kept, "V:P"), sura_by ("line":
    # surah titles are plain lines), printed_openings (a surah's short opening ayahs cut where printed),
    # heading_marks (headings read with their vowel marks set aside).
    {
        "id": "baghawi-tayba-1417", "work": "baghawi", "ayahs_by": "text", "copy": "36", "shamela_id": "41",
        "title": "Ma'alim al-Tanzil", "author": "al-Baghawi (d. 516 AH)",
        "print": "ed., with its hadith traced, by Muhammad 'Abd Allah al-Nimr, 'Uthman Jum'a Damiriyya and "
                 "Sulayman Muslim al-Harsh, Dar Tayba, Riyadh, 4th printing 1417/1997, 8 vols",
        "skip_parts": [], "start": "1:33", "margins": False,
        "sura_by": "line", "printed_openings": True,
        "left_out": "the editors' introduction (vol. 1, pp. 5-32); every footnote (the editors')",
    },
    {
        "id": "qurtubi-misriyya-1384", "work": "qurtubi", "ayahs_by": "heading", "copy": "5614",
        "shamela_id": "20855",
        "title": "al-Jami' li-Ahkam al-Qur'an", "author": "al-Qurtubi (d. 671 AH)",
        "print": "ed. Ahmad al-Barduni and Ibrahim Atfayyish, Dar al-Kutub al-Misriyya, Cairo, "
                 "2nd printing 1384/1964, 20 parts in 10 vols",
        "skip_parts": [INTRO_PART], "margins": False, "heading_marks": True, "sura_by": "title+line",
        "left_out": "the editors' introduction to the second printing and their life of al-Qurtubi "
                    "(Shamela's introduction part); every footnote (the editors')",
    },
    {
        "id": "bahr-fikr-1420", "work": "abuhayyan", "ayahs_by": "heading", "copy": "6083", "shamela_id": "23591",
        "title": "al-Bahr al-Muhit fi al-Tafsir", "author": "Abu Hayyan al-Andalusi (d. 745 AH)",
        "print": "prepared by Sidqi Muhammad Jamil al-'Attar (vols. 1 and 10), Zuhayr Ju'ayd (vols. 2-7) and "
                 "'Irfan al-'Ashsha Hassuna (vols. 8-10), Dar al-Fikr, Beirut, 1420/2000, 10 vols + indexes; set "
                 "from the Cairo printing of Maktabat al-Sa'ada, not from manuscripts (the publisher, vol. 1, p. 6)",
        "skip_parts": [], "start": "1:9", "margins": False, "heading_marks": True,
        "left_out": "the publisher's introduction (vol. 1, pp. 3-8); every footnote (the publisher's)",
    },
]
EDITION_FIELDS = ["edition_id", "work", "title", "author", "print", "source", "shamela_id", "pages_sha256",
                  "ayahs_by", "left_out"]
EXCLUDED_FIELDS = ["volume", "page", "note", "chars", "reason"]

PAGE_MARK = re.compile(r'<page n="[^"<>]*"/>')
HEAD = re.compile(r"^## (\S+)\n\n", re.M)
# A passage key: intro (the work's opening), S:intro (a surah's opening, before its first ayah),
# S:ending (a surah's closing section, after its last ayah), S:A or S:A-B; #N when given N times.
PLACE = re.compile(r"^(?:intro|([1-9]\d*):(?:(intro|ending)|([1-9]\d*)(?:-([1-9]\d*))?))(?:#(\d+))?$")
# A note's number opens a line: (N), in Arabic-Indic or ASCII digits.
NOTE_START = re.compile("(?:^|(?<=\r))\\(([0-9\u0660-\u0669]+)\\)")


# ---------------------------------------------------------------- pages (tested)

def read_pages(path: Path) -> list[dict]:
    """The copy's pages in print order (Shamela 4's page_id)."""
    with path.open(encoding="utf-8") as f:
        return sorted((json.loads(line) for line in f if line.strip()), key=lambda p: p["page_id"])


def relabel(pages: list[dict], rows: list[dict]) -> list[dict]:
    """The pages with the volume number corrected on the pages listed (PAGE_LABELS' rows of one edition):
    the page's `part`, nothing else. Stops if a row is not a page of the copy as it stands."""
    fixes = {int(r["page_id"]): r for r in rows}
    if len(fixes) != len(rows):
        raise ValueError("a page is listed twice")
    out = []
    for p in pages:
        r = fixes.pop(p["page_id"], None)
        if r and (str(p["part"]), str(p["page_num"])) != (r["volume"], r["page"]):
            raise ValueError(f"page {r['page_id']} is {p['part']}:{p['page_num']}, not {r['volume']}:{r['page']}")
        out.append(dict(p, part=r["volume_in_print"]) if r else p)
    if fixes:
        raise ValueError(f"pages not in the copy: {sorted(fixes)}")
    return out


def page_labels(edition_id: str, path: Path = PAGE_LABELS) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["edition_id"] == edition_id]


def part_label(part: str, order: int) -> str:
    """The volume's label in file names and headings: 01 for part 1; p01 for a part that has no number."""
    return f"{int(part):02d}" if part.isdigit() else f"p{order:02d}"


def kept_pages(pages: list[dict], skip_parts: list[str], start: str | None = None) -> list[dict]:
    """The pages kept, in print order: every page, empty or not, but those of the parts left out and,
    with start ("V:P"), those before that page (an introduction printed in the first volume)."""
    out, on = [], start is None
    for p in pages:
        if str(p["part"]) in skip_parts:
            continue
        if not on and f"{p['part']}:{p['page_num']}" == start:
            on = True
        if on:
            out.append(p)
    if not on:
        raise ValueError(f"page {start} is not in the copy")
    return out


def volumes(pages: list[dict], skip_parts: list[str], start: str | None = None) -> list[tuple[str, str, list[dict]]]:
    """(part, label, pages) for each volume kept, in print order (kept_pages)."""
    out: list[tuple[str, str, list[dict]]] = []
    for p in kept_pages(pages, skip_parts, start):
        part = str(p["part"])
        if not out or out[-1][0] != part:
            if any(v[0] == part for v in out):
                raise ValueError(f"part {part!r} comes back after another part")
            out.append((part, part_label(part, len(out) + 1), []))
        out[-1][2].append(p)
    return out


def marker(p: dict) -> str:
    return f'<page n="{p["part"]}:{p["page_num"]}"/>'


def body_text(p: dict) -> str:
    return (p.get("body") or "").replace(SOURCE_BREAK, WRITTEN_BREAK)


MANIFEST = RAW_DIR / "tafsir" / "manifest.json"
MARK = re.compile("[\u064b-\u0652\u0670]")
LETTER = re.compile("[\u0621-\u064a\u0671]")


def check_source(copy: str, manifest_path: Path = MANIFEST) -> dict:
    """The dataset's revision and each file of the copy, with whether it still matches the checksum
    recorded when it was downloaded (the publisher's own). Stops if pages.jsonl does not."""
    m = json.loads(manifest_path.read_text(encoding="utf-8"))["shamela4"]
    entry = m["copies"][f"shamela4-{copy}"]
    files = []
    for f in entry["files"]:
        path = RAW_DIR / "tafsir" / f["path"]
        files.append({"path": f"data/raw/tafsir/{f['path']}", "sha256": f["sha256"],
                      "matches_published_checksum": path.exists() and sha256_of(path) == f["sha256"]})
    pages = [f for f in files if f["path"].endswith("/pages.jsonl")]
    if not pages or not pages[0]["matches_published_checksum"]:
        raise SystemExit(f"shamela4-{copy}: pages.jsonl does not match the checksum in {manifest_path}")
    return {"dataset_revision": m["revision"], "revision_date": m["last_modified"][:10],
            "book": copy, "files": files}


def marks_per_letter(pages: list[dict]) -> float:
    letters = sum(len(LETTER.findall(p.get("body") or "")) for p in pages)
    return sum(len(MARK.findall(p.get("body") or "")) for p in pages) / letters if letters else 0.0


def kept_text(pages: list[dict], skip_parts: list[str], start: str | None = None) -> tuple[list[dict], str]:
    """The kept pages in order, and their text: each page's marker and its text."""
    kept = [p for _, _, vp in volumes(pages, skip_parts, start) for p in vp]
    return kept, "".join(marker(p) + body_text(p) for p in kept)


# ---------------------------------------------------------------- passages (tested)

def quran(db: Path) -> tuple[list[tuple[int, int]], list[list[str]]]:
    """Our ayahs in order, and each ayah's words."""
    con = sqlite3.connect(db)
    try:
        ayahs = [(s, a) for s, a in con.execute("SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no, ayah_no")]
        words: dict[tuple[int, int], list[str]] = {}
        for s, a, w in con.execute("SELECT surah_no, ayah_no, text FROM word WHERE kind = 'word' ORDER BY word_id"):
            words.setdefault((s, a), []).append(w)
    finally:
        con.close()
    return ayahs, [words.get(x, []) for x in ayahs]


def passage_cuts(by: str, text: str, ayahs, ayah_words, sura_by: str = "title",
                 printed_openings: bool = False, heading_marks: bool = False) -> tuple[list[tp.Cut], dict]:
    """Where each passage starts, in text order, and counts of how they were found. sura_by: "title"
    (surah titles are title tags), "line" (plain lines) or "title+line" (title tags, and a plain line
    for a surah with no title tag: al-Qurtubi); printed_openings: see tafsir_places;
    heading_marks: headings read with their vowel marks set aside."""
    stats: dict = {}
    if by == "anchor":
        cuts = tp.anchor_cuts(text, ayahs)
    elif by == "heading":
        cuts = tp.heading_cuts(text, heading_marks)
    elif by == "text":
        cuts, found = tp.text_cuts(text, ayahs, ayah_words)
        stats["ayahs_found_in_text"] = sum(1 for f in found if f)
    else:
        raise ValueError(by)
    if printed_openings:
        firsts = {s: [k for k in (tp.key(w) for w in ws) if k] for (s, a), ws in zip(ayahs, ayah_words) if a == 1}
        extra = tp.printed_openings(text, cuts, firsts)
        stats["printed_openings"] = len(extra)
        cuts = sorted(cuts + extra, key=lambda c: c.offset)
    at = {c.offset for c in cuts}
    if sura_by == "title":
        sura = tp.sura_cuts(text, cuts)
    elif sura_by == "line":
        sura = tp.sura_line_cuts(text, cuts)
    elif sura_by == "title+line":
        # A title found at a passage's own heading makes no opening, so that surah may have a line.
        sura = [c for c in tp.sura_cuts(text, cuts) if c.offset not in at]
        titled = {c.surah for c in sura}
        sura += [c for c in tp.sura_line_cuts(text, cuts) if c.surah not in titled]
    else:
        raise ValueError(sura_by)
    out = sorted(cuts + [c for c in sura if c.offset not in at], key=lambda c: c.offset)
    stats["surah_openings"] = len(out) - len(cuts)
    return out, stats


def place(c: tp.Cut) -> str:
    if c.first == 0:
        return f"{c.surah}:intro"
    return f"{c.surah}:{c.first}" if c.first == c.last else f"{c.surah}:{c.first}-{c.last}"


def passages(text: str, cuts: list[tp.Cut]) -> list[tuple[str, int, str]]:
    """(key, surah, text) for each passage in order; the text before the first cut is the work's
    opening. A key given twice gets #2, #3. Surahs must not go back."""
    starts: list[tuple[int, str, int]] = []
    if not cuts or cuts[0].offset > 0:
        starts.append((0, "intro", 0))
    seen: Counter = Counter()
    last_surah = 0
    for c in cuts:
        if c.surah < last_surah:
            raise ValueError(f"surah {c.surah} comes after surah {last_surah}")
        last_surah = c.surah
        k = place(c)
        seen[k] += 1
        starts.append((c.offset, k if seen[k] == 1 else f"{k}#{seen[k]}", c.surah))
    out = []
    for n, (off, k, surah) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(text)
        if end <= off:
            raise ValueError(f"{k}: an empty passage")
        out.append((k, surah, text[off:end]))
    return out


def parse_place(place: str) -> tuple[int, int, int, str]:
    """(surah, first ayah, last ayah, kind) of a passage key; ayahs 0 for an opening or ending."""
    m = PLACE.match(place)
    if not m:
        raise ValueError(f"not a passage key: {place}")
    if not m[1]:
        return 0, 0, 0, "work_intro"
    if m[2]:
        return int(m[1]), 0, 0, f"surah_{m[2]}"
    first = int(m[3])
    return int(m[1]), first, int(m[4]) if m[4] else first, "ayahs"


LINK_FIELDS = ["surah", "ayah", "place", "how"]


def ayah_links(places: list[str], ayahs: list[tuple[int, int]]) -> list[dict]:
    """Which passages explain each ayah, decided once here and written to links.csv (the database
    only copies it). places: the passage keys in book order.
        passage  the ayah is in the passage's range
        nearby   no passage's range has the ayah (a heading the print lacks, or an ayah too short to
                 find): the passage before it in its surah, or, at a surah's start, the one after"""
    ranges = []
    for p in places:
        s, a, b, kind = parse_place(p)
        if kind == "ayahs":
            ranges.append((s, a, b, p))
    by: dict[tuple[int, int], list[str]] = {}
    for s, a, b, p in ranges:
        for x in range(a, b + 1):
            by.setdefault((s, x), []).append(p)
    out = []
    for s, a in ayahs:
        if (s, a) in by:
            out += [{"surah": s, "ayah": a, "place": p, "how": "passage"} for p in by[(s, a)]]
            continue
        before = [r for r in ranges if r[0] == s and r[2] < a]
        after = [r for r in ranges if r[0] == s and r[1] > a]
        near = before[-1][3] if before else (after[0][3] if after else None)
        if near:
            out.append({"surah": s, "ayah": a, "place": near, "how": "nearby"})
    return out


def surah_of(key: str) -> int:
    m = PLACE.match(key)
    if not m:
        raise ValueError(f"not a passage key: {key}")
    return int(m[1]) if m[1] else 0


# ---------------------------------------------------------------- margins (tested)

def split_notes(footnotes: str) -> list[tuple[str, str]]:
    """(number, text) for each note of a page, cut where a line opens with (N). The texts joined give
    the field back; text before the first number, if any, is a note numbered ''."""
    starts = [(m.start(), str(int(m[1]))) for m in NOTE_START.finditer(footnotes)]  # number in ASCII
    if not starts or starts[0][0] != 0:
        starts.insert(0, (0, ""))
    out = []
    for k, (pos, num) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(footnotes)
        out.append((num, footnotes[pos:end]))
    return out


def exclude_reason(note: str) -> str:
    """Why a margin note is left out, or '' to keep it."""
    return "signed by the corrector" if CORRECTOR in note else ""


def margin_pages(vol_pages: list[dict]) -> tuple[list[tuple[str, str]], list[dict]]:
    """The margin records of a volume and the notes left out."""
    records, excluded = [], []
    for p in vol_pages:
        notes = split_notes(p.get("footnotes") or "")
        kept = []
        for num, text in notes:
            why = exclude_reason(text)
            if why:
                excluded.append({"volume": str(p["part"]), "page": str(p["page_num"]), "note": num,
                                 "chars": str(len(text)), "reason": why})
            else:
                kept.append(text)
        text = "".join(kept).replace(SOURCE_BREAK, WRITTEN_BREAK)
        if text.strip():
            records.append((f"margin:{p['part']}:{p['page_num']}", text))
    return records, excluded


# ---------------------------------------------------------------- files (tested)

def write_records(records: list[tuple[str, str]]) -> str:
    return "\n".join(f"## {place}\n\n{text}\n" for place, text in records)


def read_records(content: str) -> list[tuple[str, str]]:
    ms = list(HEAD.finditer(content))
    if not ms or ms[0].start() != 0:
        raise ValueError("a file must start with a heading")
    out = []
    for n, m in enumerate(ms):
        end = ms[n + 1].start() if n + 1 < len(ms) else len(content)
        tail = "\n\n" if n + 1 < len(ms) else "\n"
        chunk = content[m.end():end]
        if not chunk.endswith(tail):
            raise ValueError(f"{m[1]}: the record does not end as the format says")
        out.append((m[1], chunk[:-len(tail)]))
    return out


def merge_editions(old: str, rows: list[dict]) -> str:
    """editions.csv with these rows put in (by edition_id) and every other row kept, in its order:
    t04_qul_tafsir_import.py writes rows of its own to the same file."""
    old_rows = list(csv.DictReader(io.StringIO(old))) if old else []
    mine = {r["edition_id"]: r for r in rows}
    out = [mine.pop(r["edition_id"], r) for r in old_rows] + list(mine.values())
    return csv_text(EDITION_FIELDS, out)


def csv_text(fields: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def edition_files(ed: dict, pages: list[dict], cuts: list[tp.Cut]) -> tuple[dict[str, str], list[dict]]:
    """{file name: content} for one edition, and the margin notes left out."""
    files: dict[str, str] = {}
    excluded: list[dict] = []
    _, text = kept_text(pages, ed["skip_parts"], ed.get("start"))
    by_surah: dict[int, list[tuple[str, str]]] = {}
    for k, surah, t in passages(text, cuts):
        by_surah.setdefault(surah, []).append((k, t))
    for surah, recs in by_surah.items():
        files[f"{surah:03d}.md"] = write_records(recs)
    for _part, label, vp in volumes(pages, ed["skip_parts"], ed.get("start")):
        if ed["margins"]:
            records, ex = margin_pages(vp)
            excluded += ex
            if records:
                files[f"vol-{label}-margin.md"] = write_records(records)
    if ed["margins"]:
        files["excluded.csv"] = csv_text(EXCLUDED_FIELDS, excluded)
    return files, excluded


def prove(ed: dict, pages: list[dict], files: dict[str, str]) -> list[str]:
    """Problems, if the files do not give back the source: the passages of the surah files, in order,
    without their page markers are the kept pages' text in order (the source's line break written as
    WRITTEN_BREAK, which the source must not already hold, so that the change can be undone), and the
    markers are those pages; each key is a passage key, used once, in its surah's file; each margin
    record is the page's notes less the listed ones; the files read and write back to the same text."""
    errors = []
    if WRITTEN_BREAK != SOURCE_BREAK and any(WRITTEN_BREAK in (p.get(k) or "") for p in pages for k in ("body", "footnotes")):
        errors.append("the source already has the line break written for its own, so it could not be told back")
    vols = volumes(pages, ed["skip_parts"], ed.get("start"))
    kept, _ = kept_text(pages, ed["skip_parts"], ed.get("start"))
    surah_files = sorted(n for n in files if re.fullmatch(r"\d{3}\.md", n))
    names = set(surah_files)
    if ed["margins"]:
        names |= {f"vol-{label}-margin.md" for _, label, _ in vols} & set(files) | {"excluded.csv"}
    names |= {"links.csv"} & set(files)
    if set(files) != names:
        errors.append("there are files that are neither a surah's nor a volume's margins nor the links")
    recs = []
    for name in surah_files:
        for k, t in read_records(files[name]):
            recs.append((k, t))
            try:
                if surah_of(k) != int(name[:3]):
                    errors.append(f"{name}: {k} is not of this surah")
            except ValueError as e:
                errors.append(f"{name}: {e}")
    if len({k for k, _ in recs}) != len(recs):
        errors.append("a passage key is used twice")
    text = "".join(t for _, t in recs)
    if PAGE_MARK.sub("", text) != "".join(body_text(p) for p in kept):
        errors.append("the passages without the page markers are not the pages' text")
    if PAGE_MARK.findall(text) != [marker(p) for p in kept]:
        errors.append("the page markers are not the pages in order")
    listed = {(r["volume"], r["page"], r["note"]) for r in csv.DictReader(io.StringIO(files.get("excluded.csv", "")))}
    seen = set()
    for part, label, vp in vols:
        if not ed["margins"]:
            continue
        got = dict(read_records(files[f"vol-{label}-margin.md"])) if f"vol-{label}-margin.md" in files else {}
        for p in vp:
            notes = split_notes(p.get("footnotes") or "")
            if "".join(t for _, t in notes) != (p.get("footnotes") or ""):
                errors.append(f"margin {part}:{p['page_num']}: the notes do not give the field back")
            keep = []
            for num, t in notes:
                key = (str(p["part"]), str(p["page_num"]), num)
                if key in listed:
                    seen.add(key)
                else:
                    keep.append(t)
            want = "".join(keep).replace(SOURCE_BREAK, WRITTEN_BREAK)
            have = got.pop(f"margin:{p['part']}:{p['page_num']}", "")
            if have != (want if want.strip() else ""):
                errors.append(f"margin {part}:{p['page_num']}: not the page's notes less the listed ones")
        if got:
            errors.append(f"vol-{label}-margin.md: records for pages it does not have")
    if seen != listed:
        errors.append("excluded.csv lists notes that are not in the copy")
    for name, content in files.items():
        if name.endswith(".md") and write_records(read_records(content)) != content:
            errors.append(f"{name}: reading and writing again does not give the same text")
    return errors


# ---------------------------------------------------------------- run

KEPT_AS_IS = {"edition.json"}   # a description, rewritten on every import; everything else is guarded
# Written by t03_tafsir_quotes.py and t07_tafsir_scans.py: this import leaves them alone.
OTHER_SCRIPTS = {"quotes.csv", "scans.csv"}


def write_folder(folder: Path, files: dict[str, str], replace: bool) -> list[str]:
    """Write the edition's files. The text and the links are decided once: a file already there with
    different content, or one no longer made, is only replaced with --replace (the user's yes).
    Returns the names that changed."""
    old = {p.name: p.read_bytes() for p in folder.iterdir()
           if p.name not in KEPT_AS_IS | OTHER_SCRIPTS} if folder.exists() else {}
    new = {n: c.encode("utf-8") for n, c in files.items()}
    changed = sorted(n for n in old if old[n] != new.get(n))
    if changed and not replace:
        raise SystemExit(f"{folder.name}: {len(changed)} files would change ({', '.join(changed[:5])}"
                         f"{', ...' if len(changed) > 5 else ''}); run with --replace only with the user's yes")
    folder.mkdir(parents=True, exist_ok=True)
    for n in changed:
        if n not in new:
            (folder / n).unlink()
    for n, b in new.items():
        if old.get(n) != b:
            (folder / n).write_bytes(b)
    return changed


def import_edition(ed: dict, out_dir: Path, ayahs, ayah_words, replace: bool = False) -> dict:
    src = SHAMELA / ed["copy"] / "pages.jsonl"
    source = check_source(ed["copy"])
    labels = page_labels(ed["id"])
    pages = relabel(read_pages(src), labels)
    _, text = kept_text(pages, ed["skip_parts"], ed.get("start"))
    cuts, cut_stats = passage_cuts(ed["ayahs_by"], text, ayahs, ayah_words, ed.get("sura_by", "title"),
                                   ed.get("printed_openings", False), ed.get("heading_marks", False))
    files, excluded = edition_files(ed, pages, cuts)
    places = [k for n in sorted(files) if re.fullmatch(r"\d{3}\.md", n) for k, _ in read_records(files[n])]
    links = ayah_links(places, ayahs)
    files["links.csv"] = csv_text(LINK_FIELDS, links)
    errors = prove(ed, pages, files)
    if errors:
        raise SystemExit(f"{ed['id']}: the proof failed:\n  " + "\n  ".join(errors[:20]))
    folder = out_dir / ed["id"]
    changed = write_folder(folder, files, replace)
    # Read back from disk: the proof again, on the bytes written.
    back = {p.name: p.read_bytes().decode("utf-8") for p in folder.iterdir()
            if p.name not in KEPT_AS_IS | OTHER_SCRIPTS}
    errors = prove(ed, pages, back)
    if errors:
        raise SystemExit(f"{ed['id']}: the files on disk fail the proof:\n  " + "\n  ".join(errors[:20]))
    kept = kept_pages(pages, ed["skip_parts"], ed.get("start"))
    kept_ids = {p["page_id"] for p in kept}
    skipped = [p for p in pages if p["page_id"] not in kept_ids]
    cov = coverage(cuts, ayahs)
    checks = {"script": SCRIPT, "version": VERSION, "marks_per_letter": marks_per_letter(kept),
              "pages_kept": len(kept), "pages_left_out": len(skipped),
              "margin_notes_left_out": len(excluded), "passages": cov["passages"],
              "volumes_corrected": len(labels),
              "ayahs_nearby": cov["ayahs_in_no_passage"], "ayahs_twice": cov["ayahs_in_two_passages"]}
    about = tafsir_editions.record(dict(ed, author_name=ed["author"].split(" (")[0]), source, checks)
    (folder / "edition.json").write_bytes((json.dumps(about, indent=1, ensure_ascii=True) + "\n").encode("utf-8"))
    foot = sum(len(p.get("footnotes") or "") for p in kept)
    return {
        "edition": ed["id"], "copy": f"shamela4-{ed['copy']}", "sha256": sha256_of(src),
        "pages": len(pages), "pages_kept": len(kept), "pages_empty": sum(1 for p in kept if not (p.get("body") or "").strip()),
        "pages_left_out": len(skipped), "chars_left_out": sum(len(p.get("body") or "") for p in skipped),
        "volumes": len(volumes(pages, ed["skip_parts"], ed.get("start"))),
        "body_chars": sum(len(p.get("body") or "") for p in kept),
        "line_breaks": sum((p.get("body") or "").count(SOURCE_BREAK) for p in kept),
        "lf_in_body": sum((p.get("body") or "").count("\n") for p in kept),
        "footnote_chars": foot,
        "footnote_pages": sum(1 for p in kept if (p.get("footnotes") or "").strip()),
        "margin_notes": sum(len(split_notes(p.get("footnotes") or "")) for p in kept if (p.get("footnotes") or "").strip()) if ed["margins"] else 0,
        "margin_notes_left_out": len(excluded),
        "margin_chars_left_out": sum(int(r["chars"]) for r in excluded),
        "files_replaced": len(changed), "volumes_corrected": len(labels),
        "files": len(files), "bytes": sum(len(c.encode("utf-8")) for c in files.values()),
        **cut_stats, **coverage(cuts, ayahs),
    }


def coverage(cuts: list[tp.Cut], ayahs: list[tuple[int, int]]) -> dict:
    """How the passages cover our ayahs: counts only."""
    ayah_cuts = [c for c in cuts if c.first > 0]
    n: Counter = Counter()
    for c in ayah_cuts:
        for a in range(c.first, c.last + 1):
            n[(c.surah, a)] += 1
    known = set(ayahs)
    return {
        "passages": len(ayah_cuts),
        "passages_on_one_ayah": sum(1 for c in ayah_cuts if c.first == c.last),
        "widest_passage": max((c.last - c.first + 1 for c in ayah_cuts), default=0),
        "ayahs_in_no_passage": sum(1 for x in ayahs if n[x] == 0),
        "ayahs_in_two_passages": sum(1 for x in ayahs if n[x] > 1),
        "keys_out_of_order": sum(1 for x, y in zip(ayah_cuts, ayah_cuts[1:])
                                 if (y.surah, y.first) <= (x.surah, x.last)),
        "keys_not_an_ayah": sum(1 for c in ayah_cuts if (c.surah, c.first) not in known or (c.surah, c.last) not in known),
    }


def write_report(results: list[dict], path: Path) -> None:
    lines = [f"# {SCRIPT} v{VERSION}", "",
             f"Line breaks written as {'CR, as the source has them' if WRITTEN_BREAK == chr(13) else 'LF'}.", "",
             "| edition | pages | kept | empty | left out (pages / chars) | body chars | CR | footnote chars "
             "| margin notes | left out | files | bytes |",
             "|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in results:
        lines.append(f"| {r['edition']} | {r['pages']} | {r['pages_kept']} | {r['pages_empty']} | "
                     f"{r['pages_left_out']} / {r['chars_left_out']} | {r['body_chars']} | {r['line_breaks']} | "
                     f"{r['footnote_chars']} | {r['margin_notes']} | {r['margin_notes_left_out']} | {r['files']} | {r['bytes']} |")
    cols = ["passages", "passages_on_one_ayah", "widest_passage", "surah_openings", "ayahs_in_no_passage",
            "ayahs_in_two_passages", "keys_out_of_order", "keys_not_an_ayah", "ayahs_found_in_text", "printed_openings"]
    lines += ["", "Passages:", "", "| edition | " + " | ".join(c.replace("_", " ") for c in cols) + " |",
              "|---|" + "---:|" * len(cols)]
    for r in results:
        lines.append(f"| {r['edition']} | " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    lines += ["", "Proof passed for every edition: the files give back every kept page's text and the kept "
              "margin notes, character for character."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(results, indent=1), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description="Import the tafsir editions into data/text/tafsir.")
    ap.add_argument("--replace", action="store_true",
                    help="replace text or link files that differ from what is there (only with the user's yes)")
    args = ap.parse_args(argv)
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    ayahs, ayah_words = quran(CONTENT_DB)
    results = []
    for ed in EDITIONS:
        r = import_edition(ed, TEXT_DIR, ayahs, ayah_words, args.replace)
        results.append(r)
        print(f"{ed['id']}: {r['pages_kept']} pages, {r['passages']} passages, {r['files']} files, "
              f"{r['bytes']:,} bytes; margin notes left out {r['margin_notes_left_out']}")
    rows = [{"edition_id": ed["id"], "work": ed["work"], "title": ed["title"], "author": ed["author"],
             "print": ed["print"], "source": r["copy"], "shamela_id": ed["shamela_id"], "pages_sha256": r["sha256"],
             "ayahs_by": ed["ayahs_by"], "left_out": ed["left_out"]} for ed, r in zip(EDITIONS, results)]
    path = TEXT_DIR / "editions.csv"
    path.write_bytes(merge_editions(path.read_bytes().decode("utf-8") if path.exists() else "", rows).encode("utf-8"))
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    write_report(results, REPORTS_DIR / "t01_tafsir_import.md")
    print("Proof passed. Report: output/reports/t01_tafsir_import.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
