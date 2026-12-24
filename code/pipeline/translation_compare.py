"""Compare two copies of one Quran translation, word by word (code/docs/translation-editions.md).

The user's question (2026-12-24): do the copies of a translation differ in anything that matters?
If not, the app lists only the printed one.

Pairs compared
    every edition that data/overrides/translations.csv calls a copy (duplicate_of), with the one kept;
    ALSO, two works that share much of their text but are not copies.
A survey of all other pairs in one language says how many words they share, so that a copy nobody
marked is seen.

How
    An edition's words are its letters and digits, without note numbers, markup, accents and
    apostrophes (13's words_of). Neighbouring ayahs that differ are compared as one piece, so words
    that only stand in the next ayah are not a difference. Each place that differs is of one kind:
        joined          the same letters, joined, hyphenated or spaced otherwise
        God/Allah       the same but for "God" and "Allah"
        one letter      each word with one letter more, less or other (longer than three letters)
        words           other words, words left out or added

Writes (counts in the .md; the .csv is the list for the user)
    output/reports/translation_compare.md
    output/reports/translation_compare.csv    copy, kept, ayah, kind, the copy's words, the kept words

Usage (from the project root, after 08, 13 and 14)
    python code/pipeline/translation_compare.py
"""

from __future__ import annotations

import csv
import difflib
import itertools
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

VERSION = "1.0"
SCRIPT = "translation_compare.py"
KINDS = ["joined", "God/Allah", "one letter", "words"]
ALSO = [("en.maududi-meaning-quran", "en.maududi-towards-understanding-quran")]
SHARED = 0.7        # the survey lists the pairs that share at least this part of their words
FIELDS = ["copy", "kept", "ayah", "kind", "copy_words", "kept_words"]
TAG = re.compile(r"<[^>]*>")
words_of = common.load_script("13_corpus_editions.py").words_of

Key = tuple[int, int]
Word = tuple[Key, str]


def words(text: str) -> list[str]:
    return words_of(TAG.sub("", text))


def one_letter(a: str, b: str) -> bool:
    """The same word, or one letter more, less or other in a word of more than three."""
    if a == b:
        return True
    if min(len(a), len(b)) <= 3 or abs(len(a) - len(b)) > 1:
        return False
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:]


def kind(a: list[str], b: list[str]) -> str:
    x, y = "".join(a), "".join(b)
    if x == y:
        return "joined"
    if x.replace("allah", "god") == y.replace("allah", "god"):
        return "God/Allah"
    if len(a) == len(b) and all(map(one_letter, a, b)):
        return "one letter"
    return "words"


def pieces(a: dict[Key, list[str]], b: dict[Key, list[str]]) -> list[tuple[list[Word], list[Word]]]:
    """The ayahs that differ, neighbours in one surah together, as the two lists of words."""
    out: list[tuple[list[Word], list[Word]]] = []
    last = None
    for n, k in enumerate(sorted(a.keys() & b.keys())):
        if a[k] == b[k]:
            continue
        if last != (n - 1, k[0]):
            out.append(([], []))
        out[-1][0].extend((k, w) for w in a[k])
        out[-1][1].extend((k, w) for w in b[k])
        last = (n, k[0])
    return out


def places(a: dict[Key, list[str]], b: dict[Key, list[str]]) -> list[tuple[Key, str, list[str], list[str]]]:
    """Every place where the two differ: its ayah, its kind, a's words and b's."""
    out = []
    for p, q in pieces(a, b):
        x, y = [w for _, w in p], [w for _, w in q]
        for op, i, j, k, m in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
            if op != "equal":
                out.append((q[k][0] if k < m else p[i][0], kind(x[i:j], y[k:m]), x[i:j], y[k:m]))
    return out


def shared(a: dict[Key, list[str]], b: dict[Key, list[str]]) -> float:
    """The part of the words that both have, ayah by ayah, in any order."""
    both = a.keys() & b.keys()
    most = sum(max(len(a[k]), len(b[k])) for k in both)
    return sum(sum((Counter(a[k]) & Counter(b[k])).values()) for k in both) / most if most else 0.0


def summary(name: str, a: dict[Key, list[str]], b: dict[Key, list[str]], found: list) -> list[str]:
    both = a.keys() & b.keys()
    total = sum(len(b[k]) for k in both)
    lines = [f"### {name}", "", f"- ayahs with the same words: {sum(a[k] == b[k] for k in both):,} of {len(both):,}",
             f"- words of the kept edition: {total:,}", "", "| Kind | Places | Words | Part of the text |",
             "| --- | --- | --- | --- |"]
    for w in KINDS:
        rows = [r for r in found if r[1] == w]
        n = sum(max(len(r[2]), len(r[3])) for r in rows)
        lines.append(f"| {w} | {len(rows):,} | {n:,} | {n / max(total, 1):.2%} |")
    left_out = [r for r in found if r[1] == "words"]
    lines += ["", f"- places where the kept edition lacks three words or more: "
                  f"{sum(len(r[2]) - len(r[3]) >= 3 for r in left_out):,}; where the copy does: "
                  f"{sum(len(r[3]) - len(r[2]) >= 3 for r in left_out):,}", ""]
    return lines


def run(db: Path = common.CONTENT_DB, reports: Path = common.REPORTS_DIR, also: list[tuple[str, str]] | None = None) -> int:
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    rows = con.execute("SELECT edition_id, language, duplicate_of FROM edition WHERE kind = 'translation' "
                       "AND edition_id NOT LIKE '%.own' ORDER BY edition_id").fetchall()
    text: dict[str, dict[Key, list[str]]] = defaultdict(dict)
    for e, s, a, t in con.execute("SELECT edition_id, surah_no, ayah_no, text FROM quran_translation_text"):
        text[e][(s, a)] = words(t)
    con.close()
    language = {e: lang for e, lang, _ in rows}
    copies = [(e, d) for e, _, d in rows if d]
    pairs = copies + [p for p in (ALSO if also is None else also) if p[0] in language and p[1] in language]

    lines = [f"# {SCRIPT} {VERSION}", "", "Counts only; every place is in translation_compare.csv.", "", "## Pairs", ""]
    listing = []
    for a, b in pairs:
        found = places(text[a], text[b])
        lines += summary(f"{a} with {b}" + ("" if (a, b) in copies else " (two works, both listed)"), text[a], text[b], found)
        listing += [[a, b, f"{k[0]}:{k[1]}", w, " ".join(x), " ".join(y)] for k, w, x, y in found]
        n = Counter(r[1] for r in found)
        print(f"  {a} with {b}: " + ", ".join(f"{w} {n[w]:,}" for w in KINDS))
    near = []
    for a, b in itertools.combinations(sorted(language), 2):
        if language[a] == language[b] and (a, b) not in pairs and (b, a) not in pairs:
            part = shared(text[a], text[b])
            if part >= SHARED:
                near.append(f"| {a} | {b} | {part:.1%} |")
    lines += [f"## Other pairs that share {SHARED:.0%} of their words or more", "", "| Edition | Edition | Shared |",
              "| --- | --- | --- |", *near]
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "translation_compare.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    with (reports / "translation_compare.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        w.writerows(listing)
    print(f"  {len(pairs)} pairs, {len(listing):,} places; {len(near)} other pairs share {SHARED:.0%} or more")
    print(f"Report: {reports / 'translation_compare.md'}")
    return 0


if __name__ == "__main__":
    common.utf8_console()
    sys.exit(run())
