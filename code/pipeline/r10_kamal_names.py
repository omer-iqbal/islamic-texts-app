"""r10 - Tahdhib al-Kamal: each entry's and cross-reference's name forms, read from data/text, written beside it.

For the list and the search in the app, and later the isnad links (code/docs/rijal-isnad-link-plan.md). The
text is not changed: this script reads data/text/rijal/tahdhib-al-kamal/al-risala-1400/ (the records and
entries.csv) and writes names.csv beside them, once. It is a machine-made reading, to be checked; the
stored text stays the authority.

An entry of Tahdhib al-Kamal opens with a line: Bashshar's number, a hyphen, the symbols of the books that
cite the narrator, a colon, then the name (often in the copy's heading tag), its other forms ("wa-yuqal",
and it is said), kunya, nisbas and patronage, up to the end of the line; the next line starts "rawa 'an"
(he narrated from). A cross-reference is a line the copy starts with a bullet: "- symbols: name" or the
name alone, then often ": he is X" (huwa).

names.csv, one row per name form, with r02's columns:
    place, n, part (head, alt, ref), kind (name, and r02's forms: ism, nasab, kunya, nisba, laqab, ...),
    text, match
    The first row of each place is the name line as printed (vowel marks kept; the number, the symbols,
    the tags and the footnote numbers "(N)" left out); the forms are read by r02's rules from the same
    words without vowel marks. match is the letters only (hadith_sources_check.letters), as r02's.

A list that already holds different bytes is not overwritten without --replace (the user's yes).

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r10_kamal_names.py [--replace]
Writes names.csv in the edition folder; output/reports/r10_kamal_names.md, .json (counts only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r09_kamal_import as r09  # noqa: E402
from common import PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402
from dict_text import csv_bytes, read_csv, write_files  # noqa: E402
from hadith_sources_check import letters  # noqa: E402
from hc_import import read_records  # noqa: E402
from r02_taqrib_names import NAME_FIELDS, PUNCT, entry_names  # noqa: E402

VERSION = "0.1"
OUT_DIR = r09.OUT_DIR
OWN_FILES = re.compile(r"^names\.csv$")
MARKS = re.compile("[\u064B-\u0652\u0670\u0640]")
FOOTNOTE = re.compile(r"\(\s*[0-9\u0660-\u0669]{1,3}\s*\)")
LEAD = re.compile(r"^\s*(?:\(?[0-9\u0660-\u0669][0-9\u0660-\u0669 ]{0,6}\)?\s*[\u0621-\u064A]?\s*(?:\([^()]{0,12}\))?\s*-?)?"
                  r"[^:\n]{0,30}?:\s*")
SYMBOLS = "(?:[\u0621-\u064A]{1,3}\\s+){0,4}[\u0621-\u064A]{1,3}\\s*:"
BULLET_LEAD = re.compile("^\\s*\u2022\\s*(?:-[^:\\n]{0,30}?:|" + SYMBOLS + ")?\\s*")


# ---------------------------------------------------------------- reading a name (tested)

def first_line(text: str, kind: str) -> str:
    """The record's name line as printed: from where the record starts to the end of that line, without the
    page markers, the tags, the footnote numbers, the number and the symbols (up to their colon), or a
    cross-reference's bullet (and its symbols: a hyphen and symbols, or 1-3 letter symbols and a colon); up
    to the first full stop."""
    t = r09.PAGE_MARK.sub("", text).lstrip("\n")
    line = r09.TAG.sub("", t.split("\n", 1)[0])
    line = FOOTNOTE.sub("", line)
    if kind == "ref":
        line = BULLET_LEAD.sub("", line, count=1)
    else:
        m = LEAD.match(line)
        line = line[m.end():] if m else line
    line = line.split(".", 1)[0]                              # the name ends at the first full stop
    return " ".join(line.split()).strip(" .\u060c")


def name_rows(place: str, text: str, kind: str) -> list[dict]:
    """names.csv rows of one entry or cross-reference."""
    shown = first_line(text, kind)
    if kind == "ref":
        shown = re.split(r"\s*:\s*", shown, maxsplit=1)[0]     # "X: he is Y" names X
    words = [w.strip(PUNCT) for w in MARKS.sub("", shown).split() if w.strip(PUNCT)]
    forms = entry_names(words, "ref" if kind == "ref" else "entry")
    rows = []
    for n, (part, k, t) in enumerate(forms, 1):
        if n == 1 and k == "name":
            t = shown
        rows.append({"place": place, "n": n, "part": part, "kind": k, "text": t,
                     "match": "".join(letters(w) for w in t.split())})
    return rows


# ---------------------------------------------------------------- the run

def build(out_dir: Path, counts: Counter) -> dict[str, bytes]:
    records: dict[str, str] = {}
    for f in sorted(out_dir.glob("vol-*.md")):
        if re.fullmatch(r"vol-\d\d\.md", f.name):
            records.update(read_records(f.read_text(encoding="utf-8")))
    rows = []
    for r in read_csv(out_dir / "entries.csv"):
        if r["kind"] not in ("entry", "ref"):
            continue
        got = name_rows(r["place"], records[r["place"]], r["kind"])
        counts[f"{r['kind']}: with a name"] += bool(got)
        counts[f"{r['kind']}: without a name"] += not got
        for x in got:
            counts[f"forms: {x['kind']}"] += 1
        rows += got
    return {"names.csv": csv_bytes(NAME_FIELDS, rows)}


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="store_true", help="overwrite a different list (only after the user's yes)")
    args = ap.parse_args(argv)
    counts: Counter = Counter()
    files = build(OUT_DIR, counts)
    status = write_files(OUT_DIR, files, args.replace, OWN_FILES)
    path = REPORTS_DIR / "r10_kamal_names.md"
    L = [f"# r10 Tahdhib al-Kamal names (v{VERSION})", "", f"names.csv: {status}. Counts only.", ""]
    L += [f"- {k}: {v:,}" for k, v in sorted(counts.items())]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps({"version": VERSION, "status": status, "counts": dict(counts)},
                                                    indent=1) + "\n", encoding="utf-8")
    print(f"names.csv {status}; " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()) if ":" in k and "forms" not in k))
    return 0


if __name__ == "__main__":
    sys.exit(main())
