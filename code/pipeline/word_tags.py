"""Word-by-word matching tags in a translation (code/docs/word-matching.md).

    <w n="1">Thee</w> <w n="2">do we worship</w>,[^21] <w n="3">And Thine</w> <w n="4">aid we seek</w>.

    <w n="2">...</w>       the English words for Arabic word 2 of the ayah (word.word_position)
    n="2-3", n="2,5"       several Arabic words, together or apart
    <w n="5"/>             Arabic word 5 is left untranslated
    <grammar>...</grammar> English words that English grammar needs, for no Arabic word
    <hadhf>...</hadhf>     an understood Arabic word, brought out in English
    <added>...</added>     English words that match no Arabic word, no reason given: read, no
                           longer offered by the app (the reader, 2026-12-23: always a reason)

Tags wrap printed words only and never nest. With the tags removed (plain()), the text is the
printed translation, its note markers included. Offsets are in UTF-16 code units of the plain
text, as the app's strings count them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

TAG = re.compile(r'<(/?)(w|added|grammar|hadhf)((?: n="[^"]*")?)(/?)>')
SPEC = re.compile(r"\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*")


@dataclass(frozen=True)
class Span:
    kind: str                        # match | untranslated | added | grammar | hadhf
    words: tuple[tuple[int, int], ...]   # (first, last) word positions; () for added, grammar, hadhf
    start: int                       # UTF-16 offsets into plain()
    end: int


def _u16(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def _words(spec: str) -> tuple[tuple[int, int], ...] | None:
    if not SPEC.fullmatch(spec):
        return None
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        lo, hi = int(a), int(b or a)
        if lo < 1 or hi < lo:
            return None
        out.append((lo, hi))
    return tuple(out)


def parse(text: str) -> tuple[str, list[Span], list[str]]:
    """The plain text, the tagged stretches in order, and what is wrong (empty: nothing)."""
    plain: list[str] = []
    spans: list[Span] = []
    errors: list[str] = []
    pos = 0          # in text
    u = 0            # UTF-16 length of plain so far
    open_: tuple[str, tuple, int] | None = None
    for m in TAG.finditer(text):
        chunk = text[pos:m.start()]
        if "<" in chunk:
            errors.append("a '<' that starts no known tag")
        plain.append(chunk)
        u += _u16(chunk)
        pos = m.end()
        closing, name, attr, selfclosing = m[1] == "/", m[2], m[3], m[4] == "/"
        if closing:
            if attr or selfclosing or open_ is None or open_[0] != name:
                errors.append(f"</{name}> closes no <{name}>")
                continue
            kind = "match" if name == "w" else name
            if u == open_[2]:
                errors.append(f"<{name}> wraps no words")
            spans.append(Span(kind, open_[1], open_[2], u))
            open_ = None
            continue
        if open_ is not None:
            errors.append(f"<{name}> inside <{open_[0]}>: tags do not nest")
            continue
        if name == "w":
            words = _words(attr[4:-1]) if attr else None
            if words is None:
                errors.append('<w> needs n="2", n="2-3" or n="2,5"')
                continue
        else:
            if attr or selfclosing:
                errors.append(f"<{name}> takes no n and wraps words")
                continue
            words = ()
        if selfclosing:
            spans.append(Span("untranslated", words, u, u))
        else:
            open_ = (name, words, u)
    tail = text[pos:]
    if "<" in tail:
        errors.append("a '<' that starts no known tag")
    plain.append(tail)
    if open_ is not None:
        errors.append(f"<{open_[0]}> is not closed")
    return "".join(plain), spans, errors


def plain(text: str) -> str:
    """The text with its tags removed: the printed translation."""
    return TAG.sub("", text) if "<" in text else text


def matched_words(spans: list[Span]) -> set[int]:
    """The Arabic word positions that have a <w> tag (empty ones included)."""
    return {n for s in spans if s.kind in ("match", "untranslated") for lo, hi in s.words for n in range(lo, hi + 1)}
