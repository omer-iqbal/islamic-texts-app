"""The proofs h01 runs before it writes anything (audit H4, 2026-12-23). Each stops the run.

1. The copy (prove_copy): the print text in data/text/hadith (hadith_text.print_path) equals the
   download in data/raw apart from the changes listed in data/text/hadith/changes.csv, each a kind
   of line change with its count. Today: Nasa'i's trailing 0s (the user, 2026-12-23).
2. The parse (Ledger): every character h01 reads from the copy, markup removed, is kept in a
   stored field (hadith text, number, chapter title or text, book title or number) or set
   aside for a listed reason. Characters are compared as counts per collection, spaces left
   out. A reason in DROPS (text lost) must have no characters; the others (numbers moved into
   their fields, the dash after them, page markers, HTML tags) are structure.
3. The words (prove_words): what the app shows of a hadith (the words with the punctuation
   around them) equals its print text, vowel marks left out, apart from the display rules
   (DISPLAY): the quotes made guillemets, the Quran markers @QB@ / @QE@ hidden, and the space
   before closing punctuation hidden.
4. The English (prove_english): each stored text equals its source with a final full stop
   added or not.
5. The counts (check_counts): the changes in code/docs/reviewed-edits.md happen exactly as
   often as listed there (APPROVED).

No text is printed: problems are keys, reasons, code points and counts.
"""

from __future__ import annotations

import csv
import difflib
import re
import unicodedata
from collections import Counter
from pathlib import Path

import hadith_text as ht

INDIC_DIGITS = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")

# reasons for setting characters aside that lose text: none may occur
DROPS = ("text dropped: no heading to put it under",)

# what the app shows differently from the stored print text (code/docs/reviewed-edits.md)
QURAN_MARKERS = re.compile(r"@Q[BE]@")
CLOSING = "\u060c.:,\u061b\u061f!"   # Arabic comma, full stop, colon, comma, semicolon, question mark, !

# counts the user approved, as code/docs/reviewed-edits.md lists them: (collection or "all", change) -> count
# Changes made to the stored text, with the times each occurs. None now (the user, 2026-12-23):
# the English is stored as its source has it (the app adds a final full stop when it shows it),
# and the quotes show as printed (the guillemets of 2026-12-16 are no longer made).
APPROVED: dict[tuple[str, str], int] = {}


class ProofError(SystemExit):
    """A proof failed: nothing was written."""


# --------------------------------------------------------------------------
# 1. The copy
# --------------------------------------------------------------------------

CHANGE_COLUMNS = ["collection", "change", "count", "approved_by", "approved_on"]
CHANGE_KINDS = {"trailing 0 removed"}


def read_changes(path: Path) -> dict[tuple[str, str], int]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {(r["collection"], r["change"]): int(r["count"]) for r in csv.DictReader(f)}


def line_change(old: str, new: str) -> str | None:
    """The kind of change from one line of the download to the copy's line, or None."""
    if len(old) == len(new) + 1:
        for i, c in enumerate(old):
            if c != (new[i] if i < len(new) else None):
                if c == "0" and old[:i] + old[i + 1:] == new:
                    return "trailing 0 removed"
                return None
    return None


def prove_copy(coll: str, raw: Path, copy: Path, approved: dict[tuple[str, str], int],
               corrected: set[str] = frozenset()) -> Counter:
    """Counts of each kind of change from raw to copy; raises ProofError on any other change
    or on a count the changes file does not list. The copy's tags (hadith_text) are left out.
    corrected: the hadith (their n) the corrections list names: their lines may differ."""
    tagged = copy.read_bytes().decode("utf-8")
    a, b = raw.read_bytes(), ht.strip(tagged).encode("utf-8")
    found: Counter = Counter()
    where = ht.hadith_of_lines(tagged)
    missing = set(corrected) - set(where)
    if missing:
        raise ProofError(f"h01: {coll}: corrections.csv lists hadith {sorted(missing)[:3]}, which the copy "
                         "does not have; nothing written.")
    if a != b:
        old, new = a.decode("utf-8").split("\n"), b.decode("utf-8").split("\n")
        problems = 0
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            # the copy's lines here, or for lines it lacks, the lines on either side
            span = range(j1, j2) if j2 > j1 else [j for j in (j1 - 1, j1) if 0 <= j < len(where)]
            inside = {where[j] for j in span}
            if inside and None not in inside and inside <= set(corrected):
                found["corrected in the app (corrections.csv)"] += max(i2 - i1, j2 - j1)
            elif tag == "replace" and i2 - i1 == j2 - j1:
                for o, n in zip(old[i1:i2], new[j1:j2]):
                    kind = line_change(o, n)
                    if kind in CHANGE_KINDS:
                        found[kind] += 1
                    else:
                        problems += 1
            else:
                problems += max(i2 - i1, j2 - j1)
        if problems:
            raise ProofError(f"h01: {coll}: the copy in data/text differs from data/raw in {problems:,} lines "
                             "that changes.csv does not cover; nothing written.")
    want = {k: v for (c, k), v in approved.items() if c == coll}
    if {k: v for k, v in found.items() if k in CHANGE_KINDS} != want:
        raise ProofError(f"h01: {coll}: changes from data/raw {dict(found)} but changes.csv lists {want}; "
                         "nothing written.")
    return found


# --------------------------------------------------------------------------
# 2. The parse
# --------------------------------------------------------------------------

def chars(s: str) -> Counter:
    return Counter(c for c in (s or "").translate(INDIC_DIGITS) if not c.isspace())


class Ledger:
    """Characters read (seen), kept (in a stored field) and set aside (by reason)."""

    def __init__(self) -> None:
        self.seen: Counter = Counter()
        self.kept: Counter = Counter()
        self.aside: dict[str, Counter] = {}
        self.times: Counter = Counter()

    def see(self, s: str) -> None:
        self.seen.update(chars(s))

    def keep(self, s: str | None) -> None:
        self.kept.update(chars(s or ""))

    def set_aside(self, reason: str, s: str) -> None:
        self.aside.setdefault(reason, Counter()).update(chars(s))
        self.times[reason] += 1

    def take_back(self, reason: str, s: str) -> None:
        """Characters set aside that a later step keeps after all."""
        self.aside.setdefault(reason, Counter()).subtract(chars(s))
        self.times[reason] -= 1

    def check(self, coll: str) -> None:
        accounted = Counter(self.kept)
        for c in self.aside.values():
            accounted.update(c)
        missing = +(self.seen - accounted)
        extra = +(accounted - self.seen)
        lost = {r: sum((+c).values()) for r, c in self.aside.items() if r in DROPS and sum((+c).values())}
        if missing or extra or lost:
            show = lambda c: ", ".join(f"U+{ord(k):04X} x{v}" for k, v in c.most_common(12))  # noqa: E731
            raise ProofError(f"h01: {coll}: the parse does not account for its text: read but not stored "
                             f"[{show(missing)}], stored but not read [{show(extra)}], lost {lost}; nothing written.")

    def counts(self) -> dict[str, int]:
        return {f"set aside: {r}": n for r, n in self.times.items() if n}


# --------------------------------------------------------------------------
# 3. The words
# --------------------------------------------------------------------------

def unmarked(s: str) -> str:
    """Without combining marks (vowels, shadda, dagger alif, Quranic signs)."""
    return "".join(c for c in s if not unicodedata.combining(c))


def hide_space(text: str) -> tuple[str, int]:
    """The display rule: no space before closing punctuation. Returns the text and the count."""
    out, n = re.subn(r"(?<=\S)\s+(?=[" + re.escape(CLOSING) + r"])", "", text)
    return out, n


def display_of(text_print: str) -> tuple[str, Counter]:
    """What the app should show of a print text, unvowelled, with the counts of each rule used."""
    used: Counter = Counter()
    t, n = QURAN_MARKERS.subn(" ", text_print)
    used["display: Quran markers @QB@/@QE@ hidden"] += n
    t = " ".join(t.split())
    t, n = hide_space(t)
    used["display: space before closing punctuation hidden"] += n
    return unmarked(t), used


def shown(words) -> str:
    """The words as the app shows them: each word's pre + text + post, separated by a space."""
    return unmarked(" ".join(t for t in ((w[0] + w[1] + w[2]).strip() for w in words) if t))


def prove_words(key: str, text_print: str, words, reviewed: bool) -> Counter:
    """words: (pre, text, post) as stored. reviewed: a review decision changed a word (letters
    may then differ). Raises ProofError when what is shown is not the print text."""
    want, used = display_of(text_print)
    got = shown(words)
    if got != want and not reviewed:
        i = next((i for i, (x, y) in enumerate(zip(got, want)) if x != y), min(len(got), len(want)))
        where = (f"shown U+{ord(got[i]):04X} where the print has U+{ord(want[i]):04X}"
                 if i < min(len(got), len(want)) else f"{len(got)} characters shown of {len(want)}")
        raise ProofError(f"h01: {key}: the words shown differ from the print text at character {i}: {where}; "
                         "nothing written.")
    return used


# --------------------------------------------------------------------------
# 4. The English
# --------------------------------------------------------------------------

def prove_english(key: str, stored: str, source: str) -> None:
    """Raises ProofError if the stored English is not exactly its source's."""
    if stored != source:
        raise ProofError(f"h01: {key}: stored English differs from its source; nothing written.")


# --------------------------------------------------------------------------
# 5. The counts
# --------------------------------------------------------------------------

def check_counts(found: dict[tuple[str, str], int]) -> None:
    """found: (collection, change) -> count. The approved changes must occur as often as listed."""
    totals: Counter = Counter()
    for (coll, change), n in found.items():
        totals[("all", change)] += n
    bad = {k: (totals.get(k, 0), v) for k, v in APPROVED.items() if totals.get(k, 0) != v}
    if bad:
        raise ProofError("h01: approved changes occur a different number of times than reviewed-edits.md lists: "
                         + "; ".join(f"{k[1]}: {n:,} (listed {v:,})" for k, (n, v) in bad.items())
                         + "; nothing written.")
