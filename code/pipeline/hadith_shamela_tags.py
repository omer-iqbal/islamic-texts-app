"""hadith_shamela_tags - the hadith, chapter and book tags of Musnad Ahmad's and Sunan al-Darimi's copies (issue 100).

The two prints are stored as Shamela 4's copies (hadith_copy.py, the user's decision of 2026-12-23), with no
OpenITI copy beside them. This script puts our tags in them, from the copies' own numbers and headings, as
hadith_copy_tags.py put the seven's (code/docs/hadith-sources.md, "Musnad Ahmad and Sunan al-Darimi: the
import"). Each tag is a line of its own; the copy's lines stay as they were, and hadith_copy.strip_copy() gives
the files back byte for byte, else nothing is written.

    <hadith n="KEY"> .. </hadith>     a hadith, from the line its printed number starts (hadith_shamela.py finds
                                      the numbers and their keys) to its last line before the next hadith or
                                      heading, the print's addenda (a line starting "istidrak": Ahmad, after the
                                      last hadith of vols 36 and 39) or the end of its volume; page lines and
                                      blank lines after it stay outside. In al-Darimi the <note n="K"/> line
                                      after it is inside.
    <chapter n="C"> .. </chapter>     around a heading's lines: a chapter
    <book n="B"> .. </book>           around a heading's lines: a book (with chapter="C": the heading also heads
                                      chapter C, where hadith follow it with no heading of their own)
    <book n="B" toc="T"></book>       a book whose heading the copy has not got; its title is toc.csv's row T

The headings, from the start page on (before it: the editors' introduction, not tagged):
- every title tag of Shamela's (<span data-type="title" id=toc-N>), its whole lines to the one it closes on;
- a row of toc.csv that has a title and no tag (Shamela's contents name a heading the text has untagged): the
  line on its page whose first three words are the row's (vowel marks, tatweel and hamza seats aside; a word
  may be the beginning of the other), else a plain heading (below) on its page, else, for a book, no line (the
  toc="T" book); a chapter's row with no line (Ahmad 45:506: "the rest of the hadith of Abu al-Darda'") is
  listed in the report, not made a chapter: the text has no heading there;
- Ahmad only (PLAIN): the print's headings Shamela left as plain lines (most of vols 2-23): a line of at most
  PLAIN_WORDS words whose first word is musnad, hadith, baqiyya, tatimma or tamam (a bracket before it
  allowed), or "wa-min" with musnad or hadith after it, and whose next line (page lines and blank lines aside)
  starts a hadith or is a heading, or which comes right after a title tag (vol 35: Ubayy ibn Ka'b's heading
  under the title of Musnad al-Ansar, followed by the editors' text on Badr; the user, 2026-12-29); in a volume's front matter (its title pages and the editors' list of
  manuscripts and signs, before its first hadith) such a line of two words or more that is not the work's
  title ("musnad al-imam ...") is the heading of what follows.

Which headings are books: al-Darimi, the top rows of toc.csv (the introduction, the 23 kitab, one abwab).
Ahmad (DIVISIONS): Shamela's contents begin a top row at every volume, so the books are the print's divisions,
pinned by the page of their heading (the first heading on it): the Ten, the Companions after the Ten, Ahl
al-Bayt, Banu Hashim, al-Mukthirun, the Meccans, the Medinans, the Syrians, the Kufans, the Basrans, the Ansar,
the editors' appendix of the Ansar's hadith, the women and the tribes. Every other heading is a chapter (Ahmad:
a Companion's hadith, or "the rest of" one; al-Darimi: a bab).

Written once: a copy that holds other tags stops the run (--replace, with the user's yes); one that holds these
tags is left as it is. Writes output/reports/hadith_shamela_tags.md (counts, keys and pages; no text).

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/hadith_shamela_tags.py [--collection musnad-ahmad] [--replace]
"""
from __future__ import annotations

import argparse
import bisect
import csv
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hadith_copy as hc  # noqa: E402
import hadith_shamela as hs  # noqa: E402
import hadith_text as ht  # noqa: E402

SCRIPT = "hadith_shamela_tags.py"
VERSION = "0.2"
REPORT = ht.HADITH_DIR.parents[2] / "output" / "reports" / "hadith_shamela_tags.md"
# collection -> the page the work starts on (hadith_shamela's start page), Ahmad's divisions, plain headings
COLLECTIONS = {
    "musnad-ahmad": {"start": "1:177", "plain": True,
                     "divisions": ("1:177", "3:229", "3:244", "3:287", "6:7", "24:9", "26:9", "28:9", "30:9", "33:9",
                                   "35:9", "39:434", "40:9", "45:131")},
    "sunan-darimi": {"start": "1:153", "plain": False, "divisions": None},
}
SPAN = re.compile(r"""<span data-type=['"]title['"](?: id=toc-(\d+))?>""")
MARKS = re.compile("[\u064B-\u065F\u0670\u0640]")
SEATS = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
                       "\u0649": "\u064A", "\u0629": "\u0647"})
MUSNAD, HADITH = "\u0645\u0633\u0646\u062f", "\u062d\u062f\u064a\u062b"
HEAD_WORDS = {MUSNAD, HADITH, "\u0628\u0642\u064a\u0647", "\u062a\u062a\u0645\u0647", "\u062a\u0645\u0627\u0645"}
WA_MIN = "\u0648\u0645\u0646"
THE_IMAM = "\u0627\u0644\u0627\u0645\u0627\u0645"      # "musnad al-imam ...": the work's title on a title page
PLAIN_WORDS = 16
ADDENDA = "\u0627\u0633\u062a\u062f\u0631\u0627\u0643"   # istidrak: the print's addenda after a volume's last hadith
TAG = re.compile(r"</?(hadith|chapter|book)[\s>]")


class TagError(SystemExit):
    """The copy or its tags are not what this script expects: nothing written."""


@dataclass
class Heading:
    first: int                 # its first line (in the text read as one, counted from 0)
    last: int                  # its last line
    page: str
    toc: str | None = None     # the toc.csv row it is (a title tag's id, or an untagged row found)
    how: str = ""              # tag / toc / plain / front matter
    book: int | None = None    # its book's number, if it is a book's heading
    chapter: int | None = None


def letters(s: str) -> list[str]:
    """The words of a line as letters only: markup, vowel marks, tatweel and hamza seats aside."""
    s = MARKS.sub("", re.sub(r"<[^<>]*>", " ", s)).translate(SEATS)
    return [w for w in (re.sub(r"[^\u0621-\u064A]", "", x) for x in s.split()) if w]


def text_of(files: dict[str, str]) -> hs.Text:
    """The volume files as one text, as hadith_shamela.read gives it from disk."""
    out = hs.Text([])
    for name in sorted(files):
        out.files.append((name, len(out.lines)))
        if not files[name].endswith("\n"):
            raise TagError(f"hadith_shamela_tags: {name} does not end with a line break.")
        out.lines += files[name][:-1].split("\n")
    return out


def read_toc(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def file_bounds(text: hs.Text) -> list[tuple[int, int]]:
    return [(a, text.files[k + 1][1] if k + 1 < len(text.files) else len(text.lines))
            for k, (_, a) in enumerate(text.files)]


def started(text: hs.Text, start: str) -> int:
    """The line of the start page's first page line."""
    return next(i for i, x in enumerate(text.lines) if x == f'<page n="{start}"/>')


def starts_like(words: list[str], want: list[str]) -> bool:
    """Whether words start with want's words, each the same or one a beginning of the other (the toc may write
    a name shorter: "Ubad" for the text's "Ubada")."""
    return len(words) >= len(want) and all(a.startswith(b) or b.startswith(a) for a, b in zip(words, want))


def heading_like(words: list[str]) -> bool:
    if not words or len(words) > PLAIN_WORDS:
        return False
    if words[0] == WA_MIN:
        return len(words) > 1 and words[1] in (MUSNAD, HADITH)
    return words[0] in HEAD_WORDS and not (len(words) > 1 and words[1] == THE_IMAM)


def find_headings(coll: str, text: hs.Text, got: list[hs.Number], toc: list[dict],
                  st: Counter) -> tuple[list[Heading], list[dict]]:
    """The headings from the start page on, in order, and the toc rows of books with no heading line."""
    cfg = COLLECTIONS[coll]
    start = page_key(cfg["start"])
    begin = started(text, cfg["start"])
    hadith_lines = {x.line for x in got}
    out: dict[int, Heading] = {}
    # Shamela's title tags, their whole lines
    i = begin
    while i < len(text.lines):
        m = SPAN.search(text.lines[i])
        if m:
            j = i
            while "</span>" not in text.lines[j][m.end() if j == i else 0:]:
                j += 1
            out[i] = Heading(i, j, hs.page_at(text, i), m.group(1), "tag")
            st["headings: Shamela's title tags"] += 1
            i = j + 1
            continue
        i += 1
    # Ahmad: the print's headings Shamela left as plain lines
    title_ends = {h.last for h in out.values()}
    if cfg["plain"]:
        for a, b in file_bounds(text):
            first = min([x for x in hadith_lines if a <= x < b] + [h.first for h in out.values() if a <= h.first < b])
            for i in range(max(a, begin), b):
                x = text.lines[i]
                if i in out or i in hadith_lines or not x or x.startswith("<") or SPAN.search(x):
                    continue
                w = letters(x)
                w = [w[0].lstrip("["), *w[1:]] if w else w
                if not heading_like(w):
                    continue
                if i < first:
                    if a > 0 and len(w) >= 2:          # a volume's front matter (not vol 1's introduction)
                        out[i] = Heading(i, i, hs.page_at(text, i), None, "front matter")
                        st["headings: plain lines in a volume's front matter"] += 1
                    continue
                j = i + 1
                while j < b and (not text.lines[j].strip() or text.lines[j].startswith("<page")):
                    j += 1
                nxt = text.lines[j] if j < b else ""
                nw = letters(nxt)
                k = i - 1                             # the line before (page lines and blank lines aside)
                while k > a and (not text.lines[k].strip() or text.lines[k].startswith("<page")):
                    k -= 1
                after_title = k in title_ends
                if j in hadith_lines or SPAN.search(nxt) or heading_like([nw[0].lstrip("["), *nw[1:]] if nw else nw) \
                        or after_title:
                    out[i] = Heading(i, i, hs.page_at(text, i), None, "plain")
                    st["headings: plain lines in the text"] += 1
    tagged = {h.toc for h in out.values()}
    # untagged rows of toc.csv: the line on its page that starts with its title's words
    by_page: dict[str, list[int]] = {}
    for i in range(begin, len(text.lines)):
        x = text.lines[i]
        if x and not x.startswith("<") and i not in hadith_lines:
            by_page.setdefault(hs.page_at(text, i), []).append(i)
    untagged_books: list[dict] = []
    no_heading: list[str] = []
    for r in toc:
        if not r["title"] or r["id"] in tagged or page_key(r["page"]) < start:
            continue
        want = letters(r["title"])[:3]
        hits = [i for i in by_page.get(r["page"], []) if starts_like(letters(text.lines[i]), want)]
        # else a plain heading on its page that no row names yet (the toc may spell a name otherwise)
        hits = hits or [h.first for h in out.values() if h.page == r["page"] and h.how == "plain" and not h.toc][:1]
        if hits:
            if hits[0] not in out:
                out[hits[0]] = Heading(hits[0], hits[0], r["page"], r["id"], "toc")
                st["headings: rows of toc.csv with no title tag, found on their page"] += 1
            else:
                out[hits[0]].toc = out[hits[0]].toc or r["id"]
        elif not r["parent"]:
            untagged_books.append(r)
            st["books with no heading in the text (title from toc.csv)"] += 1
        else:                                 # the text has no such heading: listed, not made one
            no_heading.append(r["id"])
            st["rows of toc.csv with no heading in the text (not made chapters)"] += 1
    heads = sorted(out.values(), key=lambda h: h.first)
    for h, nxt in zip(heads, heads[1:]):
        if nxt.first <= h.last:
            raise TagError(f"hadith_shamela_tags: {coll}: headings overlap at {h.page}.")
    return heads, untagged_books


def assign(coll: str, heads: list[Heading], untagged_books: list[dict], got: list[hs.Number], toc: list[dict],
           st: Counter) -> list[tuple]:
    """Book and chapter numbers for the headings, in order; the books with no heading line, as (before line,
    book number, toc id)."""
    cfg = COLLECTIONS[coll]
    top = {r["id"] for r in toc if not r["parent"]}
    if cfg["divisions"]:
        pages = list(cfg["divisions"])
        firsts = {}
        for h in heads:
            firsts.setdefault(h.page, h)
        missing = [p for p in pages if p not in firsts]
        if missing:
            raise TagError(f"hadith_shamela_tags: {coll}: no heading on the divisions' pages {missing}.")
        is_book = {id(firsts[p]) for p in pages}
    else:
        is_book = {id(h) for h in heads if h.toc in top}
    loose = [(r["page"], r["id"]) for r in untagged_books]
    starts = sorted(x.line for x in got)
    book = chapter = 0
    no_line: list[tuple] = []
    items = [(h.first, "h", h) for h in heads] + [(x, "n", None) for x in starts]
    items.sort(key=lambda t: (t[0], t[1]))
    for k, (line, kind, h) in enumerate(items):
        while loose and kind == "h" and page_key(loose[0][0]) <= page_key(h.page):
            book += 1
            no_line.append((line, book, loose.pop(0)[1]))
        if kind != "h":
            continue
        nxt = items[k + 1][1] if k + 1 < len(items) else None
        if id(h) in is_book:
            book += 1
            h.book = book
            st["books"] += 1
            if nxt == "n":
                chapter += 1
                h.chapter = chapter
                st["books whose heading heads a chapter too"] += 1
        else:
            chapter += 1
            h.chapter = chapter
            st["chapters"] += 1
    if loose:
        raise TagError(f"hadith_shamela_tags: {coll}: books with no heading after the last heading: {loose}.")
    return no_line


def page_key(page: str) -> tuple[int, int]:
    v, _, p = page.partition(":")
    return int(v), int(p or 0)


def tag(coll: str, files: dict[str, str], toc: list[dict], st: Counter) -> tuple[dict[str, str], list[Heading]]:
    """The volume files with the tags put in, checked to give the files back; and the headings."""
    cfg = COLLECTIONS[coll]
    if any(TAG.search(t) for t in files.values()):
        raise TagError("hadith_shamela_tags: the copy already holds tags.")
    text = text_of(files)
    got, _ = hs.numbers(text, cfg["start"], Counter())
    differ = hs.check_print(coll, text, got)
    if differ:
        raise TagError(f"hadith_shamela_tags: {coll}: the numbers differ from the pinned scan check: {differ[:5]}")
    if any(x.col for x in got):
        raise TagError(f"hadith_shamela_tags: {coll}: a hadith number inside a line: not handled.")
    heads, untagged_books = find_headings(coll, text, got, toc, st)
    no_line = assign(coll, heads, untagged_books, got, toc, st)
    bounds = file_bounds(text)
    end_of = {}
    for a, b in bounds:
        for i in range(a, b):
            end_of[i] = b
    # where each hadith ends: before the next hadith, heading or book with no line, the print's addenda
    # (istidrak) after a volume's last hadith, or its volume's end
    addenda = {i for i in range(started(text, cfg["start"]), len(text.lines))
               if (w := letters(text.lines[i])) and w[0].startswith(ADDENDA)}
    st["lines of the print's addenda after a volume's last hadith (outside every tag)"] += len(addenda)
    stops = sorted({x.line for x in got} | {h.first for h in heads} | {x[0] for x in no_line} | addenda)
    before: dict[int, list[str]] = {}      # line -> tag lines put before it
    after: dict[int, list[str]] = {}       # line -> tag lines put after it
    for x in got:
        k = bisect.bisect_right(stops, x.line)
        nxt = min(stops[k] if k < len(stops) else len(text.lines), end_of[x.line])
        last = nxt - 1
        while last > x.line and (not text.lines[last].strip() or text.lines[last].startswith("<page")):
            last -= 1
        before.setdefault(x.line, []).append(f'<hadith n="{x.place}">')
        after.setdefault(last, []).insert(0, "</hadith>")
        st["hadith"] += 1
    for line, book, toc_id in no_line:
        before.setdefault(line, []).insert(0, f'<book n="{book}" toc="{toc_id}"></book>')
    for h in heads:
        if h.book is not None:
            attrs = f' chapter="{h.chapter}"' if h.chapter is not None else ""
            before.setdefault(h.first, []).append(f'<book n="{h.book}"{attrs}>')
            after.setdefault(h.last, []).insert(0, "</book>")
        else:
            before.setdefault(h.first, []).append(f'<chapter n="{h.chapter}">')
            after.setdefault(h.last, []).insert(0, "</chapter>")
    out: dict[str, str] = {}
    for (name, _), (a, b) in zip(text.files, bounds):
        lines: list[str] = []
        for i in range(a, b):
            lines += before.get(i, [])
            lines.append(text.lines[i])
            lines += after.get(i, [])
        out[name] = "\n".join(lines) + "\n"
    if {n: hc.strip_copy(t) for n, t in out.items()} != files:
        raise TagError(f"hadith_shamela_tags: {coll}: the tagged copy does not give the copy back.")
    return out, heads


def run(colls, root: Path = ht.HADITH_DIR, replace: bool = False, report: Path | None = REPORT) -> dict[str, Counter]:
    done: dict[str, Counter] = {}
    rows: dict[str, list[tuple]] = {}
    for coll in colls:
        st: Counter = Counter()
        d = hc.print_dir(coll, root)
        names = sorted(p.name for p in d.glob("vol-[0-9][0-9].md"))
        now = {n: ht.read(d / n) for n in names}
        plain = {n: hc.strip_copy(t) for n, t in now.items()}
        tagged, heads = tag(coll, plain, read_toc(d / "toc.csv"), st)
        rows[coll] = [(h.page, h.how, h.toc or "", h.book or "", h.chapter or "") for h in heads]
        if now != plain and now != tagged and not replace:
            raise TagError(f"hadith_shamela_tags: {coll}: the copy holds other tags; nothing written (--replace, "
                           "with the user's yes).")
        for n in names:
            if now[n] != tagged[n]:
                (d / n).write_bytes(tagged[n].encode("utf-8"))
                st["files written"] += 1
            else:
                st["files the same"] += 1
        done[coll] = st
    if report is not None:
        out = [f"# {SCRIPT} {VERSION}: the tags of Musnad Ahmad's and Sunan al-Darimi's copies", ""]
        for coll, st in done.items():
            out += [f"## {coll}", ""] + [f"- {k}: {v:,}" for k, v in sorted(st.items())] + [""]
            plain_rows = [r for r in rows[coll] if r[1] in ("plain", "front matter", "toc")]
            if plain_rows:
                out += ["Headings that are not Shamela's title tags (page, how, toc row, book, chapter):", ""]
                out += [f"- {' | '.join(map(str, r))}" for r in plain_rows] + [""]
            books = [r for r in rows[coll] if r[3] != ""]
            out += ["Books (page, how, toc row, book, chapter):", ""] + [f"- {' | '.join(map(str, r))}" for r in books]
            out += [""]
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("\n".join(out), encoding="utf-8")
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--collection", action="append", choices=sorted(COLLECTIONS), help="default: both")
    ap.add_argument("--replace", action="store_true", help="replace other tags (only with the user's yes)")
    ap.add_argument("--dry", action="store_true", help="count only; write nothing")
    a = ap.parse_args()
    if a.dry:
        for coll in a.collection or list(COLLECTIONS):
            st: Counter = Counter()
            d = hc.print_dir(coll)
            plain = {p.name: hc.strip_copy(ht.read(p)) for p in sorted(d.glob("vol-[0-9][0-9].md"))}
            tag(coll, plain, read_toc(d / "toc.csv"), st)
            print(f"## {coll}")
            for k, v in sorted(st.items()):
                print(f"- {k}: {v:,}")
        return 0
    done = run(a.collection or list(COLLECTIONS), replace=a.replace)
    for coll, st in done.items():
        print(f"## {coll}")
        for k, v in sorted(st.items()):
            print(f"- {k}: {v:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
