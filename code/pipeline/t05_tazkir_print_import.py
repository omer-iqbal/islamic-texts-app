"""t05 - Tazkirul Quran in English, from the publisher's PDF of the print, into data/text/tafsir/.

The user's decision (2026-12-23): the print is the source, QUL's copy is the cross-check. The print is
"The Quran: English Translation, Commentary and Parallel Arabic Text", translation and commentary by
Maulana Wahiduddin Khan, edited by Farida Khanam, Goodword Books, first published 2011, reprinted 2016.
The PDF is the publisher's own (cpsglobal.org) and has a text layer, read here by pdf_text.py: every
character with its font, size and place.

How the print is set, and how it is read:
    - the translation at 10.5 pt, with the ayah numbers and, after a group of ayahs, a note's letter, both
      raised at 6.3 pt; the running head at the top, the page number at the foot;
    - below it the commentary at 9.5 pt: each note starts with its letter (6.7 pt); paragraphs are
      set apart by a wider gap; a note can go on over the page.
    A note explains the ayahs from the last marker to its own (note_ranges). What the print leaves open (a
    letter printed twice, a note whose letter is not in the translation) is settled in PLACED, NOT_NOTES and
    READ_AS, each with its reason.

Writes data/text/tafsir/tazkirulquran-en-goodword-2016/:
    NNN.md        one record per note, headed by its ayahs ('2:2-5'; a second note on the same ayahs
                  '2:129#2'). <page n="24"/> where a printed page starts (as t01), <note n="a"/> the note's
                  letter, a <p> for each of the print's paragraphs, <i> for its italics, <hyphen/> for a
                  hyphen that only splits a word at a line's end (split_word decides which). The app
                  hides the tags, and shows several spaces as one; the stored text has them as printed.
    links.csv     every ayah with its notes (t01.ayah_links): 'passage', or 'nearby' for a surah's last
                  ayahs when the print has no note after them
    markers.csv   where the print puts each letter in the translation: page, letter, surah, ayah, the
                  ayah's words before it and after it, and the record's key
    edition.json  the record for readers

Not stored: the line breaks (a line's end is a space, or nothing after a hyphen), and a character drawn
again in the same place to look bold. On PDF page 242 (printed 221) the publisher painted
white boxes over the text and set it again on top, with one sentence worded differently. The text under the
boxes is read: it is what the printed book has (the user, 2026-12-25, from a copy of the 2024 reprint). No other
page has text under a painted box.

The proof (the import stops if it fails): the files, read back, give every paragraph of every note in the
PDF exactly, every space and hyphen included; every ayah number of the
Quran is read in order; every page's printed number is the PDF's page less 21.
The cross-check: every note is compared with QUL's text (data/raw/tafsir/tarteel/tazkirul-quran-en.db);
the differences are listed for the user in output/reports/.

Usage (from the project root)
    python code/pipeline/t05_tazkir_print_import.py [--replace]
    then t02_tafsir_db.py, then app_bundle.py

Writes also
    data/text/tafsir/editions.csv (this edition's row; the others are kept)
    output/reports/t05_tazkir_print_import.md (counts), t05_tazkir_vs_qul.csv (each difference: the note,
    the page, QUL's words, the print's words)
"""

from __future__ import annotations

import argparse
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
from pdf_text import MISSING, Glyph, Pdf  # noqa: E402
from t01_tafsir_import import (LINK_FIELDS, ayah_links, csv_text, merge_editions, read_records,  # noqa: E402
                               write_folder, write_records)

VERSION = "1.1"
SCRIPT = "t05_tazkir_print_import.py"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "tafsir"
EDITION = "tazkirulquran-en-goodword-2016"
PDF = RAW_DIR / "tafsir" / "cpsglobal" / "Quran-Commentary-English_compressed.pdf"
PDF_SHA256 = "c6b9c82dd03768604b98d1b3a1844e8ce8e4072d5fd659bc0f6596b964525808"
PDF_URL = "https://www.cpsglobal.org/sites/default/files/2023-10/Quran-Commentary-English_compressed.pdf"
DOWNLOADED = "2026-12-23"
QUL = RAW_DIR / "tafsir" / "tarteel" / "tazkirul-quran-en.db"
PRINT = ("The Quran: English Translation, Commentary and Parallel Arabic Text, ed. Farida Khanam, Goodword Books, "
         "first published 2011, reprinted 2016, 1 vol.")
LEFT_OUT = ["the introduction, the chronological table and the map before the Quran",
            "the translation and the Arabic text", "the index and concordance after the Quran"]

FIRST, LAST = 24, 1771          # the PDF's pages of the Quran itself (printed 3 to 1750)
OFFSET = 21                     # the PDF's page less the printed page
RAISED = 8.4                    # smaller than this: an ayah number or a note's letter
BODY = 10.2                     # the translation (10.5) and the titles are larger, the notes smaller (9.5; one
                                # paragraph of PDF page 203 is set at 10)
TITLE = 13
GAP = 13.5                      # lines of a paragraph are at most 12 pt apart, paragraphs 14 or more
# The page whose text was set again over white boxes, in other words than the printed book's: the fonts on top.
ON_TOP = {242: {"HoeflerText-Regular", "HoeflerText-Italic"}}
BASMALA = re.compile(r"\s*(In the name of God,?|the Most Gracious, the Most Merciful)\s*")
MARKER_FIELDS = ["page", "letter", "surah", "ayah", "words_before", "words_after", "place"]

# Notes whose place the print does not give: no letter in the translation, or the wrong one. The value is
# the ayah the note ends on; 'own' for a note on a word of that ayah only (it does not end a group);
# 'same' for a second note on the ayahs of the note before it. Keys are PDF pages.
PLACED = {
    (116, "b"): ((2, 232), "own"),     # quotes a phrase of 2:232
    (120, "b"): ((2, 238), "own"),     # on the middle prayer, 2:238
    (124, "b"): ((2, 248), ""),
    (381, "b"): ((6, 65), ""),
    (476, "b"): (None, "same"),
    (873, "b"): (None, "same"),
    (886, "b"): (None, "same"),
    (924, "b"): (None, "same"),
    (1087, "a"): ((23, 95), ""),
    (1088, "a"): ((23, 98), ""),
    (1139, "a"): ((25, 72), ""),
    (1274, "b"): (None, "same"),
    (1279, "b"): ((33, 20), "own"),    # names the desert Arabs of 33:20
    (1372, "b"): ((38, 3), ""),        # on the generations destroyed, 38:3
    (1373, "b"): ((38, 6), "own"),     # quotes 38:6
    (1390, "b"): (None, "same"),
    (1586, "b"): ((52, 49), ""),
    (1749, "a"): ((94, 8), ""),
    (1753, "c"): ((97, 5), ""),
    (1755, "a"): ((98, 8), ""),
}
# Letters in the translation with no note of their own on the page: the next note covers those ayahs.
NOT_NOTES = {(477, "a"), (536, "b"), (1656, "b"), (1673, "b")}
# A letter that stands for another: the page's second 'a' for its note b, and a 'b' under the one note of
# surah 109, which speaks of the whole surah.
READ_AS = {(1732, "a", 83, 36): "b", (1766, "b", 109, 6): "a"}
# A note this short whose letter is inside an ayah explains a word there, not the ayahs since the last note.
GLOSS_WORDS = 20


# ---------------------------------------------------------------- reading a page (tested)

@dataclass
class Line:
    y: float
    glyphs: list[Glyph]

    @property
    def size(self) -> float:
        c = Counter(round(g.size, 1) for g in self.glyphs if g.size >= RAISED and g.text.strip())
        return c.most_common(1)[0][0] if c else 0.0

    @property
    def text(self) -> str:
        return "".join(g.text for g in self.glyphs if g.size >= RAISED)


@dataclass
class Note:
    page: int
    letter: str
    # each paragraph is its lines: (PDF page, the line's characters)
    paragraphs: list[list[tuple[int, list[Glyph]]]] = field(default_factory=lambda: [[]])

    def words(self) -> list[str]:
        return " ".join("".join(g.text for g in b) for q in self.paragraphs for _, b in q).split()


@dataclass
class Marker:
    page: int
    letter: str
    surah: int
    ayah: int
    before: int         # the ayah's words before the letter, and after it
    after: int = 0
    place: str = ""


def plain(ch: str) -> str:
    """A character of the PDF's symbol range (U+F020-F0FF) is the same byte of Windows' Latin set."""
    if len(ch) == 1 and 0xF020 <= ord(ch) <= 0xF0FF:
        return bytes([ord(ch) - 0xF000]).decode("cp1252")
    return ch


def drawn_once(glyphs: list[Glyph], stats: Counter) -> list[Glyph]:
    """A character drawn again in the same place (to look bold) is one character."""
    out: list[Glyph] = []
    for g in glyphs:
        if any(h.text == g.text and abs(h.x - g.x) < 0.7 and abs(h.y - g.y) < 0.7 for h in out[-6:]):
            stats["characters drawn again in one place"] += 1
            continue
        out.append(g)
    return out


def page_lines(glyphs: list[Glyph], stats: Counter) -> list[Line]:
    """The page's lines from top to bottom, each from left to right; a raised character (an ayah number,
    a note's letter) is on the line it is raised from."""
    lines: list[Line] = []
    for g in sorted((g for g in glyphs if g.size >= RAISED), key=lambda g: -g.y):
        if lines and abs(lines[-1].y - g.y) <= 1.5:
            lines[-1].glyphs.append(g)
        else:
            lines.append(Line(g.y, [g]))
    for g in glyphs:
        if g.size < RAISED:
            near = min(lines, key=lambda n: abs(g.y - n.y - 3.3), default=None)
            if near is None or abs(g.y - near.y - 3.3) > 2.2:
                if g.text.strip():
                    raise ValueError(f"a raised {g.text!a} is on no line")
                continue
            near.glyphs.append(g)
    for n in lines:
        n.glyphs = drawn_once(sorted(n.glyphs, key=lambda g: g.x), stats)
    return [n for n in lines if n.size]


class Book:
    """The translation's ayah numbers and markers, and the notes, page by page in order."""

    def __init__(self):
        self.surah = 0
        self.ayah = 0
        self.markers: list[Marker] = []
        self.notes: list[Note] = []
        self.words: Counter = Counter()
        self.numbers: list[tuple[int, int]] = []
        self.stats: Counter = Counter()
        self.full = False           # the last note line reached the right margin

    def add_page(self, page: int, lines: list[Line]) -> None:
        if not lines or lines[-1].text.strip() != str(page - OFFSET):
            raise ValueError(f"PDF page {page}: the printed page number is not {page - OFFSET}")
        lines = lines[:-1]
        start = max((k for k, n in enumerate(lines) if n.size >= BODY), default=-1) + 1
        for k, n in enumerate(lines[:start]):
            if n.size < BODY:
                if not BASMALA.fullmatch(n.text):
                    raise ValueError(f"PDF page {page}: a small line above the translation is not the basmala")
                self._basmala(page, n)
            elif n.size >= TITLE:
                self._title(n.text)
            elif k == 0 and self._head(n):
                self.stats["running heads"] += 1
            else:
                self._translation(page, n)
        self._notes(page, lines[start:])

    def _basmala(self, page: int, n: Line) -> None:
        self.stats["basmala lines at the notes' size"] += 1

    def _title(self, text: str) -> None:
        m = re.match(r"\s*(\d+)\s*\.", text)
        if m:
            if int(m[1]) != self.surah + 1:
                raise ValueError(f"surah {m[1]} after surah {self.surah}")
            self.surah, self.ayah = int(m[1]), 1

    @staticmethod
    def _head(n: Line) -> bool:
        """The running head: the surah's name and 'surah: ayah', with no raised character."""
        return re.search(r"\d+: ?\d+", n.text) is not None and all(g.size >= RAISED for g in n.glyphs)

    def _number(self, page: int, n: int) -> None:
        last = self.numbers[-1] if self.numbers else (0, 0)
        want = last[1] + 1 if last[0] == self.surah else 1
        # The print has no number at the first surah's first ayah (the basmala).
        if n != want and (self.surah, n, want) != (1, 2, 1):
            raise ValueError(f"PDF page {page}: ayah {n} where {self.surah}:{want} is due")
        if n == 1:
            self.words[(self.surah, 1)] = 0     # what came before it is the basmala
        self.ayah = n
        self.numbers.append((self.surah, n))

    def _translation(self, page: int, n: Line) -> None:
        # The line as words, ayah numbers and letters, in order.
        parts: list[tuple[str, str]] = []
        kind = ""
        for g in n.glyphs:
            raised = g.size < RAISED
            k = "" if not g.text.strip() else "word" if not raised else "number" if g.text.isdigit() else "letter"
            if k and k == kind and k != "letter":
                parts[-1] = (k, parts[-1][1] + g.text)
            elif k:
                parts.append((k, g.text))
            kind = k
        for k, s in parts:
            if k == "number":
                self._number(page, int(s))
            elif k == "letter":
                if not s.isalpha():
                    raise ValueError(f"PDF page {page}: a raised {s!a} in the translation")
                key = (self.surah, self.ayah)
                self.markers.append(Marker(page, s, *key, self.words[key]))
            elif re.search(r"[A-Za-z]", s):
                self.words[(self.surah, self.ayah)] += 1

    def _notes(self, page: int, lines: list[Line]) -> None:
        margin = max((g.x + g.width for n in lines for g in n.glyphs if g.text != " "), default=0)
        above = None
        for n in lines:
            raised = [g for g in n.glyphs if g.size < RAISED and g.text.strip()]
            body = [g for g in n.glyphs if g.size >= RAISED]
            while body[0].text == " ":
                body.pop(0)
            while body[-1].text == " ":
                body.pop()
            if raised:
                if len(raised) > 1 or raised[0].x > body[0].x or not raised[0].text.isalpha():
                    raise ValueError(f"PDF page {page}: a raised character inside a note")
                self.notes.append(Note(page, raised[0].text))
            elif not self.notes:
                raise ValueError(f"PDF page {page}: note text before the first note")
            elif above is None:
                self.stats["notes that go on over the page"] += 1
                if not self.full:
                    self.notes[-1].paragraphs.append([])
            elif above - n.y > GAP:
                self.notes[-1].paragraphs.append([])
            self.notes[-1].paragraphs[-1].append((page, body))
            above = n.y
            self.full = body[-1].x + body[-1].width > margin - 3

    def finish(self) -> None:
        for m in self.markers:
            m.after = self.words[(m.surah, m.ayah)] - m.before


# ---------------------------------------------------------------- a note's ayahs (tested)

def note_ranges(notes: list[Note], markers: list[Marker], placed: dict, not_notes: set,
                read_as: dict) -> list[tuple[int, int, int]]:
    """(surah, first, last) for each note: from the ayah after the last note's marker to its own marker.
    An ayah with two markers is in both notes. A short note whose marker is inside an ayah explains a
    word of that ayah: it does not end the group, and the next note starts where it would have.
    A letter printed twice for one note takes the note to its last place."""
    by: dict[tuple[int, str], list[Marker]] = defaultdict(list)
    for m in markers:
        by[(m.page, read_as.get((m.page, m.letter, m.surah, m.ayah), m.letter))].append(m)
    lost = set(by) - {(n.page, n.letter) for n in notes}
    if lost != set(not_notes):
        raise ValueError(f"letters in the translation without a note: {sorted(lost ^ set(not_notes))}")
    out: list[tuple[int, int, int]] = []
    done = (0, 0)                # the last ayah a note has closed
    for n in notes:
        key = (n.page, n.letter)
        ms = by.get(key, [])
        if key in placed:
            if ms:
                raise ValueError(f"PDF page {key}: placed by hand, but the print has its letter")
            end, how = placed[key]
            if how == "same":
                out.append(out[-1])
                continue
            inside = how == "own"
        elif ms:
            end = (ms[-1].surah, ms[-1].ayah)
            inside = len(ms) == 1 and ms[0].after > 0 and len(n.words()) <= GLOSS_WORDS
        else:
            raise ValueError(f"PDF page {key}: a note whose letter is not in the translation")
        if inside:
            out.append((end[0], end[1], end[1]))
            continue
        if end < done:
            raise ValueError(f"PDF page {key}: the note ends at {end}, before {done}")
        first = done[1] + 1 if done[0] == end[0] else 1
        out.append((end[0], min(first, end[1]), end[1]))
        done = end
    return out


def record_keys(ranges: list[tuple[int, int, int]]) -> list[str]:
    seen: Counter = Counter()
    out = []
    for s, a, b in ranges:
        k = f"{s}:{a}" if a == b else f"{s}:{a}-{b}"
        seen[k] += 1
        out.append(k if seen[k] == 1 else f"{k}#{seen[k]}")
    return out


# ---------------------------------------------------------------- a note's text (tested)

LETTERS = r"[A-Za-z\u00c0-\u024f\u2018\u2019'-]"
WORD_END = re.compile(LETTERS + "*-$")
WORD_START = re.compile(LETTERS + "*")
WORDS = re.compile(LETTERS + "+")


HYPHEN = "<hyphen/>"


def split_word(left: str, right: str, qul: Counter, book: Counter) -> bool:
    """True when the hyphen at a line's end only splits a word: QUL's copy, or else the print inside
    a line, has the word without it more often than with it. Kept otherwise."""
    a, b = WORD_END.search(left)[0], WORD_START.match(right)[0]
    whole, hyphened = (a[:-1] + b).lower(), (a + b).lower()
    if qul[whole] != qul[hyphened]:
        return qul[whole] > qul[hyphened]
    return book[whole] > book[hyphened]


def words_in(texts) -> Counter:
    return Counter(w.lower() for t in texts for w in WORDS.findall(t))


def note_text(n: Note, page_before: int, qul: Counter, book: Counter, stats: Counter) -> tuple[str, int]:
    """The record of a note, and the PDF page it ends on. qul and book: how often each has a word."""
    out = []
    page = page_before
    for i, lines in enumerate(n.paragraphs):
        s, italic, space = "", False, ""        # space: written before the next character, outside <i>
        for k, (p, line) in enumerate(lines):
            if k:
                left = "".join(g.text for g in lines[k - 1][1])
                if not left.endswith("-"):
                    space = " "
                elif split_word(left, "".join(g.text for g in line), qul, book):
                    s = s[:-1] + HYPHEN
                    stats["hyphens that only split a word at a line's end (<hyphen/>)"] += 1
                else:
                    stats["hyphens at a line's end, kept"] += 1
            if p != page:
                mark = f'<page n="{p - OFFSET}"/>'
                if k:
                    s, space = s + space + mark, ""
                else:
                    out.append(mark)
                page = p
            for g in line:
                if g.text == MISSING or g.text in "<>&":
                    raise ValueError(f"PDF page {p}: a character that cannot be stored: {g.text!a}")
                if g.text == " ":
                    stats["spaces after a space"] += space != ""
                    space += " "
                    continue
                if ("Italic" in g.font) != italic:
                    s, space = (s + "</i>" + space if italic else s + space + "<i>"), ""
                    italic = not italic
                s, space = s + space + g.text, ""
        if i == 0:
            out.append(f'<note n="{n.letter}"/>')
        out.append(f"<p>{s}{'</i>' if italic else ''}</p>\n")
        stats["paragraphs"] += 1
    return "".join(out).rstrip("\n"), page


TAG = re.compile(r"<[^>]*>")


def printed(paragraph: list[tuple[int, list[Glyph]]]) -> str:
    """A paragraph as the print has it: its lines, a space between two but after a hyphen."""
    lines = ["".join(g.text for g in b) for _, b in paragraph]
    return "".join(s if s.endswith("-") else s + " " for s in lines[:-1]) + lines[-1]


def prove(notes: list[Note], records: list[tuple[str, str]]) -> list[str]:
    """Problems: the records must give every paragraph of the notes exactly, and their letters."""
    if len(notes) != len(records):
        return [f"{len(records)} records for {len(notes)} notes"]
    errors = []
    for n, (key, text) in zip(notes, records):
        got = [TAG.sub("", s.replace(HYPHEN, "-")) for s in re.findall(r"<p>(.*?)</p>", text, re.S)]
        if got != [printed(q) for q in n.paragraphs]:
            errors.append(f"{key}: the record is not the print's text")
        if TAG.sub("", re.sub(r"<p>.*?</p>", "", text, flags=re.S)).strip():
            errors.append(f"{key}: text outside a paragraph")
        if re.findall(r'<note n="(.)"/>', text) != [n.letter]:
            errors.append(f"{key}: the note's letter is not the print's")
    return errors


# ---------------------------------------------------------------- the cross-check with QUL (tested)

def plain_words(text: str) -> list[str]:
    text = html.unescape(TAG.sub(" ", text.replace(HYPHEN, ""))).replace("\u2014", " ").replace("\u2013", " ")
    return [w for w in (re.sub(r"[^0-9a-z\u00c0-\u024f]", "", w.lower()) for w in text.split()) if w]


def shingles(w: list[str]) -> set:
    return {tuple(w[i:i + 3]) for i in range(max(1, len(w) - 2))}


def match_qul(records: list[tuple[str, str]], qul: list[tuple[str, str]]) -> list[list[int]]:
    """For each of QUL's groups (its ayah_keys and text), the notes that share at least half of their
    strings of three words, or half of the group's. A note or group of a few words ("The Quran.") is found
    in many places: it must be on the group's own surah, within three ayahs."""
    where = defaultdict(set)
    words = [plain_words(t) for _, t in records]
    notes = [shingles(w) for w in words]
    for i, s in enumerate(notes):
        for x in s:
            where[x].add(i)

    def near(i: int, ayahs: list[str]) -> bool:
        s, r = records[i][0].split("#")[0].split(":")
        first, last = (tuple(map(int, k.split(":"))) for k in (ayahs[0], ayahs[-1]))
        return first <= (int(s), int(r.split("-")[-1]) + 3) and (int(s), int(r.split("-")[0]) - 3) <= last

    out = []
    for ayahs, text in qul:
        w = plain_words(text)
        s = shingles(w)
        votes = Counter(i for x in s for i in where.get(x, ()))
        out.append(sorted(i for i, n in votes.items() if n >= 0.5 * min(len(notes[i]), len(s))
                          and (min(len(w), len(words[i])) >= 12 or near(i, ayahs.split(",")))))
    return out


def differences(record: str, other: str) -> list[tuple[str, str]]:
    """The words that differ between QUL's text and the print's: (QUL's, the print's)."""
    a, b = plain_words(other), plain_words(record)
    return [(" ".join(a[i1:i2]), " ".join(b[j1:j2]))
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
            if tag != "equal" and "".join(a[i1:i2]) != "".join(b[j1:j2])]


def read_qul(path: Path) -> list[tuple[str, str]]:
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute("SELECT ayah_keys, text FROM tafsir WHERE text <> '' ORDER BY rowid").fetchall()
    finally:
        con.close()


# ---------------------------------------------------------------- run

def as_in_the_book(page: int, glyphs: list[Glyph], stats: Counter) -> list[Glyph]:
    """Without the text that the PDF sets again over the book's."""
    kept = [g for g in glyphs if g.font not in ON_TOP.get(page, ())]
    again = sum(g.text != " " for g in glyphs) - sum(g.text != " " for g in kept)
    if again:
        stats["characters set again over painted boxes, not read"] += again
    return kept


def read_print(path: Path, book: Book | None = None) -> Book:
    """book: one that also keeps what this script leaves out (15_print_translations.py)."""
    doc = Pdf(path.read_bytes())
    pages = doc.pages()
    book = book or Book()
    for p in range(FIRST, LAST + 1):
        glyphs = [Glyph(plain(g.text), g.x, g.y, g.size, g.font, g.width) for g in doc.glyphs(pages[p - 1])]
        book.add_page(p, page_lines(as_in_the_book(p, glyphs, book.stats), book.stats))
    book.finish()
    return book


def edition_record(path: Path, keys: list[str], links: list[dict], stats: Counter) -> dict:
    near = [f"{r['surah']}:{r['ayah']}" for r in links if r["how"] == "nearby"]
    return {
        "edition_id": EDITION,
        "language": "en",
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
            "script": SCRIPT, "version": VERSION,
            "added": ["a heading per note: its ayahs", "the print's page, note letter, paragraphs, italics and split words as tags"],
            "not_stored": ["line breaks"],
            "proof": "passed: the files give back every paragraph of every note in the PDF exactly",
            "counts": dict(sorted(stats.items())),
        },
        "ayah_links": {
            "method": "print_markers",
            "explained": "The print puts a note's letter in the translation after the ayahs the note explains.",
            "passages": len(keys), "placed_by_hand": len(PLACED), "ayahs_without_a_note": near,
        },
        "checked_by_a_person": None,
        "about": [
            "Tazkirul Quran by Maulana Wahiduddin Khan (d. 1442 AH, 2021 CE), in English: the commentary printed as "
            "notes under his translation of the Quran.",
            f"The text is the print's: {PRINT} It was read from the publisher's own PDF ({PDF_URL}), downloaded on "
            f"{DOWNLOADED}, and checked against it character by character. On page 221 (4:58-60) that PDF words one "
            "sentence differently from the printed book; the book's wording, from a copy of the 2024 reprint, is kept.",
            "It was compared with the copy in the Quranic Universal Library (QUL, Tarteel), which agrees almost "
            "everywhere; where they differ, the print's wording is kept.",
            f"Each of the {len(keys):,} notes is shown with the ayahs its letter follows in the print. {len(near)} ayahs "
            "at the ends of some surahs have no note after them in the print; they open the note before.",
        ],
    }


def compare(records: list[tuple[str, str]], notes: list[Note], path: Path) -> dict:
    qul = read_qul(QUL)
    rows, same, ends, used = [], 0, 0, set()
    found = match_qul(records, qul)
    by_first: dict[int, list[int]] = defaultdict(list)     # notes joined in one group, or a note in two groups
    for q, hits in enumerate(found):
        for i in hits:
            by_first[i].append(q)
    for q, (ayahs, text) in enumerate(qul):
        keys = ayahs.split(",")
        label = keys[0] if len(keys) == 1 else f"{keys[0]} to {keys[-1]}"
        hits = found[q]
        if not hits:
            rows.append({"qul_ayahs": label, "note": "", "page": "", "qul": " ".join(plain_words(text)), "print": ""})
            continue
        used.update(hits)
        groups = sorted({g for i in hits for g in by_first[i]})
        if groups[0] != q:
            continue            # compared with the first group of the same note
        diff = differences(" ".join(records[i][1] for i in hits), " ".join(qul[g][1] for g in groups))
        same += not diff
        s, r = records[hits[-1]][0].split("#")[0].split(":")
        ends += f"{s}:{r.split('-')[-1]}" == keys[-1]
        rows += [{"qul_ayahs": label, "note": " + ".join(records[i][0] for i in hits),
                  "page": notes[hits[0]].page - OFFSET, "qul": a, "print": b} for a, b in diff]
    for i, (key, text) in enumerate(records):
        if i not in used:
            rows.append({"qul_ayahs": "", "note": key, "page": notes[i].page - OFFSET, "qul": "",
                         "print": " ".join(plain_words(text))})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(csv_text(["qul_ayahs", "note", "page", "qul", "print"], rows), encoding="utf-8-sig", newline="")
    return {"QUL's groups": len(qul), "found in the print": sum(1 for v in found if v),
            "word for word the same": same, "end on the same ayah": ends, "notes not in QUL": len(records) - len(used),
            "differences listed": len(rows)}


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description="Import the English Tazkirul Quran from the print's PDF.")
    ap.add_argument("--replace", action="store_true",
                    help="replace text or link files that differ from what is there (only with the user's yes)")
    args = ap.parse_args(argv)
    if sha256_of(PDF) != PDF_SHA256:
        raise SystemExit(f"{PDF.name} is not the file this script was written for")
    book = read_print(PDF)
    con = sqlite3.connect(f"file:{CONTENT_DB.as_posix()}?mode=ro", uri=True)
    ayahs = [(s, a) for s, a in con.execute("SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no, ayah_no")]
    con.close()
    if [(1, 1)] + book.numbers != ayahs:
        raise SystemExit(f"the print's ayah numbers ({len(book.numbers)} and 1:1) are not the Quran's {len(ayahs)}")

    stats = book.stats
    ranges = note_ranges(book.notes, book.markers, PLACED, NOT_NOTES, READ_AS)
    keys = record_keys(ranges)
    qul_words = words_in(html.unescape(TAG.sub(" ", t)) for _, t in read_qul(QUL))
    book_words = words_in("".join(g.text for g in b) for n in book.notes for q in n.paragraphs for _, b in q)
    records, page = [], 0
    for n, key in zip(book.notes, keys):
        text, page = note_text(n, page, qul_words, book_words, stats)
        records.append((key, text))
    links = ayah_links(keys, ayahs)
    by_note = {(n.page, n.letter): k for n, k in zip(book.notes, keys)}
    for m in book.markers:
        m.place = by_note.get((m.page, READ_AS.get((m.page, m.letter, m.surah, m.ayah), m.letter)), "")
    files = {f"{s:03d}.md": write_records([rec for rec, r in zip(records, ranges) if r[0] == s])
             for s in sorted({r[0] for r in ranges})}
    files["links.csv"] = csv_text(LINK_FIELDS, links)
    files["markers.csv"] = csv_text(MARKER_FIELDS, [
        {"page": m.page - OFFSET, "letter": m.letter, "surah": m.surah, "ayah": m.ayah, "words_before": m.before,
         "words_after": m.after, "place": m.place} for m in book.markers])
    folder = TEXT_DIR / EDITION
    changed = write_folder(folder, files, args.replace)
    back = [r for p in sorted(folder.glob("[0-9][0-9][0-9].md")) for r in read_records(p.read_bytes().decode("utf-8"))]
    errors = prove(book.notes, back)
    if [k for k, _ in back] != keys:
        errors.append("the records are not in the print's order")
    if errors:
        raise SystemExit("the proof failed:\n  " + "\n  ".join(errors[:20]))
    about = edition_record(PDF, keys, links, stats)
    (folder / "edition.json").write_bytes((json.dumps(about, indent=1, ensure_ascii=True) + "\n").encode("utf-8"))
    path = TEXT_DIR / "editions.csv"
    old = path.read_bytes().decode("utf-8")
    new = merge_editions(old, [{
        "edition_id": EDITION, "work": "tazkirulquran", "title": "Tazkirul Quran",
        "author": "Maulana Wahiduddin Khan (d. 2021 CE)", "print": PRINT, "source": "cpsglobal-pdf", "shamela_id": "",
        "pages_sha256": PDF_SHA256, "ayahs_by": "print_markers", "left_out": "; ".join(LEFT_OUT)}])
    if new != old:
        path.write_bytes(new.encode("utf-8"))

    check = compare(records, book.notes, REPORTS_DIR / "t05_tazkir_vs_qul.csv")
    lines = [f"- notes: {len(book.notes)}; letters in the translation: {len(book.markers)}; placed by hand: {len(PLACED)}",
             f"- ayahs linked: {len({(r['surah'], r['ayah']) for r in links})}; with no note after them: "
             f"{len(about['ayah_links']['ayahs_without_a_note'])}", f"- files changed: {len(changed)}"]
    lines += [f"- {k}: {v}" for k, v in sorted(stats.items())]
    lines += ["", "## Against QUL's copy", ""] + [f"- {k}: {v}" for k, v in check.items()]
    lines += ["", "Each difference is in t05_tazkir_vs_qul.csv. The files were read back: they give every paragraph of "
              "every note in the PDF exactly."]
    out = REPORTS_DIR / "t05_tazkir_print_import.md"
    out.write_text("\n".join([f"# {SCRIPT} v{VERSION}", ""] + lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
