"""The Quran tables: one declaration for the pipeline database and the app's copy
(code/docs/schema-redesign.md).

Several scripts write rows of one table (each mushaf's rows by its own script),
so the CREATE statements live here, not in the scripts. A script calls
ensure() for the tables it writes, then deletes and writes only its own rows.

Columns marked "pipeline only" are not copied into the app (app_bundle.py
lists the columns it copies); app_bundle.py copies every key and index here
whose columns it copies.
"""

from __future__ import annotations

import re
import sqlite3

# table -> its CREATE TABLE and CREATE INDEX statements
TABLES: dict[str, list[str]] = {
    "surah": ["""CREATE TABLE surah (
    surah_no         INTEGER PRIMARY KEY,
    ayah_count       INTEGER NOT NULL,
    revelation_type  TEXT NOT NULL CHECK (revelation_type IN ('meccan', 'medinan')),  -- a code
    revelation_order INTEGER)"""],
    "surah_name": ["""CREATE TABLE surah_name (
    surah_no   INTEGER NOT NULL REFERENCES surah (surah_no),
    name       TEXT NOT NULL,
    language   TEXT NOT NULL,      -- ar, ar-Latn (transliteration), en
    is_primary INTEGER NOT NULL,
    source     TEXT NOT NULL,
    PRIMARY KEY (surah_no, language, name)) WITHOUT ROWID"""],
    "ayah": ["""CREATE TABLE ayah (
    surah_no     INTEGER NOT NULL REFERENCES surah (surah_no),
    ayah_no      INTEGER NOT NULL,
    sajda        TEXT CHECK (sajda IN ('recommended', 'obligatory')),
    text_tanzil  TEXT NOT NULL,      -- pipeline only: Tanzil text, verbatim (cross-check; CC BY 3.0)
    text_norm    TEXT NOT NULL,      -- pipeline only: matching form, see arabic.match_form
    PRIMARY KEY (surah_no, ayah_no)) WITHOUT ROWID"""],
    "word": ["""CREATE TABLE word (
    word_id       INTEGER PRIMARY KEY,  -- QUL's word id: 1..83,668 in reading order
    surah_no      INTEGER NOT NULL,
    ayah_no       INTEGER NOT NULL,
    word_position INTEGER NOT NULL,     -- the word's place in the ayah, from 1; the ayah-end marker is last
    kind          TEXT NOT NULL CHECK (kind IN ('word', 'ayah_end')),
    text          TEXT NOT NULL,        -- pipeline only: KFGQPC Hafs, verbatim (each mushaf's text is in mushaf_word)
    text_norm     TEXT NOT NULL,        -- pipeline only: matching form ('' for ayah-end markers)
    UNIQUE (surah_no, ayah_no, word_position),
    FOREIGN KEY (surah_no, ayah_no) REFERENCES ayah (surah_no, ayah_no))""",
             "CREATE INDEX word_norm ON word (text_norm)"],
    "mushaf": ["""CREATE TABLE mushaf (
    mushaf_id      TEXT PRIMARY KEY,   -- a code: 'madinah', 'indopak'
    page_count     INTEGER NOT NULL,
    lines_per_page INTEGER NOT NULL,
    font           TEXT NOT NULL,      -- a code: 'qpc_v1' (a font per page), 'indopak_nastaleeq'
    CHECK (page_count > 0)) WITHOUT ROWID"""],
    "mushaf_name": ["""CREATE TABLE mushaf_name (
    mushaf_id  TEXT NOT NULL REFERENCES mushaf (mushaf_id),
    language   TEXT NOT NULL,
    name       TEXT NOT NULL,
    is_primary INTEGER NOT NULL,
    PRIMARY KEY (mushaf_id, language, name)) WITHOUT ROWID"""],
    "mushaf_word": ["""CREATE TABLE mushaf_word (
    mushaf_id TEXT NOT NULL REFERENCES mushaf (mushaf_id),
    word_id   INTEGER NOT NULL REFERENCES word (word_id),
    page      INTEGER NOT NULL,
    line      INTEGER NOT NULL,
    text      TEXT NOT NULL,           -- the word as this mushaf prints it (Unicode)
    glyph     TEXT,                    -- the code that draws it in its page's font (page-font mushafs only)
    PRIMARY KEY (mushaf_id, word_id)) WITHOUT ROWID""",
                    "CREATE INDEX mushaf_word_page ON mushaf_word (mushaf_id, page, line)"],
    "mushaf_line": ["""CREATE TABLE mushaf_line (
    mushaf_id     TEXT NOT NULL REFERENCES mushaf (mushaf_id),
    page          INTEGER NOT NULL,
    line          INTEGER NOT NULL,
    line_type     TEXT NOT NULL CHECK (line_type IN ('ayah', 'surah_name', 'basmallah')),
    is_centered   INTEGER NOT NULL,
    surah_no      INTEGER REFERENCES surah (surah_no),  -- surah_name lines only
    first_word_id INTEGER REFERENCES word (word_id),    -- ayah lines only
    last_word_id  INTEGER REFERENCES word (word_id),
    PRIMARY KEY (mushaf_id, page, line)) WITHOUT ROWID"""],
    "division": ["""CREATE TABLE division (
    division_id TEXT PRIMARY KEY,      -- 'ruku', 'madinah_juz', 'madinah_hizb_quarter', 'indopak_juz', ...
    name        TEXT NOT NULL,         -- a code: what one unit is ('ruku', 'juz', 'hizb_quarter'); the app labels it
    mushaf_id   TEXT REFERENCES mushaf (mushaf_id),  -- NULL: the same in every mushaf
    source      TEXT NOT NULL,
    sort        INTEGER NOT NULL) WITHOUT ROWID"""],
    "division_unit": ["""CREATE TABLE division_unit (
    division_id    TEXT NOT NULL REFERENCES division (division_id),
    seq            INTEGER NOT NULL,   -- 1..n in reading order (a ruku or juz: its number)
    first_surah_no INTEGER NOT NULL,
    first_ayah_no  INTEGER NOT NULL,
    last_surah_no  INTEGER NOT NULL,
    last_ayah_no   INTEGER NOT NULL,
    PRIMARY KEY (division_id, seq),
    FOREIGN KEY (first_surah_no, first_ayah_no) REFERENCES ayah (surah_no, ayah_no),
    FOREIGN KEY (last_surah_no, last_ayah_no) REFERENCES ayah (surah_no, ayah_no)) WITHOUT ROWID"""],
    "division_unit_name": ["""CREATE TABLE division_unit_name (
    division_id TEXT NOT NULL,
    seq         INTEGER NOT NULL,
    language    TEXT NOT NULL,
    name        TEXT NOT NULL,         -- a unit's own heading (a scholar's title, a juz's name)
    PRIMARY KEY (division_id, seq, language),
    FOREIGN KEY (division_id, seq) REFERENCES division_unit (division_id, seq)) WITHOUT ROWID"""],
    "edition": ["""CREATE TABLE edition (
    edition_id     TEXT PRIMARY KEY,   -- 'en.sahih' (Tanzil's id for its translations)
    kind           TEXT NOT NULL CHECK (kind IN ('translation', 'commentary', 'tafsir')),
    language       TEXT NOT NULL,      -- of the text: en, ur, ...
    direction      TEXT NOT NULL CHECK (direction IN ('ltr', 'rtl')),
    source         TEXT NOT NULL,      -- where the text comes from: 'Tanzil.net' (08), 'islamitexts-corpus' (13)
    year           INTEGER,            -- of this edition, when known
    license        TEXT NOT NULL,
    license_status TEXT NOT NULL,      -- recorded, to_verify, private_only (data/overrides/translations.csv)
    license_note   TEXT,
    source_url     TEXT NOT NULL,
    source_updated TEXT,
    attribution    TEXT NOT NULL,
    notes_edition_id TEXT REFERENCES edition (edition_id),  -- its note markers point to this edition's notes (NULL: its own)
    duplicate_of     TEXT REFERENCES edition (edition_id)   -- another copy of this edition's text: the app lists only that
    ) WITHOUT ROWID"""],
    "edition_name": ["""CREATE TABLE edition_name (
    edition_id TEXT NOT NULL REFERENCES edition (edition_id),
    language   TEXT NOT NULL,          -- of the name
    name       TEXT NOT NULL,          -- 'Sahih International'
    author     TEXT NOT NULL,          -- the translator or commentator
    PRIMARY KEY (edition_id, language)) WITHOUT ROWID"""],
    "quran_translation_text": ["""CREATE TABLE quran_translation_text (
    edition_id TEXT NOT NULL REFERENCES edition (edition_id),
    surah_no   INTEGER NOT NULL,
    ayah_no    INTEGER NOT NULL,
    text       TEXT NOT NULL,          -- verbatim; a numbered note's marker is [^N], N = quran_commentary.note_no
    PRIMARY KEY (edition_id, surah_no, ayah_no),
    FOREIGN KEY (surah_no, ayah_no) REFERENCES ayah (surah_no, ayah_no)) WITHOUT ROWID"""],
    "quran_commentary": ["""CREATE TABLE quran_commentary (
    edition_id    TEXT NOT NULL REFERENCES edition (edition_id),
    seq           INTEGER NOT NULL,    -- the author's reading order across the whole work
    parent_seq    INTEGER,             -- the piece this one sits under (NULL: top level)
    first_word_id INTEGER REFERENCES word (word_id),  -- the anchor, if the piece is about specific text
    last_word_id  INTEGER REFERENCES word (word_id),
    kind          TEXT NOT NULL CHECK (kind IN ('opening', 'explanation', 'question', 'answer', 'digression',
                                                'closing', 'note')),
    note_no       TEXT,                -- numbered notes: the number as printed ('45', '25a', '2122-A'), as in the marker
    text          TEXT NOT NULL,       -- paragraphs separated by a newline
    PRIMARY KEY (edition_id, seq),
    FOREIGN KEY (edition_id, parent_seq) REFERENCES quran_commentary (edition_id, seq)) WITHOUT ROWID""",
                   "CREATE INDEX quran_commentary_anchor ON quran_commentary (edition_id, first_word_id)"],
}


INSERT_EDITION = ("INSERT INTO edition (edition_id, kind, language, direction, source, year, license, license_status, "
                  "license_note, source_url, source_updated, attribution, notes_edition_id, duplicate_of) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)")


def delete_editions(con: sqlite3.Connection, source: str) -> None:
    """Deletes the editions from [source] with their names, texts and notes, and the rows of
    editions that are gone (ensure() re-created the edition table empty). Call inside a
    transaction; other editions may point at these, so foreign keys are checked at its end."""
    con.execute("PRAGMA defer_foreign_keys = ON")
    for t in ("quran_commentary", "quran_translation_text", "edition_name"):
        con.execute(f"DELETE FROM {t} WHERE edition_id NOT IN (SELECT edition_id FROM edition WHERE source <> ?)",
                    (source,))
    con.execute("DELETE FROM edition WHERE source = ?", (source,))


def _norm(sql: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"--[^\n]*", "", sql)).strip()


def _have(con: sqlite3.Connection, table: str) -> list[str]:
    rows = con.execute("SELECT type, sql FROM sqlite_master WHERE tbl_name = ? AND sql IS NOT NULL "
                       "ORDER BY type DESC, name", (table,)).fetchall()
    return [sql for _t, sql in rows]


def ensure(con: sqlite3.Connection, tables: list[str]) -> list[str]:
    """Creates each of [tables] that is missing, and re-creates (empty) any whose declaration
    changed. Call outside a transaction. Returns the tables re-created, so the caller can say
    which other scripts must run again to refill them."""
    recreated = []
    for t in tables:
        want = TABLES[t]
        have = _have(con, t)
        if have and sorted(map(_norm, have)) == sorted(map(_norm, want)):
            continue
        con.commit()
        con.execute("PRAGMA foreign_keys = OFF")  # other tables may point at its rows
        try:
            with con:
                if have:
                    con.execute(f"DROP TABLE {t}")
                    recreated.append(t)
                for sql in want:
                    con.execute(sql)
        finally:
            con.execute("PRAGMA foreign_keys = ON")
    return recreated


# The text tables under their names before 2026-12-19 ('translation': before 2.0 of script 08).
OLD_TEXT_TABLES = ["translation_text", "commentary", "translation"]


def drop_legacy(con: sqlite3.Connection, tables: list[str]) -> None:
    """Drops tables of the schema before the redesign."""
    con.commit()
    con.execute("PRAGMA foreign_keys = OFF")
    try:
        with con:
            for t in tables:
                con.execute(f"DROP TABLE IF EXISTS {t}")
    finally:
        con.execute("PRAGMA foreign_keys = ON")


def foreign_key_errors(con: sqlite3.Connection) -> list[str]:
    """Rows that point at a row that does not exist (PRAGMA foreign_key_check), summarised by
    table and target: '12 rows of mushaf_word -> word'."""
    counts: dict[tuple[str, str], int] = {}
    for table, _rowid, parent, _fk in con.execute("PRAGMA foreign_key_check"):
        counts[(table, parent)] = counts.get((table, parent), 0) + 1
    return [f"{n} rows of {t} -> {p}" for (t, p), n in sorted(counts.items())]
