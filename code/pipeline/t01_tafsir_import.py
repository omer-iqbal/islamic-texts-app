"""t01 - Four Arabic tafsir imported as they are, into data/text/tafsir/ (tracked by Git).

The user's decisions (2026-12-20, code/docs/tafsir-sources.md):
  - the works and editions: al-Tabari, Jami' al-Bayan, ed. al-Turki (Hajr 1422/2001); Ibn Kathir,
    ed. Sami Salama (Tayba 1420/1999); al-Zamakhshari, al-Kashshaf (Dar al-Kitab al-'Arabi 1407);
    al-Razi, Mafatih al-Ghayb (Dar Ihya' al-Turath 1420). Ibn 'Ashur is not imported;
  - only text that is public domain: the authors' text, and the notes of authors who are public
    domain (the Kashshaf's margins: Ibn al-Munayyir d. 683, Ibn Hajar d. 852, al-Marzuqi
    d. 1355 AH / 1936). Left out: the editors' introductions and footnotes, and notes signed by an
    unnamed corrector (al-Razi's notes, 133 of the Kashshaf's);
  - an import is always unmodified; every later change is a Git commit of its own. The first
    import kept Shamela's line breaks (CR) as they are; the second writes them as LF.

The text is Shamela 4's copy (the Hugging Face export, data/raw/tafsir/shamela4/<book>/pages.jsonl).

Files, per edition (data/text/tafsir/<edition>/):
    vol-NN.md           one per volume: a record "## vol:N", then each page of the volume as its
                        marker <page n="V:P"/> and the page's text as Shamela gives it (CR as LF)
    vol-NN-margin.md    the Kashshaf only: "## margin:V:P", the page's margin notes as Shamela gives
                        them, without the notes left out
    excluded.csv        the Kashshaf only: each margin note left out (volume, page, its number,
                        length, why); never text
data/text/tafsir/editions.csv   one row per edition: the print, the copy, its checksum, what is left out

Added, and nothing else: the page markers and the volume headings; Shamela's CR is written as LF. The script proves, by reading
its files back, that they give every kept page's text in order character for character, that the
margin records are the page's notes without the ones listed in excluded.csv and nothing more, and
that writing them again gives the same bytes. It stops if not.

Usage (from the project root)
    python code/pipeline/t01_tafsir_import.py

Writes
    data/text/tafsir/...                          (above)
    output/reports/t01_tafsir_import.md, .json    counts and keys only, never text
"""

from __future__ import annotations

import csv
import io
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PROJECT_ROOT, RAW_DIR, REPORTS_DIR, sha256_of, utf8_console  # noqa: E402

VERSION = "0.1"
SCRIPT = "t01_tafsir_import.py"
TEXT_DIR = PROJECT_ROOT / "data" / "text" / "tafsir"
SHAMELA = RAW_DIR / "tafsir" / "shamela4"

# Shamela's line break, and what this import writes for it. The first import (2026-12-20) wrote CR as
# the source has it; the next commit, as the user decided, writes LF and changes nothing else.
SOURCE_BREAK = "\r"
WRITTEN_BREAK = "\n"

INTRO_PART = "المقدمة"  # Shamela's part name for an introduction
CORRECTOR = "مصحح"                    # the word "corrector", as the notes sign

EDITIONS = [
    {
        "id": "tabari-hajr-1422", "work": "tabari", "copy": "2839", "shamela_id": "7798",
        "title": "Jami' al-Bayan 'an Ta'wil Ay al-Qur'an", "author": "al-Tabari (d. 310 AH)",
        "print": "ed. 'Abd Allah al-Turki, Dar Hajr, Cairo, 1st printing 1422/2001, 24 vols + indexes",
        "skip_parts": [INTRO_PART], "margins": False,
        "left_out": "the editor's introduction (Shamela's introduction part); every footnote (the editor's)",
    },
    {
        "id": "ibnkathir-tayba-1420", "work": "ibnkathir", "copy": "2994", "shamela_id": "8473",
        "title": "Tafsir al-Qur'an al-'Azim", "author": "Ibn Kathir (d. 774 AH)",
        "print": "ed. Sami b. Muhammad Salama, Dar Tayba, Riyadh, 2nd printing 1420/1999, 8 vols",
        "skip_parts": [INTRO_PART], "margins": False,
        "left_out": "the editor's introduction (Shamela's introduction part); every footnote (the editor's)",
    },
    {
        "id": "kashshaf-kitabarabi-1407", "work": "kashshaf", "copy": "6111", "shamela_id": "23627",
        "title": "al-Kashshaf 'an Haqa'iq Ghawamid al-Tanzil", "author": "al-Zamakhshari (d. 538 AH)",
        "print": "corrected by Mustafa Husayn Ahmad, Dar al-Kitab al-'Arabi, Beirut, 3rd printing 1407/1987, "
                 "4 vols; margins: Ibn al-Munayyir's al-Intisaf, Ibn Hajar's al-Kafi al-Shaf, "
                 "al-Marzuqi's notes and Mashahid al-Insaf",
        "skip_parts": [], "margins": True,
        "left_out": "margin notes signed by the corrector (excluded.csv)",
    },
    {
        "id": "razi-ihya-1420", "work": "razi", "copy": "6118", "shamela_id": "23635",
        "title": "Mafatih al-Ghayb (al-Tafsir al-Kabir)", "author": "Fakhr al-Din al-Razi (d. 606 AH)",
        "print": "Dar Ihya' al-Turath al-'Arabi, Beirut, 3rd printing 1420, 32 vols",
        "skip_parts": [], "margins": False,
        "left_out": "every footnote (an unnamed corrector's)",
    },
]
EDITION_FIELDS = ["edition_id", "work", "title", "author", "print", "source", "shamela_id", "pages_sha256",
                  "left_out"]
EXCLUDED_FIELDS = ["volume", "page", "note", "chars", "reason"]

PAGE_MARK = re.compile(r'<page n="[^"<>]*"/>')
HEAD = re.compile(r"^## (\S+)\n\n", re.M)
# A note's number opens a line: (N), in Arabic-Indic or ASCII digits.
NOTE_START = re.compile("(?:^|(?<=\r))\\(([0-9٠-٩]+)\\)")


# ---------------------------------------------------------------- pages (tested)

def read_pages(path: Path) -> list[dict]:
    """The copy's pages in print order (Shamela 4's page_id)."""
    with path.open(encoding="utf-8") as f:
        return sorted((json.loads(line) for line in f if line.strip()), key=lambda p: p["page_id"])


def part_label(part: str, order: int) -> str:
    """The volume's label in file names and headings: 01 for part 1; p01 for a part that has no number."""
    return f"{int(part):02d}" if part.isdigit() else f"p{order:02d}"


def volumes(pages: list[dict], skip_parts: list[str]) -> list[tuple[str, str, list[dict]]]:
    """(part, label, pages) for each volume kept, in print order. Every page is kept, empty or not."""
    out: list[tuple[str, str, list[dict]]] = []
    for p in pages:
        part = str(p["part"])
        if part in skip_parts:
            continue
        if not out or out[-1][0] != part:
            if any(v[0] == part for v in out):
                raise ValueError(f"part {part!r} comes back after another part")
            out.append((part, part_label(part, len(out) + 1), []))
        out[-1][2].append(p)
    return out


def marker(p: dict) -> str:
    return f'<page n="{p["part"]}:{p["page_num"]}"/>'


def body_text(p: dict) -> str:
    return (p.get("body") or "").replace(SOURCE_BREAK, WRITTEN_BREAK)


def volume_text(vol_pages: list[dict]) -> str:
    return "".join(marker(p) + body_text(p) for p in vol_pages)


# ---------------------------------------------------------------- margins (tested)

def split_notes(footnotes: str) -> list[tuple[str, str]]:
    """(number, text) for each note of a page, cut where a line opens with (N). The texts joined give
    the field back; text before the first number, if any, is a note numbered ''."""
    starts = [(m.start(), str(int(m[1]))) for m in NOTE_START.finditer(footnotes)]  # number in ASCII
    if not starts or starts[0][0] != 0:
        starts.insert(0, (0, ""))
    out = []
    for k, (pos, num) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(footnotes)
        out.append((num, footnotes[pos:end]))
    return out


def exclude_reason(note: str) -> str:
    """Why a margin note is left out, or '' to keep it."""
    return "signed by the corrector" if CORRECTOR in note else ""


def margin_pages(vol_pages: list[dict]) -> tuple[list[tuple[str, str]], list[dict]]:
    """The margin records of a volume and the notes left out."""
    records, excluded = [], []
    for p in vol_pages:
        notes = split_notes(p.get("footnotes") or "")
        kept = []
        for num, text in notes:
            why = exclude_reason(text)
            if why:
                excluded.append({"volume": str(p["part"]), "page": str(p["page_num"]), "note": num,
                                 "chars": str(len(text)), "reason": why})
            else:
                kept.append(text)
        text = "".join(kept).replace(SOURCE_BREAK, WRITTEN_BREAK)
        if text.strip():
            records.append((f"margin:{p['part']}:{p['page_num']}", text))
    return records, excluded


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


def csv_text(fields: list[str], rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def edition_files(ed: dict, pages: list[dict]) -> tuple[dict[str, str], list[dict]]:
    """{file name: content} for one edition, and the margin notes left out."""
    files: dict[str, str] = {}
    excluded: list[dict] = []
    for _part, label, vp in volumes(pages, ed["skip_parts"]):
        files[f"vol-{label}.md"] = write_records([(f"vol:{label}", volume_text(vp))])
        if ed["margins"]:
            records, ex = margin_pages(vp)
            excluded += ex
            if records:
                files[f"vol-{label}-margin.md"] = write_records(records)
    if ed["margins"]:
        files["excluded.csv"] = csv_text(EXCLUDED_FIELDS, excluded)
    return files, excluded


def prove(ed: dict, pages: list[dict], files: dict[str, str]) -> list[str]:
    """Problems, if the files do not give back the source: each volume file without its markers is
    the kept pages' text in order (the source's line break written as WRITTEN_BREAK, which the source
    must not already hold, so that the change can be undone), and its markers are those pages; each margin record is the page's
    notes less the listed ones; the files read and write back to the same text."""
    errors = []
    if WRITTEN_BREAK != SOURCE_BREAK and any(WRITTEN_BREAK in (p.get(k) or "") for p in pages for k in ("body", "footnotes")):
        errors.append("the source already has the line break written for its own, so it could not be told back")
    vols = volumes(pages, ed["skip_parts"])
    names = {f"vol-{label}.md" for _, label, _ in vols}
    if ed["margins"]:
        names |= {n for n in files if n.endswith("-margin.md")} | {"excluded.csv"}
    if set(files) != names:
        errors.append("the files are not one per volume")
    listed = {(r["volume"], r["page"], r["note"]) for r in csv.DictReader(io.StringIO(files.get("excluded.csv", "")))}
    seen = set()
    for part, label, vp in vols:
        recs = read_records(files.get(f"vol-{label}.md", "## x\n\n\n"))
        text = "".join(t for _, t in recs)
        if [pl for pl, _ in recs] != [f"vol:{label}"]:
            errors.append(f"vol-{label}.md: the heading is not vol:{label}")
        if PAGE_MARK.sub("", text) != "".join(body_text(p) for p in vp):
            errors.append(f"vol-{label}.md: without the page markers it is not the pages' text")
        if PAGE_MARK.findall(text) != [marker(p) for p in vp]:
            errors.append(f"vol-{label}.md: the page markers are not the pages in order")
        if not ed["margins"]:
            continue
        got = dict(read_records(files[f"vol-{label}-margin.md"])) if f"vol-{label}-margin.md" in files else {}
        for p in vp:
            notes = split_notes(p.get("footnotes") or "")
            if "".join(t for _, t in notes) != (p.get("footnotes") or ""):
                errors.append(f"margin {part}:{p['page_num']}: the notes do not give the field back")
            keep = []
            for num, t in notes:
                key = (str(p["part"]), str(p["page_num"]), num)
                if key in listed:
                    seen.add(key)
                else:
                    keep.append(t)
            want = "".join(keep).replace(SOURCE_BREAK, WRITTEN_BREAK)
            have = got.pop(f"margin:{p['part']}:{p['page_num']}", "")
            if have != (want if want.strip() else ""):
                errors.append(f"margin {part}:{p['page_num']}: not the page's notes less the listed ones")
        if got:
            errors.append(f"vol-{label}-margin.md: records for pages it does not have")
    if seen != listed:
        errors.append("excluded.csv lists notes that are not in the copy")
    for name, content in files.items():
        if name.endswith(".md") and write_records(read_records(content)) != content:
            errors.append(f"{name}: reading and writing again does not give the same text")
    return errors


# ---------------------------------------------------------------- run

def import_edition(ed: dict, out_dir: Path) -> dict:
    src = SHAMELA / ed["copy"] / "pages.jsonl"
    pages = read_pages(src)
    files, excluded = edition_files(ed, pages)
    errors = prove(ed, pages, files)
    if errors:
        raise SystemExit(f"{ed['id']}: the proof failed:\n  " + "\n  ".join(errors[:20]))
    folder = out_dir / ed["id"]
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    for name, content in files.items():
        (folder / name).write_bytes(content.encode("utf-8"))
    # Read back from disk: the proof again, on the bytes written.
    back = {p.name: p.read_bytes().decode("utf-8") for p in folder.iterdir()}
    errors = prove(ed, pages, back)
    if errors:
        raise SystemExit(f"{ed['id']}: the files on disk fail the proof:\n  " + "\n  ".join(errors[:20]))
    skipped = [p for p in pages if str(p["part"]) in ed["skip_parts"]]
    kept = [p for p in pages if str(p["part"]) not in ed["skip_parts"]]
    foot = sum(len(p.get("footnotes") or "") for p in kept)
    return {
        "edition": ed["id"], "copy": f"shamela4-{ed['copy']}", "sha256": sha256_of(src),
        "pages": len(pages), "pages_kept": len(kept), "pages_empty": sum(1 for p in kept if not (p.get("body") or "").strip()),
        "pages_left_out": len(skipped), "chars_left_out": sum(len(p.get("body") or "") for p in skipped),
        "volumes": len(volumes(pages, ed["skip_parts"])),
        "body_chars": sum(len(p.get("body") or "") for p in kept),
        "line_breaks": sum((p.get("body") or "").count(SOURCE_BREAK) for p in kept),
        "lf_in_body": sum((p.get("body") or "").count("\n") for p in kept),
        "footnote_chars": foot,
        "footnote_pages": sum(1 for p in kept if (p.get("footnotes") or "").strip()),
        "margin_notes": sum(len(split_notes(p.get("footnotes") or "")) for p in kept if (p.get("footnotes") or "").strip()) if ed["margins"] else 0,
        "margin_notes_left_out": len(excluded),
        "margin_chars_left_out": sum(int(r["chars"]) for r in excluded),
        "files": len(files), "bytes": sum(len(c.encode("utf-8")) for c in files.values()),
    }


def write_report(results: list[dict], path: Path) -> None:
    lines = [f"# {SCRIPT} v{VERSION}", "",
             f"Line breaks written as {'CR, as the source has them' if WRITTEN_BREAK == chr(13) else 'LF'}.", "",
             "| edition | pages | kept | empty | left out (pages / chars) | body chars | CR | footnote chars "
             "| margin notes | left out | files | bytes |",
             "|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in results:
        lines.append(f"| {r['edition']} | {r['pages']} | {r['pages_kept']} | {r['pages_empty']} | "
                     f"{r['pages_left_out']} / {r['chars_left_out']} | {r['body_chars']} | {r['line_breaks']} | "
                     f"{r['footnote_chars']} | {r['margin_notes']} | {r['margin_notes_left_out']} | {r['files']} | {r['bytes']} |")
    lines += ["", "Proof passed for every edition: the files give back every kept page's text and the kept "
              "margin notes, character for character."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(results, indent=1), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    for ed in EDITIONS:
        r = import_edition(ed, TEXT_DIR)
        results.append(r)
        print(f"{ed['id']}: {r['pages_kept']} pages, {r['volumes']} volumes, {r['files']} files, "
              f"{r['bytes']:,} bytes; margin notes left out {r['margin_notes_left_out']}")
    rows = [{"edition_id": ed["id"], "work": ed["work"], "title": ed["title"], "author": ed["author"],
             "print": ed["print"], "source": r["copy"], "shamela_id": ed["shamela_id"], "pages_sha256": r["sha256"],
             "left_out": ed["left_out"]} for ed, r in zip(EDITIONS, results)]
    (TEXT_DIR / "editions.csv").write_bytes(csv_text(EDITION_FIELDS, rows).encode("utf-8"))
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    write_report(results, REPORTS_DIR / "t01_tafsir_import.md")
    print("Proof passed. Report: output/reports/t01_tafsir_import.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
