"""hadith_copy - a hadith print's Shamela 4 copy, as it is, written to data/text/hadith (the user, 2026-12-23).

The user's decisions (omer-Iqbal, 2026-12-23; code/docs/hadith-sources.md):
  - Musnad al-Imam Ahmad ibn Hanbal, Mu'assasat al-Risala 1421 (ed. al-Arna'ut and others):
    musnad-ahmad-ibn-hanbal:al-risala-1421, keys musnad-ahmad:N;
  - Musnad al-Darimi (Sunan al-Darimi), Dar al-Mughni (ed. Husayn Salim Asad al-Darani):
    sunan-al-darimi:dar-al-mughni-1421, keys sunan-darimi:N;
  - the base of each is Shamela 4's copy (books 6193 and 5869), "if we can keep the editor notes
    separate": the editor's notes go in files of their own.
And (omer-Iqbal, 2026-12-25): the seven (Bukhari, Muslim, the four Sunan, Malik) are shown from Shamela 4's copy
of the print we have, written beside the OpenITI copy, which stays as it is: data/text/hadith/<collection>/
<print>/shamela4/. Their copies have one record per hadith, with the page it starts on, the print's page turns
inside it (U+2997 N U+2998) and the editors' footnotes; Bukhari and al-Nasa'i have a part named in words (the
introduction), written as volume 0, its name in copy.json.

What a Shamela 4 record holds (pages.jsonl): part (the volume), page_num (the print's page), body (lines
separated by CR; Shamela's own markup, kept: <span data-type="title" ...> titles, and in al-Darimi the print's
page turns inside the text, U+2997 N U+2998), footnotes (Ahmad: al-Arna'ut's notes of the page, which the
body cites "(N)"). The records are read in Shamela's page order (shamela_page_id): the file's order is not
the book's. Ahmad's copy has one record per printed page; al-Darimi's one per hadith, each with the page it
starts on.

Written, for each volume VV of the print, in data/text/hadith/<folder>/<print>/:
    vol-VV.md         every record of the volume, in order: a line <page n="V:P"/> (the record's volume and
                      page; <page n="V"/> for a record without a page), then the record's body. In al-Darimi
                      each of the editor's notes, a line that starts <span data-type="title">[ta'liq
                      al-muhaqqiq]</span>, is the line <note n="K"/> (K counts the notes from 1).
    vol-VV-editor.md  the editor's notes, each a block of lines: <note page="V:P">, the page's footnotes,
                      </note> (Ahmad); <note n="K">, the note's line, </note> (al-Darimi).
    toc.csv           Shamela's table of contents (toc.jsonl) as structure: id (the text's title tag
                      id=toc-N), parent, page (V:P), and the title only for an entry the text has no tag for.
    copy.json         the copy (pinned: the download's revision and SHA-256), what was added, counts: no text,
                      so it is the one file a run rewrites when it finds otherwise.

Added, and nothing else: the <page> lines, the <note n="K"/> lines where al-Darimi's notes stood, and the
editor files' <note> lines. Shamela's line break (CR) is written as LF. The script proves, by reading its
files back, that they give every record's body and footnotes character for character, in order, each with
its volume and page, and that the download is the one the manifest pinned; it stops if not.

data/text/ is the text once written: a run that would write anything different stops, unless --replace is
given (only after the user's yes). A run that would write the same bytes changes nothing.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/hadith_copy.py [--replace]
Writes output/reports/hadith_copy.md (counts only, never text).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW_DIR, REPORTS_DIR  # noqa: E402
import hadith_text as ht  # noqa: E402

VERSION = "0.3"
MANIFEST = RAW_DIR / "hadith" / "manifest-musnad-ahmad-sunan-darimi.json"
SEVEN_MANIFEST = "manifest-seven-shamela4.json"
# collection -> where its print goes and which copy it comes from (the user, 2026-12-23). The seven
# (the user, 2026-12-25): Shamela 4's copy of the print we have, beside the OpenITI copy, which stays as
# it is: in the print's folder, under shamela4/ ("sub").
COPIES = {
    "musnad-ahmad": {"folder": "musnad-ahmad-ibn-hanbal", "print": "al-risala-1421", "shamela4": "6193",
                     "notes": "footnotes"},
    "sunan-darimi": {"folder": "sunan-al-darimi", "print": "dar-al-mughni-1421", "shamela4": "5869",
                     "notes": "lines"},
    **{coll: {"folder": coll, "print": ht.PRINTS[coll], "shamela4": sid, "notes": "footnotes", "sub": "shamela4",
              "manifest": SEVEN_MANIFEST}
       for coll, sid in (("bukhari", "1458"), ("muslim", "1481"), ("abudawud", "1480"), ("tirmidhi", "1279"),
                         ("nasai", "797"), ("ibnmajah", "1095"), ("malik", "1468"))},
}
TALIQ = "\u062a\u0639\u0644\u064a\u0642 \u0627\u0644\u0645\u062d\u0642\u0642"    # ta'liq al-muhaqqiq
NOTE_LINE = re.compile(r'<span data-type="title">\[' + TALIQ + r"\]</span>")
PAGE_LINE = re.compile(r'<page n="(\d+)(?::(\d+))?"/>')
NOTE_MARK = re.compile(r'<note n="(\d+)"/>')
OPEN = re.compile(r'<note (page|n)="([0-9:-]+)">')
OWN = re.compile(r"vol-\d\d(-editor)?\.md|copy\.json|toc\.csv")
TITLE_ID = re.compile(r"""<span data-type=['"]title['"] id=toc-(\d+)>""")
TOC_COLUMNS = ["id", "parent", "page", "title"]
OURS = re.compile(r"</?(page|note|hadith|chapter|book)[\s>/]")


OUR_TAG = re.compile(r"</?(hadith|chapter|book)(\s[^<>]*)?>")


def strip_copy(text: str) -> str:
    """A copy's file without our hadith tags (hadith_copy_tags.py): lines that are only tags go, and tags
    inside a line; the file as written here is left."""
    lines = [x for x in text.split("\n") if not (x and not OUR_TAG.sub("", x))]
    return OUR_TAG.sub("", "\n".join(lines))


class CopyError(SystemExit):
    """The copy, or what data/text holds, is not what this script expects: nothing written."""


def print_dir(coll: str, root: Path = ht.HADITH_DIR) -> Path:
    c = COPIES[coll]
    d = root / c["folder"] / c["print"]
    return d / c["sub"] if c.get("sub") else d


def source(coll: str, raw: Path = RAW_DIR) -> Path:
    return raw / "hadith" / "shamela4" / COPIES[coll]["shamela4"] / "pages.jsonl"


def read_records(path: Path) -> list[dict]:
    """The copy's records in the book's order (shamela_page_id)."""
    recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    recs.sort(key=lambda r: r["shamela_page_id"])
    for r in recs:
        for k in ("body", "footnotes"):
            if "\n" in (r.get(k) or "") or OURS.search(r.get(k) or ""):
                raise CopyError(f"hadith_copy: record {r['shamela_page_id']}: its {k} holds a line feed or text "
                                "like one of our tags; nothing written.")
    return recs


def volumes(coll: str, recs: list[dict]) -> dict[str, int]:
    """Each part of the copy -> its volume: a numbered part is its number; one part named in words (Bukhari's
    and al-Nasa'i's introduction, al-muqaddima) is volume 0, its name kept in copy.json."""
    out = {p: int(p) for p in {r["part"] for r in recs} if str(p).isdigit()}
    named = sorted({r["part"] for r in recs} - set(out))
    if len(named) > 1 or (named and 0 in out.values()):
        raise CopyError(f"hadith_copy: {coll}: {len(named)} parts named in words; nothing written.")
    out.update({p: 0 for p in named})
    return out


def marker(r: dict, vols: dict[str, int] | None = None) -> str:
    v = vols[r["part"]] if vols is not None else int(r["part"])
    return f'<page n="{v}"/>' if r["page_num"] is None else f'<page n="{v}:{r["page_num"]}"/>'


def lf(s: str | None) -> str:
    return (s or "").replace("\r", "\n")


def files(coll: str, recs: list[dict]) -> dict[str, str]:
    """{file name: content} for the records (in order); the notes counted from 1."""
    how = COPIES[coll]["notes"]
    text: dict[str, list[str]] = {}
    notes: dict[str, list[str]] = {}
    k = 0
    seen: Counter = Counter()
    vols = volumes(coll, recs)
    for r in recs:
        v = f"vol-{vols[r['part']]:02d}"
        body = lf(r["body"])
        page = marker(r, vols)[9:-3]
        seen[page] += 1
        if how == "lines":
            lines = body.split("\n")
            for i, line in enumerate(lines):
                if NOTE_LINE.match(line):
                    k += 1
                    notes.setdefault(v, []).append(f'<note n="{k}">\n{line}\n</note>\n')
                    lines[i] = f'<note n="{k}"/>'
            body = "\n".join(lines)
            if NOTE_LINE.search(body):
                raise CopyError(f"hadith_copy: {coll}: an editor's note inside a line (record on {page}); nothing written.")
        elif r.get("footnotes"):
            # a page the copy gives twice: its second footnotes are <note page="V:P-2">
            key = page if seen[page] == 1 else f"{page}-{seen[page]}"
            notes.setdefault(v, []).append(f'<note page="{key}">\n{lf(r["footnotes"])}\n</note>\n')
        text.setdefault(v, []).append(f"{marker(r, vols)}\n{body}\n")
    out = {f"{v}.md": "".join(t) for v, t in text.items()}
    out.update({f"{v}-editor.md": "".join(t) for v, t in notes.items()})
    return out


def read_back(coll: str, contents: dict[str, str]) -> list[dict]:
    """The records the files give: [{part, page_num, body, footnotes}] in order (CR again for LF)."""
    how = COPIES[coll]["notes"]
    notes: dict[str, str] = {}
    for name in sorted(n for n in contents if n.endswith("-editor.md")):
        lines = contents[name].split("\n")
        i = 0
        while i < len(lines) - 1:
            m = OPEN.fullmatch(lines[i])
            if not m:
                raise CopyError(f"hadith_copy: {name} line {i + 1} is not a note's opening line.")
            j = lines.index("</note>", i + 1)
            notes[m.group(2)] = "\n".join(lines[i + 1:j])
            i = j + 1
    out = []
    used = set()
    seen: Counter = Counter()
    for name in sorted(n for n in contents if re.fullmatch(r"vol-\d\d\.md", n)):
        c = contents[name]
        if not c.endswith("\n"):
            raise CopyError(f"hadith_copy: {name} does not end with a line break.")
        starts = [m for m in re.finditer(r"(?m)^" + PAGE_LINE.pattern + r"\n", c)]
        if not starts or starts[0].start() != 0:
            raise CopyError(f"hadith_copy: {name} does not start with a page line.")
        for n, m in enumerate(starts):
            end = starts[n + 1].start() if n + 1 < len(starts) else len(c)
            body = c[m.end():end - 1]
            if how == "lines":
                def put(x: re.Match) -> str:
                    used.add(x.group(1))
                    return notes[x.group(1)]
                body = re.sub(r"(?m)^" + NOTE_MARK.pattern + "$", put, body)
            page = f"{m.group(1)}:{m.group(2)}" if m.group(2) else m.group(1)
            seen[page] += 1
            key = page if seen[page] == 1 else f"{page}-{seen[page]}"
            foot = notes.get(key) if how == "footnotes" else None
            if foot is not None:
                used.add(key)
            out.append({"part": m.group(1), "page_num": int(m.group(2)) if m.group(2) else None,
                        "body": body.replace("\n", "\r"), "footnotes": None if foot is None else foot.replace("\n", "\r")})
    if used != set(notes):
        raise CopyError(f"hadith_copy: {coll}: {len(set(notes) - used)} editor notes have no place in the text.")
    return out


def prove(coll: str, recs: list[dict], contents: dict[str, str]) -> None:
    """Stop unless the files give back every record exactly (volume, page, body, footnotes)."""
    back = read_back(coll, contents)
    vols = volumes(coll, recs)
    want = [{"part": str(vols[r["part"]]), "page_num": r["page_num"], "body": r["body"],
             "footnotes": r["footnotes"] or None} for r in recs]
    if back != want:
        bad = next((i for i, (a, b) in enumerate(zip(back, want)) if a != b), min(len(back), len(want)))
        raise CopyError(f"hadith_copy: {coll}: the files do not give back the copy (record {bad:,} of {len(want):,}); "
                        "nothing written.")
    for name in contents:
        if not OWN.fullmatch(name):
            raise CopyError(f"hadith_copy: {name}: not a file of this format.")


def toc_rows(coll: str, recs: list[dict], toc: list[dict]) -> list[list]:
    """toc.csv: Shamela's table of contents as structure, one row per entry in the order of the text: id (the
    text's title tag id=toc-N), parent (its parent's id; empty at the top), page (V:P of the record it is on),
    and title, only for an entry the text has no title tag for, as the toc gives it."""
    by_tid = {t["title_id"]: t for t in toc}
    vols = volumes(coll, recs)
    page_of = {r["page_id"]: marker(r, vols)[9:-3] for r in recs}
    order = {r["page_id"]: i for i, r in enumerate(recs)}
    tagged: dict[int, str] = {}
    for r in recs:
        for m in TITLE_ID.finditer(r["body"]):
            if int(m.group(1)) in tagged:
                raise CopyError(f"hadith_copy: {coll}: title tag toc-{m.group(1)} is used twice; nothing written.")
            tagged[int(m.group(1))] = page_of[r["page_id"]]
    rows = []
    for t in sorted(toc, key=lambda t: (order[t["page_id"]], t["shamela_title_id"])):
        sid, page = t["shamela_title_id"], page_of[t["page_id"]]
        if sid in tagged and tagged[sid] != page:
            raise CopyError(f"hadith_copy: {coll}: toc-{sid} is on {page} in the toc, {tagged[sid]} in the text.")
        parent = by_tid[t["parent_id"]]["shamela_title_id"] if t["parent_id"] in by_tid else ""
        rows.append([sid, parent, page, "" if sid in tagged else t["title_text"]])
    if set(tagged) - {r[0] for r in rows}:
        raise CopyError(f"hadith_copy: {coll}: a title tag in the text is not in the toc; nothing written.")
    return rows


def pinned(coll: str, raw: Path = RAW_DIR) -> dict:
    """The download as the manifest pinned it: stop if the file is not that one."""
    sid = COPIES[coll]["shamela4"]
    m = json.loads((raw / "hadith" / COPIES[coll].get("manifest", MANIFEST.name)).read_text(encoding="utf-8"))
    out = {"copy": f"shamela4-{sid}", "dataset": "AuthenticIlm/Shamela4_Full_DB", "revision": m["shamela4_revision"],
           "folder": m["shamela4"][sid]["folder"]}
    for name in ("pages.jsonl", "toc.jsonl"):
        path = source(coll, raw).with_name(name)
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != m["shamela4"][sid]["files"][name]["sha256"]:
            raise CopyError(f"hadith_copy: {coll}: {name} is not the file the manifest pinned.")
        out[name.split(".")[0]] = {"source": f"data/raw/hadith/shamela4/{sid}/{name}", "sha256": got}
    return out


def counts(coll: str, recs: list[dict], contents: dict[str, str]) -> dict:
    c = Counter()
    c["records"] = len(recs)
    c["volumes"] = len({r["part"] for r in recs})
    c["records without a page"] = sum(1 for r in recs if r["page_num"] is None)
    c["editor notes"] = sum(len(OPEN.findall(t)) for n, t in contents.items() if n.endswith("-editor.md"))
    c["pages with footnotes"] = sum(1 for r in recs if r.get("footnotes"))
    c["letters in the text"] = sum(1 for n, t in contents.items() if not n.endswith("-editor.md") for ch in t
                                   if "\u0621" <= ch <= "\u064a")
    return dict(c)


def run(colls: list[str], raw: Path = RAW_DIR, root: Path = ht.HADITH_DIR, replace: bool = False,
        report: Path | None = REPORTS_DIR / "hadith_copy.md") -> dict[str, dict]:
    done: dict[str, dict] = {}
    for coll in colls:
        recs = read_records(source(coll, raw))
        contents = files(coll, recs)
        prove(coll, recs, contents)
        toc = [json.loads(x) for x in source(coll, raw).with_name("toc.jsonl").read_text(encoding="utf-8").splitlines()
               if x.strip()]
        rows = toc_rows(coll, recs, toc)
        named = {str(v): p for p, v in volumes(coll, recs).items() if not str(p).isdigit()}
        meta = {"collection": coll, "print": f"{COPIES[coll]['folder']}:{COPIES[coll]['print']}",
                **pinned(coll, raw), **({"parts named in words (volume: the copy's part)": named} if named else {}),
                "added": [
                    '<page n="V:P"/> before each record of the copy (its volume and page)',
                    "the editor's notes in vol-VV-editor.md, as <note> blocks"
                    + (', and <note n="K"/> where each stood' if COPIES[coll]["notes"] == "lines" else ""),
                    "Shamela's line break (CR) written as LF",
                    "toc.csv: Shamela's table of contents as structure (the titles are the text's own tags)"],
                "counts": {**counts(coll, recs, contents), "toc entries": len(rows),
                           "toc entries with no title tag in the text (title from the toc)": sum(1 for r in rows if r[3])}}
        contents["toc.csv"] = ht.csv_text(TOC_COLUMNS, rows)
        contents["copy.json"] = json.dumps(meta, indent=1, ensure_ascii=False) + "\n"
        d = print_dir(coll, root)
        status = Counter()
        old = {p.name for p in d.glob("*") if OWN.fullmatch(p.name)} if d.exists() else set()
        if old - set(contents) and not replace:
            raise CopyError(f"hadith_copy: {coll}: the folder holds files this run would not write; nothing written.")
        for name, text in sorted(contents.items()):
            path = d / name
            if path.exists() and name.endswith(".md") and ht.read(path) != text and strip_copy(ht.read(path)) == text:
                status["same (with the hadith tags)"] += 1      # h01's tags, added later, change no text
                continue
            # copy.json holds the pins and counts, no text: it says what this run found
            status[ht.write_once(path, text, replace or name == "copy.json")] += 1
        meta["files"] = dict(status)
        done[coll] = meta
    if report is not None:
        lines = ["# hadith_copy (counts only)", "", f"hadith_copy.py {VERSION}", ""]
        for coll, m in done.items():
            lines += [f"## {coll} ({m['print']}, {m['copy']})", ""]
            lines += [f"- {k}: {v:,}" for k, v in m["counts"].items()]
            lines += [f"- files {k}: {v}" for k, v in m["files"].items()] + [""]
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("\n".join(lines), encoding="utf-8")
        print("\n".join(lines))
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--replace", action="store_true", help="replace files that differ (only after the user's yes)")
    ap.add_argument("--collection", choices=sorted(COPIES), action="append", help="default: all")
    a = ap.parse_args()
    run(a.collection or list(COPIES), replace=a.replace)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
