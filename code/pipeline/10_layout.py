"""10 - Mushaf page layout (plan sections 4 and 6, script 10).

Places every word on its page and line of the KFGQPC V1 (1405H print)
15-line mushaf, using QUL's layout table, stores the non-word lines
(surah headers, basmala) the app needs to draw a page, and stores each
word's V1 glyph code: the characters that draw the word in its page's
V1 font (p1.ttf..p604.ttf).

Reads
    tarteel/qpc-v1-15-lines.db        V1 layout (raw): one row per line with
                                      line type, centring and first/last word id
    tarteel/qpc-v1-glyph-codes-wbw.db V1 glyph codes (raw): one row per word id
    tanzil/quran-data.xml             Tanzil's metadata: each ayah's page (cross-check)
    output/content/content.sqlite     word (built by 01)

Checks (any failure: exit code 1, nothing written)
    info      604 pages of 15 lines (sample run: pages 1..n)
    pages     lines 1..15 on every page, 1..8 on pages 1 and 2
    lines     type is ayah, surah_name or basmallah; ayah lines have a
              first and last word id (first <= last) and no surah;
              surah_name lines have a surah 1..114 and no words;
              basmallah lines have neither
    words     every word id of the word table exactly once, in order
              (ayah-end markers included); no id the word table lacks
    headers   surahs appear in order, each header followed by a basmala
              (except surahs 1 and 9) and then that surah's first word
    pages     every ayah starts on the page Tanzil's metadata gives
    glyphs    one row per word id of the word table, no more; its location,
              surah, ayah and word number equal our word key; code not empty

Writes (the rows of mushaf 'madinah' only; tables in quran_schema.py)
    mushaf, mushaf_name             the mushaf: 604 pages of 15 lines, font qpc_v1
    mushaf_word(mushaf_id, word_id, page, line, text, glyph)
                                    every word: its page and line, its KFGQPC
                                    Hafs text (word.text) and its V1 glyph code
    mushaf_line(mushaf_id, page, line, line_type, is_centered, surah_no,
                first_word_id, last_word_id)      one row per layout line

Reports
    output/reports/10_layout.md     counts and keys only (no text)

Console output is counts and keys only, never source text.

Usage (from the project root, after 01)
    python code/pipeline/10_layout.py
    python code/pipeline/10_layout.py --samples
"""

from __future__ import annotations

import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import quran_schema  # noqa: E402

t01 = common.load_script("01_text_import.py")

SCRIPT = "10_layout.py"
VERSION = "2.0"

LAYOUT_DB = Path("tarteel") / "qpc-v1-15-lines.db"
GLYPH_DB = Path("tarteel") / "qpc-v1-glyph-codes-wbw.db"
MUSHAF = ("madinah", 604, 15, "qpc_v1")  # mushaf_id, pages, lines per page, font
# provenance names of the tables and columns before 2.0 (word.page, word.glyph_v1, mushaf_line)
OLD_PROVENANCE = ["mushaf_line", "word.page_line", "word.glyph_v1"]
NAMES = [("en", "Madinah (Uthmani)", 1)]
PAGES = 604
LINES_PER_PAGE = 15
SHORT_PAGES = {1: 8, 2: 8}
SURAHS = 114
NO_BASMALA = {1, 9}  # surah 1's basmala is its first ayah; surah 9 has none
LINE_TYPES = ("ayah", "surah_name", "basmallah")


@dataclass
class Line:
    page: int
    line: int
    kind: str
    centered: int
    first: int | None
    last: int | None
    surah: int | None


@dataclass
class Word:
    key: str
    surah: int
    ayah: int
    position: int
    kind: str


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    stats: Counter = field(default_factory=Counter)
    place: dict[int, tuple[int, int]] = field(default_factory=dict)  # word_id -> (page, line)


def _int(value) -> int | None:
    """The layout table stores missing numbers as ''."""
    if value is None or value == "":
        return None
    return int(value)


def load_layout(path: Path) -> tuple[tuple, list[Line]]:
    con = common.open_raw_sqlite(path)
    try:
        info = con.execute("SELECT name, number_of_pages, lines_per_page, font_name FROM info").fetchall()
        rows = con.execute(
            "SELECT page_number, line_number, line_type, is_centered, first_word_id, last_word_id, surah_number "
            "FROM pages ORDER BY page_number, line_number").fetchall()
    finally:
        con.close()
    lines = [Line(int(p), int(n), t, int(c or 0), _int(f), _int(la), _int(s)) for p, n, t, c, f, la, s in rows]
    return (info[0] if len(info) == 1 else None), lines


def load_glyphs(path: Path) -> list[tuple]:
    con = common.open_raw_sqlite(path)
    try:
        return con.execute("SELECT id, location, surah, ayah, word, text FROM words ORDER BY id").fetchall()
    finally:
        con.close()


def check_glyphs(rows: list[tuple], words: dict[int, Word], res: Result) -> dict[int, str]:
    """Glyph rows must match the word table one to one, by id and by key."""
    seen = Counter(r[0] for r in rows)
    repeated = sorted(i for i, n in seen.items() if n > 1)
    missing = sorted(set(words) - set(seen))
    unknown = sorted(set(seen) - set(words))
    mismatched, empty = [], []
    for qid, location, s, a, w, text in rows:
        word = words.get(qid)
        if word is None:
            continue
        if location != word.key or f"{s}:{a}:{w}" != word.key:
            mismatched.append(word.key)
        if not text or not text.strip():
            empty.append(word.key)
    problems = [f"{len(x)} {what}" + (f" (first {x[0]})" if x else "")
                for what, x in (("repeated ids", repeated), ("word ids missing", missing),
                                ("ids not in the word table", unknown), ("keys differ", mismatched),
                                ("empty codes", empty)) if x]
    if problems:
        res.errors.append("glyphs: " + ", ".join(problems))
        return {}
    glyphs = {r[0]: r[5] for r in rows}
    lengths = Counter(len(g) for g in glyphs.values())
    res.checks.append(f"glyphs: {len(glyphs)} V1 glyph codes, one per word id, every key equal to ours")
    for n in sorted(lengths):
        res.stats[f"glyph codes of {n} character{'s' if n > 1 else ''}"] = lengths[n]
    return glyphs


def load_content(db: Path, raw: Path) -> tuple[dict[int, Word], dict[tuple[int, int], int], dict[int, str]]:
    """The words (word_id -> Word), the page each of their ayahs starts on in Tanzil's metadata,
    and each word's KFGQPC Hafs text."""
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        words, text = {}, {}
        for q, s, a, p, kind, t in con.execute(
                "SELECT word_id, surah_no, ayah_no, word_position, kind, text FROM word"):
            words[q] = Word(f"{s}:{a}:{p}", s, a, p, kind)
            text[q] = t
    finally:
        con.close()
    ayahs = {(w.surah, w.ayah) for w in words.values()}
    pages = {k: v["page"] for k, v in t01.tanzil_positions(raw).items() if k in ayahs}
    return words, pages, text


def check(info: tuple | None, lines: list[Line], words: dict[int, Word],
          ayah_pages: dict[tuple[int, int], int], partial: bool) -> Result:
    res = Result()
    err = res.errors.append

    # Info row
    if info is None:
        err("info: expected exactly one row")
    elif (info[1], info[2]) != (PAGES, LINES_PER_PAGE):
        err(f"info: {info[1]} pages of {info[2]} lines, expected {PAGES} of {LINES_PER_PAGE}")

    # Pages and line numbers
    by_page: dict[int, list[int]] = defaultdict(list)
    for ln in lines:
        by_page[ln.page].append(ln.line)
    last_page = max(by_page) if partial and by_page else PAGES
    if sorted(by_page) != list(range(1, last_page + 1)):
        missing = sorted(set(range(1, last_page + 1)) - set(by_page))
        extra = sorted(set(by_page) - set(range(1, last_page + 1)))
        err(f"pages: not 1..{last_page} ({len(missing)} missing, first {missing[:5]}; "
            f"{len(extra)} unexpected, first {extra[:5]})")
    bad = [p for p, ns in sorted(by_page.items())
           if ns != list(range(1, SHORT_PAGES.get(p, LINES_PER_PAGE) + 1))]
    if bad:
        err(f"pages: lines not 1..15 (1..8 on pages 1-2) on {len(bad)} pages, first {bad[:5]}")
    else:
        res.checks.append(f"pages: {len(by_page)} pages, lines 1..15 on each (1..8 on pages 1-2)")

    # Line fields
    bad_lines = []
    for ln in lines:
        where = f"page {ln.page} line {ln.line}"
        if ln.kind not in LINE_TYPES:
            bad_lines.append(f"{where}: unknown type")
        elif ln.kind == "ayah":
            if ln.first is None or ln.last is None or ln.first > ln.last or ln.surah is not None:
                bad_lines.append(f"{where}: ayah line needs first <= last word id and no surah")
        elif ln.kind == "surah_name":
            if ln.surah is None or not 1 <= ln.surah <= SURAHS or ln.first is not None or ln.last is not None:
                bad_lines.append(f"{where}: surah header needs a surah 1..{SURAHS} and no words")
        elif ln.first is not None or ln.last is not None or ln.surah is not None:
            bad_lines.append(f"{where}: basmala line must have no words and no surah")
    if bad_lines:
        err(f"lines: {len(bad_lines)} malformed, first: {'; '.join(bad_lines[:5])}")
        return res  # word checks below need well-formed lines
    res.checks.append(f"lines: {len(lines)} lines, every one well formed")

    # Every word id once, in order
    sequence: list[int] = []
    for ln in lines:
        if ln.kind == "ayah":
            for qid in range(ln.first, ln.last + 1):
                sequence.append(qid)
                res.place.setdefault(qid, (ln.page, ln.line))
    expected = sorted(words)
    if sequence != expected:
        seen = Counter(sequence)
        repeated = sorted(q for q, n in seen.items() if n > 1)
        missing = sorted(set(expected) - set(seen))
        unknown = sorted(set(seen) - set(expected))
        out_of_order = next((i for i in range(1, len(sequence)) if sequence[i] <= sequence[i - 1]), None)
        detail = [f"{len(repeated)} repeated", f"{len(missing)} missing", f"{len(unknown)} not in the word table"]
        if missing:
            detail.append(f"first missing {words[missing[0]].key}")
        if unknown:
            detail.append(f"first unknown id {unknown[0]}")
        if out_of_order is not None:
            detail.append(f"order breaks at id {sequence[out_of_order]}")
        err("words: word ids not each exactly once in order (" + ", ".join(detail) + ")")
        return res
    res.checks.append(f"words: {len(sequence)} word ids (ayah-end markers included) each once, in reading order")

    # Surah headers
    problems, order = [], []
    for i, ln in enumerate(lines):
        if ln.kind != "surah_name":
            continue
        order.append(ln.surah)
        rest = lines[i + 1:i + 3]
        want_basmala = ln.surah not in NO_BASMALA
        has_basmala = bool(rest) and rest[0].kind == "basmallah"
        nxt = rest[1] if want_basmala and len(rest) > 1 else (rest[0] if rest else None)
        first = words.get(nxt.first) if nxt is not None and nxt.kind == "ayah" else None
        if has_basmala != want_basmala or first is None or (first.surah, first.ayah, first.position) != (ln.surah, 1, 1):
            problems.append(f"{ln.surah} (page {ln.page} line {ln.line})")
    if order != list(range(1, len(order) + 1)) or (not partial and len(order) != SURAHS):
        err(f"headers: {len(order)} surah headers, not surahs 1..{SURAHS} in order")
    if problems:
        err(f"headers: not followed by basmala and first word for surahs {', '.join(problems[:10])}")
    if not problems and order == list(range(1, len(order) + 1)):
        res.checks.append(f"headers: {len(order)} surah headers in order, each followed by "
                          "its basmala (none for 1 and 9) and first word")

    # Ayah start page against Tanzil's page from 01
    starts: dict[tuple[int, int], int] = {}
    for qid in sequence:
        w = words[qid]
        starts.setdefault((w.surah, w.ayah), res.place[qid][0])
    differ = sorted(k for k, p in ayah_pages.items() if starts.get(k) != p)
    if differ:
        s, a = differ[0]
        err(f"pages: {len(differ)} ayahs start on a different page than Tanzil's metadata, "
            f"first {s}:{a} (layout {starts.get((s, a))}, Tanzil {ayah_pages[(s, a)]})")
    else:
        res.checks.append(f"pages: all {len(ayah_pages)} ayahs start on the page given by Tanzil's metadata")

    # Counts
    st = res.stats
    st["pages"] = len(by_page)
    for ln in lines:
        st[f"lines: {ln.kind}"] += 1
        st["lines centred"] += ln.centered
    st["words placed (kind word)"] = sum(1 for q in sequence if words[q].kind == "word")
    st["words placed (kind ayah_end)"] = sum(1 for q in sequence if words[q].kind == "ayah_end")
    lines_of_ayah: dict[tuple[int, int], set] = defaultdict(set)
    pages_of_ayah: dict[tuple[int, int], set] = defaultdict(set)
    for qid in sequence:
        w = words[qid]
        lines_of_ayah[(w.surah, w.ayah)].add(res.place[qid])
        pages_of_ayah[(w.surah, w.ayah)].add(res.place[qid][0])
    st["ayahs on more than one line"] = sum(1 for v in lines_of_ayah.values() if len(v) > 1)
    st["ayahs continuing onto the next page"] = sum(1 for v in pages_of_ayah.values() if len(v) > 1)
    return res


def per_line_counts(lines: list[Line]) -> list[int]:
    return [ln.last - ln.first + 1 for ln in lines if ln.kind == "ayah"]


def run(raw: Path, db: Path, reports: Path, partial: bool) -> int:
    layout_path, glyph_path = raw / LAYOUT_DB, raw / GLYPH_DB
    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    for p, hint in ((layout_path, ""), (glyph_path, ""), (raw / t01.METADATA_XML, ""), (db, " (run 01 first)")):
        if not p.exists():
            print(f"  FAIL missing input {p}{hint}")
            return 1
    info, lines = load_layout(layout_path)
    words, ayah_pages, text = load_content(db, raw)
    res = check(info, lines, words, ayah_pages, partial)
    glyphs = check_glyphs(load_glyphs(glyph_path), words, res)
    if res.errors:
        for e in res.errors:
            print(f"  FAIL {e}")
        print("Nothing written.")
        return 1

    mushaf_id = MUSHAF[0]
    con = common.connect(db)
    try:
        quran_schema.ensure(con, ["mushaf", "mushaf_name", "mushaf_word", "mushaf_line"])
        with con:
            con.execute("DELETE FROM mushaf_word WHERE mushaf_id = ?", (mushaf_id,))
            con.execute("DELETE FROM mushaf_line WHERE mushaf_id = ?", (mushaf_id,))
            con.execute("DELETE FROM mushaf_name WHERE mushaf_id = ?", (mushaf_id,))
            con.execute("INSERT INTO mushaf VALUES (?,?,?,?) ON CONFLICT (mushaf_id) DO UPDATE SET "
                        "page_count = excluded.page_count, lines_per_page = excluded.lines_per_page, "
                        "font = excluded.font", MUSHAF)
            con.executemany("INSERT INTO mushaf_name VALUES (?,?,?,?)", [(mushaf_id, *n) for n in NAMES])
            con.executemany("INSERT INTO mushaf_line VALUES (?,?,?,?,?,?,?,?)", [
                (mushaf_id, ln.page, ln.line, ln.kind, ln.centered, ln.surah, ln.first, ln.last) for ln in lines])
            con.executemany("INSERT INTO mushaf_word VALUES (?,?,?,?,?,?)",
                            [(mushaf_id, q, p, n, text[q], glyphs[q]) for q, (p, n) in sorted(res.place.items())])
            placed = con.execute("SELECT count(*) FROM mushaf_word WHERE mushaf_id = ?", (mushaf_id,)).fetchone()[0]
            if placed != len(words):
                raise RuntimeError(f"{placed} words placed of {len(words)}")
            con.execute("ANALYZE")
            common.record_provenance(con, ["mushaf.madinah", "mushaf_line.madinah", "mushaf_word.madinah.page_line"], [layout_path],
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
            common.record_provenance(con, ["mushaf_word.madinah.glyph"], [glyph_path],
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
            con.executemany("DELETE FROM provenance WHERE table_name = ?", [(t,) for t in OLD_PROVENANCE])
    except RuntimeError as e:
        print(f"  FAIL {e}")
        print("Nothing written.")
        return 1
    finally:
        con.close()

    counts = per_line_counts(lines)
    write_report(reports, res, info, counts, layout_path, glyph_path, partial)
    for c in res.checks:
        print(f"  ok   {c}")
    for k in sorted(res.stats):
        print(f"  {k:40} {res.stats[k]:7,d}")
    print(f"Report: {reports / '10_layout.md'}")
    return 0


def write_report(reports: Path, res: Result, info: tuple, counts: list[int],
                 layout_path: Path, glyph_path: Path, partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    words_per_line = [("fewest", min(counts)), ("median", statistics.median(counts)), ("most", max(counts))]
    lines = [
        "# 10 Mushaf page layout", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run** (data/samples)." if partial else "Full run on data/raw."), "",
        f"Layout: {info[0]} ({info[1]} pages, {info[2]} lines, font name `{info[3]}`).", "",
        "Counts and keys only.", "",
        "## Checks", "",
        *[f"- passed: {c}" for c in res.checks], "",
        "## Counts", "",
        "| Measure | Count |", "| --- | ---: |",
        *[f"| {k} | {v:,} |" for k, v in sorted(res.stats.items())],
        *[f"| words per ayah line, {name} (ayah-end markers count as words) | {v:g} |" for name, v in words_per_line],
        "",
        "## Written", "",
        "- `mushaf`, `mushaf_name`: the row of mushaf `madinah`",
        "- `mushaf_word`: page, line, KFGQPC Hafs text and V1 glyph code for every word (mushaf `madinah`)",
        "- `mushaf_line`: one row per layout line (type, centring, surah for headers, first and last word id)", "",
        "## Sources", "", "| File | SHA-256 |", "| --- | --- |",
        f"| `{LAYOUT_DB.as_posix()}` | `{common.sha256_of(layout_path)}` |",
        f"| `{GLYPH_DB.as_posix()}` | `{common.sha256_of(glyph_path)}` |",
    ]
    (reports / "10_layout.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(common.SAMPLES_DIR, out / "content.sqlite", out / "reports", partial=True)
    return run(common.RAW_DIR, common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
