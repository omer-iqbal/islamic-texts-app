"""hadith_book_titles - where each book's title is in a collection's Shamela copy (the user, 2026-12-27).

A collection shown from its Shamela 4 copy (hadith_copy_read) takes its books' Arabic titles from the copy.
The copy's <book n=".."> tags are the print's divisions in the print's order (hadith_copy_tags puts them where
the OpenITI copy has them), but in Bukhari and the Sunan our books are sunnah.com's (h01): a book is named
after the division at its start (h01.division_book_names), so a division's place is not its book's number.
Ibn Majah's divisions start at 1 and its books at 0; Abu Dawud has 50 divisions for 43 books, al-Nasa'i 53 for
51, Tirmidhi 51 for 49. Taken by number, the titles ran one or more books late from where the two part, and
the English names (sunnah.com's, by book) no longer matched them (the user, 2026-12-27; issue 110). Bukhari's
copy has no book headings in its text; its table of contents (toc.csv) gives them for some books.

This script decides, once, where each book's title is and writes it beside the copy, to shamela4/books.csv
(book_no, tag, toc):

- tag: the copy's <book n> of the division the OpenITI copy names the book after: the division whose title
  is books.csv's title, vowel marks and spelling of alif, ya and ta marbuta aside (where two have it, the
  one with the book's own number);
- toc (Bukhari): the copy's contents entry (toc.csv id) at the book's start, where books.csv's title is the
  heading of a chapter (bab) or a group of chapters (abwab), not of a book: the last top-level entry headed
  kitab or abwab between the previous book's last page and the book's first chapter's page;
- neither: books.csv's own title stays (a book named after a chapter, or one the contents give nothing for).

hadith_db.py copies each title from where this file says, and checks that it lists every book.

    python code/pipeline/hadith_book_titles.py [--only bukhari,abudawud] [--replace]

--replace: write over a different file (the user's yes).
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_copy_read as hr  # noqa: E402
import hadith_text as ht  # noqa: E402

COLUMNS = ["book_no", "tag", "toc"]
NAME = "books.csv"                        # in the copy's folder (hadith_copy.print_dir)
_MARKS = re.compile("[\u064b-\u0652\u0670\u0640\u06df\u06e0\u06e1]")
_KITAB, _ABWAB, _BAB = "\u0643\u062a\u0627\u0628", "\u0627\u0628\u0648\u0627\u0628", "\u0628\u0627\u0628"


def norm(s: str) -> str:
    """A title for comparing: no vowel marks or tatweel, one form of alif, ya and ta marbuta, letters only."""
    s = re.sub("[\u0623\u0625\u0622\u0671]", "\u0627", _MARKS.sub("", s))
    s = s.replace("\u0649", "\u064a").replace("\u0629", "\u0647")
    return " ".join(re.sub(r"[^\u0621-\u064a ]", " ", s).split())


def first_word(title: str) -> str:
    w = norm(title).split()
    return w[0] if w else ""


def division_of(title: str, book_no: int, divisions: dict[int, str]) -> int | None:
    """The division (its n) a book of this title is named after: the one with the same title; of two, the one
    numbered as the book; None where none has it or two do and neither is."""
    hits = [n for n, t in divisions.items() if norm(t) == norm(title)]
    if book_no in hits:
        return book_no
    return hits[0] if len(hits) == 1 else None


def toc_entry(title: str, after: tuple[int, int], at: tuple[int, int],
              top: list[tuple[tuple[int, int], int, str]]) -> int | None:
    """Bukhari: the contents entry (its id) to name a book whose books.csv [title] heads a chapter or a group
    of chapters: the last of [top] (page, id, title), the top-level entries with a title in the contents'
    order, headed kitab or abwab, on a page from [after] (the previous book's last) to [at] (its first
    chapter's); None where its title is a book's heading already, or the contents have none there."""
    if first_word(title) not in (_BAB, _ABWAB):
        return None
    hits = [i for page, i, t in top if after <= page <= at and first_word(t) in (_KITAB, _ABWAB)]
    return hits[-1] if hits else None


def read_toc(path: Path) -> list[tuple[tuple[int, int], int, str]]:
    """The contents' top-level entries with a title: (volume, page), id and title, in its order."""
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    ids = {r["id"] for r in rows}
    out = []
    for r in rows:
        v, _, p = r["page"].partition(":")
        if r["parent"] not in ids and r["title"].strip() and v.isdigit() and p.isdigit():
            out.append(((int(v), int(p)), int(r["id"]), r["title"]))
    return out


def decide(coll: str, h01, root: Path = ht.HADITH_DIR, st: Counter | None = None) -> list[list[str]]:
    """books.csv's rows for [coll], whose copy is tagged (hadith_copy_read.copy_files)."""
    st = st if st is not None else Counter()
    files = hr.copy_files(coll, root)
    if files is None:
        raise SystemExit(f"hadith_book_titles: {coll} has no tagged Shamela copy.")
    copy_books, copy_chapters, units = hr.read(coll, files, Counter())
    tags = {b.book_no for b in copy_books}
    d = ht.links_dir(coll, root)
    books = ht.read_csv(d / "books.csv", ht.LINKS["books.csv"])
    out = []
    if tags:
        divisions = {b.book_no: b.title for b in h01.parse_print(coll, ht.print_path(coll, root), Counter())[0]}
        for r in books:
            n = division_of(r["title"], int(r["book_no"]), divisions)
            if n is not None and n not in tags:
                raise SystemExit(f"hadith_book_titles: {coll}: the copy has no <book n=\"{n}\">.")
            st[f"{coll}: books named after a division" if n is not None else f"{coll}: books.csv's title"] += 1
            out.append([r["book_no"], "" if n is None else str(n), ""])
        return out
    # no book headings in the copy's text (Bukhari): its contents
    top = read_toc(hc.print_dir(coll, root) / "toc.csv")
    chapters = ht.read_csv(d / "chapters.csv", ht.LINKS["chapters.csv"])
    chapter_book = {int(r["chapter_no"]): int(r["book_no"]) for r in chapters}
    hadith_book = {r["key"]: int(r["book_no"]) for r in ht.read_csv(d / "hadith.csv", ht.LINKS["hadith.csv"])}
    first: dict[int, tuple[int, int]] = {}
    for c in copy_chapters:
        if c.page is not None and c.vol is not None:
            first.setdefault(chapter_book[c.chapter_no], (c.vol, c.page))
    last: dict[int, tuple[int, int]] = {}
    for u in units:
        k = hadith_book.get(f"{coll}:{u.n}")
        if k is not None and u.page is not None and u.vol is not None:
            last[k] = max(last.get(k, (0, 0)), (u.vol, u.page))
    after = (0, 0)
    for r in books:
        k = int(r["book_no"])
        i = toc_entry(r["title"], after, first[k], top) if k in first else None
        st[f"{coll}: books named from the contents" if i is not None else f"{coll}: books.csv's title"] += 1
        out.append([r["book_no"], "", "" if i is None else str(i)])
        after = last.get(k, after)
    return out


def main(argv: list[str] | None = None) -> int:
    common.utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", default="", help="collections, comma-separated")
    ap.add_argument("--replace", action="store_true", help="write over a different file (the user's yes)")
    args = ap.parse_args(argv)
    h01 = common.load_script("h01_hadith_import.py")
    st: Counter = Counter()
    for coll in [c for c in h01.COLLECTIONS if not args.only or c in args.only.split(",")]:
        if hr.copy_files(coll) is None:
            continue
        rows = decide(coll, h01, st=st)
        path = hc.print_dir(coll) / NAME
        st[f"{coll}: {NAME} " + ht.write_once(path, ht.csv_text(COLUMNS, rows), args.replace)] += 1
    for k in sorted(st):
        print(f"{k}: {st[k]:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
