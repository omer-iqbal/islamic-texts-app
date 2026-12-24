"""urdu_print - An Urdu book set in InPage's Nastaliq, from its PDF: which glyphs are on a line, and its words.

Such a PDF holds no text. Its characters are shapes: a glyph is a whole joined piece of a word (a ligature)
in one of about a hundred fonts, and the character the PDF names it by says nothing about its letters. A table
made for the book gives the letters of every glyph (letters.csv). This module does the rest:

    page_rows     the glyphs of a page as rows: the Arabic, the translation, the comment, titles
    in_order      a row's glyphs in reading order
    units         a comment row as units of text, one for each glyph and for each thing put on it by a table
    fixed_gaps    where a space must stand between two units, where none can, and where that is open
    align         the letters of two copies of one text, matched
    Words         a model of the words of a copy with spaces, to settle what is open

Spaces: the print has a gap between words, but none is stored, and a gap is no wider than the one inside a
word after a letter that does not join to the next. So: after a joining letter a new glyph is a new word;
around signs the rule is the same everywhere; after a letter that does not join, another copy or the word
model decides.

The numbers (sizes, distances in points) are those of the Urdu Tazkirul Quran (t06).
"""

from __future__ import annotations

import bisect
import difflib
import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field

URDU = ("DEHLN", "DEHLK", "DEHLV")     # Nastaliq: ligatures (N, and K for wide ones) and single pieces (V)
PIECE = "DEHLV"                        # a rare word is put together from pieces: strokes and dots
QURAN = ("qura", "kqur", "Kqur")       # the fonts of the Quran's Arabic, a glyph for each word
NUMBER = "Numb"                        # the ayah signs, and the large figure of the running head
TOP = 562                              # the running head is above this
DIGITS = "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"


@dataclass(eq=False)
class Mark:
    """A glyph of a page: n is its place in the order the page is drawn."""
    n: int
    font: str
    char: str               # the character the PDF gives for the shape: a name for it, not its letters
    face: int               # the font's object in the PDF
    x: float
    y: float
    size: float
    width: float

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def middle(self) -> float:
        return self.x + self.width / 2


@dataclass
class Row:
    y: float
    kind: str               # comment, translation, title, arabic, number, stray; '?' and '?t' until it is settled
    start: int              # how far its right end is from the right margin
    marks: list[Mark]


@dataclass(eq=False)
class Unit:
    text: str
    row: tuple[int, float]          # the page and the row's height
    left: float = 0.0
    right: float = 0.0
    own: bool = True                # False: put there by a table with its own spaces (an Arabic quotation, a number)
    marks: list[int] = field(default_factory=list)


# ---------------------------------------------------------------- the rows of a page (tested)

def common_size(marks: list[Mark]) -> float:
    return Counter(round(m.size, 1) for m in marks).most_common(1)[0][0]


def rows_by_height(marks: list[Mark], within: float) -> list[list]:
    """[height, marks] from the top: a mark belongs to the row whose first mark is at most `within` above it."""
    out: list[list] = []
    for m in sorted(marks, key=lambda m: -m.y):
        if out and abs(out[-1][0] - m.y) <= within:
            out[-1][1].append(m)
        else:
            out.append([m.y, [m]])
    return out


def page_rows(marks: list[Mark]) -> tuple[list[Row], float]:
    """The rows of a page, and its right margin. The translation is a narrow column at the left, set larger, with the Arabic at its
    right; a comment takes the whole width."""
    marks = [m for m in marks if m.y <= TOP and not (m.font.startswith(NUMBER) and m.size >= 20)]
    if not marks:
        return [], 0.0
    base = [[y, l, 0, ""] for y, l in rows_by_height([m for m in marks if m.font.startswith(URDU[:2])], 4.0)]
    strays: list[Mark] = []

    def nearest(y: float, within: float):
        near = [b for b in base if abs(b[0] - y) <= within]
        return min(near, key=lambda b: abs(b[0] - y)) if near else None

    for m in marks:
        if m.font.startswith(PIECE):
            b = nearest(m.y, 8)
            (b[1] if b else strays).append(m)
    quran = [m for m in marks if m.font.startswith(QURAN)]
    margin = max([m.right for b in base for m in b[1] if len(b[1]) > 4 and m.size < 13.85]
                 + [m.right for m in quran], default=0)
    arabic = rows_by_height(quran, 6)
    for b in base:
        start, size = margin - max(m.right for m in b[1]), common_size(b[1])
        b[2] = round(start)
        large = size in (13.9, 14.0, 14.2)
        away = min((abs(a[0] - b[0]) for a in arabic), default=99)
        if start <= 32:
            b[3] = "comment"
        elif len(b[1]) <= 6 and 95 < start < 135:
            b[3] = "title"
        elif 155 <= start <= 195:
            b[3] = "translation" if large or away > 4 or (size == 13.0 and away < 14) else "?t"
        else:
            b[3] = "comment" if away <= 4 and not large else "?"
    out: list[Row] = []
    for y, l in arabic:         # a phrase of the Quran inside a comment, or a row of the Quran's text
        start = round(margin - max(m.right for m in l))
        b = min((b for b in base if abs(b[0] - y) <= 6 and b[3] == "comment"), key=lambda b: abs(b[0] - y), default=None)
        if b:
            b[1].extend(l)
            b[2] = min(b[2], start)
        else:
            out.append(Row(y, "arabic", start, l))
    for m in marks:
        if m.font.startswith(NUMBER):
            near = [b for b in base if b[3] == "comment" and abs(b[0] - m.y) <= 6]
            if near:
                min(near, key=lambda b: abs(b[0] - m.y))[1].append(m)
            else:
                out.append(Row(m.y, "number", round(margin - m.right), [m]))
        elif not m.font.startswith(QURAN + URDU):
            b = nearest(m.y, 6)
            (b[1] if b else strays).append(m)
    out += [Row(y, kind, start, sorted(l, key=lambda m: -m.right)) for y, l, start, kind in base]
    out += [Row(m.y, "stray", round(margin - m.right), [m]) for m in strays]
    out.sort(key=lambda r: -r.y)
    return settle(out), margin


def settle(rows: list[Row]) -> list[Row]:
    """Pieces far from a row's height go to the row they stand on; rows still open get their kind from the
    rows around them; the glyphs of every Urdu row are put in reading order."""
    urdu = [r for r in rows if r.kind in ("comment", "translation", "?", "?t", "title")]
    for r in [r for r in rows if r.kind == "stray"]:
        m = r.marks[0]
        near = [(abs(m.y - u.y - 6), rows.index(u)) for u in urdu
                if -5 <= m.y - u.y <= 17 and any(abs(z.x - m.x) < 45 for z in u.marks)]
        if near:
            rows[min(near)[1]].marks.append(m)
            r.kind = "placed"
    rows = [r for r in rows if r.kind != "placed"]
    kinds = [r.kind for r in rows]
    for i, r in enumerate(rows):
        if r.kind == "?":
            around = [kinds[j] for j in (i - 1, i + 1) if 0 <= j < len(rows)]
            size = common_size(r.marks)
            r.kind = ("comment" if size < 13.85 or around.count("comment") == 2
                      else "translation" if size < 13.2 and "comment" not in around else "comment")
        elif r.kind == "?t":
            r.kind = "translation"
        if r.kind in ("comment", "translation", "title"):
            r.marks = in_order(r.marks)
    return rows


def in_order(marks: list[Mark], back: float = 1.0) -> list[Mark]:
    """A row's glyphs in reading order. They are drawn in that order, from the right, but not always in one go:
    a step back to the right starts a new run, and the runs are put in order by their left ends. (Compared with
    another copy of the text, no glyph ever stood to the right of the one read before it.)"""
    out, key = [], None
    for m in sorted(marks, key=lambda m: m.n):
        key = m.middle if key is None or m.middle > key + back else min(key, m.middle)
        out.append((-key, m.n, m))
    return [m for *_, m in sorted(out, key=lambda t: t[:2])]


# ---------------------------------------------------------------- units (tested)

MARKS = "\u0610-\u061a\u064b-\u065f\u0670"
ONLY_MARKS = re.compile(f"[{MARKS}]+")
ANY_MARK = re.compile(f"[{MARKS}]")
TANWEEN, HAMZA = "\u064b", "\u0621"


def digits_forward(units: list[Unit]) -> list[Unit]:
    """A number's figures, one glyph each, stand from left to right inside a line that runs from the right."""
    out: list[Unit] = []
    i = 0
    while i < len(units):
        j = i
        while j < len(units) and units[j].own and len(units[j].text) == 1 and units[j].text in DIGITS:
            j += 1
        if j > i:
            out += sorted(units[i:j], key=lambda u: u.left)
            i = j
        else:
            out.append(units[i])
            i += 1
    return out


def join_marks(units: list[Unit]) -> list[Unit]:
    """A mark drawn on its own (a zer, a tanween, a sign of respect) goes to the letters it belongs to: those
    drawn just before it when they are at the same place; else, for a tanween, a hamza beside it (it is set over
    the letters before the hamza); else the letters under it, or the outlined word before it."""
    out = [Unit(u.text, u.row, u.left, u.right, u.own, list(u.marks)) for u in units]
    words = [u for u in out if is_word(u)]
    holder = {n: u for u in words for n in u.marks}
    for i, m in enumerate(out):
        if not (m.own and ONLY_MARKS.fullmatch(m.text)):
            continue
        middle = (m.left + m.right) / 2

        def off(u: Unit) -> float:
            return max(0.0, u.left - middle, middle - u.right)

        near = sorted((u for u in words if off(u) <= 5), key=off)
        drawn = holder.get(m.marks[0] - 1) if m.marks else None
        hamza = next((u for u in near if m.text == TANWEEN and u.text.endswith(HAMZA)), None)
        home = drawn if drawn in near else hamza or (near[0] if near else None)
        home = home or next((u for u in reversed(out[:i]) if not u.own), None)
        if home is None:
            raise ValueError(f"page {m.row}: a mark with no letter")
        home.text += m.text
        home.marks += m.marks
        m.text = ""
    return [u for u in out if u.text]


# ---------------------------------------------------------------- spaces (tested)

FORMS = str.maketrans({0x643: 0x6a9, 0x64a: 0x6cc, 0x649: 0x6cc, 0x647: 0x6c1, 0x6d5: 0x6c1, 0x629: 0x6c1, 0x6c3: 0x6c1,
                       0x6c0: 0x6c1, 0x6c2: 0x6c1, 0x6d3: 0x6d2, 0x623: 0x627, 0x625: 0x627, 0x622: 0x627, 0x671: 0x627,
                       0x624: 0x648})
LETTER = "\u0621-\u063a\u0641-\u064a\u066e\u066f\u0671-\u06d3"
WORD = re.compile(f"[{LETTER}]+")
AFTER_FINAL = re.compile("(?<=[\u06ba\u06d2])(?=.)")
JOINS = set("\u0626\u0628\u067e\u062a\u0679\u062b\u062c\u0686\u062d\u062e\u0633\u0634\u0635\u0636\u0637\u0638\u0639\u063a\u0641"
            "\u0642\u06a9\u06af\u0644\u0645\u0646\u06c1\u06be\u06cc")
FINAL = set("\u06ba\u06d2")             # letters that only end a word
TANWEENS = "\u064b\u064c\u064d"         # end a word too; only an alif that carries the tanween can follow
MADDA = "\u0622"
ONE_LETTER_WORDS = "\u0648" + MADDA        # and; come
OPENS = "\u2019(["                      # the print's opening quotation mark is U+2019, its closing one U+2018
CLOSES = "\u2018)]\u06d4\u060c\u061b\u061f:!?.,\u2026"


def lone(word: str) -> bool:
    """One letter that is no word by itself."""
    return len(word) == 1 and word not in ONE_LETTER_WORDS


def bare(s: str) -> str:
    """Letters only, one form for each: the marks away, the Arabic and Urdu forms of a letter the same."""
    return ANY_MARK.sub("", unicodedata.normalize("NFC", s)).replace("\u0640", "").translate(FORMS)


def spelled(s: str) -> str:
    """The letters as bare() has them, but an alif with a madda kept apart from one without."""
    return MADDA.join(bare(x) for x in s.replace("\u0627\u0653", MADDA).split(MADDA))


def is_word(u: Unit) -> bool:
    return u.own and bool(WORD.fullmatch(bare(u.text)))


def fixed_gaps(units: list[Unit]) -> list[bool | None]:
    """For the place after each unit but the last: a space, none, or None where the letters do not tell."""
    out: list[bool | None] = []
    for a, b in zip(units, units[1:]):
        if a.text[-1] in OPENS or b.text[0] in CLOSES:
            out.append(False)
        elif a.own and b.own and "-" in (a.text, b.text):
            out.append(False)
        elif a.own and b.own and a.text in DIGITS and b.text in DIGITS:
            out.append(a.row != b.row)
        elif is_word(a) and is_word(b) and a.row == b.row and bare(a.text)[-1] not in JOINS | FINAL:
            out.append(True if a.text[-1] in TANWEENS and bare(b.text)[0] != "\u0627" else None)
        else:
            out.append(True)
    return out


def align(a: list[str], b: list[str], n: int = 7) -> list[tuple[int, int]]:
    """(i, j) of equal letters of two lists, in order: first the strings of n letters found once in each, then
    what lies between them."""
    def once(s):
        d: dict[tuple, int] = {}
        for i in range(len(s) - n + 1):
            k = tuple(s[i:i + n])
            d[k] = -1 if k in d else i
        return d

    ga, gb = once(a), once(b)
    same = sorted((i, gb[k]) for k, i in ga.items() if i >= 0 and gb.get(k, -1) >= 0)
    tails: list[int] = []
    at: list[int] = []
    back = [-1] * len(same)
    for q, (_, j) in enumerate(same):       # the longest chain that goes forward in both
        p = bisect.bisect_left(tails, j)
        if p == len(tails):
            tails.append(j)
            at.append(q)
        else:
            tails[p], at[p] = j, q
        back[q] = at[p - 1] if p else -1
    chain, q = [], at[-1] if at else -1
    while q >= 0:
        chain.append(same[q])
        q = back[q]
    found: list[tuple[int, int]] = []
    for p in sorted({(i + k, j + k) for i, j in chain for k in range(n)}):
        if not found or (p[0] > found[-1][0] and p[1] > found[-1][1]):
            found.append(p)
    out: list[tuple[int, int]] = []
    pi = pj = 0
    for i, j in found + [(len(a), len(b))]:
        if i > pi and j > pj:
            for x, y, k in difflib.SequenceMatcher(None, a[pi:i], b[pj:j], False).get_matching_blocks():
                out += [(pi + x + z, pj + y + z) for z in range(k)]
        if i < len(a):
            out.append((i, j))
        pi, pj = i + 1, j + 1
    return out


class Words:
    """How often each word, and each pair of words, stands in a copy that has its spaces. The copy's slips of
    typing are settled first: two words run together that stand apart four times as often (twice, if they are run
    together only once), and a word cut in two that is whole four times as often."""

    def __init__(self, texts):
        runs = []
        for t in texts:
            t, end = spelled(t), None
            for m in WORD.finditer(t):
                if end is None or not t[end:m.start()].isspace():
                    runs.append([])
                runs[-1] += AFTER_FINAL.split(m[0])
                end = m.end()
        self.count(runs)
        self.count([self.settled(run) for run in runs])

    def count(self, runs: list[list[str]]) -> None:
        self.one = Counter(w for run in runs for w in run)
        self.two = Counter(pair for run in runs for pair in zip(run, run[1:]))
        self.total = sum(self.one.values())
        self.followers = Counter(a for a, _ in self.two)

    def settled(self, run: list[str]) -> list[str]:
        out: list[str] = []
        for word in run:
            cuts = [(self.two[(word[:i], word[i:])], i) for i in range(1, len(word)) if word[i - 1] not in JOINS]
            n, i = max(cuts, default=(0, 0))
            for w in (word[:i], word[i:]) if n >= (4 * self.one[word] if self.one[word] > 1 else 2) else (word,):
                out.append(w)
        while True:
            cuts = [(self.one[a + b], -i) for i, (a, b) in enumerate(zip(out, out[1:])) if self.cut_in_two(a, b)]
            if not cuts:
                return out
            i = -max(cuts)[1]
            out[i:i + 2] = [out[i] + out[i + 1]]

    def cut_in_two(self, a: str, b: str) -> bool:
        """Whether two words are one, cut in two."""
        if a[-1] in JOINS | FINAL:
            return False
        n = self.two[(a, b)]
        no_word = lone(a) or lone(b) or 2 * n >= min(self.one[a], self.one[b])
        return no_word and self.one[a + b] >= max(1, 4 * n)

    def cost(self, word: str, before: str | None) -> float:
        """How unlikely a word is after the one before it. A word not seen after it is the less surprising, the
        more different words follow it (Witten-Bell); a word never seen costs more the longer it is. Measured on
        160 texts of QUL's copy, each left out of its own count: 2.0% of the places come out otherwise."""
        seen = 0 if lone(word) else self.one[word]
        alone = seen / self.total if seen else 1e-4 * 0.05 ** len(word)
        n = self.one[before] if before else 0
        pair = self.two[(before, word)] / n if n and not lone(word) else 0.0
        new = max(1, self.followers[before]) if before else 1
        return -math.log(n / (n + new) * pair + new / (n + new) * alone + 1e-300)

    def split(self, parts: list[str], known: list[bool | None]) -> tuple[float, set[int]]:
        """The cheapest way to cut a stretch of units into words: its cost, and the units a word ends with.
        known[i]: what is settled for the place after unit i."""
        best: list[dict] = [{} for _ in range(len(parts) + 1)]
        best[0][None] = (0.0, 0, None)
        for end in range(1, len(parts) + 1):
            word = ""
            for at in range(end - 1, max(-1, end - 15), -1):
                word = parts[at] + word
                if at < end - 1 and known[at] is True:
                    break
                if at and known[at - 1] is False:
                    continue
                for before, (c, *_) in best[at].items():
                    c += self.cost(word, before)
                    if word not in best[end] or c < best[end][word][0]:
                        best[end][word] = (c, at, before)
        if not best[-1]:
            return math.inf, set()
        word = min(best[-1], key=lambda w: best[-1][w][0])
        cost, end, cuts = best[-1][word][0], len(parts), set()
        while end:
            _, at, before = best[end][word]
            cuts.add(end - 1)
            end, word = at, before
        return cost, cuts - {len(parts) - 1}


def settle_gaps(units: list[Unit], gaps: list[bool | None], words: Words) -> dict[int, tuple[bool, float]]:
    """The open places settled by the word model: place -> (space or not, how much better than the other)."""
    out: dict[int, tuple[bool, float]] = {}
    i = 0
    while i < len(units):
        j = i
        while j + 1 < len(units) and is_word(units[j]) and is_word(units[j + 1]) and units[j].row == units[j + 1].row:
            j += 1
        known, parts = gaps[i:j], [spelled(u.text) for u in units[i:j + 1]]
        if None in known:
            cost, cuts = words.split(parts, known + [None])
            for k, g in enumerate(known):
                if g is None:
                    other, _ = words.split(parts, known[:k] + [k not in cuts] + known[k + 1:] + [None])
                    out[i + k] = (k in cuts, round(other - cost, 2))
        i = j + 1
    return out
