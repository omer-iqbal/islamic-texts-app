"""hadith_db - the hadith tables, copied from data/text/hadith alone (the user, 2026-12-23).

data/text/hadith/<collection>/<print>/ holds each collection's print text, tagged
(<collection>.md), and what h01 decided once (books.csv, hadith.csv, chapters.csv, refs.csv,
vowels.csv, isnad.csv: hadith_text.LINKS); data/text/hadith/<collection>/<translation>/ the
English as its source has it and the hadith each record goes with. This script reads only these
files: it never reads data/raw and never matches or links. Reading the print's own markup (its
OpenITI headings, the numbers printed at each hadith, its page markers) is h01's parse_print,
the same reading h01 does; splitting the text into words is h01's tokens.

A collection with a tagged Shamela 4 copy (<print>/shamela4/, the user's decision of 2026-12-25) is
shown from that copy instead (hadith_copy_read.py): its words with their vowels, the numbers printed
at each hadith, its pages and titles, and the isnad runs in shamela4/isnad.csv (hadith_copy_tags.py);
the books, chapters, references and English stay the print folder's. A book's title is the copy's where
shamela4/books.csv (hadith_book_titles.py) says: a <book n> of the copy, or an entry of its contents
(toc.csv); else books.csv's own (the user, 2026-12-27: by the copy's division number, the titles ran
late). A hadith the copy lacks (a row of dots in its place) is shown from the OpenITI copy, its words
marked 'openiti'; a hadith or chapter with no page in the copy (a page line out of order) takes the
OpenITI copy's. A hadith split off in the
copy (Bukhari: printed on its own where the OpenITI copy joins it to another, issue 99) is not in
hadith.csv: its book is its chapter's (chapters.csv), its isnad split the one it was split from if it
has isnad runs, else 0. The numbers printed with a hadith's own ("408 - 409 - ") are print_number
references too, noted "printed with the number before it"; a hadith of the OpenITI copy whose number
the copy prints only so, with no words of its own (Bukhari 1544, 6907), has a printed_with reference: the
number of the hadith it is printed with.

margins.csv in the print folder (chapter, scan_leaf, vs_openiti, note; issue 98): the chapters whose
heading the print gives only in its notes, not its text (read on the scans); hadith_chapter.margin_ar
holds the OpenITI copy's title of each (parse_print's), shown as a note.

Muslim's further chains (the print's "(...)", the copy's mim lines: hadith_copy_read) have their in-book
number noted REPEATED and their Abd al-Baqi number CONTINUES; "(2914/ 2913)" gives two abd_al_baqi rows.

numbers.csv in the print folder (NUMBER_COLUMNS; issue 97): the numbers that are corrected. The copy's
number at that hadith must be in_copy (digits: the number read; anything else: how the copy shows a number
that is not read, and none may be read), else the script stops. The hadith gets the right number under
the scheme, noted "corrected: <by>", and the copy's under <scheme>_copy, noted copy_note. The app shows
the right number and says what the copy has; both find the hadith.

Tables (in output/content/content.sqlite; app_bundle.py copies them to hadith.sqlite)
    hadith_collection, hadith_book, hadith_chapter, hadith, hadith_ref, hadith_word,
    hadith_narrator, hadith_translation, hadith_translation_text, hadith_translation_place: as
    h01's SCHEMA describes. The English is copied exactly (the app adds a final full stop).

A hadith the user corrected or verified (hadith_reviewed.py, 2026-12-28) has its words, lines and page from the
reviewed files beside the copy; hadith_reviewed, hadith_word_base and hadith_text_verification hold what the app needs of them.

Musnad Ahmad and Sunan al-Darimi (issue 100), which have no OpenITI copy beside Shamela's, are added by main()
from hadith_shamela_db.py, with the editor's notes each hadith cites (hadith_editor_note; empty for the seven).
h01's own run writes the seven alone: run this script after it.

Checks: every file is there with its columns; every hadith of the print has its row in
hadith.csv and every row a hadith; every vowelled word, isnad run, reference and English
placement names a hadith and word that exist; the corrections list reads.

Usage (from the project root; h01 runs it too, after writing data/text)
    python code/pipeline/hadith_db.py
"""

from __future__ import annotations

import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hadith_book_titles as bt  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_copy_read as hr  # noqa: E402
import hadith_reviewed as hv  # noqa: E402
import hadith_shamela_db as hsd  # noqa: E402
import hadith_text as ht  # noqa: E402

SCRIPT = "hadith_db.py"
VERSION = "1.9"
# the hadith the user corrected or verified (hadith_reviewed.py): the text as it was saved; for each of its
# words, the copy's word it stands for; who verified it against which printed copy
REVIEW_SCHEMA = """
DROP TABLE IF EXISTS hadith_reviewed;
DROP TABLE IF EXISTS hadith_word_base;
DROP TABLE IF EXISTS hadith_text_verification;
CREATE TABLE hadith_reviewed (hadith_key TEXT PRIMARY KEY, text TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE hadith_word_base (hadith_key TEXT NOT NULL, position INTEGER NOT NULL,
    base_position INTEGER NOT NULL, same_letters INTEGER NOT NULL,   -- 1: only its vowels, if anything, differ
    PRIMARY KEY (hadith_key, position)) WITHOUT ROWID;
CREATE TABLE hadith_text_verification (edition_id TEXT NOT NULL, hadith_key TEXT NOT NULL, print TEXT NOT NULL,
    verifier TEXT NOT NULL, verified_at TEXT NOT NULL);
"""
REVIEW_TABLES = ["hadith_reviewed", "hadith_word_base", "hadith_text_verification"]
TABLES = ["hadith_collection", "hadith_book", "hadith_chapter", "hadith", "hadith_ref", "hadith_word",
          "hadith_narrator", "hadith_translation", "hadith_translation_text", "hadith_translation_place",
          "hadith_paragraph", hsd.TABLE, hsd.HEADING_TABLE, *REVIEW_TABLES]
PARAGRAPHS = "paragraphs.csv"   # beside the copy: where the print starts a new line in a hadith (issue 78)
PARAGRAPH_COLUMNS = ["key", "position", "why"]
MARGINS = "margins.csv"
MARGIN_COLUMNS = ["chapter", "scan_leaf", "vs_openiti", "note"]
PRINTED_WITH = "printed with the number before it"
REPEATED = "Shamela's copy repeats the number before it; the print has (...) and no number"
WITH_MIM = "as printed, with the print's mim (its key Nm)"
PRINTED_AGAIN = "as printed: the print gives this number to the hadith before it too (its key N-2)"
CONTINUES = "the hadith this chain goes on (Shamela's copy; the print has (...))"
NUMBERS = "numbers.csv"
NUMBER_COLUMNS = ["key", "scheme", "in_copy", "number", "by", "copy_note", "decided_on"]


class DataError(SystemExit):
    """data/text/hadith does not hold what the tables need: nothing written."""


def _none(v: str) -> str | None:
    return v if v != "" else None


def read_numbers(path: Path) -> dict[tuple[str, str], dict]:
    """numbers.csv: (key, scheme) -> its row; nothing when there is no such file."""
    if not path.exists():
        return {}
    out = {}
    for r in ht.read_csv(path, NUMBER_COLUMNS):
        if not r["number"].isdigit() or not r["by"] or (r["key"], r["scheme"]) in out:
            raise DataError(f"hadith_db: {path.name}: {r['key']} {r['scheme']}: a number and how it was found, once.")
        out[(r["key"], r["scheme"])] = r
    return out


def copy_book_titles(coll: str, root: Path, copy_books: list, book_nos: list[int]) -> dict[int, str]:
    """book_no -> its title in the Shamela copy, where shamela4/books.csv (hadith_book_titles.py) names one: a
    <book n> of the copy (copy_books, hadith_copy_read's) or an entry of its contents (toc.csv); a book it names
    neither for keeps books.csv's title, and so does every book where there is no such file. Stops where the
    file does not list each of book_nos once, or names a tag or entry the copy lacks."""
    path = hc.print_dir(coll, root) / bt.NAME
    if not path.exists():
        return {}
    listed = ht.read_csv(path, bt.COLUMNS)
    if sorted(int(r["book_no"]) for r in listed) != sorted(book_nos):
        raise DataError(f"hadith_db: {coll}: shamela4/{bt.NAME} does not list each book once.")
    tags = {b.book_no: b.title for b in copy_books}
    toc: dict[int, str] | None = None
    out: dict[int, str] = {}
    for r in listed:
        if r["tag"]:
            if int(r["tag"]) not in tags:
                raise DataError(f"hadith_db: {coll}: shamela4/{bt.NAME}: the copy has no <book n=\"{r['tag']}\">.")
            title = tags[int(r["tag"])]
        elif r["toc"]:
            if toc is None:
                toc = {i: t for _, i, t in bt.read_toc(hc.print_dir(coll, root) / "toc.csv")}
            if int(r["toc"]) not in toc:
                raise DataError(f"hadith_db: {coll}: shamela4/{bt.NAME}: toc.csv has no heading {r['toc']}.")
            title = toc[int(r["toc"])]
        else:
            continue
        if title:
            out[int(r["book_no"])] = title
    return out


ENGLISH_NAMES = "english-book-names.csv"   # data/text/hadith/: the user's English names for books (issue 114)
ENGLISH_NAME_COLUMNS = ["collection", "book_no", "source_name_en", "name_en", "decided_by", "decided_on", "note"]
PRINTED_PAGES = "printed-pages.csv"   # beside the copy: where its page numbers differ from the print's (issue 94)
PRINTED_PAGE_COLUMNS = ["vol", "first_page", "last_page", "shift", "decided_by", "decided_on", "note"]


def english_book_names(root: Path) -> dict[tuple[str, int], dict]:
    """(collection, book_no) -> its row of english-book-names.csv: a book's English name as the user decided it
    where the source names it for another book (the user, 2026-12-27: al-Nasa'i 35). No file, none."""
    path = root / ENGLISH_NAMES
    if not path.exists():
        return {}
    out: dict[tuple[str, int], dict] = {}
    for r in ht.read_csv(path, ENGLISH_NAME_COLUMNS):
        k = (r["collection"], int(r["book_no"]))
        if k in out or not r["name_en"] or not r["decided_by"]:
            raise DataError(f"hadith_db: {ENGLISH_NAMES}: {k}: one row a book, with the name and who decided it.")
        out[k] = r
    return out


def english_name(coll: str, r: dict, names: dict[tuple[str, int], dict], used: set) -> str | None:
    """A book's English name: books.csv's (the source's), or the user's where english-book-names.csv has one.
    Stops where the source's name is no longer the one the user's row replaces."""
    k = (coll, int(r["book_no"]))
    if k not in names:
        return _none(r["name_en"])
    if names[k]["source_name_en"] != r["name_en"]:
        raise DataError(f"hadith_db: {ENGLISH_NAMES}: {coll} {k[1]}: the source's name is now {r['name_en']!r}.")
    used.add(k)
    return names[k]["name_en"]


def read_paragraphs(path: Path) -> dict[str, list[tuple[int, str]]]:
    """key -> (word position, why) of each new line the print starts inside a hadith (paragraphs.csv beside
    the copy, written once by hadith_paragraphs.py); none without the file."""
    out: dict[str, list[tuple[int, str]]] = defaultdict(list)
    if path.exists():
        for r in ht.read_csv(path, PARAGRAPH_COLUMNS):
            out[r["key"]].append((int(r["position"]), r["why"]))
    return out


def fix_pages(coll: str, path: Path, items: list) -> Counter:
    """issue 94 (the user, 2026-12-27: "Printed number, no note"): the page numbers the print sets where the
    copy's differ, from printed-pages.csv beside the copy: each row's pages of a volume, as the copy numbers
    them, moved by shift. The copy's own page lines stay as they are. items: hadith and chapters (vol, page),
    changed in place. Stops on a row that is not whole numbers, runs backwards, overlaps another, has no
    decided_by, or matches nothing."""
    st: Counter = Counter()
    if not path.exists():
        return st
    rows = ht.read_csv(path, PRINTED_PAGE_COLUMNS)
    spans = []
    for r in rows:
        try:
            vol, first, last, shift = (int(r[k]) for k in ("vol", "first_page", "last_page", "shift"))
        except ValueError:
            raise DataError(f"hadith_db: {coll}: {PRINTED_PAGES}: not a whole number: {r}") from None
        if first > last or not shift or not r["decided_by"].strip():
            raise DataError(f"hadith_db: {coll}: {PRINTED_PAGES}: a row runs backwards, moves nothing or names "
                            f"no decided_by: {r}")
        if any(v == vol and first <= b and a <= last for v, a, b, _ in spans):
            raise DataError(f"hadith_db: {coll}: {PRINTED_PAGES}: rows overlap: {r}")
        spans.append((vol, first, last, shift))
    used = set()
    for x in items:
        for i, (vol, first, last, shift) in enumerate(spans):
            if x.vol == vol and x.page is not None and first <= x.page <= last:
                x.page += shift
                used.add(i)
                st["pages moved to the print's numbers"] += 1
                break
    if len(used) != len(spans):
        raise DataError(f"hadith_db: {coll}: {PRINTED_PAGES}: a row moves no hadith or chapter.")
    return st


def added_chapter_books(coll: str, chapters: list, units: list, hadith: dict[str, dict],
                        chap_book: dict[int, int]) -> dict[int, int]:
    """chapter_no -> book of each chapter the copy adds (toc="..": a heading the OpenITI copy has no chapter
    for, issue 101): the book of its first hadith (hadith.csv's), else of the chapter after it, else of the one
    before, in the copy's order."""
    first: dict[int, int] = {}
    for u in units:
        r = hadith.get(f"{coll}:{u.n}")
        if r is not None:
            first.setdefault(u.chapter_no, int(r["book_no"]))
    out: dict[int, int] = {}
    order = [c.chapter_no for c in chapters]
    for i, c in enumerate(chapters):
        if not getattr(c, "toc", None):
            continue
        book = first.get(c.chapter_no)
        if book is None:
            book = next((chap_book[x] for x in order[i + 1:] if x in chap_book), None)
        if book is None:
            book = next((chap_book[x] for x in reversed(order[:i]) if x in chap_book), None)
        if book is None:
            raise DataError(f"hadith_db: {coll}: chapter {c.chapter_no} the copy adds has no book.")
        out[c.chapter_no] = book
    return out


def corrected(key: str, mine: list[tuple], fixes: dict[tuple[str, str], dict]) -> list[tuple]:
    """mine (scheme, value, note) with numbers.csv's corrections of this hadith: the right number in the
    place of the copy's, the copy's under <scheme>_copy. Stops where the copy has not got in_copy."""
    out = list(mine)
    for (k, scheme), r in fixes.items():
        if k != key:
            continue
        have = [i for i, x in enumerate(out) if x[0] == scheme]
        read = out[have[0]][1] if have else ""
        if (r["in_copy"].isdigit() and read != r["in_copy"]) or (not r["in_copy"].isdigit() and read):
            raise DataError(f"hadith_db: {NUMBERS}: {key} {scheme}: the copy has {read or 'none read'}, "
                            f"not {r['in_copy']}.")
        right = (scheme, r["number"], f"corrected: {r['by']}")
        if have:
            out[have[0]] = right
        else:
            out.append(right)
        out.append((f"{scheme}_copy", r["in_copy"], r["copy_note"] or None))
    return out


def rows(h01, root: Path = ht.HADITH_DIR, only: str | None = None, reviewed: bool = True) -> dict[str, list[tuple]]:
    """Every table's rows, in h01's order, from the files under root. only: one collection's; reviewed False: the
    copy's own text also where the user corrected it."""
    out: dict[str, list[tuple]] = {t: [] for t in TABLES}
    ht.read_corrections(root / "corrections.csv")
    listed = {(r["edition_id"], r["at"]): r["import_sha256"] for r in
              (ht.read_csv(root / "corrections.csv", ht.CORRECTION_COLUMNS) if (root / "corrections.csv").exists() else [])}
    names, named = english_book_names(root), set()
    for coll, cfg in h01.COLLECTIONS.items():
        md = ht.print_path(coll, root)
        if not md.exists() or only not in (None, coll):
            continue
        mine, edition = hv.read(hc.print_dir(coll, root)) if reviewed else ({}, {}, {}), ht.PRINTS[coll]
        texts, word_runs, pages = mine
        d = ht.links_dir(coll, root)
        copy = hr.copy_files(coll, root)
        links = {name: ht.read_csv(d / name, cols) for name, cols in ht.LINKS.items()}
        if copy is not None:
            # the shown text is the Shamela copy's (the user, 2026-12-25): its words, numbers, pages, titles
            # and the isnad runs carried to its words; vowels.csv is the OpenITI copy's
            book_titles, chapters, units = hr.read(coll, copy)
            keys = [f"{coll}:{u.n}" for u in units]
            split = {f"{coll}:{u.n}": u for u in units if u.split_from}
            links["isnad.csv"] = ht.read_csv(hc.print_dir(coll, root) / "isnad.csv", ht.LINKS["isnad.csv"])
            links["vowels.csv"] = []
            book_titles = copy_book_titles(coll, root, book_titles, [int(r["book_no"]) for r in links["books.csv"]])
            print_source = hc.print_dir(coll, root).relative_to(root.parents[2]).as_posix()
            # a hadith the copy lacks (a row of dots in its place) is shown from the OpenITI copy; a hadith
            # or chapter with no page in the copy (a page line out of order: hadith_copy_read) takes its page
            # (not one split off in the copy, nor one whose number the copy prints with another's: no words
            # of its own; it gets a printed_with reference to that hadith)
            with_other = {f"{coll}:{x}": u.num or u.n for u in units for x in u.also}
            missing = {k for u, k in zip(units, keys) if not u.text and k not in split and k not in with_other}
            if missing or any(x.page is None for x in (*units, *chapters)):
                _, old_chapters, old_units = h01.parse_print(coll, md, Counter())
                place = ht.place_of(coll, h01.keyed_by_number(coll))
                old = {f"{coll}:{place(u)}": u for u in old_units}
                old_ch = {c.chapter_no: c for c in old_chapters}
                for u, k in zip(units, keys):
                    if k in missing:
                        u.text, u.num, u.abd_al_baqi = old[k].text, old[k].num, old[k].abd_al_baqi
                    if u.page is None:
                        u.vol, u.page = old[k].vol, old[k].page
                for c in chapters:
                    if c.page is None and c.chapter_no in old_ch:
                        c.vol, c.page = old_ch[c.chapter_no].vol, old_ch[c.chapter_no].page
            fix_pages(coll, hc.print_dir(coll, root) / PRINTED_PAGES, [*units, *chapters])
            paragraphs = read_paragraphs(hc.print_dir(coll, root) / PARAGRAPHS)
        else:
            _, chapters, units = h01.parse_print(coll, md, Counter())
            place = ht.place_of(coll, h01.keyed_by_number(coll))
            keys = [f"{coll}:{place(u)}" for u in units]
            book_titles, missing, split, with_other, paragraphs = {}, set(), {}, {}, {}
            print_source = f"data/raw/hadith/openiti/{cfg['print']}"
        unknown = {f"{coll}:{n}" for n in (*texts, *pages)} - set(keys)
        unknown |= {f"{coll}:{n}" for e, n in listed if reviewed and e == edition and n not in texts}
        if unknown:
            raise DataError(f"hadith_db: {coll}: reviewed texts, pages or corrections of no such hadith: "
                            f"{sorted(unknown)[:5]}.")
        for u, k in zip(units, keys):
            if (page := pages.get(k.split(":", 1)[1])) is not None:
                u.vol, u.page = map(int, page.split(":"))
        hadith = {r["key"]: r for r in links["hadith.csv"]}
        if set(keys) - set(split) != set(hadith) or len(keys) != len(hadith) + len(split) or set(split) & set(hadith):
            raise DataError(f"hadith_db: {coll}: hadith.csv lists {len(hadith):,} hadith, the print "
                            f"{len(keys) - len(split):,} (and {len(split):,} split off in the copy).")
        chap_book = {int(r["chapter_no"]): int(r["book_no"]) for r in links["chapters.csv"]}
        if set(chap_book) != {c.chapter_no for c in chapters if not getattr(c, "toc", None)}:
            raise DataError(f"hadith_db: {coll}: chapters.csv does not list the print's chapters.")
        chap_book.update(added_chapter_books(coll, chapters, units if copy is not None else [], hadith, chap_book))
        margin: dict[int, str] = {}
        if (ht.links_dir(coll, root) / MARGINS).exists():
            titles = {c.chapter_no: c.title for c in h01.parse_print(coll, md, Counter())[1]}
            for r in ht.read_csv(ht.links_dir(coll, root) / MARGINS, MARGIN_COLUMNS):
                if not titles.get(int(r["chapter"])):
                    raise DataError(f"hadith_db: {coll}: {MARGINS} names chapter {r['chapter']}, which has no "
                                    "title in the OpenITI copy.")
                margin[int(r["chapter"])] = titles[int(r["chapter"])]
        vowels = {(r["key"], int(r["pos"])): (r["word"], r["source"]) for r in links["vowels.csv"]}
        runs: dict[str, list[tuple[int, int, str | None, int, int]]] = defaultdict(list)
        for r in links["isnad.csv"]:
            runs[r["key"]].append((int(r["first"]), int(r["last"]), _none(r["part"]), int(r["chain"]),
                                   int(r["narrator"])))
        for key, u in split.items():          # split off in the copy: its chapter's book, the isnad split it got
            src = hadith.get(f"{coll}:{u.split_from}")
            hadith[key] = {"key": key, "book_no": str(chap_book[u.chapter_no]),
                           "isnad_split": src["isnad_split"] if src is not None and runs.get(key) else "0"}
        refs: dict[str, list[tuple]] = defaultdict(list)
        for r in links["refs.csv"]:
            refs[r["key"]].append((r["scheme"], r["value"], _none(r["note"])))
        fixes = read_numbers(ht.links_dir(coll, root) / NUMBERS)
        if {k for k, _ in fixes} - set(hadith):
            raise DataError(f"hadith_db: {coll}: {NUMBERS} names a hadith the print does not have.")
        tid, translator = h01.TRANSLATIONS[coll]
        english = {r["n"]: r["text"] for r in ht.read_english(ht.read(ht.english_path(coll, tid, root)))}
        placed: dict[str, list[tuple[int, str, float | None]]] = defaultdict(list)
        for r in ht.read_csv(ht.english_path(coll, tid, root).parent / "placement.csv", ht.PLACEMENT):
            if r["n"] not in english:
                raise DataError(f"hadith_db: {coll}: placement.csv names English {r['n']}, which the file lacks.")
            placed[r["key"]].append((int(r["seq"]), r["n"], float(r["same"]) if r["same"] else None))
        for name, k in [("vowels.csv", k) for k, _ in vowels] + [("isnad.csv", k) for k in runs] + \
                       [("refs.csv", k) for k in refs] + [("placement.csv", k) for k in placed]:
            if k not in hadith:
                raise DataError(f"hadith_db: {coll}: {name} names {k}, which the print does not have.")

        out["hadith_collection"].append((coll, cfg["name_en"], cfg["name_ar"], cfg["compiler"], cfg["death_ah"],
                                         cfg["edition"], cfg["numbering"], print_source))
        out["hadith_translation"].append((tid, coll, "en", translator, "Copyright of the translator/publisher",
                                          "private build only; written permission needed before public release",
                                          "https://github.com/fawazahmed0/hadith-api", f"Translation: {translator}"))
        used = set()
        for u, key in zip(units, keys):
            words = h01.tokens(u.text, coll, key, [], Counter())
            for w in words:
                if copy is not None:
                    w.text, w.source = w.core_print, ("openiti" if key in missing else "shamela4")
                    continue
                w.text, w.source = vowels.get((key, w.pos), (w.core_print, "none"))
                used.add((key, w.pos))
            for first, last, part, chain, nar in runs.get(key, []):
                if not 1 <= first <= last <= len(words):
                    raise DataError(f"hadith_db: {key}: isnad.csv names words {first}-{last} of {len(words)}.")
                for w in words[first - 1:last]:
                    w.part, w.chain, w.narrator = part, chain, nar
            breaks = paragraphs.pop(key, [])
            plain, n = u.text, key.split(":", 1)[1]
            if n in texts:
                base = hv.shown([(w.pre, w.text, w.post) for w in words], {p_ for p_, _ in breaks})
                words, firsts, bases = hv.words_for(h01, key, texts[n], words, word_runs[n],
                                                    listed.get((edition, n)), base)
                breaks, plain = [(p_, hv.WHY) for p_ in firsts], " ".join(texts[n].split())
                out["hadith_reviewed"].append((key, texts[n]))
                out["hadith_word_base"] += [(key, *b) for b in bases]
            text = " ".join((w.pre + w.text + w.post).strip() for w in words)
            vowelled = sum(1 for w in words if h01.has_marks(w.text))
            out["hadith"].append((key, coll, u.seq, int(hadith[key]["book_no"]), u.chapter_no, u.vol, u.page, text,
                                  plain, len(words), vowelled, int(hadith[key]["isnad_split"])))
            out["hadith_word"] += [(key, w.pos, w.text, w.core_print, w.pre, w.post, w.source, w.part, w.chain,
                                    w.narrator) for w in words]
            out["hadith_narrator"] += h01.mentions(key, words)
            for p_, why in breaks:
                if not 1 < p_ <= len(words):
                    raise DataError(f"hadith_db: {key}: {PARAGRAPHS} names word {p_} of {len(words)}.")
                out["hadith_paragraph"].append((key, p_, why))
            further = getattr(u, "continues", False)
            mine = [("print_number", u.num, REPEATED if further else "as printed")] if u.num else []
            if u.num and key in split and key == f"{coll}:{u.num}m":
                mine = [("print_number", f"{u.num}m", WITH_MIM)]           # issue 78: 1322m, al-Nasa'i's 125m
            elif u.num and key in split and re.fullmatch(rf"{coll}:{u.num}-\d+", key):
                mine = [("print_number", u.num, PRINTED_AGAIN)]            # issue 78: al-Nasa'i 5564-2
            mine += [("print_number", x, PRINTED_WITH) for x in getattr(u, "also", [])]
            if u.abd_al_baqi is not None:
                mine += [("abd_al_baqi", str(x), CONTINUES if further else "as printed")
                         for x in [u.abd_al_baqi, *getattr(u, "abd_al_baqi_also", [])]]
            mine = corrected(key, mine, fixes)
            if u.vol:
                mine.append(("print_vol_page", f"{u.vol}:{u.page}", "where the hadith starts"))
            if key in with_other and not u.text:
                mine.append(("printed_with", with_other[key], "its number is printed with that hadith's; no text "
                             "of its own"))
            out["hadith_ref"] += [(key, a, b, c) for a, b, c in mine + refs.get(key, [])]
            out["hadith_translation_text"] += [(tid, key, seq, n, english[n]) for seq, n, _ in placed[key]]
            out["hadith_translation_place"] += [(tid, key, seq, n, same) for seq, n, same in placed[key]]
        missing = set(vowels) - used
        if missing:
            raise DataError(f"hadith_db: {coll}: vowels.csv names {len(missing):,} words the print does not have.")
        if paragraphs:
            raise DataError(f"hadith_db: {coll}: {PARAGRAPHS} names {len(paragraphs):,} keys the copy does not have.")
        for r in links["books.csv"]:
            out["hadith_book"].append((coll, int(r["book_no"]), _none(r["number"]),
                                       book_titles.get(int(r["book_no"]), r["title"]),
                                       english_name(coll, r, names, named),
                                       int(r["section"]) if r["section"] else None))
        for k, c in enumerate(chapters, 1):
            out["hadith_chapter"].append((coll, c.chapter_no, chap_book[c.chapter_no], c.number, c.title,
                                          " ".join(c.intro), c.vol, c.page, margin.get(c.chapter_no), k))
    if only is None and set(names) - named:
        raise DataError(f"hadith_db: {ENGLISH_NAMES}: no such book: {sorted(set(names) - named)}.")
    if reviewed:
        out["hadith_text_verification"] = verifications(out, root)
    return out


def shown_texts(out: dict[str, list[tuple]]) -> dict[str, str]:
    """key -> the hadith's text as the app gives it to be corrected and verified."""
    words: dict[str, list[tuple[str, str, str]]] = {r[0]: [] for r in out["hadith"]}
    for r in out["hadith_word"]:
        words[r[0]].append((r[4], r[2], r[5]))
    starts: dict[str, set[int]] = defaultdict(set)
    for key, position, _ in out["hadith_paragraph"]:
        starts[key].add(position)
    saved = dict(out["hadith_reviewed"])
    return {k: saved.get(k) or hv.shown(w, starts[k]) for k, w in words.items()}


def verifications(out: dict[str, list[tuple]], root: Path = ht.HADITH_DIR) -> list[tuple]:
    """The hadith's rows of data/text/verified.csv, checked; stops when one is wrong."""
    path = root.parent / "verified.csv"
    if not path.exists():
        return []
    t14 = common.load_script("14_text.py")
    mine, errors = t14.read_csv(path, t14.VERIFIED_FIELDS)
    people, more = t14.read_csv(root.parent / "people.csv", t14.PEOPLE_FIELDS)
    done, wrong = hv.verification_rows(mine, shown_texts(out), {r["person_id"] for r in people},
                                       {ht.PRINTS[r[0]] for r in out["hadith_collection"]},
                                       t14.VERIFIED_AT.fullmatch)
    if errors + more + wrong:
        raise DataError("hadith_db: the verifications fail the checks:\n  " + "\n  ".join((errors + more + wrong)[:20]))
    return done


def sources(h01, root: Path = ht.HADITH_DIR) -> list[Path]:
    """The files the tables are copied from (their provenance)."""
    paths = [root / "corrections.csv"] + ([root / ENGLISH_NAMES] if (root / ENGLISH_NAMES).exists() else [])
    for coll in h01.COLLECTIONS:
        if ht.print_path(coll, root).exists():
            tid = h01.TRANSLATIONS[coll][0]
            paths += [ht.print_path(coll, root)] + [ht.links_dir(coll, root) / n for n in ht.LINKS] + \
                [ht.english_path(coll, tid, root), ht.english_path(coll, tid, root).parent / "placement.csv"]
            for name in (MARGINS, NUMBERS):
                if (ht.links_dir(coll, root) / name).exists():
                    paths.append(ht.links_dir(coll, root) / name)
            if hr.copy_files(coll, root) is not None:
                d = hc.print_dir(coll, root)
                paths += sorted(d.glob("vol-*.md")) + [d / "isnad.csv"]
                paths += hv.files(d)
                paths += [p for p in (d / bt.NAME, d / "toc.csv", d / PRINTED_PAGES, d / PARAGRAPHS) if p.exists()]
    return paths


def write(h01, db: Path, out: dict[str, list[tuple]], paths: list[Path]) -> None:
    con = sqlite3.connect(db)
    try:
        with con:
            con.executescript(h01.SCHEMA)
            con.executescript(REVIEW_SCHEMA)
            con.executescript(hsd.SCHEMA)
            for t in TABLES:
                if out[t]:
                    con.executemany(f"INSERT INTO {t} VALUES ({','.join('?' * len(out[t][0]))})", out[t])
            con.execute("CREATE INDEX hadith_ref_value ON hadith_ref (scheme, value)")
            con.execute("CREATE INDEX hadith_ref_key ON hadith_ref (hadith_key)")
            con.execute("CREATE INDEX hadith_chapter_book ON hadith_chapter (collection, book_no)")
            con.execute("CREATE INDEX hadith_by_chapter ON hadith (collection, chapter_no, seq)")
            con.execute("CREATE INDEX hadith_by_book ON hadith (collection, book_no, seq)")  # the app: a book's hadith
            con.execute("CREATE INDEX hadith_translation_text_hadith ON hadith_translation_text (hadith_key)")
            root = common.PROJECT_ROOT
            if not all(p.resolve().is_relative_to(root) for p in paths):    # the sample data's folder
                root = Path(os.path.commonpath([p.resolve() for p in paths]))
            common.record_provenance(con, TABLES, paths, root, SCRIPT, VERSION)
    finally:
        con.close()


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", type=Path, default=common.CONTENT_DB, help="content database (default: the project's)")
    a = ap.parse_args()
    h01 = common.load_script("h01_hadith_import.py")
    out = rows(h01)
    st, missing, odd = {}, [], []                  # Musnad Ahmad and Sunan al-Darimi (issue 100)
    for t, mine in hsd.rows(h01, st=st, missing=missing, odd=odd).items():
        out[t] += mine
    hsd.report(st, missing, odd)
    write(h01, a.db, out, sources(h01) + hsd.sources())
    for t in TABLES:
        print(f"{t}: {len(out[t]):,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
