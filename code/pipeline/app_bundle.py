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
    fonts/v1/pN.ttf    the 604 V1 page fonts, unpacked from the QUL zip
    fonts/hafs.ttf     KFGQPC Uthmanic Hafs (Unicode text outside the page view)
    fonts/surah_name.ttf, surah_header.ttf
                       QUL surah-name fonts v1 and v2 (surah list, page headers)
    bundle.json        inputs and outputs with SHA-256 (the app re-copies a
                       database when its hash changes), row counts, build time

Reads
    output/content/content.sqlite                (01, 03, 05, 08, 10 done)
    data/raw/fonts/QPC V1 Font.ttf               a zip of p1.ttf..p604.ttf
    data/raw/fonts/UthmanicHafs_V22.ttf

Checks (any failure: exit code 1, assets left as they were)
    every word has page, line and glyph_v1 (script 10 ran);
    the zip holds exactly p1.ttf..p604.ttf, each a TrueType/OpenType file;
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

SCRIPT = "app_bundle.py"
VERSION = "1.0"

APP_ASSETS = common.PROJECT_ROOT / "code" / "app" / "assets"
V1_FONT_ZIP = Path("fonts") / "QPC V1 Font.ttf"
HAFS_FONT = Path("fonts") / "UthmanicHafs_V22.ttf"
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
}
LANE_TABLES: dict[str, list[str] | None] = {
    "dictionary": None,
    "dict_entry": None,
    "dict_entry_root": None,
    "dict_segment": ["id", "entry_id", "seq", "headword_ar", "itype", "source_ref", "page", "body_html"],
    "lane_root_link": None,  # QAC root -> Lane entry, by 07_lane_links.py
    "lane_word_link": None,  # word stem -> Lane passage, by 07_lane_links.py
    "lane_passage_ref": None,  # "see ..." in a passage -> that passage, by 07_lane_links.py
}
INDEXES = [
    "CREATE UNIQUE INDEX surah_id ON surah(id)",
    "CREATE INDEX surah_name_surah ON surah_name(surah)",
    "CREATE UNIQUE INDEX ayah_key ON ayah(surah, ayah)",
    "CREATE INDEX ayah_page ON ayah(page)",
    "CREATE UNIQUE INDEX word_key ON word(key)",
    "CREATE INDEX word_page_line ON word(page, line, qul_id)",
    "CREATE INDEX word_ayah ON word(surah, ayah, position)",
    "CREATE UNIQUE INDEX mushaf_line_page ON mushaf_line(page, line)",
    "CREATE UNIQUE INDEX morph_key ON morph(word_key, segment_no)",
    "CREATE UNIQUE INDEX lemma_bw ON lemma(lemma_bw)",
    "CREATE UNIQUE INDEX root_bw ON root(root_bw)",
    "CREATE INDEX word_root_key ON word_root(word_key)",
    "CREATE UNIQUE INDEX translation_text_key ON translation_text(surah, ayah, translation_id)",
]
LANE_INDEXES = [
    "CREATE INDEX dict_entry_root_bw ON dict_entry_root(root_bw)",
    "CREATE UNIQUE INDEX dict_entry_id ON dict_entry(id)",
    "CREATE INDEX dict_segment_entry ON dict_segment(entry_id, seq)",
    "CREATE INDEX lane_root_link_root ON lane_root_link(root_bw)",
    "CREATE INDEX lane_word_link_word ON lane_word_link(word_key)",
    "CREATE INDEX lane_passage_ref_segment ON lane_passage_ref(segment_id)",
]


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
    zip_path, hafs_path = raw / V1_FONT_ZIP, raw / HAFS_FONT
    surah_fonts = {raw / src: name for src, name in SURAH_FONTS.items()}
    for p in (db, zip_path, hafs_path, *surah_fonts):
        if not p.exists():
            print(f"  FAIL missing input {p}")
            return 1
    errors = check_font_zip(zip_path)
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
    tables = dict(TABLES, **(LANE_TABLES if lane else {}))  # for the presence check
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
            if lane:
                counts.update(build_db(db, out / "lane.sqlite", LANE_TABLES, LANE_INDEXES))
        except RuntimeError as e:
            print(f"  FAIL {e}")
            print("Nothing written.")
            return 1
        with zipfile.ZipFile(zip_path) as z:
            for n in range(1, PAGES + 1):
                (out / "fonts" / "v1" / f"p{n}.ttf").write_bytes(z.read(f"p{n}.ttf"))
        shutil.copyfile(hafs_path, out / "fonts" / "hafs.ttf")
        for src, name in surah_fonts.items():
            shutil.copyfile(src, out / "fonts" / name)
        manifest = {
            "script": SCRIPT, "version": VERSION,
            "built_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "lane": lane,
            "inputs": {str(p.relative_to(common.PROJECT_ROOT).as_posix()) if p.is_relative_to(common.PROJECT_ROOT)
                       else p.name: common.sha256_of(p) for p in (db, zip_path, hafs_path, *surah_fonts)},
            "tables": counts,
            "outputs": {name: common.sha256_of(out / name)
                        for name in ("content.sqlite", "lane.sqlite") if (out / name).exists()},
        }
        (out / "bundle.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
        if assets.exists():
            shutil.rmtree(assets)
        shutil.move(str(out), str(assets))

    size = (assets / "content.sqlite").stat().st_size
    lane_size = (assets / "lane.sqlite").stat().st_size if lane else 0
    font_size = sum(p.stat().st_size for p in (assets / "fonts" / "v1").iterdir())
    for t, n in counts.items():
        print(f"  {t:20} {n:9,d} rows")
    print(f"  content.sqlite {size / 1e6:6.1f} MB; lane.sqlite {lane_size / 1e6:6.1f} MB; "
          f"V1 page fonts {PAGES} files, {font_size / 1e6:6.1f} MB")
    print(f"Written: {assets}")
    return 0


def main() -> int:
    common.utf8_console()
    return run(common.RAW_DIR, common.CONTENT_DB, APP_ASSETS, lane="--no-lane" not in sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
