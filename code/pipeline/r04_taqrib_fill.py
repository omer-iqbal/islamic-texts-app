"""r04 - Taqrib al-Tahdhib: the start of Ibn Hajar's preface, which Shamela's copy lacks, from JK's typing.

The user's decisions (omer-Iqbal, 2026-12-23; code/docs/rijal-sources.md, "Round 2"): text another
copy has goes in "a commit of its own. As long as it's the same print, it can go in the same file.
Basically the file represents the actual data our print would have"; and for pp. 1-74, "If those
are also available from OpenITI then add them too."

JK000121, OpenITI's primary version, is a typing of 'Awwama's print: the same page for 8,818 of the
8,819 entries both copies have, the same skipped pages (616, 741, 742) and the same numbers printed
twice. Its pages start at 73, where Ibn Hajar's text starts; pp. 1-72 ('Awwama's study) are in no
OpenITI copy. Shamela's copy starts inside p. 75: JK's p. 75 holds 658 letters before the paragraph
Shamela's copy starts with ("the twelfth generation"). JK turns the page at the same letter as
Shamela on 169 of the 177 pages where both can be compared, within 12 letters on 5 more.

What is inserted: at the start of the record `intro`, JK's text from its first line (the basmala) to
the end of the line before that paragraph, as JK has it: no vowel marks, OpenITI's markup kept
(paragraphs "# ", wrapped lines "~~", milestones "msN", the typist's bars " | "); the app hides it.
JK's page markers become ours where JK has them: <page n="73"/> at the start, <page n="74"/> for
JK's PageV01P073 (the end of p. 73), <page n="75"/> for PageV01P074. Shamela's own <page n="75"/>,
at the start of its text, is taken out: the print turns to p. 75 inside JK's block. Nothing else
changes: no word of Shamela's copy, no other record, no other row of entries.csv.

The proof: the record with the block taken out is Shamela's record as read, but for its p. 75
marker; the block, our markers written back as JK's, is JK's text cut as one piece; every other
record is unchanged. Shia's typing (another print) is the check: the share of the block's 8-letter
runs found in it, and whether the join reads on there too. A run on the filled folder checks the
fill and changes nothing.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r04_taqrib_fill.py [--check]

Changes (tracked by Git) in data/text/rijal/taqrib-al-tahdhib/dar-al-rashid-1406/: vol-01.md (the
record intro), entries.csv (the intro's first page and note), edition.json ("filled").
Writes output/reports/r04_taqrib_fill.md, .json (counts and places only, never text).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r01_taqrib_import as r01  # noqa: E402
from common import PROJECT_ROOT, RAW_DIR, REPORTS_DIR, utf8_console  # noqa: E402
from dict_text import csv_bytes, json_bytes, read_csv  # noqa: E402
from hc_import import read_records, write_records  # noqa: E402

VERSION = "0.1"
SCRIPT = "r04_taqrib_fill.py"
FILL, CHECK = "openiti-JK000121", "openiti-Shia003326Vols"
FIRST = '<page n="75"/>'                    # where Shamela's copy starts
START = '<page n="73"/>'                    # where the print's text starts, by JK
TURNS = {"PageV01P073": '<page n="74"/>', "PageV01P074": '<page n="75"/>'}
NOTE = f"filled from {FILL}: pp. 73-74 and the start of p. 75"
HEADER_END = "#META#Header#End#"
JK_MARK = re.compile(r"PageV\d+P\d+")
LETTER = re.compile("[\u0621-\u064A\u0671]")
NORM = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
                      "\u0649": "\u064A"})
PROBE = 24                                  # letters of Shamela's start looked for in JK
JOIN = 12                                   # letters either side of the join, checked as one run
MARKUP_ONLY = re.compile(r"^(?:#+ |~~)?[ \t|]*$")


# ---------------------------------------------------------------- letters and the block (tested)

def letters(s: str) -> tuple[str, list[int]]:
    """The letters of s (hamza seats and alif forms as alif, alif maqsura as ya) and where each is in s."""
    pos = [m.start() for m in LETTER.finditer(s)]
    return "".join(s[i] for i in pos).translate(NORM), pos


def openiti_text(raw: str) -> str:
    """An OpenITI file's text: what follows its header."""
    i = raw.find(HEADER_END)
    if i < 0:
        raise SystemExit("the OpenITI file has no header end")
    return raw[i + len(HEADER_END):]


def block_start(text: str) -> int:
    """Where the first line holding a letter starts; what comes before it holds no letter."""
    for m in re.finditer(r"[^\n]*\n?", text):
        if LETTER.search(m[0]):
            return m.start()
    raise SystemExit("the OpenITI text has no letters")


def find_join(text: str, start: int, stop: int, first_letters: str) -> int:
    """Where in text[start:stop] Shamela's first letters begin: exactly once, or stop."""
    lt, pos = letters(text[start:stop])
    at = [m.start() for m in re.finditer(re.escape(first_letters), lt)]
    if len(at) != 1:
        raise SystemExit(f"Shamela's first {len(first_letters)} letters are found {len(at)} times in JK's preface")
    return start + pos[at[0]]


def block_end(text: str, join: int) -> int:
    """The start of the line that holds the join, when only markup stands before the join on it."""
    line = text.rfind("\n", 0, join) + 1
    if not MARKUP_ONLY.match(text[line:join]):
        raise SystemExit("the join is not at the start of one of JK's lines")
    return line


def ours(raw_block: str) -> str:
    """JK's block with its page markers written as ours, and the marker of its first page before it."""
    found = JK_MARK.findall(raw_block)
    if found != list(TURNS):
        raise SystemExit(f"JK's block has the page markers {found}, not {list(TURNS)}")
    out = raw_block
    for jk, mine in TURNS.items():
        out = out.replace(jk, mine)
    return START + out


def back_to_jk(block: str) -> str:
    """Our block with our markers written back as JK's: JK's text as cut."""
    out = block[len(START):] if block.startswith(START) else block
    for jk, mine in TURNS.items():
        out = out.replace(mine, jk)
    return out


def jk_run(text: str, start: int, join: int) -> str:
    """JK's own letters, JOIN either side of the join."""
    before, after = letters(text[start:join])[0], letters(text[join:join + 400])[0]
    return before[-JOIN:] + after[:JOIN]


def ngram_share(a: str, b: str, n: int = 8) -> float:
    grams = {a[i:i + n] for i in range(len(a) - n + 1)}
    if not grams:
        return 0.0
    have = {b[i:i + n] for i in range(len(b) - n + 1)}
    return round(len(grams & have) / len(grams), 4)


# ---------------------------------------------------------------- the fill (tested)

def fill(records: list[tuple[str, str]], jk_text: str) -> tuple[list[tuple[str, str]], dict]:
    """The records with JK's block at the start of the intro, and what was done."""
    if not records or records[0][0] != "intro" or not records[0][1].startswith(FIRST):
        raise SystemExit(f"the first record is not the intro starting with {FIRST}: nothing done")
    intro = records[0][1]
    first_letters = letters(intro)[0][:PROBE]
    start = block_start(jk_text)
    stop = re.search(r"(?m)^### \$+ \d", jk_text)
    stop_at = stop.start() if stop else len(jk_text)
    join = find_join(jk_text, start, stop_at, first_letters)
    end = block_end(jk_text, join)
    raw_block = jk_text[start:end]
    block = ours(raw_block)
    new_intro = block + intro[len(FIRST):]
    lb = letters(raw_block)[0]
    info = {"record": "intro", "copy": FILL, "pages": [73, 74, 75], "letters": len(lb),
            "letters_on_page_75": len(letters(raw_block[raw_block.index("PageV01P074"):])[0]),
            "characters": len(block), "jk_before_the_block_holds_letters": bool(LETTER.search(jk_text[:start])),
            "join_reads_on_in_jk": jk_run(jk_text, start, join) == lb[-JOIN:] + first_letters[:JOIN],
            "_block": block, "_raw": raw_block, "_join_run": lb[-JOIN:] + first_letters[:JOIN]}
    return [("intro", new_intro)] + records[1:], info


def prove(old: list[tuple[str, str]], new: list[tuple[str, str]], block: str, raw_block: str,
          jk_text: str) -> list[str]:
    errors = []
    if [p for p, _ in old] != [p for p, _ in new]:
        errors.append("the records are not the same places")
    if old[1:] != new[1:]:
        errors.append("a record other than the intro changed")
    if not new[0][1].startswith(block) or new[0][1][len(block):] != old[0][1][len(FIRST):]:
        errors.append("with the block taken out, the intro is not Shamela's (but for its p. 75 marker)")
    if back_to_jk(block) != raw_block or raw_block not in jk_text:
        errors.append("the block is not JK's text cut as one piece")
    content = write_records(new)
    if read_records(content) != new:
        errors.append("reading and writing the file again does not give the same records")
    marks = re.findall(r'<page n="(\d+)"/>', "".join(t for _, t in new))
    if [int(m) for m in marks] != sorted(int(m) for m in marks) or len(set(marks)) != len(marks):
        errors.append("the page markers are not in order, each once")
    return errors


def new_entries(rows: list[dict]) -> list[dict]:
    """entries.csv with the intro starting on p. 73 and saying where its start comes from."""
    if not rows or rows[0]["place"] != "intro":
        raise SystemExit("entries.csv: the first row is not the intro")
    return [{**rows[0], "page": "73", "note": NOTE}] + rows[1:]


# ---------------------------------------------------------------- the run

def pinned_file(copy: str) -> tuple[Path, dict]:
    man = json.loads(r01.MANIFEST.read_text(encoding="utf-8"))
    entry = man["openiti"]["copies"][copy]
    f = next(f for f in entry["files"] if not f["path"].endswith(".yml"))
    path = RAW_DIR / "rijal" / f["path"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]:
        raise SystemExit(f"{f['path']}: not the file the download manifest pinned")
    return path, {"repo": entry["repo"], "commit": entry["commit"], "path": f["path"], "sha256": f["sha256"]}


def run(check_only: bool, folder: Path = r01.OUT_DIR) -> dict:
    vol = folder / r01.FILE
    old = read_records(vol.read_text(encoding="utf-8"))
    edition = json.loads((folder / "edition.json").read_text(encoding="utf-8"))
    jk_path, jk_pin = pinned_file(FILL)
    shia_path, shia_pin = pinned_file(CHECK)
    jk_text = openiti_text(jk_path.read_text(encoding="utf-8"))
    base = {"script": SCRIPT, "version": VERSION, "errors": []}
    if edition.get("filled"):
        # filled already: the stored block must be JK's text as cut, and the rest as before
        intro = old[0][1]
        done = edition["filled"][0]
        block = intro[:done["characters"]]
        ok = old[0][0] == "intro" and intro.startswith(START) and back_to_jk(block) in jk_text
        return base | {"written": "unchanged: filled already" if ok else "not written: the filled intro is not JK's text",
                       "errors": [] if ok else ["the filled intro is not JK's text"], "fill": done}
    new, info = fill(old, jk_text)
    errors = prove(old, new, info["_block"], info["_raw"], jk_text)
    shia_letters = letters(openiti_text(shia_path.read_text(encoding="utf-8")))[0]
    info["check"] = {"copy": CHECK, "share_of_8_letter_runs_found": ngram_share(letters(info["_raw"])[0], shia_letters),
                     "join_reads_on": info["_join_run"] in shia_letters}
    if not info["join_reads_on_in_jk"]:
        errors.append("the join does not read on in JK's text")
    rows = read_csv(folder / "entries.csv")
    rows2 = new_entries(rows)
    fill_doc = {k: v for k, v in info.items() if not k.startswith("_")} | {
        "file": jk_pin, "decided_by": "omer-Iqbal", "decided_on": "2026-12-23", "script": f"{SCRIPT} {VERSION}",
        "how": "inserted at the start of the record intro, as JK has it (OpenITI's markup kept; the app hides it); "
               "JK's page markers written as ours where JK has them; Shamela's p. 75 marker, at the start of its "
               "text, taken out, since the print turns to p. 75 inside the block"}
    edition["filled"] = [fill_doc]
    edition["text"]["added"].append(f"pp. 73-74 and the start of p. 75 from {FILL} ({SCRIPT}; edition.json 'filled')")
    edition["other_copies"][FILL] += "; used for pp. 73-74 and the start of p. 75 (r04)"
    edition["other_copies"][CHECK] += "; the check on the text taken from JK (r04)"
    contents = {r01.FILE: write_records(new).encode("utf-8"),
                "entries.csv": csv_bytes(r01.ENTRY_FIELDS, rows2),
                "edition.json": json_bytes(edition)}
    written = "not written: errors" if errors else "checked, not written" if check_only else "written"
    if not errors and not check_only:
        for name, b in contents.items():
            (folder / name).write_bytes(b)
    return base | {"written": written, "errors": errors, "fill": fill_doc,
                   "entry_rows_changed": sum(a != b for a, b in zip(rows, rows2))}


def write_report(r: dict, path: Path) -> None:
    f = r.get("fill", {})
    L = [f"# r04 Taqrib al-Tahdhib: the preface's start from JK (v{VERSION})", "",
         f"data/text: {r['written']}. Counts and places only; no text.", ""]
    for k in ("record", "copy", "pages", "letters", "letters_on_page_75", "characters", "join_reads_on_in_jk",
              "jk_before_the_block_holds_letters", "check", "file"):
        if k in f:
            L.append(f"- {k.replace('_', ' ')}: {f[k]}")
    if "entry_rows_changed" in r:
        L.append(f"- entries.csv rows changed: {r['entry_rows_changed']}")
    L += [f"- error: {e}" for e in r["errors"]]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(r, indent=1, ensure_ascii=True) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="everything but the writing")
    r = run(ap.parse_args(argv).check)
    path = REPORTS_DIR / "r04_taqrib_fill.md"
    if "entry_rows_changed" in r:       # once filled, the report of the run that filled it stays
        write_report(r, path)
    f = r.get("fill", {})
    print(f"taqrib fill: {f.get('letters', 0)} letters on pp. {f.get('pages')}; data/text {r['written']}; "
          f"errors {len(r['errors'])}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
