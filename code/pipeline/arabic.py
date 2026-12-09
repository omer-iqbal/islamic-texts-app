"""Arabic text helpers shared by the pipeline scripts.

Nothing here changes stored text. These functions build *comparison* and
*matching* forms that live in separate columns or exist only in memory
(plan section 5: "Normalised copies ... only for matching/search").
"""

from __future__ import annotations

import re
import unicodedata

TATWEEL = "\u0640"
RUB_EL_HIZB = "\u06DE"   # ۞ start of a hizb quarter
SAJDA_SIGN = "\u06E9"    # ۩ place of prostration

# Waqf (pause) marks U+06D6..U+06DB (ۖ ۗ ۘ ۙ ۚ ۛ), plus the quarter and sajda
# signs. U+06DC small high seen (ۜ) is NOT a pause mark: it is written on the
# word itself (sad read as seen, saktah) and is compared with the word.
PAUSE_MARKS = frozenset(chr(c) for c in range(0x06D6, 0x06DC)) | {RUB_EL_HIZB, SAJDA_SIGN}

ARABIC_INDIC_DIGITS = "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"


def codepoints(s: str) -> str:
    """'0644 0652' style listing: lets reports and logs describe a difference
    without printing the text itself."""
    return " ".join(f"{ord(c):04X}" for c in s) or "-"


def to_arabic_indic(n: int) -> str:
    return "".join(ARABIC_INDIC_DIGITS[int(d)] for d in str(n))


def is_pause_token(token: str) -> bool:
    """A whitespace-separated token made only of pause/quarter/sajda signs."""
    return bool(token) and all(c in PAUSE_MARKS for c in token)


def has_letters(token: str) -> bool:
    """True if the token holds a base letter (not only marks or signs)."""
    return any(unicodedata.category(c) == "Lo" for c in token)


def pause_marks_in(s: str) -> str:
    return "".join(c for c in s if c in PAUSE_MARKS)


def strip_pause_marks(s: str) -> str:
    return "".join(c for c in s if c not in PAUSE_MARKS)


def rasm(s: str) -> str:
    """Letters only: the consonantal skeleton used to tell a real spelling
    difference from a difference in marks.

    Decomposes (so أ إ آ ؤ ئ lose their hamza/madda), drops every combining
    mark, Quranic annotation sign (U+06D6..U+06ED, includes small high
    letters), tatweel and the standalone hamza ء, unifies ٱ with ا and
    ى with ي, and removes spaces.
    """
    s = unicodedata.normalize("NFD", s)
    out = []
    for c in s:
        o = ord(c)
        if unicodedata.category(c).startswith("M") or 0x06D6 <= o <= 0x06ED:
            continue
        if c in (TATWEEL, "\u0621", " "):
            continue
        out.append(c)
    return "".join(out).replace("\u0671", "\u0627").replace("\u0649", "\u064A")


# --------------------------------------------------------------------------
# Buckwalter transliteration (Quranic Arabic Corpus, extended scheme)
# --------------------------------------------------------------------------
# Letters are standard Buckwalter. The marks after them are QAC's extensions
# for Quranic signs; rasm() drops all marks, so the numbering check (02)
# relies only on the letters.

BUCKWALTER = {
    # letters
    "'": 0x0621, ">": 0x0623, "&": 0x0624, "<": 0x0625, "}": 0x0626, "A": 0x0627,
    "b": 0x0628, "p": 0x0629, "t": 0x062A, "v": 0x062B, "j": 0x062C, "H": 0x062D,
    "x": 0x062E, "d": 0x062F, "*": 0x0630, "r": 0x0631, "z": 0x0632, "s": 0x0633,
    "$": 0x0634, "S": 0x0635, "D": 0x0636, "T": 0x0637, "Z": 0x0638, "E": 0x0639,
    "g": 0x063A, "f": 0x0641, "q": 0x0642, "k": 0x0643, "l": 0x0644, "m": 0x0645,
    "n": 0x0646, "h": 0x0647, "w": 0x0648, "Y": 0x0649, "y": 0x064A, "{": 0x0671,
    # tatweel, vowels and Quranic marks
    "_": 0x0640, "F": 0x064B, "N": 0x064C, "K": 0x064D, "a": 0x064E, "u": 0x064F,
    "i": 0x0650, "~": 0x0651, "o": 0x0652, "^": 0x0653, "#": 0x0654, "`": 0x0670,
    ":": 0x06DC, "@": 0x06DF, '"': 0x06E0, "[": 0x06E2, ";": 0x06E3, ",": 0x06E5,
    ".": 0x06E6, "!": 0x06E8, "-": 0x06EA, "+": 0x06EB, "%": 0x06EC, "]": 0x06ED,
}


def from_buckwalter(s: str) -> tuple[str, set[str]]:
    """Arabic text for a Buckwalter string, plus any characters not in the
    table (left out of the result, so callers can report them)."""
    out, unknown = [], set()
    for c in s:
        if c == " ":  # one QAC word holds a space (37:130:3), as KFGQPC's does
            out.append(c)
            continue
        cp = BUCKWALTER.get(c)
        if cp is None:
            unknown.add(c)
        else:
            out.append(chr(cp))
    return "".join(out), unknown


def match_form(s: str) -> str:
    """Search / matching form (plan: 'no diacritics, unified alifs').
    Same as rasm(); a separate name so callers say what they mean and the
    two can diverge later without touching every script."""
    return rasm(s)


# --------------------------------------------------------------------------
# KFGQPC <-> Tanzil comparison
# --------------------------------------------------------------------------
# The two sources encode the same Madani text with different code points.
# Each rule below is an encoding convention, not a change of reading. They
# are applied only to in-memory comparison forms, never to stored text.
# Every rule is counted in the 01 report so its effect can be reviewed.

# R3: KFGQPC code points -> Tanzil code points (applied simultaneously).
KFGQPC_TO_TANZIL = str.maketrans({
    0x06E1: 0x0652,  # sukun: KFGQPC small high dotless head of khah -> Tanzil sukun
    0x0652: 0x06DF,  # silent-letter circle: KFGQPC sukun -> Tanzil small high rounded zero
    0x0657: 0x064B,  # open fathatan: KFGQPC inverted damma -> Tanzil fathatan
    0x065E: 0x064C,  # open dammatan: KFGQPC fatha with two dots -> Tanzil dammatan
    0x0656: 0x064D,  # open kasratan: KFGQPC subscript alef -> Tanzil kasratan
})

# R5: tanween before small meem (iqlab): Tanzil keeps the double vowel,
# KFGQPC writes the single vowel. Fold Tanzil to the single vowel.
_IQLAB = re.compile("([\u064B\u064C\u064D])(?=[\u06E2\u06ED])")
_TANWEEN_TO_SINGLE = {"\u064B": "\u064E", "\u064C": "\u064F", "\u064D": "\u0650"}

# R6 (both sides, see _shared_folds): hamza followed by long a.
_HAMZA_MADD_TANZIL = "\u0640\u0654\u064E\u0627"
_HAMZA_MADD_KFGQPC = "\u0623\u0653"

# R4 (both sides): alif maqsura vs ya.
_YA = str.maketrans({0x0649: 0x064A})

# R8 (KFGQPC only): the line the Madani mushaf draws over the words of a
# sajda verse. KFGQPC encodes it as U+06E4 on those words; Tanzil marks the
# place with the sajda sign instead. 01_text_import.py checks that U+06E4
# never appears outside a sajda ayah.
SAJDA_OVERLINE = chr(0x06E4)

# R9 (both sides): hamza below on a ya or waw seat (KFGQPC writes it under
# the seat in some words) vs hamza above (Tanzil: ئ ؤ). Same reading.
_HAMZA_BELOW_ON_SEAT = re.compile(f"(?<=[{chr(0x064A)}{chr(0x0648)}]){chr(0x0655)}")


def _shared_folds(word: str, hit) -> str:
    """Rules applied identically to both sources."""
    # R6: hamza + long a. Tanzil always, and KFGQPC sometimes, writes
    # tatweel + hamza above + fatha + alif; KFGQPC elsewhere writes
    # alif with hamza above + madda. Fold both to the latter.
    n = word.count(_HAMZA_MADD_TANZIL)
    word = word.replace(_HAMZA_MADD_TANZIL, _HAMZA_MADD_KFGQPC)
    hit("R6 hamza-madd spelling", n)

    # R1: tatweel is only a seat for marks; both sources use it, in different places.
    n = word.count(TATWEEL)
    word = word.replace(TATWEEL, "")
    hit("R1 tatweel", n)

    # R4: alif maqsura vs ya.
    n = word.count("\u0649")
    word = word.translate(_YA)
    hit("R4 alif maqsura", n)

    # R7: hamza on the line: KFGQPC writes the letter ء (U+0621), Tanzil
    # often the combining hamza above (U+0654). Fold both to U+0654.
    n = word.count("\u0621")
    word = word.replace("\u0621", "\u0654")
    hit("R7 hamza on the line", n)

    word, n = _HAMZA_BELOW_ON_SEAT.subn(chr(0x0654), word)
    hit("R9 hamza below on ya/waw seat", n)

    # Canonical order of stacked marks, then compose (e.g. ي + hamza -> ئ)
    # the same way on both sides.
    return unicodedata.normalize("NFC", word)


def _counter(counts: dict[str, int] | None):
    def hit(rule: str, n: int) -> None:
        if counts is not None and n:
            counts[rule] = counts.get(rule, 0) + n
    return hit


def tanzil_comparison_form(word: str, counts: dict[str, int] | None = None) -> str:
    """Comparison form of one Tanzil word (pause tokens already removed)."""
    hit = _counter(counts)

    word, n = _IQLAB.subn(lambda m: _TANWEEN_TO_SINGLE[m.group(1)], word)
    hit("R5 iqlab tanween", n)

    return _shared_folds(word, hit)


def kfgqpc_comparison_form(word: str, counts: dict[str, int] | None = None) -> str:
    """Comparison form of one KFGQPC word: pause marks, the quarter sign and
    its trailing space removed (compared separately), code points folded to
    Tanzil's."""
    hit = _counter(counts)

    # R2: pause marks and the quarter sign (with the space KFGQPC puts after
    # it) are compared separately.
    word = strip_pause_marks(word).strip()

    n = word.count(SAJDA_OVERLINE)
    word = word.replace(SAJDA_OVERLINE, "")
    hit("R8 sajda overline", n)

    n = sum(1 for c in word if ord(c) in KFGQPC_TO_TANZIL)
    word = word.translate(KFGQPC_TO_TANZIL)
    hit("R3 code point mapping", n)

    return _shared_folds(word, hit)
