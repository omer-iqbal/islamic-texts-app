"""App bundle: the files the Flutter app ships (plan sections 3.3 and 6).

Not a content step: it packages what scripts 01-10 built, unchanged, for
the app. Writes into code/app/assets/ (ignored by Git, regenerated):

    content.sqlite     the core tables the app reads, copied verbatim from
                       output/content/content.sqlite; columns used only by
                       the pipeline (text_tanzil, text_norm, Buckwalter
                       forms of morphology) are left out. VACUUMed.
    lane.sqlite        Lane's tables (dictionary, dict_entry, dict_entry_root,
                       dict_segment) and the 07 link tables, a separate file the app attaches at
                       runtime (plan 3.3), so the first launch only has to
                       copy the core file before showing the surah list
    hadith.sqlite      the hadith collections (h01) with their word analysis (h02),
                       another file copied in the background; the Lane links of
                       hadith words (h02) go into lane.sqlite
    fonts/v1/pN.ttf    the 604 V1 page fonts, unpacked from the QUL zip
    fonts/hafs.ttf     KFGQPC Uthmanic Hafs (Unicode text outside the page view)
    fonts/surah_name.ttf, surah_header.ttf
                       QUL surah-name fonts v1 and v2 (surah list, page headers)
    fonts/indopak.ttf  Indopak Nastaleeq: the IndoPak mushaf pages (script 12)
    bundle.json        inputs and outputs with SHA-256 (the app re-copies a
                       database when its hash changes), row counts, build time

Reads
    output/content/content.sqlite                (01, 03, 05, 08, 10, 11, 12 done)
    data/raw/fonts/QPC V1 Font.ttf               a zip of p1.ttf..p604.ttf
    data/raw/fonts/UthmanicHafs_V22.ttf
    data/raw/fonts/Indopak Nastaleeq font.ttf

Checks (any failure: exit code 1, assets left as they were)
    every word has page, line and glyph_v1 (script 10 ran);
    the zip holds exactly p1.ttf..p604.ttf, each a TrueType/OpenType file;
    the IndoPak font is a TrueType/OpenType file;
    every table copied has the row count of its source.

Usage (from the project root)
    python code/pipeline/app_bundle.py
    python code/pipeline/app_bundle.py --no-lane     # leave the Lane tables out
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

SCRIPT = "app_bundle.py"
VERSION = "1.5"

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
FONT_MAGIC = (b"\x00\x01\x00\x00", b"OTTO", b"true")

# table -> columns copied (None: all columns)
TABLES: dict[str, list[str] | None] = {
    "surah": None,
    "surah_name": None,
    "ayah": ["surah", "ayah", "key", "text", "page", "juz", "hizb_quarter", "ruku", "sajda"],
    "word": ["key", "qul_id", "surah", "ayah", "position", "kind", "text", "page", "line", "glyph_v1"],
    "mushaf_line": None,
    "morph": ["word_key", "segment_no", "segment_type", "pos", "form_ar", "lemma_bw", "root_bw", "features"],
    "lemma": ["lemma_bw", "lemma_ar"],
    "root": None,
    "word_root": None,
    "qac_label": None,
    "translation": None,
    "translation_text": None,
    "provenance": None,
    "hadith_collection": None,  # the home screen lists the collections before hadith.sqlite is copied
    "division": None,  # reading units of the Contextual reading view, by 11_divisions.py
    "division_unit": None,
    "indopak_word": None,  # IndoPak mushaf (610 pages), by 12_indopak_layout.py
    "indopak_line": None,
    "indopak_juz": None,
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
}
HADITH_INDEXES = [
    "CREATE UNIQUE INDEX hadith_key ON hadith(key)",
    "CREATE INDEX hadith_book_order ON hadith(collection, book_no, seq)",
    "CREATE INDEX hadith_chapter_seq ON hadith(collection, chapter_no, seq)",
    "CREATE INDEX hadith_ref_key ON hadith_ref(hadith_key)",
    "CREATE INDEX hadith_ref_scheme ON hadith_ref(scheme, hadith_key)",
    "CREATE INDEX hadith_translation_text_key ON hadith_translation_text(hadith_key)",
]
LANE_TABLES: dict[str, list[str] | None] = {
    "dictionary": None,
    "dict_entry": None,
    "dict_entry_root": None,
    "dict_segment": ["id", "entry_id", "seq", "headword_ar", "itype", "source_ref", "page", "body_html"],
    "lane_root_link": None,  # QAC root -> Lane entry, by 07_lane_links.py
    "lane_word_link": None,  # word stem -> Lane passage, by 07_lane_links.py
    "lane_passage_ref": None,  # "see ..." in a passage -> that passage, by 07_lane_links.py
    "hadith_lane_root_link": None,  # roots only hadith words have -> Lane entry, by h02_hadith_lane.py
}
INDEXES = [
    "CREATE UNIQUE INDEX surah_id ON surah(id)",
    "CREATE INDEX surah_name_surah ON surah_name(surah)",
    "CREATE UNIQUE INDEX ayah_key ON ayah(surah, ayah)",
    "CREATE INDEX ayah_page ON ayah(page)",
    "CREATE UNIQUE INDEX word_key ON word(key)",
    "CREATE INDEX word_page_line ON word(page, line, qul_id)",
    "CREATE INDEX word_ayah ON word(surah, ayah, position)",
    # The IndoPak tables share the word ids (qul_id): every IndoPak query joins on them. Without these SQLite
    # built a temporary index over all 83,668 words for each query (the ruku view took 0.5-1.7 s on the phone).
    "CREATE UNIQUE INDEX word_qul ON word(qul_id)",
    "CREATE UNIQUE INDEX mushaf_line_page ON mushaf_line(page, line)",
    "CREATE UNIQUE INDEX morph_key ON morph(word_key, segment_no)",
    "CREATE UNIQUE INDEX lemma_bw ON lemma(lemma_bw)",
    "CREATE UNIQUE INDEX root_bw ON root(root_bw)",
    "CREATE INDEX word_root_key ON word_root(word_key)",
    "CREATE UNIQUE INDEX translation_text_key ON translation_text(surah, ayah, translation_id)",
    "CREATE UNIQUE INDEX division_unit_seq ON division_unit(division_id, seq)",
    "CREATE INDEX indopak_word_page_line ON indopak_word(page, line, qul_id)",
    "CREATE UNIQUE INDEX indopak_word_qul ON indopak_word(qul_id)",
    "CREATE UNIQUE INDEX indopak_line_page ON indopak_line(page, line)",
]
LANE_INDEXES = [
    "CREATE INDEX dict_entry_root_bw ON dict_entry_root(root_bw)",
    "CREATE UNIQUE INDEX dict_entry_id ON dict_entry(id)",
    "CREATE INDEX dict_segment_entry ON dict_segment(entry_id, seq)",
    "CREATE INDEX lane_root_link_root ON lane_root_link(root_bw)",
    "CREATE INDEX lane_word_link_word ON lane_word_link(word_key)",
    "CREATE INDEX lane_passage_ref_segment ON lane_passage_ref(segment_id)",
    "CREATE INDEX hadith_lane_root_link_root ON hadith_lane_root_link(root_bw)",
]


def pack_hadith(src: Path, hadith_db: Path, lane_db: Path | None) -> dict[str, int]:
    """The hadith words, their analyses and Lane links in the app's compact form
    (a per-token copy of hadith_word, hadith_morph and hadith_lane_word_link would
    take 300 MB):

        hadith_text(hadith_key, words)      one row per hadith; words separated by
                                            newlines, each "text TAB pre TAB post TAB
                                            part (i, m or empty) TAB analysis id"
        hadith_analysis(id, source, segments)
                                            each distinct analysis once; segments by
                                            newlines, each "type TAB pos TAB form TAB
                                            lemma_ar TAB root_bw TAB root_ar TAB features"
        lane.sqlite: hadith_analysis_link(analysis_id, segment_no, segment_id, rule, rank)

    Every token with one analysis must have the same Lane links (h02 links a stem by
    its analysis alone); a token whose links differ fails the build."""
    con = sqlite3.connect(f"{src.resolve().as_uri()}?mode=ro", uri=True)
    try:
        segs: dict[tuple[str, int], list[str]] = defaultdict(list)
        source: dict[tuple[str, int], str] = {}
        for k, p, st, pos, form, la, rb, ra, f, so in con.execute(
                "SELECT hadith_key, position, segment_type, pos, form_ar, lemma_ar, root_bw, root_ar, features, source "
                "FROM hadith_morph ORDER BY hadith_key, position, segment_no"):
            segs[(k, p)].append("\t".join((st, pos, form, la or "", rb or "", ra or "", f)))
            if st == "STEM" or (k, p) not in source:   # a token's source is its stem's (h02 may replace
                source[(k, p)] = so                       # farahidi's stem and keep its clitics)
        links: dict[tuple[str, int], list[tuple]] = defaultdict(list)
        for k, p, n, sid, rule, rank in con.execute(
                "SELECT hadith_key, position, segment_no, segment_id, rule, rank FROM hadith_lane_word_link"):
            links[(k, p)].append((n, sid, rule, rank))
        analysis: dict[tuple[str, str], int] = {}
        link_of: dict[int, tuple] = {}
        texts: dict[str, list[str]] = defaultdict(list)
        for k, p, text, pre, post, part in con.execute(
                "SELECT hadith_key, position, text, pre, post, part FROM hadith_word ORDER BY hadith_key, position"):
            aid = ""
            if (k, p) in segs:
                key = (source[(k, p)], "\n".join(segs[(k, p)]))
                a = analysis.setdefault(key, len(analysis) + 1)
                ls = tuple(sorted(links.get((k, p), ())))
                if link_of.setdefault(a, ls) != ls:
                    raise RuntimeError(f"hadith {k} word {p}: Lane links differ from another token with its analysis")
                aid = str(a)
            texts[k].append("\t".join((text, pre, post, {"isnad": "i", "matn": "m"}.get(part or "", ""), aid)))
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


def build_db(src: Path, dst: Path, tables: dict, indexes: list[str]) -> dict[str, int]:
    con = sqlite3.connect(str(dst), uri=True)  # uri=True lets ATTACH open the source read-only
    try:
        con.execute(f"ATTACH DATABASE '{src.resolve().as_uri()}?mode=ro' AS src")
        counts = {}
        for table, cols in tables.items():
            sel = "*" if cols is None else ", ".join(cols)
            con.execute(f"CREATE TABLE {table} AS SELECT {sel} FROM src.{table}")
            n_dst = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            n_src = con.execute(f"SELECT count(*) FROM src.{table}").fetchone()[0]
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


def run(raw: Path, db: Path, assets: Path, lane: bool = True) -> int:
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
        cols = {r[1] for r in con.execute("PRAGMA table_info(word)")}
        if "glyph_v1" not in cols:
            errors.append("content: word.glyph_v1 missing (run 10_layout.py)")
        elif con.execute("SELECT count(*) FROM word WHERE page IS NULL OR line IS NULL "
                         "OR glyph_v1 IS NULL").fetchone()[0]:
            errors.append("content: words without page, line or glyph code (run 10_layout.py)")
        present = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        con.close()
    tables = dict(TABLES, **HADITH_TABLES, **(LANE_TABLES if lane else {}),
                  hadith_word=None, hadith_morph=None, hadith_lane_word_link=None)  # for the presence check
    missing = sorted(set(tables) - present)
    if missing:
        errors.append(f"content: tables missing: {', '.join(missing)}")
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
            counts = build_db(db, out / "content.sqlite", TABLES, INDEXES)
            counts.update({f"hadith.{k}": v for k, v in build_db(db, out / "hadith.sqlite", HADITH_TABLES,
                                                                       HADITH_INDEXES).items()})
            if lane:
                counts.update(build_db(db, out / "lane.sqlite", LANE_TABLES, LANE_INDEXES))
            counts.update(pack_hadith(db, out / "hadith.sqlite", out / "lane.sqlite" if lane else None))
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
                        for name in ("content.sqlite", "lane.sqlite", "hadith.sqlite") if (out / name).exists()},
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
    print(f"Written: {assets}")
    return 0


def main() -> int:
    common.utf8_console()
    return run(common.RAW_DIR, common.CONTENT_DB, APP_ASSETS, lane="--no-lane" not in sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
