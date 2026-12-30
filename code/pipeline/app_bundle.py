"""App bundle: the files the Flutter app ships (plan sections 3.3 and 6).

Not a content step: it packages what scripts 01-10 built, unchanged, for
the app. Writes into code/app/assets/ (ignored by Git, regenerated):

    content.sqlite     the core tables the app reads, copied verbatim from
                       output/content/content.sqlite; columns used only by
                       the pipeline (text_tanzil, text_norm, Buckwalter
                       forms of morphology) are left out. VACUUMed.
    lane.sqlite        Lane's tables (dictionary, dict_entry, dict_entry_root,
                       dict_segment) and the 07 link tables, and Salmone's
                       tables with their root links (06) and word links (09), and
                       Lisan al-'Arab's records, editors' notes and root links
                       (d04, copied from data/text): a separate file the app
                       opens at runtime (plan 3.3), so the first launch only has
                       to copy the core file before showing the surah list
    tafsir.sqlite      the tafsir works (t02, copied from data/text/tafsir): passages,
                       ayah links, margins, Quran quotations, each edition's record; when built
    commentary.sqlite  the hadith commentaries (hc_db.py, from data/text): records,
                       hadith links, editors' notes, chapter links; when built.
    rijal.sqlite       the rijal books, narrator biographies (r03_rijal_db.py, from
                       data/text/rijal): records, name forms, facts; when built.
                       Files of their own, so that a new work does not make the
                       phone copy the other databases again
    hadith.sqlite      the hadith collections (h01) with their word analysis (h02),
                       another file copied in the background; the Lane links of
                       hadith words (h02) go into lane.sqlite; with word_form, every
                       analysed word by its spelling, for looking up a word tapped
                       in a text without an analysis (word_forms.py)
    fonts/v1/pN.ttf    the 604 V1 page fonts, unpacked from the QUL zip
    fonts/hafs.ttf     KFGQPC Uthmanic Hafs (Unicode text outside the page view)
    fonts/surah_name.ttf, surah_header.ttf
                       QUL surah-name fonts v1 and v2 (surah list, page headers)
    fonts/indopak.ttf  Indopak Nastaleeq: the IndoPak mushaf pages (script 12)
    bundle.json        inputs and outputs with SHA-256 (the app re-copies a
                       database when its hash changes), row counts, build time

Reads
    output/content/content.sqlite                (01, 03, 05, 06, 08-12, d04 done)
    data/raw/fonts/QPC V1 Font.ttf               a zip of p1.ttf..p604.ttf
    data/raw/fonts/UthmanicHafs_V22.ttf
    data/raw/fonts/Indopak Nastaleeq font.ttf

Checks (any failure: exit code 1, assets left as they were)
    every word is placed in each mushaf, with a V1 glyph code in the Madinah
    mushaf (scripts 10 and 12 ran);
    the zip holds exactly p1.ttf..p604.ttf, each a TrueType/OpenType file;
    the IndoPak font is a TrueType/OpenType file;
    every table copied has the row count of its source.

Usage (from the project root)
    python code/pipeline/app_bundle.py
    python code/pipeline/app_bundle.py --no-lane     # leave the dictionaries (Lane, Salmone, Lisan) out
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import word_forms  # noqa: E402

SCRIPT = "app_bundle.py"
VERSION = "2.9"

APP_ASSETS = common.PROJECT_ROOT / "code" / "app" / "assets"
V1_FONT_ZIP = Path("fonts") / "QPC V1 Font.ttf"
HAFS_FONT = Path("fonts") / "UthmanicHafs_V22.ttf"
INDOPAK_FONT = Path("fonts") / "Indopak Nastaleeq font.ttf"  # -> fonts/indopak.ttf
# QUL surah-name fonts: "surahNNN" (a ligature) draws surah NNN's name.
SURAH_FONTS = {
    Path("fonts") / "surah-name-v1.ttf": "surah_name.ttf",    # the name alone: surah list
    Path("fonts") / "surah-name-v2.ttf": "surah_header.ttf",  # "surah" + name: Mushaf page headers
}
PAGES = 604
MUSHAFS = ("madinah", "indopak")  # the app draws these (MushafEdition)
FONT_MAGIC = (b"\x00\x01\x00\x00", b"OTTO", b"true")

# table -> columns copied (None: all columns)
TABLES: dict[str, list[str] | None] = {
    "surah": None,
    "surah_name": None,
    "ayah": ["surah_no", "ayah_no", "sajda"],
    "word": ["word_id", "surah_no", "ayah_no", "word_position", "kind"],
    "mushaf": None,  # every mushaf's pages, lines and text (10_layout.py, 12_indopak_layout.py)
    "mushaf_name": None,
    "mushaf_word": None,
    "mushaf_line": None,
    "morph": ["word_id", "segment_no", "segment_type", "pos", "form_ar", "lemma_bw", "root_bw", "features"],
    "lemma": ["lemma_bw", "lemma_ar"],
    "root": None,
    "word_root": None,
    "qac_label": None,
    "edition": None,  # translations now; commentary and tafsir later (08_translations_import.py)
    "edition_name": None,
    "quran_translation_text": None,
    "quran_commentary": None,
    "provenance": None,
    "hadith_collection": None,  # the home screen lists the collections before hadith.sqlite is copied
    "division": None,  # rukus, each mushaf's juz, scholars' divisions (11_divisions.py, 12_indopak_layout.py)
    "division_unit": None,
    "division_unit_name": None,
}
# hadith.sqlite: the collections' text, numbers, words and analysis (h01, h02), copied in the background
HADITH_TABLES: dict[str, list[str] | None] = {
    "hadith_collection": None,
    "hadith_book": None,
    "hadith_chapter": None,
    "hadith": ["key", "collection", "seq", "book_no", "chapter_no", "vol", "page", "words"],
    "hadith_ref": None,
    "hadith_translation": None,
    "hadith_translation_text": None,
    "hadith_translation_place": None,  # where each English record was placed and how much is the same (h01)
    "hadith_paragraph": None,  # where the print starts a new line in a hadith (hadith_db: paragraphs.csv, issue 78)
    "hadith_editor_note": None,  # the editors' notes a hadith cites: Ahmad's footnotes, al-Darimi's grading (issue 100)
    "hadith_heading_note": None,  # the footnotes Ahmad's book and chapter headings cite (issue 127)
}
LANE_TABLES: dict[str, list[str] | None] = {
    "dictionary": None,
    "dict_entry": None,
    "dict_entry_root": None,
    "dict_segment": ["id", "entry_id", "seq", "headword_ar", "itype", "source_ref", "page", "body_html"],
    "lane_root_link": None,  # QAC root -> Lane entry, by 07_lane_links.py
    "lane_word_link": None,  # word stem -> Lane passage, by 07_lane_links.py
    "lane_passage_ref": None,  # "see ..." in a passage -> that passage, by 07_lane_links.py
    "hadith_lane_root_link": None,  # roots only hadith words have -> Lane entry, by h02_hadith_lane.py
    "salmone_entry": None,  # Salmone's dictionary, by 06_salmone_import.py
    "salmone_segment": ["id", "entry_id", "seq", "headword_ar", "page", "body_html"],
    "salmone_root_link": None,  # root of any text -> Salmone entry or passage, by 06_salmone_import.py
    "salmone_word_link": None,  # word of any text -> its own Salmone entries, by 09_salmone_word_links.py
    # Lisan al-'Arab, by d04_lisan_db.py from data/text: each record's text as it is (the app hides markup)
    "lisan_record": ["place", "seq", "kind", "root_bw", "vol", "page", "last_vol", "last_page", "copies", "text"],
    "lisan_note": None,  # the editors' footnotes of a page, keyed editor:V:P
    "lisan_root_link": None,  # root of any text -> Lisan entry (d03_lisan_roots.py, roots.csv)
    "lisan_word": None,  # (root, lemma) -> where Lisan explains the word (d05_lisan_words.py, words.csv)
    # al-Mufradat and al-Nihaya, by d13_mufradat_nihaya_db.py from data/text, a book column apart
    "shamela_dict_record": ["book", "place", "seq", "kind", "root_bw", "vol", "page", "last_vol", "last_page",
                            "text_in", "text"],
    "shamela_dict_note": None,  # the editors' footnotes of a page, keyed editor:V:P
    "shamela_dict_root_link": None,  # root of any text -> entry (d12, d22: roots.csv)
    "shamela_dict_quran_word": None,  # Quran word -> the verse reference al-Raghib explains it at (d12: quran.csv)
    "shamela_dict_hadith_word": None,  # hadith word -> Ibn al-Athir's quotation of it (d22: hadith.csv)
}
# tafsir.sqlite and commentary.sqlite: built when the database has all their tables (t02, hc_db.py)
TAFSIR_TABLES: dict[str, list[str] | None] = {
    "tafsir_edition": None, "tafsir_passage": None, "tafsir_ayah": None, "tafsir_margin": None,
    "tafsir_quote": None,  # the Quran quotations in each passage (t03, quotes.csv): links to the ayahs
    "tafsir_verification": None,  # the passages a person checked against a print (t02, verified.csv)
}
COMMENTARY_TABLES: dict[str, list[str] | None] = {
    "hadith_commentary_edition": None, "hadith_commentary": None, "hadith_commentary_link": None,
    "hadith_commentary_editor": None, "hadith_commentary_chapter": None,
}
# rijal.sqlite: the rijal books, narrator biographies (r03_rijal_db.py, from data/text/rijal)
RIJAL_TABLES: dict[str, list[str] | None] = {"rijal_edition": None, "rijal_entry": None, "rijal_name": None,
                                             "rijal_fact": None, "rijal_editor": None}
OPTIONAL_DBS = {"tafsir.sqlite": TAFSIR_TABLES, "commentary.sqlite": COMMENTARY_TABLES, "rijal.sqlite": RIJAL_TABLES}
SCAN_DBS = ("commentary.sqlite", "tafsir.sqlite")    # with print_scan (scan_db.py), as hadith.sqlite
DB_FILES = ("content.sqlite", "lane.sqlite", "hadith.sqlite", *OPTIONAL_DBS)

def carried(con: sqlite3.Connection) -> dict[str, dict[int, int]]:
    """For each hadith the user reviewed (hadith_db: hadith_word_base), the place its words' links go to: the copy's
    position -> the reviewed text's. What h02 and d22 found is about the copy's words; a word with other letters
    has lost it."""
    out: dict[str, dict[int, int]] = {}
    if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'hadith_reviewed'").fetchone():
        out = {k: {} for k, in con.execute("SELECT hadith_key FROM hadith_reviewed")}
        for k, p, base in con.execute("SELECT hadith_key, position, base_position FROM hadith_word_base "
                                      "WHERE same_letters = 1"):
            out[k][base] = p
    return out


def carried_in(src: Path) -> dict[str, dict[int, int]]:
    con = sqlite3.connect(f"{src.resolve().as_uri()}?mode=ro", uri=True)
    try:
        return carried(con)
    finally:
        con.close()


def carry_quotations(db: Path, moved: dict[str, dict[int, int]]) -> None:
    """shamela_dict_hadith_word (al-Nihaya's quotations of hadith words) in the app's [db], for the reviewed hadith."""
    con = sqlite3.connect(db)
    try:
        for k, to in moved.items():
            rows = con.execute("SELECT * FROM shamela_dict_hadith_word WHERE hadith_key = ?", (k,)).fetchall()
            at = [c[1] for c in con.execute("PRAGMA table_info(shamela_dict_hadith_word)")].index("position")
            con.execute("DELETE FROM shamela_dict_hadith_word WHERE hadith_key = ?", (k,))
            new = [(*r[:at], to[r[at]], *r[at + 1:]) for r in rows if r[at] in to]
            if new:
                con.executemany(f"INSERT INTO shamela_dict_hadith_word VALUES ({','.join('?' * len(new[0]))})", new)
        con.commit()
    finally:
        con.close()


def pack_hadith(src: Path, hadith_db: Path, lane_db: Path | None) -> dict[str, int]:
    """The hadith words, their analyses and Lane links in the app's compact form
    (a per-token copy of hadith_word, hadith_morph and hadith_lane_word_link would
    take 300 MB):

        hadith_text(hadith_key, words)      one row per hadith; words separated by
                                            newlines, each "text TAB pre TAB post TAB
                                            part (i, m or empty) TAB analysis id TAB
                                            the print's form" (empty when it is text:
                                            text has the sources' vowels, the print's
                                            form is what the print has)
        hadith_analysis(id, source, segments)
                                            each distinct analysis once; segments by
                                            newlines, each "type TAB pos TAB form TAB
                                            lemma_ar TAB root_bw TAB root_ar TAB features"
        lane.sqlite: hadith_analysis_link(analysis_id, segment_no, segment_id, rule, rank)

    Every token with one analysis must have the same Lane links (h02 links a stem by
    its analysis alone); a token whose links differ fails the build."""
    con = sqlite3.connect(f"{src.resolve().as_uri()}?mode=ro", uri=True)
    try:
        moved = carried(con)
        segs: dict[tuple[str, int], list[str]] = defaultdict(list)
        source: dict[tuple[str, int], str] = {}
        for k, p, st, pos, form, la, rb, ra, f, so in con.execute(
                "SELECT hadith_key, position, segment_type, pos, form_ar, lemma_ar, root_bw, root_ar, features, source "
                "FROM hadith_morph ORDER BY hadith_key, position, segment_no"):
            if k in moved and (p := moved[k].get(p)) is None:
                continue
            segs[(k, p)].append("\t".join((st, pos, form, la or "", rb or "", ra or "", f)))
            if st == "STEM" or (k, p) not in source:   # a token's source is its stem's (h02 may replace
                source[(k, p)] = so                       # farahidi's stem and keep its clitics)
        links: dict[tuple[str, int], list[tuple]] = defaultdict(list)
        for k, p, n, sid, rule, rank in con.execute(
                "SELECT hadith_key, position, segment_no, segment_id, rule, rank FROM hadith_lane_word_link"):
            if k in moved and (p := moved[k].get(p)) is None:
                continue
            links[(k, p)].append((n, sid, rule, rank))
        analysis: dict[tuple[str, str], int] = {}
        link_of: dict[int, tuple] = {}
        texts: dict[str, list[str]] = defaultdict(list)
        for k, p, text, pre, post, part, printed in con.execute(
                "SELECT hadith_key, position, text, pre, post, part, text_print FROM hadith_word "
                "ORDER BY hadith_key, position"):
            aid = ""
            if (k, p) in segs:
                key = (source[(k, p)], "\n".join(segs[(k, p)]))
                a = analysis.setdefault(key, len(analysis) + 1)
                ls = tuple(sorted(links.get((k, p), ())))
                if link_of.setdefault(a, ls) != ls:
                    raise RuntimeError(f"hadith {k} word {p}: Lane links differ from another token with its analysis")
                aid = str(a)
            texts[k].append("\t".join((text, pre, post, {"isnad": "i", "matn": "m"}.get(part or "", ""), aid,
                                       "" if printed == text else printed)))
    finally:
        con.close()
    out = sqlite3.connect(hadith_db)
    try:
        out.execute("CREATE TABLE hadith_text (hadith_key TEXT PRIMARY KEY, words TEXT NOT NULL) WITHOUT ROWID")
        out.executemany("INSERT INTO hadith_text VALUES (?, ?)", ((k, "\n".join(v)) for k, v in texts.items()))
        out.execute("CREATE TABLE hadith_analysis (id INTEGER PRIMARY KEY, source TEXT NOT NULL, segments TEXT NOT NULL)")
        out.executemany("INSERT INTO hadith_analysis VALUES (?, ?, ?)", ((i, so, sg) for (so, sg), i in analysis.items()))
        out.commit()
        out.execute("VACUUM")
    finally:
        out.close()
    counts = {"hadith.hadith_text": len(texts), "hadith.hadith_analysis": len(analysis)}
    if lane_db is not None:
        out = sqlite3.connect(lane_db)
        try:
            out.execute("CREATE TABLE hadith_analysis_link (analysis_id INTEGER NOT NULL, segment_no INTEGER NOT NULL, "
                        "segment_id INTEGER NOT NULL, rule TEXT NOT NULL, rank INTEGER NOT NULL)")
            rows = [(a, *l) for a, ls in link_of.items() for l in ls]
            out.executemany("INSERT INTO hadith_analysis_link VALUES (?, ?, ?, ?, ?)", rows)
            out.execute("CREATE INDEX hadith_analysis_link_id ON hadith_analysis_link(analysis_id)")
            out.commit()
            out.execute("VACUUM")
        finally:
            out.close()
        counts["hadith_analysis_link"] = len(rows)
    return counts


def check_font_zip(path: Path) -> list[str]:
    errors = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        want = {f"p{n}.ttf" for n in range(1, PAGES + 1)}
        if set(names) != want or len(names) != PAGES:
            errors.append(f"font zip: {len(names)} entries, expected exactly p1.ttf..p{PAGES}.ttf "
                          f"({len(want - set(names))} missing, {len(set(names) - want)} unexpected)")
        else:
            bad = [n for n in names if z.read(n)[:4] not in FONT_MAGIC]
            if bad:
                errors.append(f"font zip: {len(bad)} entries are not fonts, first {bad[0]}")
    return errors


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def declared(con: sqlite3.Connection, table: str, cols: list[str] | None) -> tuple[str, list[str], list[str]]:
    """The app's declaration of [table] (in the attached database src), built from the
    pipeline's: its columns ([cols] only, when given), primary key, UNIQUE constraints,
    foreign keys and WITHOUT ROWID, and the CREATE INDEX statements whose columns are all
    copied. CHECK constraints stay in the pipeline. Returns (CREATE TABLE, CREATE INDEX
    statements, the columns copied)."""
    info = con.execute(f"PRAGMA src.table_info({quote(table)})").fetchall()  # cid, name, type, notnull, dflt, pk
    names = [r[1] for r in info]
    keep = names if cols is None else cols
    unknown = [c for c in keep if c not in names]
    if unknown:
        raise RuntimeError(f"{table}: no column {', '.join(unknown)} in the pipeline database")
    pk = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])]
    if any(c not in keep for c in pk):
        raise RuntimeError(f"{table}: the primary key ({', '.join(pk)}) is not all copied")
    parts = [" ".join(x for x in (quote(name), typ, "NOT NULL" if notnull else "",
                                  f"DEFAULT {dflt}" if dflt is not None else "") if x)
             for _cid, name, typ, notnull, dflt, _pk in info if name in keep]
    if pk:
        parts.append(f"PRIMARY KEY ({', '.join(map(quote, pk))})")
    indexes = []
    for _seq, iname, _unique, origin, _partial in con.execute(f"PRAGMA src.index_list({quote(table)})").fetchall():
        icols = [r[2] for r in con.execute(f"PRAGMA src.index_info({quote(iname)})")]
        if None in icols or any(c not in keep for c in icols):
            continue  # an expression index, or one on a column the app does not get
        if origin == "u":
            parts.append(f"UNIQUE ({', '.join(map(quote, icols))})")
        elif origin == "c":
            indexes.append(con.execute("SELECT sql FROM src.sqlite_master WHERE type = 'index' AND name = ?",
                                       (iname,)).fetchone()[0])
    fks: dict[int, tuple[str, list, list]] = {}
    for fid, _seq, ref, frm, to, *_ in con.execute(f"PRAGMA src.foreign_key_list({quote(table)})").fetchall():
        fks.setdefault(fid, (ref, [], []))
        fks[fid][1].append(frm)
        fks[fid][2].append(to)
    for ref, frm, to in fks.values():
        if all(c in keep for c in frm):
            target = "" if None in to else f" ({', '.join(map(quote, to))})"
            parts.append(f"FOREIGN KEY ({', '.join(map(quote, frm))}) REFERENCES {quote(ref)}{target}")
    sql = con.execute("SELECT sql FROM src.sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone()[0]
    without_rowid = re.search(r"\)\s*WITHOUT\s+ROWID\s*;?\s*$", sql, re.I) is not None
    create = (f"CREATE TABLE {quote(table)} (\n    " + ",\n    ".join(parts) + ")"
              + (" WITHOUT ROWID" if without_rowid else ""))
    return create, indexes, keep


def build_db(src: Path, dst: Path, tables: dict) -> dict[str, int]:
    """Copies [tables] (table -> columns, None: all) with the keys and indexes the pipeline
    declares for them (see declared): the app's copy has the same keys as the pipeline's."""
    con = sqlite3.connect(str(dst), uri=True)  # uri=True lets ATTACH open the source read-only
    try:
        con.execute(f"ATTACH DATABASE '{src.resolve().as_uri()}?mode=ro' AS src")
        counts, indexes = {}, []
        for table, cols in tables.items():
            create, idx, keep = declared(con, table, cols)
            con.execute(create)
            indexes += idx
            sel = ", ".join(map(quote, keep))
            con.execute(f"INSERT INTO main.{quote(table)} ({sel}) SELECT {sel} FROM src.{quote(table)}")
            n_dst = con.execute(f"SELECT count(*) FROM main.{quote(table)}").fetchone()[0]
            n_src = con.execute(f"SELECT count(*) FROM src.{quote(table)}").fetchone()[0]
            if n_dst != n_src:
                raise RuntimeError(f"{table}: copied {n_dst} rows of {n_src}")
            counts[table] = n_dst
        con.commit()
        con.execute("DETACH DATABASE src")
        for sql in indexes:
            con.execute(sql)
        con.execute("ANALYZE")
        con.commit()
        con.execute("VACUUM")
    finally:
        con.close()
    return counts


def text_errors(db: Path, text_root: Path) -> list[str]:
    """The database's translations and notes against data/text/ (14_text.py): they must be equal."""
    t14 = common.load_script("14_text.py")
    text = t14.read_text(text_root)
    if text.errors:
        return [f"data/text/ does not pass its check ({len(text.errors)} errors): run 14_text.py"]
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        if not con.execute("SELECT count(*) FROM sqlite_master WHERE name = 'verification'").fetchone()[0]:
            return ["content: no verification table: run 14_text.py"]
        return [f"content: {x}: run 14_text.py" for x in t14.prove(con, text)]
    finally:
        con.close()


def run(raw: Path, db: Path, assets: Path, lane: bool = True, text_root: Path | None = None) -> int:
    """[text_root]: data/text/, which the database's translations and notes must equal (None: not checked)."""
    print(f"{SCRIPT} v{VERSION}" + ("" if lane else " (no Lane)"))
    zip_path, hafs_path, indopak_path = raw / V1_FONT_ZIP, raw / HAFS_FONT, raw / INDOPAK_FONT
    surah_fonts = {raw / src: name for src, name in SURAH_FONTS.items()}
    for p in (db, zip_path, hafs_path, indopak_path, *surah_fonts):
        if not p.exists():
            print(f"  FAIL missing input {p}")
            return 1
    errors = check_font_zip(zip_path)
    if indopak_path.read_bytes()[:4] not in FONT_MAGIC:
        errors.append(f"IndoPak font: {INDOPAK_FONT.as_posix()} is not a TrueType/OpenType file")
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        present = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if {"mushaf", "mushaf_word", "word"} <= present:
            for m in MUSHAFS:
                placed = con.execute("SELECT count(*) FROM word JOIN mushaf_word USING (word_id) "
                                     "WHERE mushaf_id = ?", (m,)).fetchone()[0]
                if placed != con.execute("SELECT count(*) FROM word").fetchone()[0]:
                    errors.append(f"content: mushaf {m}: not every word is placed (run its layout script)")
            if con.execute("SELECT count(*) FROM mushaf_word WHERE mushaf_id = 'madinah' "
                           "AND glyph IS NULL").fetchone()[0]:
                errors.append("content: Madinah words without a V1 glyph code (run 10_layout.py)")
    finally:
        con.close()
    tables = dict(TABLES, **HADITH_TABLES, **(LANE_TABLES if lane else {}),
                  hadith_word=None, hadith_morph=None, hadith_lane_word_link=None)  # for the presence check
    missing = sorted(set(tables) - present)
    if missing:
        errors.append(f"content: tables missing: {', '.join(missing)}")
    # written by 14_text.py: verifications and who made them, word matches, the state of the user's own
    # passages, own hadith notes; by scan_db.py: where each print's scans are (print_scan, in each file its
    # screens open: hadith.sqlite and SCAN_DBS) and each hadith's page on the scan (print_scan_page)
    content_tables = dict(TABLES, **{t: None for t in ("verification", "person", "word_match", "text_status",
                                                   "quran_translation_page", "quran_note_page", "quran_translation_group")
                                     if t in present})
    hadith_tables = dict(HADITH_TABLES, **{t: None for t in ("hadith_translation_note", "print_scan", "print_scan_page",
                                                             "hadith_reviewed", "hadith_text_verification")
                                           if t in present})
    if text_root is not None and not missing:
        errors += text_errors(db, text_root)
    if errors:
        for e in errors:
            print(f"  FAIL {e}")
        print("Nothing written.")
        return 1

    # Build everything in a scratch folder, then swap it in.
    assets.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=assets.parent) as tmp:
        out = Path(tmp) / "assets"
        (out / "fonts" / "v1").mkdir(parents=True)
        try:
            counts = build_db(db, out / "content.sqlite", content_tables)
            counts.update({f"hadith.{k}": v for k, v in build_db(db, out / "hadith.sqlite", hadith_tables).items()})
            if lane:
                counts.update(build_db(db, out / "lane.sqlite", LANE_TABLES))
            counts.update(pack_hadith(db, out / "hadith.sqlite", out / "lane.sqlite" if lane else None))
            counts.update(word_forms.build(out / "hadith.sqlite"))
            for name, group in OPTIONAL_DBS.items():
                if set(group) <= present:
                    extra = {"print_scan": None} if name in SCAN_DBS and "print_scan" in present else {}
                    counts.update({(f"{name.removesuffix('.sqlite')}.{k}" if k in extra else k): v
                                   for k, v in build_db(db, out / name, dict(group, **extra)).items()})
                    if "shamela_dict_hadith_word" in group:
                        carry_quotations(out / name, carried_in(db))
                else:
                    print(f"  {name}: not built: the database lacks {', '.join(sorted(set(group) - present))}")
        except RuntimeError as e:
            print(f"  FAIL {e}")
            print("Nothing written.")
            return 1
        with zipfile.ZipFile(zip_path) as z:
            for n in range(1, PAGES + 1):
                (out / "fonts" / "v1" / f"p{n}.ttf").write_bytes(z.read(f"p{n}.ttf"))
        shutil.copyfile(hafs_path, out / "fonts" / "hafs.ttf")
        shutil.copyfile(indopak_path, out / "fonts" / "indopak.ttf")
        for src, name in surah_fonts.items():
            shutil.copyfile(src, out / "fonts" / name)
        manifest = {
            "script": SCRIPT, "version": VERSION,
            "built_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "lane": lane,
            "inputs": {str(p.relative_to(common.PROJECT_ROOT).as_posix()) if p.is_relative_to(common.PROJECT_ROOT)
                       else p.name: common.sha256_of(p)
                       for p in (db, zip_path, hafs_path, indopak_path, *surah_fonts)},
            "tables": counts,
            "outputs": {name: common.sha256_of(out / name)
                        for name in DB_FILES if (out / name).exists()},
        }
        (out / "bundle.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
        if assets.exists():
            shutil.rmtree(assets)
        shutil.move(str(out), str(assets))

    size = (assets / "content.sqlite").stat().st_size
    lane_size = (assets / "lane.sqlite").stat().st_size if lane else 0
    hadith_size = (assets / "hadith.sqlite").stat().st_size
    font_size = sum(p.stat().st_size for p in (assets / "fonts" / "v1").iterdir())
    for t, n in counts.items():
        print(f"  {t:20} {n:9,d} rows")
    print(f"  content.sqlite {size / 1e6:6.1f} MB; lane.sqlite {lane_size / 1e6:6.1f} MB; "
          f"hadith.sqlite {hadith_size / 1e6:6.1f} MB; "
          f"V1 page fonts {PAGES} files, {font_size / 1e6:6.1f} MB")
    for name in OPTIONAL_DBS:
        if (assets / name).exists():
            print(f"  {name} {(assets / name).stat().st_size / 1e6:6.1f} MB")
    print(f"Written: {assets}")
    return 0


def main() -> int:
    common.utf8_console()
    return run(common.RAW_DIR, common.CONTENT_DB, APP_ASSETS, lane="--no-lane" not in sys.argv[1:],
               text_root=common.PROJECT_ROOT / "data" / "text")


if __name__ == "__main__":
    sys.exit(main())
