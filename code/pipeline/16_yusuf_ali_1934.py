"""16 - Yusuf Ali's translation of 1934, with his notes, as two editions (code/docs/translation-editions.md).

"The Holy Qur-an: Text, Translation and Commentary", Shaikh Muhammad Ashraf, Lahore. The user, 2026-12-26:

    en.yusuf-ali-ashraf-1934        the typing of the 1934 print, kept as it is: no print of 1934 is at hand to correct it
    en.yusuf-ali-commentary-1938    starts as the same text, and is corrected in data/text/ to the print of 1938: the one
                                    the app shows. It takes the place of the corpus's copy of this name, whose words were
                                    revised later (Messenger for Apostle) and whose quote marks are damaged

Two copies make the text, each used as it is:

    the verses      sacred-texts.com, typed from a reproduction of the 1934 print: its words and its lines, but no notes
    the notes       al-quran.info, typed: the notes, and where in a verse each stands. They are not the notes of 1934 but
                    a later revision of them, in the print's numbers and spellings: no typed copy of the first notes is
                    known. Its verses have no lines and a few later words, so only the places of its note marks are used

The verses of surah 26 from 49 to 73 are numbered otherwise in the print; they stand under the ayahs that they
translate (DIVIDED). No other surah differs.

What is stored
    verses          the words of the first copy. A line of the print is a line (newline). <i> is the copy's italics
    note marks      [^45], put after the same word as in the second copy. Its numbers start again in each verse: the
                    print's own numbers come from the user's corpus file of the same notes (script 13), in their order
    notes           the words of the second copy; <em> is written *...*, <br/> is a new paragraph, links are their text.
                    A note that it lacks comes from the corpus file, and the report lists it

Left out, and counted: page numbers (kept in 16_pages.csv), the headings of surahs and sections, the basmala above
a surah (1:1's own text). The second copy's introductions to surahs and its running commentary are not used yet.

Reads
    data/raw/sacred-texts/yusuf-ali-1934/yaqNNN.htm         the Internet Archive's copies of February 2010
    data/raw/al-quran.info/yusuf-ali/NNN.json               the site's own answer for each surah, 2026-12-26
    data/raw/corpus/Verses/yusuf-ali-commentary-1938        the notes' numbers

    data/overrides/yusuf_ali_1938_references.csv            the references to surahs that the print of 1938 has in Roman
                                                            numerals (roman_refs.py): written so in the 1938 edition's
                                                            notes, the 1934 edition's stay as typed

The verses of the 1938 edition get the curly quote marks of its print, one for one (print_quotes.py); those of 1934 keep
the typed copy's straight ones.

Writes, only its own two editions
    edition, edition_name, quran_translation_text, quran_commentary, edition.duplicate_of of its copies
    data/text/quran/<edition>/ and its row of books.csv, when it is new there (--init). Files that are there are not
    touched: 14_text.py compares them with this import

Slips of the typist are not corrected here: the user's corrections are in data/text/ (corrections.csv).

The proof (nothing is written if it fails): every ayah is there, in order, not empty; without the marks and line ends
a verse is its source's text; without the marks of italics a note is its source's text; every note has one mark.

Usage (from the project root, after 08, 13 and 15, before 14)
    python code/pipeline/16_yusuf_ali_1934.py [--try | --init | --ends]     --try: only the reports, no database

Reports
    output/reports/16_yusuf_ali_1934.md     counts and addresses
    output/reports/16_marks.csv             the note marks whose place was not certain
    output/reports/16_pages.csv             the print's pages on which each ayah stands
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import quran_schema  # noqa: E402
import print_quotes  # noqa: E402
import roman_refs  # noqa: E402
import translation_pages  # noqa: E402

SCRIPT = "16_yusuf_ali_1934.py"
VERSION = "1.4"
SOURCE = "yusuf-ali-1934"  # edition.source of the editions this script owns
TYPED = "en.yusuf-ali-ashraf-1934"  # as typed
EDITION = "en.yusuf-ali-commentary-1938"  # corrected to the print of 1938, and shown
EDITIONS = [TYPED, EDITION]
VERSES = Path("sacred-texts") / "yusuf-ali-1934"
NOTES = Path("al-quran.info") / "yusuf-ali"
NUMBERS = Path("corpus") / "Verses" / "yusuf-ali-commentary-1938"
URL = "https://archive.sacred-texts.com/isl/yaq/index.htm"
DOWNLOADED = "2026-12-26"
TEXT_DIR = common.PROJECT_ROOT / "data" / "text"

Key = tuple[int, int]
MARK = re.compile(r"\[\^(\d+(?:-?[A-Za-z])?)\]")
PAGE = re.compile(r'<a name="page_(\d+)">.*?</a>', re.S | re.I)
# numbers that the web page adds to the print's text
OTHER_NUMBERS = {"verse numbers of another edition, left out (surah 5)": re.compile(r'<span class="margnote">.*?</span>', re.S),
                 "page numbers without their link": re.compile(r'<font size="1" color="green">p\. \w+</font>', re.I)}
# Where the print numbers its verses otherwise than the Arabic (seen in the scan of 1938 too). Surah 26: the print's 49
# and 50 are ayah 49, its 51 to 72 are ayahs 50 to 71, and its 73 is ayahs 72 and 73, the second from this line on
DIVIDED = {26: (49, 73, "Or do you good")}
WORD = re.compile(r"[^\W_]+(?:['\u2019\u2018][^\W_]+)*")
TAG = re.compile(r"</?\w+[^>]*>")


# ---------------------------------------------------------------- the verses

@dataclass
class Verses:
    texts: dict[int, str] = field(default_factory=dict)
    pages: dict[int, translation_pages.Span] = field(default_factory=dict)      # ayah: its pages
    counts: Counter = field(default_factory=Counter)
    errors: list[str] = field(default_factory=list)


def lines_of(paragraph: str, counts: Counter) -> list[str]:
    """A paragraph's lines: its words and italics, without other tags."""
    t = re.sub(r"\s+", " ", paragraph)
    t = re.sub(r"\s*<br ?/?>\s*", "\n", t, flags=re.I)

    def tag(m: re.Match) -> str:
        name = re.match(r"</?(\w+)", m[0])[1].lower()
        if name == "i":
            return "</i>" if m[0].startswith("</") else "<i>"
        counts[f"<{name}> tags left out"] += not m[0].startswith("</")
        return ""
    t = html.unescape(TAG.sub(tag, t)).replace("\xa0", " ")
    out = [re.sub(r" +", " ", line).strip() for line in t.split("\n")]
    return [line for line in out if line]


def read_verses(page: str) -> Verses:
    """One surah of the first copy."""
    v = Verses()
    start = page.lower().index("<h3")
    body, current, texts = page[start:], 0, {}
    at = next((int(p[1]) for p in reversed(list(PAGE.finditer(page[:start])))), None)
    for m in re.finditer(r"<h5\b.*?</h5>|<h3\b.*?</h3>|<p\b[^>]*>(.*?)(?=</p>|<p\b)", body, re.S | re.I):
        if m[1] is None:
            v.counts["headings left out"] += 1
            continue
        if "filenav" in m[1] or re.search(r"<center", m[1], re.I):
            break
        for p in PAGE.finditer(m[1]):
            at = int(p[1])
            v.counts["page numbers"] += 1
        text = PAGE.sub("", m[1])
        for what, pattern in OTHER_NUMBERS.items():
            text, n = pattern.subn("", text)
            v.counts[what] += n
        lines = lines_of(text, v.counts)
        if not lines:
            continue
        n = re.match(r"(\d+)\s*[.,:]?\s*(?=\S)", lines[0])
        if n and int(n[1]) == current + 1:
            current += 1
            lines[0] = lines[0][n.end():]
            texts[current] = lines
            if at is not None:
                v.pages[current] = translation_pages.Span(at, at)
        elif n:
            v.errors.append(f"a verse numbered {n[1]} after {current}")
        elif current == 0:
            v.counts["lines above the first verse (the basmala)"] += len(lines)
        else:
            v.counts["verses carried over a page or a gap"] += 1
            v.counts["carried on with a small letter"] += lines[0][0].islower()
            texts[current] += lines
            if current in v.pages:
                v.pages[current] = v.pages[current]._replace(last=at)
    v.texts = {a: "\n".join(x) for a, x in texts.items()}
    v.counts["lines"] = sum(len(x) for x in texts.values())
    return v


def by_ayah(v: Verses, joined: int, parted: int, line: str) -> None:
    """Puts the print's verses under the numbers of the ayahs: [joined] and the next are one ayah, [parted] is two."""
    texts, pages = dict(v.texts), dict(v.pages)
    lines = texts[parted].split("\n")
    cut = [i for i, x in enumerate(lines) if x.startswith(line)]
    if len(cut) != 1 or not cut[0]:
        v.errors.append(f"verse {parted} has no single line that starts the next ayah")
        return
    v.texts[joined] = texts[joined] + "\n" + texts[joined + 1]
    v.pages[joined] = pages[joined]._replace(last=pages[joined + 1].last)
    for a in range(joined + 1, parted - 1):
        v.texts[a], v.pages[a] = texts[a + 1], pages[a + 1]
    if pages[parted].first != pages[parted].last:
        v.errors.append(f"verse {parted}, which is two ayahs, goes on to another page")
    v.texts[parted - 1], v.pages[parted - 1] = "\n".join(lines[:cut[0]]), pages[parted]
    v.texts[parted] = "\n".join(lines[cut[0]:])
    v.counts["verses put under the number of their ayah"] += parted - joined


# ---------------------------------------------------------------- the notes

def note_text(source: str, counts: Counter) -> str:
    """A note's HTML in the form the app reads: *italics*, paragraphs on lines of their own."""
    t = re.sub(r"\s+", " ", source)
    t = re.sub(r"\s*(?:<br ?/?>|</?blockquote>)\s*", "\n", t)
    depth = 0

    def star(m: re.Match) -> str:                   # one stretch of italics inside another is one stretch
        nonlocal depth
        depth += -1 if m[1] else 1
        counts["<em> written *...*"] += not m[1] and depth == 1
        return "*" if depth == (0 if m[1] else 1) else ""
    t = re.sub(r"<(/?)em>", star, t)
    for name in ("a", "u"):
        counts[f"<{name}> tags left out of notes"] += len(re.findall(rf"<{name}\b", t))
        t = re.sub(rf"</?{name}\b[^>]*>", "", t)
    t = html.unescape(t).replace("\xa0", " ")
    return "\n".join(p for p in (re.sub(r" +", " ", x).strip() for x in t.split("\n")) if p)


def read_notes(answer: str, ayahs: int, counts: Counter) -> dict[int, tuple[str, list[str]]]:
    """One surah of the second copy: ayah: (its text with the mark \\x01 at each note, the notes)."""
    rows = json.loads(json.loads(answer)["d"])["transContent"][0]
    shift = len(rows) - ayahs                       # the basmala has a row of its own above most surahs
    if shift not in (0, 1):
        raise ValueError(f"{len(rows)} rows for {ayahs} ayahs")
    out = {}
    for a, row in enumerate(rows[shift:], 1):
        verse, _, notes = row.partition('<div class="trans-commentary">')
        verse, n = re.subn(r'<div class="suraIntro">.*?</div>', "", verse, flags=re.S)
        counts["introductions not used"] += n
        verse = re.sub(r"<sup>.*?</sup>", "\x01", verse)
        verse = html.unescape(re.sub(r"\s+", " ", TAG.sub("", verse))).strip()
        out[a] = verse, [note_text(x, counts) for x in re.findall(r"<li>(.*?)</li>", notes, re.S)]
        if notes.count("<li") != len(out[a][1]):
            raise ValueError(f"ayah {a}: a note that is not read")
    return out


# ---------------------------------------------------------------- putting them together

def plain(text: str) -> str:
    """Letters and digits only, small, without accents."""
    t = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in t if c.isalnum())


def words(text: str) -> list[tuple[str, int]]:
    """The words of a text, plain, each with the place where it ends."""
    return [(plain(m[0]), m.end()) for m in WORD.finditer(TAG.sub(lambda m: " " * len(m[0]), text))]


SIGNS = {**dict.fromkeys(".,;:!?", "stop"), **dict.fromkeys("'\"\u2018\u2019\u201c\u201d", "quote"),
         **dict.fromkeys(")]", "close"), **dict.fromkeys("-\u2013\u2014", "dash")}


def after_signs(verse: str, end: int, signs: str) -> int:
    """The place behind the signs that follow [end] in [verse], as many of each kind as [signs] has."""
    left = Counter(SIGNS[c] for c in signs if c in SIGNS)
    while end < len(verse):
        if verse.startswith("</i>", end):
            end += 4
        elif left[SIGNS.get(verse[end], "")] > 0:
            left[SIGNS[verse[end]]] -= 1
            end += 1
        else:
            break
    return end


def place(verse: str, other: str, marks: list[int]) -> list[tuple[int, bool]]:
    """Where in [verse] the marks of [other] (offsets into it) belong, and whether that is certain.

    A mark stands after a word; after the signs that follow the word if it does so in [other]. Where the two copies
    differ (wrong-doers, wrongdoers) the letters decide.
    """
    mine, theirs = words(verse), words(other)
    to: dict[int, tuple[int, bool]] = {}
    for op, a1, a2, b1, b2 in SequenceMatcher(None, [w for w, _ in theirs], [w for w, _ in mine],
                                              autojunk=False).get_opcodes():
        x, y = "".join(w for w, _ in theirs[a1:a2]), "".join(w for w, _ in mine[b1:b2])
        same = SequenceMatcher(None, x, y, autojunk=False).get_matching_blocks() if op == "replace" else []
        for i in range(a1, a2):
            if op == "equal":
                to[i] = b1 + i - a1, True
            elif op == "replace":
                n = len("".join(w for w, _ in theirs[a1:i + 1]))        # the word ends behind its n-th letter
                k = max((s.b + min(n - s.a, s.size) for s in same if s.a < n), default=0)
                j, seen = b1, 0
                while j < b2 - 1 and seen + len(mine[j][0]) < k:
                    seen += len(mine[j][0])
                    j += 1
                to[i] = j, x == y or a2 - a1 == b2 - b1
            else:
                to[i] = b1 - 1, False
    out = []
    for mark in marks:
        before = [i for i, (_, end) in enumerate(theirs) if end <= mark]
        if not before:
            out.append((0, True))
            continue
        i = before[-1]
        j, sure = to[i]
        if j >= 0 and re.match(r"[-\u2010]\n?\w", verse[mine[j][1]:]) and not re.match("-", other[theirs[i][1]:]) and j + 1 < len(mine):
            j += 1                                                      # not between the parts of one word
        out.append((after_signs(verse, mine[j][1] if j >= 0 else 0, other[theirs[i][1]:mark]), sure))
    return out


def alike(a: str, b: str) -> float:
    """How much of two notes is the same, by words (0 to 1)."""
    x, y = [w for w, _ in words(a)], [w for w, _ in words(b)]
    return SequenceMatcher(None, x, y, autojunk=False).ratio()


def pair(site: list[str], old: list[str]) -> list[int | None]:
    """For each old note the site's note that it is, or None: in order, the likeliest pairs."""
    n, m = len(site), len(old)
    like = [[alike(site[i], old[j]) for j in range(m)] for i in range(n)]
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best[i][j] = max(best[i - 1][j], best[i][j - 1], best[i - 1][j - 1] + like[i - 1][j - 1])
    out: list[int | None] = [None] * m
    i, j = n, m
    while i and j:
        if like[i - 1][j - 1] >= 0.2 and best[i][j] == best[i - 1][j - 1] + like[i - 1][j - 1]:
            i, j = i - 1, j - 1
            out[j] = i
        elif best[i][j] == best[i][j - 1]:
            j -= 1
        else:
            i -= 1
    j = 0
    while j < m:                                    # as many left over on both sides: the same notes, written anew
        if out[j] is not None:
            j += 1
            continue
        end = next((k for k in range(j, m) if out[k] is not None), m)
        lo = out[j - 1] + 1 if j else 0
        hi = out[end] if end < m else n
        if hi - lo == end - j:
            out[j:end] = range(lo, hi)
        j = end
    return out


@dataclass
class Made:
    texts: dict[Key, str] = field(default_factory=dict)
    notes: list[tuple[Key, str, str]] = field(default_factory=list)
    from_old: list[tuple[Key, str]] = field(default_factory=list)       # notes that only the corpus file has
    without_number: list[Key] = field(default_factory=list)             # notes that only the site has
    unlike: list[tuple[Key, str, float]] = field(default_factory=list)  # notes whose words differ much
    unsure: list[dict] = field(default_factory=list)
    repeated: list[tuple[Key, str]] = field(default_factory=list)       # the next verse's notes, given here too


def join(key: Key, verse: str, site: tuple[str, list[str]], old_text: str, old_notes: dict[str, str], m: Made,
         following: frozenset[str] = frozenset()) -> None:
    """One ayah with its marks and notes, added to [m].

    [following]: the numbers of the next ayah's notes. Both typed copies of the notes repeat 2:283 inside 2:282; a
    mark in words that the verse does not have, with a number of the next ayah, is such a repeat.
    """
    marked, notes = site
    offsets, plain = [], ""
    for part in marked.split("\x01"):
        plain += part
        offsets.append(len(plain))
    offsets.pop()
    old_marks = [(x[1], x.start()) for x in MARK.finditer(old_text)]
    seen, numbers, starts = set(), [], []
    taken = 0
    for no, at in old_marks:
        start = at - taken
        taken += len(no) + 3
        if no in old_notes and no not in seen:
            seen.add(no)
            numbers.append(no)
            starts.append(start)
    old_plain = MARK.sub("", old_text)
    pairs = pair(notes, [old_notes[n] for n in numbers])
    spots = place(verse, plain, offsets)
    put: list[tuple[int, int, str, str, bool]] = []                     # place, order, number, note, certain
    for order, (no, i) in enumerate(zip(numbers, pairs)):
        if i is None:
            (at, sure), = place(verse, old_plain, [starts[order]])
            put.append((at, order, no, old_notes[no], sure))
            m.from_old.append((key, no))
        else:
            put.append((spots[i][0], order, no, notes[i], spots[i][1]))
            if (like := alike(notes[i], old_notes[no])) < 0.6:
                m.unlike.append((key, no, like))
    m.without_number += [key for i in range(len(notes)) if i not in pairs]
    m.repeated += [(key, x[2]) for x in put if not x[4] and x[2] in following]
    put = sorted((x for x in put if x[4] or x[2] not in following), key=lambda x: (x[0], x[1]))
    text, last = "", 0
    for at, _, no, _, sure in put:
        text += verse[last:at] + f"[^{no}]"
        last = at
        if not sure:
            m.unsure.append({"ayah": f"{key[0]}:{key[1]}", "note": no, "before": re.sub(r"\s+", " ", verse[max(0, at - 40):at]),
                             "after": re.sub(r"\s+", " ", verse[at:at + 30])})
    m.texts[key] = text + verse[last:]
    m.notes += [(key, no, note) for _, _, no, note, _ in put]


def check(m: Made, verses: dict[Key, str], due: list[Key]) -> list[str]:
    """What breaks the rules in the module's docstring."""
    errors = []
    for what, ks in (("missing or empty", [k for k in due if not m.texts.get(k, "").strip()]),
                     ("not in the ayah table", sorted(set(m.texts) - set(due))),
                     ("not the source's words", [k for k, t in m.texts.items() if MARK.sub("", t) != verses[k]]),
                     ("with markup left", [k for k, t in m.texts.items() if TAG.search(re.sub(r"</?i>", "", t))])):
        if ks:
            errors.append(f"{len(ks)} ayahs {what}, first {ks[0][0]}:{ks[0][1]}")
    marks = Counter((k, n) for k, t in m.texts.items() for n in MARK.findall(t))
    notes = Counter((k, n) for k, n, _ in m.notes)
    if marks != notes or any(n > 1 for n in notes.values()):
        errors.append("the marks and the notes are not the same, each once")
    bad = [k for k, _, t in m.notes if not t or TAG.search(t) or re.search(r"&#?\w+;", t)]
    if bad:
        errors.append(f"{len(bad)} notes empty or with markup left, first {bad[0][0]}:{bad[0][1]}")
    if m.without_number:
        errors.append(f"{len(m.without_number)} notes without a number of the print, first {m.without_number[0]}")
    return errors


def build(raw: Path, ayahs: dict[int, int], surahs: list[int] | None = None) -> tuple[Made, translation_pages.Pages, Counter, list[str]]:
    corpus = common.load_script("13_corpus_editions.py").parse((raw / NUMBERS).read_text(encoding="utf-8"))
    old_notes: dict[Key, dict[str, str]] = {}
    for k, no, t in corpus.notes:
        old_notes.setdefault(k, {})[no] = t
    m, pages, counts, errors, sources = Made(), {}, Counter(), [], {}
    for s in surahs or sorted(ayahs):
        v = read_verses((raw / VERSES / f"yaq{s:03d}.htm").read_text(encoding="utf-8"))
        if s in DIVIDED:
            by_ayah(v, *DIVIDED[s])
        counts += v.counts
        errors += [f"surah {s}: {x}" for x in v.errors]
        if len(v.texts) != ayahs[s]:
            errors.append(f"surah {s}: {len(v.texts)} verses, not {ayahs[s]}")
        site = read_notes((raw / NOTES / f"{s:03d}.json").read_text(encoding="utf-8"), ayahs[s], counts)
        for a, text in v.texts.items():
            sources[s, a] = text
            if a in site:
                join((s, a), text, site[a], corpus.texts.get((s, a), ""), old_notes.get((s, a), {}), m,
                     frozenset(old_notes.get((s, a + 1), {})))
        pages.update({(s, a): p for a, p in v.pages.items()})
    due = [(s, a) for s in surahs or sorted(ayahs) for a in range(1, ayahs[s] + 1)]
    return m, pages, counts, errors + check(m, sources, due)


def run(raw: Path, db: Path, reports: Path, root: Path, table: Path = common.OVERRIDES_DIR / "translations.csv",
        init: bool = False, trial: bool = False, ends: bool = False, surahs: list[int] | None = None, references: Path = roman_refs.TABLE) -> int:
    print(f"{SCRIPT} v{VERSION}")
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    ayahs = dict(con.execute("SELECT surah_no, count(*) FROM ayah GROUP BY surah_no"))
    span = {(s, a): (lo, hi) for s, a, lo, hi in con.execute(
        "SELECT surah_no, ayah_no, min(word_id), max(word_id) FROM word GROUP BY surah_no, ayah_no")}
    others = dict(con.execute("SELECT edition_id, source FROM edition WHERE source <> ?", (SOURCE,)))
    con.close()
    files = [raw / NUMBERS, *[raw / f for s in surahs or sorted(ayahs) for f in (VERSES / f"yaq{s:03d}.htm", NOTES / f"{s:03d}.json")]]
    if missing := [p.name for p in files if not p.exists()]:
        print(f"Missing input: {len(missing)} files, first {missing[0]}")
        return 1
    m, pages, counts, errors = build(raw, ayahs, surahs)
    refs = roman_refs.read(references)
    notes, unused = notes_of(m, refs)
    if unused and not surahs:
        errors.append(f"{references.name}: {len(unused)} references are not in their notes, first {unused[0]}")
    counts["references to surahs in Roman numerals, in the 1938 edition"] = sum(map(len, refs.values())) - len(unused)
    texts, unclear = texts_of(m)
    errors += [f"{at}: a quote mark that neither opens nor closes (print_quotes.py)" for at in unclear]
    counts["quote marks written curly, in the 1938 edition"] = sum(
        a != b for k, t in m.texts.items() for a, b in zip(t, texts[EDITION][k]))
    write_reports(reports, m, pages, counts, errors)
    print(f"  {len(m.texts):,} ayahs, {counts['lines']:,} lines, {len(m.notes):,} notes; from the corpus file {len(m.from_old)}, "
          f"places not certain {len(m.unsure)}, notes that differ much {len(m.unlike)}")
    rows = common.load_script("08_translations_import.py").load_licenses(table)
    if not trial:
        errors += [f"{table.name}: no row {i}" for i in EDITIONS if i not in rows]
        errors += [f"{i}: the database has it from {others[i]} (run 13 first)" for i in EDITIONS if i in others]
        copies = [i for i, r in rows.items() if r["duplicate_of"] == EDITION and i not in EDITIONS]
        errors += [f"{i}: marked as a copy, but it is not in the database (run 08 and 13 first)" for i in copies if i not in others]
    for x in errors[:40]:
        print(f"  FAIL {x}")
    if errors or trial:
        print("Nothing written but the reports.")
        return int(bool(errors))
    if ends:
        print(f"  {root.name}/{translation_pages.FOLDER}/{EDITION}.csv: {translation_pages.add_ends(root, EDITION, pages, True)}")
        return 0

    con = common.connect(db)
    try:
        quran_schema.ensure(con, ["edition", "edition_name", "quran_translation_text", "quran_commentary"])
        con.execute("BEGIN")
        with con:
            quran_schema.delete_editions(con, SOURCE)
            for i in EDITIONS:
                r = rows[i]
                con.execute(quran_schema.INSERT_EDITION, (
                    i, "translation", "en", "ltr", SOURCE, int(r["year"]), r["license"], r["license_status"], r["note"], URL,
                    DOWNLOADED, f"{r['name']}, by {r['author']}. Verses from sacred-texts.com, notes from al-quran.info", None,
                    r["duplicate_of"] or None))
                con.execute("INSERT INTO edition_name VALUES (?,?,?,?)", (i, "en", r["name"], r["author"]))
                con.executemany("INSERT INTO quran_translation_text VALUES (?,?,?,?)", [(i, *k, t) for k, t in sorted(texts[i].items())])
                con.executemany("INSERT INTO quran_commentary VALUES (?,?,?,?,?,?)",
                                [(i, seq, *span[k], no, t) for seq, (k, no, t) in enumerate(notes[i], 1)])
            con.executemany("UPDATE edition SET duplicate_of = ? WHERE edition_id = ?", [(EDITION, i) for i in copies])
            common.record_provenance(con, ["edition.yusuf-ali-1934"], [*files, table, references], common.PROJECT_ROOT, SCRIPT, VERSION)
    finally:
        con.close()
    if init:
        for i in EDITIONS:
            print(f"  written to {root.name}/quran/{i}: {write_new(root, texts[i], i, notes[i])}")
        # the print of 1938 has the pages of 1934: only the edition that is shown needs them
        print(f"  written to {root.name}/{translation_pages.FOLDER}/{EDITION}.csv: {translation_pages.write_new(root, EDITION, pages)}")
    print(f"Report: {reports / '16_yusuf_ali_1934.md'}")
    return 0


def notes_of(m: Made, refs: roman_refs.Refs) -> tuple[dict[str, list[tuple[Key, str, str]]], list[str]]:
    """Each edition's notes: 1934 as typed, 1938 with its references as printed; and the listed ones not found."""
    printed, left = [], {(at, no, typed) for (at, no), note in refs.items() for typed in note}
    for k, no, t in m.notes:
        at = f"{k[0]}:{k[1]}"
        left -= {(at, no, x) for x in roman_refs.found(t)}
        printed.append((k, no, roman_refs.restyle(t, refs.get((at, no), {}))))
    return {TYPED: m.notes, EDITION: printed}, [" ".join(x) for x in sorted(left)]


def texts_of(m: Made) -> tuple[dict[str, dict[Key, str]], list[str]]:
    """Each edition's verses: 1934 as typed, 1938 with curly quote marks; and the verses with a mark left straight."""
    printed = {k: print_quotes.curl(f"{k[0]}:{k[1]}", t) for k, t in m.texts.items()}
    return ({TYPED: m.texts, EDITION: {k: t for k, (t, _) in printed.items()}},
            [f"{k[0]}:{k[1]}" for k, (_, unclear) in sorted(printed.items()) if unclear])


def write_new(root: Path, texts: dict[Key, str], edition: str, notes: list[tuple[Key, str, str]]) -> str:
    """data/text/quran/<edition>/ and its row of books.csv, if the edition is new there."""
    text14 = common.load_script("14_text.py")
    books, errors = text14.read_csv(root / "books.csv", text14.BOOKS_FIELDS)
    if errors:
        raise ValueError("; ".join(errors))
    folder = root / "quran" / edition
    if folder.exists() or edition in {b["edition_id"] for b in books}:
        return "nothing, it is there"
    by: dict[int, list] = {}
    for (s, a), t in sorted(texts.items()):
        by.setdefault(s, []).append(text14.Ayah(s, a, t, [(no, x) for k, no, x in notes if k == (s, a)]))
    folder.mkdir(parents=True)
    for s, ayahs in by.items():
        (folder / f"{s:03d}.md").write_bytes(text14.write_surah(ayahs).encode("utf-8"))
    books.append({"edition_id": edition, "format": "plain", "notes_of": ""})
    text14.write_csv(root / "books.csv", text14.BOOKS_FIELDS, sorted(books, key=lambda b: b["edition_id"]))
    return f"{len(by)} files"


def write_reports(reports: Path, m: Made, pages: translation_pages.Pages, counts: Counter, errors: list[str]) -> None:
    text14 = common.load_script("14_text.py")
    reports.mkdir(parents=True, exist_ok=True)
    at = lambda ks: ", ".join(f"{s}:{a}" for s, a in ks) or "none"  # noqa: E731
    lines = ["# 16 Yusuf Ali 1934", "", f"Script `{SCRIPT}` v{VERSION}. " + ("All checks passed." if not errors else "FAILED:"),
             *[f"- {x}" for x in errors], "",
             f"- ayahs: {len(m.texts):,}", f"- notes: {len(m.notes):,}", *[f"- {k}: {n:,}" for k, n in sorted(counts.items()) if n],
             f"- note marks whose place is not certain (16_marks.csv): {len(m.unsure)}",
             f"- notes that only the corpus file has ({len(m.from_old)}): " + (", ".join(f"{s}:{a} [{n}]" for (s, a), n in m.from_old) or "none"),
             f"- notes that only al-quran.info has ({len(m.without_number)}): {at(m.without_number)}",
             f"- notes of the next verse, repeated in both copies and left out ({len(m.repeated)}): "
             + (", ".join(f"{s}:{a} [{n}]" for (s, a), n in m.repeated) or "none"),
             f"- notes whose words differ much from the corpus file's ({len(m.unlike)}): "
             + (", ".join(f"{s}:{a} [{n}] {x:.0%}" for (s, a), n, x in m.unlike) or "none"), ""]
    (reports / "16_yusuf_ali_1934.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    text14.write_csv(reports / "16_marks.csv", ["ayah", "note", "before", "after"], m.unsure)
    text14.write_csv(reports / "16_pages.csv", ["ayah", "page"], [{"ayah": f"{s}:{a}", "page": p} for (s, a), p in sorted(pages.items())])


def main() -> int:
    common.utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--init", action="store_true", help="also write the text to data/text/, if it is new there")
    ap.add_argument("--try", dest="trial", action="store_true", help="only read, check and report")
    ap.add_argument("--ends", action="store_true",
                    help="only add the pages on which the ayahs end to the file that is there; the database is left alone")
    ap.add_argument("--surahs", type=int, nargs="*", help="with --try: only these")
    args = ap.parse_args()
    return run(common.RAW_DIR, common.CONTENT_DB, common.REPORTS_DIR, TEXT_DIR, init=args.init, ends=args.ends,
               trial=args.trial or bool(args.surahs), surahs=args.surahs)


if __name__ == "__main__":
    sys.exit(main())
