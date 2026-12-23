"""d12 - al-Mufradat: the texts' roots linked to its entries (roots.csv), and each verse al-Raghib cites
linked to the Quran's words it explains (quran.csv), written to data/text.

The user (2026-12-21): a script that decides links writes its answer into data/text once, beside the
text; the database only copies it (d13_mufradat_nihaya_db.py). The text is read, never changed.

roots.csv: as for Lisan (dict_links: d03's rules; a two-letter heading is also the doubled root).

quran.csv: al-Raghib follows each verse he quotes with its reference, "[surah name/ ayah]" (the
editor's), 8,000 or so. For each reference inside an entry:
    place, ref      the entry and the reference's order in it (1, 2, ...: the n-th match of REF)
    surah, ayah, last_ayah   the verse (a range "a- b" gives its last ayah)
    word_ids        the words of that verse (or range) whose QAC root is a key of the entry, ';'
                    between them: the words al-Raghib cites the verse for
    found           words: some word has the entry's root; none: no word of the verse has it (the
                    verse is cited for another word, or our analysis files the word under another
                    root: listed in the report for review); surah: the name is not one we know
So a Quran word can open al-Mufradat at the place where al-Raghib quotes its own verse.

Usage (from the project root, after d11 and 03)
    python code/pipeline/d12_mufradat_links.py [--replace]

Writes
    data/text/dictionaries/mufradat/dar-al-qalam-1412/roots.csv, quran.csv. A different file already
        there stops the script unless --replace (the user's yes).
    output/reports/d12_mufradat_links.md, .json   counts and Buckwalter keys only, never text
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dict_links  # noqa: E402
import dict_text  # noqa: E402
from common import CONTENT_DB, REPORTS_DIR, utf8_console  # noqa: E402
from d11_mufradat_import import WORK  # noqa: E402
from hc_import import read_records  # noqa: E402

SCRIPT = "d12_mufradat_links.py"
VERSION = "1.0"
QURAN_FIELDS = ["place", "ref", "surah", "ayah", "last_ayah", "word_ids", "found"]
DIGIT = "0-9\u0660-\u0669\u06F0-\u06F9"            # the editor writes Arabic-Indic digits
REF = re.compile(f"\\[([^\\[\\]/{DIGIT}]{{2,40}})/\\s*([{DIGIT}]+)(?:\\s*-\\s*([{DIGIT}]+))?[^\\[\\]]{{0,20}}\\]")
SURA = "\u0633\u0648\u0631\u0629"                     # "surah"
AL = "\u0627\u0644"
# Names al-Raghib's editor uses that are not in our list: 'Amma (78) and al-Dahr (76).
ALIASES = {"\u0639\u0645": 78, AL + "\u062F\u0647\u0631": 76, "\u062F\u0647\u0631": 76}


def name_key(s: str) -> str:
    k = dict_links.fold(s).replace(" ", "")
    s = dict_links.fold(SURA)
    return k[len(s):] if k.startswith(s) else k


def surah_names(con: sqlite3.Connection) -> dict[str, int]:
    out = dict(ALIASES)
    for no, name in con.execute("SELECT surah_no, name FROM surah_name WHERE language = 'ar'"):
        k = name_key(name)
        out[k] = no
        out[k[2:] if k.startswith(AL) else AL + k] = no
    return out


def references(text: str, names: dict[str, int]) -> list[tuple[int, int | None, int | None, int | None]]:
    """(order in the text from 1, surah, first ayah, last ayah) of each reference; surah None when
    the name is not known."""
    out = []
    for n, m in enumerate(REF.finditer(text), 1):
        first = int(m[2])
        last = int(m[3]) if m[3] and int(m[3]) > first else first
        out.append((n, names.get(name_key(m[1])), first, last))
    return out


def run(replace: bool, folder: Path | None = None, db: Path = CONTENT_DB) -> dict:
    folder = folder or WORK.text_dir()
    entries = [r for r in dict_text.read_csv(folder / "entries.csv") if r["kind"] == "entry"]
    con = sqlite3.connect(db)
    try:
        texts = {"quran": Counter(dict(con.execute(
            "SELECT root, count(*) FROM word_root WHERE source = 'QAC' GROUP BY root")))}
        hadith = Counter(dict(con.execute(
            "SELECT root_bw, count(*) FROM hadith_morph WHERE segment_type = 'STEM' AND root_bw <> '' "
            "GROUP BY root_bw")))
        if hadith:
            texts["hadith"] = hadith
        names = surah_names(con)
        verse_words: dict[tuple[int, int], list[tuple[int, str]]] = defaultdict(list)
        for s, a, wid, root in con.execute(
                "SELECT w.surah_no, w.ayah_no, w.word_id, r.root FROM word w JOIN word_root r ON r.word_id = w.word_id "
                "WHERE r.source = 'QAC' ORDER BY w.word_id"):
            verse_words[(s, a)].append((wid, root))
    finally:
        con.close()
    rows, found = dict_links.link([(e["place"], e["root_bw"]) for e in entries], set().union(*texts.values()))
    errors = dict_links.check(rows, {e["place"] for e in entries})
    keys_of: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        keys_of[r["place"]].add(r["root_bw"])
    for e in entries:                     # a title-only entry's text is in another record (text_in)
        if e["text_in"]:
            keys_of[e["text_in"]] |= keys_of[e["place"]]

    kind = {r["place"]: r["kind"] for r in dict_text.read_csv(folder / "entries.csv")}
    qrows = []
    outside = 0
    missed: Counter = Counter()
    for f in sorted(folder.glob("text-*.md")):
        for place, text in read_records(f.read_text(encoding="utf-8")):
            refs = references(text, names)
            if kind.get(place) != "entry":
                outside += len(refs)
                continue
            for n, surah, first, last in refs:
                if surah is None or (surah, first) not in verse_words:
                    qrows.append({"place": place, "ref": n, "surah": surah or "", "ayah": first, "last_ayah": last,
                                  "word_ids": "", "found": "surah" if surah is None else "verse"})
                    continue
                ids = [wid for a in range(first, last + 1) for wid, root in verse_words.get((surah, a), [])
                       if root in keys_of[place]]
                qrows.append({"place": place, "ref": n, "surah": surah, "ayah": first, "last_ayah": last,
                              "word_ids": ";".join(map(str, dict.fromkeys(ids))), "found": "words" if ids else "none"})
                if not ids:
                    missed[place] += 1
    contents = {"roots.csv": dict_text.csv_bytes(dict_links.FIELDS, rows),
                "quran.csv": dict_text.csv_bytes(QURAN_FIELDS, qrows)}
    written = "not written: errors" if errors else dict_text.write_files(folder, contents, replace)
    rule_of = found["rule_of"]
    by_text = {}
    for name, counts in texts.items():
        words = Counter()
        for k, n in counts.items():
            words[rule_of.get(k, "unlinked")] += n
        by_text[name] = {"roots": len(counts), "words": sum(counts.values()),
                         "roots_by_rule": dict(Counter(rule_of.get(k, "unlinked") for k in counts)),
                         "words_by_rule": dict(words),
                         "unlinked_top": sorted(((k, counts[k]) for k in counts if k not in rule_of),
                                                key=lambda x: -x[1])[:60]}
    linked_words = {int(w) for r in qrows for w in r["word_ids"].split(";") if w}
    return {
        "script": SCRIPT, "version": VERSION, "written": written, "errors": errors[:50],
        "entries": len(entries), "root_links": len(rows), "keys": len(rule_of),
        "keys_by_rule": dict(Counter(rule_of.values())), "entries_without_key": found["no_key"],
        "entries_linked": len({r["place"] for r in rows}), "texts": by_text,
        "references": len(qrows) + outside, "references_outside_entries": outside,
        "references_by_found": dict(Counter(r["found"] for r in qrows)),
        "entries_with_a_located_reference": len({r["place"] for r in qrows if r["found"] == "words"}),
        "quran_words_located": len(linked_words),
        "entries_most_none": missed.most_common(40),
    }


def write_report(r: dict, path: Path) -> None:
    L = [f"# {SCRIPT} v{VERSION}", "", "Counts and Buckwalter keys only, never text.", "",
         f"- written: {r['written']}; errors: {r['errors'] or 'none'}",
         f"- roots.csv: {r['root_links']} links, {r['keys']} keys, {r['entries_linked']} of {r['entries']} entries; "
         f"keys by rule {r['keys_by_rule']}",
         f"- entries with no key ({len(r['entries_without_key'])}): {r['entries_without_key']}", ""]
    for name, t in r["texts"].items():
        L += [f"## {name.capitalize()}", "", f"{t['roots']} roots, {t['words']} words.", "",
              "| rule | roots | words |", "|---|---:|---:|"]
        L += [f"| {k} | {t['roots_by_rule'][k]} | {t['words_by_rule'][k]} |" for k in sorted(t["roots_by_rule"])]
        L += ["", "Unlinked roots, most words first: " + ", ".join(f"`{k}` {n}" for k, n in t["unlinked_top"]), ""]
    L += ["## Verse references (quran.csv)", "",
          f"- references: {r['references']} ({r['references_outside_entries']} outside the entries)",
          f"- by what was found: {r['references_by_found']}",
          f"- entries with a located reference: {r['entries_with_a_located_reference']}; Quran words located: "
          f"{r['quran_words_located']}",
          "- entries with the most references whose verse has no word of the entry's root (for review): "
          + ", ".join(f"`{p}` {n}" for p, n in r["entries_most_none"])]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(r, indent=1), encoding="utf-8")


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--replace", action="store_true", help="overwrite different link files (the user's yes)")
    r = run(ap.parse_args().replace)
    write_report(r, REPORTS_DIR / "d12_mufradat_links.md")
    print(f"{r['written']}: {r['root_links']} root links ({r['entries_linked']} of {r['entries']} entries); "
          f"references {r['references_by_found']}; Quran words located {r['quran_words_located']}")
    for name, t in r["texts"].items():
        print(f"  {name}: {t['roots']} roots, words by rule {t['words_by_rule']}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
