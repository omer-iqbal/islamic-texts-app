"""The pages of a print that a passage stands on: '890', or '890-891' when it goes on to a later page (the user,
2026-12-31: citations need both). With a volume: '3:5', '3:5-7'.

One form everywhere: in the pages' files of data/text/, in the corrections that the app sends, and on the screen
(code/app/lib/src/notes/page_span.dart has the same rules).
"""

from __future__ import annotations

import re
from typing import NamedTuple

SPAN = re.compile(r"(?:([^:\s]+):)?([1-9]\d*)(?:-([1-9]\d*))?")


class Span(NamedTuple):
    first: int
    last: int
    volume: str = ""

    def __str__(self) -> str:
        return (f"{self.volume}:" if self.volume else "") + (
            f"{self.first}" if self.first == self.last else f"{self.first}-{self.last}")


def parse(text: str | None) -> Span | None:
    """The pages that [text] says; None: it says none."""
    m = SPAN.fullmatch(text or "")
    if not m or m[3] and int(m[3]) < int(m[2]):
        return None
    return Span(int(m[2]), int(m[3] or m[2]), m[1] or "")


def corrected(now: str, base: str, new: str) -> str | None:
    """What the pages [now] become when the app corrects [base] to [new]; None: the correction started from others.

    The app knew only the first page until 2026-12-31. Such a correction says nothing of the last page, so that stays."""
    if now in (base, new):
        return new
    a, b, c = parse(now), parse(base), parse(new)
    if a and c and a.first != a.last and c.first == c.last:
        if (c.volume, c.first) == (a.volume, a.first):
            return now
        if b and b == Span(a.first, a.first, a.volume):
            return str(Span(c.first, max(a.last, c.first) if c.volume == a.volume else c.first, c.volume))
    return None
