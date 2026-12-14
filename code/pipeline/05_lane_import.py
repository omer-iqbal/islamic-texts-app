"""05 - Lane's Lexicon import (plan section 5, script 05; linking is 07).

Reads Perseus's TEI XML of Lane, An Arabic-English Lexicon, and stores each
root as a dictionary entry and each headword sub-entry (<entryFree>) as a
segment, with its text as safe HTML. Nothing is interpreted beyond:
    - Arabic in Perseus's Buckwalter is converted with the mapping that
      lane_docs.py extracted from the Lane's Lexicon project's parser
      (data/reference/lane_transliteration.json), applied in the parser's
      order: root-letter digits, substitutions, then characters;
    - root keys that list several roots ("$Sw and $SY", "Quasi ...") are
      split at those English words only;
    - the lone "*" Perseus puts after each main headword is kept as a hidden
      marker (the parser's table would turn it into the letter dhal).
The original Buckwalter of every Arabic span stays in a data-bw attribute,
so any conversion can be checked against the source.

Reads
    data/raw/Perseus/Lane/*.xml (not Perseus_text_2002.02.0050.xml, a copy of
    18 roots that are also in _Y0.xml/_Y1.xml)
    data/reference/lane_transliteration.json

Writes (into content.sqlite, replacing earlier Lane rows)
    dictionary(id, title, language, author, edition, license, source_url, attribution)
    dict_entry(id, dictionary_id, root_key, root_ar, source_ref, page)
    dict_entry_root(entry_id, root_bw, root_ar, is_quasi)     one row per root the key lists
    dict_segment(id, entry_id, seq, headword_bw, headword_ar, itype, source_ref, page, body_html)

Reports
    output/reports/05_lane_import.md     counts and codes only
    output/reports/05_lane_review.csv    words to check against Lane's printed
                                         pages (A_, A= and A^ samples) and every
                                         span that did not convert cleanly

Usage (from the project root, after 01)
    python code/pipeline/05_lane_import.py
    python code/pipeline/05_lane_import.py --samples
"""

from __future__ import annotations

import csv
import html
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

SCRIPT = "05_lane_import.py"
VERSION = "1.1"

LANE_DIR = Path("Perseus/Lane")
SKIP_FILES = {"Perseus_text_2002.02.0050.xml"}
MAPPING = common.PROJECT_ROOT / "data" / "reference" / "lane_transliteration.json"
DICT_ID = "lane"
BAR = chr(0x2015)
STAR = "*"
REVIEW_MARKS = ("A_", "A=", "A^")
REVIEW_PER_MARK = 25

ROOT_SPLIT = re.compile(r"\s*(?:\band\b|\bor\b|,|;|:|\baccord\. to some\b)\s*")


# --------------------------------------------------------------------------
# Transliteration
# --------------------------------------------------------------------------

class Lane:
    def __init__(self, path: Path):
        d = json.loads(path.read_text(encoding="utf-8"))
        self.subs = [(s["from"], s["to"]) for s in d["substitutions"]]
        self.chars = {k: chr(int(v[2:], 16)) for k, v in d["characters"].items()}
        sense = next(r for r in d["rules"] if r["rule"] == "sense_markers")
        self.sense = re.compile(sense["pattern"])

    def convert(self, bw: str, root: str = "") -> tuple[str, set[str]]:
        """Arabic for a Perseus Buckwalter string, plus characters left
        unconverted (kept in the output, as the parser does)."""
        t = bw.strip()
        if re.search(r"[123]", t) and root:
            letters = [c for c in root if c in self.chars]
            out = []
            for c in t:
                if c in "123":
                    i = int(c)
                    if i <= len(letters):
                        out.append(letters[i - 1])
                    elif i == 3 and len(letters) == 2:
                        out.append(letters[1])
                    else:
                        out.append(c)
                else:
                    out.append(c)
            t = "".join(out)
        for a, b in self.subs:
            t = t.replace(a, b)
        res, bad = [], set()
        for c in t:
            if c in self.chars:
                res.append(self.chars[c])
            else:
                res.append(c)
                if not c.isspace():
                    bad.add(c)
        return unicodedata.normalize("NFC", "".join(res)), bad

    def root_variants(self, key: str) -> tuple[list[tuple[str, bool]], bool]:
        """Roots listed by a root key, each with an is_quasi flag; False if
        any part could not be read as a root."""
        out, ok = [], True
        quasi = False
        for part in ROOT_SPLIT.split(key.replace("(", " ").replace(")", " ")):
            part = part.strip()
            if not part:
                continue
            if part.startswith("Quasi "):
                quasi, part = True, part[6:].strip()
            elif part == "Quasi":
                quasi = True
                continue
            if " " in part or any(c not in self.chars for c in part.replace("^", "")):
                ok = False
                continue
            out.append((part, quasi))
        return out, ok and bool(out)


# --------------------------------------------------------------------------
# TEI -> safe HTML
# --------------------------------------------------------------------------

@dataclass
class Stats:
    counts: Counter = field(default_factory=Counter)
    unconverted: Counter = field(default_factory=Counter)
    tags: Counter = field(default_factory=Counter)
    review: list[list[str]] = field(default_factory=list)
    marks_seen: Counter = field(default_factory=Counter)


class Renderer:
    """Turns one <entryFree> into HTML. Only these elements are produced:
    span, i, q, table, tr, td; attributes class, lang, data-*. All text is
    escaped, so the output is safe to show as HTML."""

    def __init__(self, lane: Lane, stats: Stats, root: str, page: list, where: str):
        self.lane, self.stats, self.root, self.page, self.where = lane, stats, root, page, where

    def text(self, s: str | None) -> str:
        if not s:
            return ""
        s = html.escape(s.replace(BAR, ""), quote=False)
        return self.lane.sense.sub(
            lambda m: f'<span class="sense" data-type="{m.group(1)}" data-n="{m.group(2)}">{m.group(0)}</span>', s)

    def arabic(self, el: ET.Element, cls: str) -> str:
        bw = (el.text or "").strip()
        if bw == STAR:
            self.stats.counts["star markers kept hidden"] += 1
            return '<span class="star" data-bw="*" hidden></span>'
        if bw.isdigit():
            self.stats.counts["numeric orth kept as text"] += 1
            return f'<span class="num">{html.escape(bw)}</span>'
        ar, bad = self.lane.convert(bw, self.root)
        self.stats.counts["Arabic spans"] += 1
        for mark in REVIEW_MARKS:
            if mark in bw:
                self.stats.marks_seen[mark] += 1
                if self.stats.marks_seen[mark] <= REVIEW_PER_MARK:
                    self.stats.review.append([f"mark {mark}", self.root, self.page[0] or "", self.where, bw, ar, ""])
        if bad:
            for c in bad:
                self.stats.unconverted[c] += 1
            self.stats.counts["Arabic spans with unconverted characters"] += 1
            self.stats.review.append(["unconverted", self.root, self.page[0] or "", self.where, bw, ar,
                                      " ".join(f"U+{ord(c):04X}" for c in sorted(bad))])
            cls += " unconverted"
        return (f'<span class="{cls}" lang="ar" dir="rtl" data-bw="{html.escape(bw)}">'
                f"{html.escape(ar, quote=False)}</span>")

    def element(self, el: ET.Element) -> str:
        tag = el.tag
        self.stats.tags[tag] += 1
        inner = lambda: self.text(el.text) + "".join(self.element(c) + self.text(c.tail) for c in el)  # noqa: E731
        if tag in ("foreign", "orth") and el.get("lang") == "ar":
            if len(el):
                self.stats.counts["Arabic spans with child elements (rendered as text)"] += 1
            cls = "ar arrow" if el.get("type") == "arrow" else "ar"
            if tag == "orth":
                cls += " orth"
            return self.arabic(el, cls)
        if tag == "pb":
            self.page[0] = el.get("n")
            return f'<span class="pb" data-page="{html.escape(el.get("n") or "")}"></span>'
        if tag == "hi":
            return f"<i>{inner()}</i>" if el.get("rend") == "ital" else f'<span class="hi">{inner()}</span>'
        if tag == "quote":
            return f"<q>{inner()}</q>"
        if tag == "Table":
            return f"<table>{inner()}</table>"
        if tag == "row":
            return f"<tr>{inner()}</tr>"
        if tag == "cell":
            return f"<td>{inner()}</td>"
        lang = el.get("lang")
        lang_attr = f' lang="{html.escape(lang)}"' if lang and lang != "ar" else ""
        return f'<span class="tei-{html.escape(tag)}"{lang_attr}>{inner()}</span>'


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------

def headword(entry: ET.Element) -> tuple[str, str]:
    form = entry.find("form")
    itype = ""
    if form is not None:
        it = form.find("itype")
        itype = (it.text or "").strip() if it is not None else ""
        for o in form.iter("orth"):
            t = (o.text or "").strip()
            if o.get("lang") == "ar" and t and t != STAR and not t.isdigit():
                return t, itype
    return (entry.get("key") or "").strip(), itype


def parse_file(path: Path, lane: Lane, stats: Stats):
    tree = ET.parse(path)
    # <pb n="N"/> marks where page N starts, so text before a file's first
    # page break is on page N - 1.
    first_pb = next((pb.get("n") for pb in tree.iter("pb")), None)
    page = [str(int(first_pb) - 1) if first_pb and first_pb.isdigit() else None]
    for div2 in tree.iter("div2"):
        if div2.get("type") != "root":
            continue
        key = (div2.get("n") or "").strip()
        entry_page = page[0]
        segments = []
        for seq, ent in enumerate(div2.iter("entryFree"), start=1):
            hw_bw, itype = headword(ent)
            ref = ent.get("id") or f"{path.name}#{key}:{seq}"
            seg_page = page[0]
            r = Renderer(lane, stats, key, page, ref)
            body = r.text(ent.text) + "".join(r.element(c) + r.text(c.tail) for c in ent)
            hw_ar = lane.convert(hw_bw, key)[0] if hw_bw else ""
            segments.append((seq, hw_bw, hw_ar, itype, ref, seg_page, body.strip()))
        variants, ok = lane.root_variants(key)
        if not ok:
            stats.counts["root keys only partly read as roots"] += 1
            stats.review.append(["root key", key, entry_page or "", path.name, key, "", "parts that are not roots were left out"])
        yield key, entry_page, f"{path.name}#{key}", variants, segments


def availability(path: Path) -> str:
    """Perseus's credit line, from the TEI header."""
    tree = ET.parse(path)
    q = tree.find(".//availability//quote")
    return " ".join((q.text or "").split()) if q is not None else ""


SCHEMA = """
CREATE TABLE IF NOT EXISTS dictionary (id TEXT PRIMARY KEY, title TEXT NOT NULL, language TEXT NOT NULL,
    author TEXT, edition TEXT, license TEXT, source_url TEXT, attribution TEXT);
CREATE TABLE IF NOT EXISTS dict_entry (id INTEGER PRIMARY KEY, dictionary_id TEXT NOT NULL, root_key TEXT NOT NULL,
    root_ar TEXT, source_ref TEXT NOT NULL, page TEXT);
CREATE TABLE IF NOT EXISTS dict_entry_root (entry_id INTEGER NOT NULL, root_bw TEXT NOT NULL, root_ar TEXT NOT NULL,
    is_quasi INTEGER NOT NULL, PRIMARY KEY (entry_id, root_bw));
CREATE TABLE IF NOT EXISTS dict_segment (id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL, seq INTEGER NOT NULL,
    headword_bw TEXT, headword_ar TEXT, itype TEXT, source_ref TEXT NOT NULL, page TEXT, body_html TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS dict_entry_root_ar ON dict_entry_root(root_ar);
CREATE INDEX IF NOT EXISTS dict_segment_entry ON dict_segment(entry_id, seq);
CREATE INDEX IF NOT EXISTS dict_entry_root_bw ON dict_entry_root(root_bw);  -- the app: a QAC root's entries
"""


def run(raw: Path, db: Path, reports: Path, partial: bool, mapping: Path = MAPPING) -> int:
    lane_dir = raw / LANE_DIR
    files = sorted(p for p in lane_dir.glob("*.xml") if p.name not in SKIP_FILES)
    if not db.exists() or not files or not mapping.exists():
        print(f"Missing input: {db if not db.exists() else lane_dir if not files else mapping}")
        return 1
    lane = Lane(mapping)
    stats = Stats()
    entries = []
    for f in files:
        entries.extend(parse_file(f, lane, stats))
    stats.counts["files"] = len(files)
    stats.counts["roots (entries)"] = len(entries)
    stats.counts["segments"] = sum(len(e[4]) for e in entries)
    stats.counts["segments without a page number"] = sum(1 for e in entries for s in e[4] if s[5] is None)
    stats.counts["quasi-root entries"] = sum(1 for e in entries if any(q for _, q in e[3]))
    stats.counts["entries listing more than one root"] = sum(1 for e in entries if len(e[3]) > 1)
    for mark, n in stats.marks_seen.items():
        stats.counts[f"Arabic spans containing {mark}"] = n

    errors = []
    if not partial and len(entries) < 5000:
        errors.append(f"only {len(entries)} roots found, expected about 5,300")
    keys = Counter(e[0] for e in entries)
    dup = [k for k, n in keys.items() if n > 1]
    stats.counts["root keys used by more than one entry"] = len(dup)

    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    if errors:
        for e in errors:
            print(f"  FAIL {e}")
        return 1

    con = common.connect(db)
    try:
        with con:
            con.executescript(SCHEMA)
            old = [r[0] for r in con.execute("SELECT id FROM dict_entry WHERE dictionary_id = ?", (DICT_ID,))]
            con.executemany("DELETE FROM dict_segment WHERE entry_id = ?", [(i,) for i in old])
            con.executemany("DELETE FROM dict_entry_root WHERE entry_id = ?", [(i,) for i in old])
            con.execute("DELETE FROM dict_entry WHERE dictionary_id = ?", (DICT_ID,))
            con.execute("DELETE FROM dictionary WHERE id = ?", (DICT_ID,))
            con.execute("INSERT INTO dictionary VALUES (?,?,?,?,?,?,?,?)", (
                DICT_ID, "An Arabic-English Lexicon", "en", "Edward William Lane",
                "Williams and Norgate, London, 1863-1893; TEI XML by the Perseus Digital Library",
                "CC BY-SA 4.0", "https://github.com/PerseusDL/lexica", availability(files[0])))
            for key, page, ref, variants, segments in entries:
                root_ar = " / ".join(lane.convert(v, v)[0] for v, _ in variants) or None
                cur = con.execute("INSERT INTO dict_entry (dictionary_id, root_key, root_ar, source_ref, page) "
                                  "VALUES (?,?,?,?,?)", (DICT_ID, key, root_ar, ref, page))
                eid = cur.lastrowid
                con.executemany("INSERT OR IGNORE INTO dict_entry_root VALUES (?,?,?,?)",
                                [(eid, v, lane.convert(v, v)[0], int(q)) for v, q in variants])
                con.executemany("INSERT INTO dict_segment (entry_id, seq, headword_bw, headword_ar, itype, "
                                "source_ref, page, body_html) VALUES (?,?,?,?,?,?,?,?)",
                                [(eid, *s) for s in segments])
            common.record_provenance(con, ["dictionary", "dict_entry", "dict_entry_root", "dict_segment"],
                                     files + [mapping], common.PROJECT_ROOT, SCRIPT, VERSION)
            stats.counts["entry roots matching a QAC root"] = matching_qac_roots(con)
    finally:
        con.close()

    write_reports(reports, stats, files, mapping, partial)
    for k, v in sorted(stats.counts.items()):
        print(f"  {v:7d}  {k}")
    if stats.unconverted:
        print("  unconverted characters: " + " ".join(f"U+{ord(c):04X} x{n}" for c, n in stats.unconverted.most_common()))
    print(f"Reports: {reports / '05_lane_import.md'}, {reports / '05_lane_review.csv'}")
    return 0


def matching_qac_roots(con) -> int:
    has_root = con.execute("SELECT count(*) FROM sqlite_master WHERE name = 'root'").fetchone()[0]
    if not has_root:
        return 0
    return con.execute("SELECT count(DISTINCT r.root_ar) FROM dict_entry_root r "
                       "JOIN root q ON q.root_ar = r.root_ar").fetchone()[0]


def write_reports(reports: Path, stats: Stats, files: list[Path], mapping: Path, partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    with (reports / "05_lane_review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["reason", "root", "page", "where", "buckwalter", "arabic", "detail", "your_check"])
        for row in stats.review:
            w.writerow(row + [""])
    root = common.PROJECT_ROOT
    lines = [
        "# 05 Lane import", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run** (data/samples)." if partial else "Full run on data/raw."), "",
        "Arabic converted with `data/reference/lane_transliteration.json` (from the Lane's Lexicon parser, "
        "lane.pl). Words to check against Lane's printed pages are in `05_lane_review.csv`.", "",
        "## Sources", "", "| File | SHA-256 |", "| --- | --- |",
        *[f"| `{p.relative_to(root).as_posix()}` | `{common.sha256_of(p)}` |" for p in files + [mapping]], "",
        "## Counts", "", "| Item | Count |", "| --- | ---: |",
        *[f"| {k} | {v:,} |" for k, v in sorted(stats.counts.items())], "",
        "## Unconverted characters (left as they are)", "",
        *([f"- U+{ord(c):04X}: {n:,}" for c, n in stats.unconverted.most_common()] or ["- none"]), "",
        "## TEI elements seen", "",
        ", ".join(f"{t} {n:,}" for t, n in stats.tags.most_common()),
    ]
    (reports / "05_lane_import.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(common.SAMPLES_DIR, out / "content.sqlite", out / "reports", partial=True)
    return run(common.RAW_DIR, common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
