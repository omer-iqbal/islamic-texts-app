"""hc_chapters - Each heading record of a hadith commentary linked to our book or chapter.

The user (2026-12-21): links and markup may be added, the text never changes, and everything goes
in data/text/ so that the database can be dropped and rebuilt from it with no other processing.
So this script writes its links to a file beside the text, chapters.csv, and hc_db.py only copies
it.

A heading record (place head:V:P) is one of the copy's own headings and what follows it up to the
next record: a kitab (one of our books) or a bab (one of our chapters), sometimes another heading.
The copy gives no number of ours, so each heading is matched, in the book's order:

1. Books: the headings whose title starts with the word kitab, aligned in order with our books.
   Where most of our books are titled "abwab ..." (Tirmidhi), headings starting with abwab count
   as book headings too, their title words all kept.
   A book of ours left without one (some are titled "bab ..." or "abwab ...") takes the first other
   heading between the headings of the books around it whose title words are all the book's and
   whose hadith after it are in that book.
2. Chapters: within each matched book, its other headings aligned in order with that book's
   chapters. Headings before the first matched kitab go with the first book.

Evidence for a pair (heading, our book or chapter):
    title_dice  how far the heading's title words and our title's agree (Dice on the sets of folded
                words, the first word, kitab or bab, left out; two bare "bab" agree fully)
    hadith      agree: the first hadith record after the heading (before the next heading) is in
                that chapter (for a book: the next hadith record before the next kitab is in it);
                differ: it is in another; none: no hadith record follows
A heading tag that shares its line with a hadith's number is inside that hadith's record
(links.csv: merged_into); it is matched too, just before that record, and its row names the
record that holds it.

The user's own links: books-decided.csv beside the text (place, book_no, decided_by,
decided_on, note) names headings the user has linked to a book by hand, where the rules above do
not (2026-12-22: al-Zurqani's bracketed headings for Malik's books 48, 49, 50 and 54, worded
otherwise than ours). They are applied after step 1's kitab headings and checked: the place is a
heading, the book is ours and has no heading yet, and the heading lies between the headings of
the books around it. title_dice and hadith are still computed and written as for any row.

A pair may be linked only if title_dice >= TITLE_AGREES or hadith is agree. The alignment keeps
the order and takes the pairs with the most evidence (title_dice, plus 1 when hadith agrees).

Usage (from the project root, after hc_import.py)
    python code/pipeline/hc_chapters.py --edition fath-al-bari:salafiyya-1380 [--replace]

Reads, if it is there
    data/text/hadith-commentary/<book>/<edition>/books-decided.csv   the user's links (above)

Writes
    data/text/hadith-commentary/<book>/<edition>/chapters.csv   place, record (the record that
        holds the heading: the place itself, or the record it is merged into), collection, book_no,
        chapter_no (empty for a book), title_dice, hadith: one row per heading linked. A different
        file already there stops the script unless --replace (the user's yes).
    output/reports/hc_chapters-<book>-<edition>.md, .json       counts and places only, never text
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402
from hc_db import edition_files  # noqa: E402
from hc_import import edition_dir, read_records, rel  # noqa: E402
from hc_place import same_word, tokens_of  # noqa: E402

VERSION = "0.5"
FIELDS = ["place", "record", "collection", "book_no", "chapter_no", "title_dice", "hadith"]
TITLE_AGREES = 0.5
TITLE_OPEN = re.compile(r"<span data-type=['\"]title['\"][^>]*>")
KITAB = chr(0x643) + chr(0x62A) + chr(0x627) + chr(0x628)
BAB = chr(0x628) + chr(0x627) + chr(0x628)
ABWAB = chr(0x623) + chr(0x628) + chr(0x648) + chr(0x627) + chr(0x628)


def words(s: str) -> list[str]:
    return [same_word(f) for f, _ in tokens_of(s)]


FIRST = {"kitab": words(KITAB)[0], "bab": words(BAB)[0]}


def title_tags(text: str) -> list[tuple[str, str]]:
    """(the whole tag, its title) for each title tag of a record's text, in order:
      - a tag closed before the next title tag ends at its </span>;
      - one that is not, with words after it on its line, ends at the end of that line (al-Minhaj's
        copy leaves some open until past the next record's start);
      - one alone on its line holds the next tag (the Fath, 5:29): it ends at the first </span>."""
    opens = list(TITLE_OPEN.finditer(text))
    out = []
    for n, m in enumerate(opens):
        stop = opens[n + 1].start() if n + 1 < len(opens) else len(text)
        end = text.find("</span>", m.end(), stop)
        eol = text.find("\n", m.end(), stop)
        eol = stop if eol < 0 else eol
        if end < 0 and not text[m.end():eol].strip():
            end = text.find("</span>", m.end())
        if end >= 0:
            out.append((text[m.start():end + len("</span>")], text[m.end():end]))
        else:
            out.append((text[m.start():eol], text[m.end():eol]))
    return out


# ---------------------------------------------------------------- matching (tested)

def kind_and_title(ws: list[str], book_first: tuple[str, ...] = ()) -> tuple[str, frozenset[str]]:
    """('kitab' | 'bab' | 'other', the title's words without that first word). A title whose first
    word is in book_first (the collection's own word for a book, e.g. abwab in Tirmidhi) is a book
    heading too: kind 'kitab', its words all kept."""
    if ws[:1] and ws[0] in book_first:
        return "kitab", frozenset(ws)
    for k, w in FIRST.items():
        if ws[:1] == [w]:
            return k, frozenset(ws[1:])
    return "other", frozenset(ws)


def dice(a: frozenset[str], b: frozenset[str]) -> float:
    if not a and not b:
        return 1.0
    return 2 * len(a & b) / (len(a) + len(b))


def align(n: int, m: int, score) -> list[tuple[int, int]]:
    """The order-keeping pairs (i, j) with the highest total score; score(i, j) is None where a
    pair is not allowed."""
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        row, prev = dp[i], dp[i - 1]
        for j in range(1, m + 1):
            s = score(i - 1, j - 1)
            best = max(prev[j], row[j - 1])
            if s is not None and prev[j - 1] + s > best:
                best = prev[j - 1] + s
            row[j] = best
    pairs, i, j = [], n, m
    while i and j:
        s = score(i - 1, j - 1)
        if s is not None and dp[i][j] == dp[i - 1][j - 1] + s:
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif dp[i][j] == dp[i - 1][j]:
            i -= 1
        else:
            j -= 1
    return pairs[::-1]


def evidence(d: float, after, target) -> tuple[float | None, str]:
    """(score or None, hadith) for a heading against one of our books or chapters."""
    hadith = "none" if after is None else ("agree" if after == target else "differ")
    if d < TITLE_AGREES and hadith != "agree":
        return None, hadith
    return d + (1.0 if hadith == "agree" else 0.0), hadith


def match(heads: list[dict], books: list[tuple[int, frozenset[str]]],
          chapters: dict[int, list[tuple[int, frozenset[str]]]], decided: dict[str, int] | None = None) -> list[dict]:
    """heads: in the book's order, each {place, kind, title, book_after, chapter_after}. books: (book_no,
    title words) in order; chapters: book_no -> (chapter_no, title words) in order; decided: the
    user's links, heading place -> book_no. One row per heading linked."""
    kitabs = [h for h in heads if h["kind"] == "kitab"]

    def book_score(i, j):
        return evidence(dice(kitabs[i]["title"], books[j][1]), kitabs[i]["book_after"], books[j][0])[0]
    rows = []
    book_of: dict[str, int] = {}
    for i, j in align(len(kitabs), len(books), book_score):
        h, (b, t) = kitabs[i], books[j]
        d = dice(h["title"], t)
        rows.append({"place": h["place"], "book_no": b, "chapter_no": None, "title_dice": d,
                     "hadith": evidence(d, h["book_after"], b)[1]})
        book_of[h["place"]] = b
    pos = {h["place"]: k for k, h in enumerate(heads)}
    index = {b: j for j, (b, _t) in enumerate(books)}
    by_place = {h["place"]: h for h in heads}
    for place, b in (decided or {}).items():
        if place not in by_place or b not in index:
            raise SystemExit(f"books-decided.csv: {place} is not a heading, or book {b} is not ours")
        if b in book_of.values() or place in book_of:
            raise SystemExit(f"books-decided.csv: book {b} or heading {place} is linked already")
        j = index[b]
        placed = [(pos[p], index[bb]) for p, bb in book_of.items()]
        if any(k > pos[place] for k, jj in placed if jj < j) or any(k < pos[place] for k, jj in placed if jj > j):
            raise SystemExit(f"books-decided.csv: {place} is not between the headings of the books around book {b}")
        h = by_place[place]
        d = dice(h["title"], books[j][1])
        rows.append({"place": place, "book_no": b, "chapter_no": None, "title_dice": d,
                     "hadith": evidence(d, h["book_after"], b)[1]})
        book_of[place] = b
    # A book of ours with no kitab heading may be titled otherwise ("bab ...", "abwab ...", as
    # Abu Dawud's books 7, 24 and 30). It takes the first other heading between the headings of the
    # books around it whose title words are the book's and whose hadith after it are in that book.
    for j, (b, t) in enumerate(books):
        if b in book_of.values() or not t:
            continue
        placed = [(pos[p], index[bb]) for p, bb in book_of.items()]
        lo = max((k for k, jj in placed if jj < j), default=-1)
        hi = min((k for k, jj in placed if jj > j), default=len(heads))
        h = next((h for h in heads[lo + 1:hi] if h["kind"] != "kitab" and h["title"] and dice(h["title"], t) == 1.0
                  and h["book_after"] == b), None)
        if h:
            rows.append({"place": h["place"], "book_no": b, "chapter_no": None, "title_dice": 1.0, "hadith": "agree"})
            book_of[h["place"]] = b
    segments: dict[int, list[dict]] = {}
    current = books[0][0] if books else None
    for h in heads:
        if h["place"] in book_of:
            current = book_of[h["place"]]
        elif h["kind"] != "kitab" and current is not None:
            segments.setdefault(current, []).append(h)
    for b, hs in segments.items():
        cs = chapters.get(b, [])

        def ch_score(i, j):
            return evidence(dice(hs[i]["title"], cs[j][1]), hs[i]["chapter_after"], cs[j][0])[0]
        for i, j in align(len(hs), len(cs), ch_score):
            h, (c, t) = hs[i], cs[j]
            d = dice(h["title"], t)
            rows.append({"place": h["place"], "book_no": b, "chapter_no": c, "title_dice": d,
                         "hadith": evidence(d, h["chapter_after"], c)[1]})
    order = {h["place"]: k for k, h in enumerate(heads)}
    return sorted(rows, key=lambda r: order[r["place"]])


def headings(records: list[tuple[str, str]], hadith_of: dict[str, str],
             where: dict[str, tuple[int, int]], book_first: tuple[str, ...] = ()) -> list[dict]:
    """The heading records with their kind, title words, and where the hadith after them are.
    records: (place, text) in order; hadith_of: place -> hadith key; where: hadith key ->
    (book_no, chapter_no).
        chapter_after  the chapter of the first hadith record before the next heading or volume
        book_after     the book of the first hadith record before the next kitab heading"""
    info = []
    for place, text in records:
        if place.startswith("head:"):
            tags = title_tags(text)
            info.append(("head",) + kind_and_title(words(tags[0][1]) if tags else [], book_first))
        else:
            info.append(("vol" if place.startswith("vol:") else "rec", None, None))
    out = []
    for k, (place, _text) in enumerate(records):
        if info[k][0] != "head":
            continue
        chapter_after = book_after = None
        for q in range(k + 1, len(records)):
            if info[q][0] != "rec":
                break
            hk = hadith_of.get(records[q][0])
            if hk in where:
                chapter_after = where[hk][1]
                break
        for q in range(k + 1, len(records)):
            if info[q][0] == "head" and info[q][1] == "kitab":
                break
            hk = hadith_of.get(records[q][0])
            if hk in where:
                book_after = where[hk][0]
                break
        out.append({"place": place, "kind": info[k][1], "title": info[k][2], "book_after": book_after,
                    "chapter_after": chapter_after})
    return out


def with_merged(records: list[tuple[str, str]], links: list[dict]) -> list[tuple[str, str, str]]:
    """(place, text, record) in order: each record, and before it each heading tag merged into it,
    with its title tag as text (the record's n-th title tag for its n-th merged heading)."""
    merged: dict[str, list[str]] = {}
    for r in links:
        if r["merged_into"] and r["place"].startswith("head:"):
            merged.setdefault(r["merged_into"], []).append(r["place"])
    out = []
    for place, text in records:
        spans = [tag for tag, _title in title_tags(text)]
        for n, h in enumerate(merged.get(place, [])):
            out.append((h, spans[n] if n < len(spans) else "", place))
        out.append((place, text, place))
    return out


def book_words(book_titles: list[tuple[int, str]]) -> tuple[str, ...]:
    """The collection's own word for a book, when most of our books' titles start with abwab
    (Tirmidhi: all 49) rather than kitab: headings that start with it are book headings too."""
    abwab = words(ABWAB)[0]
    firsts = [words(t)[:1] for _b, t in book_titles]
    return (abwab,) if sum(f == [abwab] for f in firsts) * 2 > len(firsts) else ()


DECIDED_FIELDS = ["place", "book_no", "decided_by", "decided_on", "note"]


def read_decided(path: Path) -> dict[str, int]:
    """The user's links in books-decided.csv, place -> book_no; none if there is no file."""
    if not path.exists():
        return {}
    rows = list(csv.DictReader(io.StringIO(path.read_bytes().decode("utf-8"))))
    if rows and list(rows[0].keys()) != DECIDED_FIELDS:
        raise SystemExit(f"{rel(path)}: columns are not {DECIDED_FIELDS}")
    if any(not r["decided_by"] or not r["decided_on"] for r in rows):
        raise SystemExit(f"{rel(path)}: every row needs decided_by and decided_on")
    return {r["place"]: int(r["book_no"]) for r in rows}


def csv_text(collection: str, rows: list[dict]) -> bytes:
    out = io.StringIO()
    w = csv.DictWriter(out, FIELDS, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({"place": r["place"], "record": r["record"], "collection": collection, "book_no": r["book_no"],
                    "chapter_no": "" if r["chapter_no"] is None else r["chapter_no"],
                    "title_dice": f"{r['title_dice']:.2f}", "hadith": r["hadith"]})
    return out.getvalue().encode("utf-8")


# ---------------------------------------------------------------- run

def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--edition", required=True, help="book:edition, e.g. fath-al-bari:salafiyya-1380")
    ap.add_argument("--replace", action="store_true", help="overwrite a different chapters.csv (user's yes)")
    args = ap.parse_args(argv)
    folder = edition_dir(args.edition)
    eds = {r["edition_id"]: r for r in csv.DictReader(io.StringIO(
        (folder.parents[1] / "editions.csv").read_bytes().decode("utf-8")))}
    coll = eds[args.edition]["collection"]
    files, _editors, links = edition_files(folder)
    expanded = with_merged([r for _, c in files for r in read_records(c)], links)
    records = [(p, t) for p, t, _ in expanded]
    record_of = {p: rec for p, _, rec in expanded}
    hadith_of = {r["place"]: r["hadith_key"] for r in links if not r["merged_into"] and r["hadith_key"]}
    con = sqlite3.connect(CONTENT_DB)
    try:
        where = {k: (b, c) for k, b, c in con.execute(
            "SELECT key, book_no, chapter_no FROM hadith WHERE collection = ?", (coll,))}
        book_titles = list(con.execute(
            "SELECT book_no, title_ar FROM hadith_book WHERE collection = ? ORDER BY book_no", (coll,)))
        books = [(b, kind_and_title(words(t))[1]) for b, t in book_titles]
        chapters: dict[int, list] = {}
        for c, b, t in con.execute("SELECT chapter_no, book_no, title_ar FROM hadith_chapter WHERE collection = ? "
                                   "ORDER BY chapter_no", (coll,)):
            chapters.setdefault(b, []).append((c, kind_and_title(words(t))[1]))
    finally:
        con.close()
    heads = headings(records, hadith_of, where, book_words(book_titles))
    decided = read_decided(folder / "books-decided.csv")
    rows = [{**r, "record": record_of[r["place"]]} for r in match(heads, books, chapters, decided)]
    content = csv_text(coll, rows)
    path = folder / "chapters.csv"
    if path.exists() and path.read_bytes() != content and not args.replace:
        raise SystemExit(f"{rel(path)} differs from what this run would write: nothing written. "
                         "Run with --replace only after the user's yes.")
    written = "unchanged" if path.exists() and path.read_bytes() == content else "written"
    if written == "written":
        path.write_bytes(content)

    linked = {r["place"] for r in rows}
    ch_linked = {r["chapter_no"] for r in rows if r["chapter_no"] is not None}
    bk_linked = {r["book_no"] for r in rows if r["chapter_no"] is None}
    n_chapters = sum(len(v) for v in chapters.values())
    with_hadith = set(c for b, c in where.values())
    rep = {
        "edition": args.edition, "version": VERSION, "written": written, "file": rel(path),
        "headings": len(heads), "headings_inside_a_hadith_record": sum(1 for p, rec in record_of.items() if p != rec),
        "linked_inside_a_hadith_record": sum(1 for r in rows if r["record"] != r["place"]), "headings_by_kind": dict(Counter(h["kind"] for h in heads)),
        "linked_by_kind": dict(Counter(h["kind"] for h in heads if h["place"] in linked)),
        "book_links": len(bk_linked), "books": len(books),
        "chapter_links": len(ch_linked), "chapters": n_chapters,
        "chapters_without_heading": n_chapters - len(ch_linked),
        "chapters_with_hadith_without_heading": len(with_hadith - ch_linked),
        "evidence": dict(Counter(("title" if r["title_dice"] >= TITLE_AGREES else "no_title") + "+" + r["hadith"]
                                 for r in rows)),
        "title_dice": dict(sorted(Counter(f"{min(r['title_dice'], 0.999) // 0.1 / 10:.1f}" for r in rows).items())),
        "not_linked": [h["place"] for h in heads if h["place"] not in linked],
    }
    stem = "hc_chapters-" + args.edition.replace(":", "-")
    (REPORTS_DIR / f"{stem}.json").write_text(json.dumps(rep, indent=1, ensure_ascii=True), encoding="utf-8")
    L = [f"# hc_chapters.py v{VERSION}: {args.edition}", "", f"`{rep['file']}` ({written}). Counts and places only.",
         "", f"- Headings: {rep['headings']:,} ({rep['headings_by_kind']}), of them "
         f"{rep['headings_inside_a_hadith_record']} inside a hadith record; linked {len(linked):,} "
         f"({rep['linked_by_kind']}; inside a hadith record {rep['linked_inside_a_hadith_record']}).",
         f"- Books linked: {rep['book_links']} of {rep['books']}. Chapters linked: {rep['chapter_links']:,} of "
         f"{rep['chapters']:,} ({rep['chapters_without_heading']} without a heading, "
         f"{rep['chapters_with_hadith_without_heading']} of them with hadith).",
         f"- Evidence (title agrees, hadith after): {rep['evidence']}.",
         f"- Title agreement (Dice, by tenths): {rep['title_dice']}.",
         f"- Not linked: {len(rep['not_linked'])}, in {stem}.json."]
    (REPORTS_DIR / f"{stem}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[4:]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
