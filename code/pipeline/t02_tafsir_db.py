"""t02 - The tafsir of data/text/tafsir/ copied into the database, with its ayah links.

data/text/tafsir/ is the text and the links (written by t01_tafsir_import.py, tracked by Git); this
script only copies and checks them, and decides nothing (CLAUDE.md: the database is rebuilt from
data/text alone). Each passage is one row, its text exactly as in its file (page markers and the
copy's own tags included: the app hides what should not be seen). Nothing is joined or cut.

Tables (in output/content/content.sqlite; app_bundle.py decides later which app file holds them):
    tafsir_edition   one row per edition, from editions.csv
    tafsir_edition   ... and about: the edition's record for readers (edition.json: the source and its
                     checksums, what was left out, how the text was checked, a plain-English summary)
    tafsir_passage   edition_id, place (the file's key: '2:1-5', '2:intro', 'intro', '24:62#2'), seq
                     (the passage's order in the work), surah, first_ayah, last_ayah (0 for an opening
                     or ending; surah 0 for the work's opening), first_page and last_page ('V:P', the
                     print's pages the passage is on), text, kind (ayahs | surah_intro | surah_ending |
                     work_intro)
    tafsir_ayah      edition_id, surah, ayah, place, how: links.csv as it is (passage: the ayah is in
                     the passage's range; nearby: no range has it, so the import chose a passage
                     beside it; continued: a QUL group that runs on past its surah's end, t04, so the
                     ayahs from the next surah's start belong to a passage of the surah before).
                     Checked: every place is a passage of the edition, every ayah of the Quran has
                     a link, each passage link is in its range, every ayah of every range is listed,
                     a nearby link only where no range has the ayah, and a continued link only from
                     a surah's first ayah on, to a passage of an earlier surah.
    tafsir_margin    edition_id, place ('margin:V:P'), volume, page, text: the Kashshaf's margins
    tafsir_quote     edition_id, place, start_at, end_at, mark, surah, ayah, word, to_surah, to_ayah,
                     to_word, how: quotes.csv as it is (t03_tafsir_quotes.py found the Quran
                     quotations once). start_at and end_at are offsets in the passage's text
                     (characters, which are UTF-16 code units too: checked). Checked: every place is a
                     passage, the offsets are inside it and do not overlap, a bracket quotation starts
                     and ends with its brackets, and the words are our Quran's. An edition without
                     quotes.csv has no rows.
    tafsir_verification  edition_id, place, print, verifier, verified_at: the passages a person checked
                     against a printed copy, from data/text/verified.csv (the list every text shares, written
                     by apply_edits.py). Checked: each is a passage, its verifier is in people.csv, and its
                     seal is the SHA-256 of the passage as stored, or the script stops: a text that changed
                     after it was verified has to be verified again.

Usage (from the project root)
    python code/pipeline/t02_tafsir_db.py

Writes
    the tables above; output/reports/t02_tafsir_db.md, .json (counts and keys only, never text)
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import page_spans  # noqa: E402
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, load_script, record_provenance, utf8_console  # noqa: E402
from t01_tafsir_import import LINK_FIELDS, PAGE_MARK, parse_place, read_records  # noqa: E402
from t03_tafsir_quotes import QUOTE_FIELDS  # noqa: E402

VERSION = "0.7"
SCRIPT = "t02_tafsir_db.py"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "tafsir"
TABLES = ["tafsir_edition", "tafsir_passage", "tafsir_ayah", "tafsir_margin", "tafsir_quote", "tafsir_verification"]
PAGE_N = re.compile(r'<page n="([^"<>]*)"/>')
STARTS, STARTS_FIELDS = "pages.csv", ["place", "page"]
MARGIN = re.compile(r"^margin:([^:]+):(\d+)$")

SCHEMA = """
CREATE TABLE tafsir_edition (
    edition_id TEXT PRIMARY KEY, work TEXT NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL,
    print TEXT NOT NULL, source TEXT NOT NULL, shamela_id TEXT NOT NULL, ayahs_by TEXT NOT NULL,
    left_out TEXT NOT NULL, about TEXT NOT NULL);
CREATE TABLE tafsir_passage (
    edition_id TEXT NOT NULL, place TEXT NOT NULL, seq INTEGER NOT NULL, surah INTEGER NOT NULL,
    first_ayah INTEGER NOT NULL, last_ayah INTEGER NOT NULL, first_page TEXT, last_page TEXT,
    text TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY (edition_id, place));
CREATE INDEX tafsir_passage_seq ON tafsir_passage (edition_id, seq);
CREATE TABLE tafsir_ayah (
    edition_id TEXT NOT NULL, surah INTEGER NOT NULL, ayah INTEGER NOT NULL, place TEXT NOT NULL,
    how TEXT NOT NULL, PRIMARY KEY (edition_id, surah, ayah, place));
CREATE INDEX tafsir_ayah_surah ON tafsir_ayah (surah, ayah, edition_id);
CREATE TABLE tafsir_margin (
    edition_id TEXT NOT NULL, place TEXT NOT NULL, volume TEXT NOT NULL, page INTEGER NOT NULL,
    text TEXT NOT NULL, PRIMARY KEY (edition_id, place));
CREATE TABLE tafsir_quote (
    edition_id TEXT NOT NULL, place TEXT NOT NULL, start_at INTEGER NOT NULL, end_at INTEGER NOT NULL,
    mark TEXT NOT NULL, surah INTEGER NOT NULL, ayah INTEGER NOT NULL, word INTEGER NOT NULL,
    to_surah INTEGER NOT NULL, to_ayah INTEGER NOT NULL, to_word INTEGER NOT NULL, how TEXT NOT NULL,
    PRIMARY KEY (edition_id, place, start_at));
CREATE INDEX tafsir_quote_ayah ON tafsir_quote (surah, ayah);
CREATE TABLE tafsir_verification (
    edition_id TEXT NOT NULL, place TEXT NOT NULL, print TEXT NOT NULL, verifier TEXT NOT NULL,
    verified_at TEXT NOT NULL);
CREATE INDEX tafsir_verification_place ON tafsir_verification (edition_id, place);
"""


# ---------------------------------------------------------------- reading (tested)

def page_of(page: str) -> tuple[str, int]:
    """'3:5' as its volume and page; no volume for a print in one volume."""
    volume, _, number = page.rpartition(":")
    return volume, int(number)


def read_starts(folder: Path) -> dict[str, str]:
    """pages.csv: place -> the pages its passage stands on ('306', '306-307'), where the user corrected them in
    the app (apply_edits.py writes it; the markers in the text stay). No file: nothing corrected."""
    path = folder / STARTS
    if not path.exists():
        return {}
    reader = csv.DictReader(io.StringIO(path.read_bytes().decode("utf-8")))
    if reader.fieldnames != STARTS_FIELDS:
        raise ValueError(f"{STARTS}: the columns are not {STARTS_FIELDS}")
    rows = [(r["place"], r["page"]) for r in reader]
    if len(dict(rows)) != len(rows) or any(page_spans.parse(p) is None for _, p in rows):
        raise ValueError(f"{STARTS}: a place listed twice, or not a page")
    return dict(rows)


def passage_rows(edition_id: str, files: list[tuple[str, str]], starts: dict[str, str] | None = None) -> list[tuple]:
    """One row per passage of the surah files (in order): the page it starts on is the last marker
    before it or its own first marker, the page it ends on its last marker; or both are the user's
    correction (starts, read_starts)."""
    starts = dict(starts or {})
    rows = []
    page = None
    seq = 0
    for _name, content in files:
        for place, text in read_records(content):
            surah, first, last, kind = parse_place(place)
            marks = PAGE_N.findall(text)
            starts_with_mark = PAGE_MARK.match(text) is not None
            first_page = marks[0] if starts_with_mark else page
            if marks:
                page = marks[-1]
            seq += 1
            last_page = page
            if place in starts:
                span = page_spans.parse(starts.pop(place))
                first_page, last_page = (str(span._replace(first=n, last=n)) for n in (span.first, span.last))
            rows.append((edition_id, place, seq, surah, first, last, first_page, last_page, text, kind))
    if starts:
        raise ValueError(f"{STARTS}: no such passage: {', '.join(sorted(starts)[:5])}")
    return rows


def pages_text(first_page: str | None, last_page: str | None) -> str:
    """The pages of a passage as the app says and corrects them: '3:5-7'; only the first if it ends in another volume."""
    if not first_page:
        return ""
    (volume, first), (other, last) = page_of(first_page), page_of(last_page or first_page)
    return str(page_spans.Span(first, last if other == volume else first, volume))


def link_rows(edition_id: str, content: str) -> list[tuple]:
    """links.csv as rows (edition_id, surah, ayah, place, how), as it is."""
    reader = csv.DictReader(io.StringIO(content))
    if reader.fieldnames != LINK_FIELDS:
        raise ValueError(f"links.csv: the columns are not {LINK_FIELDS}")
    return [(edition_id, int(r["surah"]), int(r["ayah"]), r["place"], r["how"]) for r in reader]


def check_links(passages: list[tuple], links: list[tuple], ayahs: list[tuple[int, int]]) -> list[str]:
    """Problems with the links: checks only, nothing is chosen."""
    errors = []
    kinds = {r[1]: r[9] for r in passages}
    ranges = {r[1]: (r[3], r[4], r[5]) for r in passages if r[9] == "ayahs"}
    in_range = {(s, x) for s, a, b in ranges.values() for x in range(a, b + 1)}
    seen = Counter((r[1], r[2], r[3]) for r in links)
    if any(n > 1 for n in seen.values()):
        errors.append("a link is listed twice")
    listed = {(r[1], r[2]) for r in links}
    for _, s, a, place, how in links:
        if place not in kinds:
            errors.append(f"{s}:{a} -> {place}: no such passage")
        elif kinds[place] != "ayahs":
            errors.append(f"{s}:{a} -> {place}: not a passage on ayahs")
        elif how == "passage":
            ps, pa, pb = ranges[place]
            if not (ps == s and pa <= a <= pb):
                errors.append(f"{s}:{a} -> {place}: not in the passage's range")
        elif how == "nearby":
            if (s, a) in in_range:
                errors.append(f"{s}:{a} -> {place}: nearby, but a passage's range has the ayah")
            elif ranges[place][0] != s:
                errors.append(f"{s}:{a} -> {place}: nearby, but in another surah")
        elif how == "continued":
            # A group that runs on past its surah's end (QUL, t04): the ayahs from the next surah's start.
            if (s, a) in in_range:
                errors.append(f"{s}:{a} -> {place}: continued, but a passage's range has the ayah")
            elif ranges[place][0] >= s:
                errors.append(f"{s}:{a} -> {place}: continued, but the passage is not in a surah before")
            elif a > 1 and (s, a - 1, place) not in seen:
                errors.append(f"{s}:{a} -> {place}: continued, but the ayah before is not")
        else:
            errors.append(f"{s}:{a} -> {place}: how is {how!r}")
    for place, (s, a, b) in ranges.items():
        for x in range(a, b + 1):
            if (s, x, place) not in seen:
                errors.append(f"{s}:{x} is in {place} but not listed with it")
    if listed != set(ayahs):
        errors.append(f"{len(set(ayahs) - listed)} ayahs have no link; {len(listed - set(ayahs))} links are to no ayah")
    return errors


MARKS = {"ornate": ("\ufd3f", "\ufd3e"), "paren": ("(", ")"), "plain": None}
HOWS = {"reference", "range", "surah", "unique"}


def quote_rows(edition_id: str, content: str) -> list[tuple]:
    """quotes.csv as rows (edition_id, place, start_at, end_at, mark, surah, ayah, word, to_surah,
    to_ayah, to_word, how), as it is."""
    reader = csv.DictReader(io.StringIO(content))
    if reader.fieldnames != QUOTE_FIELDS:
        raise ValueError(f"quotes.csv: the columns are not {QUOTE_FIELDS}")
    ints = ("start", "end", "surah", "ayah", "word", "to_surah", "to_ayah", "to_word")
    return [(edition_id, r["place"], *(int(r[k]) for k in ints[:2]), r["mark"], *(int(r[k]) for k in ints[2:]), r["how"])
            for r in reader]


def check_quotes(passages: list[tuple], quotes: list[tuple], words: set[tuple[int, int, int]]) -> list[str]:
    """Problems with the quotations: checks only, nothing is found or chosen."""
    errors = []
    texts = {r[1]: r[8] for r in passages}
    last: dict[str, int] = {}
    for _, place, s, e, mark, qs, qa, qw, ts, ta, tw, how in quotes:
        where = f"{place} {s}"
        text = texts.get(place)
        if text is None:
            errors.append(f"{where}: no such passage")
            continue
        if any(ord(c) > 0xFFFF for c in text):
            errors.append(f"{where}: the passage has a character outside the BMP, so the offsets are not UTF-16's")
        if not 0 <= s < e <= len(text):
            errors.append(f"{where}: the offsets are not inside the passage")
        elif s < last.get(place, 0):
            errors.append(f"{where}: out of order, or overlaps the quotation before")
        last[place] = max(last.get(place, 0), e)
        if mark not in MARKS:
            errors.append(f"{where}: mark is {mark!r}")
        elif MARKS[mark] and (text[s:s + 1], text[e - 1:e]) != MARKS[mark]:
            errors.append(f"{where}: a {mark} quotation does not start and end with its brackets")
        if (qs, qa, qw) not in words or (ts, ta, tw) not in words:
            errors.append(f"{where}: {qs}:{qa}:{qw}-{ts}:{ta}:{tw} is not a word of ours")
        elif (qs, qa, qw) > (ts, ta, tw):
            errors.append(f"{where}: the quotation ends before it starts")
        if how.removesuffix("+start") not in HOWS:
            errors.append(f"{where}: how is {how!r}")
    return errors


def margin_rows(edition_id: str, files: list[tuple[str, str]]) -> list[tuple]:
    rows = []
    for _name, content in files:
        for place, text in read_records(content):
            m = MARGIN.match(place)
            if not m:
                raise ValueError(f"not a margin key: {place}")
            rows.append((edition_id, place, m[1], int(m[2]), text))
    return rows


def edition_files(folder: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(name, content) of the surah files in order, and of the margin files in order."""
    read = lambda p: (p.name, p.read_bytes().decode("utf-8"))  # noqa: E731
    surahs = [read(p) for p in sorted(folder.glob("[0-9][0-9][0-9].md"))]
    margins = [read(p) for p in sorted(folder.glob("vol-*-margin.md"))]
    return surahs, margins


def passage_texts(folder: Path) -> dict[str, str]:
    """Every passage of an edition's surah files: its place -> its text as stored."""
    return {place: text for _, content in edition_files(folder)[0] for place, text in read_records(content)}


def seal_of(text: str) -> str:
    """A verified passage's seal: the SHA-256 of its text exactly as stored."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verification_rows(rows: list[dict], texts: dict[str, dict[str, str]], people: set[str] | dict[str, str],
                      editions: set[str]) -> tuple[list[tuple], list[str]]:
    """(edition_id, place, print, verifier, verified_at) of verified.csv's rows of [editions], and what is
    wrong with them. texts: edition -> its passages. The other rows are other texts' (14_text.py)."""
    t14 = load_script("14_text.py")
    out, errors = [], []
    for i, r in enumerate(rows, 2):
        if r["edition_id"] not in editions:
            continue
        where = f"verified.csv line {i}: {r['edition_id']} {r['at']}"
        text = texts.get(r["edition_id"], {}).get(r["at"])
        row = (r["edition_id"], r["at"], r["print"], r["verifier"], r["verified_at"])
        if text is None or r["note"]:
            errors.append(f"{where}: is not a passage")
        elif r["verifier"] not in people:
            errors.append(f"{where}: verifier {r['verifier']!r} is not in people.csv")
        elif not t14.VERIFIED_AT.fullmatch(r["verified_at"]):
            errors.append(f"{where}: verified_at must be a UTC time, 2026-12-19T02:31:06Z")
        elif r["seal"] != seal_of(text):
            errors.append(f"{where}: the text changed since it was verified")
        elif row in out:
            errors.append(f"{where}: listed twice")
        else:
            out.append(row)
    return out, errors


def read_verifications(root: Path, editions: list[str]) -> list[tuple]:
    """The tafsir's rows of data/text/verified.csv, checked; stops when one is wrong."""
    t14 = load_script("14_text.py")
    rows, errors = t14.read_csv(root / "verified.csv", t14.VERIFIED_FIELDS)
    people, more = t14.read_csv(root / "people.csv", t14.PEOPLE_FIELDS)
    errors += more
    mine = {r["edition_id"] for r in rows} & set(editions)
    texts = {eid: passage_texts(root / "tafsir" / eid) for eid in mine}
    out, more = verification_rows(rows, texts, {r["person_id"] for r in people}, mine)
    if errors + more:
        raise SystemExit("The verifications fail the checks:\n  " + "\n  ".join((errors + more)[:20]))
    return out


# ---------------------------------------------------------------- run

def main(argv: list[str] | None = None) -> int:
    utf8_console()
    with (TEXT_DIR / "editions.csv").open(encoding="utf-8", newline="") as f:
        editions = list(csv.DictReader(f))
    verified = read_verifications(TEXT_DIR.parent, [e["edition_id"] for e in editions])
    con = sqlite3.connect(CONTENT_DB)
    try:
        ayahs = [(s, a) for s, a in con.execute("SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no, ayah_no")]
        words = set(con.execute("SELECT surah_no, ayah_no, word_position FROM word WHERE kind = 'word'"))
        for t in TABLES:
            con.execute(f"DROP TABLE IF EXISTS {t}")
        con.executescript(SCHEMA)
        report = []
        sources = [TEXT_DIR / "editions.csv", TEXT_DIR.parent / "verified.csv"]
        for e in editions:
            eid = e["edition_id"]
            folder = TEXT_DIR / eid
            about = (folder / "edition.json").read_text(encoding="utf-8")
            if json.loads(about).get("edition_id") != eid:
                raise SystemExit(f"{eid}: edition.json is not this edition's")
            con.execute("INSERT INTO tafsir_edition VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (eid, e["work"], e["title"], e["author"], e["print"], e["source"], e["shamela_id"],
                         e["ayahs_by"], e["left_out"], about))
            surah_files, margin_files = edition_files(folder)
            sources += [folder / "edition.json", folder / "links.csv"] + [folder / n for n, _ in surah_files + margin_files]
            passages = passage_rows(eid, surah_files, read_starts(folder))
            if (folder / STARTS).exists():
                sources.append(folder / STARTS)
            links = link_rows(eid, (folder / "links.csv").read_bytes().decode("utf-8"))
            errors = check_links(passages, links, ayahs)
            if errors:
                raise SystemExit(f"{eid}: links.csv fails the checks:\n  " + "\n  ".join(errors[:20]))
            margins = margin_rows(eid, margin_files)
            quotes = []
            if (folder / "quotes.csv").exists():
                sources.append(folder / "quotes.csv")
                quotes = quote_rows(eid, (folder / "quotes.csv").read_bytes().decode("utf-8"))
                errors = check_quotes(passages, quotes, words)
                if errors:
                    raise SystemExit(f"{eid}: quotes.csv fails the checks:\n  " + "\n  ".join(errors[:20]))
            con.executemany("INSERT INTO tafsir_passage VALUES (?,?,?,?,?,?,?,?,?,?)", passages)
            con.executemany("INSERT INTO tafsir_ayah VALUES (?,?,?,?,?)", links)
            con.executemany("INSERT INTO tafsir_margin VALUES (?,?,?,?,?)", margins)
            con.executemany("INSERT INTO tafsir_quote VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", quotes)
            # Read back: the database's text is the files' text.
            back = "".join(t for (t,) in con.execute(
                "SELECT text FROM tafsir_passage WHERE edition_id = ? ORDER BY seq", (eid,)))
            if back != "".join(t for _, c in surah_files for _, t in read_records(c)):
                raise SystemExit(f"{eid}: the database's passages are not the files' text")
            how = Counter(r[4] for r in links)
            linked = {(r[1], r[2]) for r in links}
            report.append({
                "edition": eid, "passages": len(passages),
                "surah_openings": sum(1 for r in passages if r[9] == "surah_intro"),
                "surah_endings": sum(1 for r in passages if r[9] == "surah_ending"),
                "intro": sum(1 for r in passages if r[9] == "work_intro"),
                "ayahs_linked": len(linked), "ayahs_not_linked": len(ayahs) - len(linked),
                "links_in_range": how["passage"], "links_nearby": how["nearby"],
                "ayahs_in_two_passages": sum(1 for v in Counter((r[1], r[2]) for r in links).values() if v > 1),
                "passages_without_page": sum(1 for r in passages if r[6] is None),
                "margin_records": len(margins),
                "quotes": len(quotes), "ayahs_quoted": len({(r[5], r[6]) for r in quotes}),
                "verified": len({r[1] for r in verified if r[0] == eid}),
            })
        con.executemany("INSERT INTO tafsir_verification VALUES (?,?,?,?,?)", verified)
        record_provenance(con, TABLES, sources, PROJECT_ROOT, SCRIPT, VERSION)
        con.commit()
    finally:
        con.close()
    write_report(report, REPORTS_DIR / "t02_tafsir_db.md")
    for r in report:
        print(f"{r['edition']}: {r['passages']} passages; ayahs linked {r['ayahs_linked']} "
              f"({r['links_nearby']} by the nearest passage); margins {r['margin_records']}; "
              f"quotations {r['quotes']}; verified {r['verified']}")
    return 0


def write_report(report: list[dict], path: Path) -> None:
    cols = [k for k in report[0] if k != "edition"]
    lines = [f"# {SCRIPT} v{VERSION}", "", "| edition | " + " | ".join(c.replace("_", " ") for c in cols) + " |",
             "|---|" + "---:|" * len(cols)]
    lines += [f"| {r['edition']} | " + " | ".join(str(r[c]) for c in cols) + " |" for r in report]
    lines += ["", "The database's passages were read back and equal the files' text. The links are links.csv as it is, "
              "checked: every ayah linked, every place a passage, every passage link in its range. The quotations are "
              "quotes.csv as it is, checked: offsets inside their passage and in order, brackets where the mark says, "
              "words of our Quran."]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
