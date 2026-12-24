"""r12 - Tahdhib al-Tahdhib: each entry's name forms, read from data/text, written beside it.

For the list and the search in the app, and later the isnad links (code/docs/rijal-isnad-link-plan.md). The
text is not changed: this script reads data/text/rijal/tahdhib-al-tahdhib/hyderabad-1325/ (the records and
entries.csv) and writes names.csv beside them, once. It is a machine-made reading, to be checked; the
stored text stays the authority.

An entry of Tahdhib al-Tahdhib opens with the copy's heading tag: the number in brackets, then in
brackets the symbols of the books that cite the narrator, a hyphen and the start of the name ("(12)
(kh m-Ahmad) ibn ..."); the name goes on, inside the tag or on the next line, to a full stop, and then
"rawa 'an" (he narrated from). An entry the print does not number has no number; "(4 - " is the symbol
of the four Sunan.

names.csv, one row per name form, with r02's columns:
    place, n, part (head), kind (name, and r02's forms: ism, nasab, kunya, nisba, laqab, ...), text, match
    The first row of each place is the name as printed (vowel marks kept; the number, the symbols, the
    tags, the footnote marks "(¬N)" and brackets left out; up to a full stop, the copy's star "*" or a
    word that starts what follows the name); the forms are read by r02's rules from the same
    words without vowel marks. match is the letters only (hadith_sources_check.letters), as r02's.

A list that already holds different bytes is not overwritten without --replace (the user's yes).

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r12_tt_names.py [--replace]
Writes names.csv in the edition folder; output/reports/r12_tt_names.md, .json (counts only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r11_tt_import as r11  # noqa: E402
from common import REPORTS_DIR, utf8_console  # noqa: E402
from dict_text import csv_bytes, read_csv, write_files  # noqa: E402
from hadith_sources_check import letters  # noqa: E402
from hc_import import read_records  # noqa: E402
from r02_taqrib_names import NAME_FIELDS, PUNCT, entry_names  # noqa: E402

VERSION = "0.4"
OUT_DIR = r11.OUT_DIR
OWN_FILES = re.compile(r"^names\.csv$")
MARKS = re.compile("[\u064B-\u0652\u0670\u0640]")
DIGIT = "[0-9\u0660-\u0669]"
FOOTNOTE = re.compile(r"\(\s*\u00ac[^()\u0621-\u064A]{0,4}\)?")
NUMBER = re.compile(r"^\(\s*" + DIGIT + r"+\s*(?:\)|-|(?=\())\s*")
SYMBOLS = re.compile(r"^\(([^()\-]{0,25})-\s*")
BRACKET = re.compile(r"^\(([^()]{0,30})\)\s*")
# The book symbols, as they stand before the hyphen in "(symbols-name)"; 4 is the four Sunan, tamyiz marks a
# narrator listed only to tell him from another. Short names are not symbols: 'Umar, 'Ali, Zayd.
TAMYIZ = "\u062a\u0645\u064a\u064a\u0632"
BOOKS = {"4", "\u0664", TAMYIZ} | set((
    "\u0633 \u062f \u0642 \u062a \u0645 \u062e \u0639 \u0635 \u0632 \u0644 \u064a \u0641 \u0643 \u0628\u062e "
    "\u062e\u062a \u0633\u064a \u0645\u062f \u0639\u0633 \u0641\u0642 \u0642\u062f \u0639\u062e \u062a\u0645 "
    "\u0643\u0646 \u0635\u062f \u062e\u062f \u0645\u0642 \u0643\u062f"
).split())
# Words that start what follows the name: (wa-)rawa (he narrated), 'an (from), (wa-)huwa (he is: "X is Y" names X),
# (wa-)kana (he was), (wa-)adraka (he lived to see), (wa-)qala (he said: a critic's words, the user's yes 2026-12-24).
STOP = {w for b in ("\u0631\u0648\u0649", "\u0647\u0648", "\u0643\u0627\u0646", "\u0623\u062f\u0631\u0643",
                    "\u0642\u0627\u0644")
        for w in (b, "\u0648" + b)} | {"\u0639\u0646"}
# The copy's star, after a heading or at an entry's end: the name ends there (the user's yes, 2026-12-24).
END = re.compile(r"[.*]")
# A number the print sets beside the entry's last line (r11's MARGIN), typed there by the copy: "(1498)".
MARGIN_NUMBER = re.compile(r"\((?:" + "|".join(str(n).translate(r11.TO_ARABIC) for n in r11.MARGIN.values()) + r")\)")
# A star between the number and the symbols ("(562) * (t-...") starts nothing: it is passed over.
LEAD_STAR = re.compile(r"^(\s*\(\s*" + DIGIT + r"+\s*\)\s*)\*\s*")
MAX_WORDS = 25


# ---------------------------------------------------------------- reading a name (tested)

def bracket_name(words: str, rest: str) -> str:
    """The name in a bracket that opens the entry with no hyphen: "('Umar) ibn ..." 'Umar; "(d s 'Ali)" 'Ali;
    "(d s) 'Ali ..." none. A bracket of symbols alone that no name follows is the name itself: "(kht) he is ..."."""
    ws = words.split()
    k = next((i for i, w in enumerate(ws) if w not in BOOKS), len(ws))
    if k < len(ws):
        return " ".join(ws[k:])
    after = rest.split()
    return "" if after and MARKS.sub("", after[0]).strip(PUNCT) not in STOP else words


def name_text(text: str, numbered: bool) -> str:
    """The entry's name as printed: from the record's start, the tags, page markers and footnote marks
    left out, the number (if numbered) and the book symbols taken away, up to the first full stop, star,
    number of r11's MARGIN or word of STOP (not the first word), brackets left out, on the heading's line and,
    if the name has not ended there, the next."""
    t = r11.PAGE_MARK.sub("", text).lstrip("\n")
    first, _, rest = t.partition("\n")
    line = LEAD_STAR.sub(r"\1", r11.TAG.sub("", first))
    if not END.search(FOOTNOTE.sub("", line)) and not STOP & {MARKS.sub("", w) for w in line.split()}:
        line += " " + r11.TAG.sub("", rest.split("\n", 1)[0])
    line = " ".join(FOOTNOTE.sub("", line).split())
    if numbered:
        line = MARGIN_NUMBER.split(NUMBER.sub("", line, count=1), maxsplit=1)[0]
    if m := SYMBOLS.match(line):
        line = line[m.end():]
        close, stop = line.find(")"), line.find(".")
        if close >= 0 and (stop < 0 or close < stop):
            line = line[:close] + line[close + 1:]
    elif m := BRACKET.match(line):
        line = bracket_name(m[1], line[m.end():]) + " " + line[m.end():]
    words = END.split(line, 1)[0].replace("(", " ").replace(")", " ").split()
    end = next((i for i, w in enumerate(words) if i and MARKS.sub("", w).strip(PUNCT) in STOP), len(words))
    return " ".join(words[:min(end, MAX_WORDS)]).strip(" .\u060c")


def name_rows(place: str, text: str, numbered: bool) -> list[dict]:
    """names.csv rows of one entry."""
    shown = name_text(text, numbered)
    words = [w.strip(PUNCT) for w in MARKS.sub("", shown).split() if w.strip(PUNCT)]
    rows = []
    for n, (part, k, t) in enumerate(entry_names(words, "entry"), 1):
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
        if r["kind"] not in ("entry", "unnumbered"):
            continue
        got = name_rows(r["place"], records[r["place"]], r["kind"] == "entry")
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
    path = REPORTS_DIR / "r12_tt_names.md"
    L = [f"# r12 Tahdhib al-Tahdhib names (v{VERSION})", "", f"names.csv: {status}. Counts only.", ""]
    L += [f"- {k}: {v:,}" for k, v in sorted(counts.items())]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps({"version": VERSION, "status": status, "counts": dict(counts)},
                                                    indent=1) + "\n", encoding="utf-8")
    print(f"names.csv {status}; " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())
                                              if ":" in k and "forms" not in k))
    return 0


if __name__ == "__main__":
    sys.exit(main())
