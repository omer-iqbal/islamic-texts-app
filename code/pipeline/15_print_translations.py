"""15 - Quran translations read from the publisher's PDF of a print (code/docs/translation-editions.md).

Imports Maulana Wahiduddin Khan's English and Urdu translations of the Quran from the two prints of his Tazkirul
Quran (the user, 2026-12-24), whose comments t05 and t06 import from the same PDFs:

    en.wahiduddin-khan-goodword-2016    ed. Farida Khanam, Goodword Books, reprinted 2016
    ur.wahiduddin-khan-goodword-2023    Goodword Books, reprinted 2023

The English PDF holds its characters (t05). The Urdu one holds only shapes, each a joined piece of a word (t06,
urdu_print.py): the letters come from the tables in data/overrides/tazkirulquran-ur/. The comments' letters.csv
gives most of them. Five tables were made for the translation, the first three by looking at the shapes:

    translation_letters.csv     the shapes that letters.csv does not have, and names that stand for another shape
                                here: a name listed here is read by its rows here alone (columns as letters.csv)
    translation_placed.csv      what is not one glyph for one piece of text (columns as placed.csv): words put
                                together from strokes, and drawn text (the opening letters of surahs, dashes)
    translation_outlined.csv    the lines of the thirteen pages that are pictures altogether; '|' between units
    translation_words.csv       what the count of words needs to know to set the spaces (Vocabulary): words that the
                                comments lack, words never cut in two, and words never written together. 'from' is
                                tanzil (a word of the Urdu translations of Tanzil) or eye (judged by reading)
    translation_spaces.csv      places where the count is wrong, one row each: the words as it cuts them, and as they
                                are right. Found by comparing with QUL's copy of the translation (the user's yes,
                                2026-12-25)

What is stored
    English     the characters as printed, each once. A line's end is a space, but none after a hyphen (all are
                in compound words) and none beside an em dash (the print sets none inside a line). A few spaces
                are set at the size of a note's letter, or only as a gap: they are spaces here. The opening
                letters that stand on a line of their own are a paragraph. A note's letter is not stored here:
                its place is in the notes' markers.csv. Italic characters are in <i>...</i> (word_tags.py).
    Urdu        the letters of the shapes. The PDF does not store the spaces between words: after a joining
                letter and around signs the rule is fixed; elsewhere the count of words in QUL's copy of the
                comments decides (Words), with translation_words.csv and translation_spaces.csv. What was a close call
                is listed.

The groups of verses that flow together (the user, 2026-12-30; translation_groups.py): in English each paragraph of the
translation (a new page, or a gap, starts one), in Urdu the translation between two comments. A part that starts inside
an ayah belongs to the group before it.

Left out, and counted: the ayah numbers with their signs, the translation of the basmala above a surah (it is
1:1's own text, printed again), the star and the foot line that mark a juz.

Writes, only its own editions
    edition, edition_name       described in data/overrides/translations.csv (source 'print')
    quran_translation_text      one row per ayah
    edition.duplicate_of        of the copies that translations.csv names a copy of one of these
    data/text/quran/<edition>/  and its row of data/text/books.csv, when the edition is new there (--init). Files
                                that are there are not touched: 14_text.py compares them with this import. Only
                                --replace <edition> writes them again (after the user's yes), and not when the
                                edition has a correction, a verification or a matched word.
    data/text/quran-pages/, data/text/quran-groups/     the ayahs' pages and groups, once (--init)

The proof (nothing is written if it fails): every glyph of every line of the translation is in the text once, or
among what is left out; every ayah of the Quran is there, in the print's order, and not empty; the new tables are
used as often as they say; the stored English equals the print's characters.

Usage (from the project root, after 08 and 13, before 14)
    python code/pipeline/15_print_translations.py [--init | --replace <edition> | --ends]

Reports
    output/reports/15_print_translations.md     counts and addresses
    output/reports/15_urdu_spaces.csv           the spaces that were close calls
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import quran_schema  # noqa: E402
import t05_tazkir_print_import as t05  # noqa: E402
import t06_tazkir_urdu_print_import as t06  # noqa: E402
import translation_groups  # noqa: E402
import translation_pages  # noqa: E402
import word_tags  # noqa: E402
from pdf_text import Glyph, Pdf  # noqa: E402
from t01_tafsir_import import csv_text  # noqa: E402
from urdu_print import DIGITS, Mark, Unit, Words, page_rows, spelled  # noqa: E402

SCRIPT = "15_print_translations.py"
VERSION = "1.5"
SOURCE = "cpsglobal-pdf"        # edition.source of every edition this script owns
ENGLISH = "en.wahiduddin-khan-goodword-2016"
URDU = "ur.wahiduddin-khan-goodword-2023"
LANGUAGES = {ENGLISH: ("en", "ltr"), URDU: ("ur", "rtl")}
FILES = {ENGLISH: (t05.PDF, t05.PDF_SHA256, t05.PDF_URL, t05.DOWNLOADED, t05.PRINT),
         URDU: (t06.PDF, t06.PDF_SHA256, t06.PDF_URL, t06.DOWNLOADED, t06.PRINT)}
TABLES = t06.TABLES
OWN_TABLES = ("translation_letters.csv", "translation_placed.csv", "translation_outlined.csv", "translation_words.csv",
              "translation_spaces.csv")
PROVENANCE = "edition.print"
TEXT_DIR = common.PROJECT_ROOT / "data" / "text"

Key = tuple[int, int]


@dataclass
class Edition:
    texts: dict[Key, str] = field(default_factory=dict)
    counts: Counter = field(default_factory=Counter)
    errors: list[str] = field(default_factory=list)
    close: list[dict] = field(default_factory=list)
    pages: translation_pages.Pages = field(default_factory=dict)       # the printed pages on which each ayah stands
    starts: set[Key] = field(default_factory=set)       # the ayahs that start a group (translation_groups.py)


# ---------------------------------------------------------------- English (tested)

DASH = "\u2014"
OPENS = "\u2018\u201c[("         # a word can start with one of these
OPENING_GAP = 16                # points: the lines of the translation are 12 to 14 apart
WORD_GAP = 1.5                  # points: letters of one word stand closer (0.7 at most; the narrowest space is 2.5)


class English(t05.Book):
    """The lines of each ayah: every character but the ayah numbers and the notes' letters."""

    def __init__(self):
        super().__init__()
        self.lines: dict[Key, list[tuple[int, float, str]]] = defaultdict(list)     # ayah -> (page, height, text)
        self.italic: dict[Key, list[bool]] = defaultdict(list)      # of each of its characters that is not a space
        self.starts: set[Key] = set()                               # the ayahs whose number starts a paragraph
        self.above: tuple[int, float] | None = None                 # the line above: its page and height; no line yet

    def _title(self, text: str) -> None:
        super()._title(text)
        self.above = None

    def _basmala(self, page: int, n: t05.Line) -> None:
        super()._basmala(page, n)
        if page == t05.FIRST:               # above every other surah it is not a numbered ayah
            self.lines[(1, 1)].append((page, n.y, n.text))
            self.italic[(1, 1)] += [x for g in n.glyphs for x in self.slant(g)]

    def _translation(self, page: int, n: t05.Line) -> None:
        super()._translation(page, n)       # the ayah it ends in; the numbers are checked there
        numbers = []                        # each number's last figure, and the number
        raised = [(i, g) for i, g in enumerate(n.glyphs) if g.text.strip() and g.size < t05.RAISED]
        for i, g in raised:
            if g.text.isdigit():
                if numbers and i == numbers[-1][0] + 1:
                    numbers[-1] = (i, numbers[-1][1] + g.text)
                else:
                    numbers.append((i, g.text))
        paragraph = not self.above or self.above[0] != page or self.above[1] - n.y > OPENING_GAP
        if paragraph and numbers and raised[0][0] == next(i for i, g in enumerate(n.glyphs) if g.text.strip()):
            self.starts.add((self.surah, int(numbers[0][1])))
        self.above = page, n.y
        starts = dict(numbers)
        ayah = int(numbers[0][1]) - 1 if numbers else self.ayah
        text, italic, last, small = "", [], None, False     # small: a space of a number's size since the last character
        for i, g in enumerate(n.glyphs):
            if g.size >= t05.RAISED:
                if last and self.missing_space(last, small, g):
                    text += " "
                    self.stats["spaces set small, or only as a gap"] += 1
                text += g.text
                italic += self.slant(g)
                last, small = g, False
            elif i in starts:
                self._put(page, n.y, ayah, text, italic)
                ayah, text, italic, last = int(starts[i]), "", [], None
            elif not g.text.strip():
                small = True
        self._put(page, n.y, ayah, text, italic)

    @staticmethod
    def slant(g: Glyph) -> list[bool]:
        return ["Italic" in g.font for c in g.text if not c.isspace()]

    @staticmethod
    def missing_space(last: Glyph, small: bool, g: Glyph) -> bool:
        """Whether a word's space stands between two characters, but not as a character of the text's size: it is
        set at the size of a note's letter, or the letters are only set apart."""
        if not last.text.strip() or not g.text.strip() or g.x - last.x - last.width <= WORD_GAP:
            return False
        if small:
            return g.text.isalnum() or g.text in OPENS
        return last.text.isalpha() and g.text.isalpha()

    def _put(self, page: int, y: float, ayah: int, text: str, italic: list[bool]) -> None:
        if ayah > 0:
            self.lines[(self.surah, ayah)].append((page, y, text))
            self.italic[(self.surah, ayah)] += italic
        elif text.strip():
            raise ValueError(f"PDF page {page}: words before the first ayah of surah {self.surah}")


def join_lines(lines: list[tuple[int, float, str]], counts: Counter) -> str:
    """An ayah's text from its lines. A line set far above the next one is a paragraph."""
    out, last = "", None
    for page, y, s in lines:
        s = s.strip(" ")
        if not s:
            continue
        if last is None:
            out = s
        elif last[0] == page and last[1] - y > OPENING_GAP:
            out += "\n" + s
            counts["paragraphs after the first"] += 1
        elif out.endswith("-") or out.endswith(DASH) or s.startswith(DASH):
            out += s
            counts["line ends at a hyphen or a dash, no space"] += 1
        else:
            out += " " + s
        last = (page, y)
    return out


def with_italics(text: str, italic: list[bool]) -> str:
    """The text with its italic characters in <i>...</i>; italic: one for each character that is not a space.
    A space is italic between two that are, a paragraph's end is not."""
    marks = iter(italic)
    out, spaces, open_ = "", "", False
    for c in text:
        if c.isspace():
            spaces += c
            continue
        slant = next(marks)
        if open_ and (not slant or "\n" in spaces):
            out, open_ = out + "</i>", False
        out += spaces + ("<i>" if slant and not open_ else "") + c
        open_, spaces = slant, ""
    return out + ("</i>" if open_ else "") + spaces


def read_english(path: Path) -> Edition:
    book = t05.read_print(path, English())
    e = Edition(starts=book.starts)
    for k, lines in book.lines.items():
        written = [page for page, *_, s in lines if s.strip()]      # a page can start with the space after an ayah
        e.pages[k] = translation_pages.Span(lines[0][0] - t05.OFFSET, (written or [lines[0][0]])[-1] - t05.OFFSET)
        text = join_lines(lines, e.counts)
        if text != text.strip():        # a no-break space ties the last word to the next ayah's number
            text = text.strip()
            e.counts["no-break spaces at an ayah's end (left out)"] += 1
        if text:
            e.texts[k] = text
        want = re.sub(r"\s", "", "".join(s for *_, s in lines))
        if re.sub(r"\s", "", text) != want:
            e.errors.append(f"{k[0]}:{k[1]}: not the characters of the print")
        elif any(book.italic[k]):
            e.texts[k] = with_italics(text, book.italic[k])
            if word_tags.parse(e.texts[k]) != (text, [], []):
                e.errors.append(f"{k[0]}:{k[1]}: its italics are not in order")
            e.counts["ayahs with italics"] += 1
            e.counts["italic stretches"] += e.texts[k].count("<i>")
            e.counts["italic characters, without spaces"] += sum(book.italic[k])
        e.counts["lines"] += len(lines)
    e.counts["letters of notes, not stored here"] = len(book.markers)
    e.counts["spaces set small, or only as a gap"] = book.stats["spaces set small, or only as a gap"]
    return e


# ---------------------------------------------------------------- Urdu (tested)

STAR = "\u2606"                 # beside the first ayah of a juz
FULL_STOP = "\u06d4"
FOOT = 30                       # points: a line below this is under the page's text
# (page, glyph): letters and signs drawn after the word that follows them, and over it
READ_FIRST = {(48, 362), (501, 13), (1050, 145), (1089, 424), (1094, 34)}


class Letters(t06.Letters):
    """letters.csv, with the names of translation_letters.csv read by that table alone."""

    def __init__(self, shared: list[dict], own: list[dict]):
        names = {(r["font"], r["char"]) for r in own}
        super().__init__([r for r in shared if (r["font"], r["char"]) not in names] + own)
        self.own = own

    def wrong_uses(self) -> list[str]:
        return [f"{' '.join(self.key(r))}: {self.used[self.key(r)]}" for r in self.own
                if self.used[self.key(r)] != int(r["uses"])]


class Ayahs:
    """The units of the translation's lines, cut at the ayah numbers."""

    def __init__(self, due: list[Key]):
        self.due = due                  # the ayahs of the Quran, in order
        self.next = 0
        self.units: dict[Key, list[Unit]] = {}
        self.basmala: dict[int, list[Unit]] = {}        # the one above surah n
        self.left_out: list[Unit] = []
        self.counts: Counter = Counter()
        self.comment_lines = 0          # of the comments above the line that comes next
        self.starts: set[Key] = set()   # the first ayahs after a comment
        self.after_comment = True

    def below(self, comment_lines: int) -> None:
        """The next line has so many lines of comments above it, since the book's start."""
        self.after_comment |= comment_lines > self.comment_lines
        self.comment_lines = comment_lines

    def number(self, page: int, figures: str) -> bool:
        """Whether the figures are the number of the next ayah. Figures in the translation's own words are
        listed in t06.NOT_AYAHS; any other is an error."""
        due = str(self.due[self.next][1]) if self.next < len(self.due) else "none"
        if figures == due:
            self.units[self.due[self.next]] = []
            if self.after_comment:
                self.starts.add(self.due[self.next])
                self.after_comment = False
            self.next += 1
            return True
        if (page, figures) in t06.NOT_AYAHS:
            self.counts["numbers in the translation's words"] += 1
            return False
        raise ValueError(f"page {page}: the ayah number {figures}, not {due}")

    def line(self, page: int, units: list[Unit]) -> None:
        if self.above_a_surah(units):
            self.basmala[self.due[self.next][0]] = units
            return
        i = 0
        while i < len(units):
            j = i
            while j < len(units) and units[j].text in DIGITS:
                j += 1
            if j > i and self.number(page, "".join(str(DIGITS.index(u.text)) for u in units[i:j])):
                if j == len(units) or units[j].text != FULL_STOP:
                    raise ValueError(f"page {page}: no sign after the number of {self.due[self.next - 1]}")
                self.left_out += units[i:j + 1]
                self.counts["ayah numbers"] += 1
                i = j + 1
            elif units[i].text == STAR:
                self.left_out.append(units[i])
                self.counts["stars at the first ayah of a juz"] += 1
                i += 1
            else:
                if not self.next:
                    raise ValueError(f"page {page}: words before the first ayah")
                self.units[self.due[self.next - 1]] += units[i:max(j, i + 1)]
                i = max(j, i + 1)

    def above_a_surah(self, units: list[Unit]) -> bool:
        """Whether the line is the basmala above the next surah: the words of 1:1 again."""
        if not 1 < self.next < len(self.due) or self.due[self.next][1] != 1:
            return False
        return t06.letters_of(joined(units)) == t06.letters_of(joined(self.units[(1, 1)]))


def read_first(units: list[Unit]) -> list[Unit]:
    out: list[Unit] = []
    for u in units:
        at = len(out) - 1 if out and any((u.row[0], n) in READ_FIRST for n in u.marks) else len(out)
        out.insert(at, u)
    return out


class Vocabulary(Words):
    """The word counts of QUL's copy of the comments, with translation_words.csv (its rows: kind and words):
        word        a word that copy lacks
        together    a word it writes in two ways, never cut in two here
        apart       two words or more, never written together here"""

    TIMES = 20                          # a row counts as if the copy had its words this often more

    def __init__(self, texts: list[str], rows: list[dict]):
        self.whole = {spelled(r["words"]) for r in rows if r["kind"] == "together"}
        apart = [spelled(r["words"]) for r in rows if r["kind"] == "apart"]
        self.apart = {s.replace(" ", ""): s.split(" ") for s in apart}
        super().__init__([*texts, *[r["words"] for r in rows] * self.TIMES])

    def settled(self, run: list[str]) -> list[str]:
        out: list[str] = []
        for word in super().settled(run):
            for w in self.apart.get(word, [word]):
                if out and out[-1] + w in self.whole:
                    out[-1] += w
                else:
                    out.append(w)
        return out


def urdu_gaps(units: list[Unit], words: Vocabulary, counts: Counter) -> tuple[list[bool], list[tuple[int, float]]]:
    """A space or none after each unit but the last, and the close calls: (place, by how much)."""
    gaps, close = t06.spaces(units, "", words, counts)
    start = 0
    for i, u in enumerate(units[:-1]):          # two words side by side in a line that are one word in the list
        if not gaps[i]:
            continue
        end = i + 1
        while end < len(gaps) and not gaps[end]:
            end += 1
        if u.row == units[i + 1].row and spelled(joined(units[start:end + 1])) in words.whole:
            gaps[i] = False
            counts["spaces taken out: one word in the list"] += 1
        else:
            start = i + 1
    return gaps, close


def joined(units: list[Unit]) -> str:
    return "".join(u.text for u in units)


def set_spaces(units: list[Unit], gaps: list[bool], counted: str, right: str) -> bool:
    """Sets the spaces of the first place where the words stand as counted; False if there is none.
    Only spaces can differ between the two, and only where the print has one shape beside another."""
    letters = right.replace(" ", "")
    if letters != counted.replace(" ", ""):
        raise ValueError(f"translation_spaces.csv: {counted!a} and {right!a} are not the same letters")
    cuts = {len(right[:i].replace(" ", "")) for i, c in enumerate(right) if c == " "}
    for i in range(len(units)):
        ends, n = [], 0                 # the letters before the end of each shape
        for u in units[i:]:
            n += len(u.text)
            ends.append(n)
            if n >= len(letters):
                break
        j = i + len(ends)
        whole = (i == 0 or gaps[i - 1]) and (j == len(units) or gaps[j - 1])
        if whole and urdu_text(units[i:j], gaps[i:j - 1]) == counted and cuts <= set(ends[:-1]):
            gaps[i:j - 1] = [n in cuts for n in ends[:-1]]
            return True
    return False


def urdu_text(units: list[Unit], gaps: list[bool]) -> str:
    return "".join(u.text + " " * g for u, g in zip(units, [*gaps, False]))


def read_tables(folder: Path) -> tuple[Letters, dict, dict, dict]:
    """The letters; the placed words by (page, line); the glyphs of each page that a placed word uses (the
    comments' too: a stroke of theirs can stand near a line of the translation); the pages of pictures."""
    placed: dict[tuple[int, str], list[dict]] = defaultdict(list)
    taken: dict[int, set[int]] = defaultdict(set)
    for name in ("placed.csv", "translation_placed.csv"):
        for r in t06.read_csv(folder / name):
            p, glyphs = int(r["page"]), set(t06.spans(r["glyphs"]))
            if taken[p] & glyphs:
                raise ValueError(f"{name} uses a glyph of page {p} twice")
            taken[p] |= glyphs
            if name.startswith("translation"):
                placed[(p, r["line"])].append(r)
    outlined: dict[int, list[dict]] = defaultdict(list)
    for r in t06.read_csv(folder / "translation_outlined.csv"):
        outlined[int(r["page"])].append(r)
    odd = {p for (p, _), rows in placed.items() for r in rows if t06.odd_marks(r["text"])}
    odd |= {p for p, rows in outlined.items() for r in rows if t06.odd_marks(r["text"].replace("|", ""))}
    if odd:
        raise ValueError(f"vowel marks out of place in the translation's tables, pages {sorted(odd)}")
    letters = Letters(t06.read_csv(folder / "letters.csv"), t06.read_csv(folder / "translation_letters.csv"))
    return letters, placed, taken, outlined


def read_urdu(path: Path, due: list[Key], words: Words, folder: Path = TABLES) -> Edition:
    e = Edition()
    letters, placed, taken, outlined = read_tables(folder)
    doc = Pdf(path.read_bytes())
    pages = doc.pages()
    book = Ayahs(due)
    drawn_there: set[tuple[int, int]] = set()       # (page, glyph) of every line of the translation
    comments: dict[int, list[float]] = defaultdict(list)        # the heights of the comments' lines, by page
    for r in t06.read_csv(folder / "outlined_pages.csv"):
        if r["kind"] == "comment":
            comments[int(r["page"])].append(float(r["line"]))
    above = 0                                       # the comments' lines on the pages before
    for p in range(t06.FIRST, t06.LAST + 1):
        if p in outlined:
            for r in outlined[p]:
                book.below(above + sum(y > float(r["line"]) for y in comments[p]))
                book.line(p, t06.table_units(p, float(r["line"]), r["text"]))
            e.counts["lines of the pages that are pictures"] += len(outlined[p])
            above += len(comments[p])
            continue
        drawn = [Mark(i, g.font, g.text, g.face, round(g.x, 2), round(g.y, 2), round(g.size, 2), round(g.width, 3))
                 for i, g in enumerate(doc.glyphs(pages[p - 1], upright=True))]
        by = {m.n: m for m in drawn}
        rows, margin = page_rows(drawn)
        lines = [(r.y, r.marks) for r in rows if r.kind == "translation" and (p, round(r.y)) not in t06.READ_AS_COMMENT]
        comments[p] = [r.y for r in rows if (r.kind == "comment" or (p, round(r.y)) in t06.READ_AS_COMMENT)
                       and (p != t06.OPENING[0] or r.y <= t06.OPENING[1])]
        if p == t06.OPENING[0]:
            opening = [(r.y, [m for m in r.marks if margin - m.right >= t06.OPENING[2] and m.font.startswith("DEHL")])
                       for r in rows if r.y > t06.OPENING[1] and r.kind in ("translation", "comment")]
            lines = [n for n in opening if n[1]] + [n for n in lines if n[0] <= t06.OPENING[1]]
        for y, marks in lines:
            here = placed.pop((p, f"{y:.1f}"), [])
            if [r for r in here if r["kind"] == "pieces" and t06.missed_marks(p, r, by, letters)]:
                raise ValueError(f"translation_placed.csv: page {p}, line {y:.1f}: other vowel marks than the print's")
            units = read_first(t06.row_units(p, y, marks, here, taken[p], letters))
            drawn_there |= {(p, m.n) for m in marks if m.n not in taken[p]}
            drawn_there |= {(p, n) for r in here for n in t06.spans(r["glyphs"])}
            e.counts["lines"] += 1
            e.counts["words from strokes"] += sum(r["kind"] == "pieces" for r in here)
            e.counts["words and dashes drawn as pictures"] += sum(r["kind"] == "outlines" for r in here)
            if y < FOOT:
                book.left_out += units
                e.counts["foot lines that name a juz"] += 1
            elif units:
                book.below(above + sum(c > y for c in comments[p]))
                book.line(p, units)
        above += len(comments[p])
    if placed:
        e.errors.append(f"translation_placed.csv has lines the print does not: {sorted(placed)[:5]}")
    e.errors += [f"translation_letters.csv: other uses than it says: {x}" for x in letters.wrong_uses()]
    if book.next != len(due):
        e.errors.append(f"the print ends at {due[book.next - 1]}")

    kept = [*book.units.values(), *book.basmala.values(), book.left_out]
    used = Counter((u.row[0], n) for us in kept for u in us for n in u.marks)
    if set(used) != drawn_there or max(used.values()) > 1:
        e.errors.append(f"glyphs not in the text once: {sorted(set(used) ^ drawn_there)[:5]}")
    corrected: dict[str, list[dict]] = defaultdict(list)
    for r in t06.read_csv(folder / "translation_spaces.csv"):
        corrected[r["ayah"]].append(r)
    for k, units in book.units.items():
        gaps, doubts = urdu_gaps(units, words, e.counts)
        for r in corrected.pop(f"{k[0]}:{k[1]}", []):
            if set_spaces(units, gaps, r["counted"], r["right"]):
                e.counts["places in translation_spaces.csv"] += 1
            else:
                e.errors.append(f"{k[0]}:{k[1]}: a row of translation_spaces.csv fits no place")
        e.texts[k] = urdu_text(units, gaps)
        e.pages[k] = translation_pages.Span(units[0].row[0] - t06.OFFSET, units[-1].row[0] - t06.OFFSET)
        e.close += [{"ayah": f"{k[0]}:{k[1]}", "page": units[i].row[0],
                     "before": urdu_text(units[:i + 1], gaps[:i])[-40:],
                     "after": urdu_text(units[i + 1:], gaps[i + 1:])[:40], "space": "yes" if gaps[i] else "no",
                     "by": f"{lead:.2f}"} for i, lead in doubts]
    if corrected:
        e.errors.append(f"translation_spaces.csv has ayahs the print does not: {sorted(corrected)[:5]}")
    e.starts = book.starts
    e.counts += book.counts
    e.counts["glyphs"] = len(drawn_there)
    e.counts["basmala lines above a surah"] = len(book.basmala)
    return e


# ---------------------------------------------------------------- run


def check(e: Edition, due: list[Key]) -> list[str]:
    errors = list(e.errors)
    for what, ks in (("missing or empty", [k for k in due if not e.texts.get(k, "").strip()]),
                     ("not in the ayah table", sorted(set(e.texts) - set(due))),
                     ("without a page", [k for k in due if k not in e.pages]),
                     ("with spaces at an end", [k for k, t in e.texts.items()
                                                if any(p != p.strip() or not p for p in word_tags.plain(t).split("\n"))])):
        if ks:
            errors.append(f"{len(ks)} ayahs {what}, first {ks[0][0]}:{ks[0][1]}")
    return errors


def write_edition(folder: Path, texts: dict[Key, str]) -> int:
    """Writes the edition's files; how many of them changed or are new."""
    text14 = common.load_script("14_text.py")
    by: dict[int, list] = defaultdict(list)
    for (s, a), t in sorted(texts.items()):
        by[s].append(text14.Ayah(s, a, t))
    folder.mkdir(parents=True, exist_ok=True)
    changed = 0
    for s, ayahs in by.items():
        path, new = folder / f"{s:03d}.md", text14.write_surah(ayahs).encode("utf-8")
        if not path.exists() or path.read_bytes() != new:
            path.write_bytes(new)
            changed += 1
    return changed


def in_the_way(root: Path, eid: str) -> list[str]:
    """What the user did in an edition's files, which writing them again would lose."""
    out = []
    for name in ("corrections.csv", "verified.csv"):
        rows = t06.read_csv(root / name) if (root / name).exists() else []
        n = sum(r["edition_id"] == eid for r in rows)
        if n:
            out.append(f"{name} has {n} of its passages")
    tagged = [p.name for p in sorted((root / "quran" / eid).glob("*.md"))
              if (t := p.read_text(encoding="utf-8")) != word_tags.without_matching(t)]
    if tagged:
        out.append(f"words are matched in {len(tagged)} files, first {tagged[0]}")
    return out


def write_new(root: Path, texts: dict[str, dict[Key, str]]) -> list[str]:
    """Writes data/text/quran/<edition>/ and its row of books.csv, for editions that have neither."""
    text14 = common.load_script("14_text.py")
    books, errors = text14.read_csv(root / "books.csv", text14.BOOKS_FIELDS)
    if errors:
        raise ValueError("; ".join(errors))
    new = [i for i in texts if i not in {r["edition_id"] for r in books} and not (root / "quran" / i).exists()]
    for eid in new:
        write_edition(root / "quran" / eid, texts[eid])
    if new:
        books += [{"edition_id": i, "format": "plain", "notes_of": ""} for i in new]
        text14.write_csv(root / "books.csv", text14.BOOKS_FIELDS, sorted(books, key=lambda r: r["edition_id"]))
    return new


def run(db: Path, reports: Path, root: Path, table: Path = common.OVERRIDES_DIR / "translations.csv",
        init: bool = False, replace: str | None = None, ends: bool = False) -> int:
    print(f"{SCRIPT} v{VERSION}")
    missing = [p for p in (db, *[f[0] for f in FILES.values()], t06.QUL) if not p.exists()]
    if missing:
        print("Missing input: " + ", ".join(map(str, missing)))
        return 1
    errors = [f"{f[0].name}: not the file this script was written for" for f in FILES.values()
              if common.sha256_of(f[0]) != f[1]]
    rows = common.load_script("08_translations_import.py").load_licenses(table)
    mine = {i for i, r in rows.items() if r["source"] == "print"}
    if mine != set(FILES):
        errors.append(f"{table.name}: the rows with source print are {sorted(mine)}, not {sorted(FILES)}")
    if replace:
        errors += [f"{replace}: {x}" for x in in_the_way(root, replace)]
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    due = [tuple(k) for k in con.execute("SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no, ayah_no")]
    others = {i for i, in con.execute("SELECT edition_id FROM edition WHERE source <> ?", (SOURCE,))}
    con.close()
    copies = {i: r["duplicate_of"] for i, r in rows.items() if r["duplicate_of"] in FILES}
    errors += [f"{i}: marked as a copy, but it is not in the database (run 08 and 13 first)"
               for i in copies if i not in others]
    if errors:
        return fail(errors)

    listed = t06.read_csv(TABLES / "translation_words.csv")
    words = Vocabulary([t for _, t in t06.read_qul(t06.QUL)], listed)
    editions = {ENGLISH: read_english(FILES[ENGLISH][0]), URDU: read_urdu(FILES[URDU][0], due, words)}
    groups = {i: translation_groups.from_starts(e.starts, due) for i, e in editions.items()}
    for i, e in editions.items():
        e.counts["groups of verses that flow together"] = len(groups[i])
    errors = [f"{i}: {x}" for i, e in editions.items() for x in check(e, due)]
    if errors:
        return fail(errors)
    if ends:
        for i, e in editions.items():
            print(f"  {root.name}/{translation_pages.FOLDER}/{i}.csv: {translation_pages.add_ends(root, i, e.pages, True)}")
        return 0

    edition_rows, name_rows = [], []
    for eid in editions:
        r, (_, _, url, downloaded, print_) = rows[eid], FILES[eid]
        edition_rows.append((eid, "translation", *LANGUAGES[eid], SOURCE, int(r["year"]), r["license"],
                             r["license_status"], r["note"], url, downloaded,
                             f"Translation by {r['author']}. {print_} Read from the publisher's PDF", None, None))
        name_rows.append((eid, "en", r["name"], r["author"]))
    con = common.connect(db)
    try:
        quran_schema.ensure(con, ["edition", "edition_name", "quran_translation_text", "quran_commentary"])
        con.execute("BEGIN")
        with con:
            quran_schema.delete_editions(con, SOURCE)
            con.executemany(quran_schema.INSERT_EDITION, edition_rows)
            con.executemany("UPDATE edition SET duplicate_of = ? WHERE edition_id = ?",
                            [(d, i) for i, d in copies.items()])
            con.executemany("INSERT INTO edition_name VALUES (?,?,?,?)", name_rows)
            con.executemany("INSERT INTO quran_translation_text VALUES (?,?,?,?)",
                            [(i, *k, e.texts[k]) for i, e in editions.items() for k in due])
            common.record_provenance(con, [PROVENANCE],
                                     [*[f[0] for f in FILES.values()], t06.QUL, table,
                                      *[TABLES / n for n in ("letters.csv", "placed.csv", *OWN_TABLES)]],
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
        back = {i: {(s, a): t for s, a, t in con.execute(
            "SELECT surah_no, ayah_no, text FROM quran_translation_text WHERE edition_id = ?", (i,))} for i in editions}
    finally:
        con.close()
    if back != {i: e.texts for i, e in editions.items()}:
        return fail(["read back from the database, the texts differ"])
    new = write_new(root, {i: e.texts for i, e in editions.items()}) if init else []
    if init:
        for i, e in editions.items():
            print(f"  written to {root.name}/{translation_pages.FOLDER}/{i}.csv: {translation_pages.write_new(root, i, e.pages)}")
            print(f"  written to {root.name}/{translation_groups.FOLDER}/{i}.csv: {translation_groups.write_new(root, i, groups[i])}")
    if replace:
        print(f"  {replace}: {write_edition(root / 'quran' / replace, editions[replace].texts)} files written again")

    write_report(reports, editions, listed, copies)
    for i, e in editions.items():
        print(f"  {i}: {len(e.texts):,} ayahs, {sum(map(len, e.texts.values())):,} characters, "
              f"{len(e.close):,} close calls")
    for i in new:
        print(f"  {i}: written to {root.name}/quran/, with its row of books.csv")
    print(f"Report: {reports / '15_print_translations.md'}")
    return 0


def fail(errors: list[str]) -> int:
    for x in errors[:50]:
        print(f"  FAIL {x}")
    print("Nothing written.")
    return 1


def write_report(reports: Path, editions: dict[str, Edition], listed: list[dict], copies: dict[str, str]) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    lines = ["# 15 Translations from a print's PDF", "", f"Script `{SCRIPT}` v{VERSION}. All checks passed.", ""]
    for i, e in editions.items():
        lines += [f"## {i}", "", f"- print: {FILES[i][4]}", f"- PDF: `{FILES[i][0].name}`, SHA-256 `{FILES[i][1]}`",
                  f"- copies of it: {', '.join(c for c, d in copies.items() if d == i) or 'none'}",
                  f"- ayahs: {len(e.texts):,}", f"- characters: {sum(map(len, e.texts.values())):,}",
                  *[f"- {k}: {n:,}" for k, n in sorted(e.counts.items()) if n], ""]
    kinds = Counter((r["kind"], r["from"]) for r in listed)
    lines += ["## translation_words.csv", "", *[f"- {k}, from {f}: {n:,}" for (k, f), n in sorted(kinds.items())],
              f"- spaces that were close calls: {len(editions[URDU].close):,} (15_urdu_spaces.csv)", ""]
    (reports / "15_print_translations.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    (reports / "15_urdu_spaces.csv").write_text(csv_text(["ayah", "page", "before", "after", "space", "by"],
                                                         editions[URDU].close), encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--init", action="store_true",
                    help="also write the texts to data/text/ for an edition that is new there")
    ap.add_argument("--replace", choices=sorted(FILES), metavar="EDITION",
                    help="write this edition's files in data/text/ again (only after the user's yes)")
    ap.add_argument("--ends", action="store_true",
                    help="only add the pages on which the ayahs end to the files that are there; the database is left alone")
    args = ap.parse_args()
    return run(common.CONTENT_DB, common.REPORTS_DIR, TEXT_DIR, init=args.init, replace=args.replace, ends=args.ends)


if __name__ == "__main__":
    sys.exit(main())
