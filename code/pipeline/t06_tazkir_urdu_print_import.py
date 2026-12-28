"""t06 - Tazkirul Quran in Urdu, from the publisher's PDF of the print, into data/text/tafsir/.

The user's decision (2026-12-23): the print is the source, QUL's copy is the cross-check, as for the English
(t05). The print is Tazkirul Quran by Maulana Wahiduddin Khan, Goodword Books, first published 1985, reprinted
2023 (ISBN 978-93-91969-29-5). The PDF is the publisher's own (cpsglobal.org).

The PDF has no text. Its Urdu is set in InPage's Nastaliq: every glyph is a shape, a whole joined piece of a
word, and the PDF does not say which letters it stands for. Arabic quotations, English words and most numbers
are only outlines, drawn like a picture. The letters were read once, shape by shape, by lining the print up
with QUL's copy and by looking at the shapes QUL could not settle. The answers are in
data/overrides/tazkirulquran-ur/:

    letters.csv         font, char (the PDF's name for the shape), the letters it stands for, how often it is
                        used in the comments, and how it was decided: 'qul' (lined up with QUL's copy),
                        'qul+order' (the same, the order of its letters by the shape), 'eye' (by looking).
                        Where one name stands for two shapes, the glyph's width (thousandths of its size) or
                        its font's object tells them apart.
    placed.csv          what is not one glyph for one piece of text, with its place: page, the line's height,
                        how many glyphs stand before it on the line; kind 'pieces' (a rare word put together
                        from strokes and dots: 'glyphs' are their places in the page's order), 'quran' (words
                        in the Quran's font), 'outlines' (drawn text; its own spaces are in the table) and
                        'line' (a whole line of outlines)
    one_word.csv        words that the count of words, or QUL's copy, cuts in two (a rare name, or a last letter
                        left alone): never cut here. 'uses' is how many cuts each one mends
    outlined_pages.csv  thirteen pages that are outlines altogether, line by line: a comment's units with '|'
                        between them ({...}: a run with its own spaces), and the translation's ayah numbers

How the print is set, and how it is read (urdu_print.py):
    - the ayahs in Arabic at the right and the translation in a narrow column at the left, then a comment over
      the whole width, then the next ayahs. A comment explains the ayahs since the last one.
    - a paragraph starts with an indent; a comment can go on over the page.
    - the gaps between words are not stored in the PDF. After a joining letter, and around signs, the rule is
      fixed. After a letter that does not join, QUL's copy decides where its letters are the same. Elsewhere a
      count of QUL's own words decides, and also where QUL's space is a slip of typing (known words run
      together, or a known word cut in two) or where it writes the same words otherwise nearly everywhere.
      The words of one_word.csv are never cut. Only spaces are taken from QUL, never a letter.

Writes data/text/tafsir/tazkirulquran-ur-goodword-2023/:
    NNN.md        one record per comment, headed by its ayahs ('2:2-5'). <page n="19"/> where a printed page
                  starts, a <p> for each paragraph, &amp; for the one '&' of the print. The app hides the tags.
    links.csv     every ayah with its comment (t01.ayah_links)
    edition.json  the record for readers

The proof (the import stops if it fails): every glyph of every comment line is in the text once, in the
print's order, and every row of the three tables is used as often as it says; the files, read back, give that
text exactly; every ayah number of the Quran is read in order. The tables are checked for slips of reading: a
pieced word has the vowel marks that are drawn for it, no more and no fewer (missed_marks), and no text has its
marks in an order that Arabic never has (odd_marks).
The cross-check: every comment is compared with QUL's text (data/raw/tafsir/tarteel/tazkirul-quran-ur.db); the
differences are listed for the user in output/reports/.

Usage (from the project root)
    python code/pipeline/t06_tazkir_urdu_print_import.py [--replace]
    then t02_tafsir_db.py, then app_bundle.py

Writes also
    data/text/tafsir/editions.csv (this edition's row; the others are kept)
    output/reports/t06_tazkir_urdu_print_import.md (counts), t06_tazkir_urdu_vs_qul.csv (each difference: the
    comment, the page, QUL's words, the print's words), t06_tazkir_urdu_spaces.csv (spaces that were close calls)
"""

from __future__ import annotations

import argparse
import csv
import difflib
import html
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONTENT_DB, PROJECT_ROOT, RAW_DIR, REPORTS_DIR, sha256_of, utf8_console  # noqa: E402
from pdf_text import Pdf  # noqa: E402
from t01_tafsir_import import (LINK_FIELDS, ayah_links, csv_text, merge_editions, read_records,  # noqa: E402
                               write_folder, write_records)
from urdu_print import (LETTER, NUMBER, PIECE, QURAN, Mark, Unit, Words, align, bare, digits_forward,  # noqa: E402
                        fixed_gaps, is_word, join_marks, lone, page_rows, settle_gaps, spelled)

VERSION = "1.3"
SCRIPT = "t06_tazkir_urdu_print_import.py"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "tafsir"
TABLES = PROJECT_ROOT / "data" / "overrides" / "tazkirulquran-ur"
EDITION = "tazkirulquran-ur-goodword-2023"
PDF = RAW_DIR / "tafsir" / "cpsglobal" / "Urdu Tazkeer-ul-Quran.pdf"
PDF_SHA256 = "3e80ca14613ccb7bdb47dc16fdea72c4b714dc1bcb539cd9d4619575cd3c51c3"
PDF_URL = "https://cpsglobal.org/sites/default/files/2026-05/Urdu%20Tazkeer-ul-Quran.pdf"
DOWNLOADED = "2026-12-23"
QUL = RAW_DIR / "tafsir" / "tarteel" / "tazkirul-quran-ur.db"
PRINT = "Tazkirul Quran (Urdu), Goodword Books, first published 1985, reprinted 2023, ISBN 978-93-91969-29-5, 1 vol."
LEFT_OUT = ["the introduction before the Quran", "the translation and the Arabic text",
            "the running heads and the surahs' titles"]

FIRST, LAST = 18, 1492          # the PDF's pages of the Quran and its comments
OFFSET = 1                      # the number printed on a page is the PDF's page less this: read on all 1,475 pages,
#                                 from the drawn figures in the running head (2026-12-28). The tables and the reports
#                                 name the PDF's page; the text files name the printed one
READ_AS_COMMENT = {(145, 238), (493, 271), (495, 120), (1100, 376)}     # (page, height): set far in, but a comment's
OPENING = (18, 390, 150)        # above this height on page 18, where the Quran opens, each ayah stands beside its
#                                 translation, which begins this far from the right margin; no comment yet
AYAH_FONT = "DEHLN001"          # the translation's figures are in this font, under the names 0 to 9
NOT_AYAHS = {(248, "1"), (781, "9"), (1412, "19")}      # figures in the translation's words
INDENT, SET_IN, SHORT = 12, 26, 100     # points from the margin: a paragraph's first line; a quotation set in the
#                                         middle; a line that ends this far from the left margin ends its paragraph
SURE = 6.0                      # the count of words overrules QUL's space only by this much (a factor of 400)
CLOSE = 1.5                     # a space decided by less than this is listed
KNOWN = 3                       # a word that QUL's copy has this often is a known one


# ---------------------------------------------------------------- the tables (tested)

def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Letters:
    """letters.csv: the letters of a glyph."""

    def __init__(self, rows: list[dict]):
        self.by: dict[tuple[str, str], list[dict]] = defaultdict(list)
        for r in rows:
            self.by[(r["font"], chr(int(r["char"], 16)))].append(r)
        self.used: Counter = Counter()

    def __call__(self, m: Mark) -> str:
        rows = self.by.get((m.font, m.char))
        if not rows:
            raise ValueError(f"glyph {m.n}: {m.font} {ord(m.char):04x} is not in letters.csv")
        r = rows[0]
        if len(rows) > 1:
            face = [x for x in rows if x["face"] and int(x["face"]) == m.face]
            wide = [x for x in rows if x["width"]]
            if face:
                r = face[0]
            elif wide:
                r = min(wide, key=lambda x: abs(int(x["width"]) - 1000 * m.width / m.size))
        self.used[self.key(r)] += 1
        return r["text"]

    @staticmethod
    def key(r: dict) -> tuple:
        return r["font"], r["char"], r["width"], r["face"]

    def wrong_uses(self) -> list[str]:
        return [" ".join(self.key(r)) for v in self.by.values() for r in v if self.used[self.key(r)] != int(r["uses"])]


def spans(s: str) -> list[int]:
    """'3-5 9' -> 3, 4, 5, 9"""
    out: list[int] = []
    for p in s.split():
        a, _, b = p.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


MARK_SHAPES = {                 # the vowel marks of the fonts that words are pieced from: font, name -> marks
    ("DEHLVC", "M"): "\u064e", ("DEHLVC", "N"): "\u064f", ("DEHLVC", "L"): "\u0650", ("DEHLVC", "O"): "\u0651",
    ("DEHLVC", "S"): "\u064b", ("DEHLVC", "K"): "\u064d", ("DEHLVC", "W"): "\u0670",
    ("DEHLVC01", "\u201a"): "\u0652", ("DEHLVC01", "\u0192"): "\u064c", ("DEHLVC01", "\u2021"): "\u0651\u064e",
    ("DEHLVC01", "\u2030"): "\u0651\u064f", ("DEHLVC01", "\u2026"): "\u0651\u0650"}
VOWEL_MARK = re.compile("[\u064b-\u0652\u0670]")
STRAY_MARKS = {(1136, 656)}     # (page, glyph): a small alif printed on top of the alif of a word that has its own
ODD_MARKS = re.compile("(?:^|[\\s(])[\u064b-\u0652\u0670]"                 # no letter under it
                       "|[\u064b-\u0650]\u0651?[\u064b-\u0650]"            # two vowels on a letter
                       "|(?<!\u0648)\u064e\u0627[\u064e-\u0650]"           # a long alif with a vowel of its own
                       "|[\u0627\u0671]\u0644\u0651\u064e?\u0644\u064e?\u0647")     # Allah, doubled on the first lam


def missed_marks(page: int, row: dict, glyphs: dict[int, Mark], letters: Letters) -> bool:
    """Whether a pieced word's text has other vowel marks than the shapes drawn for it."""
    drawn: Counter = Counter()
    for n in spans(row["glyphs"]):
        m = glyphs[n]
        if (page, n) not in STRAY_MARKS:
            whole = "" if m.font.startswith(PIECE) else letters.by[(m.font, m.char)][0]["text"]
            drawn.update(VOWEL_MARK.findall(whole + MARK_SHAPES.get((m.font, m.char), "")))
    return drawn != Counter(VOWEL_MARK.findall(row["text"]))


def odd_marks(text: str) -> bool:
    return bool(ODD_MARKS.search(text))


def row_units(page: int, y: float, marks: list[Mark], placed: list[dict], taken: set[int],
              letters: Letters) -> list[Unit]:
    """The units of a comment line: one for each glyph, and the words of placed.csv in their places.
    taken: the page's glyphs that are in one of those words."""
    at: dict[int, list[dict]] = defaultdict(list)
    for r in placed:
        at[int(r["before"])].append(r)
    out: list[Unit] = []

    def put(k: int) -> None:
        for r in at.pop(k, ()):
            if r["text"]:                       # none: dots of a word already there
                out.append(Unit(r["text"], (page, y), float(r["left"]), float(r["right"]),
                                r["kind"] in ("pieces", "quran"), spans(r["glyphs"])))

    k = 0
    put(0)
    for m in marks:
        if m.n in taken:
            continue
        if m.font.startswith((PIECE, NUMBER) + QURAN):
            raise ValueError(f"page {page}, line {y:.1f}: glyph {m.n} ({m.font}) is not in placed.csv")
        out.append(Unit(letters(m), (page, y), m.x, m.right, True, [m.n]))
        k += 1
        put(k)
    if at:
        raise ValueError(f"page {page}, line {y:.1f}: placed.csv has a place after the line's end")
    return digits_forward(join_marks(out))


def table_units(page: int, y: float, text: str) -> list[Unit]:
    """A line of outlined_pages.csv."""
    return [Unit(t.strip("{}"), (page, y), own=not t.startswith("{")) for t in text.split("|")]


# ---------------------------------------------------------------- the book (tested)

@dataclass
class Line:
    page: int
    y: float
    start: float                # from the right margin
    left: float
    units: list[Unit]


@dataclass
class Comment:
    lines: list[Line]
    ayahs: list[tuple[int, int]] = field(default_factory=list)

    def paragraphs(self) -> list[list[Line]]:
        out: list[list[Line]] = []
        for i, n in enumerate(self.lines):
            if i == 0 or starts_paragraph(self.lines[i - 1], n):
                out.append([])
            out[-1].append(n)
        return out


def starts_paragraph(above: Line, line: Line) -> bool:
    if line.start > SET_IN:
        return above.start <= SET_IN
    return line.start >= INDENT or above.start > SET_IN or above.left > SHORT


class Book:
    """The comments, each with the ayah numbers read in the translation since the comment before it."""

    def __init__(self, ayahs: list[tuple[int, int]]):
        self.comments: list[Comment] = []
        self.stats: Counter = Counter()
        self.ayahs = ayahs
        self.next = 0
        self.waiting: list[tuple[int, int]] = []
        self.open = False

    def ayah(self, page: int, number: str) -> None:
        if (page, number) in NOT_AYAHS and (self.next == len(self.ayahs) or str(self.ayahs[self.next][1]) != number):
            self.stats["figures in the translation's words"] += 1
            return
        if self.next == len(self.ayahs) or str(self.ayahs[self.next][1]) != number:
            want = self.ayahs[self.next] if self.next < len(self.ayahs) else "none"
            raise ValueError(f"page {page}: the ayah number {number}, not {want}")
        self.waiting.append(self.ayahs[self.next])
        self.next += 1

    def line(self, n: Line) -> None:
        if not self.open:
            self.comments.append(Comment([], self.waiting))
            self.waiting = []
            self.open = True
        elif self.comments[-1].lines[-1].page != n.page:
            self.stats["comments that go on over a page"] += 1
        self.comments[-1].lines.append(n)

    def other(self) -> None:
        self.open = False


def figures(marks: list[Mark]) -> list[str]:
    """The numbers in a line of the translation, from the right; a number's own figures stand from the left."""
    out, run = [], ""
    for m in sorted(marks, key=lambda m: -m.middle):
        if m.font.startswith(PIECE):            # a dot of a word can stand over a number
            continue
        if m.font == AYAH_FONT and m.char in "0123456789":
            run = m.char + run
        elif run:
            out.append(run)
            run = ""
    return out + [run] if run else out


# ---------------------------------------------------------------- QUL's copy: its spaces, and the cross-check (tested)

TAG = re.compile(r"<[^>]*>")
ONE_LETTER = re.compile(f"[{LETTER}]")
WORDS = re.compile(f"[{LETTER}]+|[0-9\u06f0-\u06f9]+|[A-Za-z]+")
BIT = 12                        # letters
SIGNS = re.compile(f"^[^{LETTER}]+|[^{LETTER}]+$")


def read_qul(path: Path) -> list[tuple[str, str]]:
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT ayah_keys, text FROM tafsir WHERE text <> '' ORDER BY rowid").fetchall()
    finally:
        con.close()
    return [(k, html.unescape(TAG.sub(" ", t))) for k, t in rows]


def letters_of(s: str) -> str:
    return "".join(ONE_LETTER.findall(bare(s)))


def match_qul(comments: list[str], qul: list[str]) -> list[list[int]]:
    """For each comment, QUL's texts that share at least half of their strings of 12 letters with it, or half
    of the comment's own. Both are given as letters only."""
    def bits(s: str) -> set[str]:
        return {s[i:i + BIT] for i in range(max(1, len(s) - BIT + 1))}

    ours = [bits(s) for s in comments]
    where: dict[str, list[int]] = defaultdict(list)
    for i, b in enumerate(ours):
        for x in b:
            where[x].append(i)
    out: list[list[int]] = [[] for _ in comments]
    for q, text in enumerate(qul):
        b = bits(text)
        for i, n in Counter(i for x in b for i in where.get(x, ())).items():
            if n >= 0.5 * min(len(b), len(ours[i])):
                out[i].append(q)
    return out


def qul_spaces(units: list[Unit], text: str) -> list[bool | None]:
    """For the place after each unit but the last: whether QUL has a space (or a sign) between the same two
    letters; None where its letters are not the same there."""
    a, ends = [], []
    for u in units:
        a += letters_of(u.text)
        ends.append(len(a) - 1)
    plain = bare(text)
    at = [m.start() for m in ONE_LETTER.finditer(plain)]
    pair = dict(align(a, [plain[i] for i in at]))
    out: list[bool | None] = []
    for i in ends[:-1]:
        j = pair.get(i)
        same = j is not None and pair.get(i + 1) == j + 1
        out.append(at[j + 1] - at[j] > 1 if same else None)
    return out


def slips(units: list[Unit], gaps: list[bool], ours: dict[int, tuple[bool, float]], words: Words) -> list[int]:
    """The places where QUL's spacing is a slip of typing. A stretch is compared as a whole, from one space that
    QUL and the count of words both have to the next. QUL's is a slip if it leaves a single letter that is no
    word, or makes a word that QUL has nowhere else where the count makes only known ones."""
    theirs = [*gaps, True]
    count = [ours[i][0] if i in ours else g for i, g in enumerate(gaps)] + [True]

    def split(i: int, j: int, spaces: list[bool]) -> list[str]:
        out = [""]
        for k in range(i, j + 1):
            out[-1] += spelled(units[k].text)
            if spaces[k] and k < j:
                out.append("")
        return out

    out, i = [], 0
    for j in range(len(units)):
        if not (theirs[j] and count[j]):
            continue
        places = [k for k in range(i, j) if theirs[k] != count[k]]
        if places:
            a, b = split(i, j, theirs), split(i, j, count)
            unknown = min(words.one[w] for w in a) <= 1 and min(words.one[w] for w in b) >= KNOWN
            if (unknown or any(map(lone, a))) and not any(map(lone, b)):
                out += places
        i = j + 1
    return out


def spaces(units: list[Unit], qul: str, words: Words, stats: Counter) -> tuple[list[bool], list[tuple[int, float]]]:
    """A space or none after each unit but the last, and the close calls: (place, by how much)."""
    fixed = fixed_gaps(units)
    theirs = qul_spaces(units, qul) if qul else [None] * len(fixed)
    ours = settle_gaps(units, fixed, words)
    out: list[bool] = []
    close: list[tuple[int, float]] = []
    for i, g in enumerate(fixed):
        if g is not None:
            stats["spaces: by the fixed rules"] += 1
        else:
            g, lead = ours[i]
            if theirs[i] is None:
                stats["spaces: by the count of words"] += 1
                if lead < CLOSE:
                    close.append((i, lead))
            elif g == theirs[i]:
                stats["spaces: as in QUL's copy"] += 1
            elif lead >= SURE:
                stats["spaces: not as QUL has it there, but as it has the words elsewhere"] += 1
            else:
                g = theirs[i]
                stats["spaces: as in QUL's copy, against the count of words"] += 1
        out.append(g)
    for i in slips(units, out, ours, words):
        out[i] = not out[i]
        stats["spaces: as in QUL's copy, against the count of words"] -= 1
        stats["spaces: not as QUL has it there, a slip of typing"] += 1
    return out, close


def mend(units: list[Unit], gaps: list[bool], whole: set[str]) -> Counter:
    """Takes out the space between two words that are one word of the list, and counts them."""
    mended: Counter = Counter()
    start = 0
    for i, gap in enumerate(gaps):
        if not gap:
            continue
        end = i + 1
        while end < len(gaps) and not gaps[end]:
            end += 1
        word = SIGNS.sub("", spelled(joined(units[start:end + 1])))
        if word in whole:
            gaps[i] = False
            mended[word] += 1
        else:
            start = i + 1
    return mended


def joined(units: list[Unit]) -> str:
    return "".join(u.text for u in units)


def differences(print_text: str, qul: str) -> list[tuple[str, str]]:
    """The words that differ: (QUL's, the print's). Spaces, signs and vowel marks are not compared."""
    a, b = WORDS.findall(bare(qul)), WORDS.findall(bare(print_text))
    return [(" ".join(a[i1:i2]), " ".join(b[j1:j2]))
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
            if tag != "equal" and "".join(a[i1:i2]) != "".join(b[j1:j2])]


# ---------------------------------------------------------------- a comment's record (tested)

def record_text(c: Comment, gaps: list[bool], page: int) -> tuple[str, int]:
    """The record of a comment, and the PDF's page it ends on. gaps: a space or none after each unit but the last."""
    out: list[str] = []
    k = 0
    for q in c.paragraphs():
        s = ""
        for i, n in enumerate(q):
            mark = ""
            if n.page != page:
                mark, page = f'<page n="{n.page - OFFSET}"/>', n.page
            if i == 0:
                out.append(mark)
            else:
                s += (" " if gaps[k - 1] else "") + mark
            for j, u in enumerate(n.units):
                s += (" " if j and gaps[k - 1] else "") + html.escape(u.text, quote=False)
                k += 1
        out.append(f"<p>{s}</p>\n")
    return "".join(out).rstrip("\n"), page


def prove(comments: list[Comment], records: list[tuple[str, str]], gaps: list[list[bool]]) -> list[str]:
    """Problems: a record must hold every unit of its comment in order, with the spaces that were decided and
    no other, a paragraph where the print has one, and each page where it starts."""
    if len(comments) != len(records):
        return [f"{len(records)} records for {len(comments)} comments"]
    errors = []
    for c, (key, text), g in zip(comments, records, gaps):
        want, after = [], iter([*g, False])
        for q in c.paragraphs():
            want.append("".join(u.text + " " * next(after) for n in q for u in n.units).rstrip(" "))
        if [html.unescape(TAG.sub("", s)) for s in re.findall(r"<p>(.*?)</p>", text, re.S)] != want:
            errors.append(f"{key}: the record is not the print's text")
        if TAG.sub("", re.sub(r"<p>.*?</p>", "", text, flags=re.S)).strip():
            errors.append(f"{key}: text outside a paragraph")
    pages = [int(n) for _, t in records for n in re.findall(r'<page n="(\d+)"/>', t)]
    if pages != sorted({n.page - OFFSET for c in comments for n in c.lines}):
        errors.append("the pages are not marked once each, in order")
    return errors


def record_keys(comments: list[Comment]) -> list[str]:
    out: list[str] = []
    seen: Counter = Counter()
    last: list[tuple[int, int]] = []
    for c in comments:
        last = c.ayahs or last
        if not last or last[0][0] != last[-1][0]:
            raise ValueError(f"page {c.lines[0].page}: a comment on {last[:1]} to {last[-1:]}")
        (s, a), (_, b) = last[0], last[-1]
        k = f"{s}:{a}" if a == b else f"{s}:{a}-{b}"
        seen[k] += 1
        out.append(k if seen[k] == 1 else f"{k}#{seen[k]}")
    return out


# ---------------------------------------------------------------- run

def read_print(path: Path, ayahs: list[tuple[int, int]], letters: Letters) -> Book:
    placed: dict[tuple[int, str], list[dict]] = defaultdict(list)
    taken: dict[int, set[int]] = defaultdict(set)
    pieced: dict[int, list[dict]] = defaultdict(list)
    for r in read_csv(TABLES / "placed.csv"):
        if odd_marks(r["text"]):
            raise SystemExit(f"placed.csv: vowel marks out of place on page {r['page']}, line {r['line']}")
        if r["kind"] == "pieces":
            pieced[int(r["page"])].append(r)
        placed[(int(r["page"]), r["line"])].append(r)
        glyphs = spans(r["glyphs"])
        if taken[int(r["page"])] & set(glyphs):
            raise SystemExit(f"placed.csv uses a glyph of page {r['page']} twice")
        taken[int(r["page"])].update(glyphs)
    outlined: dict[int, list[dict]] = defaultdict(list)
    for r in read_csv(TABLES / "outlined_pages.csv"):
        if odd_marks(r["text"]):
            raise SystemExit(f"outlined_pages.csv: vowel marks out of place on page {r['page']}, line {r['line']}")
        outlined[int(r["page"])].append(r)
    doc = Pdf(path.read_bytes())
    pages = doc.pages()
    book = Book(ayahs)
    for p in range(FIRST, LAST + 1):
        if p in outlined:
            for r in outlined[p]:
                y = float(r["line"])
                if r["kind"] == "comment":
                    book.line(Line(p, y, float(r["start"]), 0.0, table_units(p, y, r["text"])))
                    continue
                book.other()
                for n in r["text"].split():
                    book.ayah(p, n)
            continue
        drawn = [Mark(i, g.font, g.text, g.face, round(g.x, 2), round(g.y, 2), round(g.size, 2), round(g.width, 3))
                 for i, g in enumerate(doc.glyphs(pages[p - 1], upright=True))]
        missed = [r["line"] for r in pieced[p] if missed_marks(p, r, {m.n: m for m in drawn}, letters)]
        if missed:
            raise SystemExit(f"placed.csv: page {p}, lines {missed}: other vowel marks than the print draws")
        rows, margin = page_rows(drawn)
        lines: list[tuple[float, str, list[Mark]]] = [
            (r.y, "comment" if (p, round(r.y)) in READ_AS_COMMENT else r.kind, r.marks) for r in rows]
        if p == OPENING[0]:
            lines = [(y, "translation", [m for m in marks if margin - m.right >= OPENING[2]]) if y > OPENING[1] else
                     (y, kind, marks) for y, kind, marks in lines]
        here = {f"{y:.1f}" for y, kind, _ in lines if kind == "comment"}
        lines += [(float(y), "comment", []) for q, y in placed if q == p and y not in here]
        for y, kind, marks in sorted(lines, key=lambda t: -t[0]):
            if kind in ("number", "stray"):
                book.stats["strokes of the translation far from its lines"] += kind == "stray"
            elif kind == "comment":
                units = row_units(p, y, marks, placed.pop((p, f"{y:.1f}"), []), taken[p], letters)
                book.stats["glyphs read by letters.csv"] += sum(1 for m in marks if m.n not in taken[p])
                book.line(Line(p, y, margin - max(u.right for u in units), min(u.left for u in units), units))
            else:
                book.other()
                if kind == "translation":
                    for n in figures(marks):
                        book.ayah(p, n)
    if placed:
        raise SystemExit(f"placed.csv has lines the print does not: {sorted(placed)[:5]}")
    if letters.wrong_uses():
        raise SystemExit(f"letters.csv: other uses than it says: {letters.wrong_uses()[:5]}")
    if book.waiting or book.next != len(ayahs):
        raise SystemExit(f"ayahs after the last comment, or not in the print: {book.waiting[:3]}, {book.next}")
    return book


def compare(book: Book, records: list[tuple[str, str]], qul: list[tuple[str, str]], hits: list[list[int]],
            path: Path) -> dict:
    rows, same = [], 0
    for c, (key, text), h in zip(book.comments, records, hits):
        page, text = c.lines[0].page, html.unescape(TAG.sub(" ", text))
        if not h:
            rows.append({"qul_ayahs": "", "comment": key, "page": page, "qul": "",
                         "print": f"(the whole comment: {len(letters_of(text))} letters)"})
            continue
        diff = differences(text, " ".join(qul[q][1] for q in h))
        same += not diff
        ks = ",".join(qul[q][0] for q in h).split(",")
        rows += [{"qul_ayahs": ks[0] if len(ks) == 1 else f"{ks[0]} to {ks[-1]}", "comment": key, "page": page,
                  "qul": a, "print": b} for a, b in diff]
    found = {q for h in hits for q in h}
    rows += [{"qul_ayahs": k.split(",")[0], "comment": "", "page": "", "qul": t, "print": ""}
             for q, (k, t) in enumerate(qul) if q not in found]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(csv_text(["qul_ayahs", "comment", "page", "qul", "print"], rows), encoding="utf-8-sig", newline="")
    return {"QUL's texts": len(qul), "found in the print": len(found), "comments with a text in QUL": sum(map(bool, hits)),
            "comments not in QUL": sum(not h for h in hits), "letter for letter the same": same,
            "differences listed": len(rows)}


def edition_record(path: Path, keys: list[str], links: list[dict], stats: Counter, check: dict) -> dict:
    near = [f"{r['surah']}:{r['ayah']}" for r in links if r["how"] == "nearby"]
    tables = [f"data/overrides/tazkirulquran-ur/{n}" for n in ("letters.csv", "placed.csv", "outlined_pages.csv")]
    return {
        "edition_id": EDITION,
        "language": "ur",
        "work": {"title": "Tazkirul Quran", "author": "Maulana Wahiduddin Khan", "author_died": "1442 AH (2021 CE)"},
        "print": PRINT,
        "source": {
            "name": "Centre for Peace and Spirituality (CPS), the publisher's PDF of the print", "url": PDF_URL,
            "downloaded": DOWNLOADED,
            "files": [{"file": path.relative_to(PROJECT_ROOT).as_posix(), "bytes": path.stat().st_size,
                       "sha256": sha256_of(path)}],
        },
        "left_out": LEFT_OUT,
        "import": {
            "script": SCRIPT, "version": VERSION, "read_with": tables,
            "added": ["a heading per comment: its ayahs", "the print's page and paragraphs as tags",
                      "the spaces between words, which the PDF does not store"],
            "not_stored": ["line breaks", "the ornament under the last comment"],
            "proof": "passed: every glyph of every comment line is in the files once, in the print's order",
            "counts": dict(sorted(stats.items())),
            "against_qul": check,
        },
        "ayah_links": {
            "method": "print_layout",
            "explained": "The print sets a comment under the ayahs it explains.",
            "passages": len(keys), "ayahs_without_a_note": near,
        },
        "checked_by_a_person": None,
        "about": [
            "Tazkirul Quran by Maulana Wahiduddin Khan (d. 1442 AH, 2021 CE), in Urdu: the comments printed under his "
            "translation of the Quran.",
            f"The text is the print's: {PRINT} It was read from the publisher's own PDF ({PDF_URL}), downloaded on "
            f"{DOWNLOADED}. That PDF stores the shapes of the print, not its letters: the letters were read from the "
            "shapes, and the spaces between words were put in by rule.",
            "It was compared with the copy in the Quranic Universal Library (QUL, Tarteel); where they differ, the "
            f"print's wording is kept. {check['comments not in QUL']} of the comments are not in that copy.",
            f"Each of the {len(keys):,} comments is shown with the ayahs above it in the print."
            + (f" {len(near)} ayahs have no comment under them in the print; they open the one before." if near else ""),
        ],
    }


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description="Import the Urdu Tazkirul Quran from the print's PDF.")
    ap.add_argument("--replace", action="store_true",
                    help="replace text or link files that differ from what is there (only with the user's yes)")
    args = ap.parse_args(argv)
    if sha256_of(PDF) != PDF_SHA256:
        raise SystemExit(f"{PDF.name} is not the file this script was written for")
    con = sqlite3.connect(f"file:{CONTENT_DB.as_posix()}?mode=ro", uri=True)
    ayahs = [(s, a) for s, a in con.execute("SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no, ayah_no")]
    con.close()
    book = read_print(PDF, ayahs, Letters(read_csv(TABLES / "letters.csv")))

    stats = book.stats
    keys = record_keys(book.comments)
    qul = read_qul(QUL)
    words = Words(t for _, t in qul)
    units = [[u for n in c.lines for u in n.units] for c in book.comments]
    hits = match_qul(["".join(letters_of(u.text) for u in us) for us in units], [letters_of(t) for _, t in qul])
    listed = {spelled(r["word"]): int(r["uses"]) for r in read_csv(TABLES / "one_word.csv")}
    mended: Counter = Counter()
    records, gaps, close, page = [], [], [], 0
    for c, key, us, h in zip(book.comments, keys, units, hits):
        g, doubts = spaces(us, " ".join(qul[q][1] for q in h), words, stats)
        mended += mend(us, g, set(listed))
        gaps.append(g)
        parts = [u.text + " " * s for u, s in zip(us, [*g, False])]
        close += [{"comment": key, "page": us[i].row[0], "before": "".join(parts[max(0, i - 5):i + 1]),
                   "after": "".join(parts[i + 1:i + 7]), "space": "yes" if g[i] else "no", "by": f"{lead:.2f}"}
                  for i, lead in doubts]
        text, page = record_text(c, g, page)
        records.append((key, text))
        stats["paragraphs"] += len(c.paragraphs())
    if mended != Counter(listed):
        raise SystemExit("one_word.csv: other uses than it says: "
                         + ", ".join(f"{w!a} {mended[w]}" for w in {**listed, **mended} if mended[w] != listed.get(w, 0)))
    stats["spaces taken out: one word in one_word.csv"] = sum(mended.values())
    links = ayah_links(keys, ayahs)
    surah = [int(k.split(":")[0]) for k in keys]
    files = {f"{s:03d}.md": write_records([r for r, x in zip(records, surah) if x == s]) for s in sorted(set(surah))}
    files["links.csv"] = csv_text(LINK_FIELDS, links)
    folder = TEXT_DIR / EDITION
    changed = write_folder(folder, files, args.replace)
    back = [r for p in sorted(folder.glob("[0-9][0-9][0-9].md")) for r in read_records(p.read_bytes().decode("utf-8"))]
    errors = prove(book.comments, back, gaps)
    if [k for k, _ in back] != keys:
        errors.append("the records are not in the print's order")
    if errors:
        raise SystemExit("the proof failed:\n  " + "\n  ".join(errors[:20]))

    check = compare(book, records, qul, hits, REPORTS_DIR / "t06_tazkir_urdu_vs_qul.csv")
    (REPORTS_DIR / "t06_tazkir_urdu_spaces.csv").write_text(
        csv_text(["comment", "page", "before", "after", "space", "by"], close), encoding="utf-8-sig", newline="")
    about = edition_record(PDF, keys, links, stats, check)
    (folder / "edition.json").write_bytes((json.dumps(about, indent=1, ensure_ascii=True) + "\n").encode("utf-8"))
    path = TEXT_DIR / "editions.csv"
    old = path.read_bytes().decode("utf-8")
    new = merge_editions(old, [{
        "edition_id": EDITION, "work": "tazkirulquran", "title": "Tazkirul Quran",
        "author": "Maulana Wahiduddin Khan (d. 2021 CE)", "print": PRINT, "source": "cpsglobal-pdf", "shamela_id": "",
        "pages_sha256": PDF_SHA256, "ayahs_by": "print_layout", "left_out": "; ".join(LEFT_OUT)}])
    if new != old:
        path.write_bytes(new.encode("utf-8"))
    lines = [f"- comments: {len(keys)}",
             f"- ayahs linked: {len({(r['surah'], r['ayah']) for r in links})}; with no comment under them: "
             f"{len(about['ayah_links']['ayahs_without_a_note'])}",
             f"- files changed: {len(changed)}", f"- spaces that were close calls: {len(close)}"]
    lines += [f"- {k}: {v}" for k, v in sorted(stats.items())]
    lines += ["", "## Against QUL's copy", ""] + [f"- {k}: {v}" for k, v in check.items()]
    lines += ["", "Each difference is in t06_tazkir_urdu_vs_qul.csv, each close call in t06_tazkir_urdu_spaces.csv."]
    out = REPORTS_DIR / "t06_tazkir_urdu_print_import.md"
    out.write_text("\n".join([f"# {SCRIPT} v{VERSION}", ""] + lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
