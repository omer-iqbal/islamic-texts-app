"""hadith_copy_tags - the seven's hadith tags, put in their Shamela 4 copies (the user, 2026-12-25).

The user's decision (omer-Iqbal, 2026-12-25; code/docs/hadith-sources.md, "Decision: Shamela's copies,
backed by the print"): the shown text of the seven is Shamela 4's copy of the print (hadith_copy.py,
data/text/hadith/<collection>/<print>/shamela4/). The tagged OpenITI copy (hadith_text.py) says where
each hadith, chapter title and book title is; this script puts the same tags, in the same order, at the
same words of the Shamela copy, so the keys, chapters, books, references and translations stay as they
are. The tags are hadith_text's: <hadith n="..">, <chapter n="..">, <book n=".." chapter="..">, a line of
their own where a line of the copy starts with the word, else inside the line.

How a tag finds its word: the words of the two copies are lined up (95-100% are the same: the
comparison in hadith-sources.md). A tag goes before the copy's word that the OpenITI word after it lines
up with. Where words around it do not line up, it goes to the first word of a record (a page line of
the copy, which has one record per hadith or title), else of a line, else in proportion; the report
counts each kind.

Two corrections to what the OpenITI copy's places give (the user, 2026-12-25; issues 98 and 99):

- headings.csv beside the copy: a chapter heading the print has in its main text, which Shamela's copy
  has but the lining up left outside the chapter's tag (the scans read in
  output/reports/hadith_empty_chapter_titles_check.csv). Each row puts the chapter's tag around those
  words, by where they are in the copy (file, line, column of the first and of the last word); what
  overlapped them gives way. Such a chapter may come before one the OpenITI copy puts first, as the
  print has them (Bukhari 720 before 717-719, 1811 before 1810, 2004 and 2001 before 1998: blocks where
  the OpenITI copy lacks the hadith and stacks the chapters);
- Bukhari (REBOUND): a hadith starts where the copy prints its number ("2297 - ", "5491 (m) - ",
  "408 - 409 - ": the first), at the start of a line, or inside one where it is the number expected
  between its neighbours (not a second number: "409" of "408 - 409 - "), and ends where the next
  hadith, chapter or book starts. A number the OpenITI copy has no hadith for (Bukhari, issue 99),
  printed so, is a hadith of its own: <hadith n="2297" split="2298">, split from the hadith whose tag
  it stood in, or split="text" from a chapter's text. A hadith whose number the copy does not print
  where it starts keeps its place; one whose number the copy prints only with another's, where the
  OpenITI copy starts it ("1543 - 1544 - ": 1544), has no words of its own and comes right after it.
  The numbers taken are those in the order of the numbers (the longest run that does not go down),
  and one out of that order that is printed once, where the OpenITI copy has no hadith of that number
  or has its own (the print orders 2976, 2973, 2977). A number printed where the OpenITI copy starts
  a hadith (with words) whose own number the copy prints nowhere is a slip in the copy ("4515 - " for
  4513): the OpenITI copy's hadith stays, and the report lists it with its page.

The copy's text is not changed: hadith_copy.strip_copy() gives it back; the books and chapters are in
the OpenITI copy's order (apart from those headings.csv moves), and so are the hadith (Bukhari: every
hadith of the OpenITI copy is there); else nothing is written. Written once: a copy that holds other
tags stops it (--replace, with the user's yes).

The isnad runs (where each hadith's isnad, matn and each narrator's name is: the OpenITI copy's
isnad.csv) are carried to the copy's words the same way, into isnad.csv beside the copy.
"""
from __future__ import annotations

import argparse
import bisect
import difflib
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_text as ht  # noqa: E402

SCRIPT = "hadith_copy_tags.py"
VERSION = "0.4"
SEVEN = tuple(ht.PRINTS)
REPORT = ht.HADITH_DIR.parents[2] / "output" / "reports" / "hadith_copy_tags.md"
REBOUND = ("bukhari",)       # hadith where the copy prints their numbers (issue 99)
HEADINGS = "headings.csv"    # beside the copy: chapters put around their printed heading (issue 98)
HEADING_COLUMNS = ["chapter", "file", "line", "col", "end_line", "end_col", "where", "note"]
SPLITS = "splits.csv"        # beside the copy: hadith the print numbers on their own (issue 78)
SPLIT_COLUMNS = ["key", "split", "file", "line", "col", "note"]   # keys in full (tirmidhi:1322m); the place
# as in headings.csv: the copy's files without tags, lines and columns from 0
TITLE = re.compile(r"<span data-type='title'[^<>]*>(.*?)</span>", re.S)   # a Shamela heading
TOC_ID = re.compile(r"id=toc-(\d+)")
ONLY_MARKUP = re.compile(r"(?:\s|<[^<>]*>|\u2997[^\u2998]*\u2998)*")

# --------------------------------------------------------------------------
# Words: what the two copies are lined up by (letters only, a few spellings made one)
# --------------------------------------------------------------------------

MARKS = "\u064B-\u065F\u0670\u0640"          # vowel marks, superscript alif, tatweel: not compared
LIG = {   # a ligature is the words it stands for (the copies write them either way)
    "\uFD40": "\u0631\u062d\u0645\u0647 \u0627\u0644\u0644\u0647",
    "\uFD41": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647",
    "\uFD42": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647\u0627",
    "\uFD43": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647\u0645",
    "\uFD44": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647\u0645\u0627",
    "\uFD45": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647\u0646",
    "\uFD47": "\u0639\u0644\u064a\u0647 \u0627\u0644\u0633\u0644\u0627\u0645",
    "\uFD48": "\u0639\u0644\u064a\u0647\u0645 \u0627\u0644\u0633\u0644\u0627\u0645",
    "\uFD49": "\u0639\u0644\u064a\u0647\u0645\u0627 \u0627\u0644\u0633\u0644\u0627\u0645",
    "\uFD4D": "\u0639\u0644\u064a\u0647\u0627 \u0627\u0644\u0633\u0644\u0627\u0645",
    "\uFD4E": "\u062a\u0628\u0627\u0631\u0643 \u0648\u062a\u0639\u0627\u0644\u0649",
    "\uFD4F": "\u0631\u062d\u0645\u0647\u0645 \u0627\u0644\u0644\u0647",
    "\uFDFA": "\u0635\u0644\u0649 \u0627\u0644\u0644\u0647 \u0639\u0644\u064a\u0647 \u0648\u0633\u0644\u0645",
    "\uFDFB": "\u062c\u0644 \u062c\u0644\u0627\u0644\u0647",
    "\uFDFD": "\u0628\u0633\u0645 \u0627\u0644\u0644\u0647 \u0627\u0644\u0631\u062d\u0645\u0646 \u0627\u0644\u0631\u062d\u064a\u0645",
    "\uFDFE": "\u0633\u0628\u062d\u0627\u0646\u0647 \u0648\u062a\u0639\u0627\u0644\u0649",
    "\uFDFF": "\u0639\u0632 \u0648\u062c\u0644",
}
LIGS = "".join(LIG)
# markup, OpenITI's page markers and milestones, Shamela's page turns: no words
SKIP = re.compile(r"<[^<>]*>|\u2997[^\u2998]*\u2998|PageV\d+P\d+|\bms\d+\b")
RUN = re.compile(f"[\u0621-\u063A\u0641-\u064A\u0671\u0660-\u06690-9{MARKS}{LIGS}]+")
PIECE = re.compile(f"[{LIGS}]|[^{LIGS}]+")
STRIP = re.compile(f"[{MARKS}]")
SAME = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
                      "\u0649": "\u064a", "\u0629": "\u0647",
                      **{chr(0x0660 + d): str(d) for d in range(10)}})


def words(line: str) -> list[tuple[str, int]]:
    """The words of a line as compared (no marks; alif, ya and ta marbuta forms made one; digits 0-9),
    each with where it starts in the line. A ligature gives its words, all at its place."""
    clean = SKIP.sub(lambda m: " " * len(m.group()), line)
    out = []
    for m in RUN.finditer(clean):
        for p in PIECE.finditer(m.group()):
            at = m.start() + p.start()
            if p.group() in LIG:
                out += [(w.translate(SAME), at) for w in LIG[p.group()].split()]
            else:
                w = STRIP.sub("", p.group()).translate(SAME)
                if w:
                    out.append((w, at))
    return out


def align(a: list[str], b: list[str], k: int = 6, win: int = 60, g: int = 6) -> list[int | None]:
    """For each word of a, the word of b it lines up with (the same word, in order), or None. Greedy:
    where they differ, the nearest place where k words agree again (within win words), else the anchor
    that skips the fewest words of both: a run of g words found once in the other copy, ahead, with the
    three runs after it in place (text only one copy has, such as an introduction, is skipped)."""
    ia: dict[tuple, list[int]] = defaultdict(list)
    ib: dict[tuple, list[int]] = defaultdict(list)
    for p in range(len(a) - g + 1):
        ia[tuple(a[p:p + g])].append(p)
    for p in range(len(b) - g + 1):
        ib[tuple(b[p:p + g])].append(p)

    def once(x: list[str], at: int, idx: dict, ahead: int) -> int | None:
        hits = idx.get(tuple(x[at:at + g]), ())
        if len(hits) == 1 and hits[0] >= ahead and all(
                idx.get(tuple(x[at + n * g:at + n * g + g]), [None]) == [hits[0] + n * g] for n in (1, 2, 3)):
            return hits[0]
        return None

    m: list[int | None] = [None] * len(a)
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            m[i] = j
            i += 1
            j += 1
            continue
        best = None
        for d in range(1, win):
            for di in range(d + 1):
                dj = d - di
                if i + di + k <= len(a) and j + dj + k <= len(b) and a[i + di:i + di + k] == b[j + dj:j + dj + k]:
                    best = (di, dj)
                    break
            if best:
                break
        if not best:
            for d in range(max(len(a) - i, len(b) - j)):
                if best is not None and d >= best[0] + best[1]:
                    break
                j2 = once(a, i + d, ib, j) if i + d <= len(a) - g else None
                if j2 is not None and (best is None or d + j2 - j < sum(best)):
                    best = (d, j2 - j)
                i2 = once(b, j + d, ia, i) if j + d <= len(b) - g else None
                if i2 is not None and (best is None or i2 - i + d < sum(best)):
                    best = (i2 - i, d)
        if not best:
            break
        i += best[0]
        j += best[1]
    fill_gaps(a, b, m)
    return m


def fill_gaps(a: list[str], b: list[str], m: list[int | None], most: int = 50_000_000) -> None:
    """Between two lined-up words, the words that line up after all (difflib, in runs of 3 or more words, or
    of any length where both gaps are short): what the greedy pass skipped to reach its anchor."""
    pairs = [(-1, -1)] + [(i, j) for i, j in enumerate(m) if j is not None] + [(len(a), len(b))]
    for (i0, j0), (i1, j1) in zip(pairs, pairs[1:]):
        na, nb = i1 - i0 - 1, j1 - j0 - 1
        if na <= 0 or nb <= 0 or na * nb > most:
            continue
        sm = difflib.SequenceMatcher(None, a[i0 + 1:i1], b[j0 + 1:j1], autojunk=False)
        for x, y, size in sm.get_matching_blocks():
            if size >= 3 or (size and na <= 8 and nb <= 8):
                for d in range(size):
                    m[i0 + 1 + x + d] = j0 + 1 + y + d


# --------------------------------------------------------------------------
# The two copies as words and tags
# --------------------------------------------------------------------------

TAG_ANY = re.compile(r"</?(hadith|chapter|book)(\s[^<>]*)?>")


def openiti(text: str) -> tuple[list[str], list[tuple[int, str]]]:
    """The tagged OpenITI copy: its words after the header, and each tag with the word it stands before."""
    body = text.split("#META#Header#End#", 1)[1]
    ws: list[str] = []
    tags: list[tuple[int, str]] = []
    for line in body.split("\n"):
        if ht.TAG_LINE.fullmatch(line):
            tags.append((len(ws), line))
            continue
        at = 0
        for m in ht.TAG_INLINE.finditer(line):
            ws += [w for w, _ in words(line[at:m.start()])]
            tags.append((len(ws), m.group()))
            at = m.end()
        ws += [w for w, _ in words(line[at:])]
    return ws, tags


class Copy:
    """The Shamela copy's volume files as lines, and its words with where each one is."""

    def __init__(self, files: dict[str, str]):
        self.names = sorted(files)
        self.lines = {n: files[n].split("\n") for n in self.names}
        self.words: list[str] = []
        self.where: list[tuple[str, int, int]] = []     # (file, line, offset)
        self.line_start: list[bool] = []                # no word before it on its line but numbers
        self.first_in_line: list[bool] = []             # no word before it on its line
        self.first_in_record: list[bool] = []           # the first word after a page line
        for n in self.names:
            after_page = False
            for li, line in enumerate(self.lines[n]):
                if hc.PAGE_LINE.fullmatch(line):
                    after_page = True
                    continue
                ws = words(line)
                numbers_only = True
                for x, (w, at) in enumerate(ws):
                    self.words.append(w)
                    self.where.append((n, li, at))
                    self.line_start.append(numbers_only)
                    self.first_in_line.append(x == 0)
                    self.first_in_record.append(after_page and x == 0)
                    numbers_only = numbers_only and w.isdigit()
                if ws:
                    after_page = False


# --------------------------------------------------------------------------
# Placing the tags
# --------------------------------------------------------------------------

def targets(tags: list[tuple[int, str]], m: list[int | None], copy: Copy, st: Counter) -> list[int]:
    """For each tag, the copy word it goes before (len(copy.words): after the last). Where the words around
    it do not line up, an opening tag (and what closes just before it) goes just before the copy's words
    for the OpenITI words after it, so text only the copy has goes with what comes before; a tag that
    closes before more words of the OpenITI copy goes just after the copy's words for those before it.
    Then to the nearest first word of a record, else of a line, within the words that do not line up."""
    n_a, n_b = len(m), len(copy.words)
    prev_of = [-1] * (n_a + 1)          # the last lined-up OpenITI word before i
    last = -1
    for i in range(n_a + 1):
        prev_of[i] = last
        if i < n_a and m[i] is not None:
            last = i
    next_of = [n_a] * (n_a + 1)         # the first lined-up OpenITI word at or after i
    nxt = n_a
    for i in range(n_a, -1, -1):
        if i < n_a and m[i] is not None:
            nxt = i
        next_of[i] = nxt
    opens_at = {i for i, t in tags if not t.startswith("</")}
    out = []
    for i, t in tags:
        p, q = prev_of[i], next_of[i]
        pj = m[p] if p >= 0 else -1
        nj = m[q] if q < n_a else n_b
        if nj - pj == 1:
            out.append(nj)
            st["tags: at a word that lines up"] += 1
            continue
        cands = range(pj + 1, nj + 1)
        before, after = i - p - 1, q - i
        lo = min(pj + 1 + before, nj)
        guess = lo if t.startswith("</") and i not in opens_at else max(lo, nj - after)
        rec = [j for j in cands if j < n_b and copy.first_in_record[j]]
        lin = [j for j in cands if j < n_b and copy.first_in_line[j]]
        if rec:
            out.append(min(rec, key=lambda j: abs(j - guess)))
            st["tags: words around differ; at the start of a record"] += 1
        elif lin:
            out.append(min(lin, key=lambda j: abs(j - guess)))
            st["tags: words around differ; at the start of a line"] += 1
        else:
            out.append(guess)
            st["tags: words around differ; just before or after the words"] += 1
    for k in range(1, len(out)):          # the tags stay in their order
        if out[k] < out[k - 1]:
            out[k] = out[k - 1]
            st["tags: moved after the tag before them"] += 1
    return out


def back_over_attached(line: str, at: int) -> int:
    """Where a tag goes before the word at `at`: before what is attached to it (punctuation, markup)."""
    spans = [(x.start(), x.end()) for x in SKIP.finditer(line)]
    while at > 0:
        inside = next((s for s, e in spans if s < at <= e and line[at - 1] == ">"), None)
        if inside is not None:
            at = inside
            continue
        if line[at - 1].isspace() or line[at - 1].isalnum() or unicodedata.category(line[at - 1]) == "Mn":
            break                                   # not over a space or another word
        at -= 1
    return at


def place(copy: Copy, tags: list[tuple[int, str]], where: list[int], st: Counter) -> dict[str, str]:
    """The copy's files with the tags put in."""
    before_line: dict[tuple[str, int], list[str]] = defaultdict(list)   # tag lines before a line
    inline: dict[tuple[str, int], list[tuple[int, str]]] = defaultdict(list)
    at_end: list[str] = []
    used: set[tuple[str, int]] = set()      # lines that have tag lines before them: later tags go inside
    k = 0
    while k < len(tags):
        j = where[k]
        group = [tags[k][1]]
        while k + 1 < len(tags) and where[k + 1] == j:
            k += 1
            group.append(tags[k][1])
        k += 1
        if j >= len(copy.words):
            at_end += group
            continue
        n, li, off = copy.where[j]
        if copy.line_start[j] and (n, li) not in used:
            used.add((n, li))
            opens_from = next((x for x, t in enumerate(group) if not t.startswith("</")), len(group))
            if li > 0 and hc.PAGE_LINE.fullmatch(copy.lines[n][li - 1]) \
                    and all(t.startswith("</") for t in group[:opens_from]):
                # what closes here closes before the record's page line
                before_line[(n, li - 1)] += group[:opens_from]
                before_line[(n, li)] += group[opens_from:]
            else:
                before_line[(n, li)] += group
            st["tag lines"] += len(group)
        else:
            inline[(n, li)].append((back_over_attached(copy.lines[n][li], off), "".join(group)))
            st["tags inside a line"] += len(group)
    out = {}
    for n in copy.names:
        lines = []
        for li, line in enumerate(copy.lines[n]):
            lines += before_line.get((n, li), [])
            for at, t in sorted(inline.get((n, li), []), reverse=True):
                line = line[:at] + t + line[at:]
            lines.append(line)
        out[n] = "\n".join(lines)
    if at_end:
        last = copy.names[-1]
        body = out[last]
        out[last] = body[:-1] + "\n" + "\n".join(at_end) + "\n" if body.endswith("\n") else body + "\n" + "\n".join(at_end)
    return out


# --------------------------------------------------------------------------
# The isnad runs, carried to the copy's words (isnad.csv beside the copy)
# --------------------------------------------------------------------------

def carry_runs(old: list[str], new: list[str], runs: list[tuple]) -> tuple[list[tuple], int]:
    """runs (first, last, part, chain, narrator) on the old words (1-based) put on the new words, by the
    words that line up (difflib): each run's start goes before the new word for the first old word of
    it that lines up, less the old words before that one, as a tag does (targets). The runs of a hadith
    cover its words one after another, so they still do. Returns the runs and how many came out empty."""
    a = [STRIP.sub("", w).translate(SAME) for w in old]
    b = [STRIP.sub("", w).translate(SAME) for w in new]
    m: list[int | None] = [None] * len(a)
    for x, y, size in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for d in range(size):
            m[x + d] = y + d

    def gap(s: int) -> int:
        """the new word (0-based) that the gap before old word s (0-based) stands before"""
        p = next((i for i in range(s - 1, -1, -1) if m[i] is not None), None)
        q = next((i for i in range(s, len(a)) if m[i] is not None), None)
        lo = m[p] + 1 + (s - p - 1) if p is not None else s      # after the new words for the old ones before
        hi = m[q] if q is not None else len(b)                     # the next new word that lines up
        after = (q - s) if q is not None else len(a) - s
        return max(0, min(lo, hi), hi - after)

    out, empty = [], 0
    for first, last, part, chain, nar in runs:
        f, l_ = gap(first - 1) + 1, gap(last)
        if f > l_:
            empty += 1
            continue
        out.append((f, l_, part, chain, nar))
    return out, empty


def split_runs(runs: list[tuple], sizes: list[int]) -> list[list[tuple]]:
    """Runs (first, last, ...) on words that are several hadith one after another (sizes: each one's
    words), cut where one hadith ends: each hadith's runs, on its own words."""
    out, lo = [], 1
    for n in sizes:
        hi = lo + n - 1
        out.append([(max(f, lo) - lo + 1, min(l_, hi) - lo + 1, *rest) for f, l_, *rest in runs
                    if max(f, lo) <= min(l_, hi)])
        lo = hi + 1
    return out


def opening_verb(runs: list[tuple], st: Counter | None = None) -> list[tuple]:
    """A hadith split off in the copy: its first word ("haddathana", "akhbarana") is in no run when its chain
    starts at the second word, because in the hadith it was joined to that word lay between two runs (or at
    the end of the other's matn run). A whole
    hadith's opening word is the isnad of chain 0 (Sanadset's tags); this one is made the same."""
    rest = runs[1:] if runs and runs[0][:3] == (1, 1, "matn") else runs   # the joined hadith's matn ran into it
    if rest and not any(f <= 1 <= l_ for f, l_, *_ in rest) and rest[0][0] == 2 and rest[0][2] == "isnad":
        if st is not None:
            st["hadith split off whose opening word is made isnad, as a whole hadith's"] += 1
        return [(1, 1, "isnad", "0", "0"), *rest]
    return runs


QUOTE_MIN = 8      # isnad words from a quotation's opening mark to its run's end before quoted_matn re-marks it


def quoted_matn(pre: list[str], post: list[str], runs: list[tuple], st: Counter | None = None) -> list[tuple]:
    """issue 115 (the user, 2026-12-27): Sanadset's isnad runs sometimes take in the hadith's own words. Where
    a quotation opens (\u00ab before a word) inside the words of one chain, with QUOTE_MIN or more of them from
    there on, the words from that mark to the one it closes on (\u00bb after it, counting quotations inside;
    the run's end if it does not close) are matn, whatever the runs said. The words after the close in the
    isnad run it closes in: kept as they are if they name a narrator (another chain told there); else the opening words
    of the next chain if an isnad run of another chain follows ("haddathana", "wa qala"), else matn (the
    text goes on). pre and post: the punctuation around each word (h01.tokens); runs (first, last, part,
    chain, narrator), 1-based. Returns the runs, the same if nothing changes."""
    n = len(pre)
    lab: list[tuple | None] = [None] * (n + 1)
    for f, l_, *rest in runs:
        for i in range(f, min(l_, n) + 1):
            lab[i] = tuple(rest)
    changed = False
    i = 1
    while i <= n:
        x = lab[i]
        if x is None or x[0] != "isnad":
            i += 1
            continue
        j = i
        while j + 1 <= n and lab[j + 1] is not None and lab[j + 1][0] == "isnad" and lab[j + 1][1] == x[1]:
            j += 1
        q = next((k for k in range(max(i, 2), j + 1) if "\u00ab" in pre[k - 1] and j - k + 1 >= QUOTE_MIN), None)
        if q is None:
            i = j + 1
            continue
        depth, e = 0, None
        for k in range(q, n + 1):
            depth += pre[k - 1].count("\u00ab") + post[k - 1].count("\u00ab")
            depth -= pre[k - 1].count("\u00bb") + post[k - 1].count("\u00bb")
            if depth <= 0:
                e = k
                break
        e = j if e is None else e
        y, je = lab[e], e                           # the run the quotation closes in, and where it ends
        if y is not None and y[0] == "isnad":
            while je + 1 <= n and lab[je + 1] is not None and lab[je + 1][0] == "isnad" and lab[je + 1][1] == y[1]:
                je += 1
        for k in range(q, e + 1):
            lab[k] = ("matn", x[1], "0")              # a matn run carries the number of the chain before it
        if st is not None:
            st["isnad words re-marked matn: inside a quotation (issue 115)"] += e - q + 1
        changed = True
        rest = range(e + 1, je + 1)
        nxt = lab[je + 1] if je + 1 <= n else None
        if rest and not any(lab[k][2] != "0" for k in rest):
            if nxt is not None and nxt[0] == "isnad" and nxt[1] != y[1]:
                for k in rest:
                    lab[k] = ("isnad", nxt[1], "0")
            else:
                for k in rest:
                    lab[k] = ("matn", x[1], "0")
                if st is not None:
                    st["isnad words re-marked matn: after a quotation, the text going on (issue 115)"] += len(rest)
        i = e + 1
    if not changed:
        return runs
    out: list[tuple] = []
    for k in range(1, n + 1):
        if lab[k] is None:
            continue
        if out and out[-1][1] == k - 1 and tuple(out[-1][2:]) == lab[k]:
            out[-1] = (out[-1][0], k, *lab[k])
        else:
            out.append((k, k, *lab[k]))
    return out


def carry_isnad(coll: str, h01, root: Path = ht.HADITH_DIR, replace: bool = False) -> Counter:
    """The OpenITI copy's isnad.csv carried to the words of the Shamela copy: isnad.csv beside the copy.
    The words are both copies' hadith text split by h01.tokens, as hadith_db splits them. A hadith split
    off in the copy (split="..") takes its share of the runs of the hadith it was joined to: the runs go
    on the words of the two, one after the other in the copy, and are cut where one ends. Then quoted_matn
    re-marks the hadith's own words inside a quotation that the runs gave the isnad (issue 115)."""
    import hadith_copy_read as hr
    st: Counter = Counter()
    _, _, units = h01.parse_print(coll, ht.print_path(coll, root), Counter())
    place = ht.place_of(coll, h01.keyed_by_number(coll))
    old = {f"{coll}:{place(u)}": u.text for u in units}
    _, _, cunits = hr.read(coll, hr.copy_files(coll, root))
    group: dict[str, list] = defaultdict(list)       # an OpenITI hadith -> the copy's hadith of its words
    for u in cunits:
        group[f"{coll}:{u.split_from if u.split_from and u.split_from != 'text' else u.n}"].append(u)
    runs: dict[str, list[tuple]] = defaultdict(list)
    for r in ht.read_csv(ht.links_dir(coll, root) / "isnad.csv", ht.LINKS["isnad.csv"]):
        runs[r["key"]].append((int(r["first"]), int(r["last"]), r["part"], r["chain"], r["narrator"]))
    rows = []
    for key, rs in runs.items():
        ow = [w.core_print for w in h01.tokens(old[key], coll, key, [], Counter())]
        members = sorted(group[key], key=lambda u: u.seq)
        tws = [h01.tokens(u.text, coll, f"{coll}:{u.n}", [], Counter()) for u in members]
        nws = [[w.core_print for w in tw] for tw in tws]
        got, empty = carry_runs(ow, [x for nw in nws for x in nw], rs)
        st["isnad runs"] += len(rs)
        st["isnad runs with no word in the copy (left out)"] += empty
        st["hadith with isnad runs"] += 1
        if len(members) > 1:
            st["hadith split off in the copy that take a share of the runs"] += len(members) - 1
        for u, tw, mine in zip(members, tws, split_runs(got, [len(nw) for nw in nws])):
            if u is not members[0]:
                mine = opening_verb(mine, st)
            new = quoted_matn([w.pre for w in tw], [w.post for w in tw], mine, st)
            st["hadith with words re-marked matn inside a quotation (issue 115)"] += new is not mine
            rows += [(f"{coll}:{u.n}", *r) for r in new]
    out = hc.print_dir(coll, root) / "isnad.csv"
    st["isnad.csv: " + ht.write_once(out, ht.csv_text(ht.LINKS["isnad.csv"], rows), replace)] += 1
    return st


def place_split_english(coll: str, h01, root: Path = ht.HADITH_DIR, replace: bool = False,
                        arabic: dict[str, str] | None = None) -> Counter:
    """A hadith split off in the copy (split="..") gets the English record of its number, as h01 places
    Bukhari's (the record stays with the hadith whose number is printed): placement.csv's row for that
    record names it, seq 1, its share the same (h01.arabic_share) against its own words. The record of
    its number is the one numbered as it (Bukhari's 3, Tirmidhi's 3956) or, for one split off N with a
    mark (815m, 5564-2: issue 78), the record "N.2", N's second. The records left with the hadith it was
    split off keep their order, numbered from 1. arabic: the records' Arabic by number (default:
    fawazahmed0's, in data/raw, as h01 reads it)."""
    import json
    import hadith_copy_read as hr
    st: Counter = Counter()
    _, _, cunits = hr.read(coll, hr.copy_files(coll, root))
    split = {u.n: u for u in cunits if u.split_from}
    tid = h01.TRANSLATIONS[coll][0]
    path = ht.english_path(coll, tid, root).parent / "placement.csv"
    if not split or not path.exists():
        return st
    if arabic is None:
        raw = json.loads((common.RAW_DIR / "hadith" / "fawazahmed0" / f"ara-{coll}.json").read_text(encoding="utf-8"))
        arabic = {h01.chk.num_key(h["hadithnumber"]): h["text"] for h in raw["hadiths"] if h["text"].strip()}
    rows = ht.read_csv(path, ht.PLACEMENT)
    left = set()
    for r in rows:
        u = split_record(r["n"], split)
        if u is None:
            continue
        if r["key"] != f"{coll}:{u.n}":
            left.add(r["key"])
        letters = [x for x in (h01.chk.letters(w) for w in h01.chk.tokens(u.text)) if x]
        same = h01.arabic_share(arabic[r["n"]], letters)[0] if r["n"] in arabic else None
        r.update(key=f"{coll}:{u.n}", seq="1", same="" if same is None else str(round(same, 2)))
        st["English records moved to the hadith split off with their number"] += 1
    for key in left:
        for i, r in enumerate(sorted((r for r in rows if r["key"] == key), key=lambda r: int(r["seq"])), 1):
            r["seq"] = str(i)
    text = ht.csv_text(ht.PLACEMENT, [(r["key"], r["seq"], r["n"], r["same"]) for r in rows])
    st["placement.csv: " + ht.write_once(path, text, replace)] += 1
    return st


SANAD_TAG = re.compile(r"<[^>]+>|\[[^\]]*\]")
SANAD_MOVE = 0.9          # a Sanadset record moves to the hadith split off when this much of it is there


def place_split_refs(coll: str, h01, root: Path = ht.HADITH_DIR, replace: bool = False,
                     sanad: dict[str, str] | None = None) -> Counter:
    """issue 120: a hadith split off takes its numbers from refs.csv's rows of the hadith it was split from:
    the sunnah.com number of the English record placement.csv gives it (place_split_english) with the
    sunnah_com_inbook row after it, and a Sanadset number whose record is at least SANAD_MOVE the same
    (h01.arabic_share) against its words and more than against the other's. The rows moved go after the
    other's. sanad: Sanadset's texts by number (default: data/raw, as h01 reads them)."""
    import hadith_copy_read as hr
    st: Counter = Counter()
    _, _, cunits = hr.read(coll, hr.copy_files(coll, root))
    split = {f"{coll}:{u.n}": u for u in cunits if u.split_from and u.split_from != "text"}
    path = ht.links_dir(coll, root) / "refs.csv"
    if not split or not path.exists():
        return st
    tid = h01.TRANSLATIONS[coll][0]
    pl = ht.english_path(coll, tid, root).parent / "placement.csv"
    english = {r["n"]: r["key"] for r in ht.read_csv(pl, ht.PLACEMENT)} if pl.exists() else {}
    rows = ht.read_csv(path, ht.LINKS["refs.csv"])
    units = {f"{coll}:{u.n}": u for u in cunits}
    letters = {}

    def share(text: str, key: str) -> float:
        if key not in letters:
            letters[key] = [x for x in (h01.chk.letters(w) for w in h01.chk.tokens(units[key].text)) if x]
        return h01.arabic_share(SANAD_TAG.sub(" ", text), letters[key])[0]

    moved: dict[int, str] = {}
    for key, u in split.items():
        src = f"{coll}:{u.split_from}"
        mine = [i for i, r in enumerate(rows) if r["key"] == src]
        for j, i in enumerate(mine):
            r = rows[i]
            if r["scheme"] == "sunnah_com" and english.get(r["value"]) == key:
                moved[i] = key
                if j + 1 < len(mine) and rows[mine[j + 1]]["scheme"] == "sunnah_com_inbook":
                    moved[mine[j + 1]] = key
                st["sunnah.com numbers moved to the hadith split off with their English"] += 1
            elif r["scheme"] == "sanadset":
                if sanad is None:
                    sanad = dict(h01.load_sanadset_rows(common.RAW_DIR, [coll])[coll])
                text = sanad.get(r["value"])
                if text is not None and share(text, key) >= SANAD_MOVE and share(text, key) > share(text, src):
                    moved[i] = key
                    st["Sanadset numbers moved to the hadith split off (by its words)"] += 1
    out = [r for i, r in enumerate(rows) if i not in moved]
    for key in split:
        mine = [dict(rows[i], key=k) for i, k in sorted(moved.items()) if k == key]
        if mine:
            src = f"{coll}:{split[key].split_from}"
            at = max((i for i, r in enumerate(out) if r["key"] == src), default=len(out) - 1) + 1
            out[at:at] = mine
    text = ht.csv_text(ht.LINKS["refs.csv"], [tuple(r[c] for c in ht.LINKS["refs.csv"]) for r in out])
    st["refs.csv: " + ht.write_once(path, text, replace)] += 1
    return st


def split_record(n: str, split: dict):
    """The hadith split off (by number) that the English record numbered n belongs to, or None: the one
    numbered n, or for "N.2" the one split off N with a mark ("Nm", "N-2")."""
    if n in split:
        return split[n]
    base, dot, rest = n.partition(".")
    if dot and rest == "2":
        for mark in ("m", "-2"):
            u = split.get(base + mark)
            if u is not None and u.split_from == base:
                return u
    return None


class TagError(SystemExit):
    """The tags could not be put in without changing the copy, or not in the OpenITI copy's order."""


# --------------------------------------------------------------------------
# Elements: books, chapters and hadith, each from a copy word to a copy word (they do not nest)
# --------------------------------------------------------------------------

ATTR = re.compile(r'(\w+)="([^"]*)"')


@dataclass
class Elem:
    kind: str          # hadith, chapter, book
    tag: str           # its opening tag
    start: int         # the copy word it opens before
    end: int           # the copy word it closes before
    order: float       # its place in the OpenITI copy's order

    @property
    def chapter(self) -> str | None:
        """the chapter whose title it is (a chapter, or a book with chapter="..")"""
        a = dict(ATTR.findall(self.tag))
        return a.get("n") if self.kind == "chapter" else a.get("chapter")

    @property
    def n(self) -> str:
        return dict(ATTR.findall(self.tag)).get("n", "")


def elements(tags: list[tuple[int, str]], where: list[int]) -> list[Elem]:
    out: list[Elem] = []
    cur: Elem | None = None
    for k, ((_, t), w) in enumerate(zip(tags, where)):
        if t.startswith("</"):
            if cur is None:
                raise TagError(f"hadith_copy_tags: {t} closes nothing.")
            cur.end = w
            out.append(cur)
            cur = None
        else:
            if cur is not None:
                raise TagError(f"hadith_copy_tags: {t} opens inside {cur.tag}.")
            cur = Elem(t[1:].split()[0].rstrip(">"), t, w, w, k)
    if cur is not None:
        raise TagError(f"hadith_copy_tags: {cur.tag} is not closed.")
    return out


def from_elements(elems: list[Elem]) -> tuple[list[tuple[int, str]], list[int]]:
    """The tags and the words they go before, in order: empty elements first where several start at a word."""
    tags: list[tuple[int, str]] = []
    where: list[int] = []
    last = -1
    for e in sorted(elems, key=lambda e: (e.start, e.end > e.start, e.order)):
        if e.start < last:
            raise TagError(f"hadith_copy_tags: {e.tag} starts inside the element before it.")
        tags += [(0, e.tag), (0, f"</{e.kind}>")]
        where += [e.start, e.end]
        last = e.end
    return tags, where


def word_places(copy: Copy) -> tuple[dict[tuple[str, int, int], int], dict[tuple[str, int, int], int]]:
    """(file, line, column) -> the first and the last copy word that starts there (a ligature is several words
    at one column)."""
    first: dict[tuple[str, int, int], int] = {}
    last: dict[tuple[str, int, int], int] = {}
    for j, x in enumerate(copy.where):
        first.setdefault(x, j)
        last[x] = j
    return first, last


def read_headings(rows: list[dict], copy: Copy) -> dict[str, tuple[int, int]]:
    """chapter -> (its first word, the word after its last), from headings.csv's rows: the words that start
    at those columns of those lines (the copy's files without tags; lines and columns counted from 0). A
    ligature is several words at one column: the first of them starts a heading, the last ends one."""
    first, last = word_places(copy) if rows else ({}, {})

    def word_at(at: dict, name: str, line: str, col: str) -> int:
        j = at.get((name, int(line), int(col)))
        if j is None:
            raise TagError(f"hadith_copy_tags: {HEADINGS}: no word starts at {name} line {line} column {col}.")
        return j

    out = {}
    for r in rows:
        a = word_at(first, r["file"], r["line"], r["col"])
        b = word_at(last, r["file"], r["end_line"], r["end_col"]) + 1
        if not a < b or r["chapter"] in out:
            raise TagError(f"hadith_copy_tags: {HEADINGS}: chapter {r['chapter']}: words {a}-{b}.")
        out[r["chapter"]] = (a, b)
    return out


def apply_headings(elems: list[Elem], heads: dict[str, tuple[int, int]], rebound: bool, st: Counter) -> None:
    """Each chapter of heads put around its heading's words; what overlapped them gives way: an element
    that starts before the heading ends at it, one that starts inside it starts after it. A heading
    inside an element that goes on after it stops the run, except in a hadith that rebound() puts
    where its number is printed."""
    found = {e.chapter: e for e in elems if e.chapter in heads}
    missing = set(heads) - set(found)
    if missing:
        raise TagError(f"hadith_copy_tags: {HEADINGS}: chapters {sorted(missing)} are not in the copy.")
    for c, (a, b) in heads.items():
        e = found[c]
        e.start, e.end = a, b
        st["chapters put around their heading (headings.csv)"] += 1
        for o in elems:
            if o is e or o.end <= a or o.start >= b:
                continue
            if o.start < a:
                if o.end > b and not (rebound and o.kind == "hadith"):
                    raise TagError(f"hadith_copy_tags: chapter {c}: its heading stands inside {o.tag}.")
                o.end = a
            else:
                o.start, o.end = b, max(o.end, b)
            st["elements given way to a heading"] += 1


def apply_splits(elems: list[Elem], rows: list[dict], copy: Copy, st: Counter) -> None:
    """issue 78: each row of splits.csv a hadith of its own from the copy word at its file, line and column (the
    number the print gives it) to where the hadith it stood in ended; that one ends there. The new hadith is
    <hadith n="key" split="..">: Nm where the print sets a mim, N-2 where it repeats the number with no mark,
    the print's own number where the OpenITI copy has no hadith of that number (the user, 2026-12-27). A number
    the copy prints after every tag (Tirmidhi 3956) starts a hadith that runs to the next tag or the end."""
    first, _ = word_places(copy) if rows else ({}, {})
    for r in rows:
        r = dict(r, key=r["key"].split(":", 1)[-1], split=r["split"].split(":", 1)[-1])   # keys: coll:n
        j = first.get((r["file"], int(r["line"]), int(r["col"])))
        if j is None:
            raise TagError(f"hadith_copy_tags: {SPLITS}: {r['key']}: no word starts at {r['file']} line {r['line']} "
                           f"column {r['col']}.")
        o = next((e for e in elems if e.kind == "hadith" and e.start < j < e.end
                  and (e.n == r["split"] or dict(ATTR.findall(e.tag)).get("split") == r["split"])), None)
        outside = o is None and not any(e.start <= j < e.end for e in elems)
        if (o is None and not outside) or any(e.n == r["key"] for e in elems if e.kind == "hadith"):
            raise TagError(f"hadith_copy_tags: {SPLITS}: {r['key']}: hadith {r['split']} does not hold that word, "
                           "or the key is taken.")
        if outside:      # its words after every tag (Tirmidhi 3956, after 3955): to the next tag or the end
            end = min([e.start for e in elems if e.start > j] + [len(copy.words)])
            after = max((e for e in elems if e.end <= j), key=lambda e: (e.end, e.order), default=None)
            elems.append(Elem("hadith", f'<hadith n="{r["key"]}" split="{r["split"]}">', j, end,
                              (after.order if after else 0) + 0.25))
            st["hadith split off where the print numbers them on their own (splits.csv)"] += 1
            continue
        elems.append(Elem("hadith", f'<hadith n="{r["key"]}" split="{r["split"]}">', j, o.end, o.order + 0.25))
        o.end = j
        st["hadith split off where the print numbers them on their own (splits.csv)"] += 1


def title_spans(copy: Copy) -> list[tuple[int, int, str]]:
    """Each Shamela heading of the copy: (its first word, the word after its last, its contents id). The
    Bismillah sign set just above a heading (U+FDFD) is counted in."""
    out = []
    j = 0
    for name in copy.names:
        text = "\n".join(copy.lines[name])
        offs, at = [], 0
        for line in copy.lines[name]:
            offs.append(at)
            at += len(line) + 1
        mine = []                       # (offset in the file, word) of this file's words
        while j < len(copy.where) and copy.where[j][0] == name:
            mine.append((offs[copy.where[j][1]] + copy.where[j][2], j))
            j += 1
        places = [x for x, _ in mine]
        for m in TITLE.finditer(text):
            lo, hi = bisect.bisect_left(places, m.start()), bisect.bisect_left(places, m.end())
            if lo >= hi:
                continue
            a, b = mine[lo][1], mine[hi - 1][1] + 1
            if lo > 0 and text[places[lo - 1]] == "\uFDFD" and ONLY_MARKUP.fullmatch(text[places[lo - 1] + 1:m.start()]):
                a = next(k for x, k in mine if x == places[lo - 1])
            toc = TOC_ID.search(m.group())
            out.append((a, b, toc.group(1) if toc else ""))
    return out


def opening(copy: Copy, b: int) -> bool:
    """Whether copy word b opens a narration: a printed number ("12 - ") or a word after a dash ("- haddathana")."""
    if b >= len(copy.words):
        return False
    n, li, at = copy.where[b]
    before = copy.lines[n][li][:at]
    return printed_number(copy, b) is not None or before[before.rfind(">") + 1:].strip().endswith("-")


def heading_chapters(elems: list[Elem], copy: Copy, number: int, st: Counter) -> None:
    """issue 101 (the user, 2026-12-27: "Do what is consistent with the print"): a Shamela heading the OpenITI
    copy has no chapter for, left inside a hadith's tag, is a chapter of its own, <chapter n=".." toc="..">,
    numbered on from number in the copy's order, so that the app shows it as a heading and not as the hadith's
    words. The hadith: one that starts with the heading starts after it; one that ends with it, or goes on
    with the heading's own words (a verse reference, the chapter's text), ends before it, and those words are
    the chapter's text; one whose own opening follows the heading (its number not printed at its start)
    starts after it, and the words before the heading go to the hadith before; one printed with its number
    before the heading and going on after it with a narration of its own ("- haddathana", or its number
    again) goes on after it as a part (part="2"), as rebound() puts a hadith printed again after a heading."""
    for a, b, toc in title_spans(copy):
        o = next((e for e in elems if e.kind == "hadith" and e.start <= a and b <= e.end and e.end > e.start), None)
        if o is None or any(e.kind != "hadith" and e.start < b and a < e.end for e in elems):
            continue
        elems.append(Elem("chapter", f'<chapter n="{number}" toc="{toc}">', a, b, o.order + 0.5))
        number += 1
        if o.start == a:
            o.start = b
            st["headings made chapters: at a hadith's start"] += 1
        elif b >= o.end:
            o.end = a
            st["headings made chapters: at a hadith's end"] += 1
        elif opening(copy, b) and copy.words[o.start] != o.n:
            before = next((e for e in elems if e.kind == "hadith" and e.end == o.start and e.end > e.start), None)
            if before is not None:
                before.end = a
            o.start = b
            st["headings made chapters: before a hadith's own opening"] += 1
        elif opening(copy, b) and printed_number(copy, b) in (None, int(o.n) if o.n.isdigit() else None):
            part = 1 + sum(1 for e in elems if e.kind == "hadith" and e.n == o.n)
            elems.append(Elem("hadith", f'<hadith n="{o.n}" part="{part}">', b, o.end, o.order + 0.75))
            o.end = a
            st["headings made chapters: a hadith going on after them as a part"] += 1
        else:
            o.end = a
            st["headings made chapters: their own words after them, the chapter's text"] += 1


NUMBERED = re.compile(r"[0-9\u0660-\u0669]+\s*(?:\([^()\s]{1,2}\)\s*)?(?:-|\s+[0-9\u0660-\u0669]+\s*-)")
SECOND = re.compile(r"[0-9\u0660-\u0669]+\s*(?:\([^()\s]{1,2}\)\s*)?-?\s+")   # a number, then the next


def printed_number(copy: Copy, j: int) -> int | None:
    """The number of a hadith whose printed number is copy word j ("12 - ", "12 (m) - ", "12 13 - ")."""
    n, li, at = copy.where[j]
    if not copy.words[j].isdigit() or not NUMBERED.match(copy.lines[n][li], at):
        return None
    return int(copy.words[j])


def rebound(elems: list[Elem], copy: Copy, st: Counter, slips: list | None = None) -> list[Elem]:
    """The hadith put where the copy prints their numbers (see the module's note); books and chapters
    stay. New hadith for the numbers the OpenITI copy has none for. slips: gets (the number printed,
    the OpenITI copy's hadith there, the copy's file and line) for each likely slip in the copy's numbers."""
    hs = [e for e in elems if e.kind == "hadith"]
    others = [e for e in elems if e.kind != "hadith"]
    keys = {e.n for e in hs}
    nums = sorted(int(k) for k in keys if k.isdigit())
    missing = set(range(nums[0], nums[-1] + 1)) - set(nums) if nums else set()
    titles = sorted((o.start, o.end) for o in others if o.end > o.start)
    t_starts = [s for s, _ in titles]

    def in_title(j: int) -> bool:
        i = bisect.bisect_right(t_starts, j) - 1
        return i >= 0 and titles[i][0] <= j < titles[i][1]

    def wanted(n: int | None) -> bool:
        return n is not None and (str(n) in keys or n in missing)

    # a number at the start of a line where the OpenITI copy starts another hadith (with words), whose
    # own number the copy prints nowhere: a slip in the copy's typing ("4515 - " for 4513); the OpenITI
    # copy's hadith stays
    printed_any = {int(copy.words[j]) for j in range(len(copy.words))
                   if copy.words[j].isdigit() and printed_number(copy, j) is not None}
    starts_at: dict[int, list[Elem]] = defaultdict(list)
    for e in hs:
        if e.end > e.start:
            starts_at[e.start].append(e)

    def slip(j: int, n: int) -> Elem | None:
        return next((e for e in starts_at.get(j, []) if e.n != str(n) and e.n.isdigit()
                     and int(e.n) not in printed_any), None)

    cands = []
    for j in range(len(copy.words)):
        if copy.first_in_line[j] and wanted(n := printed_number(copy, j)) and not in_title(j):
            if (e := slip(j, n)) is not None:
                st["likely slips in the copy's numbers (the OpenITI copy's hadith kept)"] += 1
                if slips is not None:
                    slips.append((n, e.n, *copy.where[j][:2]))
                continue
            cands.append((j, n))
    import hadith_copy_read as hr
    keep = hr.in_order([n for _, n in cands])
    # out of the order of the numbers but printed once: taken where the OpenITI copy has no hadith of that
    # number, or where its own hadith is (the print's order differs from the numbers': 2976, 2973, 2977)
    once = Counter(n for _, n in cands)

    def own(j: int, n: int) -> bool:
        return str(n) not in keys or any(e.n == str(n) and e.start <= j < max(e.end, e.start + 1) for e in hs)

    keep = [k or (once[n] == 1 and own(j, n)) for (j, n), k in zip(cands, keep)]
    st["hadith numbers printed at the start of a line out of the numbers' order, printed once (taken)"] += sum(
        keep) - sum(hr.in_order([n for _, n in cands]))
    sel = [c for c, k in zip(cands, keep) if k]
    st["hadith numbers printed at the start of a line, out of the print's order (not taken)"] += len(cands) - len(sel)
    # the same number again: a part (after a book or chapter), else the number printed again inside it
    starts: list[tuple[int, int, int]] = []          # (word, number, part)
    o_starts = sorted(o.start for o in others)
    for j, n in sel:
        if starts and starts[-1][1] == n:
            if bisect.bisect_left(o_starts, starts[-1][0]) < bisect.bisect_right(o_starts, j):
                starts.append((j, n, starts[-1][2] + 1))
                st["hadith printed again after a heading (a part)"] += 1
            else:
                st["hadith numbers printed again inside their hadith (text)"] += 1
            continue
        starts.append((j, n, 1))
    # numbers inside a line: only the number expected between two that are taken, and not a second number
    # of the hadith before ("408 - 409 - ": 409 is printed with 408)
    def second_number(x: int) -> bool:
        if x == 0 or not copy.words[x - 1].isdigit():
            return False
        (n1, l1, a1), (n2, l2, a2) = copy.where[x - 1], copy.where[x]
        return (n1, l1) == (n2, l2) and SECOND.fullmatch(copy.lines[n1][l1][a1:a2]) is not None

    more = []
    taken_n = {n for _, n, _ in starts}
    for (j1, n1, _), (j2, n2, _) in zip(starts, starts[1:]):
        j = j1 + 1
        for n in range(n1 + 1, n2):
            if not wanted(n) or n in taken_n:
                continue
            hit = next((x for x in range(j, j2) if copy.words[x] == str(n) and printed_number(copy, x) == n
                        and copy.lines[copy.where[x][0]][copy.where[x][1]][copy.where[x][2] - 1:copy.where[x][2]].isspace()
                        and not in_title(x) and not second_number(x)), None)
            if hit is not None:
                more.append((hit, n, 1))
                j = hit + 1
    st["hadith numbers printed inside a line (taken)"] += len(more)
    starts = sorted(starts + more)
    taken = {n for _, n, _ in starts}
    # the numbers printed with each start ("1543 - 1544 - ": 1544 is printed with 1543)
    with_start: dict[int, int] = {}
    for j, n, _ in starts:
        x = j + 1
        while x < len(copy.words) and copy.words[x].isdigit() and second_number(x):
            with_start.setdefault(int(copy.words[x]), j)
            x += 1
    nostart = [e for e in hs if int(e.n) not in taken] if all(e.n.isdigit() for e in hs) else []
    taken_at = {j for j, _, _ in starts} | set(o_starts)

    def kept_at(e: Elem) -> int:
        i = bisect.bisect_right(t_starts, e.start) - 1      # not inside a title
        return titles[i][1] if i >= 0 and titles[i][0] < e.start < titles[i][1] else e.start

    # printed only with another hadith's number, where the OpenITI copy starts it at that hadith's start:
    # no words of its own; it goes right after that hadith ("1543 - 1544 - ": 1544)
    joined = {e.n: with_start[int(e.n)] for e in nostart
              if int(e.n) in with_start and kept_at(e) in {with_start[int(e.n)]}}
    nostart_kept = [e for e in nostart if e.n not in joined]
    st["hadith whose number the copy does not print where they start (kept where they were)"] += len(
        {e.n for e in nostart_kept})
    bounds = sorted({j for j, _, _ in starts} | {o.start for o in others} | {e.start for e in nostart_kept})

    def end_of(s: int) -> int:
        i = bisect.bisect_right(bounds, s)
        return bounds[i] if i < len(bounds) else len(copy.words)

    by_start = sorted(hs, key=lambda e: e.start)
    h_starts = [e.start for e in by_start]

    def holder(j: int) -> Elem | None:
        i = bisect.bisect_right(h_starts, j) - 1
        while i >= 0 and not by_start[i].start <= j < by_start[i].end:
            if by_start[i].end <= j and by_start[i].start < by_start[i].end:
                return None
            i -= 1
        return by_start[i] if i >= 0 else None

    out = list(others)
    first_start = {}
    for j, n, part in starts:
        old = holder(j)
        attrs = f' part="{part}"' if part > 1 else ""
        if str(n) not in keys:
            attrs += f' split="{old.n if old else "text"}"'
            st["hadith printed on their own that the OpenITI copy joins to another (new keys)"] += 1
        order = (old.order if old else 0) + 0.5
        e = Elem("hadith", f'<hadith n="{n}"{attrs}>', j, end_of(j), order)
        first_start.setdefault(n, j)
        out.append(e)
    kept: dict[int, list[Elem]] = defaultdict(list)
    for e in nostart:
        if e.n in joined:
            out.append(Elem("hadith", e.tag, end_of(joined[e.n]), end_of(joined[e.n]), e.order))
            st["hadith of the OpenITI copy printed only with another's number (no words of their own)"] += 1
        else:
            kept[kept_at(e)].append(e)
    for s, es in kept.items():
        es.sort(key=lambda e: e.order)
        for k, e in enumerate(es):
            # empty where another element starts at the same word (it comes after), or another kept one follows
            last = k == len(es) - 1 and s not in taken_at
            out.append(Elem("hadith", e.tag, s, end_of(s) if last else s, e.order))
    moved = sum(1 for e in hs if e.n.isdigit() and first_start.get(int(e.n), e.start) != e.start)
    st["hadith moved to where their number is printed"] += moved
    return out


def check_order(out: dict[str, str], tags: list[tuple[int, str]], heads: dict, rebound_: bool) -> None:
    """The books and chapters in the OpenITI copy's order (apart from those heads moves); the hadith too,
    except in a rebound collection, which must still have every hadith of the OpenITI copy."""
    got = [x.group() for n in sorted(out) for x in TAG_ANY.finditer(out[n])]
    want = [t for _, t in tags]

    def skeleton(seq: list[str], hadith: bool) -> list[str]:
        res, skip = [], False
        for t in seq:
            if t.startswith("</"):
                if not skip:
                    res.append(t)
                skip = False
                continue
            kind = t[1:].split()[0].rstrip(">")
            a = dict(ATTR.findall(t))
            chap = a.get("n") if kind == "chapter" else a.get("chapter") if kind == "book" else None
            skip = ((kind == "hadith" and (not hadith or "split" in a or "part" in a))
                    or (chap is not None and chap in heads)
                    or (kind == "chapter" and "toc" in a))
            if not skip:
                res.append(t)
        return res

    if skeleton(got, not rebound_) != skeleton(want, not rebound_):
        raise TagError("hadith_copy_tags: the tags are not in the OpenITI copy's order; nothing written.")
    if rebound_:
        old = {dict(ATTR.findall(t))["n"] for t in want if t.startswith("<hadith")}
        new = {dict(ATTR.findall(t))["n"] for t in got if t.startswith("<hadith")}
        if old - new:
            raise TagError(f"hadith_copy_tags: hadith {sorted(old - new)[:5]} are not in the copy; nothing written.")


def tag_copy(openiti_text: str, files: dict[str, str], st: Counter, headings: list[dict] | None = None,
             rebound_: bool = False, slips: list | None = None, splits: list[dict] | None = None) -> dict[str, str]:
    """The volume files of the copy with the OpenITI copy's tags put in, the headings of headings.csv,
    (rebound_) the hadith where their numbers are printed, the hadith of splits.csv and the headings left
    inside a hadith made chapters (heading_chapters); checked. slips: see rebound()."""
    if any(TAG_ANY.search(t) for t in files.values()):
        raise TagError("hadith_copy_tags: the copy already holds tags; it is read as it is.")
    a, tags = openiti(openiti_text)
    copy = Copy(files)
    m = align(a, copy.words)
    st["OpenITI words"] += len(a)
    st["copy words"] += len(copy.words)
    st["OpenITI words lined up"] += sum(1 for x in m if x is not None)
    where = targets(tags, m, copy, st)
    heads = read_headings(headings or [], copy)
    elems = elements(tags, where)
    before = [(e.tag, e.start, e.end) for e in elems]
    apply_headings(elems, heads, rebound_, st)
    if rebound_:
        elems = rebound(elems, copy, st, slips)
    apply_splits(elems, splits or [], copy, st)
    numbers = [int(dict(ATTR.findall(t)).get("n" if t.startswith("<chapter") else "chapter", 0))
               for _, t in tags if t.startswith("<chapter") or (t.startswith("<book") and "chapter=" in t)]
    heading_chapters(elems, copy, max(numbers, default=0) + 1, st)
    if [(e.tag, e.start, e.end) for e in elems] != before:
        new_tags, where = from_elements(elems)
    else:
        new_tags = tags
    out = place(copy, new_tags, where, st)
    if {n: hc.strip_copy(t) for n, t in out.items()} != files:
        raise TagError("hadith_copy_tags: the tagged copy does not give the copy back; nothing written.")
    check_order(out, tags, heads, rebound_)
    return out


def page_before(text: str, line: int) -> str:
    """The page of a line of a copy's file: the last page line before it."""
    for x in reversed(text.split("\n")[:line]):
        if m := hc.PAGE_LINE.fullmatch(x):
            return m.group(1) + (f":{m.group(2)}" if m.group(2) else "")
    return ""


def run(colls, root: Path = ht.HADITH_DIR, replace: bool = False, report: Path | None = REPORT) -> dict[str, Counter]:
    done = {}
    slips: dict[str, list[tuple]] = {}
    for coll in colls:
        st: Counter = Counter()
        d = hc.print_dir(coll, root)
        names = sorted(p.name for p in d.glob("vol-*.md") if not p.name.endswith("-editor.md"))
        now = {n: ht.read(d / n) for n in names}
        plain = {n: hc.strip_copy(t) for n, t in now.items()}
        heads = ht.read_csv(d / HEADINGS, HEADING_COLUMNS) if (d / HEADINGS).exists() else []
        splits = ht.read_csv(d / SPLITS, SPLIT_COLUMNS) if (d / SPLITS).exists() else []
        found: list[tuple] = []
        tagged = tag_copy(ht.read(ht.print_path(coll, root)), plain, st, heads, coll in REBOUND, found, splits)
        slips[coll] = [(n, k, page_before(plain[f], line)) for n, k, f, line in found]
        if now != plain and now != tagged and not replace:
            raise TagError(f"hadith_copy_tags: {coll}: the copy holds other tags; nothing written (--replace, "
                           "with the user's yes).")
        for n in names:
            if now[n] != tagged[n]:
                (d / n).write_bytes(tagged[n].encode("utf-8"))
                st["files written"] += 1
            else:
                st["files the same"] += 1
        if (ht.links_dir(coll, root) / "isnad.csv").exists():
            st.update(carry_isnad(coll, common.load_script("h01_hadith_import.py"), root, replace))
        st.update(place_split_english(coll, common.load_script("h01_hadith_import.py"), root, replace))
        st.update(place_split_refs(coll, common.load_script("h01_hadith_import.py"), root, replace))
        done[coll] = st
    if report is not None:
        write_report(done, report, slips)
    return done


def write_report(done: dict[str, Counter], report: Path, slips: dict[str, list[tuple]] | None = None) -> None:
    out = [f"# {SCRIPT} {VERSION}: the hadith tags in the Shamela 4 copies", ""]
    for coll, st in done.items():
        out += [f"## {coll}", ""] + [f"- {k}: {v:,}" for k, v in st.items()] + [""]
        if (slips or {}).get(coll):
            out += ["Likely slips in the copy's numbers (to check against the print; the OpenITI copy's hadith "
                    "kept there):", ""]
            out += [f"- page {pg}: the copy prints {n} where the OpenITI copy has {k}" for n, k, pg in slips[coll]]
            out += [""]
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(out), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--collection", action="append", choices=SEVEN, help="default: all seven")
    ap.add_argument("--replace", action="store_true", help="replace other tags (only with the user's yes)")
    a = ap.parse_args()
    done = run(a.collection or SEVEN, replace=a.replace)
    for coll, st in done.items():
        print(f"## {coll}")
        for k, v in st.items():
            print(f"- {k}: {v:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
