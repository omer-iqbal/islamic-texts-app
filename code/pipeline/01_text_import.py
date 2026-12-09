"""01 - Quran text import (plan section 5, script 01).

Reads
    tarteel/qpc-hafs-word-by-word.db   KFGQPC Hafs text, word by word (display text)
    tanzil/quran-uthmani.xml           Tanzil Uthmani text (independent cross-check)
    tanzil/quran-data.xml              Tanzil metadata (surahs, pages, juz, ...)

Writes (into the content database; tables are replaced on every run)
    surah, surah_name, ayah, word, provenance

Checks (any failure: nothing is written to the database, exit code 1)
    metadata: 114 surahs, 6,236 ayahs, 30 juz, 240 quarters, 556 rukus,
              604 pages, 15 sajdas, 7 manzils, consistent surah starts
    KFGQPC:   every ayah present with words numbered 1..n, the last "word"
              being the ayah-number glyph; locations match surah:ayah:word
    Tanzil:   every ayah present, ayah counts and surah names match metadata,
              bismillah on ayah 1 of every surah except 1 and 9

Compares (reported, never fixed silently)
    KFGQPC and Tanzil word by word, after the encoding rules in arabic.py.
    Each word is "match", "marks differ" (same letters) or "letters differ";
    ayahs with different word counts are aligned on their letters.
    Pause marks are compared separately.

Reports
    output/reports/01_text_import.md        counts, checks, rules, difference
                                            patterns and keys (no Quran text)
    output/reports/01_text_differences.csv  every difference with both words,
                                            for review (UTF-8, opens in Excel)

Review decisions
    data/overrides/text_review.csv lists reviewed differences (category,
    kfgqpc_key, decision, note, reviewed_on); key "*" covers a whole
    category. Decisions change only the report (open vs decided), never the
    stored text. An exact entry that no longer matches any difference is
    reported as a warning: a source may have changed under the decision.

Console output is counts, keys and code points only, never source text.

Usage (from the project root)
    python code/pipeline/01_text_import.py            # data/raw -> output/
    python code/pipeline/01_text_import.py --samples  # data/samples -> tmp/sample-build/
"""

from __future__ import annotations

import argparse
import bisect
import csv
import difflib
import sqlite3
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arabic  # noqa: E402
import common  # noqa: E402

SCRIPT = "01_text_import.py"
VERSION = "1.1"

KFGQPC_DB = Path("tarteel/qpc-hafs-word-by-word.db")
TANZIL_XML = Path("tanzil/quran-uthmani.xml")
METADATA_XML = Path("tanzil/quran-data.xml")

EXPECTED_COUNTS = {
    "sura": 114, "juz": 30, "quarter": 240, "ruku": 556,
    "page": 604, "sajda": 15, "manzil": 7,
}
EXPECTED_AYAHS = 6236
NO_BISMILLAH = {1, 9}  # al-Fatiha (it is ayah 1) and at-Tawba

Key = tuple[int, int]  # (surah, ayah)


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------

@dataclass
class Metadata:
    suras: list[dict]                       # attributes of each <sura>, in order
    markers: dict[str, list[dict]]          # tag -> list of attribute dicts


@dataclass
class KWord:
    qul_id: int
    surah: int
    ayah: int
    position: int
    location: str
    text: str


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)


def load_metadata(path: Path) -> Metadata:
    root = ET.parse(path).getroot()
    suras = [dict(el.attrib) for el in root.iter("sura")]
    markers: dict[str, list[dict]] = defaultdict(list)
    for tag in ("juz", "quarter", "manzil", "ruku", "page", "sajda"):
        markers[tag] = [dict(el.attrib) for el in root.iter(tag)]
    return Metadata(suras, dict(markers))


def load_tanzil(path: Path) -> tuple[dict[Key, dict], dict[int, str]]:
    root = ET.parse(path).getroot()
    ayahs: dict[Key, dict] = {}
    names: dict[int, str] = {}
    for sura in root.iter("sura"):
        s = int(sura.get("index"))
        names[s] = sura.get("name", "")
        for aya in sura.iter("aya"):
            ayahs[(s, int(aya.get("index")))] = dict(aya.attrib)
    return ayahs, names


def load_kfgqpc(path: Path) -> list[KWord]:
    con = common.open_raw_sqlite(path)
    try:
        rows = con.execute(
            "SELECT id, location, surah, ayah, word, text FROM words ORDER BY id").fetchall()
    finally:
        con.close()
    return [KWord(r[0], r[2], r[3], r[4], r[1], r[5]) for r in rows]


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

def check_metadata(meta: Metadata, res: Result) -> None:
    counts = {"sura": len(meta.suras), **{k: len(v) for k, v in meta.markers.items()}}
    for tag, expected in EXPECTED_COUNTS.items():
        if counts.get(tag) != expected:
            res.errors.append(f"metadata: {counts.get(tag)} <{tag}> elements, expected {expected}")
    total = sum(int(s["ayas"]) for s in meta.suras)
    if total != EXPECTED_AYAHS:
        res.errors.append(f"metadata: ayah counts sum to {total}, expected {EXPECTED_AYAHS}")
    running = 0
    for s in meta.suras:
        if int(s["start"]) != running:
            res.errors.append(f"metadata: surah {s['index']} start={s['start']}, expected {running}")
        running += int(s["ayas"])
    if [int(s["index"]) for s in meta.suras] != list(range(1, len(meta.suras) + 1)):
        res.errors.append("metadata: surah indexes are not 1..114 in order")
    res.checks.append(f"metadata: {counts['sura']} surahs, {total} ayahs, "
                      + ", ".join(f"{counts[t]} {t}" for t in EXPECTED_COUNTS if t != "sura"))


def expected_keys(meta: Metadata, surahs: set[int] | None) -> list[Key]:
    keys = []
    for s in meta.suras:
        i = int(s["index"])
        if surahs is None or i in surahs:
            keys.extend((i, a) for a in range(1, int(s["ayas"]) + 1))
    return keys


def check_kfgqpc(words: list[KWord], keys: list[Key], res: Result) -> dict[Key, list[KWord]]:
    by_ayah: dict[Key, list[KWord]] = defaultdict(list)
    prev_id = 0
    for w in words:
        if w.qul_id <= prev_id:
            res.errors.append(f"KFGQPC: word ids not increasing at id {w.qul_id}")
        prev_id = w.qul_id
        if w.location != f"{w.surah}:{w.ayah}:{w.position}":
            res.errors.append(f"KFGQPC: id {w.qul_id} location {w.location} does not match its columns")
        by_ayah[(w.surah, w.ayah)].append(w)

    missing = [k for k in keys if k not in by_ayah]
    extra = [k for k in by_ayah if k not in set(keys)]
    if missing:
        res.errors.append(f"KFGQPC: {len(missing)} ayahs missing, first {missing[0][0]}:{missing[0][1]}")
    if extra:
        res.errors.append(f"KFGQPC: {len(extra)} ayahs not in metadata, first {extra[0][0]}:{extra[0][1]}")

    order_problems = end_problems = stray_numbers = 0
    for key in keys:
        ws = by_ayah.get(key, [])
        if not ws:
            continue
        if [w.position for w in ws] != list(range(1, len(ws) + 1)):
            order_problems += 1
            if order_problems <= 5:
                res.errors.append(f"KFGQPC: {key[0]}:{key[1]} word positions are not 1..{len(ws)}")
        if ws[-1].text != arabic.to_arabic_indic(key[1]):
            end_problems += 1
            if end_problems <= 5:
                res.errors.append(f"KFGQPC: {key[0]}:{key[1]} last word is not the ayah-number glyph")
        stray_numbers += sum(1 for w in ws[:-1] if w.text and all(c in arabic.ARABIC_INDIC_DIGITS for c in w.text))
    if stray_numbers:
        res.errors.append(f"KFGQPC: {stray_numbers} number glyphs found inside ayahs")
    words_only = sum(len(by_ayah[k]) - 1 for k in keys if k in by_ayah)
    res.checks.append(f"KFGQPC: {len(by_ayah)} ayahs, {words_only} words + {len(by_ayah)} ayah-number glyphs, "
                      f"positions contiguous, ayah-number glyph last in every ayah"
                      if not (order_problems or end_problems or missing) else
                      f"KFGQPC: {len(by_ayah)} ayahs read (see errors)")
    return by_ayah


def check_tanzil(ayahs: dict[Key, dict], names: dict[int, str], meta: Metadata,
                 keys: list[Key], res: Result) -> None:
    missing = [k for k in keys if k not in ayahs]
    extra = [k for k in ayahs if k not in set(keys)]
    if missing:
        res.errors.append(f"Tanzil: {len(missing)} ayahs missing, first {missing[0][0]}:{missing[0][1]}")
    if extra:
        res.errors.append(f"Tanzil: {len(extra)} ayahs not in metadata, first {extra[0][0]}:{extra[0][1]}")
    meta_names = {int(s["index"]): s.get("name", "") for s in meta.suras}
    name_diffs = [s for s in names if names[s] != meta_names.get(s)]
    if name_diffs:
        res.errors.append(f"Tanzil: surah name differs from metadata for surahs {name_diffs[:10]}")
    surahs = sorted({k[0] for k in keys})
    bad_bismillah = [s for s in surahs
                     if ("bismillah" in ayahs.get((s, 1), {})) == (s in NO_BISMILLAH)]
    if bad_bismillah:
        res.errors.append(f"Tanzil: unexpected bismillah attribute on surahs {bad_bismillah[:10]}")
    res.checks.append(f"Tanzil: {len(ayahs)} ayahs in {len(names)} surahs, counts and names match metadata, "
                      f"bismillah on {sum(1 for s in surahs if 'bismillah' in ayahs.get((s, 1), {}))} surahs"
                      if not (missing or extra or name_diffs or bad_bismillah) else
                      f"Tanzil: {len(ayahs)} ayahs read (see errors)")


def check_sajda_overline(kwords: dict[Key, list[KWord]], meta: Metadata, res: Result) -> None:
    """Rule R8 drops U+06E4 from the comparison as the sajda overline. That
    is only safe if it never appears anywhere else. The overline covers the
    words that call for prostration, which can start up to two ayahs before
    the ayah Tanzil's metadata names (e.g. 17:107 for the sajda at 17:109)."""
    allowed = {(int(m["sura"]), int(m["aya"]) - back) for m in meta.markers["sajda"] for back in (0, 1, 2)}
    found = {k for k, ws in kwords.items() if any(arabic.SAJDA_OVERLINE in w.text for w in ws)}
    outside = sorted(found - allowed)
    if outside:
        res.errors.append("KFGQPC: U+06E4 away from any sajda at "
                          + ", ".join(f"{s}:{a}" for s, a in outside[:10]))
    else:
        res.checks.append(f"KFGQPC: U+06E4 (sajda overline) only at sajda passages ({len(found)} ayahs)")


# --------------------------------------------------------------------------
# Ayah positions: page, juz, quarter, ruku, sajda
# --------------------------------------------------------------------------

def assign_markers(meta: Metadata, keys: list[Key]) -> dict[Key, dict]:
    start = {int(s["index"]): int(s["start"]) for s in meta.suras}

    def g(sura: int, aya: int) -> int:
        return start[sura] + aya - 1

    tables = {}
    for tag in ("page", "juz", "quarter", "ruku"):
        ms = sorted(meta.markers[tag], key=lambda m: g(int(m["sura"]), int(m["aya"])))
        tables[tag] = ([g(int(m["sura"]), int(m["aya"])) for m in ms], [int(m["index"]) for m in ms])
    sajda = {(int(m["sura"]), int(m["aya"])): m.get("type", "") for m in meta.markers["sajda"]}

    out = {}
    for key in keys:
        gi = g(*key)
        row = {}
        for tag, (starts, indexes) in tables.items():
            i = bisect.bisect_right(starts, gi) - 1
            row[tag] = indexes[i] if i >= 0 else None
        row["sajda"] = sajda.get(key)
        out[key] = row
    return out


# --------------------------------------------------------------------------
# Comparison
# --------------------------------------------------------------------------

@dataclass
class TWord:
    text: str           # the word as Tanzil writes it, pause tokens removed
    marks: str          # pause / quarter / sajda signs that belong to it


def tanzil_words(text: str) -> list[TWord]:
    """Split a Tanzil ayah on spaces. Standalone pause and sajda tokens belong
    to the word before them; a standalone quarter sign belongs to the word
    after it (KFGQPC attaches it there). Any other token without letters
    (the saktah sign, written apart in Tanzil) is part of the word before it."""
    words: list[TWord] = []
    pending = ""
    for token in text.split(" "):
        if not token:
            continue
        if words and not arabic.is_pause_token(token) and not arabic.has_letters(token):
            words[-1].text += token
            continue
        if arabic.is_pause_token(token):
            if token == arabic.RUB_EL_HIZB or not words:
                pending += token
            else:
                words[-1].marks += token
            continue
        words.append(TWord(token, pending))
        pending = ""
    if pending and words:
        words[-1].marks += pending
    return words


def group_to_kfgqpc(tw: list[TWord], kw: list[KWord]) -> list[TWord] | None:
    """KFGQPC keeps some two-part words as one word record with a space
    inside (e.g. 37:130:3). Join the matching Tanzil pieces so both sides
    have the same word boundaries. Returns None if the piece counts do not
    add up, leaving the ayah to the letter-based alignment."""
    sizes = [arabic.strip_pause_marks(k.text).strip().count(" ") + 1 for k in kw]
    if sum(sizes) != len(tw):
        return None
    out, i = [], 0
    for n in sizes:
        part = tw[i:i + n]
        out.append(TWord(" ".join(p.text for p in part), "".join(p.marks for p in part)))
        i += n
    return out


@dataclass
class Diff:
    category: str
    key: str            # KFGQPC location of the word(s)
    tanzil_index: str   # Tanzil word number(s) within the ayah
    tanzil: str
    kfgqpc: str
    signature: str      # code points only
    decision: str = ""  # from data/overrides/text_review.csv; "" = open


# --------------------------------------------------------------------------
# Review decisions (data/overrides/text_review.csv)
# --------------------------------------------------------------------------

REVIEW_FILE = "text_review.csv"
REVIEW_DECISIONS = {"keep_kfgqpc"}


def load_review(path: Path, res: Result) -> dict[tuple[str, str], str]:
    """(category, key) -> decision. key "*" covers the whole category."""
    if not path.exists():
        return {}
    review = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            decision = (row.get("decision") or "").strip()
            if decision not in REVIEW_DECISIONS:
                res.errors.append(f"{path.name} line {n}: unknown decision '{decision}'")
                continue
            review[(row["category"].strip(), row["kfgqpc_key"].strip())] = decision
    return review


def apply_review(diffs: list[Diff], review: dict[tuple[str, str], str]) -> list[str]:
    """Fill in decisions. Returns warnings for exact entries that no longer
    match any difference (a source may have changed under the decision)."""
    used = set()
    for d in diffs:
        for k in ((d.category, d.key), (d.category, "*")):
            if k in review:
                d.decision = review[k]
                used.add(k)
                break
    return [f"review entry no longer matches any difference: {cat} {key}"
            for cat, key in sorted(review) if key != "*" and (cat, key) not in used]


def mark_signature(a: str, b: str) -> str:
    parts = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            parts.append(f"T[{arabic.codepoints(a[i1:i2])}] K[{arabic.codepoints(b[j1:j2])}]")
    return " + ".join(parts)


def compare(tanzil: dict[Key, dict], kwords: dict[Key, list[KWord]], keys: list[Key],
            rule_counts: dict[str, int]) -> tuple[Counter, list[Diff]]:
    stats: Counter = Counter()
    diffs: list[Diff] = []
    for key in keys:
        if key not in tanzil or key not in kwords:
            continue
        kw = kwords[key][:-1]  # drop the ayah-number glyph
        tw = tanzil_words(tanzil[key]["text"])
        grouped = group_to_kfgqpc(tw, kw)
        if grouped is not None and len(grouped) != len(tw):
            stats["KFGQPC words containing a space"] += len(tw) - len(grouped)
        tw = grouped if grouped is not None else tw
        t_rasm = [arabic.rasm(w.text) for w in tw]
        k_rasm = [arabic.rasm(w.text) for w in kw]

        if len(tw) != len(kw):
            stats["ayahs with different word counts"] += 1
        blocks = difflib.SequenceMatcher(None, t_rasm, k_rasm, autojunk=False).get_opcodes() \
            if len(tw) != len(kw) else [("equal", 0, len(tw), 0, len(kw))]

        for op, i1, i2, j1, j2 in blocks:
            if op != "equal" and (i2 - i1) != (j2 - j1):
                # Split, merge, insertion or deletion: report the stretch whole.
                stats["words in split/merged stretches"] += max(i2 - i1, j2 - j1)
                diffs.append(Diff(
                    "word split/merge", f"{key[0]}:{key[1]}:{j1 + 1}-{j2}", f"{i1 + 1}-{i2}",
                    " ".join(w.text for w in tw[i1:i2]), " ".join(w.text for w in kw[j1:j2]),
                    f"T {i2 - i1} words, K {j2 - j1} words"))
                continue
            for offset, (t, k) in enumerate(zip(tw[i1:i2], kw[j1:j2])):
                ti = i1 + offset + 1
                stats["words compared"] += 1
                a = arabic.tanzil_comparison_form(t.text, rule_counts)
                b = arabic.kfgqpc_comparison_form(k.text, rule_counts)
                if a == b:
                    stats["match"] += 1
                elif arabic.rasm(t.text) == arabic.rasm(k.text):
                    stats["marks differ"] += 1
                    diffs.append(Diff("marks differ", k.location, str(ti), t.text, k.text, mark_signature(a, b)))
                else:
                    stats["letters differ"] += 1
                    diffs.append(Diff("letters differ", k.location, str(ti), t.text, k.text,
                                      f"T[{arabic.codepoints(arabic.rasm(t.text))}] "
                                      f"K[{arabic.codepoints(arabic.rasm(k.text))}]"))
                tm = "".join(sorted(t.marks))
                km = "".join(sorted(arabic.pause_marks_in(k.text)))
                if tm != km:
                    stats["pause marks differ"] += 1
                    diffs.append(Diff("pause marks differ", k.location, str(ti), t.text + t.marks, k.text,
                                      f"T[{arabic.codepoints(tm)}] K[{arabic.codepoints(km)}]"))
    return stats, diffs


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

SCHEMA = """
DROP TABLE IF EXISTS word;
DROP TABLE IF EXISTS ayah;
DROP TABLE IF EXISTS surah_name;
DROP TABLE IF EXISTS surah;

CREATE TABLE surah (
    id               INTEGER PRIMARY KEY,
    ayah_count       INTEGER NOT NULL,
    revelation_type  TEXT NOT NULL CHECK (revelation_type IN ('meccan', 'medinan')),
    revelation_order INTEGER,
    start_page       INTEGER NOT NULL
);

CREATE TABLE surah_name (
    surah      INTEGER NOT NULL REFERENCES surah(id),
    name       TEXT NOT NULL,
    language   TEXT NOT NULL,      -- ar, ar-Latn (transliteration), en
    is_primary INTEGER NOT NULL,
    source     TEXT NOT NULL
);

CREATE TABLE ayah (
    surah        INTEGER NOT NULL REFERENCES surah(id),
    ayah         INTEGER NOT NULL,
    key          TEXT PRIMARY KEY,  -- 's:a'
    text         TEXT NOT NULL,     -- KFGQPC words joined by spaces, verbatim (display)
    text_tanzil  TEXT NOT NULL,     -- Tanzil text, verbatim (cross-check; CC BY 3.0)
    text_norm    TEXT NOT NULL,     -- matching form, see arabic.match_form
    page         INTEGER NOT NULL,
    juz          INTEGER NOT NULL,
    hizb_quarter INTEGER NOT NULL,
    ruku         INTEGER NOT NULL,
    sajda        TEXT,              -- recommended | obligatory | NULL
    UNIQUE (surah, ayah)
);

CREATE TABLE word (
    key       TEXT PRIMARY KEY,     -- 's:a:w' as numbered by KFGQPC/QUL
    qul_id    INTEGER NOT NULL UNIQUE,
    surah     INTEGER NOT NULL,
    ayah      INTEGER NOT NULL,
    position  INTEGER NOT NULL,
    kind      TEXT NOT NULL CHECK (kind IN ('word', 'ayah_end')),
    text      TEXT NOT NULL,        -- KFGQPC, verbatim
    text_norm TEXT NOT NULL,
    page      INTEGER,              -- filled by 10_layout.py
    line      INTEGER,              -- filled by 10_layout.py
    FOREIGN KEY (surah, ayah) REFERENCES ayah(surah, ayah)
);
CREATE INDEX word_ayah ON word(surah, ayah, position);
CREATE INDEX word_norm ON word(text_norm);
CREATE INDEX ayah_page ON ayah(page);  -- verse page: ayahs, then translations, by page
"""


def write_db(db: Path, meta: Metadata, tanzil: dict[Key, dict], kwords: dict[Key, list[KWord]],
             keys: list[Key], positions: dict[Key, dict], sources: list[Path], root: Path) -> None:
    surahs = sorted({k[0] for k in keys})
    meta_by = {int(s["index"]): s for s in meta.suras}
    con = common.connect(db)
    try:
        with con:
            con.executescript(SCHEMA)
            con.executemany("INSERT INTO surah VALUES (?,?,?,?,?)", [
                (s, int(meta_by[s]["ayas"]), meta_by[s]["type"].lower(),
                 int(meta_by[s]["order"]) if meta_by[s].get("order") else None,
                 positions[(s, 1)]["page"]) for s in surahs])
            names = []
            for s in surahs:
                m = meta_by[s]
                for attr, lang in (("name", "ar"), ("tname", "ar-Latn"), ("ename", "en")):
                    if m.get(attr):
                        names.append((s, m[attr], lang, 1, "tanzil:quran-data.xml"))
            con.executemany("INSERT INTO surah_name VALUES (?,?,?,?,?)", names)
            con.executemany("INSERT INTO ayah VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
                (s, a, f"{s}:{a}",
                 " ".join(w.text for w in kwords[(s, a)][:-1]),
                 tanzil[(s, a)]["text"],
                 " ".join(arabic.match_form(w.text) for w in kwords[(s, a)][:-1]),
                 positions[(s, a)]["page"], positions[(s, a)]["juz"],
                 positions[(s, a)]["quarter"], positions[(s, a)]["ruku"],
                 positions[(s, a)]["sajda"]) for s, a in keys])
            rows = []
            for key in keys:
                ws = kwords[key]
                for i, w in enumerate(ws):
                    end = i == len(ws) - 1
                    rows.append((w.location, w.qul_id, w.surah, w.ayah, w.position,
                                 "ayah_end" if end else "word", w.text,
                                 "" if end else arabic.match_form(w.text), None, None))
            con.executemany("INSERT INTO word VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
            common.record_provenance(con, ["surah", "surah_name", "ayah", "word"], sources, root,
                                     SCRIPT, VERSION)
        con.execute("VACUUM")
    finally:
        con.close()


def write_reports(reports: Path, res: Result, stats: Counter, diffs: list[Diff],
                  rule_counts: dict[str, int], sources: list[Path], root: Path, partial: bool,
                  warnings: list[str]) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    with (reports / "01_text_differences.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["category", "kfgqpc_key", "tanzil_word", "tanzil", "kfgqpc", "signature", "decision"])
        for d in diffs:
            w.writerow([d.category, d.key, d.tanzil_index, d.tanzil, d.kfgqpc, d.signature, d.decision])

    by_sig: dict[tuple[str, str], list[Diff]] = defaultdict(list)
    for d in diffs:
        by_sig[(d.category, d.signature)].append(d)
    open_count = sum(1 for d in diffs if not d.decision)

    lines = [
        "# 01 Quran text import",
        "",
        f"Script `{SCRIPT}` v{VERSION}. "
        + ("**Sample run** (data/samples, surahs present only)." if partial else "Full run on data/raw."),
        "",
        "This report holds counts, keys and code points only. Both words of every difference are in "
        "`01_text_differences.csv` (open in Excel; the `decision` column is for your review).",
        "",
        "## Sources",
        "",
        "| File | SHA-256 |",
        "| --- | --- |",
        *[f"| `{s.relative_to(root).as_posix()}` | `{common.sha256_of(s)}` |" for s in sources],
        "",
        "## Checks",
        "",
        *[f"- FAILED: {e}" for e in res.errors],
        *[f"- passed: {c}" for c in res.checks],
        *[f"- WARNING: {w}" for w in warnings],
        "",
        "## Review status",
        "",
        f"{len(diffs) - open_count:,} of {len(diffs):,} differences have a decision in "
        f"`data/overrides/{REVIEW_FILE}`; **{open_count:,} open**.",
        "",
        "## KFGQPC vs Tanzil, word by word",
        "",
        "| Result | Count |",
        "| --- | ---: |",
        *[f"| {k} | {v:,} |" for k, v in sorted(stats.items())],
        "",
        "Encoding rules applied before comparing (comparison only; stored text is never changed):",
        "",
        "| Rule | Times applied |",
        "| --- | ---: |",
        *[f"| {k} | {v:,} |" for k, v in sorted(rule_counts.items())],
        "",
        "## Differences by pattern",
        "",
        "T = Tanzil, K = KFGQPC, after the rules above. Up to 15 keys per pattern, open ones first.",
        "",
        "| Category | Pattern (code points) | Count | Open | Keys |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for (cat, sig), ds in sorted(by_sig.items(),
                                 key=lambda kv: (-sum(1 for d in kv[1] if not d.decision), kv[0][0],
                                                 -len(kv[1]), kv[0][1])):
        ks = [d.key for d in sorted(ds, key=lambda d: bool(d.decision))]
        n_open = sum(1 for d in ds if not d.decision)
        more = f" (+{len(ks) - 15} more)" if len(ks) > 15 else ""
        lines.append(f"| {cat} | `{sig}` | {len(ks)} | {n_open} | {', '.join(ks[:15])}{more} |")
    (reports / "01_text_import.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def run(raw: Path, db: Path, reports: Path, partial: bool,
        review_file: Path = common.OVERRIDES_DIR / REVIEW_FILE) -> int:
    sources = [raw / KFGQPC_DB, raw / TANZIL_XML, raw / METADATA_XML]
    for s in sources:
        if not s.exists():
            print(f"Missing input: {s}")
            return 1

    res = Result()
    meta = load_metadata(raw / METADATA_XML)
    check_metadata(meta, res)
    tanzil, tanzil_names = load_tanzil(raw / TANZIL_XML)
    words = load_kfgqpc(raw / KFGQPC_DB)

    # A sample run covers only some surahs: check those completely.
    surahs = {k[0] for k in tanzil} if partial else None
    keys = expected_keys(meta, surahs)
    if not partial and len(keys) != EXPECTED_AYAHS:
        res.errors.append(f"metadata lists {len(keys)} ayahs, expected {EXPECTED_AYAHS}")
    kwords = check_kfgqpc(words, keys, res)
    check_tanzil(tanzil, tanzil_names, meta, keys, res)
    check_sajda_overline(kwords, meta, res)

    rule_counts: dict[str, int] = {}
    stats, diffs = compare(tanzil, kwords, keys, rule_counts)
    stale = apply_review(diffs, load_review(review_file, res))
    # A sample run sees only some surahs, so entries for the rest are not stale.
    warnings = [] if partial else stale
    write_reports(reports, res, stats, diffs, rule_counts, sources, raw, partial, warnings)

    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    for c in res.checks:
        print(f"  ok   {c}")
    for e in res.errors:
        print(f"  FAIL {e}")
    for w in warnings:
        print(f"  WARN {w}")
    open_count = sum(1 for d in diffs if not d.decision)
    print(f"  review: {len(diffs) - open_count} of {len(diffs)} differences decided, {open_count} open")
    print("  comparison: " + ", ".join(f"{k}={v}" for k, v in sorted(stats.items())))
    print("  rules: " + ", ".join(f"{k}={v}" for k, v in sorted(rule_counts.items())))
    sig = Counter((d.category, d.signature) for d in diffs if not d.decision)
    for (cat, s), n in sig.most_common(12):
        print(f"    {n:5d}  open  {cat}: {s}")
    if len(sig) > 12:
        print(f"    ... {len(sig) - 12} more open patterns in the report")

    if res.errors:
        print(f"Database NOT written: {len(res.errors)} check(s) failed. Report: {reports / '01_text_import.md'}")
        return 1
    positions = assign_markers(meta, keys)
    write_db(db, meta, tanzil, kwords, keys, positions, sources, raw)
    print(f"Wrote {len(keys)} ayahs and {sum(len(v) for v in kwords.values())} word rows to {db}")
    print(f"Reports: {reports / '01_text_import.md'}, {reports / '01_text_differences.csv'}")
    return 0


def main() -> int:
    common.utf8_console()
    ap = argparse.ArgumentParser(description="Import the Quran text (script 01).")
    ap.add_argument("--samples", action="store_true",
                    help="read data/samples, write to tmp/sample-build (checks only the surahs present)")
    ap.add_argument("--raw", type=Path)
    ap.add_argument("--db", type=Path)
    ap.add_argument("--reports", type=Path)
    args = ap.parse_args()
    base_raw = common.SAMPLES_DIR if args.samples else common.RAW_DIR
    out = common.SAMPLE_BUILD_DIR if args.samples else None
    return run(
        raw=(args.raw or base_raw).resolve(),
        db=(args.db or (out / "content.sqlite" if out else common.CONTENT_DB)).resolve(),
        reports=(args.reports or (out / "reports" if out else common.REPORTS_DIR)).resolve(),
        partial=args.samples,
    )


if __name__ == "__main__":
    sys.exit(main())
