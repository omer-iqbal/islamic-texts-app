"""18 - The pages of the notes in Yusuf Ali's print of 1938: on which page each note starts (the user, 2026-12-30).

The scan is https://archive.org/details/TheHolyQuranAbdullahYusufAli1938. The words a machine read from it have no page
breaks, so two things place a page among them:

    the page's verses       the typed copy of 1934 says which words stand on each page; the 1938 print has the same pages
    the page's number       where the machine read it, on a line of its own at the top of the page

The notes stand below the verses, so a note starts on the last page that begins before the note's first words. Where no
page break is known near enough, or the machine read the note too badly, it is on the page of the notes around it, or in
SETTLED, read by eye. Every note ends on the page where it starts (2026-12-31): of the 1,601 that have the next note on a
later page, the last words of 1,516 stand at the end of their own page, and the other 85 were read, none of them going on.

Reads
    data/raw/archive.org/yusuf-ali-1938/     the scan's words
    data/raw/sacred-texts/yusuf-ali-1934/    the typed copy of 1934
    data/text/quran/en.yusuf-ali-commentary-1938/
Writes
    data/text/quran-note-pages/en.yusuf-ali-commentary-1938.csv     once (translation_pages.py); then 14_text.py

Usage (from the project root)
    python code/pipeline/18_yusuf_ali_note_pages.py [--init]     without --init: only the counts
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from bisect import bisect_left, bisect_right
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import translation_pages  # noqa: E402

p17 = common.load_script("17_pickthall_pages.py")

EDITION = "en.yusuf-ali-commentary-1938"
SCAN = common.RAW_DIR / "archive.org" / "yusuf-ali-1938" / "yusuf-ali-1938_djvu.txt"
TYPED = common.RAW_DIR / "sacred-texts" / "yusuf-ali-1934"
PAGE = re.compile(r'<a name="page_(\d+)">.*?</a>', re.S | re.I)
NOT_TEXT = re.compile(r'<h\d\b.*?</h\d>|<span class="margnote">.*?</span>|<[^>]*>', re.S | re.I)
MARKUP = re.compile(r"<[^>]*>|\[\^[^\]]*\]")
START = 15      # a note's place is told by three words in a row among its first so many

NoteKey = translation_pages.NoteKey
# Read by eye: on the scan's pages, or in the headings among its words. Leaf n of the scan is page n - 61
SETTLED: dict[str, int] = {
    "168": 65, "257": 90, "268": 94, "762": 259, "832": 281, "833": 281, "852-A": 295, "1139": 391, "1379": 480, "1380": 480,
    "1430": 494, "1444": 498, **{str(n): 726 for n in range(2320, 2325)}, "2585": 802, "2754": 844,
    **{str(n): 939 for n in range(3110, 3115)}, "3576": 1068, "3577": 1068, "3578": 1068, "3868": 1150, "4111": 1207, "4192": 1226,
    "4601": 1322, "4602": 1322, "4603": 1322, "4658": 1335, "4687": 1342, "4792": 1370, "4834": 1382, "5185": 1474, "5213": 1480,
    "5272": 1495, "5273": 1495, "5494": 1559, "5498": 1559, **{str(n): 1594 for n in range(5630, 5635)},
    **{str(n): 1603 for n in range(5669, 5675)}, "5776": 1638, "5777": 1638, "5834": 1656, "5900": 1674, "6060": 1715, "6156": 1743,
    "6269": 1790,
}


def typed_pages(files: list[str]) -> list[tuple[int, list[str]]]:
    """Each page of the typed copy and the words of the verses on it."""
    out = []
    for text in files:
        marks = list(PAGE.finditer(text))
        for m, after in zip(marks, [*marks[1:], None]):
            part = text[m.end():after.start() if after else len(text)]
            if after is None:
                part = re.split(r"<[^>]*filenav|<center", part)[0]
            out.append((int(m[1]), p17.letters(html.unescape(NOT_TEXT.sub(" ", part)))))
    return out


def in_order(marks: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """The longest run of (place, page) in which the pages grow with the places."""
    marks = sorted(set(marks), key=lambda x: (x[0], -x[1]))
    ends: list[int] = []
    last: list[int] = []
    before: list[int | None] = []
    for n, (_, page) in enumerate(marks):
        at = bisect_left(ends, page)
        ends[at:at + 1], last[at:at + 1] = [page], [n]
        before.append(last[at - 1] if at else None)
    out, n = [], last[-1] if last else None
    while n is not None:
        out.append(marks[n])
        n = before[n]
    return out[::-1]


def starts_of(parts: list[list[str]], scan: list[str], near: int) -> list[int | None]:
    """Where each part begins among the scan's words: by three words in a row (all of a shorter part) among its first
    [near]; None: not found."""
    at = p17.line_up([w for ws in parts for w in ws], scan)
    out, first = [], 0
    for ws in parts:
        run = min(3, len(ws))
        k = next((k for k in range(first, first + min(near, len(ws)) - run + 1)
                  if ws and k in at and all(at.get(k + n) == at[k] + n for n in range(run))), None)
        out.append(None if k is None else max(at[k] - (k - first), 0))
        first += len(ws)
    return out


def place(notes: dict[str, list[str]], verse_page: dict[str, int], typed: list[tuple[int, list[str]]], lines: list[str],
          settled: dict[str, int], counts: Counter) -> tuple[dict[str, int], list[str]]:
    """The page on which each note (its number: its words) starts, and what is wrong. [verse_page]: where its verse does."""
    scan, first = [], []        # the scan's words; the place of each line's first word among them
    for line in lines:
        first.append(len(scan))
        scan += p17.letters(line)
    pages = [p for p, _ in typed]
    lowest, highest = min(pages), max(pages)
    verses = [(at, p) for (p, _), at in zip(typed, starts_of([ws for _, ws in typed], scan, 40)) if at is not None]
    printed = [(first[i], int(m[1])) for i, line in enumerate(lines)
               if (m := re.fullmatch(r"\W*(\d{2,4})\W*", line)) and lowest <= int(m[1]) <= highest]
    # a printed number counts where it stands between the verses of the pages around it
    verses = in_order(verses)
    where, which = [x for x, _ in verses], [p for _, p in verses]
    fits = []
    for at, p in printed:
        n = bisect_left(where, at)
        if (n == 0 or which[n - 1] < p) and (n == len(where) or p <= which[n]):
            fits.append((at, p))
    # of a page's number and its first verse, the one that comes first is its top
    top: dict[int, int] = {}
    for at, p in in_order(fits):
        top[p] = at
    for at, p in verses:
        top[p] = min(at, top.get(p, at))
    marks = in_order([(at, p) for p, at in top.items()])
    counts["pages placed on the scan"] = len(marks)
    where, which = [x for x, _ in marks], [p for _, p in marks]

    starts = starts_of(list(notes.values()), scan, START)
    known_at = [at for at in starts if at is not None]
    if known_at != sorted(known_at):
        return {}, ["the notes are not in the scan's order"]
    # a note that the machine read too badly: its number, where it opens a line between the notes around it
    for i, number in enumerate(notes):
        if starts[i] is None:
            after = next((x for x in reversed(starts[:i]) if x is not None), 0)
            before = next((x for x in starts[i + 1:] if x is not None), len(scan))
            opens = re.compile(rf"\W*{number.split('-')[0]}\s*[.,]")
            here = [first[n] for n in range(bisect_right(first, after), bisect_left(first, before)) if opens.match(lines[n])]
            if len(here) == 1 and "-" not in number:
                starts[i] = here[0]
                counts["notes found by their number"] += 1

    out: dict[str, int] = {}
    between: dict[str, tuple[int, int]] = {}
    for number, at in zip(notes, starts):
        if at is None:
            continue
        n = bisect_right(where, at) - 1
        low = max(which[n] if n >= 0 else lowest, verse_page[number])
        high = which[n + 1] - 1 if n + 1 < len(which) else highest
        if low == high:
            out[number] = low
            counts["notes by the scan"] += 1
        elif low < high:
            between[number] = (low, high)       # one that seems to stand before its verse was found at a wrong place
    if unknown := sorted(set(settled) - set(notes)):
        return {}, [f"SETTLED has {len(unknown)} notes that the edition has not, first {unknown[0]}"]
    for number, page in settled.items():
        counts["notes read by eye"] += 1
        counts["of them, placed otherwise by the scan"] += number in out and out[number] != page
        out[number] = page
    errors, order = [], list(notes)
    known = {n: out[n] for n in order if n in out}
    for i, number in enumerate(order):
        if number in known:
            continue
        low, high = between.get(number, (verse_page[number], highest))
        low = max(low, next((known[x] for x in reversed(order[:i]) if x in known), lowest))
        high = min(high, next((known[x] for x in order[i + 1:] if x in known), highest))
        if low == high:
            out[number] = low
            counts["notes between two on one page"] += 1
        else:
            errors.append(f"note {number}: its page is not settled: {low} to {high}")
    return {n: out[n] for n in order if n in out}, errors


def check(pages: dict[NoteKey, int], verses: dict[tuple[int, int], int]) -> list[str]:
    """A note is on the page of the note before it or later, and on the page where its verse starts or soon after."""
    errors, last = [], 0
    for (s, a, no), page in pages.items():
        if page < last:
            errors.append(f"{s}:{a} note {no}: on page {page}, before that of the note before it, {last}")
        elif not 0 <= page - verses[(s, a)] <= 1 and no not in SETTLED:
            errors.append(f"{s}:{a} note {no}: on page {page}, but its verse starts on {verses[(s, a)]}")
        last = page
    return errors


def run(root: Path = common.PROJECT_ROOT / "data" / "text", init: bool = False) -> int:
    text14 = common.load_script("14_text.py")
    notes: dict[NoteKey, list[str]] = {}
    for path in sorted((root / "quran" / EDITION).glob("*.md")):
        for a in text14.read_surah(path.read_bytes().decode("utf-8"), int(path.stem))[0]:
            for number, text in a.notes:
                notes[(int(path.stem), a.ayah, number)] = p17.letters(MARKUP.sub("", text))
    numbers = {k[2]: k for k in notes}
    if len(numbers) != len(notes):
        print("  FAIL a note's number is used twice")
        return 1
    counts: Counter = Counter()
    typed = typed_pages([p.read_text(encoding="utf-8", errors="replace") for p in sorted(TYPED.glob("*.htm"))])
    verses = translation_pages.starts(translation_pages.read(root / translation_pages.FOLDER / f"{EDITION}.csv")[0])
    found, errors = place({k[2]: ws for k, ws in notes.items()}, {k[2]: verses[k[:2]] for k in notes}, typed, SCAN.read_text(encoding="utf-8").split("\n"), SETTLED, counts)
    pages = {numbers[n]: p for n, p in found.items()}
    errors += check(pages, verses)
    for what, n in counts.items():
        print(f"  {n:>7,} {what}")
    for e in errors[:150]:
        print(f"  FAIL {e}")
    if errors:
        print(f"  FAIL {len(errors)} in all")
        return 1
    print(f"  {len(pages):,} notes, pages {min(pages.values())} to {max(pages.values())}")
    if init:
        print(f"  {translation_pages.NOTE_FOLDER}/{EDITION}.csv: {translation_pages.write_new_notes(root, EDITION, {k: translation_pages.Span(p, p) for k, p in pages.items()})}")
    return 0


if __name__ == "__main__":
    common.utf8_console()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--init", action="store_true", help="write the pages, if the edition has none")
    sys.exit(run(init=parser.parse_args().init))
