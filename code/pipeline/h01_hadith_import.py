"""h01 - Hadith import: Sahih al-Bukhari and Sahih Muslim (plan 9.2, step 3).

Our text is the printed edition's text (decided 2026-12-11): the letters come
from the print (OpenITI/Shamela digitisation), the vowels from the two
vowelled digital witnesses, and every numbering scheme is kept.

    print   Bukhari: al-Sultaniyya / Dar Tawq al-Najat (Shamela 1681)
            Muslim:  Abd al-Baqi, Dar Ihya' al-Turath (Shamela 1727)
            letters, books, chapters, chapter introductions, volume/page,
            print numbers (Bukhari number; Muslim in-book and Abd al-Baqi)
    Sanadset  vowels (first choice), isnad / matn split, narrator names
    fawazahmed0  vowels where Sanadset has none, sunnah.com numbers, English

For every print word the script looks for the word with the same letters in
Sanadset, then in fawazahmed0, and copies that word's marks onto the print's
letters (print letters always win). Differences go to the review sheet.

Reads
    data/raw/hadith/openiti/<print files>, data/raw/hadith/sanadset/sanadset.csv,
    data/raw/hadith/fawazahmed0/{ara,eng}-{bukhari,muslim}.json
    data/overrides/hadith_review.csv    your decisions (kept across runs)

Writes (output/content/content.sqlite)
    hadith_collection, hadith_book, hadith_chapter, hadith, hadith_ref,
    hadith_word, hadith_narrator, hadith_translation, hadith_translation_text
    data/overrides/hadith_review.csv    the review sheet: rows regenerated,
                                        your columns (decision, your_text,
                                        comment, reviewed_on) kept by id
    output/reports/h01_hadith_import.md counts only

Review decisions (column `decision`), applied on the next run:
    (empty)       open; the script's choice (column `used`) stays
    ok            the script's choice is right
    sanadset / fawaz / print
                  use that source's form of the word
    custom        use `your_text` (word or note)
Numbering and structure rows take ok or custom (custom: your note); they do
not change the text yet.

Output rules: counts only on the console and in the report. The review sheet
holds Arabic words (that is its purpose); it is for you, not for the agent.

Usage (from the project root)
    python code/pipeline/h01_hadith_import.py
"""

from __future__ import annotations

import bisect
import csv
import datetime as dt
import difflib
import json
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

chk = common.load_script("hadith_sources_check.py")
vc = common.load_script("hadith_vowel_check.py")

SCRIPT = "h01_hadith_import.py"
VERSION = "1.7"

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REVIEW_CSV = PROJECT_ROOT / "data" / "overrides" / "hadith_review.csv"
REPORT = PROJECT_ROOT / "output" / "reports" / "h01_hadith_import.md"

COLLECTIONS = {
    "bukhari": {
        "print": "0256Bukhari.Sahih.Shamela0001681-ara1",
        "name_en": "Sahih al-Bukhari",
        "name_ar": "صحيح البخاري",
        "compiler": "Muhammad ibn Isma'il al-Bukhari", "death_ah": 256,
        "edition": "al-Sultaniyya (Bulaq 1311 AH), reprint Dar Tawq al-Najat 1422 AH, ed. Muhammad Zuhayr al-Nasir; "
                   "digitisation Shamela 1681 via OpenITI",
        "numbering": "Muhammad Fu'ad Abd al-Baqi (Fath al-Bari), as printed; = sunnah.com",
    },
    "muslim": {
        "print": "0261Muslim.Sahih.Shamela0001727-ara1.mARkdown",
        "name_en": "Sahih Muslim",
        "name_ar": "صحيح مسلم",
        "compiler": "Muslim ibn al-Hajjaj al-Naysaburi", "death_ah": 261,
        "edition": "ed. Muhammad Fu'ad Abd al-Baqi, Dar Ihya' al-Turath al-'Arabi; digitisation Shamela 1727 via OpenITI",
        "numbering": "in-book number per kitab and Abd al-Baqi number, as printed; sunnah.com numbers kept as refs",
    },
}
TRANSLATIONS = {
    "bukhari": ("en.muhsinkhan.bukhari", "Muhammad Muhsin Khan"),
    "muslim": ("en.siddiqui.muslim", "Abdul Hamid Siddiqui"),
}

KITAB = "كتاب"
BAB = "باب"
SAD = "ص"
PAGE = re.compile(r"PageV(\d+)P(\d+)")
MILESTONE = re.compile(r"\bms\d+\b")
TAGS = re.compile(r"</?[A-Za-z][^>]*>")
TAG = re.compile(r"</?(SANAD|MATN|NAR|IDF)>")
DECISIONS = {"", "ok", "sanadset", "fawaz", "print", "custom"}
REVIEW_COLUMNS = ["id", "category", "collection", "hadith", "word", "print", "sanadset", "fawaz", "used",
                  "decision", "your_text", "comment", "reviewed_on", "detail"]
USER_COLUMNS = ["decision", "your_text", "comment", "reviewed_on"]


# --------------------------------------------------------------------------
# Print parsing
# --------------------------------------------------------------------------

@dataclass
class Unit:
    seq: int
    num: str                      # number as printed (Bukhari number / Muslim in-book number)
    book_no: int
    chapter_no: int
    abd_al_baqi: int | None = None
    vol: int | None = None
    page: int | None = None
    lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(self.lines)


@dataclass
class Chapter:
    book_no: int
    chapter_no: int
    number: str | None
    title: str
    intro: list[str] = field(default_factory=list)
    vol: int | None = None
    page: int | None = None


@dataclass
class Book:
    book_no: int
    number: str | None
    title: str


def clean_line(s: str) -> str:
    s = PAGE.sub(" ", s)
    s = MILESTONE.sub(" ", s)
    s = re.sub(r"^#+\s*\|*\s*", "", s)
    s = s.replace("~~", " ")
    return re.sub(r"\s+", " ", s).strip()


def next_page(text: str, pos: int) -> tuple[int, int] | tuple[None, None]:
    for m in PAGE.finditer(text, pos):
        if int(m.group(1)) > 0:
            return int(m.group(1)), int(m.group(2))
    return None, None


def parse_print(coll: str, path: Path, stats: Counter) -> tuple[list[Book], list[Chapter], list[Unit]]:
    raw = path.read_text(encoding="utf-8")
    body = raw[raw.find("#META#Header#End#") + len("#META#Header#End#"):]
    body = re.sub(r"\n~~", " ", body)
    books: list[Book] = [Book(0, None, "")]
    chapters: list[Chapter] = []
    units: list[Unit] = []
    target: list[str] | None = None  # where paragraph text goes
    offset = 0
    for line in body.split("\n"):
        start = offset
        offset += len(line) + 1
        if not line.strip():
            continue
        vol, page = next_page(body, start)
        m = re.match(r"### (\|+|\$) ?(.*)", line)
        if coll == "bukhari" and m and m.group(1) == "|":
            rest = m.group(2).strip()
            h = re.match(r"(\d+) ?(?:ms\d+ )?- ?(.*)", rest)
            last = int(units[-1].num) if units else 0
            if h and units and int(h.group(1)) == last and len(units[-1].text.split()) <= 3:
                # a numbered title before the hadith of the same number (Bukhari 1): not a hadith
                units.pop()
                stats["bukhari numbered titles replaced by the hadith of that number"] += 1
                last = int(units[-1].num) if units else 0
            if h and not (last < int(h.group(1)) <= last + 60):
                stats["bukhari numbered headings out of order (kept as text)"] += 1
                if target is not None:
                    target.append(clean_line(rest))
                continue
            if h:
                units.append(Unit(len(units) + 1, h.group(1), books[-1].book_no,
                                  chapters[-1].chapter_no if chapters else 0, vol=vol, page=page))
                units[-1].lines.append(clean_line(h.group(2)))
                target = units[-1].lines
                stats["bukhari hadith headings"] += 1
            elif rest.startswith("["):
                first = rest[1:].split(":")[0].strip()
                stats["bukhari bracket: page of another edition" if first == SAD else "bukhari bracket: other (dropped)"] += 1
            elif rest.split() and rest.split()[0].startswith(BAB):
                chapters.append(Chapter(books[-1].book_no, len(chapters) + 1, None, clean_line(rest), vol=vol, page=page))
                target = chapters[-1].intro
                stats["chapters"] += 1
            elif not clean_line(rest):
                stats["bukhari empty headings (part breaks, skipped)"] += 1
            else:
                # a chapter title the source writes without "baab" (Bukhari 1's chapter);
                # the digitisation has no kitab headings, so none of these is a book
                chapters.append(Chapter(books[-1].book_no, len(chapters) + 1, None, clean_line(rest),
                                        vol=vol, page=page))
                target = chapters[-1].intro
                stats["bukhari chapter titles without baab"] += 1
            continue
        if coll == "muslim" and m:
            lvl, rest = m.group(1), m.group(2).strip()
            h = re.match(r"(\d+)?(?: ?ms\d+)? ?-? ?(.*)", rest)
            if lvl == "|":
                books.append(Book(len(books), h.group(1), clean_line(h.group(2))))
                chapters.append(Chapter(books[-1].book_no, len(chapters) + 1, None, "", vol=vol, page=page))
                target = chapters[-1].intro
                stats["books"] += 1
            elif lvl == "||":
                chapters.append(Chapter(books[-1].book_no, len(chapters) + 1, h.group(1), clean_line(h.group(2)),
                                        vol=vol, page=page))
                target = chapters[-1].intro
                stats["chapters"] += 1
            else:  # "$": a hadith
                units.append(Unit(len(units) + 1, h.group(1) or "", books[-1].book_no,
                                  chapters[-1].chapter_no if chapters else 0, vol=vol, page=page))
                first = clean_line(h.group(2))
                if first:
                    units[-1].lines.append(first)
                target = units[-1].lines
                stats["muslim hadith headings"] += 1
            continue
        if line.startswith("#META#") or line.startswith("######OpenITI"):
            continue
        text = clean_line(line)
        if not text:
            continue
        if coll == "muslim" and target is not None and units and target is units[-1].lines and \
                units[-1].abd_al_baqi is None and not units[-1].lines:
            a = re.match(r"\((\d+)\)\s*-?\s*(.*)", text)
            if a:
                units[-1].abd_al_baqi = int(a.group(1))
                text = a.group(2)
        if target is None:
            stats["text before the first heading (dropped)"] += 1
            continue
        if text:
            target.append(text)
    # A title the source splits: "baab" as the heading, the rest of the title in the next
    # paragraph up to a stray "</span>" (47 Bukhari chapters). A heading of "baab" alone
    # without it is one of Bukhari's untitled chapters and stays as it is.
    for c in chapters:
        if c.title.strip() == BAB and c.intro and "</span>" in c.intro[0]:
            head, tail = c.intro[0].split("</span>", 1)
            c.title = f"{BAB} {head.strip()}"
            c.intro[0] = tail.strip()
            c.intro = [x for x in c.intro if x]
            stats["chapter titles joined across a </span>"] += 1
    for c in chapters:
        c.title = TAGS.sub("", c.title).strip()
        c.intro = [t for t in (re.sub(r"\s+", " ", TAGS.sub("", x)).strip() for x in c.intro) if t]
    return books, chapters, units


# --------------------------------------------------------------------------
# Witnesses
# --------------------------------------------------------------------------

def load_sanadset_rows(raw: Path) -> dict[str, list[tuple[str, str]]]:
    pc = common.load_script("hadith_print_check.py")
    return pc.load_sanadset(raw)


def align_ordered(src: list[tuple[str, str]], target: list[tuple[str, str]]) -> list[tuple[str, int | None, float]]:
    """Like hadith_sources_check.align, but each source is searched first in a
    window after the previous match (sources and target share their order),
    so repeated hadith do not pull a match to another place."""
    index: dict[tuple, list[int]] = defaultdict(list)
    for j, (_, t) in enumerate(target):
        for g in chk.shingles(t):
            index[g].append(j)
    out, p = [], 0
    for k, t in src:
        sh = chk.shingles(t)
        near, far = Counter(), Counter()
        for g in sorted(sh):  # a fixed order: ties in most_common() go the same way every run
            lst = index.get(g)
            if not lst:
                continue
            for j in lst:
                if p - 30 <= j <= p + 300:
                    near[j] += 1
                elif len(lst) < 50:
                    far[j] += 1
        best, best_s = None, 0.0
        for j, _ in near.most_common(4):
            s = chk.compare(t, target[j][1])[0]
            if s > best_s:
                best, best_s = j, s
        if best_s < 0.6:
            for j, _ in far.most_common(3):
                s = chk.compare(t, target[j][1])[0]
                if s > best_s + 0.1:
                    best, best_s = j, s
        out.append((k, best, best_s))
        if best is not None and best_s >= 0.75:
            p = best
    return out


def tagged_tokens(text: str) -> list[tuple[str, str, int, int]]:
    """Sanadset hadith -> [(token, part, chain_no, narrator_no)]; part is
    isnad / matn / '' ; narrator_no 0 = not a name."""
    out = []
    part, chain, nar, in_nar = "", 0, 0, False
    for piece in re.split(r"(</?(?:SANAD|MATN|NAR|IDF)>)", text):
        if piece == "<SANAD>":
            part, chain = "isnad", chain + 1
        elif piece == "</SANAD>":
            part = ""
        elif piece == "<MATN>":
            part = "matn"
        elif piece == "</MATN>":
            part = ""
        elif piece == "<NAR>":
            nar, in_nar = nar + 1, True
        elif piece == "</NAR>":
            in_nar = False
        elif piece in ("<IDF>", "</IDF>"):
            continue
        else:
            for tok in piece.split():
                if any("ء" <= c <= "ي" for c in tok):
                    out.append((tok, part or ("isnad" if in_nar else ""), chain, nar if in_nar else 0))
    return out


# --------------------------------------------------------------------------
# Bukhari's book names (the print digitisation has no kitab headings)
# --------------------------------------------------------------------------

BUKHARI_TITLES = "0256Bukhari.Sahih.JK000110-ara1.completed"   # al-Jami' al-Kabir's Bukhari
_LETTER = re.compile("[\u0621-\u064A]")


def _match_letters(s: str) -> str:
    s = re.sub("[\u0622\u0623\u0625]", "\u0627", s).replace("\u0649", "\u064A").replace("\u0629", "\u0647")
    return "".join(_LETTER.findall(s))


def bukhari_book_names(path: Path, units: list, ranges: list[tuple[int, int, int]],
                       chapter_title: dict[int, str], stats: Counter) -> dict[int, str]:
    """sunnah.com book -> Arabic name. JK000110 heads its 99 divisions (kutub and abwab,
    Fath al-Bari's numbering) "### | ( 2 kitab al-iman )"; sunnah.com's 97 books merge some
    and split others. Each division's first hadith is found by its text in the print; a
    book takes the name of the division starting within 2 hadith of its first (pairing the
    divisions the search misses by order put abwab al-tatawwu' on the Makkah and Madinah
    mosques). A book with none takes the print's chapter title at its first hadith, without
    a trailing Quran citation ("wa-qawl Allah ta'ala:")."""
    lines = path.read_text(encoding="utf-8").split("\n")
    divs = [(int(m.group(1)), re.sub(r"PageV\d+P\d+|ms\d+|\(|\)", " ", m.group(2)), i)
            for i, l in enumerate(lines) if (m := re.match(r"^### \| \(\s*(\d+)\s+(.*)$", l))]
    big, offs = [], []
    n_letters = 0
    for u in units:
        t = _match_letters(u.text)
        offs.append(n_letters)
        big.append(t)
        n_letters += len(t)
    big_s = "".join(big)
    nums = [int(u.num) for u in units]
    starts: list[int | None] = []
    pos = 0
    for idx, (_, _, li) in enumerate(divs):
        end = divs[idx + 1][2] if idx + 1 < len(divs) else len(lines)
        body = re.sub(r"PageV\d+P\d+|ms\d+|@Q[BE]@", "",
                      "\n".join(l for l in lines[li + 1:end] if not l.startswith("### ")))
        j = body.find("\u062d\u062f\u062b\u0646\u0627")   # haddathana: the first hadith
        L = _match_letters(re.sub("[\u064B-\u0652\u0670]", "", body[j:])) if j >= 0 else ""
        found = None
        # a long snippet from inside the hadith: isnad openings repeat across hadith
        for a, ln in ((40, 120), (80, 120), (40, 80), (120, 80), (0, 60), (200, 60), (300, 60), (0, 30)):
            if len(L) >= a + ln and (p := big_s.find(L[a:a + ln], pos)) >= 0:
                found = p - a
                break
        if found is None:
            starts.append(None)
            continue
        pos = found
        starts.append(nums[max(0, bisect.bisect_right(offs, found) - 1)])
    first = {k: a for a, _, k in ranges}
    name: dict[int, str] = {}
    for (_, title, _), h in zip(divs, starts):
        k = next((k for a, _, k in ranges if h is not None and abs(h - a) <= 2), None)
        if k is not None and k not in name:
            name[k] = title
    stats["bukhari book names: from JK000110 headings"] = len(name)
    first_chapter = {}
    for u in units:
        first_chapter.setdefault(u.book_no, u.chapter_no)
    for _, _, k in ranges:
        if k not in name and chapter_title.get(first_chapter.get(k, -1)):
            title = chapter_title[first_chapter[k]]
            title = re.split("\\s\u0648\u0642\u0648\u0644 \u0627\u0644\u0644\u0647|\\s\u0648\u0642\u0648\u0644\u0647", title)[0]
            name[k] = title.rstrip(" :\u060c.")
            stats["bukhari book names: the print's chapter title (no division in JK000110)"] += 1
    return {k: re.sub(r"\s+", " ", v.replace("\u0640", "")).strip() for k, v in name.items()}


# --------------------------------------------------------------------------
# Words
# --------------------------------------------------------------------------

def split_token(tok: str) -> tuple[str, str, str]:
    """(leading punctuation, word core, trailing punctuation)."""
    i, j = 0, len(tok)
    def is_core(c: str) -> bool:
        return ("ء" <= c <= "ْ") or c in ("ٱ", "ٰ", "ـ")
    while i < j and not is_core(tok[i]):
        i += 1
    while j > i and not is_core(tok[j - 1]):
        j -= 1
    return tok[:i], tok[i:j], tok[j:]


def bases(word: str) -> list[str]:
    return [b for b, _ in vc.units(word)]


def vowelize(print_core: str, witness: str) -> str | None:
    """Print letters with the witness's marks, or None if the letters do not
    line up one to one."""
    pu, wu = vc.units(print_core), vc.units(witness)
    if not pu or len(pu) != len(wu):
        return None
    if chk.letters(print_core) != chk.letters(witness):
        return None
    out = []
    for (b, _), (_, m) in zip(pu, wu):
        out.append(b + "".join(sorted(m, key=lambda c: (c != vc.SHADDA, c))))
    return "".join(out)


def has_marks(w: str) -> bool:
    return any(m for _, m in vc.units(w))


def compare_marks(a: str, b: str, next_letters: str | None) -> str:
    """identical / style / convention / conflict (a, b vowelled, same letters)."""
    ua, ub = vc.units(a), vc.units(b)
    kind = "identical"
    for p in range(min(len(ua), len(ub))):
        ma, mb = ua[p][1], ub[p][1]
        if ma == mb:
            continue
        if not ma or not mb or ma < mb or mb < ma:
            kind = "style" if kind == "identical" else kind
            continue
        pos = vc.position(ua, p)
        if vc.convention(pos, ua, p, ma, mb, next_letters):
            kind = "convention" if kind in ("identical", "style") else kind
            continue
        return "conflict"
    return kind


@dataclass
class Word:
    pos: int
    pre: str
    core_print: str
    post: str
    text: str = ""
    source: str = ""        # sanadset / fawaz / none / review
    part: str | None = None
    chain: int = 0
    narrator: int = 0
    s_form: str = ""
    f_form: str = ""


def build_words(unit_text: str, s_tok: list[tuple[str, str, int, int]], f_tok: list[str],
                key: str, coll: str, review: list[dict], stats: Counter) -> list[Word]:
    toks = unit_text.split()
    words: list[Word] = []
    for t in toks:
        pre, core, post = split_token(t)
        if not core or not any("ء" <= c <= "ي" or c == "ٱ" for c in core):
            if words:
                words[-1].post += " " + t
            continue
        words.append(Word(len(words) + 1, pre, core, post))
    pl = [chk.letters(w.core_print) for w in words]
    s_cores = [split_token(t[0])[1] for t in s_tok]
    f_cores = [split_token(t)[1] for t in f_tok]
    sl = [chk.letters(c) for c in s_cores]
    fl = [chk.letters(c) for c in f_cores]

    def mapping(other: list[str]) -> tuple[dict[int, int], dict[int, int]]:
        same, repl = {}, {}
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, pl, other, autojunk=False).get_opcodes():
            if tag == "equal":
                for k in range(i2 - i1):
                    same[i1 + k] = j1 + k
            elif tag == "replace" and i2 - i1 == j2 - j1:
                for k in range(i2 - i1):
                    repl[i1 + k] = j1 + k
        return same, repl

    s_same, s_repl = mapping(sl) if s_tok else ({}, {})
    f_same, f_repl = mapping(fl) if f_tok else ({}, {})

    for i, w in enumerate(words):
        s_form = vowelize(w.core_print, s_cores[s_same[i]]) if i in s_same else None
        f_form = vowelize(w.core_print, f_cores[f_same[i]]) if i in f_same else None
        if s_form and not has_marks(s_form):
            s_form = None
        if f_form and not has_marks(f_form):
            f_form = None
        w.s_form = s_cores[s_same[i]] if i in s_same else (s_cores[s_repl[i]] if i in s_repl else "")
        w.f_form = f_cores[f_same[i]] if i in f_same else (f_cores[f_repl[i]] if i in f_repl else "")
        nxt = pl[i + 1] if i + 1 < len(pl) else None
        if s_form and f_form:
            kind = compare_marks(s_form, f_form, nxt)
            stats[f"words: both witnesses, {kind}"] += 1
            w.text, w.source = s_form, "sanadset"
            if kind == "conflict":
                review.append(review_row("vowels differ", coll, key, w, used=s_form, detail="Sanadset used"))
        elif s_form or f_form:
            w.text, w.source = (s_form, "sanadset") if s_form else (f_form, "fawaz")
            stats[f"words: only {w.source}"] += 1
        else:
            w.text, w.source = w.core_print, "none"
            if (i in s_same or i in f_same):
                stats["words: witness has same letters but different letter count / unvowelled"] += 1
            elif i in s_repl or i in f_repl:
                stats["words: letters differ from the witnesses"] += 1
                review.append(review_row("letters differ", coll, key, w, used=w.core_print,
                                         detail="print letters kept, no vowels"))
            else:
                stats["words: no witness word"] += 1
        # isnad / matn / narrator from Sanadset
        j = s_same.get(i, s_repl.get(i))
        if j is not None:
            _, part, chain, nar = s_tok[j]
            w.part, w.chain, w.narrator = part or None, chain, nar
    # fill part for unaligned words between two words of the same part
    for i, w in enumerate(words):
        if w.part is None and s_tok:
            left = next((x.part for x in reversed(words[:i]) if x.part), None)
            right = next((x.part for x in words[i + 1:] if x.part), None)
            if left and left == right:
                w.part = left
    # Sanadset's isnad starts at the first narrator; the transmission verb before it
    # (haddathana, wa-haddathani: up to 3 words) belongs to the isnad too
    first = next((i for i, w in enumerate(words) if w.part), None)
    if first is not None and 0 < first <= 3 and words[first].part == "isnad":
        for w in words[:first]:
            w.part = "isnad"
        stats["words: opening transmission words joined to the isnad (hadith)"] += 1
    return words


def review_row(category: str, coll: str, key: str, w: Word | None, used: str = "", detail: str = "",
               ident: str | None = None) -> dict:
    if w is not None:
        ident = ident or f"{category}|{key}|{w.pos}|{chk.letters(w.core_print)}"
        return {"id": ident, "category": category, "collection": coll, "hadith": key, "word": str(w.pos),
                "print": w.core_print, "sanadset": w.s_form, "fawaz": w.f_form, "used": used, "detail": detail}
    return {"id": ident or f"{category}|{key}", "category": category, "collection": coll, "hadith": key,
            "word": "", "print": "", "sanadset": "", "fawaz": "", "used": used, "detail": detail}


# --------------------------------------------------------------------------
# Review sheet
# --------------------------------------------------------------------------

def load_review(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def apply_decisions(words: list[Word], key: str, decisions: dict[str, dict], stats: Counter) -> None:
    for w in words:
        for cat in ("vowels differ", "letters differ"):
            d = decisions.get(f"{cat}|{key}|{w.pos}|{chk.letters(w.core_print)}")
            if not d:
                continue
            dec = (d.get("decision") or "").strip().lower()
            if dec == "sanadset" and w.s_form:
                w.text, w.source = vowelize(w.core_print, w.s_form) or w.s_form, "review"
            elif dec == "fawaz" and w.f_form:
                w.text, w.source = vowelize(w.core_print, w.f_form) or w.f_form, "review"
            elif dec == "print":
                w.text, w.source = w.core_print, "review"
            elif dec == "custom" and (d.get("your_text") or "").strip():
                w.text, w.source = d["your_text"].strip(), "review"
            else:
                continue
            stats["review decisions applied to words"] += 1


def write_review(path: Path, rows: list[dict], old: dict[str, dict], stats: Counter) -> None:
    seen = set()
    out = []
    for r in rows:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        prev = old.get(r["id"], {})
        for c in USER_COLUMNS:
            r[c] = prev.get(c, "")
        out.append(r)
    # keep rows you have decided that no longer come up (so nothing you wrote is lost)
    for i, prev in old.items():
        if i not in seen and any((prev.get(c) or "").strip() for c in USER_COLUMNS):
            prev = dict(prev)
            prev["detail"] = ((prev.get("detail") or "") + " [no longer found]").strip()
            out.append(prev)
            stats["review: decided rows no longer found"] += 1
    bad = [r["id"] for r in out if (r.get("decision") or "").strip().lower() not in DECISIONS]
    stats["review: unknown decisions"] = len(bad)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=REVIEW_COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(out)
    stats["review: rows"] = len(out)
    stats["review: rows with a decision"] = sum(1 for r in out if (r.get("decision") or "").strip())


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------

SCHEMA = """
DROP TABLE IF EXISTS hadith_collection; DROP TABLE IF EXISTS hadith_book; DROP TABLE IF EXISTS hadith_chapter;
DROP TABLE IF EXISTS hadith; DROP TABLE IF EXISTS hadith_ref; DROP TABLE IF EXISTS hadith_word;
DROP TABLE IF EXISTS hadith_narrator; DROP TABLE IF EXISTS hadith_translation;
DROP TABLE IF EXISTS hadith_translation_text;
CREATE TABLE hadith_collection (id TEXT PRIMARY KEY, name_en TEXT NOT NULL, name_ar TEXT NOT NULL,
    compiler TEXT NOT NULL, death_ah INTEGER, edition TEXT NOT NULL, numbering TEXT NOT NULL,
    print_source TEXT NOT NULL);
CREATE TABLE hadith_book (collection TEXT NOT NULL, book_no INTEGER NOT NULL,   -- order in the print
    number TEXT,                    -- as printed (Muslim); NULL if the print has none
    title_ar TEXT NOT NULL,         -- print letters, no vowels
    title_en TEXT,                  -- sunnah.com book name (fawazahmed0), where the books line up
    sunnah_book INTEGER,            -- sunnah.com book number
    PRIMARY KEY (collection, book_no));
CREATE TABLE hadith_chapter (collection TEXT NOT NULL, chapter_no INTEGER NOT NULL, book_no INTEGER NOT NULL,
    number TEXT, title_ar TEXT NOT NULL,
    intro_ar TEXT NOT NULL,         -- chapter text before its first hadith (verses, reports); print letters
    vol INTEGER, page INTEGER, PRIMARY KEY (collection, chapter_no));
CREATE TABLE hadith (key TEXT PRIMARY KEY,   -- bukhari:<printed number>, muslim:<order in the print>
    collection TEXT NOT NULL, seq INTEGER NOT NULL, book_no INTEGER NOT NULL, chapter_no INTEGER NOT NULL,
    vol INTEGER, page INTEGER,      -- where the hadith starts in the print
    text TEXT NOT NULL,             -- our text: print letters + witness vowels (+ your decisions)
    text_print TEXT NOT NULL,       -- the print's letters as digitised (markup removed)
    words INTEGER NOT NULL, words_vowelled INTEGER NOT NULL,
    has_isnad_split INTEGER NOT NULL);
CREATE TABLE hadith_ref (hadith_key TEXT NOT NULL, scheme TEXT NOT NULL, value TEXT NOT NULL,
    note TEXT);                     -- every numbering scheme; see the report for the list
CREATE TABLE hadith_word (hadith_key TEXT NOT NULL, position INTEGER NOT NULL,
    text TEXT NOT NULL,             -- vowelled word as displayed (no punctuation)
    text_print TEXT NOT NULL,       -- print letters
    pre TEXT NOT NULL, post TEXT NOT NULL,   -- punctuation around the word
    vowels_from TEXT NOT NULL CHECK (vowels_from IN ('sanadset', 'fawaz', 'none', 'review')),
    part TEXT CHECK (part IN ('isnad', 'matn')),   -- NULL: unknown
    chain INTEGER NOT NULL,         -- isnad number within the hadith (0: none)
    narrator INTEGER NOT NULL,      -- narrator mention number within the hadith (0: not a name)
    PRIMARY KEY (hadith_key, position)) WITHOUT ROWID;
CREATE TABLE hadith_narrator (hadith_key TEXT NOT NULL, mention INTEGER NOT NULL, chain INTEGER NOT NULL,
    first_word INTEGER NOT NULL, last_word INTEGER NOT NULL,
    name TEXT NOT NULL,             -- vowelled words of the mention
    name_match TEXT NOT NULL,       -- letters only, for linking to narrator pages later
    PRIMARY KEY (hadith_key, mention)) WITHOUT ROWID;
CREATE TABLE hadith_translation (id TEXT PRIMARY KEY, collection TEXT NOT NULL, language TEXT NOT NULL,
    translator TEXT NOT NULL, license TEXT NOT NULL, license_status TEXT NOT NULL, source_url TEXT NOT NULL,
    attribution TEXT NOT NULL);
CREATE TABLE hadith_translation_text (translation_id TEXT NOT NULL, hadith_key TEXT NOT NULL, seq INTEGER NOT NULL,
    sunnah_number TEXT NOT NULL, text TEXT NOT NULL, PRIMARY KEY (translation_id, hadith_key, seq)) WITHOUT ROWID;
"""


def run(raw: Path, db: Path) -> int:
    stats: dict[str, Counter] = {}
    review: list[dict] = []
    decisions = load_review(REVIEW_CSV)
    sanad = load_sanadset_rows(raw)
    sources: list[Path] = [raw / "hadith" / "sanadset" / "sanadset.csv"]
    rows_hadith, rows_ref, rows_word, rows_nar, rows_book, rows_chap, rows_tr = [], [], [], [], [], [], []
    rows_coll, rows_trmeta = [], []

    for coll, cfg in COLLECTIONS.items():
        st = stats.setdefault(coll, Counter())
        ppath = raw / "hadith" / "openiti" / cfg["print"]
        fz_ar_path = raw / "hadith" / "fawazahmed0" / f"ara-{coll}.json"
        fz_en_path = raw / "hadith" / "fawazahmed0" / f"eng-{coll}.json"
        sources += [ppath, fz_ar_path, fz_en_path]
        books, chapters, units = parse_print(coll, ppath, st)
        units = [u for u in units if chk.tokens(u.text)] or units
        st["hadith units"] = len(units)
        fz_ar = json.loads(fz_ar_path.read_text(encoding="utf-8"))
        fz_en = json.loads(fz_en_path.read_text(encoding="utf-8"))
        en_by_num = {chk.num_key(h["hadithnumber"]): h for h in fz_en["hadiths"]}
        fz_recs = [h for h in fz_ar["hadiths"] if h["text"].strip()]

        def ukey(u: Unit) -> str:
            return f"{coll}:{u.num}" if coll == "bukhari" else f"{coll}:{u.seq}"

        # ---- fawazahmed0 records -> print units
        fz_of: dict[int, list[dict]] = defaultdict(list)
        if coll == "bukhari":
            by_num = {int(u.num): i for i, u in enumerate(units)}
            for h in fz_recs:
                i = by_num.get(int(float(h["hadithnumber"])))
                if i is not None:
                    fz_of[i].append(h)
                else:
                    st["fawaz records whose number is not printed"] += 1
        else:
            res = align_ordered([(str(n), h["text"]) for n, h in enumerate(fz_recs)],
                                [(str(i), u.text) for i, u in enumerate(units)])
            for (n, i, s) in res:
                if i is not None and s >= 0.5:
                    fz_of[i].append(fz_recs[int(n)])
                else:
                    st["fawaz records not placed in the print"] += 1
        # ---- Bukhari's books: the digitisation has no kitab headings (its 50 other headings
        # are empty part breaks), so the books are sunnah.com's 97, whose numbers are the
        # print's: each hadith goes to the book whose range holds its number. The Arabic
        # names come from JK000110's headings (bukhari_book_names).
        if coll == "bukhari":
            ranges = sorted((int(v["hadithnumber_first"]), int(v["hadithnumber_last"]), int(k))
                            for k, v in fz_ar["metadata"]["section_details"].items() if int(k) > 0)
            cur = ranges[0][2]
            for u in units:
                n = int(u.num)
                cur = next((k for a, b, k in ranges if a <= n <= b), cur)
                u.book_no = cur
            first_book: dict[int, int] = {}
            for u in units:
                first_book.setdefault(u.chapter_no, u.book_no)
            prev = ranges[0][2]
            for c in chapters:
                c.book_no = prev = first_book.get(c.chapter_no, prev)
            names = bukhari_book_names(raw / "hadith" / "openiti" / BUKHARI_TITLES, units, ranges,
                                       {c.chapter_no: c.title for c in chapters}, st)
            # sunnah.com's book numbers = the print's kitab order
            books = [Book(0, None, "")] + [Book(k, str(k), names.get(k, "")) for _, _, k in ranges]
            st["books: sunnah.com division (no kitab headings in the print)"] = len(ranges)

        # ---- Sanadset rows -> print units
        s_rows = sanad[coll]
        res = align_ordered([(str(n), t) for n, (_, t) in enumerate(s_rows)],
                            [(str(i), u.text) for i, u in enumerate(units)])
        sd_of: dict[int, list[tuple[str, str]]] = defaultdict(list)
        for (n, i, s) in res:
            if i is not None and s >= 0.5:
                sd_of[i].append(s_rows[int(n)])
                st["sanadset rows placed"] += 1
            else:
                st["sanadset rows not placed"] += 1

        rows_coll.append((coll, cfg["name_en"], cfg["name_ar"], cfg["compiler"], cfg["death_ah"], cfg["edition"],
                          cfg["numbering"], f"data/raw/hadith/openiti/{cfg['print']}"))
        tid, translator = TRANSLATIONS[coll]
        rows_trmeta.append((tid, coll, "en", translator, "Copyright of the translator/publisher",
                            "private build only; written permission needed before public release",
                            "https://github.com/fawazahmed0/hadith-api", f"Translation: {translator}"))

        # sunnah.com books: section of each unit by its fawaz records
        sections = fz_ar["metadata"].get("sections", {})
        unit_section: dict[int, Counter] = defaultdict(Counter)

        for i, u in enumerate(units):
            key = ukey(u)
            s_tok = [t for (_, txt) in sd_of.get(i, []) for t in tagged_tokens(txt)]
            f_tok = [t for h in fz_of.get(i, []) for t in h["text"].split()]
            words = build_words(u.text, s_tok, f_tok, key, coll, review, st)
            apply_decisions(words, key, decisions, st)
            text = " ".join((w.pre + w.text + w.post).strip() for w in words)
            vowelled = sum(1 for w in words if has_marks(w.text))
            rows_hadith.append((key, coll, u.seq, u.book_no, u.chapter_no, u.vol, u.page, text, u.text,
                                len(words), vowelled, int(bool(s_tok))))
            st["hadith with isnad split"] += bool(s_tok)
            if words and vowelled / len(words) < 0.9:
                review.append(review_row("few vowels", coll, key, None,
                                         detail=f"{vowelled}/{len(words)} words vowelled"))
                st["hadith with < 90% words vowelled"] += 1
            for w in words:
                rows_word.append((key, w.pos, w.text, w.core_print, w.pre, w.post.strip(), w.source,
                                  w.part, w.chain, w.narrator))
            # narrator mentions
            mention = 0
            k = 0
            while k < len(words):
                if words[k].narrator:
                    j = k
                    while j + 1 < len(words) and words[j + 1].narrator == words[k].narrator:
                        j += 1
                    mention += 1
                    span = words[k:j + 1]
                    rows_nar.append((key, mention, words[k].chain, words[k].pos, words[j].pos,
                                     " ".join(x.text for x in span), "".join(chk.letters(x.core_print) for x in span)))
                    k = j + 1
                else:
                    k += 1
            st["narrator mentions"] += mention
            # refs
            refs = [("print_number", u.num, "as printed")] if u.num else []
            if u.abd_al_baqi is not None:
                refs.append(("abd_al_baqi", str(u.abd_al_baqi), "as printed"))
            if u.vol:
                refs.append(("print_vol_page", f"{u.vol}:{u.page}", "where the hadith starts"))
            for n, h in enumerate(fz_of.get(i, []), 1):
                refs.append(("sunnah_com", chk.num_key(h["hadithnumber"]), None))
                r = h.get("reference") or {}
                refs.append(("sunnah_com_inbook", f"{r.get('book')}:{r.get('hadith')}", None))
                if coll == "muslim" and h.get("arabicnumber") is not None:
                    refs.append(("abd_al_baqi_fawaz", str(h["arabicnumber"]), "sunnah.com sub-number"))
                unit_section[i][r.get("book")] += 1
                en = en_by_num.get(chk.num_key(h["hadithnumber"]))
                if en and en["text"].strip():
                    rows_tr.append((tid, key, n, chk.num_key(h["hadithnumber"]), en["text"]))
            for (num, _) in sd_of.get(i, []):
                refs.append(("sanadset", num, None))
            rows_ref += [(key, a, b, c) for a, b, c in refs]
            if not fz_of.get(i):
                review.append(review_row("no sunnah.com match", coll, key, None,
                                         detail="no fawazahmed0 record placed here (numbering / boundary)"))
                st["hadith without a fawaz record"] += 1
            if coll == "bukhari" and fz_of.get(i):
                sim = chk.compare(u.text, " ".join(h["text"] for h in fz_of[i]))[0]
                if sim < 0.5:
                    review.append(review_row("number: text differs", coll, key, None,
                                             detail=f"print text vs fawazahmed0 same number: similarity {sim:.2f}"))
                    st["numbered pairs with similarity < 0.5"] += 1

        # books: title from print, sunnah.com number and English name by majority of its hadith
        book_sec: dict[int, Counter] = defaultdict(Counter)
        for i, u in enumerate(units):
            book_sec[u.book_no].update(unit_section[i])
        for b in books:
            if b.book_no == 0 and not any(u.book_no == 0 for u in units):
                continue
            sec = book_sec[b.book_no].most_common(1)[0][0] if book_sec[b.book_no] else None
            rows_book.append((coll, b.book_no, b.number, b.title, sections.get(str(sec)) if sec is not None else None, sec))
        for c in chapters:
            rows_chap.append((coll, c.chapter_no, c.book_no, c.number, c.title, " ".join(c.intro), c.vol, c.page))
        st["books (print)"] = len(books) - 1
        st["chapters (print)"] = len(chapters)

        # numbering: printed numbers that are missing (Bukhari)
        if coll == "bukhari":
            have = {int(u.num) for u in units}
            for n in range(1, max(have) + 1):
                if n not in have:
                    review.append(review_row("number not printed", coll, f"{coll}:{n}", None,
                                             detail="number missing in the print digitisation; see hadith_print_check.md"))
                    st["printed numbers missing"] += 1

    # ---- write
    con = sqlite3.connect(db)
    try:
        with con:
            con.executescript(SCHEMA)
            con.executemany("INSERT INTO hadith_collection VALUES (?,?,?,?,?,?,?,?)", rows_coll)
            con.executemany("INSERT INTO hadith_book VALUES (?,?,?,?,?,?)", rows_book)
            con.executemany("INSERT INTO hadith_chapter VALUES (?,?,?,?,?,?,?,?)", rows_chap)
            con.executemany("INSERT INTO hadith VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows_hadith)
            con.executemany("INSERT INTO hadith_ref VALUES (?,?,?,?)", rows_ref)
            con.executemany("INSERT INTO hadith_word VALUES (?,?,?,?,?,?,?,?,?,?)", rows_word)
            con.executemany("INSERT INTO hadith_narrator VALUES (?,?,?,?,?,?,?)", rows_nar)
            con.executemany("INSERT INTO hadith_translation VALUES (?,?,?,?,?,?,?,?)", rows_trmeta)
            con.executemany("INSERT INTO hadith_translation_text VALUES (?,?,?,?,?)", rows_tr)
            con.execute("CREATE INDEX hadith_ref_value ON hadith_ref (scheme, value)")
            con.execute("CREATE INDEX hadith_ref_key ON hadith_ref (hadith_key)")
            con.execute("CREATE INDEX hadith_chapter_book ON hadith_chapter (collection, book_no)")
            con.execute("CREATE INDEX hadith_by_chapter ON hadith (collection, chapter_no, seq)")
            common.record_provenance(con, ["hadith_collection", "hadith_book", "hadith_chapter", "hadith", "hadith_ref",
                                           "hadith_word", "hadith_narrator", "hadith_translation",
                                           "hadith_translation_text"], sources, raw.parent.parent, SCRIPT, VERSION)
    finally:
        con.close()
    rv = Counter()
    write_review(REVIEW_CSV, review, decisions, rv)
    write_report(stats, rv, Counter(r["category"] for r in review), rows_ref)
    return 0


def write_report(stats: dict[str, Counter], rv: Counter, cats: Counter, rows_ref: list) -> None:
    lines = ["# h01 hadith import (counts only)", "",
             f"Built {dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} by {SCRIPT} {VERSION}.", ""]
    for coll, st in stats.items():
        lines.append(f"## {coll}")
        for k, v in sorted(st.items()):
            lines.append(f"- {k}: {v:,}")
        lines.append("")
    lines.append("## Numbering schemes kept (hadith_ref)")
    for k, v in sorted(Counter(r[1] for r in rows_ref).items()):
        lines.append(f"- {k}: {v:,}")
    lines += ["", "## Review sheet (`data/overrides/hadith_review.csv`)"]
    for k, v in sorted(cats.items()):
        lines.append(f"- {k}: {v:,}")
    for k, v in sorted(rv.items()):
        lines.append(f"- {k}: {v:,}")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main() -> int:
    return run(common.RAW_DIR, common.CONTENT_DB)


if __name__ == "__main__":
    sys.exit(main())
