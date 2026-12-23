"""shamela_dict - a dictionary from Shamela 4 whose entries the copy's own contents titles mark, cut
into entry records and written to data/text/dictionaries/<book>/<edition>/.

Used by d11_mufradat_import.py (al-Mufradat) and d21_nihaya_import.py (al-Nihaya); Lisan has its own
import (d01), because its copy marks no entries. The user's rules (CLAUDE.md): the text is the copy's,
character for character; nothing is corrected; data/text is rebuilt from nothing else.

What a Shamela 4 page holds (pages.jsonl): its volume (part; none in a one-volume book) and page
(page_num); its text (body: the copy's only tags are its contents titles, <span data-type="title"
id=toc-N>); the editors' footnotes of the page (footnotes).

Records, each cut where a contents title starts (at the title itself, also inside a line):
    <root>          an entry: a title the work's rule takes as a root (entry_root), its letters as
                    printed in Buckwalter (hamza seats kept); a repeated root gets -2, -3
    head:<v>:<p>    any other title (a book, a chapter, the introduction), up to the next record;
                    head:<v>:<p>-2, -3 when a page has several
    intro           the text before the first title, if any
    editor:<v>:<p>  the editors' footnotes of one page, as Shamela gives them
A one-volume book is volume 1.

Added, and nothing else: <page n="V:P"/> where each page starts, and the record headings. Shamela's
line break (CR) is written as LF. The script proves, by reading its files back, that the records
with the page markers removed give the pages' text in order, character for character, and that the
editor records give the footnotes, and that every source file is the one the download manifest
pinned; it stops if not.

Files (record format of dict_text; one text file per volume)
    text-NN.md, editor-NN.md   the records
    entries.csv                one row per record: seq, key, place, kind, title_bw, root_bw, vol,
                               page, last_vol, last_page, file, toc_id
    pages.csv                  one row per page: seq, vol, page, letters, vowel_marks, footnotes
    edition.json               the edition, the copy (pins, measured vowels), what was added
    ../corrections.csv         the user's corrections (apply_edits.py; starts empty): a passage may
                               differ from the import only where it is listed (dict_text)
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dict_text  # noqa: E402
from arabic import BUCKWALTER  # noqa: E402
from common import PROJECT_ROOT, RAW_DIR  # noqa: E402
from hc_import import read_records, write_records  # noqa: E402

DICT_RAW = RAW_DIR / "dictionaries"
MANIFEST = DICT_RAW / "manifest.json"
TITLE = re.compile(r'<span data-type="title" id=toc-(\d+)>')
PAGE_MARK = re.compile(r'<page n="[^"<>]*"/>')
LET = "\u0621-\u063A\u0641-\u064A"
LETTER = re.compile(f"[{LET}]")
VOWEL = re.compile("[\u064B-\u0652]")
TO_BW = {chr(cp): a for a, cp in BUCKWALTER.items()} | {"\u0622": "|"}
FIELDS = ["seq", "key", "place", "kind", "title_bw", "root_bw", "vol", "page", "last_vol", "last_page", "file",
          "toc_id", "text_in"]
BARE = 5
TITLE_SPAN = re.compile(r'<span data-type="title" id=toc-\d+>[^<]*</span>')
PAGE_FIELDS = ["seq", "vol", "page", "letters", "vowel_marks", "footnotes"]
OWN_FILES = re.compile(r"^((text|editor)-\d\d\.md|entries\.csv|pages\.csv|edition\.json)$")


def bw(s: str) -> str:
    """The Arabic letters of s in Buckwalter; anything else is left out."""
    return "".join(TO_BW.get(c, "") for c in s if LETTER.match(c) or c == "\u0622")


@dataclass
class Work:
    book: str                                   # folder and key: <book>:<edition id>:<place>
    edition: dict                               # id, title, author, publisher, ... (edition.json)
    shamela: str                                # the copy's folder under data/raw/dictionaries
    manifest: str                               # its key in the download manifest
    copy: dict                                  # what edition.json says about the copy
    entry_root: Callable[[str, int], str | None]  # (title text, depth in the contents) -> root letters
    script: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.book}:{self.edition['id']}"

    @property
    def raw(self) -> Path:
        return DICT_RAW / self.shamela

    def text_dir(self, root: Path = PROJECT_ROOT) -> Path:
        return root / "data" / "text" / "dictionaries" / self.book / self.edition["id"]


# ---------------------------------------------------------------- pages and cuts (tested)

def vol(p: dict) -> str:
    return p["part"] or "1"


def label(p: dict) -> str:
    return f"{vol(p)}:{p['page_num']}"


def marker(p: dict) -> str:
    return f'<page n="{label(p)}"/>'


def depths(toc: dict[int, dict]) -> dict[int, int]:
    by_id = {t["title_id"]: t for t in toc.values()}
    out = {}
    for sid, t in toc.items():
        n, x = 0, t
        while x["parent_id"] and x["parent_id"] in by_id and n < 10:
            x, n = by_id[x["parent_id"]], n + 1
        out[sid] = n
    return out


def cuts(pages: list[dict], toc: dict[int, dict], entry_root) -> list[tuple[int, int, str, str, str, int]]:
    """(page index, offset in the body, kind, place, root letters, toc id) at each contents title."""
    depth = depths(toc)
    out = []
    roots: Counter = Counter()
    heads: Counter = Counter()
    for i, p in enumerate(pages):
        for m in TITLE.finditer(p["body"]):
            tid = int(m[1])
            t = toc.get(tid)
            root = entry_root(t["title_text"], depth[tid]) if t else None
            if root:
                key = bw(root)
                roots[key] += 1
                place = key + (f"-{roots[key]}" if roots[key] > 1 else "")
                out.append((i, m.start(), "entry", place, root, tid))
            else:
                heads[label(p)] += 1
                n = heads[label(p)]
                out.append((i, m.start(), "head", f"head:{label(p)}" + (f"-{n}" if n > 1 else ""), "", tid))
    return out


def segments(pages: list[dict], cs: list[tuple]) -> list[tuple[str, int, str]]:
    """(place, page index where it starts, text). Each page's text is its marker and its body (CR as
    LF); a cut at a page's start takes the page's marker with it."""
    full = [marker(p) + p["body"].replace("\r", "\n") for p in pages]
    starts = [(0, 0, "intro", "intro")] if not cs or (cs[0][0], cs[0][1]) != (0, 0) else []
    cs = starts + [c[:4] for c in cs]

    def pos(i: int, off: int) -> int:
        return 0 if off == 0 else len(marker(pages[i])) + len(pages[i]["body"][:off].replace("\r", "\n"))

    out = []
    for k, (i, off, _kind, place) in enumerate(cs):
        j, off2 = (cs[k + 1][0], cs[k + 1][1]) if k + 1 < len(cs) else (len(pages) - 1, None)
        end = None if off2 is None else pos(j, off2)
        text = full[i][pos(i, off):end] if i == j else full[i][pos(i, off):] + "".join(full[i + 1:j]) + full[j][:end]
        out.append((place, i, text))
    return out


def prove(pages: list[dict], files: list[tuple[str, str]], editor_files: list[tuple[str, str]]) -> list[str]:
    """Problems, if the files do not give the pages back."""
    errors = []
    records = [r for _, content in files for r in read_records(content)]
    text = "".join(t for _, t in records)
    if PAGE_MARK.sub("", text) != "".join(p["body"].replace("\r", "\n") for p in pages):
        errors.append("the records without the page markers are not the pages' text")
    if PAGE_MARK.findall(text) != [marker(p) for p in pages]:
        errors.append("the page markers are not the pages in order")
    places = [pl for pl, _ in records]
    if len(set(places)) != len(places):
        errors.append("a place is used twice")
    ed = [r for _, content in editor_files for r in read_records(content)]
    want = [(f"editor:{label(p)}", p["footnotes"].replace("\r", "\n"))
            for p in pages if (p.get("footnotes") or "").strip()]
    if ed != want:
        errors.append("the editor records are not the pages' footnotes")
    for name, content in files + editor_files:
        if write_records(read_records(content)) != content:
            errors.append(f"{name}: reading and writing again does not give the same text")
    return errors


def last_page(text: str, first: str) -> str:
    marks = PAGE_MARK.findall(text)
    return marks[-1][9:-3] if marks else first


def vowel_ratio(bodies: list[str]) -> float:
    t = "".join(bodies)
    return round(100 * len(VOWEL.findall(t)) / max(len(LETTER.findall(t)), 1), 1)


# ---------------------------------------------------------------- the import

def pinned(work: Work, errors: list[str]) -> dict:
    """The copy's files, each checked against the sha256 the download manifest recorded."""
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entry = m["copies"][work.manifest]
    files = []
    for f in entry["files"]:
        if not f["path"].endswith(("pages.jsonl", "toc.jsonl")):
            continue
        ok = hashlib.sha256((DICT_RAW / f["path"]).read_bytes()).hexdigest() == f["sha256"]
        if not ok:
            errors.append(f"{f['path']}: not the file the manifest pinned")
        files.append({"path": f"data/raw/dictionaries/{f['path']}", "sha256": f["sha256"], "checked": ok})
    return {"dataset": m["hf_dataset"], "revision": m["hf_revision"], "files": files}


def load(work: Work) -> tuple[list[dict], int, dict[int, dict]]:
    raw = [json.loads(x) for x in open(work.raw / "pages.jsonl", encoding="utf-8") if x.strip()]
    ps = sorted(raw, key=lambda p: p["page_id"])
    kept = [p for p in ps if (p.get("body") or "").strip()]
    toc = {t["shamela_title_id"]: t for t in (json.loads(x) for x in open(work.raw / "toc.jsonl", encoding="utf-8"))}
    return kept, len(ps) - len(kept), toc


def build(work: Work, pages: list[dict], toc: dict[int, dict]) -> tuple[dict[str, list], dict[str, list], list, list]:
    """The text files (name -> records), the editor files, entries.csv's rows and pages.csv's rows."""
    cs = cuts(pages, toc, work.entry_root)
    segs = segments(pages, cs)
    info = {c[3]: c for c in cs}
    texts: dict[str, list] = {}
    rows = []
    for seq, (place, i, text) in enumerate(segs, 1):
        p = pages[i]
        name = f"text-{int(vol(p)):02d}.md"
        texts.setdefault(name, []).append((place, text))
        c = info.get(place)
        last = last_page(text, label(p))
        t = toc.get(c[5]) if c else None
        rows.append({"seq": seq, "key": f"{work.key}:{place}", "place": place, "kind": c[2] if c else "intro",
                     "title_bw": bw(t["title_text"]) if t else "", "root_bw": bw(c[4]) if c else "",
                     "vol": vol(p), "page": p["page_num"], "last_vol": last.split(":")[0],
                     "last_page": last.split(":")[1], "file": name, "toc_id": c[5] if c else "", "text_in": ""})
    # A title the copy sets just before another one (its own text then follows the other title) is a
    # record with no text of its own (under BARE letters besides its title): its text is in the next
    # record that has some.
    bare = [len(LETTER.findall(PAGE_MARK.sub("", TITLE_SPAN.sub("", text)))) < BARE for _, _, text in segs]
    for n, row in enumerate(rows):
        if row["kind"] == "entry" and bare[n]:
            k = next((m for m in range(n + 1, len(rows)) if not bare[m]), None)
            row["text_in"] = rows[k]["place"] if k is not None else ""
    editors: dict[str, list] = {}
    for p in pages:
        if (p.get("footnotes") or "").strip():
            editors.setdefault(f"editor-{int(vol(p)):02d}.md", []).append(
                (f"editor:{label(p)}", p["footnotes"].replace("\r", "\n")))
    page_rows = []
    for seq, p in enumerate(pages, 1):
        n = len(LETTER.findall(p["body"]))
        page_rows.append({"seq": seq, "vol": vol(p), "page": p["page_num"], "letters": n,
                          "vowel_marks": round(100 * len(VOWEL.findall(p["body"])) / n, 1) if n else 0,
                          "footnotes": int(bool((p.get("footnotes") or "").strip()))})
    return texts, editors, rows, page_rows


def run(work: Work, replace: bool = False, out_dir: Path | None = None) -> dict:
    errors: list[str] = []
    pins = pinned(work, errors)
    pages, empty, toc = load(work)
    texts, editors, rows, page_rows = build(work, pages, toc)
    out_dir = out_dir or work.text_dir()
    counts: Counter = Counter()
    texts = dict_text.with_corrections(out_dir, texts, replace, counts)
    edition = {
        "edition": work.edition,
        "text": "Each page as its copy has it, character for character; Shamela's line break (CR) as LF. Added: page "
                "markers and record headings. Each record starts where one of the copy's contents titles starts. "
                "Each entry: entries.csv; each page: pages.csv.",
        "copies": {"shamela4": {**work.copy, **pins, "pages_used": len(pages),
                                "vowel_marks_per_100_letters": vowel_ratio([p["body"] for p in pages])}},
    } | work.extra
    contents = {name: write_records(recs).encode("utf-8") for name, recs in {**texts, **editors}.items()}
    contents["entries.csv"] = dict_text.csv_bytes(FIELDS, rows)
    contents["pages.csv"] = dict_text.csv_bytes(PAGE_FIELDS, page_rows)
    contents["edition.json"] = (json.dumps(edition, indent=1, ensure_ascii=True) + "\n").encode("utf-8")

    def back(names):
        return [(nm, contents[nm].decode("utf-8")) for nm in sorted(names)]
    if not counts.get("corrections: passages corrected by the user"):
        errors += prove(pages, back(texts), back(editors))
    if errors:
        written = "not written: errors"
    else:
        written = dict_text.write_files(out_dir, contents, replace, OWN_FILES)
        dict_text.start_corrections(out_dir)
    entries = [r for r in rows if r["kind"] == "entry"]
    roots = Counter(r["root_bw"] for r in entries)
    return {
        "script": work.script, "edition": work.edition, "written": written, "out_dir": out_dir.as_posix(),
        "pages": len(pages) + empty, "pages_empty": empty, "pages_with_text": len(pages),
        "titles": len(toc), "records": len(rows), "records_by_kind": dict(Counter(r["kind"] for r in rows)),
        "entries": len(entries), "distinct_roots": len(roots),
        "entries_text_in_another": [(r["place"], r["text_in"]) for r in entries if r["text_in"]],
        "repeated_roots": sorted((k, n) for k, n in roots.items() if n > 1),
        "entries_by_letters": dict(sorted(Counter(len(k) for k in roots).items())),
        "heads": [(r["place"], r["title_bw"]) for r in rows if r["kind"] == "head"],
        "editor_records": sum(len(v) for v in editors.values()),
        "bytes": {nm: len(b) for nm, b in sorted(contents.items())},
        "cr_written_as_lf": sum(p["body"].count("\r") for p in pages),
        "corrections": dict(counts), "errors": errors,
    }


def write_report(r: dict, path: Path) -> None:
    e = r["edition"]
    L = [f"# {e['title']}: entries of the {e['publisher']} edition ({e['book']}:{e['id']})", "",
         f"Script `{r['script']}`. Counts and keys (Buckwalter) only, never text.", "",
         f"- written: {r['written']} ({r['out_dir']})",
         f"- pages: {r['pages']} ({r['pages_with_text']} with text, {r['pages_empty']} empty)",
         f"- contents titles: {r['titles']}; records: {r['records']} {r['records_by_kind']}",
         f"- entries: {r['entries']}, distinct roots {r['distinct_roots']}, by letters {r['entries_by_letters']}",
         f"- entries whose record holds only the title ({len(r['entries_text_in_another'])}), with the record "
         f"their text is in: {r['entries_text_in_another']}",
         f"- repeated roots ({len(r['repeated_roots'])}): {r['repeated_roots'][:40]}",
         f"- editor records: {r['editor_records']}; CR written as LF: {r['cr_written_as_lf']}",
         f"- corrections: {r['corrections']}",
         f"- errors: {r['errors'] or 'none'}", "", "## Headings (not entries)", ""]
    L += [f"- {pl} `{t}`" for pl, t in r["heads"]]
    L += ["", "## Files", ""] + [f"- {n}: {b:,} bytes" for n, b in r["bytes"].items()]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(r, indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
