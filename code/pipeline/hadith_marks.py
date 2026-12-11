"""Punctuation the hadith sources write two ways (h01).

Arabic quotation marks: the prints (OpenITI) enclose quoted speech in guillemets in most
hadith and in straight double quotes in others, in the same contexts (after "salla llahu
'alayhi wa-sallam qala" for both: 2026-12-12, 46,317 guillemet and 7,104 straight openings),
never one inside the other. quotes() turns each straight quote into an opening or closing
guillemet by its neighbours (before a letter: opening; after a non-space and before a
space, punctuation or the end: closing; spaces on both sides: opening if none is open). An
even number of quotes that this leaves unbalanced alternate instead.

English full stop: fawazahmed0's English (the sunnah.com translations) has its final full
stop removed (0 of the 39,000 texts end with one; a question mark or a full stop inside a
closing quote remains). full_stop() adds it when the text ends without one of . ? ! : ;
(a closing quote or bracket may follow it).
"""

from __future__ import annotations

import re

OPEN, CLOSE = "\u00AB", "\u00BB"
_OPENERS = " \t\n([{" + OPEN + "\u2014-"
_END = re.compile("[.?!:;\u2026][\"'\u201D\u2019)\\]]*$")


def _balanced(text: str) -> bool:
    depth = 0
    for c in text:
        depth += 1 if c == OPEN else -1 if c == CLOSE else 0
        if depth < 0:
            return False
    return depth == 0


def quotes(text: str) -> str:
    """Straight double quotes -> guillemets. A quote before a letter opens (unless it follows
    a letter and one is open); before a space, the end or punctuation it closes if it follows a
    non-space or one is open; with spaces on both sides it opens if none is open. If that
    leaves an even number of quotes unbalanced, they alternate (open, close, ...) instead."""
    out, depth = [], 0
    end = len(text.rstrip()) - 1
    for i, c in enumerate(text):
        if c != '"':
            out.append(c)
            depth += 1 if c == OPEN else -1 if (c == CLOSE and depth) else 0
            continue
        p = text[i - 1] if i > 0 else " "
        n = text[i + 1] if i + 1 < len(text) else " "
        if i == end and i > 0:   # the text's last mark closes a quote
            kind = CLOSE
        elif n.isalnum():
            kind = CLOSE if (p.isalnum() and depth) else OPEN
        elif not p.isspace() and p not in _OPENERS:
            kind = CLOSE
        else:
            kind = CLOSE if depth else OPEN
        depth = depth + 1 if kind == OPEN else max(0, depth - 1)
        out.append(kind)
    res = "".join(out)
    if text.count('"') % 2 == 0 and not _balanced(res) and _balanced(text.replace('"', "")):
        it = iter([OPEN, CLOSE] * (text.count('"') // 2))
        res = "".join(next(it) if c == '"' else c for c in text)
    if '"' in text:   # no space inside the marks: '" word "' was a quote standing apart
        res = re.sub(OPEN + "[ \t]+", OPEN, re.sub("[ \t]+" + CLOSE, CLOSE, res))
    return res


def full_stop(text: str) -> str:
    s = text.rstrip()
    if not s or _END.search(s):
        return s
    return s + "."
