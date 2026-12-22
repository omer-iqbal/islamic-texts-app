"""Where each ayah's passage starts in a tafsir copy (used by t01_tafsir_import.py).

A copy marks its ayahs in one of three ways, and each is read as the copy gives it:
    anchor   Shamela's <span id="aya-N"> before each ayah (al-Turki's Tabari): N is Shamela's ayah
             number 1..6236, which is ours in order (tafsir-sources.md). Anchors with nothing but
             tags and spaces between them start one passage on several ayahs.
    heading  the copy's own heading "[Sura NAME (n) : ayah a]" or "... : ayahs a to b" (the
             Kashshaf, al-Razi, al-Qurtubi, Abu Hayyan), in its title tags; in al-Qurtubi and Abu
             Hayyan read with vowel marks set aside, as a few of their headings are voweled.
    text     no marks (Salama's Ibn Kathir): the copy prints each group of ayahs in full before
             commenting on it, so each ayah is found by its own words, in the Quran's order, after
             the one before; a run of ayahs printed one after another starts one passage. An ayah
             whose words repeat a few ayahs away (a refrain) is placed by its neighbours, and an
             ayah printed in the copy's own spelling is found with those differences set aside
             (see find_ayahs). A
             passage's range also takes the ayahs whose numbers "(N)" are printed in its opening
             bracket when no passage has them (an ayah of one or two words, such as Ya Sin, is not
             looked for by its words).
A surah's title (a title tag that opens with "sura" or "tafsir sura") between the last passage of
one surah and the first of the next starts a passage of its own, keyed S:intro by t01
(the cut's first ayah is 0). A copy whose surah titles are plain lines (al-Baghawi) has them found
as lines that open with "sura" (sura_line_cuts). A copy that prints each group of ayahs in a bracket
with their numbers (al-Baghawi) also has a surah's opening ayahs cut where they are printed when they
are too short to be found by their words (printed_openings).

Every cut is at the start of a line. Nothing here changes text: the cuts are offsets.
"""

from __future__ import annotations

import bisect
import re
from collections import defaultdict
from dataclasses import dataclass

from arabic import rasm

ANCHOR = re.compile(r'<span id="aya-(\d+)"></span>')
TITLE = re.compile(r"<span data-type=['\"]title['\"] id=toc-\d+>(.*?)</span>", re.S)
TAG = re.compile(r"<[^<>]*>")
DIG = "[0-9\u0660-\u0669]+"


def _ar(bw: str) -> str:
    table = {"A": 0x627, "y": 0x64A, "t": 0x62A, "s": 0x633, "w": 0x648, "r": 0x631, "p": 0x629, "f": 0x641,
             "|": 0x622, "l": 0x644, "<": 0x625, "Y": 0x649, "E": 0x639, "q": 0x642, ">": 0x623}
    return "".join(chr(table[c]) if c in table else c for c in bw)


SURA = _ar("swrp")
HEAD = re.compile(
    r"\[\s*" + SURA + r"\s+[^\]\(]{1,60}?\(\s*(" + DIG + r")\s*\)\s*:\s*(?:" + "|".join(
        _ar(w) for w in ("Al|yAt", "Al|yp", "|yp", "|yAt")) + r")\s*(" + DIG + r")(?:\s*(?:"
    + "|".join(_ar(w) for w in ("<lY", "AlY", "ElY")) + r"|-)\s*(" + DIG + r"))?\s*\]")

DROP = {ord(c): None for c in "\u0627\u0648\u064a"}
KEEP = re.compile("[\u0621-\u064a]")


def key(word: str) -> str:
    """A word's letters, with long vowels (alif, waw, ya) and hamza dropped and ta marbuta as ha, so
    that the Uthmani spelling of our ayahs and the ordinary spelling of the commentaries agree."""
    letters = "".join(KEEP.findall(rasm(word))).replace("\u0629", "\u0647")
    return letters.translate(DROP)


def number(s: str) -> int:
    return int(s)  # int() reads Arabic-Indic digits too


SURA_OPENERS = {key(_ar(w)) for w in ("swrp", "Alswrp", "swrty", "swrtA")}
# Words that may come before "sura" in a surah's title: "tafsir sura ...", "al-qawl fi tafsir al-sura
# allati yudhkaru fiha ..." (al-Tabari), "awwal tafsir al-sura ...".
LEAD = {key(_ar(w)) for w in ("tfsyr", "Alqwl", "fy", ">wl")}


def is_sura_title(title: str) -> bool:
    words = [k for k in (key(w) for w in TAG.sub(" ", title).split()) if k]
    while words and words[0] in LEAD:
        words = words[1:]
    return bool(words) and words[0] in SURA_OPENERS


@dataclass(frozen=True)
class Cut:
    offset: int      # where the passage starts in the copy's text (a line start)
    surah: int
    first: int       # first ayah; 0 for what precedes a surah's first ayah
    last: int
    how: str         # anchor | heading | text | sura


PAGE_OPEN = '<page n="'


def line_start(text: str, pos: int, floor: int = 0) -> int:
    """The start of the line holding pos, not before floor. A page's first line starts at the page's
    marker, so that a cut there takes the marker with it."""
    nl = text.rfind("\n", 0, pos) + 1
    ms = text.rfind(PAGE_OPEN, 0, pos)
    if ms >= 0:
        me = text.find("/>", ms) + 2
        if nl <= me <= pos:
            return max(ms, floor)
    return max(nl, floor)


def anchor_cuts(text: str, ayahs: list[tuple[int, int]]) -> list[Cut]:
    """Cuts at Shamela's ayah anchors; adjacent anchors make one cut. ayahs[n-1] is ayah n."""
    out: list[Cut] = []
    prev_end = -1
    for m in ANCHOR.finditer(text):
        s, a = ayahs[int(m[1]) - 1]
        between = TAG.sub("", text[prev_end:m.start()]) if prev_end >= 0 else "x"
        if out and not between.strip() and out[-1].surah == s and out[-1].last == a - 1:
            c = out[-1]
            out[-1] = Cut(c.offset, s, c.first, a, "anchor")
        else:
            out.append(Cut(line_start(text, m.start(), 0), s, a, a, "anchor"))
        prev_end = m.end()
    return out


# Vowel marks, dagger alif and tatweel: some copies vowel a few of their headings (al-Qurtubi's "ayatan").
MARKS = re.compile("[\u064b-\u0652\u0670\u0640]")


def heading_cuts(text: str, marks_aside: bool = False) -> list[Cut]:
    """Cuts at the copy's ayah headings. marks_aside: read a heading with its vowel marks set aside."""
    out = []
    for m in TITLE.finditer(text):
        h = HEAD.search(MARKS.sub("", m[1]) if marks_aside else m[1])
        if h:
            s, a = number(h[1]), number(h[2])
            b = number(h[3]) if h[3] else a
            out.append(Cut(line_start(text, m.start(), 0), s, a, b, "heading"))
    return out


WORD = re.compile(r"[^\s()\[\]{}\u00ab\u00bb\ufd3e\ufd3f<>.,:;!?\u060c\u061b\u061f\"'*-]+")


def tokens(text: str) -> tuple[list[str], list[int]]:
    """Each word's key and offset (words without letters left out)."""
    keys, offs = [], []
    for m in WORD.finditer(text):
        k = key(m[0])
        if k:
            keys.append(k)
            offs.append(m.start())
    return keys, offs


def printings(keys: list[str], ayah_words: list[list[str]], min_share: float = 0.8,
              common: int = 300) -> list[list[int]]:
    """For each ayah, every word index where it is printed in full: at least min_share of its words
    in place. Candidates come from any of its 3-word sequences (one seen more than `common` times is
    not used). An ayah of fewer than 3 words is not looked for."""
    tri: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for i in range(len(keys) - 2):
        tri[(keys[i], keys[i + 1], keys[i + 2])].append(i)
    out = []
    for words in ayah_words:
        ks = [k for k in (key(w) for w in words) if k]
        starts: set[int] = set()
        if len(ks) >= 3:
            for j in range(len(ks) - 2):
                occ = tri.get((ks[j], ks[j + 1], ks[j + 2]), [])
                if len(occ) <= common:
                    starts.update(o - j for o in occ if o >= j)
        good = [p for p in sorted(starts)
                if sum(1 for n, k in enumerate(ks) if p + n < len(keys) and keys[p + n] == k) >= min_share * len(ks)]
        out.append(good)
    return out


PRINTED_BEFORE = re.compile("(?:\ufd3f|\\(\\s*[0-9\u0660-\u0669]+\\s*\\))[\\s\u00ac]*$")


def _chain(cands: list[list[int]]) -> dict[int, int]:
    """The longest chain of printings in strictly increasing position, one per ayah at most; then
    for each ayah in it the earliest of its printings that keeps the order."""
    tails: list[int] = []          # smallest end position of a chain of each length
    tail_id: list[tuple[int, int]] = []
    back: dict[tuple[int, int], tuple[int, int] | None] = {}
    for n, ps in enumerate(cands):
        for p in sorted(ps, reverse=True):   # decreasing, so that one ayah cannot join twice
            k = bisect.bisect_left(tails, p)
            back[(n, p)] = tail_id[k - 1] if k else None
            if k == len(tails):
                tails.append(p)
                tail_id.append((n, p))
            else:
                tails[k] = p
                tail_id[k] = (n, p)
    chosen: dict[int, int] = {}
    node = tail_id[-1] if tail_id else None
    while node:
        chosen[node[0]] = node[1]
        node = back[node]
    prev = -1
    for n in sorted(chosen):
        chosen[n] = min(next(p for p in cands[n] if p > prev), chosen[n])
        prev = chosen[n]
    return chosen


LAM, HA, TA = "\u0644", "\u0647", "\u062a"


def loose(keys: list[str]) -> str:
    """Words' keys joined, with the spelling differences between a commentary and the mushaf set
    aside: a word written as one or two ("haythuma", "ba'dama", "ha huna"), a word's last ta written
    open or as ta marbuta (key() already reads ta marbuta as ha), and "al-layl" with two lams or
    three."""
    joined = "".join(k[:-1] + HA if k.endswith(TA) else k for k in keys)
    return re.sub(LAM + "{3,}", LAM * 2, joined)


def repeated_nearby(ayahs: list[tuple[int, int]], ayah_words: list[list[str]], within: int = 10) -> set[int]:
    """Ayahs of 3 words or more whose words are those of another ayah of their surah at most `within`
    ayahs away: a refrain (55:13, 55:16, ...), or 18:89 and 18:92. A printing cannot tell which
    of the two it is."""
    by: dict[tuple[int, tuple[str, ...]], list[int]] = defaultdict(list)
    for n, ((s, _), words) in enumerate(zip(ayahs, ayah_words)):
        ks = tuple(k for k in (key(w) for w in words) if k)
        if len(ks) >= 3:
            by[(s, ks)].append(n)
    return {n for ns in by.values() for n in ns if any(m != n and abs(m - n) <= within for m in ns)}


def find_ayahs(text: str, ayah_words: list[list[str]],
               ayahs: list[tuple[int, int]] | None = None) -> list[tuple[int, int] | None]:
    """For each ayah, (first, last) word index of the printing chosen for it, or None.

    A printing that opens a bracket (U+FD3F) or follows an ayah number "(N)" is how the copy prints
    the ayahs it comments on; any other is a quote. First the longest chain of such printings in
    the Quran's order is taken; then an ayah still without one takes the earliest of its other
    printings that lies between its neighbours' (a quote is better than nothing).

    With [ayahs] (each one's surah and number), an ayah repeated nearby (repeated_nearby) is left
    out of the chain: the chain could give it its twin's printing and so cut on the wrong side of
    the ayahs between them. It is placed afterwards, between its neighbours. Last, an ayah still not
    found takes a printing between its neighbours whose words are its own in the copy's spelling
    (loose): the whole ayah, at a printed spot."""
    keys, offs = tokens(text)
    cands = printings(keys, ayah_words)
    printed = [[p for p in ps if PRINTED_BEFORE.search(text, max(0, offs[p] - 12), offs[p])] for ps in cands]
    if ayahs is not None:
        twins = repeated_nearby(ayahs, ayah_words)
        printed = [[] if n in twins else ps for n, ps in enumerate(printed)]
    chosen = _chain(printed)
    order = sorted(chosen)

    def between(n: int) -> tuple[int, int]:
        k = bisect.bisect_left(order, n)
        return (chosen[order[k - 1]] if k else -1), (chosen[order[k]] if k < len(order) else len(keys))

    for n, ps in enumerate(cands):
        if n in chosen or not ps:
            continue
        lo, hi = between(n)
        inside = [p for p in ps if lo < p < hi]
        if inside:
            chosen[n] = inside[0]
            bisect.insort(order, n)
    length = {n: len([w for w in words if key(w)]) for n, words in enumerate(ayah_words)}
    for n, words in enumerate(ayah_words):
        ks = [k for k in (key(w) for w in words) if k]
        if n in chosen or len(ks) < 3:
            continue
        lo, hi = between(n)
        want = loose(ks)
        for i in range(lo + 1, hi):
            if not PRINTED_BEFORE.search(text, max(0, offs[i] - 12), offs[i]):
                continue
            m = next((m for m in range(max(1, len(ks) - 2), len(ks) + 3) if loose(keys[i:i + m]) == want), None)
            if m:
                chosen[n], length[n] = i, m
                bisect.insort(order, n)
                break
    return [(chosen[n], chosen[n] + length[n] - 1) if n in chosen else None for n in range(len(ayah_words))]


def text_cuts(text: str, ayahs: list[tuple[int, int]], ayah_words: list[list[str]],
              max_gap: int = 2) -> tuple[list[Cut], list[tuple[int, int] | None]]:
    """Cuts where a run of ayahs printed one after another starts. An ayah not found that lies
    inside a run (its neighbours found with room for it between) belongs to that run."""
    found = find_ayahs(text, ayah_words, ayahs)
    _, offs = tokens(text)
    out: list[Cut] = []
    run_end = None   # word index where the current run's last found ayah ends
    for n, ((s, a), hit) in enumerate(zip(ayahs, found)):
        if hit is None:
            continue
        p, q = hit
        prev = out[-1] if out else None
        joined = (prev is not None and prev.surah == s and run_end is not None
                  and 0 <= p - run_end - 1 <= max_gap + _missing_words(ayah_words, ayahs, prev.last, a, s))
        at = line_start(text, offs[p], 0)
        if joined or (prev is not None and prev.surah == s and at == prev.offset):
            # printed one after another, or on the line where the passage before starts: one passage
            out[-1] = Cut(prev.offset, s, prev.first, a, "text")
        else:
            out.append(Cut(at, s, a, a, "text"))
        run_end = q
    return widen_to_printed(text, out), found


PRINTED_NUMBER = re.compile("\\(\\s*(" + DIG + ")\\s*\\)")


def opening_bracket(text: str, start: int, end: int) -> str | None:
    """The passage's opening printing: the text of the first bracket (U+FD3F ... U+FD3E) between
    start and end when nothing but tags and spaces comes before it; else None."""
    o = text.find("\ufd3f", start, end)
    if o < 0 or TAG.sub("", text[start:o]).strip():
        return None
    c = text.find("\ufd3e", o, end)
    return text[o + 1:c] if c >= 0 else None


def widen_to_printed(text: str, cuts: list[Cut]) -> list[Cut]:
    """A passage that opens by printing its ayahs, each followed by its number "(N)", takes in the
    ayahs printed there that no passage's range has (an ayah of one or two words is not looked for
    by its words, nor one whose words open the ayah before it too). The range must stay unbroken."""
    covered: dict[int, set[int]] = defaultdict(set)
    for c in cuts:
        covered[c.surah].update(range(c.first, c.last + 1))
    out = []
    for n, c in enumerate(cuts):
        end = cuts[n + 1].offset if n + 1 < len(cuts) else len(text)
        inner = opening_bracket(text, c.offset, end)
        first, last = c.first, c.last
        if inner is not None:
            nums = sorted({number(m[1]) for m in PRINTED_NUMBER.finditer(inner)})
            new = {a for a in nums if a not in covered[c.surah]}
            span = set(range(first, last + 1)) | new
            if new and span == set(range(min(span), max(span) + 1)):
                first, last = min(span), max(span)
                covered[c.surah].update(new)
        out.append(Cut(c.offset, c.surah, first, last, c.how) if (first, last) != (c.first, c.last) else c)
    return out


def _missing_words(ayah_words, ayahs, last, a, s) -> int:
    """Words of the ayahs between last and a (not found), which may be printed in the run."""
    if a - last <= 1:
        return 0
    idx = {(x, y): i for i, (x, y) in enumerate(ayahs)}
    return sum(len(ayah_words[idx[(s, b)]]) + 1 for b in range(last + 1, a) if (s, b) in idx)


# A line ends at a line break or where a page starts (its marker).
LINE_BREAK = re.compile(r'\n|<page n="[^"<>]*"/>')
# A line's first word, after any tags and spaces.
FIRST_WORD = re.compile(r"(?:<[^<>]*>|[ \t\u00a0])*([^\s<>()\[\]\ufd3f\ufd3e]+)")
# A line that opens with a Quran bracket, after any tags and spaces.
OPENS_BRACKET = re.compile(r"(?:<[^<>]*>|[ \t\u00a0])*\ufd3f")


def sura_line_cuts(text: str, cuts: list[Cut]) -> list[Cut]:
    """For a copy whose surah titles are plain lines (al-Baghawi): a cut at the last line that opens
    with "sura" between the last passage of one surah and the first of the next (or the start of the
    text). A page's first line is a line."""
    out = []
    prev_off, prev_surah = 0, 0
    for c in cuts:
        if c.surah != prev_surah:
            found = None
            for m in LINE_BREAK.finditer(text, prev_off, c.offset):
                w = FIRST_WORD.match(text, m.end())
                if w and w.start(1) < c.offset and key(w[1]) in SURA_OPENERS:
                    found = line_start(text, w.start(1), 0)
            if found is not None and (prev_off < found or prev_surah == 0) and found < c.offset:
                out.append(Cut(found, c.surah, 0, 0, "sura"))
            prev_surah = c.surah
        prev_off = c.offset
    return out


def printed_openings(text: str, cuts: list[Cut], first_ayah: dict[int, list[str]]) -> list[Cut]:
    """For a copy that prints each group of ayahs in a bracket with their numbers (al-Baghawi): a surah
    whose first passage starts after its ayah 1, because its opening ayahs are too short to be found
    by their words (al-Rahman's "al-Rahman (1) 'allama al-Qur'an (2) ..."), gets a passage where they
    are printed. That is the last line between the surah's previous passage and its first one that
    opens with a bracket whose numbers are 1, 2, ... k (k below the first passage's ayah) and whose
    words before "(1)" are ayah 1's. first_ayah: each surah's ayah 1, as word keys."""
    out = []
    prev_off, prev_surah = 0, 0
    for c in cuts:
        if c.surah != prev_surah and c.first > 1 and c.surah in first_ayah:
            best = None
            for m in LINE_BREAK.finditer(text, prev_off, c.offset):
                o = OPENS_BRACKET.match(text, m.end())
                if not o or o.end() > c.offset:
                    continue
                close = text.find("\ufd3e", o.end(), c.offset)
                if close < 0:
                    continue
                inner = text[o.end():close]
                nums = [number(x[1]) for x in PRINTED_NUMBER.finditer(inner)]
                if not nums or nums != list(range(1, len(nums) + 1)) or len(nums) >= c.first:
                    continue
                head = [k for k in (key(w) for w in WORD.findall(inner[:PRINTED_NUMBER.search(inner).start()])) if k]
                if head == first_ayah[c.surah]:
                    best = (line_start(text, o.end() - 1, 0), len(nums))
            if best is not None and (prev_off < best[0] or prev_surah == 0):
                out.append(Cut(best[0], c.surah, 1, best[1], "printed"))
        if c.surah != prev_surah:
            prev_surah = c.surah
        prev_off = c.offset
    return out


def sura_cuts(text: str, cuts: list[Cut]) -> list[Cut]:
    """A cut at the last surah title between the last passage of one surah and the first of the
    next (or the start of the text)."""
    titles = [(m.start(), m[1]) for m in TITLE.finditer(text)]
    starts = [t for t, _ in titles]
    out = []
    prev_off = 0
    prev_surah = 0
    for c in cuts:
        if c.surah != prev_surah:
            lo, hi = bisect.bisect_left(starts, prev_off), bisect.bisect_left(starts, c.offset)
            cand = [(t, x) for t, x in titles[lo:hi] if is_sura_title(x)]
            if cand:
                at = line_start(text, cand[-1][0], 0)
                if at < c.offset:
                    out.append(Cut(at, c.surah, 0, 0, "sura"))
            prev_surah = c.surah
        prev_off = c.offset
    return out
