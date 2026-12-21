"""d03 - Lisan al-'Arab: the roots of the texts linked to its entries, written to data/text (roots.csv).

The user (2026-12-21): a script that decides links writes its answer into data/text once, beside the
text; the database only copies it (d04_lisan_db.py). The text is not read or changed here: only
entries.csv (each entry's root as printed, in Buckwalter) and the roots the texts use.

A root key is QAC's spelling of a root: hamza A, alif maqsura y, letters only (the Quran's from
word_root, 03; the hadith's from hadith_morph, h02). Each entry's root as printed gives its keys:
    exact          its hamza seats (> < & } ') written A and a final alif maqsura (Y) written y
    hamza_chapter  a final bare alif in the hamza chapter (between the first and the last entry whose
                   root ends in a hamza seat) is a hamza written without its seat (ftA, fata'a)
    alif           a final bare alif elsewhere is a weak letter: Lisan files a root ending in w or y
                   under one heading written with alif (dEA for dEw, HyA for Hyy), so the entry
                   has both keys, the one ending in w and the one ending in y
    (no key)       a bare alif or madda inside the root or at its start: a word, not a root
                   (ASTbl, HAl); listed in the report
For each key only the first of these rules that finds an entry links it. Then each root a text uses
that no entry has is linked by the first of:
    weak_variant   the final w written y, or y written w (as Salmone, 06)
    reduplicated   a doubled four-letter root (zlzl) to the doubled three-letter root (zll), the
                   entry Lisan files it in
Several entries with one key are linked in the book's order (rank 1, 2, ...). Every entry is linked
under its own keys whether or not a text uses them, so a text added later needs no new link for those.
Roots of the texts left without a link are listed in the report with their word counts, and with any
line in the volumes that starts with a heading of those letters ("root:") which the import did not
cut: for the user's review, never linked here.

Checks (any failure: nothing written)
    every key uses only QAC's letters; every place is an entry of entries.csv; no key lists a place
    twice; ranks run 1, 2, ... in the book's order

Usage (from the project root, after 03 and h02)
    python code/pipeline/d03_lisan_roots.py [--check] [--replace]

Writes
    data/text/dictionaries/lisan-al-arab/dar-sadir-1414/roots.csv   root_bw, rank, place, rule; sorted
        by key, then rank. A different file already there stops the script unless --replace (the
        user's yes).
    output/reports/d03_lisan_roots.md, .json    counts and Buckwalter keys only, never text
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d01_lisan_import as d01  # noqa: E402
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402
from hc_import import read_records  # noqa: E402

SCRIPT = "d03_lisan_roots.py"
VERSION = "0.1"
FIELDS = ["root_bw", "rank", "place", "rule"]
QAC_LETTERS = set("$*ADEHSTZbdfghjklmnqrstvwxyz")
SEATS = "><&}'"
ENTRY_RULES = ["exact", "hamza_chapter", "alif"]       # in this order, per key
TEXT_RULES = ["weak_variant", "reduplicated"]         # in this order, for a text root no entry has
PAGE_N = re.compile(r'<page n="([^"<>]*)"/>')


# ---------------------------------------------------------------- keys (tested)

def entry_keys(root: str, in_hamza_chapter: bool) -> list[tuple[str, str]]:
    """(key, rule) for an entry's root as printed; [] when it is not a root (a bare alif or madda
    inside it or at its start)."""
    if not root or "A" in root[:-1] or "|" in root:
        return []
    key = re.sub(f"[{re.escape(SEATS)}]", "A", root)
    if root[-1] == "A":
        if in_hamza_chapter:
            return [(key, "hamza_chapter")]
        return [(key[:-1] + "w", "alif"), (key[:-1] + "y", "alif")]
    if root[-1] == "Y":
        key = key[:-1] + "y"
    return [(key, "exact")]


def weak_variant(root: str) -> str | None:
    """The root with its final w written y, or y written w."""
    return root[:-1] + {"w": "y", "y": "w"}[root[-1]] if len(root) >= 3 and root[-1] in "wy" else None


def reduplicated(root: str) -> str | None:
    """zlzl -> zll: the doubled three-letter root a doubled four-letter one is filed under."""
    return root[:2] + root[1] if len(root) == 4 and root[:2] == root[2:] and root[0] != root[1] else None


def hamza_chapter(roots: list[str]) -> tuple[int, int]:
    """First and last index of the entries whose root ends in a hamza seat."""
    at = [i for i, r in enumerate(roots) if r and r[-1] in SEATS]
    return (min(at), max(at)) if at else (0, -1)


def link(entries: list[tuple[str, str]], text_roots: set[str]) -> tuple[list[dict], dict]:
    """Rows of roots.csv for [entries] ((place, root as printed), in the book's order) and the text
    roots, and what was found: {"no_key": [...], "unlinked": [...], "rule_of": {key: rule}}."""
    lo, hi = hamza_chapter([r for _, r in entries])
    found: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    no_key = []
    for i, (place, root) in enumerate(entries):
        keys = entry_keys(root, lo <= i <= hi)
        if not keys:
            no_key.append(root)
        for key, rule in keys:
            found[key][rule].append(place)
    links: dict[str, tuple[str, list[str]]] = {}
    for key, by_rule in found.items():
        rule = next(r for r in ENTRY_RULES if r in by_rule)
        links[key] = (rule, by_rule[rule])
    unlinked = []
    for root in sorted(text_roots - links.keys()):
        for rule, other in (("weak_variant", weak_variant(root)), ("reduplicated", reduplicated(root))):
            if other in links and links[other][0] in ENTRY_RULES:
                links[root] = (rule, links[other][1])
                break
        else:
            unlinked.append(root)
    rows = [{"root_bw": key, "rank": n, "place": place, "rule": rule}
            for key, (rule, places) in sorted(links.items()) for n, place in enumerate(places, 1)]
    return rows, {"no_key": no_key, "unlinked": unlinked, "rule_of": {k: r for k, (r, _) in links.items()}}


def check(rows: list[dict], places: set[str]) -> list[str]:
    errors = []
    seen: dict[str, list[int]] = defaultdict(list)
    for r in rows:
        if not r["root_bw"] or set(r["root_bw"]) - QAC_LETTERS:
            errors.append(f"{r['root_bw']!r}: not a QAC root key")
        if r["place"] not in places:
            errors.append(f"{r['root_bw']} -> {r['place']}: not an entry")
        seen[r["root_bw"]].append(r["rank"])
    if len({(r["root_bw"], r["place"]) for r in rows}) != len(rows):
        errors.append("a key lists a place twice")
    errors += [f"{k}: ranks {v}" for k, v in seen.items() if v != list(range(1, len(v) + 1))]
    return errors


def csv_bytes(rows: list[dict]) -> bytes:
    out = io.StringIO()
    w = csv.DictWriter(out, FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


def uncut_headings(texts: list[tuple[str, str]], wanted: set[str]) -> dict[str, list[str]]:
    """For each wanted root key, the pages ('V:P') where a line starts with a heading of its letters
    that is inside an entry (not cut). [texts]: (place, text) of the volume records, in order."""
    out: dict[str, list[str]] = defaultdict(list)
    page = ""
    for _place, text in texts:
        at = 0
        for m in d01.HEAD.finditer(text):
            marks = PAGE_N.findall(text, at, m.start())
            page = marks[-1] if marks else page
            at = m.start()
            if m.start() == 0:
                continue        # the record's own heading
            root = d01.bw(re.sub(f"[{d01.MARKS}]", "", m[2]))
            for key, _ in entry_keys(root, False) + entry_keys(root, True):
                if key in wanted and page not in out[key]:
                    out[key].append(page)
        marks = PAGE_N.findall(text, at)
        page = marks[-1] if marks else page
    return dict(out)


# ---------------------------------------------------------------- run

def text_roots(con: sqlite3.Connection) -> dict[str, Counter]:
    """The roots each text uses, with word counts: the Quran's (QAC) and, when built, the hadith's."""
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    out = {"quran": Counter(dict(con.execute(
        "SELECT root, count(*) FROM word_root WHERE source = 'QAC' GROUP BY root")))}
    if "hadith_morph" in have:
        out["hadith"] = Counter(dict(con.execute(
            "SELECT root_bw, count(*) FROM hadith_morph WHERE segment_type = 'STEM' AND root_bw <> '' "
            "GROUP BY root_bw")))
    return out


def run(check_only: bool, replace: bool, folder: Path = d01.TEXT_DIR, db: Path = CONTENT_DB) -> dict:
    with (folder / "entries.csv").open(encoding="utf-8", newline="") as f:
        entries = [(r["place"], r["root_bw"]) for r in csv.DictReader(f) if r["kind"] == "entry"]
    con = sqlite3.connect(db)
    try:
        texts = text_roots(con)
    finally:
        con.close()
    rows, found = link(entries, set().union(*texts.values()))
    errors = check(rows, {p for p, _ in entries})
    path = folder / "roots.csv"
    content = csv_bytes(rows)
    if errors:
        written = "not written: errors"
    elif path.exists() and path.read_bytes() == content:
        written = "unchanged"
    elif check_only:
        written = "not written (--check)"
    elif path.exists() and not replace:
        raise SystemExit(f"{path.relative_to(PROJECT_ROOT).as_posix()} differs from what this run would write: "
                         "nothing written. Run with --replace only after the user's yes.")
    else:
        path.write_bytes(content)
        written = "written"
    unlinked = set(found["unlinked"])
    records = []
    for vol in sorted(folder.glob("vol-[0-9][0-9].md")):
        records += read_records(vol.read_bytes().decode("utf-8"))
    uncut = uncut_headings(records, unlinked)
    rule_of = found["rule_of"]
    by_text = {}
    for name, counts in texts.items():
        roots = Counter(rule_of.get(k, "unlinked") for k in counts)
        words = Counter()
        for k, n in counts.items():
            words[rule_of.get(k, "unlinked")] += n
        by_text[name] = {"roots": len(counts), "words": sum(counts.values()), "roots_by_rule": dict(roots),
                         "words_by_rule": dict(words),
                         "unlinked": sorted(((k, counts[k], uncut.get(k, [])) for k in counts if k in unlinked),
                                            key=lambda x: (-x[1], x[0]))}
    keys_by_entries = Counter(min(len([r for r in rows if r["root_bw"] == k]), 3) for k in rule_of)
    return {
        "script": SCRIPT, "version": VERSION, "written": written, "errors": errors,
        "entries": len(entries), "rows": len(rows), "keys": len(rule_of),
        "keys_by_rule": dict(Counter(rule_of.values())),
        "keys_with_entries": {("3+" if n == 3 else str(n)): c for n, c in sorted(keys_by_entries.items())},
        "entries_without_key": found["no_key"],
        "entries_linked": len({r["place"] for r in rows}),
        "texts": by_text,
    }


def write_report(r: dict, path: Path) -> None:
    lines = [f"# {SCRIPT} v{VERSION}", "",
             f"roots.csv: {r['written']}. {r['rows']} links: {r['keys']} root keys to {r['entries_linked']} of the "
             f"{r['entries']} entries.", "",
             "| keys by rule | count |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(r["keys_by_rule"].items())]
    lines += ["", "Entries per key: " + ", ".join(f"{k}: {v}" for k, v in r["keys_with_entries"].items()), "",
              f"Entries with no key ({len(r['entries_without_key'])}, a bare alif or madda inside the root or at its "
              "start): " + ", ".join(f"`{x}`" for x in r["entries_without_key"]), ""]
    for name, t in r["texts"].items():
        lines += [f"## {name.capitalize()}", "",
                  f"{t['roots']} roots, {t['words']} words.", "",
                  "| rule | roots | words |", "|---|---:|---:|"]
        lines += [f"| {k} | {t['roots_by_rule'][k]} | {t['words_by_rule'][k]} |" for k in sorted(t["roots_by_rule"])]
        lines += ["", f"Unlinked roots ({len(t['unlinked'])}), with their words and any page where a line starts "
                  "with a heading of those letters that the import did not cut:", ""]
        lines += ["| root | words | uncut heading on |", "|---|---:|---|"]
        lines += [f"| `{k}` | {n} | {', '.join(pages)} |" for k, n, pages in t["unlinked"]]
        lines.append("")
    if r["errors"]:
        lines += ["## Errors", ""] + [f"- {e}" for e in r["errors"][:50]]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(r, indent=1), encoding="utf-8")


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="everything but writing roots.csv")
    ap.add_argument("--replace", action="store_true", help="overwrite a different roots.csv (user's yes)")
    args = ap.parse_args()
    r = run(args.check, args.replace)
    write_report(r, REPORTS_DIR / "d03_lisan_roots.md")
    print(f"roots.csv: {r['written']}; {r['rows']} links, {r['keys']} keys, {r['entries_linked']} of "
          f"{r['entries']} entries; keys by rule {r['keys_by_rule']}")
    for name, t in r["texts"].items():
        print(f"  {name}: {t['roots']} roots; unlinked {len(t['unlinked'])} roots, "
              f"{t['words_by_rule'].get('unlinked', 0)} of {t['words']} words")
    if r["errors"]:
        print(f"{len(r['errors'])} errors: see the report")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
