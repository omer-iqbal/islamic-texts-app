"""hadith_copy_read - a tagged Shamela 4 copy read as books, chapters and hadith (the user, 2026-12-25).

The shown text of a collection built from a Shamela 4 copy (hadith_copy.py; tagged by
hadith_copy_tags.py) is read here for hadith_db.py, as h01.parse_print reads an OpenITI copy:

- each <hadith n="..">: its text (all its parts, part="2" going on), the number printed at its start
  ("169 - ", also with a letter in brackets: "5491 (m) - "; in Muslim also the parenthesised Abd al-Baqi
  number; in Bukhari also the numbers printed with it, of one hadith with two or more: "408 - 409 - ",
  "4246 4247 - ", "4456 - 4457 "), and the volume and page where its
  first word is: the copy's page line, or the print's page turn (U+2997 N U+2998) before it (a hadith
  with no text, a row of dots in the copy: where its tag stands). A page line out of its volume file's
  page order (not in its longest non-decreasing run: Shamela starts a few parts with the page of the
  part before, "2:463" then "2:5", and once labels a page 1 between 9 and 10) is not used: after it the
  page before goes on, and at a file's start the volume and page are unknown (None: hadith_db.py takes
  the OpenITI copy's); split="..": a hadith the copy prints on its own that the OpenITI copy joins to
  the hadith before (split="2296") or to a chapter's text (split="text"): hadith_copy_tags.py;
- Muslim (issue 97): where the print sets a further chain of the hadith above with "(...)" and no
  number of its own, Shamela's copy repeats the number before it and marks it with mim, giving the
  Abd al-Baqi number of the hadith the chain goes on: "67 - M - (2913)", "87 M - (1428)", "17 - M 2 -
  (2170)" (M: U+0645; 2: the second such chain). Two numbers, of one hadith that is two of his:
  "(2914/ 2913)". Their numbers are read (continues: the in-book number is the copy's repeat, the
  Abd al-Baqi number the one it goes on), and their text is left as it is: isnad.csv counts its words.
- each <chapter n="..">: its title (a number printed before it apart: "(61)" or "1 - "; a row of dots after
  it, the copy's place of a hadith it lacks, not shown), its page, and as its own text what stands outside
  every tag after it, before the next tag that opens; toc="..": a heading the OpenITI copy has no chapter
  for, which hadith_copy_tags made a chapter (issue 101);
- each <book n=".."> (with chapter=".." also that chapter's title): its title, without the number
  printed before it (books.csv has the book's number).

What the app shows of the copy (cleaned up only when showing; the stored copy stays as it is):
Shamela's markup (<span ...>, <a ...>, <hadeeth-N>) and the page turns are not shown, lines are joined,
and several spaces are shown as one; where markup stood between two letters a space is shown.
Text before the first tag (an editor's introduction only the copy has) is counted, not shown.
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hadith_copy as hc  # noqa: E402
import hadith_text as ht  # noqa: E402

DIGITS = str.maketrans({chr(0x0660 + d): str(d) for d in range(10)})
TOKEN = re.compile(r"(</?(?:hadith|chapter|book)(?:\s[^<>]*)?>)|\u2997([^\u2998]*)\u2998")
ATTR = re.compile(r'(\w+)="([^"]*)"')
MARKUP = re.compile(r"<[^<>]*>")
NUMBER = re.compile(r"([0-9\u0660-\u0669]+)\s*(?:\([^()\s]{1,2}\)\s*)?-\s*")
# Bukhari: one hadith printed with two or more numbers; the next is a greater number at most 10 on
NUMBERED_WITH = ("bukhari",)
MORE = re.compile(r"([0-9\u0660-\u0669]+)(?:\s*(?:\([^()\s]{1,2}\)\s*)?-\s*|\s+(?=\S))")
FIRST_OF_TWO = re.compile(r"([0-9\u0660-\u0669]+)\s+(?=[0-9\u0660-\u0669]+\s*-)")
BRACKETED = re.compile(r"\(([0-9\u0660-\u0669]+)\)\s*-?\s*")
# Muslim: a further chain, "(...)" in the print: "M - (2913)", "M 2 - (2170)", "M- (2240)", also "(2914/ 2913)"
MIM = re.compile(r"\u0645\s*(?:[0-9\u0660-\u0669]+\s*)?-\s*\(([0-9\u0660-\u0669]+)(?:\s*/\s*([0-9\u0660-\u0669]+))?\)")
# a hadith split off by splits.csv (issue 78): its number with the print's mim, bare or in brackets, before or
# after the dash ("512 M - ", "125 - (M) ")
SPLIT_NUMBER = re.compile(r"([0-9\u0660-\u0669]+)\s*(?:\(?\u0645\)?\s*)?-\s*(?:\(\u0645\)\s*)?")
NUMBER_MIM = re.compile(r"([0-9\u0660-\u0669]+)\s+(?=\u0645\s*-)")      # "87 M - (1428)"
PUNCT_ONLY = re.compile(r"[\s\-\u2013.:\u060C\u061B]*")   # a chapter text of only a dash or a stop: not shown
DOTS = re.compile(r"(?:\s*\.){4,}\s*$")   # the copy's row of dots for a hadith it lacks, after a heading
SLASHED = re.compile(r"\(([0-9\u0660-\u0669]+)\s*/\s*([0-9\u0660-\u0669]+)\)")


class ReadError(SystemExit):
    """The tags of a copy do not open and close in order: nothing read."""


@dataclass
class Unit:
    n: str                          # the place in its key (collection:n)
    seq: int
    chapter_no: int
    vol: int | None = None
    page: int | None = None
    num: str | None = None          # the number printed at its start (digits 0-9)
    abd_al_baqi: int | None = None  # Muslim: the bracketed number printed after it
    abd_al_baqi_also: list[int] = field(default_factory=list)   # Muslim: the second of "(2914/ 2913)"
    continues: bool = False         # Muslim: "(...)" in the print, the copy's mim line (num is its repeat)
    also: list[str] = field(default_factory=list)   # Bukhari: the other numbers printed with it
    split_from: str | None = None   # split="..": printed on its own, joined in the OpenITI copy
    pieces: list[str] = field(default_factory=list)
    text: str = ""


@dataclass
class Chapter:
    chapter_no: int
    toc: str | None = None          # toc="..": a heading the copy has and the OpenITI copy has no chapter for
    number: str | None = None
    title: str = ""
    intro: list[str] = field(default_factory=list)
    vol: int | None = None
    page: int | None = None
    pieces: list[str] = field(default_factory=list)


@dataclass
class Book:
    book_no: int
    title: str = ""
    pieces: list[str] = field(default_factory=list)


def shown(raw: str) -> str:
    """What the app shows of a stretch of the copy: no markup or page turns, lines joined, one space."""
    s = re.sub("\u2997[^\u2998]*\u2998", " ", raw)
    s = MARKUP.sub("\x00", s)
    s = re.sub(r"(?<=[^\s\x00])\x00+(?=[^\s\x00])", " ", s).replace("\x00", "")
    return re.sub(r"\s+", " ", s).strip()


def in_order(pages: list[int]) -> list[bool]:
    """Which of [pages] are in their longest non-decreasing run (one of them, where several are as long)."""
    tails: list[int] = []                    # index of the last page of the best run of each length
    before = [-1] * len(pages)
    for i, x in enumerate(pages):
        lo, hi = 0, len(tails)
        while lo < hi:                       # the first run whose last page is greater than x
            mid = (lo + hi) // 2
            if pages[tails[mid]] <= x:
                lo = mid + 1
            else:
                hi = mid
        before[i] = tails[lo - 1] if lo else -1
        if lo == len(tails):
            tails.append(i)
        else:
            tails[lo] = i
    keep = [False] * len(pages)
    i = tails[-1] if tails else -1
    while i >= 0:
        keep[i] = True
        i = before[i]
    return keep


def page_of(token: str, vol: int | None) -> int | None:
    digits = token.strip().translate(DIGITS)
    return int(digits) if digits.isdigit() else None


def read(coll: str, files: dict[str, str], st: Counter | None = None) -> tuple[list[Book], list[Chapter], list[Unit]]:
    """The copy's books, chapters and hadith, in order. files: the tagged volume files (vol-VV.md)."""
    st = st if st is not None else Counter()
    books: list[Book] = []
    chapters: list[Chapter] = []
    units: list[Unit] = []
    by_n: dict[str, Unit] = {}
    vol = page = None
    open_: list[tuple[str, object]] = []     # the elements open now, innermost last
    chapter: Chapter | None = None           # the chapter the text outside every tag goes to
    before_first: list[str] = []
    placed: set[int] = set()                 # the elements whose page is decided (by their first text)
    opened: dict[int, tuple[int | None, int | None]] = {}   # element -> the volume and page at its tag

    def add(text: str) -> None:
        if not text:
            return
        if not open_:
            (chapter.intro if chapter is not None else before_first).append(text)
            return
        what = open_[-1][1]
        if isinstance(what, (Unit, Chapter)) and id(what) not in placed and text.strip():
            what.vol, what.page = vol, page
            placed.add(id(what))
        what.pieces.append(text)

    for name in sorted(files):
        lines = files[name].split("\n")
        numbered = [(i, int(m.group(2))) for i, m in ((i, hc.PAGE_LINE.fullmatch(x)) for i, x in enumerate(lines))
                    if m and m.group(2)]
        trusted = {i for (i, _), k in zip(numbered, in_order([n for _, n in numbered])) if k}
        known = False                        # a trusted page line seen in this file
        for li, line in enumerate(lines):
            pm = hc.PAGE_LINE.fullmatch(line)
            if pm:
                if pm.group(2) and li not in trusted:
                    st["page lines out of their volume's page order (not used)"] += 1
                    if not known:
                        vol = page = None
                    continue
                known = True
                vol = int(pm.group(1))
                page = int(pm.group(2)) if pm.group(2) else None
                continue
            at = 0
            for m in TOKEN.finditer(line):
                add(line[at:m.start()])
                at = m.end()
                if m.group(2) is not None:            # a page turn
                    p = page_of(m.group(2), vol)
                    if p is not None and vol is not None:
                        page = p
                    else:
                        st["page turns without a number (kept as they are)"] += 1
                    add(m.group())
                    continue
                tag = m.group(1)
                if tag.startswith("</"):
                    kind = tag[2:-1]
                    if not open_ or open_[-1][0] != kind:
                        raise ReadError(f"hadith_copy_read: {coll}: {tag} closes nothing open ({name}).")
                    open_.pop()
                    continue
                kind = tag[1:].split()[0].rstrip(">")
                attrs = dict(ATTR.findall(tag))
                if kind == "hadith":
                    u = by_n.get(attrs["n"])
                    if u is None:
                        u = Unit(attrs["n"], len(units) + 1, chapter.chapter_no if chapter else 0,
                                 split_from=attrs.get("split"))
                        units.append(u)
                        by_n[u.n] = u
                    elif "part" not in attrs:
                        raise ReadError(f"hadith_copy_read: {coll}: hadith {u.n} opens twice ({name}).")
                    else:
                        u.pieces.append("\n")
                    open_.append(("hadith", u))
                    opened.setdefault(id(u), (vol, page))
                elif kind == "chapter":
                    chapter = Chapter(int(attrs["n"]), attrs.get("toc"))
                    chapters.append(chapter)
                    open_.append(("chapter", chapter))
                    opened[id(chapter)] = (vol, page)
                else:
                    b = Book(int(attrs["n"]))
                    books.append(b)
                    if "chapter" in attrs:
                        chapter = Chapter(int(attrs["chapter"]))
                        chapters.append(chapter)
                        b.pieces = chapter.pieces             # one title for both
                        open_.append(("book", chapter))
                        opened[id(chapter)] = (vol, page)
                    else:
                        open_.append(("book", b))
            add(line[at:] + "\n")
    if open_:
        raise ReadError(f"hadith_copy_read: {coll}: {len(open_)} tags are not closed.")
    for b in books:
        b.title = shown("".join(b.pieces))
        m = BRACKETED.match(b.title) or NUMBER.match(b.title)
        if m:                                          # its number is books.csv's
            b.title = b.title[m.end():]
    for c in chapters:
        c.title = DOTS.sub("", shown("".join(c.pieces)))
        m = BRACKETED.match(c.title) or NUMBER.match(c.title)
        if m:
            c.number, c.title = m.group(1).translate(DIGITS), c.title[m.end():]
        c.intro = [x for x in (shown(i) for i in c.intro) if x and not PUNCT_ONLY.fullmatch(x)]
    for x in (*chapters, *units):
        if id(x) not in placed:              # no text: where its tag stands
            x.vol, x.page = opened.get(id(x), (None, None))
        if x.page is None:
            st["hadith and chapters with no page in the copy"] += 1
    for u in units:
        u.text = shown("".join(u.pieces))
        m = NUMBER.match(u.text) or (FIRST_OF_TWO.match(u.text) if coll in NUMBERED_WITH else None)
        if u.split_from and u.split_from != "text":
            m = SPLIT_NUMBER.match(u.text) or m
        if m:
            u.num, u.text = m.group(1).translate(DIGITS), u.text[m.end():]
            st["hadith with a printed number"] += 1
            while coll in NUMBERED_WITH:
                more = MORE.match(u.text)
                last = int((u.also or [u.num])[-1])
                if not more or not last < int(more.group(1).translate(DIGITS)) <= last + 10:
                    break
                u.also.append(more.group(1).translate(DIGITS))
                u.text = u.text[more.end():]
            if u.also:
                st["hadith printed with two or more numbers"] += 1
        if coll == "muslim":
            a = BRACKETED.match(u.text)
            if a:
                u.abd_al_baqi, u.text = int(a.group(1).translate(DIGITS)), u.text[a.end():]
            else:
                read_further_chain(u, st)
        if not u.text:
            st["hadith with no text in the copy"] += 1
    st["characters before the first tag (not shown)"] += len(shown("".join(before_first)))
    return books, chapters, units


def read_further_chain(u: Unit, st: Counter) -> None:
    """Muslim: the numbers of a mim line or of two numbers in one bracket (see the module's note). The
    text stays as it is."""
    head = u.text
    b = NUMBER_MIM.match(head) if u.num is None else None
    if b:
        head = head[b.end():]
    m = MIM.match(head) or SLASHED.match(head)
    if not m:
        return
    if b:
        u.num = b.group(1).translate(DIGITS)
        st["hadith with a printed number"] += 1
    u.continues = m.re is MIM
    nums = [int(x.translate(DIGITS)) for x in m.groups() if x]
    u.abd_al_baqi, u.abd_al_baqi_also = nums[0], nums[1:]
    st["muslim: further chains, mim (the print's (...))" if u.continues else "muslim: two numbers in one bracket"] += 1


def copy_files(coll: str, root: Path = ht.HADITH_DIR) -> dict[str, str] | None:
    """The tagged volume files of the collection's Shamela copy, or None where it has none or no tags."""
    if coll not in hc.COPIES:
        return None
    d = hc.print_dir(coll, root)
    files = {p.name: ht.read(p) for p in sorted(d.glob("vol-*.md")) if not p.name.endswith("-editor.md")}
    if not files or not any(hc.OUR_TAG.search(t) for t in files.values()):
        return None
    return files
