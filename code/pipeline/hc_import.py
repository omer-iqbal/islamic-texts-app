"""hc_import - One hadith commentary copy cut into complete records, written to data/text/.

The user's decisions (2026-12-19, code/docs/hadith-commentaries.md):
  - one complete record per hadith, never pieces joined back;
  - import everything the source holds, and nothing it does not: no guessed markup. The Shamela
    copies mark no isnad, matn or printed hadith, so none is marked;
  - the editors' footnotes come in, recorded as the editor's;
  - the print's volume and page come in, because the source has them.

What a Shamela 4 page holds (pages.jsonl): its volume (part) and page (page_num); its text
(body: HTML whose only tags are the copy's headings, <span data-type='title' id=toc-N>, and rare
pictures); the editor's footnotes of the page (footnotes), each marked in the body as "(" + U+00AC
+ "N)". Pages with an empty body are skipped (counted).

Records, each cut at the start of a line:
    <n>             a hadith record: from the line of the copy's number n (hc_link's records), or
                    from the line where the hadith's text starts when the print sets it first
    <n>-<m>         two hadith records of consecutive numbers that start on one line: one record
    matn:<n>        the text of hadith <n> where the print gives it apart from the commentary on it (the
                    shortlist's layout "apart", hc_setout.py): <n> is then the commentary, and the app shows
                    the two together
    text:<n>        a hadith the copy prints without a number of ours, found by its text (hc_link)
    head:<v>:<p>    one of the copy's own headings (its title tag), up to the next record;
                    head:<v>:<p>-2, -3 when a page has several
    vol:<v>         a volume's opening, from its first line to its first record, when no record
                    starts there
    editor:<v>:<p>  the editor's footnotes of one page, as Shamela gives them

Added, and nothing else: <page n="V:P"/> where each page starts, and the record headings. Shamela's
line break (CR) is written as LF. The script proves, by reading its files back, that the records
with the page markers removed give the pages' text in order, character for character, and that
the editor records give the footnotes; it stops if not.

File format: blocks "## <place>" + blank line + the record's text + newline, separated by a blank
line; reading a file and writing it again gives the same bytes (checked).

Keys (the user, 2026-12-21): book:edition:place, e.g. fath-al-bari:salafiyya-1380:52. The
shortlist's "key" column gives book:edition (set once, when the user says yes to importing the
work; permanent). The folder is data/text/hadith-commentary/<book>/<edition>/.

data/text/ is the text once written: the user may correct it to match the print. So a run that
would write anything different from what the folder holds stops, unless --replace is given (only
after the user's yes). A run that would write the same bytes changes nothing.

Usage (from the project root, after hc_link.py's inputs exist)
    python code/pipeline/hc_import.py --copy shamela4-1455 [--replace]

Writes (tracked by Git: data/text/ is the text)
    data/text/hadith-commentary/<book>/<edition>/vol-NN.md, vol-NN-editor.md, links.csv
    data/text/hadith-commentary/editions.csv      one row per edition (hc_db.py reads it)
    output/reports/hc_import-<book>-<edition>.md, .json   counts and places only, never text
Then hc_db.py copies the folder into the database.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402
from hc_check import NUMBER_AT_START, OUT_DIR, TAG, WORK_COLLECTIONS, grams, load_copy  # noqa: E402
from hc_download import COPIES_CSV, MANIFEST, read_copies  # noqa: E402
from hc_link import RANK as RANK_LINK  # noqa: E402
from hc_link import SHORTLIST, apart, first_page_ids, link_against, text_from  # noqa: E402
from hc_place import Placing, copy_tokens, tokens_of, trusted_scheme  # noqa: E402

# 0.5 (2026-12-24, the user's yes): the shortlist's numbers_from; Ibn Raslan's hadith 1-437 were taken from a
# numbered list in the editors' introduction.
# 0.6 (the same day, the user's yes): the layout "apart": Ibn Raslan's commentary starts at its own number, and
# the hadith's text, given before it with the chapter's others, is a record of its own (matn:<n>).
VERSION = "0.6"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "hadith-commentary"
KEY = re.compile(r"^[a-z][a-z0-9-]*:[a-z][a-z0-9-]*$")      # book:edition
EDITION_FIELDS = ["edition_id", "work", "edition", "collection", "title", "author", "print", "source", "shamela_id",
                  "pages_sha256", "left_out"]
TITLE = re.compile(r"<span data-type=['\"]title['\"]")
PAGE_MARK = re.compile(r'<page n="[^"<>]*"/>')
HEAD = re.compile(r"^## (\S+)\n\n", re.M)
FOOT_MARK = re.compile("\\(" + chr(0xAC) + "[0-9" + chr(0x660) + "-" + chr(0x669) + "]+\\)")
LINK_FIELDS = ["place", "hadith_key", "last_hadith_key", "number", "linked_by", "other_hadith_key",
               "vol", "page", "file", "merged_into"]
OWN_FILES = re.compile(r"^(vol-[a-z0-9]+(-editor)?\.md|links\.csv)$")     # the files this script writes
RANK = {"hadith": 0, "head": 1, "volume": 2}     # two cuts on one line: the hadith record keeps it


# ---------------------------------------------------------------- pages (tested)

def text_pages(pages: list[dict]) -> tuple[list[dict], int]:
    """The pages with text, in print order (Shamela 4's page_id), and how many were empty."""
    ps = sorted(pages, key=lambda p: p["page_id"])
    kept = [p for p in ps if (p.get("body") or "").strip()]
    return kept, len(ps) - len(kept)


def marker(p: dict) -> str:
    return f'<page n="{p["part"]}:{p["page_num"]}"/>'


def page_lines(pages: list[dict]) -> list[tuple[str, int, int, int]]:
    """(line, page_id, page index, offset of the line in the body), as hc_check.shamela_lines
    reads them: split on CR or LF, tags dropped, stripped, empty lines left out."""
    out = []
    for i, p in enumerate(pages):
        for m in re.finditer(r"[^\r\n]+", p["body"]):
            line = TAG.sub("", m[0]).strip()
            if line:
                out.append((line, p["page_id"], i, m.start()))
    return out


def heading_cuts(pages: list[dict]) -> list[tuple[int, int, str, str]]:
    """(page index, line offset, kind, place) for each of the copy's own heading tags, numbered -2, -3
    within one printed page (a copy may split a printed page into several of its pages)."""
    out = []
    seen: Counter = Counter()
    for i, p in enumerate(pages):
        for m in TITLE.finditer(p["body"]):
            off = max(p["body"].rfind("\r", 0, m.start()), p["body"].rfind("\n", 0, m.start())) + 1
            seen[(p["part"], p["page_num"])] += 1
            n = seen[(p["part"], p["page_num"])]
            out.append((i, off, "head", f"head:{p['part']}:{p['page_num']}" + (f"-{n}" if n > 1 else "")))
    return out


def volume_cuts(pages: list[dict]) -> list[tuple[int, int, str, str]]:
    """(page index, 0, 'volume', 'vol:<v>') at the first page of each volume."""
    return [(i, 0, "volume", f"vol:{p['part']}") for i, p in enumerate(pages)
            if i == 0 or p["part"] != pages[i - 1]["part"]]


def ranges(cuts: list[tuple[int, int, str, str]], merged: dict[str, str],
           links: dict[str, dict]) -> tuple[list[tuple[int, int, str, str]], dict[str, str]]:
    """A hadith record merged into the one before it, its number the next one, makes that record a
    range '<n>-<m>' (as the doc's '120-123'); links are updated in place. Other merges stay."""
    rename, members = {}, {}
    for drop, keep in merged.items():
        top = rename.get(keep, keep)
        last = top.split("-")[-1]
        if drop.isdigit() and last.isdigit() and int(drop) == int(last) + 1 and keep in links:
            first = top.split("-")[0]
            rename[keep] = f"{first}-{drop}"
            members.setdefault(keep, []).append(drop)    # only the range's own hadith, never a heading
    out_cuts = [(i, off, kind, rename.get(pl, pl)) for i, off, kind, pl in cuts]
    for keep, new in rename.items():
        lk = links.pop(keep)
        drops = members[keep]
        group = [lk] + [links[d] for d in drops]
        worst = min([g["linked_by"] for g in group], key=lambda o: RANK_LINK[o])
        # a conflict anywhere in the range names the hadith its text is: keep that one's
        other = next((g["other_hadith_key"] for g in group if g["linked_by"] == "conflict"), "")
        links[new] = {**lk, "place": new, "last_hadith_key": links[drops[-1]]["hadith_key"],
                      "number": ", ".join(g["number"] for g in group),
                      "linked_by": worst, "other_hadith_key": other if worst == "conflict" else ""}
    new_merged = {d: rename.get(k, k) for d, k in merged.items()}
    return out_cuts, new_merged


def merge_cuts(cuts: list[tuple[int, int, str, str]]) -> tuple[list[tuple[int, int, str, str]], dict[str, str]]:
    """Cuts in print order, one per line: on a shared line the hadith record keeps it (a heading
    and then the first record of a pair). Returns the cuts and {dropped place: the place kept}."""
    best: dict[tuple[int, int], tuple[int, int, str, str]] = {}
    merged = {}
    for c in cuts:
        k = (c[0], c[1])
        if k not in best:
            best[k] = c
            continue
        keep, drop = (best[k], c) if RANK[best[k][2]] <= RANK[c[2]] else (c, best[k])
        best[k] = keep
        if drop[2] != "volume":           # a volume that opens with a record needs no record of its own
            merged[drop[3]] = keep[3]
    return [best[k] for k in sorted(best)], merged


def segments(pages: list[dict], cuts: list[tuple[int, int, str, str]]) -> list[tuple[str, int, str]]:
    """(place, page index where it starts, text) for each record. Each page's text is its marker
    and its body (CR as LF); a cut at a page's first line takes the page's marker with it."""
    full = [marker(p) + p["body"].replace("\r", "\n") for p in pages]
    starts = [(0, 0, "intro", "intro")] if not cuts or (cuts[0][0], cuts[0][1]) != (0, 0) else []
    cs = starts + cuts

    def pos(i: int, off: int) -> int:
        return 0 if off == 0 else len(marker(pages[i])) + off

    out = []
    for k, (i, off, _kind, place) in enumerate(cs):
        j, off2 = (cs[k + 1][0], cs[k + 1][1]) if k + 1 < len(cs) else (len(pages) - 1, None)
        if i == j:
            text = full[i][pos(i, off):None if off2 is None else pos(j, off2)]
        else:
            text = full[i][pos(i, off):] + "".join(full[i + 1:j]) + full[j][:None if off2 is None else pos(j, off2)]
        out.append((place, i, text))
    return out


# ---------------------------------------------------------------- files (tested)

def write_records(records: list[tuple[str, str]]) -> str:
    return "\n".join(f"## {place}\n\n{text}\n" for place, text in records)


def read_records(content: str) -> list[tuple[str, str]]:
    ms = list(HEAD.finditer(content))
    if not ms or ms[0].start() != 0:
        raise ValueError("a file must start with a heading")
    out = []
    for n, m in enumerate(ms):
        end = ms[n + 1].start() if n + 1 < len(ms) else len(content)
        tail = "\n\n" if n + 1 < len(ms) else "\n"
        chunk = content[m.end():end]
        if not chunk.endswith(tail):
            raise ValueError(f"{m[1]}: the record does not end as the format says")
        out.append((m[1], chunk[:-len(tail)]))
    return out


def vol_label(part: str, order: int) -> str:
    return f"vol-{int(part):02d}" if part.isdigit() else f"vol-p{order:02d}"


def prove(pages: list[dict], files: list[tuple[str, str]], editor_files: list[tuple[str, str]]) -> list[str]:
    """Problems, if the files do not give back the pages: the records in file order with the page
    markers removed equal the bodies (CR as LF); the markers are the pages in order; the editor
    records equal the footnotes."""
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
    want = [(f"editor:{p['part']}:{p['page_num']}", p["footnotes"].replace("\r", "\n"))
            for p in pages if (p.get("footnotes") or "").strip()]
    if ed != want:
        errors.append("the editor records are not the pages' footnotes")
    for name, content in files + editor_files:
        if write_records(read_records(content)) != content:
            errors.append(f"{name}: reading and writing again does not give the same text")
    return errors


def edition_dir(key: str) -> Path:
    if not KEY.match(key):
        raise SystemExit(f"{key!r}: the shortlist's key must be book:edition (lower case, digits, hyphens)")
    book, edition = key.split(":")
    return TEXT_DIR / book / edition


def rel(path: Path) -> str:
    return path.relative_to(PROJECT_ROOT).as_posix() if path.is_relative_to(PROJECT_ROOT) else path.as_posix()


def write_folder(out_dir: Path, contents: dict[str, bytes], replace: bool) -> str:
    """Write the edition's files: 'unchanged' if the folder already holds exactly these bytes,
    'written' otherwise. Stops if the folder holds anything else and replace is False: it is the
    text, and may hold the user's corrections. Only this script's files count (OWN_FILES): others
    in the folder, such as hc_chapters.py's chapters.csv, are left as they are."""
    old = {p.name: p.read_bytes() for p in out_dir.glob("*") if OWN_FILES.match(p.name)} if out_dir.exists() else {}
    if old == contents:
        return "unchanged"
    if old and not replace:
        raise SystemExit(f"{rel(out_dir)} holds a different text (it may have the "
                         "user's corrections): nothing written. Run with --replace only after the user's yes.")
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in sorted(old.keys() - contents.keys()):
        (out_dir / name).unlink()
    for name, b in contents.items():
        (out_dir / name).write_bytes(b)
    return "written"


def update_editions(path: Path, row: dict) -> None:
    """Put the edition's row in editions.csv (rows sorted by edition_id); others are kept."""
    rows = list(csv.DictReader(io.StringIO(path.read_bytes().decode("utf-8")))) if path.exists() else []
    rows = sorted([r for r in rows if r["edition_id"] != row["edition_id"]] + [row], key=lambda r: r["edition_id"])
    out = io.StringIO()
    w = csv.DictWriter(out, EDITION_FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_bytes() != out.getvalue().encode("utf-8"):
        path.write_bytes(out.getvalue().encode("utf-8"))


def csv_bytes(fields: list[str], rows: list[dict]) -> bytes:
    out = io.StringIO()
    w = csv.DictWriter(out, fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


# ---------------------------------------------------------------- one copy

def hadith_cuts(pages, lines, records, starts, matns=()):
    """(page index, line offset, 'hadith', place) and the link row of each hc_link record, and of each hadith's
    text that stands apart (hc_setout's matns). A record that starts where a chapter's hadith end takes the
    line without a word before it ("* * *")."""
    tok_start, n = [], 0
    for line, *_ in lines:
        tok_start.append(n)
        n += len(tokens_of(line))

    def line_of(t: int) -> int:
        return bisect.bisect_right(tok_start, t) - 1

    printed = {}
    for t, num in starts:
        line = lines[line_of(t)][0]
        for rx in NUMBER_AT_START:
            m = rx.match(line)
            if m:
                printed.setdefault(num, []).append((t, m[1]))
                break
    cuts, links = [], {}
    for m in matns:
        _line, _pid, i, off = lines[line_of(m["start"])]
        place = f"matn:{m['number']}"
        cuts.append((i, off, "hadith", place))
        near = min(printed.get(m["number"], []), key=lambda x: abs(x[0] - m["start"]), default=(0, str(m["number"])))
        links[place] = {"place": place, "hadith_key": m["keys"][0], "last_hadith_key": "", "number": near[1],
                        "linked_by": "matn", "other_hadith_key": ""}
    for r in records:
        li = line_of(r["start"])
        while r.get("after_text") and li and not tokens_of(lines[li - 1][0]):
            li -= 1
        _line, _pid, i, off = lines[li]
        if r["numbered"]:
            cands = sorted(printed.get(r["number"], []), key=lambda x: (x[0] < r["start"], abs(x[0] - r["start"])))
            number = cands[0][1] if cands else str(r["number"])
            place = str(r["number"])
        else:
            number = ""
            place = "text:" + r["keys"][0].split(":", 1)[1]
        cuts.append((i, off, "hadith", place))
        links[place] = {"place": place, "hadith_key": r["keys"][0],
                        "last_hadith_key": r["keys"][-1] if len(r["keys"]) > 1 else "", "number": number,
                        "linked_by": r["outcome"],
                        "other_hadith_key": (r.get("other_key") or "") if r["outcome"] == "conflict" else ""}
    return cuts, links, n


def import_copy(row: dict, short: dict, ours: Placing, checks: dict, replace: bool = False) -> dict:
    if row["source"] != "shamela4":
        raise SystemExit(f"{row['copy']}: only Shamela 4 copies for now")
    cols = WORK_COLLECTIONS.get(row["collection"], (row["collection"],))
    if len(cols) != 1:
        raise SystemExit(f"{row['copy']}: a work over several collections is not in the trial")
    c = cols[0]
    base = OUT_DIR / f"shamela4/{int(row['ref'])}"
    pages_bytes = (base / "pages.jsonl").read_bytes()
    raw = [json.loads(x) for x in pages_bytes.decode("utf-8").splitlines() if x.strip()]
    pages, empty = text_pages(raw)
    lines = page_lines(pages)
    copy_lines, _ = load_copy(row, {"files": []})
    if [(ln, pid) for ln, pid, _, _ in lines] != copy_lines:
        raise SystemExit("the lines read here are not hc_link's lines")
    folded, flags, token_pages, starts = copy_tokens(copy_lines)
    begin = text_from(token_pages, first_page_ids({p["page_id"]: (str(p["part"]), str(p["page_num"])) for p in pages}),
                      short.get("numbers_from") or "")
    scheme = trusted_scheme((checks.get(row["copy"]) or {}).get(c))
    gs = grams(folded)
    own, matns = apart(short.get("layout") or "", c, copy_lines, folded, flags, gs, scheme, ours, begin)
    _res, records = link_against(c, folded, flags, gs, starts, scheme, ours, begin, own)
    hcuts, links, n_tokens = hadith_cuts(pages, lines, records, starts, matns)
    if n_tokens != len(folded):
        raise SystemExit("token count differs from hc_link's")
    cuts, merged = merge_cuts(hcuts + heading_cuts(pages) + volume_cuts(pages))
    cuts, merged = ranges(cuts, merged, links)
    segs = segments(pages, cuts)

    eid = short["key"]
    out_dir = edition_dir(eid)
    order = {}
    for p in pages:
        order.setdefault(p["part"], len(order))
    by_file: dict[str, list[tuple[str, str]]] = {}
    link_rows = []
    for place, i, text in segs:
        p = pages[i]
        name = vol_label(p["part"], order[p["part"]]) + ".md"
        by_file.setdefault(name, []).append((place, text))
        lk = links.get(place) or {"place": place, "linked_by": "heading" if place.startswith("head:") else "volume"}
        link_rows.append({**{f: "" for f in LINK_FIELDS}, **lk, "vol": p["part"], "page": p["page_num"], "file": name})
    for place, kept in merged.items():
        lk = links.get(place) or {"place": place, "linked_by": "volume" if place.startswith("vol:") else "heading"}
        link_rows.append({**{f: "" for f in LINK_FIELDS}, **lk, "merged_into": kept})
    ed_files: dict[str, list[tuple[str, str]]] = {}
    for p in pages:
        if (p.get("footnotes") or "").strip():
            name = vol_label(p["part"], order[p["part"]]) + "-editor.md"
            ed_files.setdefault(name, []).append((f"editor:{p['part']}:{p['page_num']}",
                                                  p["footnotes"].replace("\r", "\n")))
    contents = {name: write_records(recs).encode("utf-8") for name, recs in {**by_file, **ed_files}.items()}
    contents["links.csv"] = csv_bytes(LINK_FIELDS, link_rows)
    written = write_folder(out_dir, contents, replace)
    parts_with_text = set(order)
    empty_parts = {p["part"] for p in raw} - parts_with_text
    update_editions(TEXT_DIR / "editions.csv", {
        "edition_id": eid, "work": eid.split(":")[0], "edition": eid.split(":")[1], "collection": c,
        "title": short["title"], "author": short["author"], "print": short["print"], "source": row["copy"],
        "shamela_id": short["shamela_id"], "pages_sha256": hashlib.sha256(pages_bytes).hexdigest(),
        "left_out": f"{empty} pages with no text in the source"
                    + (f", among them every page of {len(empty_parts)} volume(s): "
                       + ", ".join(v if v.isdigit() else "an unnumbered part" for v in sorted(empty_parts))
                       if empty_parts else "")})

    def back(names):
        return [(nm, (out_dir / nm).read_bytes().decode("utf-8")) for nm in names]
    errors = prove(pages, back(by_file), back(ed_files))
    for name, content in back({**by_file, **ed_files}):
        if read_records(content) != {**by_file, **ed_files}[name]:
            errors.append(f"{name}: does not read back as the records written")

    kinds = Counter("hadith" if lk["place"] in links and lk["linked_by"] != "matn" else lk["linked_by"]
                    for lk in link_rows if not lk["merged_into"])
    linked = Counter(lk["linked_by"] for lk in link_rows if lk["place"] in links and not lk["merged_into"])
    crossing = sum(1 for _pl, i, t in segs
                   if any(not m.startswith(f'<page n="{pages[i]["part"]}:') for m in PAGE_MARK.findall(t)))
    bodies = [p["body"] for p in pages]
    return {
        "copy": row["copy"], "edition_id": eid, "collection": c, "version": VERSION, "written": written,
        "folder": rel(out_dir),
        "pages": len(raw), "pages_empty": empty, "pages_with_text": len(pages),
        "volumes": list(order), "files": sorted(by_file), "editor_files": sorted(ed_files),
        "bytes": {nm: (out_dir / nm).stat().st_size for nm in sorted(by_file) + sorted(ed_files)},
        "records": len(segs), "records_by_kind": dict(kinds), "hadith_records_by_link": dict(linked),
        "hc_link_records": len(records), "merged": len(merged),
        "merged_kinds": dict(Counter("hadith" if pl in links else pl.split(":")[0] for pl in merged)),
        "merged_list": [(pl, kept, (links.get(pl) or {}).get("linked_by", "heading")) for pl, kept in merged.items()],
        "conflicts": [(lk["place"], lk["hadith_key"], lk["other_hadith_key"], lk["vol"], lk["page"])
                      for lk in link_rows if lk["linked_by"] == "conflict" and not lk["merged_into"]],
        "records_running_into_next_volume": crossing,
        "page_markers": len(pages), "cr_written_as_lf": sum(b.count("\r") for b in bodies),
        "empty_lines": sum(b.count("\r\r") for b in bodies),
        "heading_tags": sum(len(TITLE.findall(b)) for b in bodies),
        "editor_records": sum(len(v) for v in ed_files.values()),
        "footnote_markers_in_text": sum(len(FOOT_MARK.findall(b)) for b in bodies),
        "pictures": sum(b.count("<img") for b in bodies),
        "html_entities": dict(Counter(m for b in bodies for m in re.findall(r"&#?\w+;", b))),
        "errors": errors,
    }


def write_report(r: dict, path: Path) -> None:
    L = [f"# Hadith commentary import: {r['edition_id']} ({r['copy']})", "",
         f"Script `hc_import.py` v{r['version']}. Counts and places only, never text. "
         f"Files: `{r['folder']}/` ({r['written']}). Key of a record: `{r['edition_id']}:<place>`.", "",
         "**Proof:** " + ("passed. The records, page markers removed, give back every page's text in order, "
                          "character for character; the editor records give back every page's footnotes; "
                          "every file reads and writes back to the same bytes." if not r["errors"]
                          else "FAILED: " + "; ".join(r["errors"])), "",
         "## The source", "",
         f"- Pages: {r['pages']:,}; with text {r['pages_with_text']:,}; empty {r['pages_empty']:,} (skipped).",
         f"- Volumes with text: {', '.join(v if v.isdigit() else ascii(v) for v in r['volumes'])}.",
         f"- The copy's own heading tags: {r['heading_tags']:,}. Pictures: {r['pictures']}. "
         f"HTML entities: {r['html_entities'] or 'none'}.",
         f"- Editor footnotes: {r['editor_records']:,} pages; markers in the text: {r['footnote_markers_in_text']:,}.",
         "", "## What was added or changed (nothing else)", "",
         f"- Page markers `<page n=\"V:P\"/>`: {r['page_markers']:,}, one where each page starts.",
         f"- Record headings `## <place>`: {r['records']:,}, and {r['editor_records']:,} for the editor records.",
         f"- Line breaks: Shamela's CR written as LF, {r['cr_written_as_lf']:,} (of them {r['empty_lines']:,} "
         "make an empty line, kept).", "",
         "## Records", "",
         f"- {r['records']:,} records: " + ", ".join(f"{k} {v:,}" for k, v in sorted(r["records_by_kind"].items())) + ".",
         f"- Hadith records by link: " + ", ".join(f"{k} {v:,}" for k, v in sorted(r["hadith_records_by_link"].items())) + ".",
         f"- hc_link found {r['hc_link_records']:,} hadith records. Two records that start on the same line are "
         f"one record (cuts are at line starts): {r['merged']:,} merged ({r['merged_kinds']}).",
         f"- Records that run on into the next volume: {r['records_running_into_next_volume']}.",
         "", "### Conflicts (shown in the app, labelled)", "",
         "| Place | Its number names | Its text is | Vol. | Page |", "|---|---|---|---:|---:|"]
    L += [f"| {a} | {b} | {c} | {v} | {p} |" for a, b, c, v, p in r["conflicts"]]
    L += ["", "### Merged (the first record keeps the line)", "", "| Dropped | Kept | Its link |", "|---|---|---|"]
    L += [f"| {a} | {b} | {c} |" for a, b, c in r["merged_list"][:200]]
    if len(r["merged_list"]) > 200:
        L.append(f"| ... {len(r['merged_list']) - 200} more in links.csv | | |")
    L += ["", "## Files", "", "| File | MB |", "|---|---:|"]
    L += [f"| {nm} | {b / 1e6:.1f} |" for nm, b in r["bytes"].items()]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--copy", required=True)
    ap.add_argument("--replace", action="store_true", help="overwrite a different text in data/text (user's yes)")
    args = ap.parse_args(argv)
    shortlist = {r["copy"]: r for r in csv.DictReader(open(SHORTLIST, encoding="utf-8"))}
    if args.copy not in shortlist:
        raise SystemExit(f"{args.copy}: not on the shortlist")
    row = next(r for r in read_copies(COPIES_CSV) if r["copy"] == args.copy)
    json.loads(MANIFEST.read_text(encoding="utf-8"))  # the download is recorded
    checks = {c["copy"]: c.get("collections", {}) for c in
              json.loads((REPORTS_DIR / "hadith-commentaries-check.json").read_text(encoding="utf-8"))["copies"]}
    if not shortlist[args.copy].get("key"):
        raise SystemExit(f"{args.copy}: the shortlist gives no key (book:edition) yet: the user decides it")
    r = import_copy(row, shortlist[args.copy], Placing(CONTENT_DB), checks, args.replace)
    stem = "hc_import-" + r["edition_id"].replace(":", "-")
    path = REPORTS_DIR / f"{stem}.md"
    write_report(r, path)
    (REPORTS_DIR / f"{stem}.json").write_text(json.dumps(r, indent=1, ensure_ascii=True),
                                                                   encoding="utf-8")
    print(f"{r['copy']}: {r['records']:,} records, {r['editor_records']:,} editor records, "
          f"merged {r['merged']}, errors {len(r['errors'])}; {r['folder']} {r['written']}; "
          f"report {path.relative_to(PROJECT_ROOT).as_posix()}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
