"""Extract the small sample set (plan section 5) from data/raw/ into data/samples/.

Usage (from the project root):
    python code/pipeline/make_samples.py
    python code/pipeline/make_samples.py --surahs 1 2 --root ktb

What it extracts
----------------
Every Quran-keyed sample covers the same surahs (default 1-2), so later scripts
can cross-check sources against each other on the samples alone:

* Tanzil Quran text and every Tanzil translation: the chosen surahs, keeping
  the copyright comment blocks (the Tanzil licence requires them).
* Tanzil metadata (quran-data.xml): copied whole; it is small and script 01
  checks counts for all 114 surahs against it.
* QAC morphology: the header and comment block, then every row of the chosen
  surahs.
* QUL SQLite files (word-by-word text, 15-line layout): same schema, only the
  rows for the chosen surahs, or for the mushaf pages those surahs occupy
  (pages taken from Tanzil metadata).
* Perseus dictionaries (Lane, Salmone): the TEI header plus one root
  (default ktb, Buckwalter for ك ت ب) with its ancestor elements.

Samples mirror the raw layout (data/samples/<same relative path>), so any
pipeline script can be pointed at data/samples/ instead of data/raw/.
A manifest, data/samples/SAMPLES.md, records the source hash and the counts.

Output rules
------------
Only counts, sizes, paths and structural names (element / table / column
names) are printed. Source text is never printed or logged. data/raw/ is
opened read-only and nothing is written inside it.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import re
import shutil
import sqlite3
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW = PROJECT_ROOT / "data" / "raw"
DEFAULT_OUT = PROJECT_ROOT / "data" / "samples"

DEFAULT_SURAHS = (1, 2)
DEFAULT_ROOT = "ktb"  # Buckwalter for ك ت ب, the example root in the plan

# Small tables with none of the filter columns below are copied whole
# (lookup and info tables); larger ones are skipped and reported.
SMALL_TABLE_ROWS = 2000

PAGE_COLUMNS = ("page", "page_number", "page_no", "page_id")
SURAH_COLUMNS = ("surah", "sura", "surah_number", "sura_number", "surah_id",
                 "chapter", "chapter_id", "chapter_number")
LOCATION_COLUMNS = ("location", "word_key", "verse_key", "ayah_key", "key")


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------

@dataclass
class Sample:
    out_rel: str
    source_rel: str
    source_sha256: str
    rule: str
    counts: dict[str, int | str] = field(default_factory=dict)
    skipped: str | None = None


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def say(sample: Sample) -> None:
    if sample.skipped:
        print(f"  SKIPPED  {sample.source_rel}: {sample.skipped}")
        return
    counts = ", ".join(f"{k}={v}" for k, v in sample.counts.items())
    print(f"  wrote    {sample.out_rel}  ({counts})")


# --------------------------------------------------------------------------
# XML helpers (standard library only)
# --------------------------------------------------------------------------

def local(tag: object) -> str:
    """Element name without namespace; '' for comments and PIs."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


COMMENT = re.compile(r"<!--.*?-->", re.S)


@dataclass
class ParsedXml:
    root: ET.Element
    prolog: str          # text before the root start tag (declaration, DOCTYPE, comments)
    epilog: str          # text after the root end tag (e.g. Tanzil's copyright block)
    comments: list[str]  # original comments, restored verbatim on output

    def restore(self, s: str) -> str:
        return re.sub(r"<!--@@C(\d+)@@-->", lambda m: self.comments[int(m.group(1))], s)


def parse_xml_keep_outside(path: Path) -> ParsedXml:
    """Parse XML keeping every comment and the text outside the root verbatim.

    Comments are swapped for numbered placeholders before parsing, because
    some sources (Tanzil translation headers) put "--" inside comments, which
    strict XML parsers reject. The originals are put back on output.
    """
    text = path.read_text(encoding="utf-8")
    comments: list[str] = []

    def stash(m: re.Match) -> str:
        comments.append(m.group(0))
        return f"<!--@@C{len(comments) - 1}@@-->"

    safe = COMMENT.sub(stash, text)
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    parser.feed(safe)
    root = parser.close()

    # Register the default namespace so output keeps <TEI xmlns=...> rather
    # than ns0: prefixes.
    if root.tag.startswith("{"):
        ET.register_namespace("", root.tag[1:].split("}", 1)[0])

    name = local(root.tag)
    start = re.search(rf"<{re.escape(name)}[\s>/]", safe)
    end = safe.rfind(f"</{name}>")
    prolog = safe[: start.start()] if start else ""
    epilog = safe[end + len(f"</{name}>"):] if end != -1 else ""
    return ParsedXml(root, prolog, epilog, comments)


def write_xml(doc: ParsedXml, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    body = ET.tostring(doc.root, encoding="unicode")
    out.write_text(doc.restore(doc.prolog + body + doc.epilog), encoding="utf-8", newline="")


# --------------------------------------------------------------------------
# Tanzil
# --------------------------------------------------------------------------

def sample_tanzil_text(src: Path, out: Path, surahs: set[int]) -> dict[str, int]:
    """Keep <sura index=N> for the chosen surahs; keep comments and any other
    non-sura children; keep the text outside the root verbatim."""
    doc = parse_xml_keep_outside(src)
    root = doc.root
    kept_suras = kept_ayas = dropped = 0
    for child in list(root):
        if local(child.tag) == "sura":
            if int(child.get("index", "0")) in surahs:
                kept_suras += 1
                kept_ayas += sum(1 for a in child if local(a.tag) == "aya")
            else:
                root.remove(child)
                dropped += 1
    write_xml(doc, out)
    return {"suras": kept_suras, "ayas": kept_ayas, "suras_dropped": dropped}


def pages_for_surahs(quran_data: Path, surahs: set[int]) -> list[int]:
    """Mushaf pages that hold at least one ayah of the chosen surahs, from the
    <pages> section of Tanzil's quran-data.xml."""
    root = ET.parse(quran_data).getroot()
    starts = []
    for page in root.iter():
        if local(page.tag) == "page" and page.get("index"):
            starts.append((int(page.get("index")), int(page.get("sura")), int(page.get("aya"))))
    starts.sort()
    pages = []
    for i, (index, sura, aya) in enumerate(starts):
        if i + 1 < len(starts):
            _, next_sura, next_aya = starts[i + 1]
            last_sura = next_sura if next_aya > 1 else next_sura - 1
        else:
            last_sura = 114
        if any(sura <= s <= last_sura for s in surahs):
            pages.append(index)
    return pages


# --------------------------------------------------------------------------
# Quranic Arabic Corpus
# --------------------------------------------------------------------------

QAC_ROW = re.compile(r"^\((\d+):(\d+):(\d+):(\d+)\)\t")


def sample_qac(src: Path, out: Path, surahs: set[int]) -> dict[str, int]:
    header = rows = other = 0
    in_header = True
    out.parent.mkdir(parents=True, exist_ok=True)
    with src.open(encoding="utf-8", newline="") as fin, \
            out.open("w", encoding="utf-8", newline="") as fout:
        for line in fin:
            m = QAC_ROW.match(line)
            if m is None:
                if in_header:
                    fout.write(line)
                    header += 1
                else:
                    other += 1
                continue
            in_header = False
            if int(m.group(1)) in surahs:
                fout.write(line)
                rows += 1
    return {"header_lines": header, "segment_rows": rows, "unrecognised_lines_dropped": other}


# --------------------------------------------------------------------------
# QUL SQLite
# --------------------------------------------------------------------------

def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def sample_sqlite(src: Path, out: Path, surahs: set[int], pages: list[int]) -> dict[str, int | str]:
    if out.exists():
        out.unlink()
    out.parent.mkdir(parents=True, exist_ok=True)
    # immutable=1: SQLite takes no locks and writes no journal next to the raw file.
    raw = sqlite3.connect(f"{src.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
    dst = sqlite3.connect(out)
    counts: dict[str, int | str] = {}
    try:
        objects = raw.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master "
            "WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' "
            "ORDER BY CASE type WHEN 'table' THEN 0 ELSE 1 END, name"
        ).fetchall()
        tables = [o for o in objects if o[0] == "table"]
        for _, name, _, sql in tables:
            dst.execute(sql)
            cols = [r[1] for r in raw.execute(f"PRAGMA table_info({quote_ident(name)})")]
            lower = {c.lower(): c for c in cols}
            total = raw.execute(f"SELECT COUNT(*) FROM {quote_ident(name)}").fetchone()[0]

            where, params, rule = None, [], None
            if pages and (col := next((lower[c] for c in PAGE_COLUMNS if c in lower), None)):
                where = f"{quote_ident(col)} IN ({','.join('?' * len(pages))})"
                params, rule = pages, f"{col} in pages {pages[0]}-{pages[-1]}"
            elif col := next((lower[c] for c in SURAH_COLUMNS if c in lower), None):
                where = f"{quote_ident(col)} IN ({','.join('?' * len(surahs))})"
                params, rule = sorted(surahs), f"{col} in surahs"
            elif col := next((lower[c] for c in LOCATION_COLUMNS if c in lower), None):
                q = quote_ident(col)
                where = (f"CAST(substr({q}, 1, instr({q}, ':') - 1) AS INTEGER) "
                         f"IN ({','.join('?' * len(surahs))})")
                params, rule = sorted(surahs), f"{col} prefix in surahs"
            elif total <= SMALL_TABLE_ROWS:
                rule = "small table, copied whole"
            else:
                counts[f"{name}"] = f"skipped ({total} rows, no surah/page/location column)"
                continue

            select = f"SELECT * FROM {quote_ident(name)}" + (f" WHERE {where}" if where else "")
            placeholders = ",".join("?" * len(cols))
            rows = raw.execute(select, params).fetchall()
            dst.executemany(f"INSERT INTO {quote_ident(name)} VALUES ({placeholders})", rows)
            counts[name] = f"{len(rows)}/{total} rows by {rule}"

        for type_, name, _, sql in objects:
            if type_ != "table":
                dst.execute(sql)
        dst.commit()
        dst.execute("VACUUM")
    finally:
        raw.close()
        dst.close()
    return counts


# --------------------------------------------------------------------------
# Perseus TEI dictionaries
# --------------------------------------------------------------------------

def find_roots(root: ET.Element, key: str) -> list[ET.Element]:
    """Elements marked as a root entry for `key` (type="root" with n= or key=)."""
    return [
        el for el in root.iter()
        if el.get("type") == "root" and key in (el.get("n"), el.get("key"))
    ]


def structure_summary(root: ET.Element, limit: int = 12) -> str:
    """Most common element[type] pairs: structural names only, no text."""
    c = Counter(f"{local(el.tag)}[type={el.get('type')}]" for el in root.iter() if el.get("type"))
    return "; ".join(f"{k} x{v}" for k, v in c.most_common(limit)) or "no typed elements"


def prune_to(root: ET.Element, targets: list[ET.Element], keep_at_root: set[str]) -> None:
    """Remove everything except the targets, their ancestors, and the named
    top-level children (e.g. teiHeader, which carries the licence)."""
    parent = {c: p for p in root.iter() for c in p}
    keep = set()
    for t in targets:
        node = t
        while node is not None:
            keep.add(node)
            node = parent.get(node)

    def walk(el: ET.Element) -> None:
        for child in list(el):
            if child in targets:
                continue
            if child in keep:
                walk(child)
            elif el is root and local(child.tag) in keep_at_root:
                continue
            else:
                el.remove(child)

    walk(root)


def sample_dictionary(files: list[Path], raw: Path, out_dir: Path, key: str,
                      sources: list[Sample], label: str) -> None:
    found_any = False
    summaries = []
    for src in files:
        rel = src.relative_to(raw).as_posix()
        try:
            doc = parse_xml_keep_outside(src)
            root = doc.root
        except ET.ParseError as e:
            line, col = e.position
            sources.append(Sample(rel, rel, sha256_of(src), "", skipped=f"XML parse error at line {line}, column {col} (code {e.code})"))
            continue
        hits = find_roots(root, key)
        if not hits:
            summaries.append((rel, root))
            continue
        found_any = True
        entries = sum(1 for h in hits for el in h.iter() if local(el.tag).startswith("entry"))
        prune_to(root, hits, keep_at_root={"teiHeader"})
        out = out_dir / rel
        write_xml(doc, out)
        sources.append(Sample(
            out.relative_to(out_dir).as_posix(), rel, sha256_of(src),
            f"TEI header + root `{key}` (element with type=\"root\" and n/key = {key})",
            {"root_elements": len(hits), "entry_elements": entries},
        ))
    if not found_any:
        detail = ""
        if summaries:
            rel, root = max(summaries, key=lambda s: s[0])
            detail = f"; structure of {rel}: {structure_summary(root)}"
        sources.append(Sample(label, label, "", "", skipped=f"no root `{key}` found{detail}"))


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# Hadith (plan 9.2)
# --------------------------------------------------------------------------

DEFAULT_HADITHS = 20
HADITH_COLLECTIONS = ("bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik")
# Sanadset book titles (escaped: no Arabic in code). Bukhari's and Muslim's book is the
# largest book whose title holds "sahih" and the compiler's name; the others are named
# exactly (the same titles as h01's SANADSET_BOOK).
_SAHIH = "\u0635\u062d\u064a\u062d"
_COMPILER = {"bukhari": "\u0627\u0644\u0628\u062e\u0627\u0631\u064a", "muslim": "\u0645\u0633\u0644\u0645"}
_EXACT = {
    "abudawud": "\u0633\u0646\u0646 \u0623\u0628\u064a \u062f\u0627\u0648\u062f",
    "tirmidhi": "\u062c\u0627\u0645\u0639 \u0627\u0644\u062a\u0631\u0645\u0630\u064a",
    "nasai": "\u0633\u0646\u0646 \u0627\u0644\u0646\u0633\u0627\u0626\u0649 \u0627\u0644\u0635\u063a\u0631\u0649",
    "ibnmajah": "\u0633\u0646\u0646 \u0627\u0628\u0646 \u0645\u0627\u062c\u0647",
    "malik": "\u0645\u0648\u0637\u0623 \u0645\u0627\u0644\u0643 \u0631\u0648\u0627\u064a\u0629 "
             "\u064a\u062d\u064a\u0649 \u0627\u0644\u0644\u064a\u062b\u064a",
}


def _sanadset_book_of(title: str) -> str | None:
    for c, t in _EXACT.items():
        if title == t:
            return c
    for c in ("bukhari", "muslim"):
        if _SAHIH in title and _COMPILER[c] in title and (c != "muslim" or _COMPILER["bukhari"] not in title):
            return c
    return None


def sample_hadith(hadith: Path, raw: Path, out_dir: Path, n: int) -> list[Sample]:
    """fawazahmed0 editions: metadata + hadith numbered 1..n (Arabic and
    English keep the same numbers). OpenITI: META header + the first n hadith. Sanadset: its small files whole, and the
    header + first n rows of each imported collection's book of sanadset.csv."""
    import csv
    import json

    out: list[Sample] = []

    def sample(src: Path, dst: Path, rule: str, counts: dict) -> Sample:
        return Sample(dst.relative_to(out_dir).as_posix(), src.relative_to(raw).as_posix(),
                      sha256_of(src), rule, counts)

    fz = hadith / "fawazahmed0"
    for src in sorted(fz.glob("*.json")):
        dst = out_dir / src.relative_to(raw)
        dst.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(src.read_text(encoding="utf-8"))
        if src.name == "info.json":
            data = {k: v for k, v in data.items() if k in HADITH_COLLECTIONS}
            for v in data.values():
                v["hadiths"] = [h for h in v.get("hadiths", []) if float(h["hadithnumber"]) < n + 1]
            counts = {"collections": len(data)}
            rule = "entries of the imported collections only; hadith numbered 1..n"
        else:
            total = len(data["hadiths"])
            data["hadiths"] = [h for h in data["hadiths"] if float(h["hadithnumber"]) < n + 1]
            counts = {"hadiths": len(data["hadiths"]), "of": total}
            rule = "metadata + hadith numbered 1..n"
        dst.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        out.append(sample(src, dst, rule, counts))

    oi = hadith / "openiti"
    for src in sorted(oi.glob("*")):
        dst = out_dir / src.relative_to(raw)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix == ".yml":
            shutil.copyfile(src, dst)
            out.append(sample(src, dst, "copied whole (metadata)", {"bytes": dst.stat().st_size}))
            continue
        # OpenITI text: the whole #META# header, then the body up to the (n+1)-th
        # hadith start ("N - " for Bukhari, "### $" for Muslim) or 400 lines.
        lines = src.read_text(encoding="utf-8").split("\n")
        end_meta = next((i for i, l in enumerate(lines) if l.startswith("#META#Header#End#")), 0)
        kept, starts = lines[: end_meta + 1], 0
        for l in lines[end_meta + 1:]:
            if l.startswith("### $") or re.search(r"(?:^|\s)\d{1,4} - ", l):
                starts += 1
                if starts > n:
                    break
            kept.append(l)
            if len(kept) - end_meta > 400:
                break
        dst.write_text("\n".join(kept) + "\n", encoding="utf-8")
        out.append(sample(src, dst, "META header + body up to hadith n (or 400 lines)",
                          {"lines": len(kept), "of": len(lines)}))

    sd = hadith / "sanadset"
    for src in sorted(sd.glob("*.csv")):
        dst = out_dir / src.relative_to(raw)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.name != "sanadset.csv":
            shutil.copyfile(src, dst)
            out.append(sample(src, dst, "copied whole (small file)", {"bytes": dst.stat().st_size}))
            continue
        csv.field_size_limit(1 << 30)
        books: dict[str, list[list[str]]] = {c: [] for c in HADITH_COLLECTIONS}
        sizes: dict[str, Counter] = {c: Counter() for c in HADITH_COLLECTIONS}
        with src.open(encoding="utf-8", newline="") as f:
            rd = csv.reader(f)
            header = next(rd)
            b = header.index("Book")
            for row in rd:
                c = _sanadset_book_of(row[b])
                if c is not None:
                    sizes[c][row[b]] += 1
                    if sizes[c][row[b]] <= n:
                        books[c].append(row)
        with dst.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            counts = {}
            for c in HADITH_COLLECTIONS:
                main = sizes[c].most_common(1)[0][0] if sizes[c] else None
                rows = [r for r in books[c] if r[b] == main]
                w.writerows(rows)
                counts[c] = len(rows)
        out.append(sample(src, dst, "header + first n rows of each imported collection's book (Bukhari, Muslim: largest book per title)", counts))
    return out


def write_manifest(out_dir: Path, samples: list[Sample], surahs: set[int], root_key: str, pages: list[int]) -> None:
    lines = [
        "# Samples",
        "",
        "Generated by `code/pipeline/make_samples.py`; do not edit by hand. Re-run the script to rebuild.",
        "",
        f"Surahs: {', '.join(map(str, sorted(surahs)))}. "
        + (f"Mushaf pages for those surahs: {pages[0]}-{pages[-1]}. " if pages else "")
        + f"Dictionary root: `{root_key}` (Buckwalter).",
        "",
        "Each sample sits at the same relative path as its raw file, so a script can be pointed at "
        "`data/samples/` instead of `data/raw/`.",
        "",
        "| Sample | Rule | Counts | Raw source SHA-256 |",
        "| --- | --- | --- | --- |",
    ]
    for s in samples:
        if s.skipped:
            lines.append(f"| `{s.source_rel}` | not sampled: {s.skipped} | | |")
            continue
        counts = "; ".join(f"{k}: {v}" for k, v in s.counts.items())
        lines.append(f"| `{s.out_rel}` | {s.rule} | {counts} | `{s.source_sha256}` |")
    (out_dir / "SAMPLES.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract the sample set from data/raw into data/samples.")
    ap.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--surahs", type=int, nargs="+", default=list(DEFAULT_SURAHS))
    ap.add_argument("--root", default=DEFAULT_ROOT, help="dictionary root in Buckwalter (default ktb)")
    ap.add_argument("--hadiths", type=int, default=DEFAULT_HADITHS,
                    help="hadith per collection in the hadith samples (default 20)")
    args = ap.parse_args()

    raw, out_dir = args.raw.resolve(), args.out.resolve()
    surahs = set(args.surahs)
    if out_dir == raw or raw in out_dir.parents:
        print("Refusing to write inside the raw folder.")
        return 1
    if not raw.is_dir():
        print(f"No raw folder at {raw}")
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)

    samples: list[Sample] = []

    def add(sample: Sample) -> None:
        samples.append(sample)
        say(sample)

    # Tanzil -------------------------------------------------------------
    print("Tanzil")
    tanzil = raw / "tanzil"
    meta = tanzil / "quran-data.xml"
    pages: list[int] = []
    if meta.exists():
        dst = out_dir / meta.relative_to(raw)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(meta, dst)
        pages = pages_for_surahs(meta, surahs)
        add(Sample(dst.relative_to(out_dir).as_posix(), meta.relative_to(raw).as_posix(), sha256_of(meta),
                   "copied whole (metadata for all 114 surahs)", {"bytes": dst.stat().st_size}))
    for src in sorted(tanzil.glob("*.xml")):
        if src == meta:
            continue
        dst = out_dir / src.relative_to(raw)
        counts = sample_tanzil_text(src, dst, surahs)
        add(Sample(dst.relative_to(out_dir).as_posix(), src.relative_to(raw).as_posix(), sha256_of(src),
                   "chosen surahs; copyright comments kept", counts))

    # QAC ----------------------------------------------------------------
    print("Quranic Arabic Corpus")
    for src in sorted(raw.rglob("quranic-corpus-morphology-*.txt")):
        dst = out_dir / src.relative_to(raw)
        counts = sample_qac(src, dst, surahs)
        add(Sample(dst.relative_to(out_dir).as_posix(), src.relative_to(raw).as_posix(), sha256_of(src),
                   "header + rows of the chosen surahs", counts))

    # QUL SQLite ---------------------------------------------------------
    print("QUL SQLite")
    for src in sorted((raw / "tarteel").glob("*.db")):
        dst = out_dir / src.relative_to(raw)
        counts = sample_sqlite(src, dst, surahs, pages)
        add(Sample(dst.relative_to(out_dir).as_posix(), src.relative_to(raw).as_posix(), sha256_of(src),
                   "same schema; rows for the chosen surahs or their pages", counts))

    # Perseus dictionaries -----------------------------------------------
    for name in ("Lane", "Salmone"):
        folder = raw / "Perseus" / name
        if not folder.is_dir():
            continue
        print(f"Perseus {name}")
        before = len(samples)
        sample_dictionary(sorted(folder.glob("*.xml")), raw, out_dir, args.root, samples,
                          folder.relative_to(raw).as_posix() + "/")
        for s in samples[before:]:
            say(s)

    # Hadith ---------------------------------------------------------------
    hadith = raw / "hadith"
    if hadith.is_dir():
        print("Hadith")
        for s in sample_hadith(hadith, raw, out_dir, args.hadiths):
            add(s)

    write_manifest(out_dir, samples, surahs, args.root, pages)
    skipped = sum(1 for s in samples if s.skipped)
    print(f"Done: {len(samples) - skipped} samples written, {skipped} skipped. "
          f"Manifest: {out_dir / 'SAMPLES.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
