"""hadith_shamela_read - Musnad Ahmad's and Sunan al-Darimi's tagged copies read as books, chapters and hadith
(issue 100), for hadith_shamela_links.py and hadith_db.py, as hadith_copy_read.py reads the seven's.

The copies are Shamela 4's (hadith_copy.py), tagged by hadith_shamela_tags.py: every tag is a line of its own.
What is read:

- each <hadith n="KEY">: its text; the number printed at its start (hadith_shamela's forms: a mark before it,
  "N - ", "N m -", "N/ k -", ". . / k -", "N wa M -", ...), which is taken out of the text (the marks before
  it stay: the print's sign of Abd Allah's additions and the like, a footnote mark); the volume and page of
  its first word (the copy's page line, or al-Darimi's page turn U+2997 N U+2998 before it); the editor's
  notes it cites (below);
- each <chapter n="C">: its title (a number printed before it apart), page, the footnotes its heading cites,
  and as its introduction the text outside every tag after it (al-Darimi's chain of the riwaya);
- each <book n="B">: its title (al-Darimi: the kitab's number printed before it apart); <book n="B" toc="T">
  </book>: a book with no heading in the text, its title toc.csv's row T.

The editor's notes (vol-VV-editor.md beside the copy):
- Ahmad: al-Arna'ut's footnotes, a block <note page="V:P"> for each page. A page's footnotes start "(k)",
  k = 1, 2, ... (a line's start, or after a space where several short ones share a line), or "(*)"; the text
  cites them "(k)" on that page. A footnote that runs on to the next page ends "=" there, and the next page's
  block starts "=": it is read as one footnote, the pieces joined by a line break, each as the copy has it.
- al-Darimi: Husayn Asad's grading, <note n="K"> (Shamela's title tag "[ta'liq al-muhaqqiq]" around its
  label, then the line); the text has <note n="K"/> inside the hadith.

What the app shows (cleaned up only when showing; the stored copy stays as it is): Shamela's markup and page
turns hidden, lines joined, one space; a volume's front matter (its title pages and the editors' list of
manuscripts and signs, before its first tag) and back matter (the print's addenda after its last hadith) not
shown; the copy's rows of dots (a page whose body is all footnotes, ". . . .") not shown; al-Darimi's note
label not shown (the app says the note is the editor's grading).
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hadith_copy as hc  # noqa: E402
import hadith_copy_read as hr  # noqa: E402
import hadith_shamela as hs  # noqa: E402
import hadith_text as ht  # noqa: E402

COLLECTIONS = ("musnad-ahmad", "sunan-darimi")
FOOTNOTES = ("musnad-ahmad",)          # notes by page and mark; the others: <note n="K"/> in the text
TAG_LINE = re.compile(r'^<(/?)(hadith|chapter|book)((?:\s+\w+="[^"]*")*)>(</book>)?$')
ATTR = re.compile(r'(\w+)="([^"]*)"')
NOTE_LINE = re.compile(r'<note n="(\d+)"/>')
DOTS_ONLY = re.compile(r"[\s.]*\.[\s.]*")
# a footnote mark in the text: (k) in Arabic or ASCII digits, or (*)
MARK = re.compile(r"\(\s*([\u0660-\u0669]{1,3}|\d{1,3}|\*)\s*\)")
# the marks the print sets before a number, which stay in the text (hadith_shamela._NUM's mark group)
LEADING_MARKS = re.compile(r"^(?:(?:[*\u2022\u00b0\"]|\(\s*[*\u2022\u00b0]\s*\)|\(\d+\))\s*)*")
KEY_PLACE = re.compile(r"(\d+)(?:m(\d*)|/(\w+)|-(\d+))?")
TITLE_SPAN = re.compile(r"<span data-type=['\"]title['\"][^>]*>.*?</span>", re.S)
PRINTED_WITH = "printed with the number before it"
WITH_MIM = "as printed, with the print's mim or mukarrar (its key Nm)"
PRINTED_AGAIN = "as printed: the print gives this number to the hadith before it too (its key N-2)"
DITTO = "as printed: the number left out as dots, part {sub} of the number before"
COPY_NOTE = "Shamela's copy"     # the app: "Number corrected to N: as the print's scan has it. Shamela's copy: M."
CORRECTED = "corrected: as the print's scan has it"   # hadith_shamela.PRINT_CHECK


class ReadError(SystemExit):
    """A copy's tags or notes are not what this module expects: nothing read."""


@dataclass
class Unit:
    n: str                          # the place in its key (collection:n)
    seq: int
    book_no: int
    chapter_no: int
    vol: int | None = None
    page: int | None = None
    refs: list[tuple[str, str, str | None]] = field(default_factory=list)   # print_number, ... (scheme, value, note)
    notes: list[tuple[str, str]] = field(default_factory=list)   # (page "V:P", mark), or ("", K) for al-Darimi
    pieces: list[str] = field(default_factory=list)
    text: str = ""


@dataclass
class Chapter:
    chapter_no: int
    book_no: int
    number: str | None = None
    title: str = ""
    intro: list[str] = field(default_factory=list)
    vol: int | None = None
    page: int | None = None
    notes: list[tuple[str, str]] = field(default_factory=list)
    pieces: list[str] = field(default_factory=list)


@dataclass
class Book:
    book_no: int
    number: str | None = None
    title: str = ""
    toc: str | None = None          # a book with no heading: toc.csv's row
    chapter_no: int | None = None   # its heading heads this chapter too
    pieces: list[str] = field(default_factory=list)
    notes: list[tuple[str, str]] = field(default_factory=list)   # Ahmad: the footnote marks its title cites


def number_refs(coll: str, place: str, line: str) -> tuple[str, list[tuple[str, str, str | None]]]:
    """The hadith's first line without its printed number (the marks before it kept, and a footnote mark the
    copy types before the dash), and the number's references. Stops where the line does not start with a number
    of hadith_shamela's forms, or the number is not its key's."""
    s = line.translate(hs.DIGITS)            # one character for one: the places are the line's
    m = hs.AT_START.match(s)
    sub = n2 = None
    if m:
        n, sub, n2 = m.group("n"), m.group("sub"), m.group("n2")
        rest = line[:m.end("mark")] + line[m.end():].lstrip()
        ditto = None
    else:
        ditto = hs.DITTO.match(s)
        odd = None if ditto else (hs.NO_DASH.match(s) or hs.MARK_DASH.match(s))
        if not ditto and not odd:
            raise ReadError(f"hadith_shamela_read: {coll}:{place}: its line does not start with a printed number.")
        hit = ditto or odd
        lead = re.match(r"\s*(?:[*\u2022\u00b0]\s*)*", s).end()
        kept = ""
        if odd is not None and odd.re is hs.MARK_DASH:
            fm = re.search(r"\(\d+\)", s[odd.end(1):odd.end()])
            kept = line[odd.end(1) + fm.start():odd.end(1) + fm.end()] + " "
        rest = line[:lead] + kept + line[hit.end():].lstrip()
        n = None if ditto else odd.group(1)
    k = KEY_PLACE.fullmatch(place)
    if k is None:
        raise ReadError(f"hadith_shamela_read: {coll}: key {place} is not of the forms N, Nm, Nmk, N/k, N-2.")
    num, msub, ksub, again = k.groups()
    value = place.split("-")[0]
    if ditto:
        if ksub != ditto.group(1):
            raise ReadError(f"hadith_shamela_read: {coll}:{place}: the dots give part {ditto.group(1)}.")
        return rest, [("print_number", value, DITTO.format(sub=ksub))]
    tsub = hs.LETTER_KEY.get(sub, sub) if sub else None
    refs: list[tuple[str, str, str | None]] = []
    if n != num or tsub != ksub:
        typed = n + (f"/{tsub}" if tsub else "")
        refs += [("print_number", value, CORRECTED), ("print_number_copy", typed, COPY_NOTE)]
    else:
        refs.append(("print_number", value, WITH_MIM if msub is not None else PRINTED_AGAIN if again else "as printed"))
    if n2:
        refs.append(("print_number", n2, PRINTED_WITH))
    return rest, refs


def read_toc(folder: Path) -> dict[str, dict]:
    with (folder / "toc.csv").open(encoding="utf-8", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def read(coll: str, files: dict[str, str], toc: dict[str, dict] | None = None,
         st: Counter | None = None) -> tuple[list[Book], list[Chapter], list[Unit]]:
    """The copy's books, chapters and hadith, in order. files: the tagged volume files (vol-VV.md)."""
    st = st if st is not None else Counter()
    toc = toc or {}
    books: list[Book] = []
    chapters: list[Chapter] = []
    units: list[Unit] = []
    seen: set[str] = set()
    book: Book | None = None
    chapter: Chapter | None = None
    vol = page = None
    footnotes = coll in FOOTNOTES
    for name in sorted(files):
        lines = files[name].split("\n")
        tag_lines = [i for i, x in enumerate(lines) if TAG_LINE.match(x)]
        if not tag_lines:
            raise ReadError(f"hadith_shamela_read: {coll}: {name} has no tags.")
        numbered = [(i, int(m.group(2))) for i, m in ((i, hc.PAGE_LINE.fullmatch(x)) for i, x in enumerate(lines))
                    if m and m.group(2)]
        trusted = {i for (i, _), k in zip(numbered, hr.in_order([n for _, n in numbered])) if k}
        open_: list[tuple[str, object]] = []
        first_line = True                   # the next text line of the open hadith is its first
        for li, line in enumerate(lines):
            pm = hc.PAGE_LINE.fullmatch(line)
            if pm:
                if pm.group(2) and li not in trusted:
                    st["page lines out of their volume's page order (not used)"] += 1
                    continue
                vol, page = int(pm.group(1)), int(pm.group(2)) if pm.group(2) else None
                continue
            tm = TAG_LINE.match(line)
            if tm:
                closing, kind, attrs = tm.group(1), tm.group(2), dict(ATTR.findall(tm.group(3)))
                if tm.group(4):                                  # <book n toc></book>: no heading in the text
                    book = Book(int(attrs["n"]), toc=attrs["toc"], title=toc.get(attrs["toc"], {}).get("title", ""))
                    books.append(book)
                    st["books with no heading in the text (title from toc.csv)"] += 1
                    continue
                if closing:
                    if not open_ or open_[-1][0] != kind:
                        raise ReadError(f"hadith_shamela_read: {coll}: </{kind}> closes nothing open ({name}:{li}).")
                    open_.pop()
                    continue
                if open_:
                    raise ReadError(f"hadith_shamela_read: {coll}: <{kind}> inside another element ({name}:{li}).")
                if kind == "book":
                    book = Book(int(attrs["n"]))
                    books.append(book)
                    if "chapter" in attrs:
                        chapter = Chapter(int(attrs["chapter"]), book.book_no)
                        chapters.append(chapter)
                        book.chapter_no = chapter.chapter_no
                        book.pieces = chapter.pieces             # one heading for both
                    open_.append((kind, chapter if "chapter" in attrs else book))
                elif kind == "chapter":
                    if book is None:
                        raise ReadError(f"hadith_shamela_read: {coll}: chapter {attrs['n']} before any book.")
                    chapter = Chapter(int(attrs["n"]), book.book_no)
                    chapters.append(chapter)
                    open_.append((kind, chapter))
                else:
                    if chapter is None or book is None:
                        raise ReadError(f"hadith_shamela_read: {coll}: hadith {attrs['n']} before any chapter.")
                    if attrs["n"] in seen:
                        raise ReadError(f"hadith_shamela_read: {coll}: hadith {attrs['n']} opens twice.")
                    seen.add(attrs["n"])
                    u = Unit(attrs["n"], len(units) + 1, book.book_no, chapter.chapter_no)
                    units.append(u)
                    open_.append((kind, u))
                    first_line = True
                continue
            # a line of the copy
            if not open_:
                if li < tag_lines[0] or li > tag_lines[-1]:
                    if line.strip():
                        st["characters of front and back matter (not shown)"] += len(hr.shown(line))
                elif DOTS_ONLY.fullmatch(line):
                    st["rows of dots outside every hadith (not shown)"] += 1
                elif line.strip() and chapter is not None:
                    chapter.intro.append(line)
                elif line.strip():
                    st["characters outside every tag before the first chapter (not shown)"] += len(hr.shown(line))
                continue
            what = open_[-1][1]
            nm = NOTE_LINE.fullmatch(line)
            if nm:
                if not isinstance(what, Unit):
                    raise ReadError(f"hadith_shamela_read: {coll}: note {nm.group(1)} outside a hadith ({name}).")
                what.notes.append(("", nm.group(1)))
                continue
            if isinstance(what, Unit) and first_line and line.strip():
                line, what.refs = number_refs(coll, what.n, line)
                first_line = False
            if isinstance(what, Unit) and DOTS_ONLY.fullmatch(line) and line.strip():
                st["rows of dots inside a hadith (not shown)"] += 1
                continue
            # the page of each piece: al-Darimi's page turns inside a line
            at = 0
            for t in hs.TURN.finditer(line):
                _place(what, line[at:t.start()], vol, page, footnotes)
                page = int(t.group(1).translate(hs.DIGITS))
                at = t.end()
            _place(what, line[at:], vol, page, footnotes)
            what.pieces.append(line)
        if open_:
            raise ReadError(f"hadith_shamela_read: {coll}: {name} ends with {len(open_)} tags open.")
    for b in books:
        if b.toc is None:
            b.title = hr.shown("\n".join(b.pieces))
            m = hr.BRACKETED.match(b.title) or hr.NUMBER.match(b.title)
            if m:
                b.number, b.title = m.group(1).translate(hs.DIGITS), b.title[m.end():]
    for c in chapters:
        c.title = hr.shown("\n".join(c.pieces))
        m = hr.BRACKETED.match(c.title) or hr.NUMBER.match(c.title)
        if m:
            c.number, c.title = m.group(1).translate(hs.DIGITS), c.title[m.end():]
        c.intro = [x for x in (hr.shown(i) for i in c.intro) if x and not hr.PUNCT_ONLY.fullmatch(x)]
    for u in units:
        u.text = hr.shown("\n".join(u.pieces))
        if not u.text:
            raise ReadError(f"hadith_shamela_read: {coll}:{u.n} has no text.")
        st["hadith"] += 1
        st["hadith citing an editor's note"] += bool(u.notes)
    st["books"], st["chapters"] = len(books), len(chapters)
    return books, chapters, units


def _place(what, piece: str, vol: int | None, page: int | None, footnotes: bool) -> None:
    """The element's volume and page at its first text; the footnote marks the piece cites on its page."""
    if not piece.strip():
        return
    if isinstance(what, (Unit, Chapter)) and what.vol is None:
        what.vol, what.page = vol, page
    if footnotes and isinstance(what, (Unit, Chapter, Book)):
        for m in MARK.finditer(re.sub(r"<[^<>]*>", " ", piece)):
            mark = m.group(1).translate(hs.DIGITS)
            what.notes.append((f"{vol}:{page}", mark))


def split_footnotes(body: str) -> tuple[str, list[tuple[str, str]]]:
    """A page's block of footnotes: the text before its first footnote (the end of one running on from the page
    before, starting "="), and its footnotes (mark as typed, text with its mark), in order. A footnote starts at
    a line's start with "(k)" or "(*)", or after a space with "(k)" where k is the number after the footnote
    before (several short ones on one line)."""
    s = body.translate(hs.DIGITS)            # one character for one: the places are the body's
    starts: list[tuple[int, str]] = []
    for m in re.finditer(r"(?:^|(?<=\s))\((\d{1,3}|\*)\)", s, re.M):
        at_line = m.start() == 0 or s[m.start() - 1] == "\n"
        after = starts[-1][1] if starts else None
        if at_line or (m.group(1).isdigit() and after and after.isdigit() and int(m.group(1)) == int(after) + 1):
            starts.append((m.start(), m.group(1)))
    if not starts:
        return body, []
    lead = body[:starts[0][0]].rstrip("\n")
    out = [(mark, body[a_:(starts[k + 1][0] if k + 1 < len(starts) else len(body))].rstrip("\n").rstrip())
           for k, (a_, mark) in enumerate(starts)]
    return lead, out


def footnotes(folder: Path, st: Counter | None = None, odd: list | None = None) -> dict[tuple[str, str], str]:
    """Ahmad: (page "V:P", mark) -> the footnote's text whole (a footnote running on to the next page joined to
    its rest by a line break). A mark typed twice on a page is no footnote's (page, mark): each is kept as
    (page, "k?1"), (page, "k?2"), which no mark in the text names (a likely misprint of the copy: listed in odd,
    with the pages whose marks do not run 1, 2, 3, ...). Stops on text outside the note blocks."""
    st = st if st is not None else Counter()
    out: dict[tuple[str, str], str] = {}
    for p in sorted(folder.glob("vol-[0-9][0-9]-editor.md")):
        t = ht.read(p)
        blocks = re.findall(r'<note page="([^"]+)">\n(.*?)\n</note>\n', t, re.S)
        if sum(len(f'<note page="{a}">\n{b}\n</note>\n') for a, b in blocks) != len(t):
            raise ReadError(f"hadith_shamela_read: {p.name}: text outside the note blocks.")
        last: tuple[str, str] | None = None               # a footnote does not run on into the next volume
        for page, body in blocks:
            lead, notes = split_footnotes(body)
            if lead.strip():
                if lead.lstrip().startswith("=") and last is not None:
                    out[last] += "\n" + lead
                    st["footnotes running on to the next page, joined"] += 1
                else:
                    out[(page, "")] = lead
                    st["text before a page's first footnote, not running on (kept, no mark)"] += 1
            typed = Counter(mark for mark, _ in notes)
            numbers = [int(m) for m, _ in notes if m.isdigit()]
            if numbers != list(range(1, len(numbers) + 1)) and odd is not None:
                odd.append((page, " ".join(m for m, _ in notes)))
            seen: Counter = Counter()
            for mark, text in notes:
                if typed[mark] > 1:
                    seen[mark] += 1
                    mark = f"{mark}?{seen[mark]}"
                    st["footnotes whose mark is typed twice on its page (no mark in the text names them)"] += 1
                out[(page, mark)] = text
                st["footnotes"] += 1
                last = (page, mark)
    return out


def gradings(folder: Path) -> dict[str, str]:
    """al-Darimi: K -> the editor's grading line, as shown (its label, Shamela's title tag, not shown)."""
    out = {}
    for p in sorted(folder.glob("vol-[0-9][0-9]-editor.md")):
        for k, body in re.findall(r'<note n="(\d+)">\n(.*?)\n</note>\n', ht.read(p), re.S):
            out[k] = hr.shown(TITLE_SPAN.sub(" ", body))
    return out


def copy_files(coll: str, root: Path = ht.HADITH_DIR) -> dict[str, str]:
    d = hc.print_dir(coll, root)
    return {p.name: ht.read(p) for p in sorted(d.glob("vol-[0-9][0-9].md"))}
