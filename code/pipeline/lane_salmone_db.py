"""Lane's and Salmone's dictionaries from data/text/ copied into the database, with their links.

data/text/dictionaries/lane/perseus/ and data/text/dictionaries/salmone/perseus/ (dict_text.py)
are the text, its entries and its links, written once by 05, 06, 07, 09 and h02 and tracked by
Git. This script only copies and checks them; it decides nothing (CLAUDE.md: the dictionaries are
rebuilt from data/text alone). Each passage's HTML is stored exactly as in its file.

Tables (in output/content/content.sqlite; app_bundle.py copies what the app reads to lane.sqlite)
    dictionary              one row per dictionary, from its edition.json
    dict_entry, dict_entry_root, dict_segment         Lane: entries.csv, entry-roots.csv,
                                                      passages.csv with the text files
    lane_root_link, lane_word_link, lane_passage_ref  Lane: roots.csv, words.csv, refs.csv (07);
                                                      words.csv names a Quran word by its location
    hadith_lane_root_link, hadith_lane_word_link      Lane: hadith-roots.csv, hadith-words-*.csv (h02)
    salmone_entry, salmone_segment, salmone_head      Salmone: entries.csv, passages.csv with the
                                                      text file, heads.csv (06)
    salmone_root_link, salmone_word_link              Salmone: roots.csv (06), words.csv (09)
A link file not written yet gives an empty table.

Checks (any failure: nothing is committed)
    every passage of passages.csv has its text, and every text record a row; ids are unique;
    every passage's entry, and every link's entry and passage, exist; every Quran word of a Lane
    word link exists; the database's text, read back, is the files'.

Usage (from the project root; after 05 and 06, and again after 07, h02 and 09 write their links)
    python code/pipeline/lane_salmone_db.py [--db PATH]

Writes
    the tables above; output/reports/lane_salmone_db.md (counts only)
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import dict_text as dt  # noqa: E402

SCRIPT = "lane_salmone_db.py"
VERSION = "1.0"
REPORT = "lane_salmone_db.md"

SCHEMA = """
CREATE TABLE IF NOT EXISTS dictionary (id TEXT PRIMARY KEY, title TEXT NOT NULL, language TEXT NOT NULL,
    author TEXT, edition TEXT, license TEXT, source_url TEXT, attribution TEXT);
DROP TABLE IF EXISTS dict_segment;
DROP TABLE IF EXISTS dict_entry_root;
DROP TABLE IF EXISTS dict_entry;
CREATE TABLE dict_entry (id INTEGER PRIMARY KEY, dictionary_id TEXT NOT NULL, root_key TEXT NOT NULL,
    root_ar TEXT, source_ref TEXT NOT NULL, page TEXT);
CREATE TABLE dict_entry_root (entry_id INTEGER NOT NULL, root_bw TEXT NOT NULL, root_ar TEXT NOT NULL,
    is_quasi INTEGER NOT NULL, PRIMARY KEY (entry_id, root_bw));
CREATE TABLE dict_segment (id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL, seq INTEGER NOT NULL,
    headword_bw TEXT, headword_ar TEXT, itype TEXT, source_ref TEXT NOT NULL, page TEXT, body_html TEXT NOT NULL);
CREATE INDEX dict_entry_root_ar ON dict_entry_root(root_ar);
CREATE INDEX dict_segment_entry ON dict_segment(entry_id, seq);
CREATE INDEX dict_entry_root_bw ON dict_entry_root(root_bw);  -- the app: a QAC root's entries
DROP TABLE IF EXISTS lane_root_link;
CREATE TABLE lane_root_link (
    root_bw    TEXT NOT NULL,      -- QAC root key
    entry_id   INTEGER NOT NULL,   -- dict_entry.id
    segment_id INTEGER,            -- dict_segment.id, bare_root_passage links only
    rule       TEXT NOT NULL CHECK (rule IN ('exact', 'lane_spelling', 'weak_variant', 'bare_root_passage')),
    lane_key   TEXT NOT NULL,      -- the Lane key (normalised) that matched
    PRIMARY KEY (root_bw, entry_id, segment_id));
CREATE INDEX lane_root_link_root ON lane_root_link(root_bw);
DROP TABLE IF EXISTS lane_word_link;
CREATE TABLE lane_word_link (
    word_id    INTEGER NOT NULL REFERENCES word (word_id),
    segment_no INTEGER NOT NULL,   -- morph.segment_no of the stem
    segment_id INTEGER NOT NULL,   -- dict_segment.id, the passage
    rule       TEXT NOT NULL CHECK (rule IN ('verb_form', 'verb_headword', 'headword', 'listed_in_text',
               'participle_verb_form', 'headword_letters', 'in_passage_text', 'override')),
    rank       INTEGER NOT NULL,   -- 1 = first of several passages
    sense      TEXT,               -- Lane's sense label (A2) to open the passage at; NULL: its start
    PRIMARY KEY (word_id, segment_no, segment_id));
DROP TABLE IF EXISTS lane_passage_ref;
CREATE TABLE lane_passage_ref (
    segment_id     INTEGER NOT NULL,   -- the passage that says "see ..."
    ref_segment_id INTEGER NOT NULL,   -- the passage it points to
    kind           TEXT NOT NULL CHECK (kind IN ('next', 'previous', 'form', 'word', 'form_art', 'word_art')),
    label          TEXT NOT NULL,      -- form number or Arabic word; '' for next/previous
    ord            INTEGER NOT NULL,   -- order of the reference in the passage
    PRIMARY KEY (segment_id, ref_segment_id));
DROP TABLE IF EXISTS hadith_lane_root_link;
CREATE TABLE hadith_lane_root_link (   -- roots the Quran does not have; lane_root_link's columns
    root_bw    TEXT NOT NULL, entry_id INTEGER NOT NULL, segment_id INTEGER,
    rule       TEXT NOT NULL, lane_key TEXT NOT NULL,
    PRIMARY KEY (root_bw, entry_id, segment_id));
DROP TABLE IF EXISTS hadith_lane_word_link;
CREATE TABLE hadith_lane_word_link (   -- lane_word_link's columns, token key split
    hadith_key TEXT NOT NULL,
    position   INTEGER NOT NULL,
    segment_no INTEGER NOT NULL,
    segment_id INTEGER NOT NULL,
    rule       TEXT NOT NULL CHECK (rule IN ('verb_form', 'verb_headword', 'headword', 'listed_in_text',
               'participle_verb_form', 'headword_letters', 'in_passage_text', 'override')),
    rank       INTEGER NOT NULL,
    PRIMARY KEY (hadith_key, position, segment_no, segment_id)) WITHOUT ROWID;
DROP TABLE IF EXISTS salmone_word_link;
DROP TABLE IF EXISTS salmone_root_link;
DROP TABLE IF EXISTS salmone_head;
DROP TABLE IF EXISTS salmone_segment;
DROP TABLE IF EXISTS salmone_entry;
CREATE TABLE salmone_entry (
    id       INTEGER PRIMARY KEY,      -- the article's position in the source
    root_key TEXT NOT NULL,            -- as the source writes it, misprints included
    root_ar  TEXT NOT NULL,            -- the reviewed root's letters; the source's key when it is no root
    source_ar TEXT,                    -- the source's misprinted root, when the review corrected it
    page     TEXT);                    -- of the 1889 edition
CREATE TABLE salmone_segment (
    id          INTEGER PRIMARY KEY,
    entry_id    INTEGER NOT NULL REFERENCES salmone_entry(id),
    seq         INTEGER NOT NULL,
    headword_bw TEXT NOT NULL,
    headword_ar TEXT NOT NULL,
    kind        TEXT NOT NULL CHECK (kind IN ('verb', 'noun', 'phrase', 'nag', 'np', 'nac')),
    form        INTEGER,               -- verb form, 1-15; NULL for nouns and phrases
    page        TEXT,
    body_html   TEXT NOT NULL,         -- the source's whole text; see 06 for the marks in it
    UNIQUE (entry_id, seq));
CREATE TABLE salmone_head (
    segment_id INTEGER NOT NULL REFERENCES salmone_segment(id),
    ord        INTEGER NOT NULL,
    role       TEXT NOT NULL CHECK (role IN ('head', 'alt', 'pl', 'nac')),
    form       INTEGER,                -- verb form, of head and alt
    bw         TEXT NOT NULL,
    ar         TEXT NOT NULL,
    PRIMARY KEY (segment_id, ord));
CREATE TABLE salmone_root_link (
    root_bw    TEXT NOT NULL,          -- QAC root key, of any text
    entry_id   INTEGER NOT NULL REFERENCES salmone_entry(id),
    segment_id INTEGER REFERENCES salmone_segment(id),   -- only this passage; NULL: the whole entry
    rule       TEXT NOT NULL,          -- exact, reviewed, weak_variant, headword_passage, split_article
    UNIQUE (root_bw, entry_id, segment_id));
CREATE TABLE salmone_word_link (
    root_bw    TEXT NOT NULL,          -- QAC root key
    lemma_ar   TEXT NOT NULL,          -- as in lemma and hadith_morph
    kind       TEXT NOT NULL,          -- V1.., A1.., P1.., N1.., M or W: see 09
    segment_id INTEGER NOT NULL REFERENCES salmone_segment(id),
    rule       TEXT NOT NULL CHECK (rule IN ('headword', 'verb_form', 'participle', 'plural',
               'verbal_noun', 'of_verb', 'letters', 'override', 'see', 'phrase')),
    rank       INTEGER NOT NULL,       -- 1 = first; phrases last
    PRIMARY KEY (root_bw, lemma_ar, kind, segment_id)) WITHOUT ROWID;
"""

# link files: name -> (table, columns in the table's order); a file not there gives an empty table
LANE_LINKS = {
    "roots.csv": ("lane_root_link", ["root_bw", "entry_id", "segment_id", "rule", "lane_key"]),
    "words.csv": ("lane_word_link", ["word", "segment_no", "segment_id", "rule", "rank", "sense"]),
    "refs.csv": ("lane_passage_ref", ["segment_id", "ref_segment_id", "kind", "label", "ord"]),
    "hadith-roots.csv": ("hadith_lane_root_link", ["root_bw", "entry_id", "segment_id", "rule", "lane_key"]),
    "hadith-words-*.csv": ("hadith_lane_word_link", ["hadith_key", "position", "segment_no", "segment_id", "rule",
                                                   "rank"]),
}
SALMONE_LINKS = {
    "roots.csv": ("salmone_root_link", ["root_bw", "entry_id", "segment_id", "rule"]),
    "words.csv": ("salmone_word_link", ["root_bw", "lemma_ar", "kind", "segment_id", "rule", "rank"]),
}
INT_COLUMNS = {"entry_id", "segment_id", "ref_segment_id", "segment_no", "rank", "ord", "position", "seq",
               "is_quasi", "form", "id"}
DICT_FIELDS = ["id", "title", "language", "author", "edition", "license", "source_url", "attribution"]


NULL_TEXT = {"sense"}   # text columns where an empty cell is NULL; elsewhere it is '' (refs' label)


def value(col: str, v: str):
    if col in INT_COLUMNS:
        return None if v == "" else int(v)
    return None if v == "" and col in NULL_TEXT else v


def texts_of(folder: Path, errors: list[str]) -> dict[int, str]:
    out: dict[int, str] = {}
    for f in sorted(folder.glob("text-*.md")):
        try:
            records = dt.read_records(f.read_text(encoding="utf-8"))
        except ValueError as e:
            errors.append(f"{folder.name}/{f.name}: {e}")
            continue
        for key, text in records:
            if not key.isdigit() or int(key) in out:
                errors.append(f"{f.name}: record {key} is no passage id, or repeated")
            out[int(key)] = text
    return out


def passages(folder: Path, name: str, errors: list[str]) -> tuple[list[dict], dict[int, str]]:
    rows = dt.read_csv(folder / name)
    texts = texts_of(folder, errors)
    ids = [int(r["segment_id"] if "segment_id" in r else r["id"]) for r in rows]
    if len(set(ids)) != len(ids):
        errors.append(f"{folder.name}/{name}: a passage id is repeated")
    missing, extra = set(ids) - set(texts), set(texts) - set(ids)
    if missing or extra:
        errors.append(f"{folder.name}: {len(missing)} passages without text, {len(extra)} texts without a passage")
    return rows, texts


def links(folder: Path, spec: dict, errors: list[str]) -> dict[str, list[tuple]]:
    out = {}
    for name, (table, cols) in spec.items():
        out[table] = []
        for path in sorted(folder.glob(name)):    # a name with * : one file per collection
            rows = dt.read_csv(path)
            if rows and list(rows[0].keys()) != cols:
                errors.append(f"{folder.name}/{path.name}: columns {list(rows[0].keys())}, expected {cols}")
                continue
            out[table] += [tuple(value(c, r[c]) for c in cols) for r in rows]
    return out


def run(db: Path, lane_dir: Path = dt.LANE_DIR, salmone_dir: Path = dt.SALMONE_DIR,
        reports: Path = common.REPORTS_DIR) -> int:
    print(f"{SCRIPT} v{VERSION}")
    errors: list[str] = []
    counts: Counter = Counter()
    for d in (lane_dir, salmone_dir):
        if not (d / "edition.json").exists():
            print(f"  FAIL {d.as_posix()} has no edition.json (run 05 and 06 first)")
            return 1
    lane_ed = json.loads((lane_dir / "edition.json").read_text(encoding="utf-8"))
    sal_ed = json.loads((salmone_dir / "edition.json").read_text(encoding="utf-8"))
    l_entries = dt.read_csv(lane_dir / "entries.csv")
    l_roots = dt.read_csv(lane_dir / "entry-roots.csv")
    l_pass, l_text = passages(lane_dir, "passages.csv", errors)
    s_entries = dt.read_csv(salmone_dir / "entries.csv")
    s_heads = dt.read_csv(salmone_dir / "heads.csv")
    s_pass, s_text = passages(salmone_dir, "passages.csv", errors)
    l_links = links(lane_dir, LANE_LINKS, errors)
    s_links = links(salmone_dir, SALMONE_LINKS, errors)

    l_eids = {int(r["entry_id"]) for r in l_entries}
    l_sids = {int(r["segment_id"]) for r in l_pass}
    s_eids = {int(r["id"]) for r in s_entries}
    s_sids = {int(r["id"]) for r in s_pass}
    if len(l_eids) != len(l_entries) or len(s_eids) != len(s_entries):
        errors.append("an entry id is repeated")
    bad = lambda rows, i, ok: sum(1 for r in rows if r[i] is not None and r[i] not in ok)  # noqa: E731
    checks = [("Lane passages' entries", sum(1 for r in l_pass if int(r["entry_id"]) not in l_eids)),
              ("Lane entry roots' entries", sum(1 for r in l_roots if int(r["entry_id"]) not in l_eids)),
              ("Salmone passages' entries", sum(1 for r in s_pass if int(r["entry_id"]) not in s_eids)),
              ("Salmone heads' passages", sum(1 for r in s_heads if int(r["segment_id"]) not in s_sids))]
    for t in ("lane_root_link", "hadith_lane_root_link"):
        checks += [(f"{t} entries", bad(l_links[t], 1, l_eids)), (f"{t} passages", bad(l_links[t], 2, l_sids))]
    checks += [("lane_word_link passages", bad(l_links["lane_word_link"], 2, l_sids)),
               ("hadith_lane_word_link passages", bad(l_links["hadith_lane_word_link"], 3, l_sids)),
               ("lane_passage_ref passages", bad(l_links["lane_passage_ref"], 0, l_sids)
                + bad(l_links["lane_passage_ref"], 1, l_sids)),
               ("salmone_root_link entries", bad(s_links["salmone_root_link"], 1, s_eids)),
               ("salmone_root_link passages", bad(s_links["salmone_root_link"], 2, s_sids)),
               ("salmone_word_link passages", bad(s_links["salmone_word_link"], 3, s_sids))]
    for what, n in checks:
        if n:
            errors.append(f"{n} {what} that do not exist")
    if errors:
        for e in errors[:20]:
            print(f"  FAIL {e}")
        return 1

    con = common.connect(db)
    con.execute("PRAGMA busy_timeout = 600000")   # other sessions may be reading
    con.isolation_level = None   # one transaction, begun by hand: executescript would commit the drops at once
    try:
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        word_ids = dict(con.execute("SELECT surah_no || ':' || ayah_no || ':' || word_position, word_id FROM word")) \
            if "word" in have else {}
        words = l_links["lane_word_link"]
        if unknown := [w for w in words if w[0] not in word_ids]:
            raise RuntimeError(f"{len(unknown)} Lane word links name no Quran word (first {unknown[0][0]})")
        l_links["lane_word_link"] = [(word_ids[w[0]], *w[1:]) for w in words]
        con.executescript("BEGIN;" + SCHEMA)
        for ed in (lane_ed, sal_ed):
            d = ed["dictionary"]
            con.execute("DELETE FROM dictionary WHERE id = ?", (d["id"],))
            con.execute("INSERT INTO dictionary VALUES (?,?,?,?,?,?,?,?)", [d.get(f) for f in DICT_FIELDS])
        lane_id = lane_ed["dictionary"]["id"]
        con.executemany("INSERT INTO dict_entry VALUES (?,?,?,?,?,?)",
                        [(int(r["entry_id"]), lane_id, r["root_key"], r["root_ar"] or None, r["source_ref"],
                          r["page"] or None) for r in l_entries])
        con.executemany("INSERT INTO dict_entry_root VALUES (?,?,?,?)",
                        [(int(r["entry_id"]), r["root_bw"], r["root_ar"], int(r["is_quasi"])) for r in l_roots])
        # an empty headword or itype is '', as 05 v1 stored it; an empty page is NULL
        con.executemany("INSERT INTO dict_segment VALUES (?,?,?,?,?,?,?,?,?)",
                        [(int(r["segment_id"]), int(r["entry_id"]), int(r["seq"]), r["headword_bw"],
                          r["headword_ar"], r["itype"], r["source_ref"], r["page"] or None,
                          l_text[int(r["segment_id"])]) for r in l_pass])
        con.executemany("INSERT INTO salmone_entry VALUES (?,?,?,?,?)",
                        [(int(r["id"]), r["root_key"], r["root_ar"], r["source_ar"] or None, r["page"] or None)
                         for r in s_entries])
        con.executemany("INSERT INTO salmone_segment VALUES (?,?,?,?,?,?,?,?,?)",
                        [(int(r["id"]), int(r["entry_id"]), int(r["seq"]), r["headword_bw"], r["headword_ar"],
                          r["kind"], value("form", r["form"]), r["page"] or None, s_text[int(r["id"])])
                         for r in s_pass])
        con.executemany("INSERT INTO salmone_head VALUES (?,?,?,?,?,?)",
                        [(int(r["segment_id"]), int(r["ord"]), r["role"], value("form", r["form"]), r["bw"], r["ar"])
                         for r in s_heads])
        for table, rows in list(l_links.items()) + list(s_links.items()):
            if rows:
                con.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)
            counts[f"{table} rows"] = len(rows)
        # read back
        back = dict(con.execute("SELECT id, body_html FROM dict_segment"))
        if back != l_text:
            raise RuntimeError("Lane: the database's text is not the files'")
        back = dict(con.execute("SELECT id, body_html FROM salmone_segment"))
        if back != s_text:
            raise RuntimeError("Salmone: the database's text is not the files'")
        files = sorted(p for d in (lane_dir, salmone_dir) for p in d.iterdir() if p.is_file())
        root = common.PROJECT_ROOT if all(f.resolve().is_relative_to(common.PROJECT_ROOT) for f in files) \
            else Path(lane_dir).parents[2]
        common.record_provenance(con, ["dictionary", "dict_entry", "dict_entry_root", "dict_segment"],
                                 [f for f in files if f.parent == lane_dir], root, SCRIPT, VERSION)
        common.record_provenance(con, [t for t, _ in LANE_LINKS.values()],
                                 sorted(p for n in LANE_LINKS for p in lane_dir.glob(n)), root, SCRIPT, VERSION)
        common.record_provenance(con, ["salmone_entry", "salmone_segment", "salmone_head", "salmone_root_link",
                                       "salmone_word_link"], [f for f in files if f.parent == salmone_dir], root,
                                 SCRIPT, VERSION)
        con.execute("COMMIT")
    except RuntimeError as e:
        if con.in_transaction:
            con.execute("ROLLBACK")
        print(f"  FAIL {e}: nothing written")
        return 1
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()
    counts.update({"Lane entries": len(l_entries), "Lane entry roots": len(l_roots), "Lane passages": len(l_pass),
                   "Salmone entries": len(s_entries), "Salmone passages": len(s_pass), "Salmone heads": len(s_heads)})
    write_report(reports / REPORT, counts)
    for k, v in sorted(counts.items()):
        print(f"  {v:9,d}  {k}")
    return 0


def write_report(path: Path, counts: Counter) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Lane and Salmone copied from data/text (counts only)", "",
             f"Script `{SCRIPT}` v{VERSION}. Every check passed; the database's text, read back, is the files'.", "",
             "| Item | Count |", "| --- | ---: |", *[f"| {k} | {v:,} |" for k, v in sorted(counts.items())]]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", type=Path, default=common.CONTENT_DB)
    a = ap.parse_args()
    return run(a.db)


if __name__ == "__main__":
    sys.exit(main())
