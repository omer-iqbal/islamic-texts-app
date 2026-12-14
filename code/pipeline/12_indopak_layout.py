"""12 - IndoPak mushaf: the Qudratullah 610-page, 15-line layout.

Places every word on its page and line of the IndoPak mushaf as printed by
Qudratullah Company, Lahore, beside the Madinah layout of script 10 (which
this script does not touch), and stores each word's IndoPak text, drawn with
the Indopak Nastaleeq font (the one Quran.com uses for its IndoPak text).
Word ids and keys are QUL's, the same as ours, so taps, the Word screen and
the Lane links work unchanged.
Version 1 used the KFGQPC Nastaleeq text, layout and font; IndoPak readers
could not read that font (decision of 2026-12-14).
Decisions: code/docs/indopak-mushaf.md.

Reads
    tarteel/qudratullah-indopak-15-lines.db    layout (raw): one row per line,
                                               with first/last word id, surah
                                               headers and basmalas included
    tarteel/indopak-nastaleeq-word-by-word.db  IndoPak text, one row per word id
    fonts/Indopak Nastaleeq font.ttf           the font (cmap only; not in samples)
    data/overrides/indopak_layout_fixes.csv   hand-checked layout fixes
    output/content/content.sqlite       word (built by 01), division madinah_juz (11)
    (mushaf 'madinah' is not needed: script 10 and this one write their own rows)

Checks (any failure: exit code 1, nothing written)
    info      610 pages of 15 lines
    words     one text row per word id of the word table, location and
              surah:ayah:word equal to our key, no empty text; every
              ayah-end marker holds its number as one of the font's own
              glyphs (Private Use Area, U+E000..U+F8FF), no letters and no
              digits; no ordinary word holds a digit
    font      every code point of the text is in the font's cmap (U+00A0,
              replaced by a space, excepted)
    fixes     each fix names the value the raw layout holds now (none needed
              for this layout; the file stays for later downloads)
    lines     line numbers 1..n per page; types ayah, surah_name or
              basmallah; ayah lines have first <= last word id
    words     after the fixes, every word id exactly once, in order
    headers   each surah's first word has its surah header (and basmala,
              except surahs 1 and 9) on the lines just before it, on its
              page; any the layout leaves out are put in; then every page has
              15 lines except the expected short pages
    pages     no page ends inside an ayah (study plans rely on this)
    juz       each IndoPak para starts at the top of a page: the page-top
              ayah nearest the Madinah juz start; where they differ, as
              expected (the usual IndoPak para starts)

Writes (the rows of mushaf 'indopak' only; tables in quran_schema.py)
    mushaf, mushaf_name                               the mushaf: 610 pages of 15 lines
    mushaf_word(mushaf_id, word_id, page, line, text, glyph)
                                                      every word: page, line, IndoPak text
    mushaf_line(mushaf_id, page, line, line_type, is_centered, surah_no,
                first_word_id, last_word_id)          headers and basmalas included
    division 'indopak_juz' (name juz, mushaf indopak) and its division_unit
                                                      rows: the 30 IndoPak paras

Reports
    output/reports/12_indopak_layout.md     counts and keys only (no text)

Usage (from the project root, after 01 and 11)
    python code/pipeline/12_indopak_layout.py
    python code/pipeline/12_indopak_layout.py --samples
"""

from __future__ import annotations

import csv
import os
import sqlite3
import struct
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import quran_schema  # noqa: E402

SCRIPT = "12_indopak_layout.py"
VERSION = "3.1"

LAYOUT_DB = Path("tarteel") / "qudratullah-indopak-15-lines.db"
TEXT_DB = Path("tarteel") / "indopak-nastaleeq-word-by-word.db"
FONT = Path("fonts") / "Indopak Nastaleeq font.ttf"
FIXES_CSV = "indopak_layout_fixes.csv"
PAGES = 610
LINES_PER_PAGE = 15
# Pages with fewer than 15 lines: the two opening pages and the last page.
SHORT_PAGES = {1: 8, 2: 8, 610: 10}
SURAHS = 114
NO_BASMALA = {1, 9}
NBSP = " "
# Any decimal digit (Arabic-Indic, Extended, ASCII): the text writes numbers as font glyphs instead.
DIGIT_CATEGORY = "Nd"
FONT_GLYPHS = range(0xE000, 0xF900)  # Private Use Area: the font's own glyphs (ayah numbers, some marks)
AYAH_NUMBER_BASE = 0xF4FF  # most ayah-end markers hold U+F4FF + the ayah number
# The plain circled numbers 1..286 (U+F500..U+F61D); U+F61E is the circle
# with no number. Other ayah-end glyphs (U+F631 on) draw a number with a
# sajdah or pause sign and are not checked here.
PLAIN_NUMBERS = range(AYAH_NUMBER_BASE + 1, AYAH_NUMBER_BASE + 287)
EMPTY_CIRCLE = "\uF61E"
# The source numbers al-Fatiha by the count that leaves the basmala out:
# 1:1 ends with the empty circle and 1:2..1:6 with the numbers 1..5 (1:7,
# which is ayah 7 in both counts, is right). We follow the Kufan count of
# our word table and of the Madinah mushaf, where the basmala is ayah 1.
# Each fix names the glyph the download holds now, so a corrected download
# fails here instead of being changed twice. (Found by the user, 2026-12-14.)
FATIHA_NUMBER_FIXES = {f"1:{a}": EMPTY_CIRCLE if a == 1 else chr(AYAH_NUMBER_BASE + a - 1) for a in range(1, 7)}
# Madinah juz start -> IndoPak para start, where they differ (ayah keys).
MUSHAF = ("indopak", 610, 15, "indopak_nastaleeq")  # mushaf_id, pages, lines per page, font
# provenance names of the tables before 3.0 (indopak_word, indopak_line)
OLD_PROVENANCE = ["indopak_line", "indopak_word.page_line", "indopak_word.text", "indopak_juz"]
# the IndoPak paras: division_id, name, mushaf_id, source, sort (table division)
JUZ_DIVISION = ("indopak_juz", "juz", "indopak",
                "Qudratullah IndoPak layout: the page-top ayah nearest each Madinah juz start", 100)
NAMES = [("en", "IndoPak", 1)]
JUZ_DIFFERENCES = {4: "3:92", 7: "5:83", 11: "9:94", 14: "15:2", 20: "27:60", 21: "29:45", 23: "36:22"}


@dataclass
class Line:
    page: int
    line: int
    kind: str
    centered: int
    first: int | None
    last: int | None
    surah: int | None


@dataclass
class Word:
    key: str
    surah: int
    ayah: int
    position: int
    kind: str


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    stats: Counter = field(default_factory=Counter)
    lines: list[Line] = field(default_factory=list)  # with headers, renumbered
    place: dict[int, tuple[int, int]] = field(default_factory=dict)
    text: dict[int, str] = field(default_factory=dict)
    juz: list[tuple[int, int, int, int]] = field(default_factory=list)  # juz, surah, ayah, page
    partial: bool = False


def _int(value) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def load_layout(path: Path) -> tuple[tuple | None, list[Line]]:
    con = common.open_raw_sqlite(path)
    try:
        info = con.execute("SELECT name, number_of_pages, lines_per_page, font_name FROM info").fetchall()
        rows = con.execute(
            "SELECT page_number, line_number, line_type, is_centered, first_word_id, last_word_id, surah_number "
            "FROM pages ORDER BY page_number, line_number").fetchall()
    finally:
        con.close()
    lines = [Line(int(p), int(n), t, int(c or 0), _int(f), _int(la), _int(s)) for p, n, t, c, f, la, s in rows]
    return (info[0] if len(info) == 1 else None), lines


def load_text(path: Path) -> list[tuple]:
    con = common.open_raw_sqlite(path)
    try:
        return con.execute("SELECT id, location, surah, ayah, word, text FROM words ORDER BY id").fetchall()
    finally:
        con.close()


def load_content(db: Path) -> tuple[dict[int, Word], dict[tuple[int, int], int] | None]:
    """The words, and each ayah's Madinah juz (division madinah_juz, by 11; None if missing)."""
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        words = {q: Word(f"{s}:{a}:{p}", s, a, p, kind) for q, s, a, p, kind in con.execute(
            "SELECT word_id, surah_no, ayah_no, word_position, kind FROM word")}
        if not con.execute("SELECT count(*) FROM sqlite_master WHERE name = 'division_unit'").fetchone()[0]:
            return words, None
        juz = {(s, a): j for s, a, j in con.execute(
            "SELECT a.surah_no, a.ayah_no, u.seq FROM ayah a JOIN division_unit u ON u.division_id = 'madinah_juz' "
            "AND (a.surah_no, a.ayah_no) BETWEEN (u.first_surah_no, u.first_ayah_no) AND (u.last_surah_no, u.last_ayah_no)")}
    finally:
        con.close()
    return words, juz or None


def load_fixes(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def font_codepoints(path: Path) -> set[int]:
    """Code points in a TrueType font's cmap (formats 4 and 12)."""
    b = path.read_bytes()
    n = struct.unpack(">H", b[4:6])[0]
    tables = {b[12 + 16 * i:16 + 16 * i]: struct.unpack(">I", b[20 + 16 * i:24 + 16 * i])[0] for i in range(n)}
    off = tables[b"cmap"]
    cps: set[int] = set()
    for i in range(struct.unpack(">H", b[off + 2:off + 4])[0]):
        s = off + struct.unpack(">I", b[off + 8 + 8 * i:off + 12 + 8 * i])[0]
        fmt = struct.unpack(">H", b[s:s + 2])[0]
        if fmt == 4:
            seg2 = struct.unpack(">H", b[s + 6:s + 8])[0]
            ends = struct.unpack(f">{seg2 // 2}H", b[s + 14:s + 14 + seg2])
            starts = struct.unpack(f">{seg2 // 2}H", b[s + 16 + seg2:s + 16 + 2 * seg2])
            for a, z in zip(starts, ends):
                cps.update(range(a, z + 1))
        elif fmt == 12:
            for g in range(struct.unpack(">I", b[s + 12:s + 16])[0]):
                a, z = struct.unpack(">II", b[s + 16 + 12 * g:s + 24 + 12 * g])
                cps.update(range(a, z + 1))
    cps.discard(0xFFFF)
    return cps


def check_text(rows: list[tuple], words: dict[int, Word], font: set[int] | None, res: Result) -> None:
    err = res.errors.append
    seen = Counter(r[0] for r in rows)
    repeated = sorted(q for q, n in seen.items() if n > 1)
    missing = sorted(set(words) - set(seen))
    unknown = sorted(set(seen) - set(words))
    mismatched, empty, bad_end, digit_in_word = [], [], [], []
    for qid, location, s, a, w, text in rows:
        word = words.get(qid)
        if word is None:
            continue
        if location != word.key or f"{s}:{a}:{w}" != word.key:
            mismatched.append(word.key)
        if not text or not text.strip():
            empty.append(word.key)
            continue
        digits = [c for c in text if unicodedata.category(c) == DIGIT_CATEGORY]
        if word.kind == "ayah_end":
            letters = [c for c in text if unicodedata.category(c) == "Lo"]
            glyphs = [c for c in text if ord(c) in FONT_GLYPHS]
            if letters or digits or not glyphs:
                bad_end.append(word.key)
        elif digits:
            digit_in_word.append(word.key)
    problems = [f"{len(x)} {what}" + (f" (first {x[0]})" if x else "")
                for what, x in (("repeated ids", repeated), ("word ids missing", missing),
                                ("ids not in the word table", unknown), ("keys differ", mismatched),
                                ("empty texts", empty), ("ayah-end markers without a number glyph, or with a letter or digit", bad_end),
                                ("words holding a digit", digit_in_word)) if x]
    if problems:
        err("words: " + ", ".join(problems))
        return
    res.text = {r[0]: r[5].strip().replace(NBSP, " ") for r in rows}
    fix_fatiha_numbers(res.text, words, res)
    if res.errors:
        return
    res.checks.append(f"words: {len(rows)} IndoPak texts, one per word id, every key equal to ours; "
                      f"all {sum(1 for w in words.values() if w.kind == 'ayah_end')} ayah-end markers "
                      "hold a number glyph and no letter or digit")
    st = res.stats
    st["texts with a no-break space (replaced by a space)"] = sum(1 for r in rows if NBSP in r[5])
    st["texts with an inner space (one word, written in two parts)"] = sum(
        1 for t in res.text.values() if " " in t)
    st["words holding a font glyph (U+E000..U+F8FF)"] = sum(
        1 for q, t in res.text.items() if words[q].kind == "word" and any(ord(c) in FONT_GLYPHS for c in t))
    st["ayah-end markers holding U+F4FF + their ayah number"] = sum(
        1 for q, t in res.text.items()
        if words[q].kind == "ayah_end" and chr(AYAH_NUMBER_BASE + words[q].ayah) in t)
    wrong = [w.key for q, w in sorted(words.items()) if w.kind == "ayah_end" and q in res.text
             and (EMPTY_CIRCLE in res.text[q]
                  or {c for c in res.text[q] if ord(c) in PLAIN_NUMBERS} - {chr(AYAH_NUMBER_BASE + w.ayah)})]
    if wrong:
        err(f"words: {len(wrong)} ayah-end markers draw another ayah's number or none, first {wrong[:5]}")
        return
    res.checks.append("words: every ayah-end marker with a plain circled number draws its own ayah's number")
    if font is None:
        res.checks.append("font: not checked (no font file in this input folder)")
        return
    used = Counter(c for t in res.text.values() for c in t if c != " ")
    absent = sorted(c for c in used if ord(c) not in font)
    if absent:
        err(f"font: {len(absent)} code points not in the font, first "
            + ", ".join(f"U+{ord(c):04X}" for c in absent[:5]))
    else:
        res.checks.append(f"font: all {len(used)} distinct code points of the text are in the font")


def fix_fatiha_numbers(text: dict[int, str], words: dict[int, Word], res: Result) -> None:
    """Gives al-Fatiha's ayah-end markers their own numbers (FATIHA_NUMBER_FIXES)."""
    ends = {f"{w.surah}:{w.ayah}": q for q, w in words.items() if w.kind == "ayah_end" and w.surah == 1}
    done = 0
    for ayah, raw in FATIHA_NUMBER_FIXES.items():
        q = ends.get(ayah)
        if q is None or q not in text:
            continue  # al-Fatiha is not in this input (a unit test); missing ids fail elsewhere
        if text[q].count(raw) != 1:
            res.errors.append(f"fatiha numbers: {ayah}'s marker no longer holds U+{ord(raw):04X}; "
                              "the download changed: check al-Fatiha's numbers again and update the fixes")
            continue
        text[q] = text[q].replace(raw, chr(AYAH_NUMBER_BASE + int(ayah.split(":")[1])))
        done += 1
    if done:
        res.checks.append(f"fatiha numbers: {done} ayah-end markers of al-Fatiha given their own numbers "
                          "(the source leaves the basmala unnumbered)")
    res.stats["al-Fatiha ayah numbers corrected"] = done


def apply_fixes(lines: list[Line], fixes: list[dict], words: dict[int, Word], res: Result) -> list[Line]:
    """Hand-checked fixes (data/overrides/indopak_layout_fixes.csv), each
    naming the raw value it replaces, so a changed download is caught.
    Fields: first_word / last_word set a line's first or last word;
    split ends the line (whose last word is raw_key) before fixed_key, and
    puts the rest on a new line after it."""
    by_key = {w.key: q for q, w in words.items()}
    at = {(ln.page, ln.line): ln for ln in lines}
    after: dict[int, Line] = {}  # id(line) -> new line that follows it
    done = []
    for fx in fixes:
        where = f"page {fx['page']} line {fx['line']} {fx['field']}"
        ln = at.get((int(fx["page"]), int(fx["line"])))
        if ln is None:
            if not res.partial:
                res.errors.append(f"fixes: {where}: no such line")
            continue
        if fx["field"] not in ("first_word", "last_word", "split"):
            res.errors.append(f"fixes: {where}: unknown field")
            continue
        attr = "first" if fx["field"] == "first_word" else "last"
        now = words[getattr(ln, attr)].key if getattr(ln, attr) in words else None
        target = by_key.get(fx["fixed_key"])
        inside = target is not None and ln.first < target <= ln.last
        if now != fx["raw_key"] or target is None or (fx["field"] == "split" and not inside):
            res.errors.append(f"fixes: {where} is {now}, the fix expects {fx['raw_key']} -> {fx['fixed_key']}; "
                              "the download changed: review the fix")
            continue
        if fx["field"] == "split":
            after[id(ln)] = Line(ln.page, ln.line, "ayah", 0, target, ln.last, None)
            ln.last = target - 1
        else:
            setattr(ln, attr, target)
        done.append(where)
    if done:
        res.checks.append(f"fixes: {len(done)} applied ({'; '.join(done)}), each from the value the raw layout holds")
    res.stats["layout fixes applied"] = len(done)
    out = []
    for ln in lines:
        out.append(ln)
        if id(ln) in after:
            out.append(after[id(ln)])
    return out


def add_headers(lines: list[Line], words: dict[int, Word]) -> tuple[list[Line], int, list[str]]:
    """Make sure each surah's first word has its surah header (and basmala,
    except surahs 1 and 9) on the lines just before it, on its page: keep the
    layout's own, put in any it leaves out, and renumber the pages' lines.
    Returns the lines, how many header or basmala lines were put in, and the
    header or basmala lines found anywhere else (an error)."""
    out: list[Line] = []
    added = 0
    stray: list[str] = []
    pending: list[Line] = []  # header and basmala lines waiting for their surah's first word
    for ln in lines:
        if ln.kind != "ayah":
            pending.append(ln)
            continue
        w = words[ln.first]
        if (w.ayah, w.position) == (1, 1):
            want = ["surah_name"] + ([] if w.surah in NO_BASMALA else ["basmallah"])
            have = [x.kind for x in pending if x.page == ln.page]
            if have == want and pending[0].surah in (None, w.surah):
                out.extend(Line(x.page, 0, x.kind, x.centered, None, None, w.surah if x.kind == "surah_name" else None)
                           for x in pending)
            else:
                stray += [f"page {x.page} line {x.line}" for x in pending]
                for kind in want:
                    out.append(Line(ln.page, 0, kind, 1, None, None, w.surah if kind == "surah_name" else None))
                    added += 1
        else:
            stray += [f"page {x.page} line {x.line}" for x in pending]
        pending = []
        out.append(Line(ln.page, 0, ln.kind, ln.centered, ln.first, ln.last, ln.surah))
    stray += [f"page {x.page} line {x.line}" for x in pending]
    count: Counter = Counter()
    for ln in out:
        count[ln.page] += 1
        ln.line = count[ln.page]
    return out, added, stray


def check(info, lines: list[Line], words: dict[int, Word], juz_of: dict, fixes: list[dict],
          partial: bool, res: Result) -> None:
    err = res.errors.append
    if info is None:
        err("info: expected exactly one row")
    elif (info[1], info[2]) != (PAGES, LINES_PER_PAGE):
        err(f"info: {info[1]} pages of {info[2]} lines, expected {PAGES} of {LINES_PER_PAGE}")

    by_page: dict[int, list[int]] = defaultdict(list)
    for ln in lines:
        by_page[ln.page].append(ln.line)
    last_page = max(by_page) if partial and by_page else PAGES
    if sorted(by_page) != list(range(1, last_page + 1)):
        err(f"pages: not 1..{last_page}")
    bad = [p for p, ns in sorted(by_page.items()) if ns != list(range(1, len(ns) + 1))]
    if bad:
        err(f"pages: line numbers not 1..n on {len(bad)} pages, first {bad[:5]}")
    bad_lines = [f"page {ln.page} line {ln.line}" for ln in lines
                 if not ((ln.kind == "ayah" and ln.first is not None and ln.last is not None and ln.first <= ln.last)
                         or (ln.kind == "surah_name" and ln.surah is not None and ln.first is None)
                         or (ln.kind == "basmallah" and ln.first is None))]
    if bad_lines:
        err(f"lines: {len(bad_lines)} malformed, first {bad_lines[:5]}")
    if res.errors:
        return
    res.checks.append(f"lines: {len(lines)} lines on {len(by_page)} pages, every one well formed, "
                      "numbered 1..n on each page")
    res.stats["raw layout lines: ayah"] = sum(1 for ln in lines if ln.kind == "ayah")
    res.stats["raw layout lines: surah_name"] = sum(1 for ln in lines if ln.kind == "surah_name")
    res.stats["raw layout lines: basmallah"] = sum(1 for ln in lines if ln.kind == "basmallah")

    res.partial = partial
    lines = apply_fixes(lines, fixes, words, res)
    if res.errors:
        return

    sequence = [q for ln in lines if ln.kind == "ayah" for q in range(ln.first, ln.last + 1)]
    if sequence != sorted(words):
        seen = Counter(sequence)
        repeated = sorted(q for q, n in seen.items() if n > 1)
        missing = sorted(set(words) - set(seen))
        detail = f"{len(repeated)} repeated, {len(missing)} missing"
        if repeated:
            detail += f", first repeated {words[repeated[0]].key if repeated[0] in words else repeated[0]}"
        err(f"words: word ids not each exactly once in order ({detail})")
        return
    res.checks.append(f"words: {len(sequence)} word ids (ayah-end markers included) each once, in reading order")

    full, added, stray = add_headers(lines, words)
    if stray:
        err(f"headers: {len(stray)} header or basmala lines not just before their surah's first word, "
            f"first {stray[:5]}")
        return
    res.stats["header and basmala lines put in (left out by the layout)"] = added
    res.lines = full
    for ln in full:
        if ln.kind == "ayah":
            for q in range(ln.first, ln.last + 1):
                res.place[q] = (ln.page, ln.line)
    count = Counter(ln.page for ln in full)
    wrong = [(p, n) for p, n in sorted(count.items()) if n != SHORT_PAGES.get(p, LINES_PER_PAGE)
             and not (partial and p == last_page)]
    headers = [ln.surah for ln in full if ln.kind == "surah_name"]
    first_surah = min(w.surah for w in words.values())
    if headers != list(range(first_surah, first_surah + len(headers))) or (not partial and len(headers) != SURAHS):
        err(f"headers: {len(headers)} surah headers, not in order")
    if wrong:
        err(f"headers: with headers and basmalas in place, {len(wrong)} pages have an unexpected line count, "
            f"first {wrong[:5]} (expected 15, or {SHORT_PAGES})")
        return
    res.checks.append(f"headers: {len(headers)} surah headers and "
                      f"{sum(1 for ln in full if ln.kind == 'basmallah')} basmalas just before the surahs' "
                      f"first words ({added} put in); every page has 15 lines except {SHORT_PAGES}")

    page_last: dict[int, int] = {}
    page_first: dict[int, int] = {}
    for ln in full:
        if ln.kind == "ayah":
            page_first.setdefault(ln.page, ln.first)
            page_last[ln.page] = ln.last
    mid = [p for p, q in sorted(page_last.items()) if words[q].kind != "ayah_end"]
    if mid:
        err(f"pages: {len(mid)} pages end inside an ayah, first {mid[:5]}")
        return
    res.checks.append(f"pages: all {len(page_last)} pages end at the end of an ayah")

    # IndoPak para starts: the page-top ayah nearest each Madinah juz start.
    tops = sorted(page_first.values())
    madinah: dict[int, int] = {}
    for q in sorted(words):
        madinah.setdefault(juz_of[(words[q].surah, words[q].ayah)], q)
    differ = {}
    for j, q in sorted(madinah.items()):
        if j == min(madinah) and partial and q != 1:
            continue
        top = min(tops, key=lambda t: (abs(t - q), t))
        w = words[top]
        res.juz.append((j, w.surah, w.ayah, res.place[top][0]))
        if top != q:
            differ[j] = f"{w.surah}:{w.ayah}"
    expected = {j: k for j, k in JUZ_DIFFERENCES.items() if j in madinah}
    if differ != expected:
        err(f"juz: IndoPak para starts differ from the Madinah juz at {differ}, expected {expected}")
        return
    res.checks.append(f"juz: {len(res.juz)} paras, each at the top of a page; {len(differ)} start at another "
                      f"ayah than the Madinah juz, as expected ({', '.join(f'{j}: {k}' for j, k in differ.items())})")

    st = res.stats
    st["pages"] = len(count)
    for ln in full:
        st[f"lines: {ln.kind}"] += 1
    st["lines centred"] = sum(ln.centered for ln in full)
    st["surahs starting on line 1 of a page (header on lines 1-2)"] = sum(
        1 for ln in full if ln.kind == "surah_name" and ln.line == 1 and ln.page > 1)
    pages_of_ayah: dict[tuple[int, int], set] = defaultdict(set)
    for q, (p, _) in res.place.items():
        pages_of_ayah[(words[q].surah, words[q].ayah)].add(p)
    st["ayahs continuing onto the next page"] = sum(1 for v in pages_of_ayah.values() if len(v) > 1)


def provenance_root(*paths: Path) -> Path:
    """The project root, or (inputs copied elsewhere, as in tests) the folder
    that holds them all."""
    if all(p.resolve().is_relative_to(common.PROJECT_ROOT) for p in paths):
        return common.PROJECT_ROOT
    return Path(os.path.commonpath([p.resolve() for p in paths]))


def juz_units(starts: list[tuple[int, int, int, int]], words: dict[int, Word]) -> list[tuple]:
    """The paras as units (juz, (first surah, ayah), (last surah, ayah)): each runs to the ayah
    before the next para's first, the last to the last ayah of the word table."""
    ayahs = sorted({(w.surah, w.ayah) for w in words.values()})
    at = {k: i for i, k in enumerate(ayahs)}
    firsts = [(j, (s, a)) for j, s, a, _page in sorted(starts)]
    return [(j, first, ayahs[at[firsts[k + 1][1]] - 1] if k + 1 < len(firsts) else ayahs[-1])
            for k, (j, first) in enumerate(firsts)]


def run(raw: Path, db: Path, reports: Path, partial: bool, overrides: Path = common.OVERRIDES_DIR) -> int:
    layout_path, text_path, font_path = raw / LAYOUT_DB, raw / TEXT_DB, raw / FONT
    fixes_path = overrides / FIXES_CSV
    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    needed = [layout_path, text_path, fixes_path, db] + ([] if partial else [font_path])
    for p in needed:
        if not p.exists():
            print(f"  FAIL missing input {p}" + (" (run 01 first)" if p == db else ""))
            return 1
    info, lines = load_layout(layout_path)
    words, juz_of = load_content(db)
    if juz_of is None:
        print("  FAIL no division madinah_juz in the database (run 11 first): the paras are checked against it")
        return 1
    res = Result()
    font = font_codepoints(font_path) if font_path.exists() else None
    check_text(load_text(text_path), words, font, res)
    if not res.errors:
        check(info, lines, words, juz_of, load_fixes(fixes_path), partial, res)
    if res.errors:
        for e in res.errors:
            print(f"  FAIL {e}")
        print("Nothing written.")
        return 1

    mushaf_id = MUSHAF[0]
    con = common.connect(db)
    try:
        quran_schema.ensure(con, ["mushaf", "mushaf_name", "mushaf_word", "mushaf_line",
                                  "division", "division_unit", "division_unit_name"])
        quran_schema.drop_legacy(con, ["indopak_word", "indopak_line", "indopak_juz"])
        with con:
            mine = "SELECT division_id FROM division WHERE mushaf_id = ?"
            for t in ("division_unit_name", "division_unit", "division"):
                con.execute(f"DELETE FROM {t} WHERE division_id IN ({mine})", (mushaf_id,))
            con.execute("DELETE FROM mushaf_word WHERE mushaf_id = ?", (mushaf_id,))
            con.execute("DELETE FROM mushaf_line WHERE mushaf_id = ?", (mushaf_id,))
            con.execute("DELETE FROM mushaf_name WHERE mushaf_id = ?", (mushaf_id,))
            con.execute("INSERT INTO mushaf VALUES (?,?,?,?) ON CONFLICT (mushaf_id) DO UPDATE SET "
                        "page_count = excluded.page_count, lines_per_page = excluded.lines_per_page, "
                        "font = excluded.font", MUSHAF)
            con.executemany("INSERT INTO mushaf_name VALUES (?,?,?,?)", [(mushaf_id, *n) for n in NAMES])
            con.executemany("INSERT INTO mushaf_word VALUES (?,?,?,?,?,NULL)",
                            [(mushaf_id, q, p, n, res.text[q]) for q, (p, n) in sorted(res.place.items())])
            con.executemany("INSERT INTO mushaf_line VALUES (?,?,?,?,?,?,?,?)", [
                (mushaf_id, ln.page, ln.line, ln.kind, ln.centered, ln.surah, ln.first, ln.last) for ln in res.lines])
            con.execute("INSERT INTO division VALUES (?,?,?,?,?)", JUZ_DIVISION)
            con.executemany("INSERT INTO division_unit VALUES (?,?,?,?,?,?)",
                            [(JUZ_DIVISION[0], j, *first, *last) for j, first, last in juz_units(res.juz, words)])
            n = con.execute("SELECT count(*) FROM mushaf_word WHERE mushaf_id = ?", (mushaf_id,)).fetchone()[0]
            if n != len(words):
                raise RuntimeError(f"{n} IndoPak words written for {len(words)} words")
            con.execute("ANALYZE")
            root = provenance_root(layout_path, text_path, fixes_path)
            common.record_provenance(con, ["mushaf.indopak", "mushaf_line.indopak", "division.indopak_juz",
                                           "mushaf_word.indopak.page_line"],
                                     [layout_path, fixes_path], root, SCRIPT, VERSION)
            common.record_provenance(con, ["mushaf_word.indopak.text"], [text_path], root, SCRIPT, VERSION)
            con.executemany("DELETE FROM provenance WHERE table_name = ?", [(t,) for t in OLD_PROVENANCE])
    except RuntimeError as e:
        print(f"  FAIL {e}")
        print("Nothing written.")
        return 1
    finally:
        con.close()

    write_report(reports, res, info, [layout_path, text_path] + ([font_path] if font else []), raw, partial)
    for c in res.checks:
        print(f"  ok   {c}")
    for k in sorted(res.stats):
        print(f"  {k:62} {res.stats[k]:7,d}")
    print(f"Report: {reports / '12_indopak_layout.md'}")
    return 0


def write_report(reports: Path, res: Result, info: tuple, sources: list[Path], raw: Path, partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    out = [
        "# 12 IndoPak mushaf layout", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run** (data/samples)." if partial else "Full run on data/raw."), "",
        f"Layout: {info[0]} ({info[1]} pages, {info[2]} lines, font name `{info[3]}`).", "",
        "Counts and keys only. Decisions: `code/docs/indopak-mushaf.md`.", "",
        "## Checks", "", *[f"- passed: {c}" for c in res.checks], "",
        "## Counts", "", "| Measure | Count |", "| --- | ---: |",
        *[f"| {k} | {v:,} |" for k, v in sorted(res.stats.items())], "",
        "## IndoPak para starts", "", "| Juz | Ayah | Page |", "| ---: | --- | ---: |",
        *[f"| {j} | {s}:{a} | {p} |" for j, s, a, p in res.juz], "",
        "## Written", "",
        "- `mushaf`, `mushaf_name`: the row of mushaf `indopak`",
        "- `mushaf_word`: page, line and IndoPak text for every word id (mushaf `indopak`)",
        "- `mushaf_line`: one row per line, headers and basmalas included (mushaf `indopak`)",
        "- `division` `indopak_juz` and its `division_unit` rows: the IndoPak paras", "",
        "## Sources", "", "| File | SHA-256 |", "| --- | --- |",
        *[f"| `{p.relative_to(raw).as_posix()}` | `{common.sha256_of(p)}` |" for p in sources],
    ]
    (reports / "12_indopak_layout.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(common.SAMPLES_DIR, out / "content.sqlite", out / "reports", partial=True)
    return run(common.RAW_DIR, common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
