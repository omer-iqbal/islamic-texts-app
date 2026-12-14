"""03 - QAC morphology import (plan section 5, script 03).

Reads the Quranic Arabic Corpus morphology file and stores, for each of OUR
words (keys from 01), QAC's segments with their part of speech, lemma, root
and features. No analysis of our own: every value comes from the QAC file.
Our code only
    1. parses the file (location, form, tag, features split on '|');
    2. places each QAC word on our word key: same number, except where
       data/overrides/qac_word_map.csv (checked by 02) says otherwise;
    3. converts Buckwalter to Arabic with QAC's documented table;
    4. names codes with QAC's documented tag and feature lists.
Tables 3 and 4 come from data/reference/qac_documented.json, which
qac_docs.py parses from QAC's own documentation pages. Any code in the file
that cannot be traced to that documentation stops the run.

The original QAC strings (location, form, lemma, root, features) are kept
verbatim next to the Arabic, so every value can be traced back to the file.

Reads
    output/content/content.sqlite                 word (built by 01)
    quranic-corpus-morphology-0.4.txt             QAC (raw)
    data/overrides/qac_word_map.csv               word map (reviewed)
    data/reference/qac_documented.json            QAC documentation tables

Writes (into content.sqlite, replacing earlier runs)
    morph(word_id, segment_no, qac_location, segment_type, pos, form_bw, form_ar,
          lemma_bw, root_bw, special_bw, features, feature_codes)
    lemma(lemma_bw, lemma_ar, lemma_bare)   part of speech is per segment, in morph
    root(root_bw, root_ar)
    word_root(word_id, root, source, is_primary, note)
    qac_label(kind, code, label, arabic, documented)
    provenance rows for these tables

Reports
    output/reports/03_qac_morphology.md   counts and codes only

Usage (from the project root, after 01 and 02)
    python code/pipeline/03_qac_morphology.py
    python code/pipeline/03_qac_morphology.py --samples
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arabic  # noqa: E402
import common  # noqa: E402

SCRIPT = "03_qac_morphology.py"
VERSION = "2.0"

t02 = common.load_script("02_word_numbering_check.py")
QAC_FILE = t02.QAC_FILE
ROW = re.compile(r"^\((\d+):(\d+):(\d+):(\d+)\)\t([^\t]*)\t([^\t]*)\t([^\t\r\n]*)$")
SEGMENT_TYPES = {"PREFIX", "STEM", "SUFFIX"}
# QAC marks two different lemmas that are spelled the same with a trailing
# "2" (e.g. the prophet's name and the adjective). Not described in QAC's
# documentation; kept in lemma_bw, dropped only for the Arabic form.
LEMMA_INDEX = re.compile(r"2$")
PGN = re.compile(r"^([123])?([MF])?([SDP])?$")

Key = tuple[int, int]


@dataclass
class Segment:
    location: str      # QAC's own (s:a:w:seg)
    form_bw: str
    tag: str
    features: str      # verbatim
    seg_type: str = ""
    pos: str = ""
    lemma: str = ""
    root: str = ""
    special: str = ""
    codes: list[str] = field(default_factory=list)


class Undocumented(Exception):
    pass


# --------------------------------------------------------------------------
# Documentation
# --------------------------------------------------------------------------

class Docs:
    """QAC's documented tags and features, and how the file writes them."""

    def __init__(self, path: Path):
        d = json.loads(path.read_text(encoding="utf-8"))
        self.url = {k: v["url"] for k, v in d["sources"].items()}
        self.bw = {b["ascii"] for b in d["buckwalter"]}
        self.pos = {t["tag"]: (t["description"], t["arabic"], self.url["tagset"]) for t in d["pos_tags"]}
        self.features: dict[str, tuple[str, str, str]] = {}
        pgn = {}
        for f in d["features"]:
            if "values" in f:
                pgn[f["feature"]] = dict(zip([v.strip() for v in f["values"].split(",")],
                                             [v.strip() for v in f["description"].split(",")]))
                continue
            name = f.get("name", "")
            ar = name if any("\u0600" <= c <= "\u06FF" for c in name) else ""
            label = f["description"] if ar or not name else f"{name}: {f['description']}"
            self.features[f["feature"]] = (label, ar, self.url["features"])
            # A segment tag named only in the feature tables ("DET - determiner prefix").
            m = re.match(r"^([A-Z]+) \u2013 (.*)$", f["description"])
            if m and m.group(1) not in self.pos:
                self.pos[m.group(1)] = (m.group(2), "", self.url["features"])
        for f in d["prose_features"]:
            self.features[f["feature"]] = (f["description"], "", self.url["features"])
        self.person, self.gender, self.number = pgn["person"], pgn["gender"], pgn["number"]
        self.used: dict[tuple[str, str], tuple[str, str, str]] = {}

    def use(self, kind: str, code: str, entry: tuple[str, str, str]) -> str:
        self.used[(kind, code)] = entry
        return code

    def pgn(self, code: str) -> str:
        m = PGN.match(code)
        if not code or not m:
            raise Undocumented(code)
        p, g, n = m.groups()
        words = [self.person[p] if p else "", self.gender[g] if g else "", self.number[n] if n else ""]
        return self.use("feature", code, (" ".join(w for w in words if w),
                                          "", self.url["features"] + " (person, gender, number)"))

    def tag(self, code: str) -> str:
        if code not in self.pos:
            raise Undocumented(f"POS:{code}")
        return self.use("pos", code, self.pos[code])

    def feature(self, code: str) -> str:
        if code not in self.features:
            raise Undocumented(code)
        return self.use("feature", code, self.features[code])

    def buckwalter(self, value: str, what: str) -> str:
        bad = set(value) - self.bw
        if bad:
            raise Undocumented(f"{what} with characters {sorted(bad)}")
        return value


def read_features(seg: Segment, docs: Docs) -> None:
    """Fill the segment's fields from its feature string. File notations
    that differ from the documentation's spelling:
        MOOD:SUBJ -> SUBJ        (IV) -> IV        ACT|PCPL -> ACT PCPL
        PRON:3MS  -> PRON + 3MS  PREFIX|STEM|SUFFIX -> segment type"""
    tokens = seg.features.split("|")
    docs.tag(seg.tag)
    i = 0
    while i < len(tokens):
        t = tokens[i]
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if t in SEGMENT_TYPES:
            seg.seg_type = t
        elif t.startswith("POS:"):
            seg.pos = docs.tag(t[4:])
        elif t.startswith("LEM:"):
            seg.lemma = t[4:]
            docs.buckwalter(LEMMA_INDEX.sub("", seg.lemma), "LEM")
        elif t.startswith("ROOT:"):
            seg.root = docs.buckwalter(t[5:], "ROOT")
        elif t.startswith("SP:"):
            seg.special = docs.buckwalter(t[3:], "SP")
        elif t.startswith("MOOD:"):
            seg.codes.append(docs.feature(t[5:]))
        elif re.fullmatch(r"\([IVX]+\)", t):
            seg.codes.append(docs.feature(t[1:-1]))
        elif t in ("ACT", "PASS") and nxt == "PCPL":
            seg.codes.append(docs.feature(f"{t} PCPL"))
            i += 1
        elif t.startswith("PRON:"):
            seg.codes += [docs.tag("PRON"), docs.pgn(t[5:])]
        elif t in docs.features:
            seg.codes.append(docs.feature(t))
        else:
            seg.codes.append(docs.pgn(t))
        i += 1
    if not seg.seg_type:
        raise Undocumented(f"no PREFIX/STEM/SUFFIX in {seg.location}")
    if not seg.pos:  # prefixes and suffixes carry the tag only in the TAG column
        seg.pos = seg.tag
    elif seg.pos != seg.tag:
        raise Undocumented(f"TAG {seg.tag} and POS:{seg.pos} differ in {seg.location}")


# --------------------------------------------------------------------------
# Main work
# --------------------------------------------------------------------------

def load_qac(path: Path) -> dict[Key, dict[int, list[Segment]]]:
    qac: dict[Key, dict[int, list[Segment]]] = defaultdict(lambda: defaultdict(list))
    with path.open(encoding="utf-8") as f:
        for line in f:
            m = ROW.match(line)
            if m:
                s, a, w, seg = map(int, m.groups()[:4])
                qac[(s, a)][w].append(Segment(f"{s}:{a}:{w}:{seg}", m.group(5), m.group(6), m.group(7)))
    return {k: dict(v) for k, v in qac.items()}


def bare(text: str) -> str:
    """Arabic without marks, for matching against dictionaries later."""
    return "".join(c for c in unicodedata.normalize("NFD", text)
                   if unicodedata.category(c) != "Mn" and c != arabic.TATWEEL)


def to_arabic(bw: str) -> str:
    text, unknown = arabic.from_buckwalter(bw)
    assert not unknown, bw
    return unicodedata.normalize("NFC", text)


SCHEMA = """
DROP TABLE IF EXISTS morph;
DROP TABLE IF EXISTS lemma;
DROP TABLE IF EXISTS root;
DROP TABLE IF EXISTS word_root;
DROP TABLE IF EXISTS qac_label;
CREATE TABLE morph (
    word_id INTEGER NOT NULL REFERENCES word (word_id), segment_no INTEGER NOT NULL, qac_location TEXT NOT NULL,
    segment_type TEXT NOT NULL, pos TEXT NOT NULL, form_bw TEXT NOT NULL, form_ar TEXT NOT NULL,
    lemma_bw TEXT, root_bw TEXT, special_bw TEXT, features TEXT NOT NULL, feature_codes TEXT NOT NULL,
    PRIMARY KEY (word_id, segment_no));
CREATE TABLE lemma (lemma_bw TEXT PRIMARY KEY, lemma_ar TEXT NOT NULL, lemma_bare TEXT NOT NULL);
CREATE TABLE root (root_bw TEXT PRIMARY KEY, root_ar TEXT NOT NULL);
CREATE TABLE word_root (word_id INTEGER NOT NULL REFERENCES word (word_id), root TEXT NOT NULL,
    source TEXT NOT NULL, is_primary INTEGER NOT NULL, note TEXT, PRIMARY KEY (word_id, root, source));
CREATE TABLE qac_label (kind TEXT NOT NULL, code TEXT NOT NULL, label TEXT NOT NULL, arabic TEXT,
    documented TEXT NOT NULL, PRIMARY KEY (kind, code));
CREATE INDEX morph_lemma ON morph(lemma_bw);
CREATE INDEX morph_root ON morph(root_bw);
CREATE INDEX word_root_root ON word_root(root);
"""


def run(raw: Path, db: Path, reports: Path, partial: bool,
        word_map_file: Path = common.OVERRIDES_DIR / t02.WORD_MAP_FILE,
        docs_file: Path = arabic.QAC_DOCUMENTED) -> int:
    for s in (db, raw / QAC_FILE, docs_file):
        if not s.exists():
            print(f"Missing input: {s}" + (" (run 01 first)" if s == db else ""))
            return 1
    errors: list[str] = []
    stats: Counter = Counter()
    docs = Docs(docs_file)

    words, ayahs = t02.load_content(db)
    keys = sorted(ayahs)
    qac = load_qac(raw / QAC_FILE)
    res = t02.Result()
    wmap = t02.load_word_map(word_map_file, res)
    errors += res.errors

    morph_rows, lemmas, roots, word_roots = [], {}, {}, []
    undocumented: Counter = Counter()
    for key in keys:
        if key not in qac:
            errors.append(f"QAC has no ayah {key[0]}:{key[1]}")
            continue
        ours = [w for w in words[key] if w.kind == "word"]
        # Segments grouped by OUR word position (02's function, same map).
        flat = {}
        for w, segs in qac[key].items():
            for i, seg in enumerate(segs, start=1):
                flat[(w, i)] = seg
        tagged = {w: [f"{w}\t{i}" for i in range(1, len(segs) + 1)] for w, segs in qac[key].items()}
        try:
            grouped = t02.qac_words_by_our_position(tagged, wmap.get(key, {}))
        except ValueError as e:
            errors.append(f"{key[0]}:{key[1]}: word map: {e}")
            continue
        if len(grouped) != len(ours):
            errors.append(f"{key[0]}:{key[1]}: QAC has {len(grouped)} words after mapping, ours {len(ours)} (see 02)")
            continue
        for pos, (word, refs) in enumerate(zip(ours, grouped), start=1):
            word_id = word.qul_id
            word_root_seen = []
            for seg_no, ref in enumerate(refs, start=1):
                w, i = map(int, ref.split("\t"))
                seg = flat[(w, i)]
                try:
                    read_features(seg, docs)
                except Undocumented as e:
                    undocumented[str(e)] += 1
                    continue
                morph_rows.append((word_id, seg_no, seg.location, seg.seg_type, seg.pos, seg.form_bw,
                                   to_arabic(seg.form_bw), seg.lemma or None, seg.root or None,
                                   seg.special or None, seg.features, " ".join(seg.codes)))
                if seg.lemma:
                    ar = to_arabic(LEMMA_INDEX.sub("", seg.lemma))
                    lemmas.setdefault(seg.lemma, (ar, bare(ar)))
                if seg.root:
                    roots.setdefault(seg.root, to_arabic(seg.root))
                    if seg.root not in word_root_seen:
                        word_root_seen.append(seg.root)
            for n, r in enumerate(word_root_seen):
                note = "word has two stems with different roots" if len(word_root_seen) > 1 else None
                word_roots.append((word_id, r, "QAC", 1 if n == 0 else 0, note))
                if note and n == 0:
                    stats["words with two roots (second stored with is_primary = 0)"] += 1
            stats["words"] += 1
            stats["words with a root"] += 1 if word_root_seen else 0
    if undocumented:
        errors.append(f"codes not found in QAC's documentation: {dict(undocumented.most_common(10))}")
    lemma_pos = Counter()
    for row in morph_rows:
        if row[7]:
            lemma_pos[(row[7], row[4])] += 1
    multi = Counter(l for l, _ in lemma_pos)
    stats["lemmas used with more than one part of speech"] = sum(1 for n in multi.values() if n > 1)
    stats["segments"] = len(morph_rows)
    stats["lemmas"] = len(lemmas)
    stats["lemmas with QAC's '2' index"] = sum(1 for l in lemmas if LEMMA_INDEX.search(l))
    stats["roots"] = len(roots)
    stats["mapped ayahs (qac_word_map.csv)"] = sum(1 for k in wmap if k in ayahs)
    expected_words = sum(1 for k in keys for w in words[k] if w.kind == "word")
    if not errors and stats["words"] != expected_words:
        errors.append(f"stored {stats['words']} words, expected {expected_words}")

    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    if errors:
        for e in errors:
            print(f"  FAIL {e}")
        print("Nothing written.")
        return 1

    con = common.connect(db)
    try:
        with con:
            con.executescript(SCHEMA)
            con.executemany("INSERT INTO morph VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", morph_rows)
            con.executemany("INSERT INTO lemma VALUES (?,?,?)", [(k, *v) for k, v in lemmas.items()])
            con.executemany("INSERT INTO root VALUES (?,?)", list(roots.items()))
            con.executemany("INSERT INTO word_root VALUES (?,?,?,?,?)", word_roots)
            con.executemany("INSERT INTO qac_label VALUES (?,?,?,?,?)",
                            [(k, c, *v) for (k, c), v in sorted(docs.used.items())])
            sources = [raw / QAC_FILE, docs_file] + ([word_map_file] if word_map_file.exists() else [])
            common.record_provenance(con, ["morph", "lemma", "root", "word_root", "qac_label"], sources,
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
    finally:
        con.close()

    labels = Counter(k for k, _ in docs.used)
    stats["labels: part-of-speech tags used"] = labels["pos"]
    stats["labels: feature codes used"] = labels["feature"]
    write_report(reports, stats, sources, partial)
    for k, v in sorted(stats.items()):
        print(f"  {v:7d}  {k}")
    print(f"Report: {reports / '03_qac_morphology.md'}")
    return 0


def write_report(reports: Path, stats: Counter, sources: list[Path], partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    root = common.PROJECT_ROOT
    lines = [
        "# 03 QAC morphology import", "",
        f"Script `{SCRIPT}` v{VERSION}. "
        + ("**Sample run** (data/samples)." if partial else "Full run on data/raw."), "",
        "Every value comes from the QAC file. Buckwalter and labels come from QAC's documentation "
        "(`data/reference/qac_documented.json`); no code outside it was found.", "",
        "## Sources", "", "| File | SHA-256 |", "| --- | --- |",
        *[f"| `{s.relative_to(root).as_posix()}` | `{common.sha256_of(s)}` |" for s in sources], "",
        "## Counts", "", "| Item | Count |", "| --- | ---: |",
        *[f"| {k} | {v:,} |" for k, v in sorted(stats.items())],
    ]
    (reports / "03_qac_morphology.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(common.SAMPLES_DIR, out / "content.sqlite", out / "reports", partial=True)
    return run(common.RAW_DIR, common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
