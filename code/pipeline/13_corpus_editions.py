"""13 - Corpus editions: Quran translations and their notes (code/docs/translation-editions.md).

Imports the files of the user's corpus repository (omer-iqbal/islamitexts-corpus,
folder Verses) as editions of kind 'translation', beside the Tanzil ones of script 08. A file whose
row in translations.csv has another source is left out: a later script writes that edition from a
better copy (yusuf-ali-commentary-1938, from script 16). The rest:
    edition, edition_name   one row per file, described in data/overrides/translations.csv
    quran_translation_text  one row per ayah; a note's marker stays in the text as [^N]
    quran_commentary        one row per note: note_no as printed ('45', '25a',
                            '2122-A'), anchored to its ayah's words, seq in file order;
                            the paragraphs of a long note are separated by a newline
Only the editions of this source, and their notes, are deleted and rewritten. A Tanzil edition that
translations.csv calls a copy of one of these is marked so (edition.duplicate_of): script 08 can't
name an edition that is not written yet. In the same way script 16 marks the copies of its edition.

File format
    |surah|ayah|            a key line ('|2|1|v|' in part of the 1930 Pickthall)
    translation             one or more lines (paragraphs)
    [^N] note               one per note; lines after it that are not notes continue it

Reads
    data/raw/corpus/Verses/<name>           edition en.<name>
    data/overrides/translations.csv         rows with source 'corpus'
    output/content/content.sqlite           ayah and word (01), the Tanzil editions (08)

Changes to the text, all counted in the report (nothing else is changed)
    {{N}} markers are written [^N]; HTML entities are decoded; <br/> is a new line;
    a backslash before a full stop (markdown) and spaces at a line's ends go;
    a note label typed into the text ('(48- A)' ... '48-A Text') becomes a marker and a note.

Checks (any failure: exit code 1, nothing written)
    the files used are those of translations.csv; every file has the ayahs of the ayah table, once
    each, in order, none empty (but KNOWN_EMPTY); no note is empty or numbered twice in its
    ayah; no HTML is left; notes_edition_id and duplicate_of name editions that exist, and a
    copy's edition is not a copy itself.

Reports
    output/reports/13_corpus_editions.md    counts and note numbers only

Usage (from the project root, after 01 and 08)
    python code/pipeline/13_corpus_editions.py
"""

from __future__ import annotations

import html
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import quran_schema  # noqa: E402

SCRIPT = "13_corpus_editions.py"
VERSION = "1.5"
SOURCE = "islamitexts-corpus"  # edition.source of every edition this script owns
CORPUS_DIR = Path("corpus") / "Verses"
COMMIT = "2e65f4912c21fbb7e6dc6e4ff499d3c60a3e4146"
URL = f"https://github.com/omer-iqbal/islamitexts-corpus/blob/{COMMIT}/Verses/"
TABLES = ["edition", "edition_name", "quran_translation_text", "quran_commentary"]

# Ayahs whose text the source file does not have; stored as no row.
KNOWN_EMPTY = {"en.maududi-meaning-quran": {(9, 129)}}

KEY = re.compile(r"^\|(\d+)\|(\d+)\|(v\|)?$")
NOTE = re.compile(r"^\[\^(\d+(?:-?[A-Za-z])?)\]\s*")
MARKER = re.compile(r"\[\^(\d+(?:-?[A-Za-z])?)\]")
CURLY = re.compile(r"\{\{(\d+[a-z]?)\}\}")
TYPED_MARKER = re.compile(r"\((\d+)- ?([A-Z])\)")
TYPED_NOTE = re.compile(r"(?:^|(?<=\s))(\d+-[A-Z]) (?=\S)")
ENTITY = re.compile(r"&#?\w+;")
TAG = re.compile(r"<[^>]*>")

Key = tuple[int, int]


@dataclass
class Edition:
    texts: dict[Key, str] = field(default_factory=dict)
    notes: list[tuple[Key, str, str]] = field(default_factory=list)  # ayah, note_no, text, in file order
    errors: list[str] = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    missing_notes: list[tuple[Key, str]] = field(default_factory=list)  # markers whose note is in no file


def clean(line: str, c: Counter) -> str:
    """One line of a file with its markup decoded; every change is counted in [c]."""
    def sub(what: str, pattern: re.Pattern, repl, s: str) -> str:
        s, n = pattern.subn(repl, s)
        c[what] += n
        return s
    if line != line.strip():
        c["lines with spaces at the ends (trimmed)"] += 1
        line = line.strip()
    line = sub("{{N}} markers written [^N]", CURLY, r"[^\1]", line)
    line = sub("HTML entities decoded", ENTITY, lambda m: html.unescape(m.group()), line)
    line = sub("<br/> written as a new line", re.compile(r"\s*<br ?/>\s*"), "\n", line)
    return sub("markdown escapes removed", re.compile(r"\\\."), ".", line)


def parse(text: str) -> Edition:
    """A corpus file as ayah texts and notes."""
    e = Edition()
    c = e.counts
    order: list[Key] = []
    body: list[str] = []  # the current ayah's paragraphs
    key: Key | None = None

    def finish() -> None:
        if key is not None and body:
            e.texts[key] = "\n".join(body)

    for raw in text.split("\n"):
        if not raw.strip():
            continue
        m = KEY.match(raw.strip())
        if m:
            finish()
            key, body = (int(m[1]), int(m[2])), []
            order.append(key)
            c["key lines with v"] += m[3] is not None
            continue
        if key is None or raw.startswith("|"):
            e.errors.append(f"a line before the first key or a malformed key, after {order[-1] if order else 'the start'}")
            continue
        line = clean(raw, c)
        in_notes = bool(e.notes) and e.notes[-1][0] == key
        n = NOTE.match(line)
        if n and body:
            e.notes.append((key, n[1], line[n.end():]))
            continue
        typed = None
        if in_notes:
            typed = TYPED_NOTE.match(line)
        else:
            line, k = TYPED_MARKER.subn(r"[^\1-\2]", line)
            c["typed markers repaired"] += k
            typed = TYPED_NOTE.search(line) if k else None
        if typed:
            # "... 48-A Text": a note typed on the end of the translation or of another note
            c["typed notes split off"] += 1
            if not in_notes:
                body.append(line[:typed.start()].rstrip())
            e.notes.append((key, typed[1], line[typed.end():]))
        elif in_notes:
            c["note paragraphs after the first"] += 1
            k, no, t = e.notes[-1]
            e.notes[-1] = (k, no, t + "\n" + line)
        else:
            if body:
                c["translation paragraphs after the first"] += 1
            body.append(line)
    finish()

    repeated = [k for k, n in Counter(order).items() if n > 1]
    if repeated:
        e.errors.append(f"{len(repeated)} ayahs repeated, first {repeated[0]}")
    if order != sorted(order):
        e.errors.append("the ayahs are not in order")
    e.counts["ayahs"] = len(e.texts)
    e.counts["characters"] = sum(map(len, e.texts.values()))
    e.counts["notes"] = len(e.notes)
    e.counts["note characters"] = sum(len(t) for _, _, t in e.notes)
    e.counts["markers"] = sum(len(MARKER.findall(t)) for t in e.texts.values())
    return e


def check(eid: str, e: Edition, keys: set[Key]) -> None:
    """Adds to e.errors what breaks the rules in the module's docstring."""
    known = KNOWN_EMPTY.get(eid, set())
    missing, extra = sorted(keys - set(e.texts) - known), sorted(set(e.texts) - keys)
    for what, ks in (("missing or empty", missing), ("not in the ayah table", extra),
                     ("known as empty but present", sorted(known & set(e.texts)))):
        if ks:
            e.errors.append(f"{len(ks)} ayahs {what}, first {ks[0][0]}:{ks[0][1]}")
    per_ayah = Counter((k, no) for k, no, _ in e.notes)
    twice = [(k, no) for (k, no), n in per_ayah.items() if n > 1]
    if twice:
        e.errors.append(f"{len(twice)} note numbers twice in one ayah, first {twice[0]}")
    empty = [(k, no) for k, no, t in e.notes if not t.strip()]
    if empty:
        e.errors.append(f"{len(empty)} empty notes, first {empty[0]}")
    marked = {(k, no) for k, t in e.texts.items() for no in MARKER.findall(t)}
    unmarked = [x for x in per_ayah if x not in marked]
    if unmarked:
        e.errors.append(f"{len(unmarked)} notes without a marker in their ayah, first {unmarked[0]}")
    for what, ts in (("ayahs", e.texts.values()), ("notes", (t for _, _, t in e.notes))):
        left = sum(1 for t in ts if TAG.search(t) or ENTITY.search(t) or CURLY.search(t))
        if left:
            e.errors.append(f"{left} {what} with markup left in them")


def unresolved(e: Edition, notes: Edition) -> list[tuple[Key, str]]:
    """Markers of [e] for which [notes] has no note in the surah (the app looks there)."""
    have = {(k[0], no) for k, no, _ in notes.notes}
    return [(k, no) for k, t in sorted(e.texts.items()) for no in MARKER.findall(t) if (k[0], no) not in have]


def words_of(text: str) -> list[str]:
    """The words of an English text for comparing two copies: letters and digits, no marks, no accents."""
    t = unicodedata.normalize("NFD", MARKER.sub(" ", text))
    t = "".join(ch for ch in t if not unicodedata.combining(ch) and ch not in "`'‘’")
    return re.findall(r"[a-z0-9]+", t.lower())


def same_words(a: dict[Key, str], b: dict[Key, str]) -> tuple[int, int]:
    """(ayahs with the same words, ayahs both have)."""
    both = [k for k in a if k in b]
    return sum(words_of(a[k]) == words_of(b[k]) for k in both), len(both)


def run(raw: Path, db: Path, reports: Path, table: Path = common.OVERRIDES_DIR / "translations.csv") -> int:
    print(f"{SCRIPT} v{VERSION}")
    folder = raw / CORPUS_DIR
    files = {f"en.{p.name}": p for p in sorted(folder.glob("*")) if p.is_file()}
    if not db.exists() or not files:
        print(f"Missing input: {db if not db.exists() else folder}")
        return 1
    tables = common.load_script("08_translations_import.py").load_licenses(table)
    rows = {i: r for i, r in tables.items() if r["source"] == "corpus"}
    left_out = [i for i in files if tables.get(i, {}).get("source") not in (None, "corpus")]
    files = {i: p for i, p in files.items() if i not in left_out}

    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    keys = {(s, a) for s, a in con.execute("SELECT surah_no, ayah_no FROM ayah")}
    span = {(s, a): (lo, hi) for s, a, lo, hi in con.execute(
        "SELECT surah_no, ayah_no, min(word_id), max(word_id) FROM word GROUP BY surah_no, ayah_no")}
    others = {i for i, in con.execute("SELECT edition_id FROM edition WHERE source <> ?", (SOURCE,))}
    other_texts: dict[str, dict[Key, str]] = defaultdict(dict)
    for i, s, a, t in con.execute("SELECT edition_id, surah_no, ayah_no, text FROM quran_translation_text"):
        if i in others:
            other_texts[i][(s, a)] = t
    con.close()

    errors = [f"{i}: no row with source corpus in {table.name}" for i in files if i not in rows]
    errors += [f"{i}: in {table.name} but there is no file" for i in rows if i not in files]
    editions: dict[str, Edition] = {}
    for eid, path in files.items():
        e = editions[eid] = parse(path.read_text(encoding="utf-8"))
        check(eid, e, keys)
        errors += [f"{eid}: {x}" for x in e.errors]
    same: dict[str, tuple[str, int, int]] = {}
    later: list[str] = []
    for eid, r in rows.items():
        if eid not in editions:
            continue
        notes, dup = r["notes_edition_id"], r["duplicate_of"]
        if notes and notes not in editions:
            errors.append(f"{eid}: notes_edition_id {notes} is not an edition of the corpus")
        elif editions[eid].counts["markers"]:
            editions[eid].missing_notes = unresolved(editions[eid], editions[notes or eid])
        if dup and dup not in editions and dup not in others and tables.get(dup, {}).get("source") not in (None, "tanzil", "corpus"):
            later.append(eid)       # a script that runs after this one writes that edition, and then marks this copy
        elif dup and dup not in editions and dup not in others:
            errors.append(f"{eid}: duplicate_of {dup} is not an edition (run 08 first)")
        elif dup:
            same[eid] = (dup, *same_words(editions[eid].texts,
                                          editions[dup].texts if dup in editions else other_texts[dup]))
    copies = {i: r["duplicate_of"] for i, r in tables.items()
              if r["source"] != "corpus" and i in others and r["duplicate_of"] in editions}
    for i, dup in copies.items():
        same[i] = (dup, *same_words(other_texts[i], editions[dup].texts))
    errors += [f"{i}: duplicate_of {r['duplicate_of']} is a copy itself" for i, r in tables.items()
               if tables.get(r["duplicate_of"], {}).get("duplicate_of")]
    if errors:
        for x in errors:
            print(f"  FAIL {x}")
        print("Nothing written.")
        return 1

    edition_rows, name_rows, text_rows, note_rows = [], [], [], []
    for eid, e in editions.items():
        r = rows[eid]
        edition_rows.append((eid, "translation", "en", "ltr", SOURCE, int(r["year"]) if r["year"] else None,
                             r["license"], r["license_status"], r["note"], URL + files[eid].name, "2023-01-06",
                             f"{r['name']}, by {r['author']}; text from the islamitexts corpus",
                             r["notes_edition_id"] or None, None if eid in later else r["duplicate_of"] or None))
        name_rows.append((eid, "en", r["name"], r["author"]))
        text_rows.extend((eid, s, a, t) for (s, a), t in e.texts.items())
        note_rows.extend((eid, seq, *span[k], no, t) for seq, (k, no, t) in enumerate(e.notes, 1))

    con = common.connect(db)
    try:
        quran_schema.drop_legacy(con, quran_schema.OLD_TEXT_TABLES)
        recreated = quran_schema.ensure(con, TABLES)
        con.execute("BEGIN")
        with con:
            quran_schema.delete_editions(con, SOURCE)
            con.executemany(quran_schema.INSERT_EDITION, edition_rows)
            con.executemany("UPDATE edition SET duplicate_of = ? WHERE edition_id = ?", [(d, i) for i, d in copies.items()])
            # copies of an edition that was here, and that a later script writes now
            gone = "duplicate_of IS NOT NULL AND duplicate_of NOT IN (SELECT edition_id FROM edition)"
            later += [i for i, in con.execute(f"SELECT edition_id FROM edition WHERE {gone} ORDER BY 1")]
            con.execute(f"UPDATE edition SET duplicate_of = NULL WHERE {gone}")
            con.executemany("INSERT INTO edition_name VALUES (?,?,?,?)", name_rows)
            con.executemany("INSERT INTO quran_translation_text VALUES (?,?,?,?)", text_rows)
            con.executemany("INSERT INTO quran_commentary VALUES (?,?,?,?,?,?)", note_rows)
            common.record_provenance(con, ["edition.corpus", "quran_commentary.note"], [*files.values(), table],
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
            con.execute("DELETE FROM provenance WHERE table_name = 'commentary.note'")  # the name before 1.1
    finally:
        con.close()

    write_report(reports, editions, rows, same, files, left_out)
    for eid, e in editions.items():
        print(f"  {eid:40} {e.counts['ayahs']:5,d} ayahs  {e.counts['notes']:5,d} notes  "
              f"{e.counts['markers']:5,d} markers, {len(e.missing_notes)} without a note")
    print(f"  total: {len(edition_rows)} editions, {len(text_rows):,} texts, {len(note_rows):,} notes")
    if left_out:
        print(f"  Files not used, a later script writes their edition: {', '.join(left_out)}")
    if later:
        print(f"  Copies not marked yet, their edition is not written: {', '.join(later)}. Run 15 and 16.")
    if recreated:
        print(f"  Re-created (new declaration): {', '.join(recreated)}. Run 08 again to refill the Tanzil editions.")
    print(f"Report: {reports / '13_corpus_editions.md'}")
    return 0


def write_report(reports: Path, editions: dict[str, Edition], rows: dict[str, dict[str, str]],
                 same: dict[str, tuple[str, int, int]], files: dict[str, Path], left_out: list[str]) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    first = ["ayahs", "characters", "notes", "note characters", "markers"]
    measures = first + sorted({k for e in editions.values() for k, n in e.counts.items() if n} - set(first))
    ref = lambda x: f"{x[0][0]}:{x[0][1]} [{x[1]}]"  # noqa: E731
    lines = [
        "# 13 Corpus editions", "", f"Script `{SCRIPT}` v{VERSION}, corpus commit `{COMMIT[:12]}`.", "",
        "All checks passed.", "", "## Editions", "",
        "| Edition | Licence status | Notes from | Duplicate of | Same words as that edition |",
        "| --- | --- | --- | --- | --- |",
        *[f"| {i} | {rows[i]['license_status']} | {rows[i]['notes_edition_id']} | {rows[i]['duplicate_of']} | "
          + (f"{same[i][1]:,} of {same[i][2]:,} ayahs |" if i in same else "|") for i in editions],
        *[f"| {i} (script 08) | | | {d} | {n:,} of {both:,} ayahs |" for i, (d, n, both) in same.items() if i not in editions], "",
        f"Files not used, their edition is written by a later script: {', '.join(left_out) or 'none'}.", "",
        "## Counts", "", "Measures that are 0 for an edition are left blank.", "",
    ]
    for i, e in editions.items():
        lines += [f"### {i}", "", *[f"- {m}: {e.counts[m]:,}" for m in measures if e.counts[m]]]
        if i in KNOWN_EMPTY:
            lines.append("- ayahs with no text in the source: " + ", ".join(f"{s}:{a}" for s, a in sorted(KNOWN_EMPTY[i])))
        if e.missing_notes:
            lines.append(f"- markers whose note is missing from the source ({len(e.missing_notes)}): "
                         + ", ".join(map(ref, e.missing_notes)))
        lines.append("")
    lines += ["## Sources", "", "| File | SHA-256 |", "| --- | --- |",
              *[f"| `{p.name}` | `{common.sha256_of(p)}` |" for p in files.values()]]
    (reports / "13_corpus_editions.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    return run(common.RAW_DIR, common.CONTENT_DB, common.REPORTS_DIR)


if __name__ == "__main__":
    sys.exit(main())
