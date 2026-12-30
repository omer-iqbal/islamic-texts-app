"""The quote marks of Yusuf Ali's verses as the print of 1938 has them: curly (the user, 2026-12-30).

The typed copy of the verses has straight ones (" and '). Each becomes the opening or the closing mark of the same
kind, one for one: no mark is added, dropped, moved or made a double of two single ones, so straight() gives the typed
text back. Which it is follows from what stands on its two sides; marks that stand together ("'Be...'") go together. In a
few verses the typist put the space on the wrong side of a mark: MISPLACED says what those are, as read.

Used by 16_yusuf_ali_1934.py (the import) and apply_edits.py (an edit begun before the change). The notes had curly marks
already; the edition of 1934 keeps its straight ones. code/docs/translation-editions.md.
"""

from __future__ import annotations

import re

EDITION = "en.yusuf-ali-commentary-1938"
CURLY = {'"': ("\u201c", "\u201d"), "'": ("\u2018", "\u2019")}
STRAIGHT = str.maketrans({c: s for s, pair in CURLY.items() for c in pair})
HIDDEN = re.compile(r"<[^>]*>|\[\^[^\]]*\]")      # tags and note markers: not seen as neighbours, never changed
BEFORE_OPENING = "([-\u2013\u2014"
AFTER_CLOSING = ".,;:!?)]-\u2013\u2014\u2026"
# (ayah, which double mark of the verse, straight or curly): a closing mark with its space before it ('Adam: "and they')
MISPLACED = {("2:34", 2), ("3:40", 4), ("3:41", 4), ("9:92", 2)}


def straight(text: str) -> str:
    """[text] with typewriter marks for the curly ones."""
    return text.translate(STRAIGHT)


def curl(at: str, text: str) -> tuple[str, list[int]]:
    """The verse [at] ("2:34") with curly marks, and where a mark is left straight because its sides do not tell."""
    hidden = {i for m in HIDDEN.finditer(text) for i in range(*m.span())}
    seen = [i for i in range(len(text)) if i not in hidden]
    out, unclear, doubles, n = list(text), [], 0, 0
    while n < len(seen):
        if text[seen[n]] not in CURLY:
            doubles += text[seen[n]] in CURLY['"']
            n += 1
            continue
        end = n
        while end < len(seen) and text[seen[end]] in CURLY:
            end += 1
        before = text[seen[n - 1]] if n else " "
        after = text[seen[end]] if end < len(seen) else " "
        opening = is_opening(text[seen[n]] if end - n == 1 else "", before, after)
        for i in seen[n:end]:
            doubles += text[i] == '"'
            this = False if text[i] == '"' and (at, doubles) in MISPLACED else opening
            if this is None:
                unclear.append(i)
            else:
                out[i] = CURLY[text[i]][0 if this else 1]
        n = end
    return "".join(out), unclear


def is_opening(mark: str, before: str, after: str) -> bool | None:
    """Whether a mark (or several together: "") between two characters opens; None: they do not tell."""
    if mark == "'" and before.isalpha() and after.isalpha():
        return False                                        # an apostrophe
    can_open = before.isspace() or before in BEFORE_OPENING
    can_close = after.isspace() or after in AFTER_CLOSING
    if can_open != can_close:
        return can_open
    if can_open:
        return False if after in ".,;:!?" else None         # 'on earth ";': a space too many
    return True if before in ":.,\u2026" and after.isalpha() else None      # 'Say:"I tell you': a space too few
