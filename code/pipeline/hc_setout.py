"""hc_setout - The records of a print that gives a chapter's hadith first and then the commentary on each.

Ibn Raslan's Sharh Sunan Abi Dawud (Dar al-Falah) sets out a chapter so:

    160 - bab ...           the chapter's heading
    778 - ...               each hadith's text, one after the other
    779 - ...
    * * *
    bab ...                 the heading again, with what he says on it
    [778] ...               the commentary on each hadith
    [779] ...

hc_link's records start at one number a hadith, so most of them held the hadith's text alone and the
commentary fell to a neighbour (the user, 2026-12-24: "when the user opens 778, it shows the hadith (as it is
in Ibn Raslan's book) and then the commentary"). For a copy whose layout in the shortlist is "apart", the
records are cut here instead:

  - the commentary on hadith n starts at its line "[n]"; the first one after the hadith starts where
    they end: at the "* * *", or at the heading given again;
  - the hadith's text, from its line "n -", is a record of its own, place matn:<n>, whenever something
    stands between it and its commentary; the app shows it above the commentary. When nothing does (a
    chapter of one hadith), text and commentary stay one record, as printed;
  - a hadith the print gives no commentary of its own number is a record of its text alone.

The numbers are the longest in-order run of "[n]" and, apart, of "n -", so a numbered list inside the
commentary is not taken for hadith. What the run leaves out is settled by the text, never by guessing:
  - a hadith the book puts out of the numbers' order (383 after 390): its own number, where the hadith's
    text is (half of its 5-word sequences), or where the commentary quotes it or stands in the chapter that
    gives its text;
  - a number printed wrong ([2801] for 2810): between two of the run, it is a hadith missing there when the text
    or the quotations are that hadith's.
Anything else stays where it stands, in the record before it.

Nothing here changes a word or moves one: only where records start.
"""

from __future__ import annotations

import bisect
import re

from hc_check import PRINTED, longest_increasing, number_at_start
from hc_link import agrees, evidence, key_grams, pieces
from hc_place import BAB, nearest_group, same_word, tokens_of

APART = "apart"                 # the shortlist's layout for such a copy
MATN = "matn:"                  # the place of a hadith's text that stands apart from its commentary
# "[904] - ..." is a hadith's text, its number in brackets.
D = "[0-9" + chr(0x660) + "-" + chr(0x669) + "]"
BRACKET = re.compile(r"^\W{0,3}?\[[0-9" + chr(0x660) + "-" + chr(0x669) + r"]{1,5}\](?!\s*-)")

# A hadith in parts: "4512/ 1 -", "[2299/ 2]", "[907 m]" (mim: repeated). The number is the hadith's.
PART = re.compile(rf"^\W{{0,3}}?(\[?)\s*({D}{{1,5}})\s*(?:/\s*(?:{D}{{1,2}}|{chr(0x645)})|{chr(0x645)})\s*(\]|-)")
DIGITS = {0x660 + i: str(i) for i in range(10)}


def number_lines(lines: list[tuple[str, int]]) -> tuple[list[tuple[int, int]], list[tuple[int, int]], list[int]]:
    """(plain, bracket, breaks): the (token, number) of each line that starts with "n -" and with "[n]", and
    the tokens where hadith end: a line without a word ("* * *"), or one that starts with bab."""
    plain, bracket, breaks = [], [], []
    at = 0
    for line, _page in lines:
        words = tokens_of(line)
        part, n = PART.match(line), number_at_start(line)
        if part:
            (bracket if part[1] and part[3] == "]" else plain).append((at, int(part[2].translate(DIGITS))))
        elif n is not None:
            (bracket if BRACKET.match(line) else plain).append((at, n))
        elif not words or same_word(words[0][0]) == BAB:
            breaks.append(at)
        at += len(words)
    return plain, bracket, breaks


def in_order(starts: list[tuple[int, int]], known) -> dict[int, int]:
    """number -> token of the longest in-order run of the starts whose number is known."""
    named = [(t, n) for t, n in starts if n in known]
    return {named[j][1]: named[j][0] for j in longest_increasing([n for _, n in named])}


def firsts(run: dict[int, int], starts: list[tuple[int, int]], test) -> dict[int, int]:
    """The run with each number at the first of its own starts since the run's number before it where
    test(number, token) holds; and, for a hadith in parts, at the first of them ("[2299/ 1]", not "[2299/ 3]": the
    starts just before it with the same number)."""
    out: dict[int, int] = {}
    starts = sorted(starts)
    index = {t: i for i, (t, _) in enumerate(starts)}
    before = -1
    for n in sorted(run):
        t = next((t for t, m in starts if m == n and before < t < run[n] and test(n, t)), run[n])
        while index[t] and starts[index[t] - 1][1] == n and starts[index[t] - 1][0] > before:
            t = starts[index[t] - 1][0]
        out[n] = t
        before = run[n]
    return out


def corrected(run: dict[int, int], starts: list[tuple[int, int]], test) -> dict[int, int]:
    """The run of the hadith's texts with a number moved to the start just before its own when that one, whose
    number is printed wrong ("3032 -" twice, the second for 3033), is the hadith's text and its own is not."""
    out = dict(run)
    used = set(run.values())
    starts = sorted(starts)
    index = {t: i for i, (t, _) in enumerate(starts)}
    for n, t in run.items():
        i = index[t]
        if i and starts[i - 1][0] not in used and not test(n, t) and test(n, starts[i - 1][0]):
            out[n] = starts[i - 1][0]
    return out


def strays(run: dict[int, int], starts: list[tuple[int, int]], known, test) -> dict[int, int]:
    """The known numbers that the run lacks, at the first of their own starts where test(number, token) holds,
    wherever it stands. number -> token."""
    out: dict[int, int] = {}
    for t, n in starts:
        if n in known and n not in run and n not in out and test(n, t):
            out[n] = t
    return out


def same_chapter(text: int, t: int, texts: list[int], comments: list[int]) -> bool:
    """Whether the commentary at t can be on the hadith at `text`: after it, and no other hadith's text begins
    between the first commentary after it and t."""
    i = bisect.bisect_right(comments, text)
    first = min(comments[i], t) if i < len(comments) else t
    return text < t and bisect.bisect_right(texts, first) == bisect.bisect_right(texts, t)


def fill(run: dict[int, int], starts: list[tuple[int, int]], wanted: list[int], test) -> dict[int, int]:
    """The numbers of `wanted` that the run lacks, found among the starts it left out: one between the
    starts of the run's numbers around it, where test(number, token) holds. number -> token."""
    order = sorted(run)
    used = set(run.values())
    spare = [t for t, _ in starts if t not in used]
    out: dict[int, int] = {}
    last = -1
    for n in wanted:
        if n in run:
            continue
        i = bisect.bisect_left(order, n)
        lo = max(run[order[i - 1]] if i else -1, last)
        hi = run[order[i]] if i < len(order) else None
        for t in spare:
            if t > lo and (hi is None or t < hi) and test(n, t):
                out[n] = last = t
                break
    return out


def cut(texts: dict[int, int], comments: dict[int, int], breaks: list[int]) -> tuple[list[dict], list[dict]]:
    """(records, matns) from where each hadith's text and commentary start. A record: number, start, matn
    (the token its text starts at when that is a record of its own, else None), after_text (it starts where
    the chapter's hadith end). A matn: number, start. A text after its own commentary is left out: the number
    then stands for something else."""
    texts = {n: t for n, t in texts.items() if n not in comments or t < comments[n]}
    marks = sorted([(t, n, "text") for n, t in texts.items()] + [(t, n, "comment") for n, t in comments.items()])
    records, matns = [], []
    for i, (t, n, kind) in enumerate(marks):
        before = marks[i - 1] if i else None
        if kind == "text":
            if n not in comments:
                records.append({"number": n, "start": t, "matn": None, "after_text": False})
            elif marks[i + 1][1:] != (n, "comment"):
                matns.append({"number": n, "start": t})
        elif before and before[1:] == (n, "text"):
            records.append({"number": n, "start": before[0], "matn": None, "after_text": False})
        else:
            start, after = t, False
            if before and before[2] == "text":
                b = bisect.bisect_right(breaks, before[0])
                if b < len(breaks) and breaks[b] <= t:
                    start, after = breaks[b], True
            records.append({"number": n, "start": start, "matn": texts.get(n), "after_text": after})
    return records, matns


def build(c: str, lines: list[tuple[str, int]], folded, flags, gs: list[int], scheme: str, ours,
          begin: int = 0) -> tuple[list[dict], list[dict]]:
    """hc_link's records for an "apart" copy, and its matns, both with their hadith keys and ends. Nothing
    before the token `begin` counts."""
    table = ours.numbers[c][scheme]
    order = {k: i for i, k in enumerate(ours.keys[c])}
    keys: dict[int, list[str]] = {}
    previous = 0
    for n in sorted(table):
        keys[n] = nearest_group(table[n], order, previous)
        previous = order[keys[n][-1]]
    plain, bracket, breaks = number_lines(lines)
    plain, bracket = [x for x in plain if x[0] >= begin], [x for x in bracket if x[0] >= begin]
    every = sorted(t for t, _ in plain + bracket) + [len(folded)]
    kg = key_grams(ours, c)

    def end(t: int) -> int:
        return every[bisect.bisect_right(every, t)]

    def is_text(n: int, t: int) -> bool:
        have = set(gs[t:end(t)])
        return any(kg[k] and len(kg[k] & have) / len(kg[k]) >= PRINTED for k in keys[n])

    def is_comment(n: int, t: int) -> bool:
        phrases = [p for p in pieces(folded, flags, t, end(t)) if len(p) >= 2]
        ev = evidence(keys[n], set(gs[t:max(t, end(t) - 4)]), phrases, c, ours)
        return agrees(*ev["own"]) and ev["other_key"] is None

    wanted = sorted(table)
    texts, comments = in_order(plain, table), in_order(bracket, table)
    texts = corrected(firsts(texts, plain, is_text), plain, is_text)
    spare = [x for x in bracket if x[0] not in set(comments.values())]
    texts |= strays(texts, sorted(plain + spare), table, is_text)
    texts |= fill(texts, plain, wanted, is_text)
    taken = set(texts.values())
    bracket = [x for x in bracket if x[0] not in taken]
    comments = firsts({n: t for n, t in comments.items() if t not in taken}, bracket, lambda n, t: True)
    at_text, at_comment = sorted(taken), sorted(comments.values())
    comments |= strays(comments, bracket, table, lambda n, t: is_comment(n, t) or (
        n in texts and same_chapter(texts[n], t, at_text, at_comment)))
    found = fill(comments, bracket, [n for n in wanted if n in texts], is_comment)
    records, matns = cut(texts, comments | found, breaks)
    stops = sorted([r["start"] for r in records] + [m["start"] for m in matns]) + [len(folded)]
    for r in records + matns:
        r["end"] = stops[bisect.bisect_right(stops, r["start"])]
        r["keys"] = keys[r["number"]]
        r["numbered"] = r["number"] not in found
    for r in records:
        if r["matn"] is not None:
            r["matn_end"] = stops[bisect.bisect_right(stops, r["matn"])]
    return records, matns
