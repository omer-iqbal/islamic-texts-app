"""17 - The pages of Pickthall's print of 1930: on which page each ayah starts (the user, 2026-12-30) and ends (2026-12-31).

"The Meaning of the Glorious Koran", Alfred A. Knopf, 1930; the scan that the user named:
https://archive.org/details/in.ernet.dli.2015.216140. The number printed on a page is the scan's leaf less 14.

The words a machine read from the scan are lined up with the words of our text (data/text/quran/, never changed).
An ayah starts where its first three words in a row stand. Where a machine read an ayah too badly for that, it is on
the page of the ayahs around it, or in SETTLED, read by eye. It ends on the page where it starts, unless the next one starts
on a later page: then where its last three words in a row stand, or in SETTLED_ENDS.

The print numbers some ayahs otherwise (1:2-7, 4:174-176, 6:74-165, 10:2-108, 18:19-108, 36:36-83, 38:2-88 stand one
number away); the words decide, so the page is that of our ayah's words, whatever its number there.

Reads
    data/raw/archive.org/pickthall-1930/    the scan's words, and where each leaf starts in them
    data/text/quran/en.pickthall-meaning-1930/
Writes
    data/text/quran-pages/en.pickthall-meaning-1930.csv     once (translation_pages.py); then 14_text.py

Usage (from the project root)
    python code/pipeline/17_pickthall_pages.py [--init | --ends]    --ends: adds the last pages to the file that is
                                                                     there; without either: only the counts
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from bisect import bisect_left
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import translation_pages  # noqa: E402

EDITION = "en.pickthall-meaning-1930"
RAW = common.RAW_DIR / "archive.org" / "pickthall-1930"
WORDS, LEAVES = "2015.216140.The-Meaning_hocr_searchtext.txt.gz", "2015.216140.The-Meaning_hocr_pageindex.json.gz"
SHA256 = {WORDS: "a26f52cc33042befb1e4afe231a011b90445fe72b3fc74b7813fd627d94946d8", LEAVES: "d5107c4ae673896b9a6e1fd8a3db724388c63861544ddc7e6d94174ec8a1cbe4"}
OFFSET = 14                     # the scan's leaf less the printed page: read on 599 leaves, never another
ANCHOR = 4                      # words in a row, found once in each text, that tie the two together

Key = tuple[int, int]
# The opening of a surah in one or two words, and two short ayahs at a page's end: the page, read in the scan's words
SETTLED: dict[Key, int] = {
    (2, 1): 24, (3, 1): 66, (20, 1): 317, (31, 1): 419, (32, 1): 423, (36, 1): 450, (40, 1): 481, (41, 1): 490,
    (42, 1): 496, (42, 2): 496, (43, 1): 502, (44, 1): 509, (45, 1): 513, (46, 1): 517, (55, 1): 556, (69, 1): 604,
    (80, 14): 634, (101, 1): 665, (101, 11): 665,
}
# read on the scan: the page after starts with the next ayah
SETTLED_ENDS: dict[Key, int] = {(3, 1): 66, (6, 155): 154, (7, 133): 170, (22, 76): 346, (44, 59): 512, (55, 13): 556}


def letters(text: str) -> list[str]:
    """The words of a text, each as its letters a-z."""
    return [w for w in (re.sub(r"[^a-z]", "", x.lower()) for x in text.split()) if w]


def anchors(a: list[str], b: list[str]) -> list[tuple[int, int]]:
    """(i, j) where the same ANCHOR words start in both, found once in each: the longest chain that runs forward in both."""
    places: list[dict[tuple, list[int]]] = []
    for words in (a, b):
        by: dict[tuple, list[int]] = defaultdict(list)
        for i in range(len(words) - ANCHOR + 1):
            by[tuple(words[i:i + ANCHOR])].append(i)
        places.append(by)
    pairs = sorted((v[0], places[1][k][0]) for k, v in places[0].items() if len(v) == 1 and len(places[1].get(k, ())) == 1)
    ends: list[int] = []            # of the chains found so far, by length: where the shortest one stands in b
    last: list[int] = []
    before: list[int | None] = []
    for n, (_, j) in enumerate(pairs):
        at = bisect_left(ends, j)
        ends[at:at + 1], last[at:at + 1] = [j], [n]
        before.append(last[at - 1] if at else None)
    chain, n = [], last[-1] if last else None
    while n is not None:
        chain.append(pairs[n])
        n = before[n]
    return chain[::-1]


def line_up(a: list[str], b: list[str]) -> dict[int, int]:
    """Each word of a that is found in b, in order: its place there."""
    out = {i + k: j + k for i, j in anchors(a, b) for k in range(ANCHOR)}
    ties = [(-1, -1), *sorted(out.items()), (len(a), len(b))]
    for (i, j), (i2, j2) in zip(ties, ties[1:]):
        if i2 - i > 1 and j2 - j > 1:
            for x, y, n in SequenceMatcher(None, a[i + 1:i2], b[j + 1:j2], autojunk=False).get_matching_blocks():
                out.update((i + 1 + x + k, j + 1 + y + k) for k in range(n))
    return out


def pages_of(ayahs: dict[Key, list[str]], leaves: list[list[str]], settled: dict[Key, int],
             counts: Counter) -> tuple[dict[Key, int], list[str]]:
    """The leaf less OFFSET on which each ayah starts, and what is wrong."""
    ours = [w for ws in ayahs.values() for w in ws]
    scan = [w for ws in leaves for w in ws]
    page = [leaf - OFFSET for leaf, ws in enumerate(leaves) for _ in ws]
    at = line_up(ours, scan)
    counts["words of the text"], counts["words found on the scan"] = len(ours), len(at)
    pages: dict[Key, int] = {}
    first, open_ = 0, []
    for k, ws in ayahs.items():
        runs = (i for i in range(first, first + len(ws) - 2) if i in at and at.get(i + 1) == at[i] + 1 and at.get(i + 2) == at[i] + 2)
        i = next(runs, None)
        # where its first word stands, counted back from the run
        if i is not None and at[i] >= i - first and page[at[i] - (i - first)] == page[at[i]]:
            pages[k] = page[at[i]]
            counts["ayahs by their own words"] += 1
        else:
            open_.append(k)
        first += len(ws)
    order, errors = list(ayahs), []
    if unknown := sorted(set(settled) - set(open_)):
        errors.append(f"SETTLED has {len(unknown)} ayahs that need no settling, first {unknown[0][0]}:{unknown[0][1]}")
    for k in open_:
        n = order.index(k)
        near = [next((pages[x] for x in side if x in pages and x not in open_), None) for side in (order[:n][::-1], order[n + 1:])]
        if k in settled:
            pages[k] = settled[k]
            counts["ayahs read by eye"] += 1
        elif near[0] is not None and near[0] == near[1]:
            pages[k] = near[0]
            counts["ayahs between two on one page"] += 1
        else:
            errors.append(f"{k[0]}:{k[1]}: its page is not settled: between {near[0]} and {near[1]}")
    pages = {k: pages[k] for k in order if k in pages}
    back = [k for before, k in zip(pages, list(pages)[1:]) if pages[k] < pages[before]]
    return pages, errors + [f"{s}:{a}: on a page before that of the ayah before it" for s, a in back]


def alike(a: str, b: str) -> bool:
    """Whether a machine may have read the one word for the other."""
    return a == b or min(len(a), len(b)) > 2 and SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.6


def last_words(parts: list[list[str]], scan: list[str]) -> list[tuple[int, int] | None]:
    """Where each part ends among the scan's words: the place of the last word of its last three in a row (all of a
    shorter part), or of one soon after that is like the part's own; and how many of the part's words come after it.
    None: not found."""
    at = line_up([w for ws in parts for w in ws], scan)
    out, first = [], 0
    for ws in parts:
        run, end = min(3, len(ws)), first + len(ws)
        i = next((i for i in range(end - 1, first + run - 2, -1)
                  if ws and i in at and all(at.get(i - n) == at[i] - n for n in range(run))), None)
        if i is not None:
            place, after = at[i], 0
            for w in ws[i + 1 - first:]:
                near = next((x for x in range(place + 1, min(place + after + 4, len(scan))) if alike(w, scan[x])), None)
                place, after = (place, after + 1) if near is None else (near, 0)
        out.append(None if i is None else (place, after))
        first = end
    return out


def ends_of(starts: dict[Key, int], found: list[tuple[int, int] | None], page: list[int], settled: dict[Key, int],
            counts: Counter) -> tuple[dict[Key, int], list[str]]:
    """The page on which each ayah of [starts] (in order: the page it starts on) ends, and what is wrong. [found]:
    last_words. [page]: of each word of the scan. The words after the last found can stand on it or on the next."""
    out, errors, keys = {}, [], list(starts)
    for n, k in enumerate(keys):
        low, high = starts[k], starts[keys[n + 1]] if n + 1 < len(keys) else page[-1]
        if k in settled:
            out[k] = settled[k]
            counts["ayahs whose end was read by eye"] += 1
            continue
        if low != high and found[n]:
            place, after = found[n]
            low, high = max(low, page[place]), min(high, page[min(place + after, len(page) - 1)])
            counts["ayahs whose end is by their last words"] += low == high
        if low == high:
            out[k] = low
        else:
            errors.append(f"{k[0]}:{k[1]}: where it ends is not settled: {low} to {high}")
    counts["ayahs that go on to a later page"] = sum(p > starts[k] for k, p in out.items())
    if unknown := set(settled) - set(starts):
        errors.append(f"SETTLED_ENDS has {len(unknown)} ayahs that the edition has not")
    return out, errors


def read_scan(raw: Path) -> list[list[str]]:
    """The words of each leaf."""
    text = gzip.decompress((raw / WORDS).read_bytes()).decode("utf-8")
    return [letters(text[start:end]) for start, end, *_ in json.loads(gzip.decompress((raw / LEAVES).read_bytes()))]


def run(root: Path = common.PROJECT_ROOT / "data" / "text", raw: Path = RAW, init: bool = False, add: bool = False) -> int:
    if wrong := [n for n, want in SHA256.items() if not (raw / n).exists() or common.sha256_of(raw / n) != want]:
        print(f"  FAIL not the files this script was written for: {', '.join(wrong)}")
        return 1
    text14 = common.load_script("14_text.py")
    ayahs = {}
    for path in sorted((root / "quran" / EDITION).glob("*.md")):
        for a in text14.read_surah(path.read_bytes().decode("utf-8"), int(path.stem))[0]:
            ayahs[(int(path.stem), a.ayah)] = letters(a.text)
    counts: Counter = Counter()
    leaves = read_scan(raw)
    pages, errors = pages_of(ayahs, leaves, SETTLED, counts)
    page = [leaf - OFFSET for leaf, ws in enumerate(leaves) for _ in ws]
    if not errors:
        found = last_words(list(ayahs.values()), [w for ws in leaves for w in ws])
        ends, errors = ends_of(pages, found, page, SETTLED_ENDS, counts)
    for what, n in counts.items():
        print(f"  {n:>7,} {what}")
    for e in errors[:50]:
        print(f"  FAIL {e}")
    if errors:
        return 1
    print(f"  pages {min(pages.values())} to {max(ends.values())}")
    pages = {k: translation_pages.Span(p, ends[k]) for k, p in pages.items()}
    if init:
        print(f"  {translation_pages.FOLDER}/{EDITION}.csv: {translation_pages.write_new(root, EDITION, pages)}")
    elif (root / translation_pages.FOLDER / f"{EDITION}.csv").exists():
        print(f"  {translation_pages.FOLDER}/{EDITION}.csv: {translation_pages.add_ends(root, EDITION, pages, add)}")
    return 0


if __name__ == "__main__":
    common.utf8_console()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--init", action="store_true", help="write the pages, if the edition has none")
    parser.add_argument("--ends", action="store_true", help="add the pages on which the ayahs end to the file that is there")
    args = parser.parse_args()
    sys.exit(run(init=args.init, add=args.ends))
