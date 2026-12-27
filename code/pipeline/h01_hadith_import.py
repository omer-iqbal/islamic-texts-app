"""h01 - Hadith import: Bukhari, Muslim and the Sunan (plan 9.2, step 3).

Our text is the printed edition's text (decided 2026-12-11): the letters come
from the print (OpenITI/Shamela digitisation), the vowels from the two
vowelled digital witnesses, and every numbering scheme is kept.

    print   Bukhari: al-Sultaniyya / Dar Tawq al-Najat (Shamela 1681)
            Muslim:  Abd al-Baqi, Dar Ihya' al-Turath (Shamela 1727)
            Abu Dawud: Muhyi al-Din Abd al-Hamid, al-Maktaba al-'Asriyya (Shamela 1726)
            (the other collections: see COLLECTIONS and docs/hadith-sources.md)
            letters, books, chapters, chapter introductions, volume/page,
            print numbers (Bukhari number; Muslim in-book and Abd al-Baqi)
    Sanadset  vowels (first choice), isnad / matn split, narrator names
    fawazahmed0  vowels where Sanadset has none, sunnah.com numbers, English

For every print word the script looks for the word with the same letters in
Sanadset, then in fawazahmed0, and copies that word's marks onto the print's
letters (print letters always win). Differences go to the review sheet.

Reads
    data/raw/hadith/openiti/<print files>, data/raw/hadith/sanadset/sanadset.csv,
    data/raw/hadith/fawazahmed0/{ara,eng}-<collection>.json
    data/overrides/hadith_review.csv    your decisions (kept across runs)
    data/text/hadith-keys.csv           the key map (hadith_keys.py): every key with its
                                        page, printed numbers and a letter fingerprint. A
                                        key that differs stops the run before anything is
                                        written (listed in output/reports/h01_key_map_diff.csv);
                                        --update-key-map accepts the changes once explained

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

Isnad and matn (v1.9): Sanadset's tags, carried to our words; up to 12 untagged words
before Sanadset's first isnad word (the transmission verb, a recension's own chain:
wa-haddathani yahya 'an malik) join the isnad; hadith Sanadset does not split
(hadith.has_isnad_split = 2), and longer or pre-matn openings, are split by
hadith_isnad_split.IsnadModel, trained on the hadith Sanadset splits; a narrator's honorific
just after the isnad (radiya Allahu 'anhu, umm al-mu'minin) joins it. Straight double quotes in the Arabic become guillemets and
the English gets back its final full stop (hadith_marks); text_print keeps the print as
digitised.

Output rules: counts only on the console and in the report. The review sheet
holds Arabic words (that is its purpose); it is for you, not for the agent.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/h01_hadith_import.py [--db PATH]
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
import hadith_isnad_split as isp  # noqa: E402
import hadith_keys as hk  # noqa: E402
import hadith_proof as hp  # noqa: E402
import hadith_db as hdb  # noqa: E402
import hadith_text as ht  # noqa: E402

chk = common.load_script("hadith_sources_check.py")
vc = common.load_script("hadith_vowel_check.py")

SCRIPT = "h01_hadith_import.py"
VERSION = "1.16"

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REVIEW_CSV = PROJECT_ROOT / "data" / "overrides" / "hadith_review.csv"
REPORT = PROJECT_ROOT / "output" / "reports" / "h01_hadith_import.md"

COLLECTIONS = {
    "bukhari": {
        "print": "0256Bukhari.Sahih.Shamela0001681-ara1",
        "name_en": "Sahih al-Bukhari",
        "name_ar": "\u0635\u062d\u064a\u062d \u0627\u0644\u0628\u062e\u0627\u0631\u064a",
        "compiler": "Muhammad ibn Isma'il al-Bukhari", "death_ah": 256,
        "edition": "al-Sultaniyya (Bulaq 1311 AH), reprint Dar Tawq al-Najat 1422 AH, ed. Muhammad Zuhayr al-Nasir; "
                   "digitisation Shamela 1681 via OpenITI",
        "numbering": "Muhammad Fu'ad Abd al-Baqi (Fath al-Bari), as printed; = sunnah.com",
    },
    "muslim": {
        "print": "0261Muslim.Sahih.Shamela0001727-ara1.mARkdown",
        "name_en": "Sahih Muslim",
        "name_ar": "\u0635\u062d\u064a\u062d \u0645\u0633\u0644\u0645",
        "compiler": "Muslim ibn al-Hajjaj al-Naysaburi", "death_ah": 261,
        "edition": "ed. Muhammad Fu'ad Abd al-Baqi, Dar Ihya' al-Turath al-'Arabi; digitisation Shamela 1727 via OpenITI",
        "numbering": "in-book number per kitab and Abd al-Baqi number, as printed; sunnah.com numbers kept as refs",
    },
    # The Sunan (2026-12-11). format "sunan": a Shamela copy whose hadith are headed
    # "### <hadith_level> N - " with the number as printed (= sunnah.com's), with "baab"
    # chapters and kitab/abwab divisions (every heading at a division level is one); the
    # books are sunnah.com's ranges, named from the print's divisions. pages: "heading" =
    # "PageVxxPyyy" follows a heading and gives its page, "[sad: N]" starts page N inside the
    # text; "end" = the usual OpenITI marker at the end of each page.
    "abudawud": {
        "print": "0275AbuDawudSijistani.Sunan.Shamela0001726-ara1",
        "format": "sunan",
        "name_en": "Sunan Abi Dawud",
        "name_ar": "\u0633\u0646\u0646 \u0623\u0628\u064a \u062f\u0627\u0648\u062f",
        "compiler": "Abu Dawud Sulayman ibn al-Ash'ath al-Sijistani", "death_ah": 275,
        "edition": "ed. Muhammad Muhyi al-Din Abd al-Hamid, al-Maktaba al-'Asriyya, Sidon-Beirut (4 vols); "
                   "digitisation Shamela 1726 via OpenITI",
        "numbering": "Muhyi al-Din Abd al-Hamid's numbers, as printed; = sunnah.com",
        "hadith_level": "|", "division_levels": ("$",), "pages": "heading",
    },
    "tirmidhi": {
        "print": "0279Tirmidhi.Sunan.Shamela0001435-ara1",
        "format": "sunan",
        "name_en": "Jami' al-Tirmidhi",
        "name_ar": "\u062c\u0627\u0645\u0639 \u0627\u0644\u062a\u0631\u0645\u0630\u064a",
        "compiler": "Abu 'Isa Muhammad ibn 'Isa al-Tirmidhi", "death_ah": 279,
        "edition": "ed. Ahmad Muhammad Shakir (vols 1-2), Muhammad Fu'ad Abd al-Baqi (3), Ibrahim 'Atwah 'Awad (4-5), "
                   "Mustafa al-Babi al-Halabi, Cairo, 2nd ed. 1395/1975; digitisation Shamela 1435 via OpenITI",
        "numbering": "the edition's numbers, as printed; = sunnah.com",
        "hadith_level": "|||", "division_levels": ("|",), "pages": "end",
    },
    "nasai": {
        "print": "0303Nasai.SunanSughra.Shamela0000829-ara1",
        "format": "sunan",
        "name_en": "Sunan al-Nasa'i",
        "name_ar": "\u0633\u0646\u0646 \u0627\u0644\u0646\u0633\u0627\u0626\u064a",
        "compiler": "Abu 'Abd al-Rahman Ahmad ibn Shu'ayb al-Nasa'i", "death_ah": 303,
        "edition": "al-Mujtaba min al-Sunan (al-Sunan al-Sughra), ed. 'Abd al-Fattah Abu Ghudda, Maktab al-Matbu'at "
                   "al-Islamiyya, Aleppo, 2nd ed. 1406/1986 (8 vols); digitisation Shamela 829 via OpenITI",
        "numbering": "Abu Ghudda's numbers, as printed; = sunnah.com",
        "hadith_level": "|||", "division_levels": ("|",), "pages": "heading",
    },
    "ibnmajah": {
        "print": "0273IbnMaja.Sunan.Shamela0001198-ara1",
        "format": "sunan",
        "name_en": "Sunan Ibn Majah",
        "name_ar": "\u0633\u0646\u0646 \u0627\u0628\u0646 \u0645\u0627\u062c\u0647",
        "compiler": "Abu 'Abd Allah Muhammad ibn Yazid Ibn Majah al-Qazwini", "death_ah": 273,
        "edition": "ed. Muhammad Fu'ad Abd al-Baqi, Dar Ihya' al-Kutub al-'Arabiyya (Faysal 'Isa al-Babi al-Halabi), "
                   "Cairo (2 vols); digitisation Shamela 1198 via OpenITI",
        "numbering": "Abd al-Baqi's numbers, as printed; = sunnah.com",
        "hadith_level": "|", "division_levels": (), "pages": "heading",
    },
    # The Muwatta: Yahya ibn Yahya al-Laythi's recension, as sunnah.com and fawazahmed0 (same 61
    # books); the print numbers hadith within each kitab, differently from sunnah.com, so the
    # keys follow the print's order and fawazahmed0 is matched by content
    "malik": {
        "print": "0179MalikIbnAnas.Muwatta.Shamela0001699-ara1.completed",
        "format": "sunan",
        "name_en": "Muwatta Malik",
        "name_ar": "\u0645\u0648\u0637\u0623 \u0645\u0627\u0644\u0643",
        "compiler": "Malik ibn Anas", "death_ah": 179,
        "edition": "recension of Yahya ibn Yahya al-Laythi, ed. Muhammad Fu'ad Abd al-Baqi, Dar Ihya' al-Turath "
                   "al-'Arabi, Beirut; digitisation Shamela 1699 via OpenITI",
        "numbering": "Abd al-Baqi's number within each kitab, as printed; sunnah.com numbers kept as refs",
        "hadith_level": "#", "division_levels": ("|",), "pages": "heading",
        "hadith_paragraphs": True, "number_scope": "kitab",
    },
}
# Sanadset's book for each collection, by exact title (Bukhari and Muslim: the largest book
# whose title holds "sahih" and the compiler's name, as in hadith_print_check)
SANADSET_BOOK = {
    "abudawud": "\u0633\u0646\u0646 \u0623\u0628\u064a \u062f\u0627\u0648\u062f",
    "tirmidhi": "\u062c\u0627\u0645\u0639 \u0627\u0644\u062a\u0631\u0645\u0630\u064a",
    "nasai": "\u0633\u0646\u0646 \u0627\u0644\u0646\u0633\u0627\u0626\u0649 \u0627\u0644\u0635\u063a\u0631\u0649",
    "ibnmajah": "\u0633\u0646\u0646 \u0627\u0628\u0646 \u0645\u0627\u062c\u0647",
    "malik": "\u0645\u0648\u0637\u0623 \u0645\u0627\u0644\u0643 \u0631\u0648\u0627\u064a\u0629 "
             "\u064a\u062d\u064a\u0649 \u0627\u0644\u0644\u064a\u062b\u064a",
}
# English: fawazahmed0 eng-*, the translations sunnah.com shows. fawazahmed0 names only
# Bukhari's translator ("Unknown" for the others); the names are sunnah.com's credits.
TRANSLATIONS = {
    "bukhari": ("en.muhsinkhan.bukhari", "Muhammad Muhsin Khan"),
    "muslim": ("en.siddiqui.muslim", "Abdul Hamid Siddiqui"),
    "abudawud": ("en.ahmadhasan.abudawud", "Ahmad Hasan"),
    "tirmidhi": ("en.abukhaliyl.tirmidhi", "Abu Khaliyl"),
    "nasai": ("en.khattab.nasai", "Nasiruddin al-Khattab"),
    "ibnmajah": ("en.khattab.ibnmajah", "Nasiruddin al-Khattab"),
    "malik": ("en.bewley.malik", "Aisha Abdurrahman Bewley"),
}


def book_ranges(section_details: dict) -> list[tuple[int, int, int]]:
    """sunnah.com's books as (first, last, book) in hadith-number order. A book runs from its
    first hadith to the hadith before the next book's first: fawazahmed0's last numbers
    overlap in places (Tirmidhi's book 32 is given as 2133-2298, its book 33 starts at 2158),
    its first numbers do not. Section 0 is a book only where it has hadith (Ibn Majah's
    introduction); elsewhere it is an empty 0-0 entry."""
    firsts = sorted((int(float(v["hadithnumber_first"])), int(float(v["hadithnumber_last"])), int(k))
                    for k, v in section_details.items() if float(v["hadithnumber_first"]) > 0)
    return [(a, (firsts[i + 1][0] - 1) if i + 1 < len(firsts) else last, k)
            for i, (a, last, k) in enumerate(firsts)]


def keyed_by_number(coll: str) -> bool:
    """Hadith keys and fawazahmed0 matching by the printed number (= sunnah.com's). Not the
    Muwatta, whose numbers start again in each kitab: keyed by order, matched by content."""
    cfg = COLLECTIONS[coll]
    return coll == "bukhari" or (cfg.get("format") == "sunan" and cfg.get("number_scope") != "kitab")

KITAB = "\u0643\u062a\u0627\u0628"
BAB = "\u0628\u0627\u0628"
SAD = "\u0635"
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
    abd_al_baqi_printed: str | None = None   # its digits as printed
    vol: int | None = None
    page: int | None = None
    lines: list[str] = field(default_factory=list)
    line: int | None = None       # the line of the print file where it starts (hadith_text's tags)
    resumes: list = field(default_factory=list)   # lines where its number is printed again and it goes on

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
    line: int | None = None       # the line of the print file where its heading starts
    title_end: int | None = None  # the line its title ends on, when the title runs on past its heading
    span_title: bool = False      # its title ends at a "</span>" in the next paragraph


@dataclass
class Book:
    book_no: int
    number: str | None
    title: str
    copy: bool = False      # sunan: the title is also its division's chapter title (stored there)
    line: int | None = None       # the line of the print file where its heading starts (-1: none)


INDIC_DIGITS = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")


def clean_line(s: str) -> str:
    s = PAGE.sub(" ", s)
    s = s.replace("@MATN@", " ")     # Shamela 1435 (Tirmidhi) marks the matn; Sanadset's split is used
    s = MILESTONE.sub(" ", s)
    s = re.sub(r"^#+\s*\|*\s*", "", s)
    s = s.replace("~~", " ")
    return re.sub(r"\s+", " ", s).strip()


def next_page(text: str, pos: int) -> tuple[int, int] | tuple[None, None]:
    for m in PAGE.finditer(text, pos):
        if int(m.group(1)) > 0:
            return int(m.group(1)), int(m.group(2))
    return None, None


ABWAB = ("\u0623\u0628\u0648\u0627\u0628", "\u0627\u0628\u0648\u0627\u0628", "\u062a\u0641\u0631\u064a\u0639")
IFTITAH = "\u0627\u0641\u062a\u062a\u0627\u062d"   # iftitah al-kitab: Ibn Majah's opening division
DIVISION_WORDS = (KITAB, IFTITAH) + ABWAB    # kitab, abwab, tafri' (abwab): a division of the book


STRUCTURE = "structure: a number's dash, star or brackets"   # the number itself is kept in its field
PAGE_MARKERS = "markup: page markers"
TAGS_ASIDE = "markup: HTML tags"
REPEATED = "structure: a number printed again (heading repeated)"
LOST = "text dropped: no heading to put it under"
PAGE_NUMBER = re.compile(r"\[\s*" + SAD + r"\s*:\s*(\d+)|\[\s*(\d+)\s*\]\s*-?$")


def bracket_page(rest: str) -> int | None:
    """The page a bracket heading starts: "[sad: N]", or Malik's "[N]" (8 times, every other
    page of one run, without "sad:")."""
    m = PAGE_NUMBER.match(rest.translate(INDIC_DIGITS))
    return int(m.group(1) or m.group(2)) if m else None


def number_dash(ledger: hp.Ledger | None, seen: str, number: str | None, rest: str) -> None:
    """A heading "N - rest": the number is kept in its field and rest stored; what is left
    (the dash) is structure."""
    if ledger is None:
        return
    left = hp.chars(seen) - hp.chars(number or "") - hp.chars(rest)
    ledger.set_aside(STRUCTURE, "".join(left.elements()))


def sunan_heading(cfg: dict, level: str, rest: str, books: list[Book], chapters: list[Chapter], units: list[Unit],
                  target: list[str] | None, vp: tuple, stats: Counter,
                  ledger: hp.Ledger | None = None) -> tuple[list[str] | None, int | None]:
    """One heading line of a sunan-format Shamela copy -> (where the following text goes,
    the page a "[sad: N]" break starts, else None).

        ### | N -            a hadith, numbered as printed (text on the following lines);
                             the level is cfg["hadith_level"]
        ### $ N - kitab ...  a division: every heading at a level in cfg["division_levels"]
                             (Abu Dawud: kitab, abwab, tafri')
        ### | kitab / abwab  a division at another level
        ### | baab ...       a chapter
        ### | [sad: N]       a page break inside the text: the text goes on (Malik: also "[N]")
        ### | [label]        at the hadith level: a label of the print (al-Albani's grading, a
                             poem's metre), kept as text where it stands; at a chapter level a
                             chapter (Nasa'i's one bracketed chapter title)
    A hadith number printed twice in a row (the heading repeated after a break) continues
    the hadith."""
    vol, page = vp
    if ledger is not None:
        ledger.see(rest)
    if rest.startswith("["):
        p = bracket_page(rest)
        if p is not None:
            stats["sunan bracket: page break"] += 1
            if ledger is not None:
                ledger.set_aside(PAGE_MARKERS, rest)
            return target, p
        if level == cfg["hadith_level"] or level in cfg["division_levels"]:
            stats["sunan bracket: a label, kept as text where it stands"] += 1
            if target is None:
                if ledger is not None:
                    ledger.set_aside(LOST, rest)
                return target, None
            target.append(rest)
            return target, None
        chapters.append(Chapter(books[-1].book_no, len(chapters) + 1, None, rest, vol=vol, page=page))
        stats["sunan bracket: a chapter title"] += 1
        return chapters[-1].intro, None
    h = re.fullmatch(r"(\d+)\s*-\s*(.*)", rest.translate(INDIC_DIGITS))
    words = (h.group(2) if h else rest).split()
    first = words[0] if words else ""
    if level in cfg["division_levels"] or first.startswith(DIVISION_WORDS):
        title = (h.group(2) if h else rest).strip()
        if h:
            number_dash(ledger, rest, h.group(1), title)
        books.append(Book(len(books), h.group(1) if h else None, title, copy=True))
        # the division's title also heads its chapter: the books become sunnah.com's, and a
        # division that starts none (abwab inside a kitab) keeps its title here
        chapters.append(Chapter(books[-1].book_no, len(chapters) + 1, None, title, vol=vol, page=page))
        stats["sunan divisions (kitab / abwab)"] += 1
        return chapters[-1].intro, None
    if h and level == cfg["hadith_level"]:
        number_dash(ledger, rest, h.group(1), h.group(2).strip())
        if units and units[-1].num == h.group(1) and units[-1].book_no == books[-1].book_no:
            stats["sunan hadith numbers printed twice in a row (one hadith)"] += 1
            units[-1].resumes.append(None)     # its line: parse_print's stamp
            if ledger is not None:
                ledger.set_aside(REPEATED, h.group(1))
        else:
            units.append(Unit(len(units) + 1, h.group(1), books[-1].book_no,
                              chapters[-1].chapter_no if chapters else 0, vol=vol, page=page))
            stats["sunan hadith headings"] += 1
        if h.group(2).strip():
            units[-1].lines.append(h.group(2).strip())
        return units[-1].lines, None
    if not rest:
        stats["sunan empty headings (skipped)"] += 1
        return target, None
    chapters.append(Chapter(books[-1].book_no, len(chapters) + 1, None, rest, vol=vol, page=page))
    stats["chapters" if first.startswith(BAB) else "sunan chapter titles without baab"] += 1
    return chapters[-1].intro, None


def drop_stray_numbers(units: list[Unit], stats: Counter, ledger: hp.Ledger | None = None) -> list[Unit]:
    """A number printed twice, once out of sequence (Ibn Majah: ..., n, n+12, n+1, ...): the
    heading out of sequence is not a hadith of its own, so its text joins the hadith before
    it. Hadith are keyed by number, so each number must be one hadith."""
    seen = Counter(u.num for u in units)
    out: list[Unit] = []
    for i, u in enumerate(units):
        if seen[u.num] > 1 and out:
            nxt = int(units[i + 1].num) if i + 1 < len(units) else None
            if not (int(out[-1].num) < int(u.num) and (nxt is None or int(u.num) < nxt)):
                out[-1].lines += u.lines
                out[-1].resumes += [u.line] + u.resumes
                seen[u.num] -= 1
                stats["sunan number printed again out of sequence (joined to the hadith before)"] += 1
                if ledger is not None:
                    ledger.set_aside(REPEATED, u.num)
                continue
        out.append(u)
    for i, u in enumerate(out, 1):
        u.seq = i
    return out


def join_muslim_numbers(units: list[Unit], chapters: list[Chapter], books: list[Book], stats: Counter,
                        ledger: hp.Ledger | None = None, outside: list[int] | None = None) -> list[Unit]:
    """Muslim's print gives some hadith (101, 89 of them in the Book of Faith) as a number
    heading with no text, then the text under a heading with no number: one hadith, which
    keeps the text heading's seq (its key) and takes the number and the page where it starts.
    A number heading with no text before a chapter or book heading of the same number (7) is
    that heading's number printed again. Any other unit with no letters is kept."""
    out: list[Unit] = []
    for i, u in enumerate(units):
        if chk.tokens(u.text) or not u.num:
            out.append(u)
            continue
        nxt = units[i + 1] if i + 1 < len(units) else None
        if nxt is not None and not nxt.num and nxt.abd_al_baqi is None and nxt.chapter_no == u.chapter_no \
                and not u.text.strip():
            nxt.num, nxt.vol, nxt.page, nxt.line = u.num, u.vol, u.page, u.line
            stats["muslim: number heading and text heading joined (one hadith)"] += 1
            continue
        heads = [c.number for c in chapters if c.chapter_no > u.chapter_no][:1] + \
            [b.number for b in books if b.book_no > u.book_no][:1]
        if not u.text.strip() and u.num in heads:
            stats["muslim: a chapter or book number printed again before its heading"] += 1
            if ledger is not None:
                ledger.set_aside(REPEATED, u.num)
            if outside is not None:
                outside.append(u.line)
            continue
        out.append(u)
    return out


def join_bare_numbers(units: list[Unit], stats: Counter, ledger: hp.Ledger | None = None) -> list[Unit]:
    """Bukhari: a number heading with no text before the next numbered hadith (3382 before
    3383) heads that hadith's text, as the print gives "1162 - 1163 -" at the start of 1161:
    "N -" goes at the start of the next hadith's text. Seq is renumbered (Bukhari's keys are
    its numbers)."""
    out: list[Unit] = []
    for i, u in enumerate(units):
        if not chk.tokens(u.text) and i + 1 < len(units):
            units[i + 1].lines.insert(0, f"{u.num} - {u.text}".strip())
            units[i + 1].line = u.line
            if ledger is not None:
                ledger.take_back(STRUCTURE, "-")
            stats["bukhari number heading with no text, joined to the start of the next hadith"] += 1
            continue
        out.append(u)
    for i, u in enumerate(out, 1):
        u.seq = i
    return out


def number_starred(chapters: list[Chapter], starred: set[int], stats: Counter) -> set[int]:
    """Muslim's Shamela copy heads 59 chapters "* baab ..." with no number. Most (56) sit
    between two consecutive numbers: headings the print leaves unnumbered inside a baab
    (sunnah.com folds their hadith into the baab before). The others stand where a number
    is missing: between N and N+2, or after the last number of the book (Hajj 59, Virtue 36,
    Fasting 40, as sunnah.com numbers them); they get that number. Returns the chapters
    numbered here (not printed)."""
    restored = set()
    for i, c in enumerate(chapters):
        if c.chapter_no not in starred:
            continue
        before = [x for x in chapters[:i] if x.book_no == c.book_no and x.number]
        after = [x for x in chapters[i + 1:] if x.book_no == c.book_no and x.number]
        prev = int(before[-1].number) if before else None
        nxt = int(after[0].number) if after else None
        if prev is not None and (nxt is None or nxt == prev + 2):
            c.number = str(prev + 1)
            restored.add(c.chapter_no)
            stats["muslim chapters headed * where the number is missing (number restored)"] += 1
        else:
            stats["muslim chapters headed * the print leaves unnumbered (* removed)"] += 1
    return restored


def parse_print(coll: str, path: Path, stats: Counter, ledger: hp.Ledger | None = None,
                outside: list[int] | None = None) -> tuple[list[Book], list[Chapter], list[Unit]]:
    """The print's books, chapters and hadith. ledger (hadith_proof.Ledger): every character
    read is kept in a field or set aside for a reason; ledger.check() proves it. Each gets the
    line of the file it starts on (.line, counted from 0, the file's tags left out); outside
    gets the lines that start a stretch of text belonging to no hadith (a numbered title, a
    number printed again before its heading)."""
    raw = ht.strip(path.read_text(encoding="utf-8"))
    head = raw.find("#META#Header#End#") + len("#META#Header#End#")
    first_line = raw.count("\n", 0, head)
    body = raw[head:]
    # the file line each paragraph starts on: a line starting "~~" goes on the line before
    starts = [first_line + j for j, x in enumerate(body.split("\n")) if j == 0 or not x.startswith("~~")]
    body = re.sub(r"\n~~", " ", body)
    books: list[Book] = [Book(0, None, "", line=-1)]
    chapters: list[Chapter] = []
    preface: Chapter | None = None   # Bukhari: the text before the first hadith heading (chapter 0)
    units: list[Unit] = []
    target: list[str] | None = None  # where paragraph text goes
    cfg = COLLECTIONS[coll]
    fmt = cfg.get("format")
    cur_vp: tuple[int | None, int | None] = (None, None)   # sunan: the page being read
    wrapped: Chapter | None = None   # sunan: a heading whose title goes on in the next paragraph
    starred: set[int] = set()       # muslim: chapters headed "* baab" (no number)
    see = ledger.see if ledger is not None else (lambda s: None)
    aside = ledger.set_aside if ledger is not None else (lambda r, s: None)
    outside = outside if outside is not None else []

    def stamp(at: int | None) -> None:
        """what the paragraph before made starts on its line"""
        for made in (units, chapters, books):
            if made and made[-1].line is None:
                made[-1].line = at
        if units and units[-1].resumes and units[-1].resumes[-1] is None:
            units[-1].resumes[-1] = at
        if preface is not None and preface.line is None:
            preface.line = at

    offset = 0
    at: int | None = None
    for k, line in enumerate(body.split("\n")):
        stamp(at)
        at = starts[k]
        start = offset
        offset += len(line) + 1
        if not line.strip():
            continue
        m = re.match(r"### (\|+|\$) ?(.*)", line)
        if fmt == "sunan":
            # pages "heading": "PageVxxPyyy" after a heading (the page the heading is on),
            # "[sad: N]" where a new page starts inside the text
            for pm in PAGE.finditer(line if cfg.get("pages") == "heading" else ""):
                if int(pm.group(1)) > 0:
                    cur_vp = (int(pm.group(1)), int(pm.group(2)))
            # the Muwatta: hadith numbers ("# N - ") and page breaks ("# [sad: N]") are
            # paragraphs; they are read as headings at level "#"
            if cfg.get("hadith_paragraphs") and not m:
                para = clean_line(line)
                if re.fullmatch(r"\d+\s*-", para) or para.startswith("["):
                    m = re.match(r"(#) (.*)", f"# {para}")
            if m:
                if cfg.get("pages") == "end":
                    cur_vp = next_page(body, start)
                target, new_page = sunan_heading(cfg, m.group(1), clean_line(m.group(2)), books, chapters,
                                                 units, target, cur_vp, stats, ledger)
                if new_page is not None:
                    cur_vp = (cur_vp[0], new_page)
                # Shamela wraps a long title (about 70 characters a line): the heading line is long,
                # ends in a space, and the rest of the title is the next (short) paragraph
                wrapped = chapters[-1] if (chapters and target is chapters[-1].intro and line.endswith(" ")
                                           and len(line.rstrip()) >= 55) else None
                continue
            text = clean_line(line)
            if wrapped is not None and text and not line.startswith("#META#"):
                if not wrapped.intro and len(text.split()) <= 12:
                    see(text)
                    wrapped.title = f"{wrapped.title} {text}"
                    wrapped.title_end = (starts[k + 1] if k + 1 < len(starts) else raw.count("\n") + 1) - 1
                    stats["sunan titles wrapped onto the next line (joined)"] += 1
                    wrapped = None
                    continue
                wrapped = None
        vol, page = next_page(body, start) if fmt != "sunan" else cur_vp
        if coll == "bukhari" and m and m.group(1) == "|":
            rest = m.group(2).strip()
            see(clean_line(rest))
            h = re.match(r"(\d+) ?(?:ms\d+ )?- ?(.*)", rest)
            last = int(units[-1].num) if units else 0
            if h and units and int(h.group(1)) == last and len(units[-1].text.split()) <= 3:
                # a numbered title before the hadith of the same number (Bukhari 1: "1 - baab"):
                # not a hadith; its text stays, at the end of the chapter it stood in
                title = units.pop()
                outside.append(title.line)
                home = next((c for c in ([preface] if preface else []) + chapters
                             if c.chapter_no == title.chapter_no), None)
                if home is not None:
                    home.intro.append(f"{title.num} - {title.text}".strip())
                    if ledger is not None:
                        ledger.take_back(STRUCTURE, "-")
                else:
                    aside(LOST, title.num + title.text)
                stats["bukhari numbered titles before the hadith of that number (kept as chapter text)"] += 1
                last = int(units[-1].num) if units else 0
            if h and not (last < int(h.group(1)) <= last + 60):
                stats["bukhari numbered headings out of order (kept as text)"] += 1
                if target is not None:
                    target.append(clean_line(rest))
                else:
                    aside(LOST, clean_line(rest))
                continue
            if h:
                units.append(Unit(len(units) + 1, h.group(1), books[-1].book_no,
                                  chapters[-1].chapter_no if chapters else 0, vol=vol, page=page))
                units[-1].lines.append(clean_line(h.group(2)))
                number_dash(ledger, clean_line(rest), h.group(1), clean_line(h.group(2)))
                target = units[-1].lines
                stats["bukhari hadith headings"] += 1
            elif rest.startswith("["):
                first = rest[1:].split(":")[0].strip()
                if first == SAD:
                    stats["bukhari bracket: page of another edition"] += 1
                    aside(PAGE_MARKERS, clean_line(rest))
                elif not units and not chapters:
                    # before the first hadith: the work's title, then al-Bugha's introduction
                    if preface is None:
                        preface = Chapter(books[-1].book_no, 0, None, clean_line(rest), vol=vol, page=page)
                        stats["bukhari preface: a chapter of text before the first hadith (chapter 0)"] += 1
                    else:
                        preface.intro.append(clean_line(rest))
                    target = preface.intro
                    stats["bukhari bracket: a preface heading"] += 1
                elif target is not None:
                    target.append(clean_line(rest))
                    stats["bukhari bracket: a label, kept as text where it stands"] += 1
                else:
                    aside(LOST, clean_line(rest))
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
            see(clean_line(rest))
            h = re.match(r"(\d+)?(?: ?ms\d+)? ?-? ?(.*)", rest)
            if lvl == "|":
                books.append(Book(len(books), h.group(1), clean_line(h.group(2))))
                number_dash(ledger, clean_line(rest), h.group(1), clean_line(h.group(2)))
                chapters.append(Chapter(books[-1].book_no, len(chapters) + 1, None, "", vol=vol, page=page))
                target = chapters[-1].intro
                stats["books"] += 1
            elif lvl == "||":
                title = clean_line(h.group(2))
                number_dash(ledger, clean_line(rest), h.group(1), title)
                if title.startswith("*"):   # "* baab ...": a heading without a number (number_starred)
                    aside(STRUCTURE, title[:len(title) - len(title.lstrip("*"))])
                    title = title.lstrip("*").strip()
                    starred.add(len(chapters) + 1)
                chapters.append(Chapter(books[-1].book_no, len(chapters) + 1, h.group(1), title, vol=vol, page=page))
                target = chapters[-1].intro
                stats["chapters"] += 1
            else:  # "$": a hadith
                units.append(Unit(len(units) + 1, h.group(1) or "", books[-1].book_no,
                                  chapters[-1].chapter_no if chapters else 0, vol=vol, page=page))
                first = clean_line(h.group(2))
                number_dash(ledger, clean_line(rest), h.group(1), first)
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
        see(text)
        if coll == "muslim" and target is not None and units and target is units[-1].lines and \
                units[-1].abd_al_baqi is None and not units[-1].lines:
            a = re.match(r"\((\d+)\)\s*-?\s*(.*)", text)
            if a:
                units[-1].abd_al_baqi = int(a.group(1))
                units[-1].abd_al_baqi_printed = a.group(1)
                number_dash(ledger, text, a.group(1), a.group(2))
                text = a.group(2)
        if target is None:
            if coll == "bukhari" and not units and not chapters:
                preface = Chapter(books[-1].book_no, 0, None, "", vol=vol, page=page)
                target = preface.intro
                stats["bukhari preface: a chapter of text before the first hadith (chapter 0)"] += 1
            else:
                aside(LOST, text)
                stats["text before the first heading (dropped)"] += 1
                continue
        if text:
            target.append(text)
    stamp(at)
    if fmt == "sunan" and keyed_by_number(coll):
        units = drop_stray_numbers(units, stats, ledger)
    if coll == "bukhari":
        units = join_bare_numbers(units, stats, ledger)
    restored = number_starred(chapters, starred, stats)
    if coll == "muslim":
        units = join_muslim_numbers(units, chapters, books, stats, ledger, outside)
    if preface is not None:
        chapters.insert(0, preface)
    # A title the source splits: "baab" as the heading, the rest of the title in the next
    # paragraph up to a stray "</span>" (47 Bukhari chapters). A heading of "baab" alone
    # without it is one of Bukhari's untitled chapters and stays as it is.
    for c in chapters:
        if c.title.strip() == BAB and c.intro and "</span>" in c.intro[0]:
            head, tail = c.intro[0].split("</span>", 1)
            c.title = f"{BAB} {head.strip()}"
            c.intro[0] = tail.strip()
            c.intro = [x for x in c.intro if x]
            c.span_title = True
            aside(TAGS_ASIDE, "</span>")
            stats["chapter titles joined across a </span>"] += 1
    for c in chapters:
        for t in [c.title, *c.intro]:
            for tag in TAGS.findall(t):
                aside(TAGS_ASIDE, tag)
        c.title = TAGS.sub("", c.title).strip()
        c.intro = [t for t in (re.sub(r"\s+", " ", TAGS.sub("", x)).strip() for x in c.intro) if t]
    if ledger is not None:
        for u in units:
            ledger.keep(u.num)
            ledger.keep(u.text)
            ledger.keep(getattr(u, "abd_al_baqi_printed", None))
        for c in chapters:
            if c.chapter_no not in restored:
                ledger.keep(c.number)
            ledger.keep(c.title)
            for t in c.intro:
                ledger.keep(t)
        for b in books:
            ledger.keep(b.number)
            if not b.copy:
                ledger.keep(b.title)
    return books, chapters, units


# --------------------------------------------------------------------------
# Witnesses
# --------------------------------------------------------------------------

def sanadset_collection(title: str, colls) -> str | None:
    for c in colls:
        if SANADSET_BOOK.get(c) == title:
            return c
    if "bukhari" in colls and chk.SAHIH in title and chk.BUKHARI in title:
        return "bukhari"
    if "muslim" in colls and chk.SAHIH in title and chk.MUSLIM in title and chk.BUKHARI not in title:
        return "muslim"
    return None


def load_sanadset_rows(raw: Path, colls) -> dict[str, list[tuple[str, str]]]:
    """collection -> [(Sanadset number, tagged text)] in file order, in one pass over the
    file. Bukhari and Muslim: the largest matching book (as hadith_print_check.load_sanadset);
    the others: the book of SANADSET_BOOK's exact title."""
    csv.field_size_limit(1 << 30)
    by = {c: Counter() for c in colls}
    rows: dict[str, dict[str, list]] = {c: {} for c in colls}
    seen: dict[str, str | None] = {}
    with (raw / "hadith" / "sanadset" / "sanadset.csv").open(encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        h = next(rd)
        H, B, N = h.index("Hadith"), h.index("Book"), h.index("Num_hadith")
        for r in rd:
            b = r[B]
            if b not in seen:
                seen[b] = sanadset_collection(b, colls)
            c = seen[b]
            if c is not None:
                by[c][b] += 1
                rows[c].setdefault(b, []).append((chk.num_key(r[N]), r[H]))
    return {c: rows[c][by[c].most_common(1)[0][0]] if by[c] else [] for c in colls}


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
                if any("\u0621" <= c <= "\u064a" for c in tok):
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


def division_book_names(divisions: list[tuple[int, str]], units: list, ranges: list[tuple[int, int, int]],
                        chapter_title: dict[int, str], stats: Counter) -> dict[int, str]:
    """sunnah.com book -> Arabic name, for a print with its own divisions (kitab, abwab)
    numbered like sunnah.com: a book takes the title of the division whose first hadith is
    the book's first (within 2); a book with none takes the print's chapter title at its
    first hadith, as for Bukhari."""
    name: dict[int, str] = {}
    starts = {a for a, _, _ in ranges}
    for a, _, k in ranges:
        # the nearest division (exact first; between equals the first: a kitab before its
        # abwab); a division at another book's first hadith names that book, not this one
        hit = sorted((abs(n - a), i, t) for i, (n, t) in enumerate(divisions)
                     if abs(n - a) <= 2 and (n == a or n not in starts))
        if hit:
            name[k] = hit[0][2]
    stats["books named from the print's divisions"] = len(name)
    first_chapter = {}
    for u in units:
        first_chapter.setdefault(u.book_no, u.chapter_no)
    for _, _, k in ranges:
        if k not in name and chapter_title.get(first_chapter.get(k, -1)):
            title = chapter_title[first_chapter[k]]
            title = re.split("\\s\u0648\u0642\u0648\u0644 \u0627\u0644\u0644\u0647|\\s\u0648\u0642\u0648\u0644\u0647", title)[0]
            name[k] = title.rstrip(" :\u060c.")
            stats["books named from the print's chapter title (no division at their start)"] += 1
    stats["print divisions not at a sunnah.com book start (kept as chapters)"] = sum(
        1 for n, _ in divisions if not any(abs(n - a) <= 2 for a, _, _ in ranges))
    return {k: re.sub(r"\s+", " ", v.replace("\u0640", "")).strip() for k, v in name.items()}


# --------------------------------------------------------------------------
# Words
# --------------------------------------------------------------------------

def split_token(tok: str) -> tuple[str, str, str]:
    """(leading punctuation, word core, trailing punctuation)."""
    i, j = 0, len(tok)
    def is_core(c: str) -> bool:
        return ("\u0621" <= c <= "\u0652") or c in ("\u0671", "\u0670", "\u0640")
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
    if any(not ("\u0621" <= c <= "\u064a" or c == vc.ALIF_WASLA or c in vc.NAMES)
           for c in unicodedata.normalize("NFC", print_core)):
        return None   # a character units() would drop (a digit or tatweel inside the word): keep the print's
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


def tokens(unit_text: str, coll: str, key: str, review: list[dict], stats: Counter) -> list[Word]:
    """A hadith's text split into its words (position, the punctuation before and after, the
    print's letters): from the text alone, so hadith_db.py splits it as h01 does."""
    toks = unit_text.split()
    words: list[Word] = []
    lead: list[str] = []   # tokens with no letters before the first word: they go before it
    for t in toks:
        pre, core, post = split_token(t)
        if not core or not any("\u0621" <= c <= "\u064a" or c == "\u0671" for c in core):
            if words:
                words[-1].post += " " + t
            else:
                lead.append(t)
            continue
        if lead and not words:
            pre = " ".join(lead) + " " + pre
            stats["words: tokens with no letters before the first word, kept before it"] += 1
        words.append(Word(len(words) + 1, pre, core, post))
    # what the app shows around a word: the Quran markers @QB@ / @QE@ hidden, spaces as in the
    # print except the space before closing punctuation (hadith_proof, reviewed-edits.md)
    for w in words:
        w.pre = re.sub(r"\s+", " ", hp.QURAN_MARKERS.sub(" ", w.pre)).lstrip()
        post = re.sub(r"\s+", " ", hp.QURAN_MARKERS.sub(" ", w.post)).rstrip()
        w.post = hp.hide_space("x" + post)[0][1:] if post.strip() else ""
    for w in words:
        if any(not ("\u0621" <= c <= "\u064a" or c == vc.ALIF_WASLA or c in vc.NAMES)
               for c in unicodedata.normalize("NFC", w.core_print)):
            # a likely misprint (a digit inside a name): listed for the user, never fixed
            review.append(review_row("character inside a word", coll, key, w, used=w.core_print,
                                     detail="print kept as it is, without vowels; likely misprint"))
            stats["words: a character other than a letter inside (kept, likely misprint)"] += 1
    return words


def mentions(key: str, words: list[Word]) -> list[tuple]:
    """hadith_narrator rows: each run of words with the same narrator."""
    out, mention, k = [], 0, 0
    while k < len(words):
        if words[k].narrator:
            j = k
            while j + 1 < len(words) and words[j + 1].narrator == words[k].narrator:
                j += 1
            mention += 1
            span = words[k:j + 1]
            out.append((key, mention, words[k].chain, words[k].pos, words[j].pos,
                        " ".join(x.text for x in span), "".join(chk.letters(x.core_print) for x in span)))
            k = j + 1
        else:
            k += 1
    return out


def build_words(unit_text: str, s_tok: list[tuple[str, str, int, int]], f_tok: list[str],
                key: str, coll: str, review: list[dict], stats: Counter) -> list[Word]:
    words = tokens(unit_text, coll, key, review, stats)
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
    # (haddathana, wa-haddathani: up to 3 words) belongs to the isnad too. A longer opening
    # (a recension's own chain, or a whole hadith the print joined to this one) is left to
    # split_by_model.
    first = next((i for i, w in enumerate(words) if w.part), None)
    if first is not None and 0 < first <= 3 and words[first].part == "isnad":
        for w in words[:first]:
            w.part = "isnad"
        stats["words: opening transmission words joined to the isnad (hadith)"] += 1
    return words


# an untagged opening of up to this many words before Sanadset's isnad is the chain's framing
# (wa-haddathani yahya 'an malik; qala abu dawud: qara'tu 'ala ...): all isnad. The model cut
# such openings inside a name (qala abu | dawud); longer ones are mostly a whole hadith the
# print joined to this one, which the model splits.
OPENING_CHAIN = 12


def split_by_model(rows_hadith: list[tuple], rows_word: list[tuple], spans: list[tuple[int, int, int]],
                   stats: dict[str, Counter]) -> isp.IsnadModel:
    """Train the isnad model on the hadith Sanadset splits once (every word tagged, isnad then
    matn), then split the hadith with no tag at all (has_isnad_split = 2) and the untagged
    opening of a tagged hadith: before Sanadset's matn, or before its isnad: up to
    OPENING_CHAIN words all isnad (Muwatta: wa-haddathani yahya 'an malik), longer ones
    (mostly a whole hadith the print joined to this one) split by the model.
    rows_word: part is field 7."""
    model = isp.IsnadModel()
    letters = lambda a, b: [chk.letters(r[3]) for r in rows_word[a:b]]  # noqa: E731
    for _, a, b in spans:
        parts = [r[7] for r in rows_word[a:b]]
        if "matn" in parts and None not in parts:
            m = parts.index("matn")
            if m > 0 and set(parts[:m]) == {"isnad"} and set(parts[m:]) == {"matn"}:
                model.learn(letters(a, b), m)
    for hi, a, b in spans:
        parts = [r[7] for r in rows_word[a:b]]
        st = stats[rows_hadith[hi][1]]
        if not parts:
            continue
        if all(p is None for p in parts):
            cut = model.boundary(letters(a, b))
            new = ["isnad"] * cut + ["matn"] * (len(parts) - cut)
            rows_hadith[hi] = rows_hadith[hi][:-1] + (2,)
            st["hadith split by the isnad model" + (" (all matn)" if cut == 0 else " (all isnad)"
                                                     if cut == len(parts) else "")] += 1
        else:
            first = next(i for i, p in enumerate(parts) if p)
            if first == 0:
                continue
            before = parts[first]
            if before == "isnad" and first <= OPENING_CHAIN:   # a chain's framing: all isnad
                cut = first
            else:
                cut = model.boundary(letters(a, b), end=first, matn_after=before == "matn", edges=before == "matn")
            new = ["isnad"] * cut + ["matn"] * (first - cut) + parts[first:]
            st[f"hadith with an untagged opening before Sanadset's {before}, split by the isnad model"
               + (" (all isnad)" if cut == first else " (all matn)" if cut == 0 else "")] += 1
        for j, part in enumerate(new):
            r = rows_word[a + j]
            rows_word[a + j] = r[:7] + (part,) + r[8:]
    stats.setdefault("all", Counter())["isnad model: hadith trained on"] = model.hadith
    # a narrator's honorific right after the isnad (radiya Allahu 'anhu, umm al-mu'minin):
    # Sanadset mostly starts the matn with it; it belongs with the name
    for hi, a, b in spans:
        parts = [r[7] for r in rows_word[a:b]]
        new, moved = isp.join_honorifics(letters(a, b), parts)
        if moved:
            st = stats[rows_hadith[hi][1]]
            st["hadith whose narrator's honorific joined the isnad"] += 1
            st["words of honorifics joined to the isnad"] += moved
            for j, part in enumerate(new):
                if part != parts[j]:
                    rows_word[a + j] = rows_word[a + j][:7] + (part,) + rows_word[a + j][8:]
    return model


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
DROP TABLE IF EXISTS hadith_translation_text; DROP TABLE IF EXISTS hadith_translation_place;
DROP TABLE IF EXISTS hadith_paragraph;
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
    vol INTEGER, page INTEGER,
    margin_ar TEXT,                 -- a heading the print gives only in its notes (the OpenITI copy's title)
    seq INTEGER NOT NULL,           -- the chapter's place in the print's order (a heading the copy adds is
                                    -- numbered after the others: hadith_copy_tags, issue 101)
    PRIMARY KEY (collection, chapter_no));
CREATE TABLE hadith (key TEXT PRIMARY KEY,   -- bukhari:<printed number>, muslim:<order in the print>
    collection TEXT NOT NULL, seq INTEGER NOT NULL, book_no INTEGER NOT NULL, chapter_no INTEGER NOT NULL,
    vol INTEGER, page INTEGER,      -- where the hadith starts in the print
    text TEXT NOT NULL,             -- our text: print letters + witness vowels (+ your decisions)
    text_print TEXT NOT NULL,       -- the print's letters as digitised (markup removed)
    words INTEGER NOT NULL, words_vowelled INTEGER NOT NULL,
    has_isnad_split INTEGER NOT NULL);  -- 0 none, 1 Sanadset's tags, 2 by hadith_isnad_split (no tags)
CREATE TABLE hadith_ref (hadith_key TEXT NOT NULL, scheme TEXT NOT NULL, value TEXT NOT NULL,
    note TEXT);                     -- every numbering scheme; see the report for the list
CREATE TABLE hadith_word (hadith_key TEXT NOT NULL, position INTEGER NOT NULL,
    text TEXT NOT NULL,             -- vowelled word as displayed (no punctuation)
    text_print TEXT NOT NULL,       -- print letters
    pre TEXT NOT NULL, post TEXT NOT NULL,   -- punctuation around the word
    vowels_from TEXT NOT NULL CHECK (vowels_from IN ('sanadset', 'fawaz', 'none', 'review', 'shamela4', 'openiti')),
    part TEXT CHECK (part IN ('isnad', 'matn')),   -- NULL: unknown
    chain INTEGER NOT NULL,         -- isnad number within the hadith (0: none)
    narrator INTEGER NOT NULL,      -- narrator mention number within the hadith (0: not a name)
    PRIMARY KEY (hadith_key, position)) WITHOUT ROWID;
CREATE TABLE hadith_paragraph (hadith_key TEXT NOT NULL,   -- where the print starts a new line inside a
    position INTEGER NOT NULL,      -- hadith: the word that starts it (paragraphs.csv beside the copy;
    why TEXT NOT NULL,              -- hadith_paragraphs.py): Tirmidhi's gradings (issue 78)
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
-- where each English record was placed (placement.csv): same = the share of its Arabic record's words
-- found, in order, in the hadith (NULL: the record has no Arabic); under 0.5 the app shows a mark
CREATE TABLE hadith_translation_place (translation_id TEXT NOT NULL, hadith_key TEXT NOT NULL, seq INTEGER NOT NULL,
    sunnah_number TEXT NOT NULL, same REAL, PRIMARY KEY (translation_id, hadith_key, seq)) WITHOUT ROWID;
"""


class KeyMapError(SystemExit):
    """The hadith keys differ from the committed key map: nothing was written."""


def check_key_map(rows_hadith: list[tuple], rows_ref: list[tuple], path: Path, update: bool,
                  diff_report: Path) -> Counter:
    """Compare this run's keys with the committed map (hadith_keys.KEY_MAP). A difference
    stops the run before anything is written, with the keys and the columns that differ in
    diff_report (no text); --update-key-map writes the new map instead, once the
    differences have been seen and explained."""
    refs: dict[tuple[str, str], str] = {}
    for k, scheme, value, _ in rows_ref:
        if scheme in ("print_number", "abd_al_baqi"):
            refs.setdefault((k, scheme), value)
    new = {r[0]: hk.entry(r[0], r[5], r[6], refs.get((r[0], "print_number")), refs.get((r[0], "abd_al_baqi")), r[8])
           for r in rows_hadith}
    old = hk.read(path) if path.exists() else {}
    diffs = hk.compare(old, new)
    counts = hk.summary(diffs)
    diff_report.unlink(missing_ok=True)   # a list from an earlier run
    if diffs and not (update and not old):
        diff_report.parent.mkdir(parents=True, exist_ok=True)
        with diff_report.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["key", "differs"])
            w.writerows(diffs)
    if diffs and not update:
        for k, v in sorted(counts.items()):
            print(f"- {k}: {v:,}")
        raise KeyMapError(f"h01: {len(diffs):,} hadith keys differ from {path.name} (listed in {diff_report}); "
                          "nothing written. Explain them, then rerun with --update-key-map.")
    if update and (diffs or not path.exists()):
        hk.write(path, list(new.values()))
    return counts


# An English text whose Arabic record is less than half found in the hadith it goes with is
# shown with a mark (the user, 2026-12-23).
DOUBT = 0.5


def arabic_share(arabic: str, unit_letters: list[str]) -> tuple[float, float]:
    """How much of a source's Arabic and a print hadith is the same: the words (their letters)
    the two have in order, as a share of the shorter (a hadith wholly inside a longer record, or
    a record wholly inside a longer hadith, is 1), and as a share of the record (to break ties)."""
    a = [x for x in (chk.letters(w) for w in chk.tokens(arabic)) if x]
    if not a or not unit_letters:
        return 0.0, 0.0
    sm = difflib.SequenceMatcher(None, a, unit_letters, autojunk=False)
    same = sum(b.size for b in sm.get_matching_blocks())
    return same / min(len(a), len(unit_letters)), same / len(a)


def place_english(units: list[Unit], fz_ar: list[dict], fz_en: list[dict], fz_of: dict[int, list[dict]],
                  fz_best: dict[str, int], by_number: bool, st: Counter) -> dict[int, list[tuple[str, float | None]]]:
    """Each English record (fawazahmed0, by its own number) -> the print hadith it goes with, by
    the content of its Arabic record (the same number). Where the hadith's number is printed
    (Bukhari, the Sunan: sunnah.com's numbers are the print's), the record stays with it. Muslim's
    and Malik's records, placed by text: a record stays where its Arabic was placed if half of it is
    the same, else goes to the hadith near it where most is. A record not placed (its number not
    printed, its text not found) goes to the hadith where most of it is: of the one nearest by text
    (fz_best), the hadith before the previous record's and the three after. A record with no
    Arabic text follows the record before it. Every record with text is placed.
    Returns unit index -> [(number, share the same (arabic_share), rounded; None with no Arabic)],
    in the source's order; under DOUBT the app shows a mark."""
    ar = {chk.num_key(h["hadithnumber"]): h["text"] for h in fz_ar if h["text"].strip()}
    placed = {chk.num_key(h["hadithnumber"]): i for i, hs in fz_of.items() for h in hs}
    cache: dict[int, list[str]] = {}

    def share(text: str, i: int) -> tuple[float, float]:
        if i not in cache:
            cache[i] = [x for x in (chk.letters(w) for w in chk.tokens(units[i].text)) if x]
        return arabic_share(text, cache[i])

    out: dict[int, list[tuple[str, float | None]]] = defaultdict(list)
    prev = 0
    for e in fz_en:
        if not e["text"].strip():
            continue
        n = chk.num_key(e["hadithnumber"])
        text = ar.get(n)
        if text is None:
            out[prev].append((n, None))
            st["English: no Arabic record to place by; follows the record before (marked)"] += 1
            continue
        first = placed.get(n)
        best, best_s = first, share(text, first) if first is not None else (-1.0, -1.0)
        if first is None or (not by_number and best_s[0] < DOUBT):
            cands = [c for c in (fz_best.get(n),) if c is not None] + list(range(max(prev - 1, 0), prev + 4))
            if first is not None:
                cands += [first - 1, first + 1]
            for c in cands:
                if 0 <= c < len(units) and c != best:
                    s = share(text, c)
                    if s > best_s and (first is None or s[0] >= DOUBT):
                        best, best_s = c, s
        if first is None:
            st["English: placed by content (its Arabic was not placed)"] += 1
        elif best != first:
            st["English: placed by content in another hadith than its Arabic's"] += 1
        else:
            st["English: placed with its Arabic record"] += 1
        if best_s[0] < DOUBT:
            st["English: less than half the same as its hadith (marked)"] += 1
        out[best].append((n, round(best_s[0], 2)))
        prev = best
    return out


PRINT_SCHEMES = ("print_number", "abd_al_baqi", "print_vol_page")   # read from the print by hadith_db


def link_files(coll: str, rows: dict[str, list[tuple]], english: list[dict]) -> dict[str, str]:
    """What h01 decided for one collection, as the files of hadith_text.LINKS (by name), the
    English base copy ('english') and its placement ('placement')."""
    mine = lambda t, i=1: [r for r in rows[t] if r[i] == coll]  # noqa: E731
    keys = {r[0] for r in mine("hadith")}
    words = [r for r in rows["hadith_word"] if r[0] in keys]
    runs, cur = [], None
    for key, pos, _, _, _, _, _, part, chain, nar in words:
        val = (part, chain, nar)
        if cur and cur[0] == key and cur[2] == pos - 1 and cur[3] == val:
            cur[2] = pos
        else:
            cur = [key, pos, pos, val]
            runs.append(cur)
    out = {
        "books.csv": ht.csv_text(ht.LINKS["books.csv"], [r[1:] for r in mine("hadith_book", 0)]),
        "hadith.csv": ht.csv_text(ht.LINKS["hadith.csv"], [(r[0], r[3], r[11]) for r in mine("hadith")]),
        "chapters.csv": ht.csv_text(ht.LINKS["chapters.csv"], [(r[1], r[2]) for r in mine("hadith_chapter", 0)]),
        "refs.csv": ht.csv_text(ht.LINKS["refs.csv"], [r for r in rows["hadith_ref"]
                                                        if r[0] in keys and r[1] not in PRINT_SCHEMES]),
        "vowels.csv": ht.csv_text(ht.LINKS["vowels.csv"], [(k, p, t, src) for k, p, t, c, _, _, src, *_ in words
                                                            if (t, src) != (c, "none")]),
        "isnad.csv": ht.csv_text(ht.LINKS["isnad.csv"], [(k, a, b, *v) for k, a, b, v in runs
                                                          if v != (None, 0, 0)]),
        "placement": ht.csv_text(ht.PLACEMENT, [(r[1], r[2], r[3], r[4]) for r in rows["hadith_translation_place"]
                                                if r[1] in keys]),
        "english": ht.english_md([{"n": chk.num_key(h["hadithnumber"]),
                                   "arabic": chk.num_key(h["arabicnumber"]) if h.get("arabicnumber") is not None else "",
                                   "book": str((h.get("reference") or {}).get("book", "")),
                                   "in-book": str((h.get("reference") or {}).get("hadith", "")),
                                   "text": h["text"]} for h in english]),
    }
    return out


def write_text(coll: str, files: dict[str, str], root: Path, replace: bool, st: Counter,
               corrected: dict[str, set[str]]) -> None:
    """The files into data/text, once: a different file there stops the run (hadith_text.write_once).
    The English there may differ from its source where corrections.csv lists a record: it is kept."""
    tid = TRANSLATIONS[coll][0]
    for name, content in files.items():
        path = ht.english_path(coll, tid, root) if name == "english" else \
            ht.english_path(coll, tid, root).parent / "placement.csv" if name == "placement" else \
            ht.links_dir(coll, root) / name
        if name == "english" and path.exists() and not replace and ht.read(path) != content:
            ht.check_english(ht.read(path), content, corrected.get(tid, set()))
            st[f"data/text: {name} kept with its corrections"] += 1
            continue
        st[f"data/text: {name} {ht.write_once(path, content, replace)}"] += 1


def run(raw: Path, db: Path, review_csv: Path = REVIEW_CSV, report: Path = REPORT,
        key_map: Path | None = None, update_key_map: bool = False, text_dir: Path | None = None,
        replace: bool = False) -> int:
    """key_map: the committed map (default: hadith_keys.KEY_MAP for data/raw; the sample data
    in data/samples is not checked, as its keys are a few of the full set). text_dir: where the
    text and what h01 decides go (default: data/text/hadith for data/raw; for other data, a
    folder beside db, rewritten each run). The tables are then copied from it (hadith_db)."""
    full = raw.resolve() == common.RAW_DIR.resolve()
    if text_dir is None:
        text_dir = ht.HADITH_DIR if full else db.parent / "hadith-text"
    if not full:
        replace = True
    english: dict[str, list[dict]] = {}
    tagged: dict[str, str] = {}
    if key_map is None and full:
        key_map = hk.KEY_MAP
    stats: dict[str, Counter] = {}
    found: Counter = Counter()      # (collection, approved change) -> times (hadith_proof.check_counts)
    copy_changes = hp.read_changes(ht.CHANGES)
    corrected = ht.read_corrections(text_dir / "corrections.csv")
    review: list[dict] = []
    decisions = load_review(review_csv)
    sanad = load_sanadset_rows(raw, list(COLLECTIONS))
    sources: list[Path] = [raw / "hadith" / "sanadset" / "sanadset.csv"]
    rows_hadith, rows_ref, rows_word, rows_nar, rows_book, rows_chap, rows_tr = [], [], [], [], [], [], []
    rows_coll, rows_trmeta, rows_place = [], [], []
    spans: list[tuple[int, int, int]] = []   # per hadith: its row in rows_hadith, its words' rows

    for coll, cfg in COLLECTIONS.items():
        st = stats.setdefault(coll, Counter())
        ppath = raw / "hadith" / "openiti" / cfg["print"]
        fz_ar_path = raw / "hadith" / "fawazahmed0" / f"ara-{coll}.json"
        fz_en_path = raw / "hadith" / "fawazahmed0" / f"eng-{coll}.json"
        sources += [ppath, fz_ar_path, fz_en_path]
        if full:
            # the print text is the copy in data/text (every change to it a commit), proved
            # against the download
            copy = ht.print_path(coll)
            for k, v in hp.prove_copy(coll, ppath, copy, copy_changes, corrected.get(ht.PRINTS[coll], set())).items():
                st[f"copy in data/text: {k}"] = v
            sources.append(copy)
            ppath = copy
        ledger = hp.Ledger()
        outside: list[int] = []
        books, chapters, units = parse_print(coll, ppath, st, ledger, outside)
        if full:
            # the tags in data/text mark where this parse puts each hadith, chapter and book
            ht.check_parsed(coll, ppath, books, chapters, units, outside, ht.place_of(coll, keyed_by_number(coll)))
        else:
            tagged[coll] = ht.tag(ht.strip(ht.read(ppath)), books, chapters, units, outside,
                                  ht.place_of(coll, keyed_by_number(coll)))
        ledger.check(coll)
        st.update(ledger.counts())
        st["hadith units"] = len(units)
        fz_ar = json.loads(fz_ar_path.read_text(encoding="utf-8"))
        fz_en = json.loads(fz_en_path.read_text(encoding="utf-8"))
        english[coll] = fz_en["hadiths"]
        en_by_num = {chk.num_key(h["hadithnumber"]): h for h in fz_en["hadiths"]}
        fz_recs = [h for h in fz_ar["hadiths"] if h["text"].strip()]

        def ukey(u: Unit) -> str:
            return f"{coll}:{u.num}" if keyed_by_number(coll) else f"{coll}:{u.seq}"

        # ---- fawazahmed0 records -> print units
        fz_of: dict[int, list[dict]] = defaultdict(list)
        fz_best: dict[str, int] = {}     # Muslim, Malik: the unit each record's text is nearest, however near
        if keyed_by_number(coll):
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
                if i is not None:
                    fz_best[chk.num_key(fz_recs[int(n)]["hadithnumber"])] = i
        # ---- Books of Bukhari and the Sunan: sunnah.com's, whose hadith numbers are the
        # print's: each hadith goes to the book whose range holds its number. Bukhari's
        # digitisation has no kitab headings (its 50 other headings are empty part breaks):
        # the Arabic names come from JK000110's headings (bukhari_book_names). The Sunan
        # have their own divisions; a sunnah.com book takes the name of the one at its start.
        if keyed_by_number(coll):
            ranges = book_ranges(fz_ar["metadata"]["section_details"])
            # sunan: the print's divisions, by the number of their first hadith (before the
            # hadith move to sunnah.com's books)
            # (a division's first hadith is the first after its heading: a kitab heading
            # followed at once by an abwab heading starts at the same hadith, and comes first)
            divisions = []
            for b in books:
                n = next((int(u.num) for u in units if u.book_no >= b.book_no), None)
                if b.title and n is not None:
                    divisions.append((n, b.title))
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
            chapter_title = {c.chapter_no: c.title for c in chapters}
            if coll == "bukhari":
                names = bukhari_book_names(raw / "hadith" / "openiti" / BUKHARI_TITLES, units, ranges,
                                           chapter_title, st)
            else:
                names = division_book_names(divisions, units, ranges, chapter_title, st)
            # sunnah.com's book numbers = the print's kitab order
            # (Ibn Majah's introduction is sunnah.com's book 0: then there is no empty book 0)
            books = ([Book(0, None, "")] if all(k for _, _, k in ranges) else []) + \
                [Book(k, str(k), names.get(k, "")) for _, _, k in ranges]
            st["books: sunnah.com division" + (" (no kitab headings in the print)" if coll == "bukhari" else "")] = len(ranges)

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

        # the English: each record placed by its Arabic's content (place_english)
        en_place = place_english(units, fz_ar["hadiths"], fz_en["hadiths"], fz_of, fz_best, keyed_by_number(coll), st)

        # sunnah.com books: section of each unit by its fawaz records
        sections = fz_ar["metadata"].get("sections", {})
        unit_section: dict[int, Counter] = defaultdict(Counter)

        for i, u in enumerate(units):
            key = ukey(u)
            s_tok = [t for (_, txt) in sd_of.get(i, []) for t in tagged_tokens(txt)]
            f_tok = [t for h in fz_of.get(i, []) for t in h["text"].split()]
            words = build_words(u.text, s_tok, f_tok, key, coll, review, st)
            apply_decisions(words, key, decisions, st)
            for change, n in hp.prove_words(key, u.text, [(w.pre, w.text, w.post) for w in words],
                                            reviewed=any(w.source == "review" for w in words)).items():
                found[(coll, change)] += n
            text = " ".join((w.pre + w.text + w.post).strip() for w in words)
            vowelled = sum(1 for w in words if has_marks(w.text))
            rows_hadith.append((key, coll, u.seq, u.book_no, u.chapter_no, u.vol, u.page, text, u.text,
                                len(words), vowelled, int(bool(s_tok))))
            st["hadith with isnad split"] += bool(s_tok)
            if words and vowelled / len(words) < 0.9:
                review.append(review_row("few vowels", coll, key, None,
                                         detail=f"{vowelled}/{len(words)} words vowelled"))
                st["hadith with < 90% words vowelled"] += 1
            spans.append((len(rows_hadith) - 1, len(rows_word), len(rows_word) + len(words)))
            for w in words:
                rows_word.append((key, w.pos, w.text, w.core_print, w.pre, w.post, w.source,
                                  w.part, w.chain, w.narrator))
            # narrator mentions
            nar = mentions(key, words)
            rows_nar += nar
            st["narrator mentions"] += len(nar)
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
            for seq, (num, same) in enumerate(en_place.get(i, []), 1):
                rows_tr.append((tid, key, seq, num, en_by_num[num]["text"]))
                hp.prove_english(key, rows_tr[-1][4], en_by_num[num]["text"])
                rows_place.append((tid, key, seq, num, same))
            for (num, _) in sd_of.get(i, []):
                refs.append(("sanadset", num, None))
            rows_ref += [(key, a, b, c) for a, b, c in refs]
            if not fz_of.get(i):
                review.append(review_row("no sunnah.com match", coll, key, None,
                                         detail="no fawazahmed0 record placed here (numbering / boundary)"))
                st["hadith without a fawaz record"] += 1
            if keyed_by_number(coll) and fz_of.get(i):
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
        for k, c in enumerate(chapters, 1):
            rows_chap.append((coll, c.chapter_no, c.book_no, c.number, c.title, " ".join(c.intro), c.vol, c.page,
                              None, k))
        st["books (print)"] = sum(1 for b in books if b.title or b.number)
        st["chapters (print)"] = len(chapters)

        # numbering: printed numbers that are missing (Bukhari, the Sunan)
        if keyed_by_number(coll):
            have = {int(u.num) for u in units}
            for n in range(1, max(have) + 1):
                if n not in have:
                    review.append(review_row("number not printed", coll, f"{coll}:{n}", None,
                                             detail="number missing in the print digitisation; see hadith_print_check.md"))
                    st["printed numbers missing"] += 1

    for (coll, change), n in sorted(found.items()):
        stats[coll][f"proved: {change}"] = n
    if full:
        hp.check_counts(found)
    if key_map is not None:
        key_changes = check_key_map(rows_hadith, rows_ref, key_map, update_key_map,
                                    report.parent / "h01_key_map_diff.csv")
        stats.setdefault("all", Counter()).update({f"key map changes accepted ({k})": v
                                                   for k, v in key_changes.items()})
    else:
        stats.setdefault("all", Counter())["key map: not checked (not data/raw)"] = 1
    split_by_model(rows_hadith, rows_word, spans, stats)

    # ---- what h01 decided goes into data/text once; the tables are copied from there alone
    rows = {"hadith_collection": rows_coll, "hadith_book": rows_book, "hadith_chapter": rows_chap,
            "hadith": rows_hadith, "hadith_ref": rows_ref, "hadith_word": rows_word, "hadith_narrator": rows_nar,
            "hadith_translation": rows_trmeta, "hadith_translation_text": rows_tr,
            "hadith_translation_place": rows_place}
    for coll in COLLECTIONS:
        if coll not in english:
            continue
        if not full:
            ht.write_once(ht.print_path(coll, text_dir), tagged[coll], True)
        write_text(coll, link_files(coll, rows, english[coll]), text_dir, replace, stats[coll], corrected)
    if not full and not (text_dir / "corrections.csv").exists():
        ht.write_once(text_dir / "corrections.csv", ht.csv_text(ht.CORRECTION_COLUMNS, []), True)
    built = hdb.rows(sys.modules[__name__], text_dir)
    for t, mine in rows.items():
        if built[t] != mine:
            bad = next((i for i, (a, b) in enumerate(zip(built[t], mine)) if a != b), min(len(built[t]), len(mine)))
            raise hdb.DataError(f"h01: {t}: the tables copied from data/text differ from h01's (row {bad:,} of "
                                f"{len(mine):,}); nothing written.")
    hdb.write(sys.modules[__name__], db, built, hdb.sources(sys.modules[__name__], text_dir))
    rv = Counter()
    write_review(review_csv, review, decisions, rv)
    write_report(stats, rv, Counter(r["category"] for r in review), rows_ref, report)
    return 0


def write_report(stats: dict[str, Counter], rv: Counter, cats: Counter, rows_ref: list, report: Path = REPORT) -> None:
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
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", type=Path, default=common.CONTENT_DB, help="content database (default: the project's)")
    ap.add_argument("--update-key-map", action="store_true",
                    help="accept key changes: rewrite data/text/hadith-keys.csv (only once they are explained)")
    ap.add_argument("--replace", action="store_true",
                    help="replace what h01 wrote in data/text before when it now decides otherwise (the user's yes)")
    a = ap.parse_args()
    return run(common.RAW_DIR, a.db, update_key_map=a.update_key_map, replace=a.replace)


if __name__ == "__main__":
    sys.exit(main())
