"""02 - Word numbering check (plan section 5, script 02).

Splits nothing and writes nothing to the database. It checks that every
source numbers the words of each ayah the way our word keys do (the
KFGQPC/QUL word-by-word text imported by 01), so later scripts can attach
data by key ('s:a:w') safely.

Reads
    output/content/content.sqlite            word, ayah (built by 01)
    quranic-corpus-morphology-0.4.txt        QAC (raw), for script 03
    tarteel/qpc-v1-15-lines.db               V1 15-line page layout (raw), for script 10

Checks (any failure: exit code 1)
    QAC     every ayah present; words and segments numbered 1..n without gaps
    layout  every word id exactly once, in order; lines 1..15 on every page
            (1..8 on pages 1 and 2); each surah header followed by that
            surah's first ayah, with a basmala line except for surahs 1 and 9

QAC word map
    data/overrides/qac_word_map.csv says, where QAC writes one word and the
    KFGQPC text more than one, which QAC segment belongs to which of our
    words (QAC words after it move up). 02 applies it and requires the
    mapped ayah to match our words letter for letter; anything else fails.
    Script 03 uses the same mapping (qac_words_by_our_position).

Compares (reported for review)
    QAC     word count per ayah, and each word's letters (rasm) against the
            KFGQPC word with the same key. "spelling differs" = same
            numbering, different letters; "numbering differs" = words added,
            dropped, split or merged, so keys after it would point at the
            wrong word.
    Tanzil  word count per ayah (after 01's grouping of KFGQPC words that
            contain a space).
    layout  page on which each ayah starts, against Tanzil's metadata
            from Tanzil's metadata.

Reports
    output/reports/02_word_numbering.md   counts and keys only (no text)
    output/reports/02_word_numbering.csv  each difference with both forms

Console output is counts, keys and code points only, never source text.

Usage (from the project root, after 01)
    python code/pipeline/02_word_numbering_check.py
    python code/pipeline/02_word_numbering_check.py --samples
"""

from __future__ import annotations

import argparse
import csv
import difflib
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arabic  # noqa: E402
import common  # noqa: E402

t01 = common.load_script("01_text_import.py")

SCRIPT = "02_word_numbering_check.py"
VERSION = "1.1"

QAC_FILE = Path("quranic-corpus-morphology-0.4.txt")
LAYOUT_DB = Path("tarteel/qpc-v1-15-lines.db")
SHORT_PAGES = {1: 8, 2: 8}   # al-Fatiha and the opening of al-Baqara
LINES_PER_PAGE = 15

Key = tuple[int, int]
QAC_ROW = re.compile(r"^\((\d+):(\d+):(\d+):(\d+)\)\t([^\t]*)\t")


@dataclass
class Word:
    qul_id: int
    position: int
    kind: str
    text: str


@dataclass
class Diff:
    source: str      # QAC | Tanzil | layout
    category: str
    key: str
    kfgqpc: str      # our side (Arabic)
    other: str       # the other source's form (QAC: Buckwalter)
    detail: str      # counts / code points only


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    diffs: list[Diff] = field(default_factory=list)
    stats: Counter = field(default_factory=Counter)


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------

def load_content(db: Path, raw: Path | None = None) -> tuple[dict[Key, list[Word]], dict[Key, tuple[str, int]]]:
    """The words of each ayah, and each ayah's Tanzil text and the page it starts on in
    Tanzil's metadata (read from [raw]; 0 without it)."""
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        words: dict[Key, list[Word]] = defaultdict(list)
        for s, a, qid, pos, kind, text in con.execute(
                "SELECT surah_no, ayah_no, word_id, word_position, kind, text FROM word ORDER BY word_id"):
            words[(s, a)].append(Word(qid, pos, kind, text))
        texts = con.execute("SELECT surah_no, ayah_no, text_tanzil FROM ayah ORDER BY surah_no, ayah_no").fetchall()
    finally:
        con.close()
    pages = {k: v["page"] for k, v in t01.tanzil_positions(raw).items()} if raw else {}
    return dict(words), {(s, a): (t, pages.get((s, a), 0)) for s, a, t in texts}


def load_qac(path: Path, res: Result) -> tuple[dict[Key, dict[int, list[str]]], set[str]]:
    """(surah, ayah) -> word number -> segment forms (Buckwalter), in order."""
    qac: dict[Key, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    seg_numbers: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    unknown: set[str] = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            m = QAC_ROW.match(line)
            if not m:
                continue
            s, a, w, seg = map(int, m.groups()[:4])
            qac[(s, a)][w].append(m.group(5))
            seg_numbers[(s, a, w)].append(seg)
            unknown |= arabic.from_buckwalter(m.group(5))[1]
    bad_words = [k for k, ws in qac.items() if sorted(ws) != list(range(1, len(ws) + 1))]
    bad_segs = [k for k, segs in seg_numbers.items() if segs != list(range(1, len(segs) + 1))]
    if bad_words:
        res.errors.append(f"QAC: word numbers not 1..n in {len(bad_words)} ayahs, first {bad_words[0][0]}:{bad_words[0][1]}")
    if bad_segs:
        b = bad_segs[0]
        res.errors.append(f"QAC: segment numbers not 1..n in {len(bad_segs)} words, first {b[0]}:{b[1]}:{b[2]}")
    return {k: dict(v) for k, v in qac.items()}, unknown


def load_layout(path: Path) -> list[tuple]:
    con = common.open_raw_sqlite(path)
    try:
        return con.execute(
            "SELECT page_number, line_number, line_type, first_word_id, last_word_id, surah_number "
            "FROM pages ORDER BY page_number, line_number").fetchall()
    finally:
        con.close()


# --------------------------------------------------------------------------
# QAC
# --------------------------------------------------------------------------

def qac_word_rasm(segments: list[str]) -> str:
    return arabic.rasm(arabic.from_buckwalter("".join(segments))[0])


# --------------------------------------------------------------------------
# QAC word map (data/overrides/qac_word_map.csv)
# --------------------------------------------------------------------------
# Where QAC writes one word and the KFGQPC text two (or more), the map says
# which QAC segment belongs to which of our words. QAC words after a mapped
# word in the same ayah move up accordingly. Neither source file is changed.

WORD_MAP_FILE = "qac_word_map.csv"
WordMap = dict[Key, dict[int, list[tuple[int, int]]]]   # ayah -> QAC word -> [(segment, our position)]


def load_word_map(path: Path, res: Result) -> WordMap:
    wmap: WordMap = defaultdict(lambda: defaultdict(list))
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            try:
                qs, qa, qw = map(int, row["qac_word"].split(":"))
                os_, oa, ow = map(int, row["our_key"].split(":"))
                seg = int(row["qac_segment"])
            except (KeyError, ValueError):
                res.errors.append(f"{path.name} line {n}: cannot read qac_word / qac_segment / our_key")
                continue
            if (qs, qa) != (os_, oa):
                res.errors.append(f"{path.name} line {n}: QAC word and our key are in different ayahs")
                continue
            wmap[(qs, qa)][qw].append((seg, ow))
    return {k: {w: sorted(v) for w, v in ws.items()} for k, ws in wmap.items()}


def qac_words_by_our_position(qac_ayah: dict[int, list[str]],
                              ayah_map: dict[int, list[tuple[int, int]]]) -> list[list[str]]:
    """QAC segments of one ayah grouped by OUR word position (index 0 = our
    word 1). Unmapped QAC words keep their order. Raises ValueError if a
    mapping does not cover a word's segments 1..n or does not continue the
    word sequence."""
    out: list[list[str]] = []
    for w in sorted(qac_ayah):
        segs = qac_ayah[w]
        if w not in ayah_map:
            out.append(list(segs))
            continue
        entries = ayah_map[w]
        if [s for s, _ in entries] != list(range(1, len(segs) + 1)):
            raise ValueError(f"QAC word {w}: map covers segments {[s for s, _ in entries]}, word has {len(segs)}")
        targets = sorted({p for _, p in entries})
        if targets != list(range(len(out) + 1, len(out) + 1 + len(targets))) or \
                [p for _, p in entries] != sorted(p for _, p in entries):
            raise ValueError(f"QAC word {w}: mapped positions {targets} do not follow word {len(out)}")
        for t in targets:
            out.append([segs[s - 1] for s, p in entries if p == t])
    unknown = set(ayah_map) - set(qac_ayah)
    if unknown:
        raise ValueError(f"mapped QAC words {sorted(unknown)} do not exist")
    return out


def check_qac(words: dict[Key, list[Word]], qac: dict[Key, dict[int, list[str]]],
              keys: list[Key], res: Result, wmap: WordMap | None = None) -> None:
    wmap = wmap or {}
    missing = [k for k in keys if k not in qac]
    extra = [k for k in qac if k not in words]
    if missing:
        res.errors.append(f"QAC: {len(missing)} ayahs missing, first {missing[0][0]}:{missing[0][1]}")
    if extra:
        res.errors.append(f"QAC: {len(extra)} ayahs not in the word table, first {extra[0][0]}:{extra[0][1]}")
    stale = [k for k in wmap if k not in qac and k in set(keys)]
    if stale:
        res.errors.append(f"{WORD_MAP_FILE}: ayahs {stale[:5]} not in QAC")

    for key in keys:
        if key not in qac:
            continue
        kw = [w for w in words[key] if w.kind == "word"]
        res.stats["QAC words"] += len(qac[key])
        if key in wmap:
            try:
                qw = qac_words_by_our_position(qac[key], wmap[key])
            except ValueError as e:
                res.errors.append(f"{WORD_MAP_FILE}: {key[0]}:{key[1]}: {e}")
                continue
            ok = [arabic.rasm(w.text) for w in kw] == [qac_word_rasm(s) for s in qw]
            if not ok:
                res.errors.append(f"{WORD_MAP_FILE}: {key[0]}:{key[1]} still differs from our words after mapping")
                continue
            res.stats[f"QAC ayahs aligned by {WORD_MAP_FILE}"] += 1
            continue
        qw = [qac[key][n] for n in sorted(qac[key])]
        k_rasm = [arabic.rasm(w.text) for w in kw]
        q_rasm = [qac_word_rasm(segs) for segs in qw]
        if k_rasm == q_rasm:
            res.stats["QAC ayahs identical"] += 1
            continue
        ops = difflib.SequenceMatcher(None, k_rasm, q_rasm, autojunk=False).get_opcodes()
        same_numbering = all(op == "equal" or (i2 - i1) == (j2 - j1) for op, i1, i2, j1, j2 in ops)
        if same_numbering:
            res.stats["QAC ayahs with spelling differences"] += 1
            for i, (a, b) in enumerate(zip(k_rasm, q_rasm)):
                if a != b:
                    res.stats["QAC words spelled differently"] += 1
                    res.diffs.append(Diff("QAC", "spelling differs", f"{key[0]}:{key[1]}:{i + 1}",
                                          kw[i].text, "".join(qw[i]),
                                          f"K[{arabic.codepoints(a)}] Q[{arabic.codepoints(b)}]"))
            continue
        res.stats["QAC ayahs with numbering differences"] += 1
        for op, i1, i2, j1, j2 in ops:
            if op == "equal":
                continue
            res.diffs.append(Diff(
                "QAC", "numbering differs", f"{key[0]}:{key[1]}:{i1 + 1}-{i2}",
                " ".join(w.text for w in kw[i1:i2]), " ".join("".join(s) for s in qw[j1:j2]),
                f"{op}: KFGQPC words {i1 + 1}-{i2} ({i2 - i1}), QAC words {j1 + 1}-{j2} ({j2 - j1}); "
                f"ayah has {len(kw)} vs {len(qw)} words"))
    if not missing and not extra:
        res.checks.append(f"QAC: all {len(keys)} ayahs present, words and segments numbered without gaps")


# --------------------------------------------------------------------------
# Tanzil
# --------------------------------------------------------------------------

def check_tanzil(words: dict[Key, list[Word]], ayahs: dict[Key, tuple[str, int]],
                 keys: list[Key], res: Result) -> None:
    for key in keys:
        kw = [t01.KWord(w.qul_id, key[0], key[1], w.position, "", w.text)
              for w in words[key] if w.kind == "word"]
        tw = t01.tanzil_words(ayahs[key][0])
        if t01.group_to_kfgqpc(tw, kw) is None:
            res.stats["Tanzil ayahs with a different word count"] += 1
            res.diffs.append(Diff("Tanzil", "numbering differs", f"{key[0]}:{key[1]}",
                                  " ".join(w.text for w in kw), ayahs[key][0],
                                  f"KFGQPC {len(kw)} words, Tanzil {len(tw)} pieces"))
        else:
            res.stats["Tanzil ayahs with the same word count"] += 1


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------

def check_layout(rows: list[tuple], words: dict[Key, list[Word]], ayahs: dict[Key, tuple[str, int]],
                 keys: list[Key], res: Result) -> None:
    by_id = {w.qul_id: (key, w) for key, ws in words.items() for w in ws}
    errors_before = len(res.errors)

    # Lines on each page are 1..n, n = 15 (8 on pages 1 and 2).
    lines: dict[int, list[int]] = defaultdict(list)
    for page, line, *_ in rows:
        lines[page].append(line)
    bad_pages = [p for p, ls in lines.items()
                 if ls != list(range(1, SHORT_PAGES.get(p, LINES_PER_PAGE) + 1))]
    if bad_pages:
        res.errors.append(f"layout: lines not 1..15 (1..8 on pages 1-2) on {len(bad_pages)} pages, first {bad_pages[:5]}")

    # Word ids: every id once, in order.
    sequence = []
    for page, line, kind, first, last, _ in rows:
        if kind == "ayah":
            sequence.extend(range(int(first), int(last) + 1))
    expected = sorted(by_id)
    if sequence != expected:
        dupes = len(sequence) - len(set(sequence))
        missing = len(set(expected) - set(sequence))
        unknown = len(set(sequence) - set(expected))
        res.errors.append(f"layout: word ids not each exactly once in order "
                          f"({dupes} repeated, {missing} missing, {unknown} unknown)")

    # Surah headers: header -> (basmala unless surah 1 or 9) -> first word s:1:1.
    header_problems = []
    for i, (page, line, kind, first, last, surah) in enumerate(rows):
        if kind != "surah_name":
            continue
        s = int(surah)
        following = rows[i + 1:i + 3]
        kinds = [r[2] for r in following]
        want_basmala = s not in (1, 9)
        idx = 1 if want_basmala else 0
        nxt = following[idx] if len(following) > idx else None
        ok = (kinds[:1] == ["basmallah"]) == want_basmala and nxt is not None and nxt[2] == "ayah" \
            and by_id.get(int(nxt[3]), ((0, 0), None))[0] == (s, 1) \
            and by_id[int(nxt[3])][1].position == 1
        if not ok:
            header_problems.append(f"{s} (page {page} line {line})")
    if header_problems:
        res.errors.append(f"layout: surah header not followed as expected for surahs {', '.join(header_problems[:10])}")
    headers = sum(1 for r in rows if r[2] == "surah_name")

    # Page on which each ayah starts vs the page 01 stored from Tanzil metadata.
    start_page = {}
    for page, line, kind, first, last, _ in rows:
        if kind != "ayah":
            continue
        for qid in range(int(first), int(last) + 1):
            key, w = by_id.get(qid, (None, None))
            if key is not None and w.position == 1 and key not in start_page:
                start_page[key] = page
    for key in keys:
        layout_page, tanzil_page = start_page.get(key), ayahs[key][1]
        if layout_page != tanzil_page:
            res.stats["ayahs starting on a different page than Tanzil's metadata"] += 1
            res.diffs.append(Diff("layout", "start page differs", f"{key[0]}:{key[1]}", "", "",
                                  f"V1 layout page {layout_page}, Tanzil metadata page {tanzil_page}"))
        else:
            res.stats["ayahs starting on the same page"] += 1

    if len(res.errors) == errors_before:
        res.checks.append(f"layout: {len(lines)} pages, {len(rows)} lines, {len(sequence)} word ids once each "
                          f"in order, {headers} surah headers each followed by their surah")


# --------------------------------------------------------------------------
# Reports
# --------------------------------------------------------------------------

def write_reports(reports: Path, res: Result, unknown: set[str], sources: list[Path],
                  root: Path, partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    with (reports / "02_word_numbering.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "category", "key", "kfgqpc", "other", "detail"])
        for d in res.diffs:
            w.writerow([d.source, d.category, d.key, d.kfgqpc, d.other, d.detail])

    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for d in res.diffs:
        groups[(d.source, d.category)].append(d.key)

    lines = [
        "# 02 Word numbering check",
        "",
        f"Script `{SCRIPT}` v{VERSION}. "
        + ("**Sample run** (data/samples)." if partial else "Full run on data/raw and the 01 database."),
        "",
        "Counts and keys only. Both forms of every difference are in `02_word_numbering.csv` "
        "(QAC forms are Buckwalter transliteration).",
        "",
        "## Sources",
        "",
        "| File | SHA-256 |",
        "| --- | --- |",
        *[f"| `{s.relative_to(root).as_posix() if root in s.parents else s.name}` | `{common.sha256_of(s)}` |"
          for s in sources],
        "",
        "## Checks",
        "",
        *[f"- FAILED: {e}" for e in res.errors],
        *[f"- passed: {c}" for c in res.checks],
        *([f"- note: QAC characters outside the Buckwalter table (ignored): "
           f"{' '.join(sorted(unknown))}"] if unknown else []),
        "",
        "## Results",
        "",
        "| Result | Count |",
        "| --- | ---: |",
        *[f"| {k} | {v:,} |" for k, v in sorted(res.stats.items())],
        "",
        "## Differences",
        "",
        "Up to 40 keys per group.",
        "",
        "| Source | Category | Count | Keys |",
        "| --- | --- | ---: | --- |",
    ]
    for (src, cat), ks in sorted(groups.items()):
        more = f" (+{len(ks) - 40} more)" if len(ks) > 40 else ""
        lines.append(f"| {src} | {cat} | {len(ks)} | {', '.join(ks[:40])}{more} |")
    (reports / "02_word_numbering.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def run(raw: Path, db: Path, reports: Path, partial: bool,
        word_map_file: Path = common.OVERRIDES_DIR / WORD_MAP_FILE) -> int:
    sources = [db, raw / QAC_FILE, raw / LAYOUT_DB]
    for s in sources:
        if not s.exists():
            print(f"Missing input: {s}" + (" (run 01 first)" if s == db else ""))
            return 1
    if word_map_file.exists():
        sources.append(word_map_file)

    res = Result()
    words, ayahs = load_content(db, raw)
    keys = sorted(ayahs)
    if not partial and len(keys) != 6236:
        res.errors.append(f"content database has {len(keys)} ayahs, expected 6236 (re-run 01)")

    qac, unknown = load_qac(raw / QAC_FILE, res)
    wmap = load_word_map(word_map_file, res)
    if partial:  # a sample run has only some ayahs
        wmap = {k: v for k, v in wmap.items() if k in ayahs}
    check_qac(words, qac, keys, res, wmap)
    check_tanzil(words, ayahs, keys, res)
    check_layout(load_layout(raw / LAYOUT_DB), words, ayahs, keys, res)
    write_reports(reports, res, unknown, sources, raw, partial)

    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    for c in res.checks:
        print(f"  ok   {c}")
    for e in res.errors:
        print(f"  FAIL {e}")
    if unknown:
        print(f"  note QAC characters outside the Buckwalter table: {' '.join(sorted(unknown))}")
    for k, v in sorted(res.stats.items()):
        print(f"  {v:7d}  {k}")
    groups = Counter((d.source, d.category) for d in res.diffs)
    for (src, cat), n in sorted(groups.items()):
        print(f"  {n:7d}  differences: {src} {cat}")
    print(f"Reports: {reports / '02_word_numbering.md'}, {reports / '02_word_numbering.csv'}")
    return 1 if res.errors else 0


def main() -> int:
    common.utf8_console()
    ap = argparse.ArgumentParser(description="Check word numbering across sources (script 02).")
    ap.add_argument("--samples", action="store_true",
                    help="read data/samples and the sample build in tmp/sample-build")
    args = ap.parse_args()
    if args.samples:
        out = common.SAMPLE_BUILD_DIR
        return run(common.SAMPLES_DIR, out / "content.sqlite", out / "reports", partial=True)
    return run(common.RAW_DIR, common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
