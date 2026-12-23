"""d22 - al-Nihaya: the texts' roots linked to its entries (roots.csv), and each hadith phrase Ibn
al-Athir quotes linked to our hadith that have it (hadith.csv), written to data/text.

The user (2026-12-21): a script that decides links writes its answer into data/text once, beside the
text; the database only copies it (d13_mufradat_nihaya_db.py). The text is read, never changed.

roots.csv: as for Lisan and al-Mufradat (dict_links).

hadith.csv: Ibn al-Athir sets the words of the hadith he explains in guillemets, (U+00AB ... U+00BB),
some 20,000 in all. Each quotation of two words or more in an entry is looked for in our hadith,
letters only (dict_links.fold), word by word:
    whole   the whole quotation, in a hadith (at most MAX_HITS hadith: a phrase found in more is too
            common to say which one Ibn al-Athir means, and is left out); a quotation of two words
            only when one of them has the entry's root
    part    otherwise, three words of it in a row, among them a word with the entry's letters, in a
            hadith where one of the three has the entry's root (the hadith's wording differs a little)
Columns: place, quote (its order in the entry: the n-th match of QUOTE), hadith_key, first, last (the
words' positions in our hadith), positions (the words there whose root is a key of the entry, ';'
between them: the words Ibn al-Athir explains; empty for a whole quotation whose words our analysis
files under other roots, kept for review), rule.
So a hadith word can open al-Nihaya at the place where Ibn al-Athir explains it in that hadith.

Usage (from the project root, after d21, h01 and h02)
    python code/pipeline/d22_nihaya_links.py [--replace]

Writes
    data/text/dictionaries/nihaya/ilmiyya-1399/roots.csv, hadith.csv. A different file already
        there stops the script unless --replace (the user's yes).
    output/reports/d22_nihaya_links.md, .json   counts and Buckwalter keys only, never text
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
from d21_nihaya_import import WORK  # noqa: E402
from hc_import import read_records  # noqa: E402

SCRIPT = "d22_nihaya_links.py"
VERSION = "1.0"
HADITH_FIELDS = ["place", "quote", "hadith_key", "first", "last", "positions", "rule"]
QUOTE = re.compile("\u00ab([^\u00ab\u00bb]{1,600})\u00bb")
MAX_HITS = 20


def letters_ar(key: str) -> str:
    """A root key's letters in Arabic, folded, without A (a hamza is written many ways)."""
    from arabic import BUCKWALTER
    return dict_links.fold("".join(chr(BUCKWALTER[c]) for c in key if c in BUCKWALTER and c != "A"))


def has_letters(word: str, letters: str) -> bool:
    it = iter(word)
    return all(ch in it for ch in letters)


class Hadith:
    """Our hadith, word by word (folded), with each word's roots and an index of word pairs."""

    def __init__(self, con: sqlite3.Connection):
        self.words: dict[str, list[tuple[int, str]]] = defaultdict(list)
        for k, p, t in con.execute("SELECT hadith_key, position, text FROM hadith_word ORDER BY hadith_key, position"):
            self.words[k].append((p, "".join(dict_links.words(t))))
        self.roots: dict[tuple[str, int], set[str]] = defaultdict(set)
        for k, p, r in con.execute("SELECT hadith_key, position, root_bw FROM hadith_morph "
                                   "WHERE segment_type = 'STEM' AND root_bw <> ''"):
            self.roots[(k, p)].add(r)
        self.pairs: dict[tuple[str, str], list[tuple[str, int]]] = defaultdict(list)
        for k, ws in self.words.items():
            for i in range(len(ws) - 1):
                self.pairs[(ws[i][1], ws[i + 1][1])].append((k, i))

    def find(self, ws: list[str]) -> list[tuple[str, int]]:
        """(hadith, index of the first word) wherever the words ws stand in a row."""
        out = []
        for k, i in self.pairs.get((ws[0], ws[1]), []):
            seq = self.words[k]
            if i + len(ws) <= len(seq) and all(seq[i + j][1] == ws[j] for j in range(2, len(ws))):
                out.append((k, i))
        return out


def match(quote: list[str], keys: set[str], letters: list[str], h: Hadith) -> tuple[str, list[tuple]]:
    """('whole' | 'part' | 'common' | '', [(hadith, first, last, [positions with the entry's root])])."""
    def located(k, i, n):
        seq = h.words[k]
        pos = [seq[i + j][0] for j in range(n) if h.roots.get((k, seq[i + j][0]), set()) & keys]
        return k, seq[i][0], seq[i + n - 1][0], pos
    hits = h.find(quote)
    if len(hits) > MAX_HITS:
        return "common", []
    if hits:
        found = [located(k, i, len(quote)) for k, i in hits]
        if len(quote) >= 3 or any(f[3] for f in found):
            return "whole", found
    if len(quote) < 3:
        return "", []
    out, seen = [], set()
    for s in range(len(quote) - 2):
        win = quote[s:s + 3]
        if not any(has_letters(w, x) for w in win for x in letters):
            continue
        hs = h.find(win)
        if len(hs) > MAX_HITS:
            continue
        for k, i in hs:
            f = located(k, i, 3)
            if f[3] and (k, f[1]) not in seen:
                seen.add((k, f[1]))
                out.append(f)
    return ("part", out) if out else ("", [])


def run(replace: bool, folder: Path | None = None, db: Path = CONTENT_DB) -> dict:
    folder = folder or WORK.text_dir()
    all_rows = dict_text.read_csv(folder / "entries.csv")
    entries = [r for r in all_rows if r["kind"] == "entry"]
    con = sqlite3.connect(db)
    try:
        texts = {"quran": Counter(dict(con.execute(
            "SELECT root, count(*) FROM word_root WHERE source = 'QAC' GROUP BY root"))),
                 "hadith": Counter(dict(con.execute(
                     "SELECT root_bw, count(*) FROM hadith_morph WHERE segment_type = 'STEM' AND root_bw <> '' "
                     "GROUP BY root_bw")))}
        h = Hadith(con)
    finally:
        con.close()
    rows, found = dict_links.link([(e["place"], e["root_bw"]) for e in entries], set().union(*texts.values()))
    errors = dict_links.check(rows, {e["place"] for e in entries})
    keys_of: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        keys_of[r["place"]].add(r["root_bw"])
    for e in entries:
        if e["text_in"]:
            keys_of[e["text_in"]] |= keys_of[e["place"]]
    kind = {r["place"]: r["kind"] for r in all_rows}

    hrows = []
    c: Counter = Counter()
    for f in sorted(folder.glob("text-*.md")):
        for place, text in read_records(f.read_text(encoding="utf-8")):
            if kind.get(place) != "entry":
                c["quotations outside the entries"] += len(QUOTE.findall(text))
                continue
            keys = keys_of[place]
            letters = [letters_ar(k) for k in keys]
            for n, m in enumerate(QUOTE.finditer(text), 1):
                q = dict_links.words(m[1])
                c["quotations"] += 1
                if len(q) < 2:
                    c["one word: not looked for"] += 1
                    continue
                rule, hits = match(q, keys, letters, h)
                c[f"rule {rule or 'not found'}"] += 1
                for k, first, last, pos in hits:
                    hrows.append({"place": place, "quote": n, "hadith_key": k, "first": first, "last": last,
                                  "positions": ";".join(map(str, pos)), "rule": rule})
    contents = {"roots.csv": dict_text.csv_bytes(dict_links.FIELDS, rows),
                "hadith.csv": dict_text.csv_bytes(HADITH_FIELDS, hrows)}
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
    located = {(r["hadith_key"], p) for r in hrows for p in r["positions"].split(";") if p}
    disagree = Counter(r["place"] for r in hrows if not r["positions"])
    return {
        "script": SCRIPT, "version": VERSION, "written": written, "errors": errors[:50],
        "entries": len(entries), "root_links": len(rows), "keys": len(rule_of),
        "keys_by_rule": dict(Counter(rule_of.values())), "entries_without_key": found["no_key"],
        "entries_linked": len({r["place"] for r in rows}), "texts": by_text,
        "quotations": dict(c), "links": len(hrows), "links_by_rule": dict(Counter(r["rule"] for r in hrows)),
        "hadith_with_a_link": len({r["hadith_key"] for r in hrows}),
        "entries_with_a_link": len({r["place"] for r in hrows if r["positions"]}),
        "hadith_words_located": len(located),
        "whole_without_root_word": sum(disagree.values()),
        "entries_most_whole_without_root_word": disagree.most_common(40),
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
    L += ["## Hadith quotations (hadith.csv)", "",
          f"- quotations: {r['quotations']}",
          f"- links: {r['links']} {r['links_by_rule']}; hadith with a link: {r['hadith_with_a_link']}; entries with a "
          f"link: {r['entries_with_a_link']}; hadith words located: {r['hadith_words_located']}",
          f"- whole quotations none of whose words our analysis files under the entry's root (for review): "
          f"{r['whole_without_root_word']}; entries with most: "
          + ", ".join(f"`{p}` {n}" for p, n in r["entries_most_whole_without_root_word"])]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(r, indent=1), encoding="utf-8")


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--replace", action="store_true", help="overwrite different link files (the user's yes)")
    r = run(ap.parse_args().replace)
    write_report(r, REPORTS_DIR / "d22_nihaya_links.md")
    print(f"{r['written']}: {r['root_links']} root links ({r['entries_linked']} of {r['entries']} entries); "
          f"quotations {r['quotations']}; links {r['links_by_rule']}; hadith words located {r['hadith_words_located']}")
    for name, t in r["texts"].items():
        print(f"  {name}: {t['roots']} roots, words by rule {t['words_by_rule']}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
