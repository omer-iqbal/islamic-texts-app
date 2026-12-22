"""The hadith print text in data/text/hadith (the user, 2026-12-23; code/docs/hadith-sources.md,
"The hadith in data/text").

Each collection's print is one file, data/text/hadith/<collection>/<print>/<collection>.md: the
download from data/raw as it is (OpenITI mARkdown, its header included), apart from the changes
listed in data/text/hadith/changes.csv. The print's name is permanent.
"""

from __future__ import annotations

from pathlib import Path

HADITH_DIR = Path(__file__).resolve().parents[2] / "data" / "text" / "hadith"
SOURCES = HADITH_DIR / "sources.csv"
CHANGES = HADITH_DIR / "changes.csv"

# collection -> the print's permanent name (the user, 2026-12-23)
PRINTS = {
    "bukhari": "tawq-al-najat-1422",
    "muslim": "dar-al-ihya-al-turath-al-arabi",
    "abudawud": "al-maktaba-al-asriyya",
    "tirmidhi": "mustafa-al-babi-al-halabi-1395",
    "nasai": "maktab-al-matbuat-al-islamiyya-1406",
    "ibnmajah": "dar-al-ihya-al-kutub-al-arabiyya",
    "malik": "dar-al-ihya-al-turath-al-arabi-1406",
}


def print_path(coll: str, root: Path = HADITH_DIR) -> Path:
    return root / coll / PRINTS[coll] / f"{coll}.md"


def read(path: Path) -> str:
    """A print file as it is, line endings included."""
    return path.read_bytes().decode("utf-8")


# --------------------------------------------------------------------------
# The tags: where each hadith, chapter title and book title is (the user, 2026-12-23)
# --------------------------------------------------------------------------
#
# The tags are added to the print's file and change nothing in it: strip() gives the file back
# byte for byte. Each tag is a line of its own, between the print's paragraphs, except one: a
# chapter title that ends at a "</span>" inside the next paragraph closes there.
#
#   <hadith n="12">          a hadith, from its number heading to its last paragraph; n is the
#   ...                      place in its key (bukhari:12): the printed number, or the order in
#   </hadith>                the print where the numbers start again in each kitab (Muslim, Malik)
#   <hadith n="12" part="2"> where its number is printed again after a chapter heading and h01
#   ...                      reads the text that follows as the same hadith going on (3 times)
#   </hadith>
#   <chapter n="7">          a chapter's title (h01's chapter_no); its own text follows the tag
#   ...
#   </chapter>
#   <book n="2" chapter="7"> a book's (division's) title, which is also the title of chapter 7;
#   ...                      n is its order in the print
#   </book>
#
# The print's other markup stays as it is: OpenITI's PageV page markers, ms milestones and
# headings, Shamela's [sad: N] page numbers and @QB@ / @QE@ Quran markers.

import re  # noqa: E402

TAG_LINE = re.compile(r"</?(hadith|chapter|book)(\s[^<>]*)?>")
TAG_INLINE = re.compile(r"</(chapter|book)>")
OURS = re.compile(r"</?(hadith|chapter|book)[\s>]")


class TagError(SystemExit):
    """The tags do not match the print, or the print already holds something that looks like one."""


def strip(text: str) -> str:
    """The print's file without our tags: exactly the file the tags were added to."""
    out = [TAG_INLINE.sub("", x) for x in text.split("\n") if not TAG_LINE.fullmatch(x)]
    return "\n".join(out)


def paragraph_end(lines: list[str], at: int) -> int:
    """The last line of the paragraph starting on line at: OpenITI's "~~" lines go on it."""
    end = at
    while end + 1 < len(lines) and lines[end + 1].startswith("~~"):
        end += 1
    return end


def tag(text: str, books, chapters, units, outside: list[int], place) -> str:
    """text (the print's file, no tags) with the tags for books, chapters and units (h01's
    parse_print, with .line set) added; place(unit) is the hadith's n."""
    if OURS.search(text):
        raise TagError("hadith_text: the print already holds text like one of our tags; nothing written.")
    lines = text.split("\n")
    opens: dict[int, list[str]] = {}
    closes: dict[int, list[str]] = {}
    inline: dict[int, list[tuple[int, str]]] = {}
    starts: dict[int, str] = {}

    def start(line: int, what: str) -> None:
        if line is None or not 0 <= line < len(lines):
            raise TagError(f"hadith_text: {what} has no line in the print; nothing written.")
        if line in starts:
            raise TagError(f"hadith_text: {what} starts on the line of {starts[line]}; nothing written.")
        starts[line] = what

    book_at = {b.line: b for b in books if b.line is not None and b.line >= 0}
    heads = []                                         # (line, open tag, close name, chapter or None)
    for c in chapters:
        b = book_at.pop(c.line, None)
        if b is not None:
            heads.append((c.line, f'<book n="{b.book_no}" chapter="{c.chapter_no}">', "book", c))
        else:
            heads.append((c.line, f'<chapter n="{c.chapter_no}">', "chapter", c))
    for b in book_at.values():
        heads.append((b.line, f'<book n="{b.book_no}">', "book", None))
    for line, opening, name, _ in heads:
        start(line, opening)
    for u in units:
        start(u.line, f'hadith {place(u)}')
        for r in u.resumes:
            start(r, f'hadith {place(u)} printed again')
    for line in outside:
        start(line, "text outside any hadith")
    events = sorted(starts)

    def next_event(line: int) -> int:
        i = events.index(line)
        return events[i + 1] if i + 1 < len(events) else len(lines)

    for line, opening, name, c in heads:
        opens.setdefault(line, []).append(opening)
        if c is not None and c.span_title:
            stop = next_event(line)
            hit = next((i for i in range(paragraph_end(lines, line) + 1, stop) if "</span>" in lines[i]), None)
            if hit is None:
                raise TagError(f"hadith_text: {opening}: no </span> ends its title; nothing written.")
            inline.setdefault(hit, []).append((lines[hit].index("</span>"), f"</{name}>"))
            continue
        end = c.title_end if c is not None and c.title_end is not None else paragraph_end(lines, line)
        if end >= next_event(line):
            raise TagError(f"hadith_text: {opening}: its title runs into what follows; nothing written.")
        closes.setdefault(end + 1, []).append(f"</{name}>")
    for u in units:
        mine = [u.line] + list(u.resumes)
        parts = [u.line] + [r for r in u.resumes if events[events.index(r) - 1] not in mine]
        for i, s in enumerate(parts):
            nxt = next((e for e in events if e > s and e not in mine), len(lines))
            end = nxt - 1
            while end > s and not lines[end].strip():
                end -= 1
            part = f' part="{i + 1}"' if i else ""
            opens.setdefault(s, []).append(f'<hadith n="{place(u)}"{part}>')
            closes.setdefault(end + 1, []).append("</hadith>")
    out: list[str] = []
    for i in range(len(lines) + 1):
        out += closes.get(i, []) + opens.get(i, [])
        if i < len(lines):
            x = lines[i]
            for col, t in sorted(inline.get(i, []), reverse=True):
                x = x[:col] + t + x[col:]
            out.append(x)
    tagged = "\n".join(out)
    if strip(tagged) != text:
        raise TagError("hadith_text: the tags would change the print; nothing written.")
    return tagged


def counts(text: str) -> dict[str, int]:
    """How many of each tag a tagged file holds."""
    c: dict[str, int] = {}
    for m in re.finditer(r"<(hadith|chapter|book)[\s>]", text):
        c[m.group(1)] = c.get(m.group(1), 0) + 1
    return c


def place_of(coll: str, keyed_by_number: bool):
    """n of a hadith's tag: the place in its key, as h01 makes it."""
    return (lambda u: u.num) if keyed_by_number else (lambda u: str(u.seq))


def tagged_from_parse(h01, coll: str, path: Path) -> tuple[str, str]:
    """(the print's file without tags, the same with the tags h01's parse gives)."""
    from collections import Counter
    outside: list[int] = []
    books, chapters, units = h01.parse_print(coll, path, Counter(), None, outside)
    text = strip(read(path))
    return text, tag(text, books, chapters, units, outside, place_of(coll, h01.keyed_by_number(coll)))


def check(h01, coll: str, path: Path) -> None:
    """Stop unless the file holds exactly the tags a fresh parse of its print gives."""
    _, want = tagged_from_parse(h01, coll, path)
    check_text(coll, path, want)


def check_parsed(coll: str, path: Path, books, chapters, units, outside: list[int], place) -> None:
    """check, from a parse already made (h01's run)."""
    check_text(coll, path, tag(strip(read(path)), books, chapters, units, outside, place))


def check_text(coll: str, path: Path, want: str) -> None:
    if read(path) != want:
        raise TagError(f"hadith_text: {coll}: the tags in {path.name} differ from a fresh parse of the print; "
                       "nothing written. Run hadith_text.py --write to see the counts.")


def main() -> int:
    import argparse
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import common
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true",
                    help="add the tags to a print file that has none (never replaces different tags)")
    ap.add_argument("--replace", action="store_true", help="with --write: replace tags that differ (the user's yes)")
    a = ap.parse_args()
    h01 = common.load_script("h01_hadith_import.py")
    for coll in PRINTS:
        path = print_path(coll)
        now = read(path)
        text, want = tagged_from_parse(h01, coll, path)
        if now == want:
            print(f"{coll}: tags as the print gives them {counts(want)}")
            continue
        if not a.write:
            raise TagError(f"hadith_text: {coll}: tags differ from a fresh parse ({counts(now)} -> {counts(want)}).")
        if now != text and not a.replace:
            raise TagError(f"hadith_text: {coll}: the file has other tags ({counts(now)}); --replace needs the user's yes.")
        path.write_text(want, encoding="utf-8", newline="")
        print(f"{coll}: tags written {counts(want)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
