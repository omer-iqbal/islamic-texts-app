"""t03 - The Quran quotations in the Arabic tafsirs, found once and written to data/text/tafsir/<ed>/quotes.csv.

A tafsir quotes the Quran on every page. This script finds each quotation in the passages of
data/text/tafsir/ (written by t01_tafsir_import.py) and the Quran words it gives, so that the app can
make it a link to the ayah. It changes no text: a quotation is a place in a passage's text (where it
starts and ends) and the Quran words it matches.

How a quotation is found. Words are compared by their letters only (tafsir_places.key), so that the
Uthmani spelling of our text and the ordinary spelling of the commentaries agree.
    ornate   the copy's own Quran brackets U+FD3F ... U+FD3E (al-Tabari, Ibn Kathir, al-Baghawi). Ayah numbers
             "(N)", footnote markers and tags inside have no letters and are skipped.
    paren    round brackets whose letters are nearly all voweled (Ibn Kathir quotes the ayah he is
             explaining so; a few in the others).
    plain    a run of words outside any bracket, tag or full stop that is a run of Quran words: the Kashshaf,
             al-Razi, al-Qurtubi and Abu Hayyan quote without marks. At least PLAIN_MIN words. The Kashshaf vowels its Quran
             quotations and little else, so there a run linked outside the passage's own ayahs must be
             voweled too (a hadith's words can have the letters of an ayah's).
A bracket's words must be a run of Quran words. If they are not, the longest run that opens the
bracket (3 words or more) is taken, and "how" ends in "+start".

Which place in the Quran, when the words occur more than once:
    reference  a reference "[name: N]" right after the quotation (a footnote marker may come
               between): the place in ayah N of the surah of that name (by ayah N alone when the
               name is not one of our surah names; by the named surah alone when the number is off)
    range      a place in the passage's own ayahs (the first one)
    surah      the place in the passage's surah nearest its ayahs
    unique     the only place in the whole Quran
A quotation with none of these is not linked; it is counted in the report. A bracket of one word, or
a round bracket that holds only a surah's name, is linked only by range or reference; a plain run shorter than PLAIN_ANYWHERE words only by range or
reference (the letters-only key lets a commentator's own phrase of five words, "anna Allaha yarzuqu
man yasha'u", pass for an ayah's "inna Allaha ...").

Files (with --write), data/text/tafsir/<edition>/quotes.csv, one row per quotation in text order:
    place, start, end, mark, surah, ayah, word, to_surah, to_ayah, to_word, how
    place is the passage's key; start and end are offsets in its text as stored (characters; the
    texts hold no character outside the Basic Multilingual Plane, which the script checks, so they
    are UTF-16 offsets too). word and to_word are the first and last word's position in its ayah
    (word.word_position). A Quran word whose key has no letters (such as "aw") cannot be compared,
    so a quotation that opens or ends with one is linked from the word beside it.

Decided once (CLAUDE.md, the user, 2026-12-21): --write writes a quotes.csv that is not there, and
stops if one with different content is there, unless --replace is given with the user's yes.

Usage (from the project root)
    python code/pipeline/t03_tafsir_quotes.py            counts only
    python code/pipeline/t03_tafsir_quotes.py --write    and the quotes.csv files

Writes
    output/reports/t03_tafsir_quotes.md, .json   counts and keys only, never text
    data/text/tafsir/<edition>/quotes.csv         with --write
"""

from __future__ import annotations

import argparse
import bisect
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tafsir_places as tp  # noqa: E402
from arabic import rasm  # noqa: E402
from common import CONTENT_DB, REPORTS_DIR, utf8_console  # noqa: E402
from t01_tafsir_import import TEXT_DIR, csv_text, parse_place, read_records  # noqa: E402

VERSION = "0.3"
SCRIPT = "t03_tafsir_quotes.py"

# How each copy marks its quotations (tafsir-sources.md; counted 2026-12-22).
EDITIONS = {
    "tabari-hajr-1422": ("ornate", "paren"),
    "ibnkathir-tayba-1420": ("ornate", "paren"),
    "kashshaf-kitabarabi-1407": ("paren", "plain"),
    "razi-ihya-1420": ("paren", "plain"),
    # Added 2026-12-22, after reading a sample: al-Baghawi in his brackets only (his round brackets
    # hold references, "(Al 'Imran - 28)"); al-Qurtubi in round brackets and unmarked; Abu Hayyan
    # unmarked (his round brackets hold "(qultu)", "I say", and his guillemets other words).
    "baghawi-tayba-1417": ("ornate",),
    "qurtubi-misriyya-1384": ("paren", "plain"),
    "bahr-fikr-1420": ("plain",),
}
QUOTE_FIELDS = ["place", "start", "end", "mark", "surah", "ayah", "word", "to_surah", "to_ayah", "to_word", "how"]

PLAIN_MIN = 4        # words in a plain run, linked only within the passage's own ayahs
PLAIN_ANYWHERE = 6   # words in a plain run linked anywhere else without a reference
VOWELED = 0.6        # vowel marks per letter for a round bracket to count as a quotation
PAREN_LETTERS = 3    # letters at least in such a bracket

PLAIN_VOWELED = {"kashshaf-kitabarabi-1407"}   # editions whose plain runs must be voweled

ORNATE = re.compile("\ufd3f[^\ufd3f\ufd3e]*\ufd3e")
PAREN = re.compile(r"\([^()]*\)")
# Where a plain run may not cross: any bracket, a tag, a line break, a full stop.
BARRIER = re.compile("\ufd3f[^\ufd3f\ufd3e]*\ufd3e|\\([^()]*\\)|\u00ab[^\u00ab\u00bb]*\u00bb|\\[[^\\[\\]]*\\]|<[^<>]*>|\n|\\.")
LETTER = re.compile("[\u0621-\u064a]")
VOWEL = re.compile("[\u064b-\u0652]")
REFERENCE = re.compile(r"(?:\s*\(\s*\u00ac?\s*" + tp.DIG + r"\s*\))*\s*\[([^\[\]:\n]{1,40}):\s*(" + tp.DIG
                       + r")(?:\s*[-\u2013]\s*(" + tp.DIG + r"))?\s*\]")
SURA_WORD = "\u0633\u0648\u0631\u0647"   # "sura", as name_key writes it


# ---------------------------------------------------------------- the Quran (tested)

@dataclass
class Quran:
    """Our Quran words in reading order, those whose key has letters: each word's key and its place
    (surah, ayah, word position), with an index of every 1-, 2- and 3-word sequence."""
    keys: list[str]
    where: list[tuple[int, int, int]]
    seqs: dict = field(default_factory=dict)
    names: dict = field(default_factory=dict)   # a surah name's key -> surah number

    @classmethod
    def of(cls, rows: list[tuple[int, int, int, str]], names: list[tuple[int, str]] = ()) -> "Quran":
        keys, where = [], []
        for s, a, w, text in rows:
            k = tp.key(text)
            if k:
                keys.append(k)
                where.append((s, a, w))
        q = cls(keys, where)
        seqs: dict = defaultdict(list)
        for n in (1, 2, 3):
            for i in range(len(keys) - n + 1):
                seqs[tuple(keys[i:i + n])].append(i)
        q.seqs = dict(seqs)
        q.names = {name_key(n): s for s, n in names}
        return q

    def places(self, ks: list[str]) -> list[int]:
        """Every place where the words ks occur one after another."""
        if not ks:
            return []
        first = self.seqs.get(tuple(ks[:3]), [])
        if len(ks) <= 3:
            return list(first)
        n = len(ks)
        return [p for p in first if self.keys[p:p + n] == ks]


def load_quran(db: Path) -> Quran:
    con = sqlite3.connect(db)
    try:
        rows = con.execute("SELECT surah_no, ayah_no, word_position, text FROM word WHERE kind = 'word' "
                           "ORDER BY word_id").fetchall()
        names = con.execute("SELECT surah_no, name FROM surah_name WHERE language = 'ar'").fetchall()
    finally:
        con.close()
    return Quran.of(rows, names)


def name_key(name: str) -> str:
    """A surah's name as letters only (long vowels kept, unlike tafsir_places.key, so that al-Nisa'
    and al-Nas stay apart), without a leading "sura"."""
    ks = [k for k in ("".join(tp.KEEP.findall(rasm(w))).replace("\u0629", "\u0647") for w in name.split()) if k]
    if ks and ks[0] == SURA_WORD:
        ks = ks[1:]
    return " ".join(ks)


# ---------------------------------------------------------------- finding (tested)

def words(text: str, start: int, end: int) -> list[tuple[str, int, int]]:
    """The words between start and end that have letters: (key, start, end)."""
    out = []
    for m in tp.WORD.finditer(text, start, end):
        k = tp.key(m[0])
        if k:
            out.append((k, m.start(), m.end()))
    return out


def voweled(inner: str) -> bool:
    letters = len(LETTER.findall(inner))
    return letters >= PAREN_LETTERS and len(VOWEL.findall(inner)) >= VOWELED * letters


def marked_spans(text: str, marks: tuple[str, ...]) -> list[tuple[int, int, str]]:
    """(start, end, mark) of each bracket that may be a quotation, in text order. A round bracket
    inside an ornate one (an ayah number), or holding one, is not one."""
    ornate = [(m.start(), m.end()) for m in ORNATE.finditer(text)] if "ornate" in marks else []
    out = [(s, e, "ornate") for s, e in ornate]
    if "paren" in marks:
        starts = [s for s, _ in ornate]
        for m in PAREN.finditer(text):
            k = bisect.bisect_right(starts, m.start()) - 1
            if k >= 0 and ornate[k][1] > m.start():
                continue
            if k + 1 < len(ornate) and ornate[k + 1][0] < m.end():
                continue
            if voweled(m[0][1:-1]):
                out.append((m.start(), m.end(), "paren"))
    return sorted(out)


def plain_runs(text: str, q: Quran) -> list[tuple[int, int, list[str]]]:
    """Runs of at least PLAIN_MIN words outside brackets, tags and line breaks that are runs of Quran
    words: (start, end, keys). From the left, the longest run at each word."""
    out = []
    bounds = [0]
    for m in BARRIER.finditer(text):
        bounds += [m.start(), m.end()]
    bounds.append(len(text))
    for s, e in zip(bounds[::2], bounds[1::2]):
        ws = words(text, s, e)
        ks = [k for k, _, _ in ws]
        i = 0
        while i + PLAIN_MIN <= len(ks):
            best = 0
            for p in q.seqs.get(tuple(ks[i:i + 3]), []):
                n = 3
                while i + n < len(ks) and p + n < len(q.keys) and ks[i + n] == q.keys[p + n]:
                    n += 1
                best = max(best, n)
            if best >= PLAIN_MIN:
                out.append((ws[i][1], ws[i + best - 1][2], ks[i:i + best]))
                i += best
            else:
                i += 1
    return out


def choose(q: Quran, cands: list[int], passage: tuple[int, int, int], allow: set[str],
           ref: tuple[int | None, int, int] | None = None) -> tuple[int, str] | None:
    """The place for a quotation among the places its words occur (the module's docstring). ref is
    (surah or None, first ayah, last ayah)."""
    if ref:
        r = [p for p in cands if ref[1] <= q.where[p][1] <= ref[2] and ref[0] in (None, q.where[p][0])]
        if not r and ref[0] is not None:   # the print's ayah number is off: the named surah decides
            r = [p for p in cands if q.where[p][0] == ref[0]]
        if len(r) == 1:
            return r[0], "reference"
        if r:
            cands = r
    s, a, b = passage
    inr = [p for p in cands if a > 0 and q.where[p][0] == s and a <= q.where[p][1] <= b]
    if inr:
        return inr[0], "range"
    if "surah" in allow:
        ins = [p for p in cands if q.where[p][0] == s]
        if ins:
            def far(p: int) -> int:
                x = q.where[p][1]
                return 0 if a <= x <= b else (a - x if x < a else x - b)
            return min(ins, key=far), "surah"
    if "unique" in allow and len(cands) == 1:
        return cands[0], "unique"
    return None


def reference(text: str, end: int, q: Quran) -> tuple[int | None, int, int] | None:
    """(surah, first, last) of a reference "[name: N]" or "[name: N-M]" right after end; surah is
    None when the name is not one of ours."""
    m = REFERENCE.match(text, end)
    if not m:
        return None
    a = tp.number(m[2])
    return q.names.get(name_key(m[1])), a, tp.number(m[3]) if m[3] else a


def find_quotes(text: str, passage: tuple[int, int, int], marks: tuple[str, ...], q: Quran,
                counts: Counter | None = None, plain_voweled: bool = False) -> list[dict]:
    """The quotations in one passage's text, linked as the module's docstring says."""
    counts = counts if counts is not None else Counter()
    rows = []
    for s, e, mark in marked_spans(text, marks):
        ks = [k for k, _, _ in words(text, s + 1, e - 1)]
        if not ks:
            continue
        n, cands, tail = len(ks), q.places(ks), ""
        if not cands and n > 3:
            for m in range(n - 1, 2, -1):
                cands = q.places(ks[:m])
                if cands:
                    n, tail = m, "+start"
                    break
        if not cands:
            counts[f"{mark}: not Quran words"] += 1
            continue
        # A round bracket holding only a surah's name names the surah: al-Baghawi's and al-Qurtubi's
        # "(Al 'Imran)" is not 3:33.
        named = mark == "paren" and name_key(text[s + 1:e - 1]) in q.names
        pick = choose(q, cands, passage, set() if n == 1 or named else {"surah", "unique"}, reference(text, e, q))
        if pick is None:
            counts[f"{mark}: a surah's name" if named else f"{mark}: more than one place"] += 1
            continue
        rows.append(row(q, s, e, mark, pick[0], n, pick[1] + tail))
    if "plain" in marks:
        for s, e, ks in plain_runs(text, q):
            n = len(ks)
            pick = choose(q, q.places(ks), passage, {"surah", "unique"} if n >= PLAIN_ANYWHERE else set(),
                          reference(text, e, q))
            if pick is None:
                counts["plain: more than one place, or too short"] += 1
                continue
            if plain_voweled and pick[1] != "range" and not voweled(text[s:e]):
                counts["plain: not voweled, outside the passage's ayahs"] += 1
                continue
            rows.append(row(q, s, e, "plain", pick[0], n, pick[1]))
    rows.sort(key=lambda r: r["start"])
    for r in rows:
        counts[f"{r['mark']}: {r['how']}"] += 1
    return rows


def row(q: Quran, start: int, end: int, mark: str, p: int, n: int, how: str) -> dict:
    s, a, w = q.where[p]
    ts, ta, tw = q.where[p + n - 1]
    return {"start": start, "end": end, "mark": mark, "surah": s, "ayah": a, "word": w,
            "to_surah": ts, "to_ayah": ta, "to_word": tw, "how": how}


def passage_of(place: str) -> tuple[int, int, int]:
    s, a, b, _ = parse_place(place.split("#")[0])
    return s, a, b


# ---------------------------------------------------------------- writing (tested)

def write_once(path: Path, content: str, replace: bool) -> str:
    """Write a file decided once: 'new' if it was not there, 'same' if it held this already; a
    different file is replaced only with replace (the user's yes)."""
    new = content.encode("utf-8")
    if path.exists():
        if path.read_bytes() == new:
            return "same"
        if not replace:
            raise SystemExit(f"{path.parent.name}/{path.name} is there with different content; "
                             "run with --replace only with the user's yes")
        path.write_bytes(new)
        return "replaced"
    path.write_bytes(new)
    return "new"


# ---------------------------------------------------------------- run

def edition_quotes(folder: Path, marks: tuple[str, ...], q: Quran,
                   plain_voweled: bool = False) -> tuple[list[dict], Counter, dict]:
    counts: Counter = Counter()
    rows: list[dict] = []
    passages = 0
    for f in sorted(folder.glob("[0-9][0-9][0-9].md")):
        for place, text in read_records(f.read_text(encoding="utf-8")):
            if any(ord(c) > 0xFFFF for c in text):
                raise SystemExit(f"{folder.name} {place}: a character outside the BMP; offsets would differ in UTF-16")
            passages += 1
            for r in find_quotes(text, passage_of(place), marks, q, counts, plain_voweled):
                rows.append({"place": place, **r})
    ayahs = {(r["surah"], r["ayah"]) for r in rows}
    stats = {"passages": passages, "passages_with_quotes": len({r["place"] for r in rows}),
             "quotes": len(rows), "ayahs_quoted": len(ayahs),
             "outside_own_ayahs": sum(1 for r in rows if r["how"] not in ("range", "range+start"))}
    return rows, counts, stats


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description="Find the Quran quotations in the tafsirs.")
    ap.add_argument("--write", action="store_true", help="write data/text/tafsir/<edition>/quotes.csv")
    ap.add_argument("--replace", action="store_true", help="replace a different quotes.csv (only with the user's yes)")
    args = ap.parse_args(argv)
    q = load_quran(CONTENT_DB)
    report = []
    for ed, marks in EDITIONS.items():
        rows, counts, stats = edition_quotes(TEXT_DIR / ed, marks, q, ed in PLAIN_VOWELED)
        status = write_once(TEXT_DIR / ed / "quotes.csv", csv_text(QUOTE_FIELDS, rows), args.replace) if args.write else "not written"
        report.append({"edition": ed, "marks": list(marks), **stats, "file": status, "counts": dict(sorted(counts.items()))})
        print(f"{ed}: {stats['quotes']:,} quotations in {stats['passages_with_quotes']:,} of {stats['passages']:,} "
              f"passages; {stats['ayahs_quoted']:,} ayahs; quotes.csv {status}")
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    write_report(report, REPORTS_DIR / "t03_tafsir_quotes.md")
    print("Report: output/reports/t03_tafsir_quotes.md")
    return 0


def write_report(report: list[dict], path: Path) -> None:
    lines = [f"# {SCRIPT} v{VERSION}", "",
             "| edition | marks | passages | with quotes | quotes | ayahs quoted | outside own ayahs | quotes.csv |",
             "|---|---|---:|---:|---:|---:|---:|---|"]
    for r in report:
        lines.append(f"| {r['edition']} | {', '.join(r['marks'])} | {r['passages']} | {r['passages_with_quotes']} | "
                     f"{r['quotes']} | {r['ayahs_quoted']} | {r['outside_own_ayahs']} | {r['file']} |")
    lines += ["", "How each was found and placed (not linked: 'not Quran words', 'more than one place'):", ""]
    for r in report:
        lines.append(f"- {r['edition']}: " + "; ".join(f"{k} {v}" for k, v in r["counts"].items()))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
