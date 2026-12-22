"""05 - Lane's Lexicon import into data/text (plan section 5, script 05; linking is 07).

Reads Perseus's TEI XML of Lane, An Arabic-English Lexicon, and writes the text to
data/text/dictionaries/lane/perseus/ (dict_text.py): each root article is an entry, each
headword sub-entry (<entryFree>) a passage with its text as safe HTML. lane_salmone_db.py copies
the folder into the database (CLAUDE.md: the dictionaries are rebuilt from data/text alone).

The text is never changed
    Every character of the source is stored. An Arabic span keeps the source's transliteration in
    data-bw. What the reader should not see is marked hidden, not left out:
      - the lone "*" Perseus puts after each main headword (the parser's table would make it the
        letter dhal): <span class="star" data-bw="*" hidden></span>;
      - the U+2015 bar Perseus puts before every b-type sense marker ("-b2-"), likely Lane's dash
        between meanings: <span class="bar" hidden>U+2015</span>; the app starts the sense on a new
        line with its label instead (the user's decision, 2026-12-23; until v2.0 it was deleted).
    Text in a root article outside its passages (definitions, Lane's notes; and the whole of 40
    articles that have no <entryFree>) is stored as passages of its own, in their place, with no
    headword (until v2.0 it was dropped). The article's <head> is its root key (entries.csv).
    A page break between passages turns the page of the passages after it (until v2.0 only page
    breaks inside a passage did: 48 passages in 8 entries had the page before).
    The run proves it: each passage's stored text is the source's, each article's text is its
    head and its passages', each file's is its letter heading and its articles' (whitespace aside);
    any difference stops the run and nothing is written.

Interpreted, nothing more:
    - Arabic in Perseus's Buckwalter is converted with the mapping that lane_docs.py extracted
      from the Lane's Lexicon project's parser (data/reference/lane_transliteration.json), applied
      in the parser's order: root-letter digits, substitutions, then characters;
    - root keys that list several roots ("$Sw and $SY", "Quasi ...") are split at those English
      words only.

Ids: a passage keeps the id the database gave it before v2.0 (its order among the <entryFree>
of all files); the passages of text outside <entryFree> come after them (48101 on). Overrides and
links name passages by these ids.

Reads
    data/raw/Perseus/Lane/*.xml (not Perseus_text_2002.02.0050.xml, a copy of
    18 roots that are also in _Y0.xml/_Y1.xml)
    data/reference/lane_transliteration.json

Writes (data/text/dictionaries/lane/perseus/; a different file already there stops the run
unless --replace, the user's yes: it may hold the user's corrections)
    edition.json     the dictionary's title, edition, licence and attribution; each source file
                     with its SHA-256, its letter heading and its text file; the mapping's SHA-256
    entries.csv      entry_id, root_key, root_ar, source_ref, page, source_file
    entry-roots.csv  entry_id, root_bw, root_ar, is_quasi (one row per root the key lists)
    passages.csv     segment_id, entry_id, seq, headword_bw, headword_ar, itype, source_ref, page,
                     text_file
    text-NN.md       the passages' HTML, one file per source file

Reports
    output/reports/05_lane_import.md     counts and codes only
    output/reports/05_lane_review.csv    words to check against Lane's printed
                                         pages (A_, A= and A^ samples) and every
                                         span that did not convert cleanly

Usage (from the project root; then lane_salmone_db.py)
    python code/pipeline/05_lane_import.py [--replace]
    python code/pipeline/05_lane_import.py --samples      (into tmp/sample-build/)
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
import dict_text as dt  # noqa: E402
from dict_text import LANE_DIR as LANE_TEXT_DIR, csv_bytes, json_bytes, source_text, stored_text, write_files, write_records  # noqa: E402,E501

SCRIPT = "05_lane_import.py"
VERSION = "2.0"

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
        s = html.escape(s, quote=False)
        s = self.lane.sense.sub(
            lambda m: f'<span class="sense" data-type="{m.group(1)}" data-n="{m.group(2)}">{m.group(0)}</span>', s)
        return s.replace(BAR, f'<span class="bar" hidden>{BAR}</span>')   # kept, hidden (the user, 2026-12-23)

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


@dataclass
class Passage:
    entry_free: bool        # an <entryFree>; else text of the article outside its passages
    headword_bw: str
    headword_ar: str
    itype: str
    source_ref: str
    page: str | None
    body: str
    source: str             # the source's text, whitespace removed (for the proof)


@dataclass
class Article:
    key: str
    page: str | None
    ref: str
    head: str               # the <head>, whitespace removed ("" if none)
    source: str             # the whole article's text, whitespace removed
    variants: list
    passages: list[Passage]


@dataclass
class SourceFile:
    path: Path
    heading: str            # the letter heading (<div1><head>)
    articles: list[Article]
    outside: str            # text of the body outside its heading and articles (none expected)


def article(div2: ET.Element, fname: str, lane: Lane, stats: Stats, page: list) -> Article:
    """One root article: its passages in order, text outside <entryFree> as passages of its own."""
    key = (div2.get("n") or "").strip()
    entry_page = page[0]
    passages: list[Passage] = []
    pieces: list[str] = []
    piece_page = [None]
    outside_no = [0]

    def outside(html_: str) -> None:
        if not "".join(pieces).strip():
            piece_page[0] = page[0]   # the page where the text starts
        pieces.append(html_)

    def flush() -> None:
        body = "".join(pieces).strip()
        if stored_text(body):
            outside_no[0] += 1
            passages.append(Passage(False, "", "", "", f"{fname}#{key}:outside:{outside_no[0]}", piece_page[0],
                                    body, stored_text(body)))
            stats.counts["passages of text outside <entryFree>"] += 1
        pieces.clear()

    r = Renderer(lane, stats, key, page, f"{fname}#{key}")
    head = ""
    outside(r.text(div2.text))
    for ch in div2:
        if ch.tag == "head":
            head = source_text(ch)
        elif ch.tag == "entryFree":
            flush()
            hw_bw, itype = headword(ch)
            ref = ch.get("id") or f"{fname}#{key}:{len(passages) + 1}"
            seg_page = page[0]
            re_ = Renderer(lane, stats, key, page, ref)
            body = (re_.text(ch.text) + "".join(re_.element(c) + re_.text(c.tail) for c in ch)).strip()
            hw_ar = lane.convert(hw_bw, key)[0] if hw_bw else ""
            passages.append(Passage(True, hw_bw, hw_ar, itype, ref, seg_page, body, source_text(ch)))
        else:
            if ch.tag == "pb":
                stats.counts["page breaks between passages"] += 1
            outside(r.element(ch))   # a page break turns the page here
        outside(r.text(ch.tail))
    flush()
    variants, ok = lane.root_variants(key)
    if not ok:
        stats.counts["root keys only partly read as roots"] += 1
        stats.review.append(["root key", key, entry_page or "", fname, key, "", "parts that are not roots were left out"])
    return Article(key, entry_page, f"{fname}#{key}", head, source_text(div2), variants, passages)


def parse_file(path: Path, lane: Lane, stats: Stats) -> SourceFile:
    tree = ET.parse(path)
    # <pb n="N"/> marks where page N starts, so text before a file's first
    # page break is on page N - 1.
    first_pb = next((pb.get("n") for pb in tree.iter("pb")), None)
    page = [str(int(first_pb) - 1) if first_pb and first_pb.isdigit() else None]
    body = tree.getroot().find(".//body")
    heading, articles, covered = "", [], ""
    for div1 in body.iter("div1"):
        h = div1.find("head")
        heading += source_text(h)
    for div2 in body.iter("div2"):
        if div2.get("type") != "root":
            stats.counts["div2 elements that are not a root (not read)"] += 1
            continue
        articles.append(article(div2, path.name, lane, stats, page))
    covered = heading + "".join(a.source for a in articles)
    whole = source_text(body)
    return SourceFile(path, heading, articles, "" if whole == covered else whole)


def prove(files: list[SourceFile]) -> list[str]:
    """Problems, if the stored text is not the source's."""
    errors = []
    for f in files:
        if f.outside:
            errors.append(f"{f.path.name}: text outside its letter heading and root articles")
        for a in f.articles:
            for p in a.passages:
                if p.entry_free and stored_text(p.body) != p.source:
                    errors.append(f"{a.ref} {p.source_ref}: the stored passage is not the source's text")
            if a.head + "".join(stored_text(p.body) for p in a.passages) != a.source:
                errors.append(f"{a.ref}: the article's head and passages are not its text")
            if a.head and a.head != re.sub(r"\s+", "", a.key):
                errors.append(f"{a.ref}: the head is not the root key")
    return errors


def availability(path: Path) -> str:
    """Perseus's credit line, from the TEI header."""
    tree = ET.parse(path)
    q = tree.find(".//availability//quote")
    return " ".join((q.text or "").split()) if q is not None else ""


# --------------------------------------------------------------------------
# Writing data/text
# --------------------------------------------------------------------------

ENTRY_FIELDS = ["entry_id", "root_key", "root_ar", "source_ref", "page", "source_file"]
ROOT_FIELDS = ["entry_id", "root_bw", "root_ar", "is_quasi"]
PASSAGE_FIELDS = ["segment_id", "entry_id", "seq", "headword_bw", "headword_ar", "itype", "source_ref", "page",
                  "text_file"]
OWN_FILES = re.compile(r"^(edition\.json|entries\.csv|entry-roots\.csv|passages\.csv|text-\d+\.md)$")


def contents(files: list[SourceFile], lane: Lane, mapping: Path) -> tuple[dict[str, bytes], dict[str, list]]:
    """The folder's files but the text, and the text files' records. Ids: entries in file order; passages of <entryFree> numbered as the
    database numbered them before v2.0, the passages of text outside them after those."""
    n_free = sum(1 for f in files for a in f.articles for p in a.passages if p.entry_free)
    next_free, next_out, eid = 1, n_free + 1, 0
    entries, roots, passages, sources = [], [], [], []
    texts: dict[str, list[tuple[str, str]]] = {}
    for i, f in enumerate(files, 1):
        text_file = f"text-{i:02d}.md"
        records = texts.setdefault(text_file, [])
        sources.append({"file": f.path.name, "sha256": common.sha256_of(f.path), "letter_heading": f.heading,
                        "text_file": text_file})
        for a in f.articles:
            eid += 1
            root_ar = " / ".join(lane.convert(v, v)[0] for v, _ in a.variants) or None
            entries.append({"entry_id": eid, "root_key": a.key, "root_ar": root_ar, "source_ref": a.ref,
                            "page": a.page, "source_file": f.path.name})
            seen = set()
            for v, q in a.variants:
                if v not in seen:
                    seen.add(v)
                    roots.append({"entry_id": eid, "root_bw": v, "root_ar": lane.convert(v, v)[0], "is_quasi": int(q)})
            for seq, p in enumerate(a.passages, 1):
                if p.entry_free:
                    sid, next_free = next_free, next_free + 1
                else:
                    sid, next_out = next_out, next_out + 1
                passages.append({"segment_id": sid, "entry_id": eid, "seq": seq, "headword_bw": p.headword_bw,
                                 "headword_ar": p.headword_ar, "itype": p.itype, "source_ref": p.source_ref,
                                 "page": p.page, "text_file": text_file})
                records.append((str(sid), p.body))
    edition = {
        "dictionary": {"id": DICT_ID, "title": "An Arabic-English Lexicon", "language": "en",
                       "author": "Edward William Lane",
                       "edition": "Williams and Norgate, London, 1863-1893; TEI XML by the Perseus Digital Library",
                       "license": "CC BY-SA 4.0", "source_url": "https://github.com/PerseusDL/lexica",
                       "attribution": availability(files[0].path)},
        "written_by": f"{SCRIPT} {VERSION}",
        "sources": sources,
        "mapping": {"file": mapping.relative_to(common.PROJECT_ROOT).as_posix() if mapping.is_relative_to(
            common.PROJECT_ROOT) else mapping.name, "sha256": common.sha256_of(mapping)},
        "kept_hidden": ["the lone * after a main headword: <span class=\"star\" data-bw=\"*\" hidden>",
                        "U+2015 before every -bN- sense marker: <span class=\"bar\" hidden> "
                        "(omer-Iqbal, 2026-12-23)"],
    }
    out = {"edition.json": json_bytes(edition),
           "entries.csv": csv_bytes(ENTRY_FIELDS, entries),
           "entry-roots.csv": csv_bytes(ROOT_FIELDS, roots),
           "passages.csv": csv_bytes(PASSAGE_FIELDS, passages)}
    return out, texts


def run(raw: Path, out_dir: Path, reports: Path, partial: bool, replace: bool = False,
        mapping: Path = MAPPING) -> int:
    lane_dir = raw / LANE_DIR
    files = sorted(p for p in lane_dir.glob("*.xml") if p.name not in SKIP_FILES)
    if not files or not mapping.exists():
        print(f"Missing input: {lane_dir if not files else mapping}")
        return 1
    lane = Lane(mapping)
    stats = Stats()
    parsed = [parse_file(f, lane, stats) for f in files]
    entries = [a for f in parsed for a in f.articles]
    stats.counts["files"] = len(files)
    stats.counts["roots (entries)"] = len(entries)
    stats.counts["passages"] = sum(len(a.passages) for a in entries)
    stats.counts["passages of <entryFree>"] = sum(1 for a in entries for p in a.passages if p.entry_free)
    stats.counts["entries without a passage"] = sum(1 for a in entries if not a.passages)
    stats.counts["entries whose only passages are text outside <entryFree>"] = sum(
        1 for a in entries if a.passages and not any(p.entry_free for p in a.passages))
    stats.counts["passages without a page number"] = sum(1 for a in entries for p in a.passages if p.page is None)
    stats.counts["quasi-root entries"] = sum(1 for e in entries if any(q for _, q in e.variants))
    stats.counts["entries listing more than one root"] = sum(1 for e in entries if len(e.variants) > 1)
    stats.counts["root keys used by more than one entry"] = sum(1 for n in Counter(e.key for e in entries).values() if n > 1)
    for mark, n in stats.marks_seen.items():
        stats.counts[f"Arabic spans containing {mark}"] = n

    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    errors = prove(parsed)
    if not partial and len(entries) < 5000:
        errors.append(f"only {len(entries)} roots found, expected about 5,300")
    if errors:
        for e in errors[:20]:
            print(f"  FAIL {e}")
        print(f"  {len(errors)} problems: nothing written")
        return 1
    stats.counts["proof: passages equal to the source's text"] = stats.counts["passages of <entryFree>"]
    stats.counts["proof: articles equal to their head and passages"] = len(entries)
    out, texts = contents(parsed, lane, mapping)
    try:   # the user's corrections are kept; any other difference from data/text stops it
        texts = dt.with_corrections(out_dir, texts, replace, stats.counts)
        out.update({name: write_records(records).encode("utf-8") for name, records in texts.items()})
        written = write_files(out_dir, out, replace, OWN_FILES)
    except SystemExit as e:
        print(f"  FAIL {e}")
        return 1
    dt.start_corrections(out_dir)
    write_reports(reports, stats, files, mapping, partial, out_dir, written)
    for k, v in sorted(stats.counts.items()):
        print(f"  {v:7d}  {k}")
    if stats.unconverted:
        print("  unconverted characters: " + " ".join(f"U+{ord(c):04X} x{n}" for c, n in stats.unconverted.most_common()))
    print(f"data/text: {written}. Reports: {reports / '05_lane_import.md'}, {reports / '05_lane_review.csv'}")
    return 0


def write_reports(reports: Path, stats: Stats, files: list[Path], mapping: Path, partial: bool, out_dir: Path,
                  written: str) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    with (reports / "05_lane_review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["reason", "root", "page", "where", "buckwalter", "arabic", "detail", "your_check"])
        for row in stats.review:
            w.writerow(row + [""])
    root = common.PROJECT_ROOT
    where = out_dir.relative_to(root).as_posix() if out_dir.is_relative_to(root) else out_dir.name
    lines = [
        "# 05 Lane import", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run** (data/samples)." if partial else "Full run on data/raw.")
        + f" Text in `{where}/` ({written}).", "",
        "Arabic converted with `data/reference/lane_transliteration.json` (from the Lane's Lexicon parser, "
        "lane.pl). Words to check against Lane's printed pages are in `05_lane_review.csv`.", "",
        "## Sources", "", "| File | SHA-256 |", "| --- | --- |",
        *[f"| `{p.relative_to(root).as_posix() if p.is_relative_to(root) else p.name}` | `{common.sha256_of(p)}` |"
          for p in files + [mapping]], "",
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
    replace = "--replace" in sys.argv[1:]
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(common.SAMPLES_DIR, out / "text" / "lane" / "perseus", out / "reports", partial=True, replace=True)
    return run(common.RAW_DIR, LANE_TEXT_DIR, common.REPORTS_DIR, partial=False, replace=replace)


if __name__ == "__main__":
    sys.exit(main())
