"""hadith_shamela - the hadith, chapters and books of a print whose base is Shamela 4's copy (hadith_copy.py),
read from data/text/hadith alone (the user, 2026-12-23; code/docs/hadith-sources.md).

The print is its volume files read as one text (vol-01.md, vol-02.md, ...). What this module reads:

    <page n="V:P"/>      a line: one of Shamela's records starts (hadith_copy)
    <note n="K"/>        a line: where al-Darimi's editor's note K stood (its text is in vol-VV-editor.md)
    <span data-type=..>  Shamela's title tags; id=toc-N names the row of toc.csv (its level)

The hadith numbers (the user's keys, omer-Iqbal 2026-12-24): a hadith starts where its printed number stands,
"N - ", at the start of a line (or inside one), and its key's place is the printed number:

    N -                  the number                                   N
    N m -, N mukarrar -  repeated (mim stands for mukarrar)           Nm
    N - mukarrar         the same, al-Darimi 402                      Nm
    N m k -              the k-th repeat (Ahmad 5562)                 Nmk
    N/ k -               al-Risala's numbered parts                   N/k
    N/ <letter> -        a lettered part (Ahmad 11073: alif, ba)      N/a, N/b (abjad order)
    . . / k -            part k, the number left out as dots (the     N/k (N: the number before)
                         editors' appendix to Musnad al-Ansar, Ahmad 24009/2 to 24009/92)
    N wa M -, N - M -    one text under two numbers (M = N + 1)       N; M is kept with it, and finds it
    N printed again      a number printed twice with no mark          N-2

Before the number may stand the print's marks (a star, bullet or degree sign, bare or in brackets), a
footnote mark "(k)" or a stray quote: all are kept in the text. A number is a hadith's when it continues the
sequence: the next number, anywhere; at the start of a line also a number up to MAX_SKIP further on (a gap),
or the same number again. A number at the start of a line where the next two numbers show that the sequence
needs another is a misprint: the key is the number the sequence needs, the text keeps what the copy typed,
and the app shows both (the user's rule, 2026-12-23). A part typed again ("N/ k" twice) is the next part, k+1
(Ahmad 15414/2). Numbers in a title tag (al-Darimi's kitab) are the books'.

The odd ones (gaps, misprints, repeats, odd forms) were each looked up on the print's scan (2026-12-24).
PRINT_CHECK pins what the scan shows, and check_print lists anything that differs from it: the import stops
on any difference.
"""

from __future__ import annotations

import bisect
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import hadith_text as ht

DIGITS = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")
MIM = "\u0645"
ABJAD = "\u0623\u0628\u062c\u062f\u0647\u0648\u0632"   # a part lettered alif, ba, jim, dal, ...
LETTER_KEY = dict(zip(ABJAD, "abcdefg"))   # the key of a lettered part: a, b, ... (omer-Iqbal, 2026-12-24)
MAX_SKIP = 30
PAGE = re.compile(r'<page n="(\d+)(?::(\d+))?"/>')
NOTE = re.compile(r'<note n="(\d+)"/>')
MUKARRAR = "\u0645\u0643\u0631\u0631"      # "repeated", which mim stands for
# before the number: a star, bullet or degree sign (the print's marks), in brackets or not, a footnote mark,
# a stray quote; the number, in brackets or not; a second number joined to it ("N - M -", "N wa M -"); a part
# ("N/ k", "N/ <letter>") or mim ("N m", "N m k", "N mukarrar"); the dash; "mukarrar" after the dash
_NUM = (r"(?P<mark>(?:(?:[*\u2022\u00b0\"]|\(\s*[*\u2022\u00b0]\s*\)|\(\d+\))\s*)*)"
        r"(?P<open>\()?(?P<n>\d+)(?P<close>\))?"
        r"(?:\s*(?:-|\u0648)\s*(?P<n2>\d+)(?=\s*-))?"
        r"(?:\s*/\s*(?P<sub>\d+|[\u0621-\u064a](?=\s*-))|\s*(?P<mim>" + MUKARRAR + "|" + MIM + r")(?:\s*(?P<msub>\d+))?)?"
        r"\s*-(?=\s|$|\[)(?P<muk>\s*" + MUKARRAR + r"(?=\s))?")
AT_START = re.compile(r"^(?P<span><span[^>]*>)?\s*" + _NUM)
INSIDE = re.compile(r"(?<=[\s.\u060c\u061b:\"'\u00bb\)\]])" + _NUM)
# what the copy types where a number is needed: no dash, or a footnote mark before the dash
NO_DASH = re.compile(r"^\s*(?:[*\u2022\u00b0]\s*)*(\d+)\s+(?=[\u0621-\u064a])")
# a part whose number the print leaves out as dots, ". . / 28 -" (the mark of Abd Allah's additions may stand
# before the dots): part k of the number before (Ahmad's appendix to Musnad al-Ansar, 24009/2 to 24009/92)
DITTO = re.compile(r"^\s*(?:[*\u2022\u00b0]\s*)*(?:\.\s*){2,}/\s*(\d+)\s*-(?=\s)")
MARK_DASH = re.compile(r"^\s*(?:[*\u2022\u00b0]\s*)*(\d+)\s*\(\d+\)\s*-(?=\s)")


@dataclass
class Number:
    line: int                 # the line of the text (counted from 0)
    col: int                  # where in the line the number starts (0: at the start)
    typed: str                # as the copy types it, ASCII digits (for the notes)
    n: int
    sub: str | None = None    # al-Risala's part k of N/k (a digit or a letter)
    mim: bool = False
    msub: str | None = None   # k of "N m k"
    n2: int | None = None     # a second number printed with this one
    how: str = ""             # next / skip / again / slip / no dash / mark before the dash
    place: str = ""           # the place in the key

    def base(self) -> str:
        if self.sub:
            return f"{self.n}/{self.sub if self.sub.isdigit() else LETTER_KEY[self.sub]}"
        if self.mim:
            return f"{self.n}m{self.msub or ''}"
        return str(self.n)


@dataclass
class Text:
    lines: list[str]
    files: list[tuple[str, int]] = field(default_factory=list)   # (file name, its first line)


def read(folder: Path) -> Text:
    """The print's volume files as one text, in order: the copy itself, our tags (hadith_shamela_tags.py) aside."""
    import hadith_copy as hc
    out = Text([])
    for p in sorted(folder.glob("vol-[0-9][0-9].md")):
        out.files.append((p.name, len(out.lines)))
        content = hc.strip_copy(ht.read(p))
        if not content.endswith("\n"):
            raise ValueError(f"{p.name} does not end with a line break")
        out.lines += content[:-1].split("\n")
    return out


def candidates(text: Text, start_page: str) -> list[dict]:
    """Every place a number might start a hadith, in reading order, from start_page on."""
    out = []
    begun = False
    for i, line in enumerate(text.lines):
        if PAGE.fullmatch(line):
            begun = begun or line == f'<page n="{start_page}"/>'
            continue
        if not begun or NOTE.fullmatch(line):
            continue
        s = line.translate(DIGITS)
        m = AT_START.match(s)
        d = DITTO.match(s) if not m else None
        if m:
            out.append(_cand(i, 0, m, True, bool(m.group("span")), ""))
        elif d:
            out.append({"line": i, "col": 0, "n": None, "sub": d.group(1), "mim": False, "msub": None, "n2": None,
                        "typed": d.group(0).strip(), "start": True, "span": False, "odd": "ditto"})
        else:
            for kind, rx in (("no dash", NO_DASH), ("mark before the dash", MARK_DASH)):
                x = rx.match(s)
                if x:
                    out.append({"line": i, "col": 0, "n": int(x.group(1)), "sub": None, "mim": False, "msub": None, "n2": None,
                                "typed": x.group(0).strip(), "start": True, "span": False, "odd": kind})
                    break
        for x in INSIDE.finditer(s, m.end() if m else d.end() if d else 1):
            out.append(_cand(i, x.start(), x, False, False, ""))
    return out


def _cand(line: int, col: int, m: re.Match, start: bool, span: bool, odd: str) -> dict:
    return {"line": line, "col": col, "n": int(m.group("n")), "sub": m.group("sub"),
            "mim": bool(m.group("mim") or m.group("muk")), "msub": m.group("msub"),
            "n2": int(m.group("n2")) if m.group("n2") else None,
            "typed": m.group(0)[len(m.group("span") or "") if span else 0:].strip(), "start": start, "span": span,
            "odd": odd}


def _part(sub: str) -> int:
    """the part's place: k of N/k, or a letter's place in the abjad order"""
    return int(sub) if sub.isdigit() else ABJAD.index(sub) + 1


def numbers(text: Text, start_page: str, stats: Counter) -> tuple[list[Number], list[dict]]:
    """The hadith numbers (in order) and the books' numbers in title tags."""
    cands = candidates(text, start_page)
    plain_starts = [k for k, c in enumerate(cands) if c["start"] and not c["span"] and not c["sub"] and not c["mim"]
                    and c["n"] is not None]
    got: list[Number] = []
    books: list[dict] = []
    last = 0

    def ahead(k: int) -> list[int]:
        """the next two plain numbers above the last at the start of a line, after candidate k (a volume's
        front matter and the numbered lists in notes are below it)"""
        j = bisect.bisect_right(plain_starts, k)
        out = []
        for x in plain_starts[j:j + 200]:
            if cands[x]["n"] > last:
                out.append(cands[x]["n"])
                if len(out) == 2:
                    break
        return out

    used: set[str] = set()
    for k, c in enumerate(cands):
        n, sub, mim, n2 = c["n"], c["sub"], c["mim"], c["n2"]
        if c["span"]:
            books.append({"line": c["line"], "n": n})
            stats["numbers in title tags (books)"] += 1
            continue
        how = ""
        prev = got[-1] if got else None
        if c["odd"] == "ditto":
            # the next part of the number before, its number left out
            if prev and prev.sub and prev.sub.isdigit() and prev.n == last and int(sub) == int(prev.sub) + 1:
                how, n = "part", last
            else:
                stats["numbers: not a hadith's (start of a line)"] += 1
                continue
        elif n2 is not None and n2 != n + 1:
            pass                                    # "N - M -" with M not the next: not a hadith's number
        elif sub:
            if (c["start"] and sub.isdigit() and prev and prev.sub and prev.sub.isdigit() and n == prev.n
                    and int(sub) == int(prev.sub)):
                # the part before typed again: the key is the next part (Ahmad 15414/2, seen on the scan)
                how, sub = "part misprint", str(int(prev.sub) + 1)
            # part 1 of the number before or the next one, or the next part of the number before
            elif (n in (last, last + 1) and _part(sub) == 1) or (prev and prev.sub and n == prev.n
                                                                and _part(sub) == _part(prev.sub) + 1):
                how = "part"
        elif mim:
            if n in (last, last + 1):
                how = "mim"
            elif c["start"] and last - 100 < n < last and f"{n}m{c['msub'] or ''}" not in used:
                how = "mim out of place"            # listed: the print's place to be checked
        elif c["odd"]:
            # the number the sequence needs, and the next number at a line start goes on from it (one
            # hadith may start inside a line between)
            if n == last + 1 and ahead(k)[:1] in ([n + 1], [n + 2]):
                how = c["odd"]
        elif n == last + 1:
            how = "next"
        elif c["start"] and ahead(k) == [last + 2, last + 3]:
            how, n = "misprint", last + 1          # the sequence needs last + 1 here
        elif c["start"] and last < n <= last + MAX_SKIP:
            how = "skip"
        elif c["start"] and n == last:
            how = "again"
        if not how:
            stats["numbers: not a hadith's (" + ("start of a line" if c["start"] else "inside a line") + ")"] += 1
            continue
        x = Number(c["line"], c["col"], c["typed"], n, sub, mim, c["msub"], n2, how)
        got.append(x)
        used.add(x.base())
        stats[f"numbers: {how} ({'start of a line' if c['start'] else 'inside a line'})"] += 1
        if n2:
            stats["numbers: two numbers printed together"] += 1
        if how != "mim out of place":
            last = n2 or n
    # places: the key's place; a place given twice gets -2, -3
    seen: Counter = Counter()
    for x in got:
        seen[x.base()] += 1
        x.place = x.base() if seen[x.base()] == 1 else f"{x.base()}-{seen[x.base()]}"
    plain = {x.n for x in got} | {x.n2 for x in got if x.n2}
    stats["numbers: printed numbers with no hadith (1 .. the last)"] = sum(1 for n in range(1, max(plain) + 1)
                                                                           if n not in plain)
    return got, books


# ---- the pinned scan check ----------------------------------------------------------------------------------
TURN = re.compile("\u2997([\u0660-\u0669\\d]+)\u2998")   # al-Darimi's copy: the print's page turns inside a record
ROUTINE = ("next", "part", "mim")

# Every odd number, as the print's scan shows it (seen 2026-12-24, code/docs/hadith-sources.md): the key's place,
# how the copy gives it, the page, what the copy types, and who differs from the sequence:
#   copy   the copy mistypes the number; the print has the key's number
#   print  the print's own gap, repeat or order
#   form   the copy types the number in an odd form (no dash, a footnote mark before the dash), not checked
PRINT_CHECK: dict[str, dict[str, tuple[str, str, str, str]]] = {
    "musnad-ahmad": {
        "1981": ("no dash", "3:443", "1981", "form"),
        "3666m": ("mim out of place", "6:234", "3666", "print"),    # printed after 3702
        "5831": ("no dash", "10:89", "5831", "form"),
        "6885": ("mark before the dash", "11:477", "6885", "form"),
        "9127": ("skip", "15:64", "9127", "print"),                 # 9126 is not printed; the editors' note says so
        "13549": ("misprint", "21:178", "13349", "copy"),
        "15414/2": ("part misprint", "24:139", "15414/1", "copy"),
        "16662": ("misprint", "27:222", "16663", "copy"),
        "19048-2": ("again", "31:394", "19048", "print"),
        "21263": ("mark before the dash", "35:185", "21263", "form"),
        "22670": ("misprint", "37:342", "22669", "copy"),
        "22793": ("misprint", "37:454", "22293", "copy"),
        "24009": ("misprint", "39:433", "24003", "copy"),
        "25754": ("misprint", "42:491", "25194", "copy"),
    },
    "sunan-darimi": {
        "590": ("skip", "1:467", "590", "print"),
        "668": ("skip", "1:495", "668", "print"),
        "689": ("skip", "1:524", "689", "print"),
        "699": ("misprint", "1:532", "672", "copy"),
        "955": ("skip", "1:655", "955", "print"),                   # an unnumbered paragraph stands for 954
        "960": ("skip", "1:656", "960", "print"),
        "967-2": ("again", "1:659", "967", "print"),
        "1212-2": ("again", "1:750", "1212", "print"),
        "1697": ("skip", "2:1031", "1697", "print"),
        "1708": ("skip", "2:1036", "1708", "print"),
        "1748-2": ("again", "2:1064", "1748", "print"),
        "1869": ("skip", "2:1152", "1869", "print"),
        "2089": ("skip", "2:1300", "2089", "print"),
        "2150": ("skip", "2:1336", "2150", "print"),
        "2368-2": ("again", "3:1497", "2368", "print"),
        "2445-2": ("again", "3:1553", "2445", "print"),
    },
}


def page_at(text: Text, line: int, col: int = 0) -> str:
    """The printed page "V:P" where the text's line (at col) stands: its record's page, or the last page turn
    in the record before it."""
    page = ""
    for i in range(line, -1, -1):
        s = text.lines[i]
        turns = [t for t in TURN.finditer(s) if i < line or t.start() < col]
        if turns:
            vol = page.split(":")[0] if page else None
            p = turns[-1].group(1).translate(DIGITS)
            # the volume: the record's own, found further up
            for j in range(i, -1, -1):
                m = PAGE.fullmatch(text.lines[j])
                if m and m.group(2):
                    vol = m.group(1)
                    break
            return f"{vol}:{p}"
        m = PAGE.fullmatch(s)
        if m and i < line:
            return f"{m.group(1)}:{m.group(2)}" if m.group(2) else m.group(1)
    return page


def odd_ones(text: Text, got: list[Number]) -> dict[str, tuple[str, str, str]]:
    """The numbers off the plain sequence: place -> (how, page, what the copy types)."""
    out = {}
    for x in got:
        if x.how in ROUTINE and "-" not in x.place:
            continue
        typed = re.search(r"\d+(?:\s*/\s*\d+)?", x.typed.translate(DIGITS)).group(0).replace(" ", "")
        out[x.place] = (x.how, page_at(text, x.line, x.col), typed)
    return out


def check_print(collection: str, text: Text, got: list[Number]) -> list[str]:
    """What differs from the pinned scan check (empty when all agrees)."""
    pinned = PRINT_CHECK.get(collection, {})
    found = odd_ones(text, got)
    out = []
    for place, (how, page, typed) in found.items():
        if place not in pinned:
            out.append(f"{place}: {how} on {page}, typed {typed}: not in the scan check")
            continue
        p_how, p_page, p_typed, _ = pinned[place]
        if (how, page, typed) != (p_how, p_page, p_typed):
            out.append(f"{place}: {how} on {page}, typed {typed}; the scan check has {p_how} on {p_page}, "
                       f"typed {p_typed}")
    for place in pinned:
        if place not in found:
            out.append(f"{place}: in the scan check, not found")
    return out
