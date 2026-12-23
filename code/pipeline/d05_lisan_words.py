"""d05 - where Lisan al-'Arab explains each word: for every (root, lemma) of our Quran and hadith
words, the place in the root's Lisan entry where Ibn Manzur takes up that word.

Lisan's entries are not cut into words as Lane's are. Ibn Manzur takes up a word in a clause of
its own: a noun first (often with wa- and the article), then a colon and its meaning
("wa-l-'ilmu: naqidu l-jahl"); a verb with its imperfect and verbal noun ("qama yaqumu qiyaman").
The same shapes also bring in quotations, so poetry, quoted hadith and words of saying are skipped.

The rules, tried in order on the occurrences of the lemma in the root's entries (its letters after
taking off wa-/fa-, bi-/li-/ka- and the article; its vowels not against the lemma's where both have
them); see place_of:
    head        the word opens a clause and a colon follows             (reliable: written)
    verb        a verb opens a clause and its ya- imperfect follows     (reliable: written)
    clause      the word opens a clause and a vowel agrees              (half right: counted only)
    first       the first occurrence where a vowel agrees               (half right: counted only)
    name        a head whose meaning names a person, place or thing     (v1.1; counted only, tried last)
The user's decision (2026-12-22), after two review samples: the app opens Lisan at the place for
the two reliable rules; for the rest it opens the whole entry and marks every occurrence of the
word as it shows it (a search on screen, decided by nothing here).

v1.1 (the user's yes, 2026-12-23; research in research/word-linking-2026-12-23/, fixes 4-5): four
rules that take wrong places away. Judged on samples weighted by use: 40 better, 3 worse, 42 the same.
    dagger      a lemma written with a dagger alif is read with an alif first (maalik, not malik); the
                reading without it only when that finds no reliable place
    name        a head whose meaning is a name: "ism" then a stop or a kind of thing named (a man, a
                poet, a horse, a place ...), "mawdi'" then a stop, bi- or fi, "asmaa'", "ismaan" or
                "laqab" (Bab: a place; Muslim: a name). Ism meaning "a noun" or "a term", and mawdi'
                meaning "the place of", are meanings, not names. Never for a proper noun (PN)
    root label  the record's first word, before its colon, is the root's label even when vowelled
    verb ending a noun is not placed at a form whose last letter has a fatha and no tanween (a perfect
                verb: sa'a "the measure" was placed at sa'a "bent"), unless the lemma itself ends in a
                vowel, it is an adverb or interrogative (LOC, T, INTG), it is built on a fatha or
                always accusative (FATHA_BUILT: 'inda, kayfa, subhana ...), or a genitive with the
                article follows (subhana llahi)
Quran words keep the rules of 1.0 (the user, 2026-12-23: these changes are not to touch the Quran's links): a
(root, lemma) the Quran uses is placed as 1.0 places it.

Usage (from the project root, after d04 and h01)
    python code/pipeline/d05_lisan_words.py [--check] [--replace]

Writes
    data/text/dictionaries/lisan-al-arab/dar-sadir-1414/words.csv   root_bw, lemma_ar, place,
        occurrence (the how-manieth time the word's text occurs in the record's text), word (the
        text there), rule; head and verb only; sorted by root, then lemma. A different file already
        there stops the script unless --replace (the user's yes). d04 copies and checks it.
    output/reports/d05_lisan_words.csv      every rule's place, with offset and weight (times the
                                            lemma is used in the Quran and hadith), for review
    output/reports/d05_lisan_words.md       counts by rule, weighted and not
    output/reports/d05_lisan_words_review.html  (review(), on request) a sample for the user
"""

from __future__ import annotations

import argparse
import csv
import io
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d01_lisan_import as d01  # noqa: E402
from common import CONTENT_DB, REPORTS_DIR, utf8_console  # noqa: E402
from word_forms import bare, normalized  # noqa: E402

SCRIPT = "d05_lisan_words.py"
VERSION = "1.1"
RELIABLE = ("head", "verb")
FIELDS = ["root_bw", "lemma_ar", "place", "occurrence", "word", "rule"]

TOKEN = re.compile("[\u0621-\u063A\u0641-\u0655\u0670\u0671]+")
SHORT = "\u064E\u064F\u0650\u0652"  # fatha, damma, kasra, sukun
SHADDA = "\u0651"
FI = "\u0641\u064A"  # fi (bare)
SAYING = {bare(w) for w in ("\u0642\u0627\u0644", "\u0642\u0648\u0644", "\u0642\u0648\u0644\u0647",
                            "\u0627\u0646\u0634\u062F", "\u0631\u0648\u0649")}  # qal, qawl, qawluhu, anshad, rawa
CLAUSE_END = set(".:\u060C\u061B\n")  # full stop, colon, Arabic comma and semicolon, line
DAGGER, ALIF, ARTICLE = "\u0670", "\u0627", "\u0627\u0644"
FATHA, KASRA, TA_MARBUTA = "\u064E", "\u0650", "\u0629"
# v1.1 verb ending: nouns built on a fatha or always accusative: 'inda, kayfa, ayna, tahta, fawqa, bayna, hina,
# thumma, ayyana, subhana, ma'a, amama, khalfa, wara'a, duna, wasta, qabla, ba'da
FATHA_BUILT = {bare(w) for w in (
    "\u0639\u0646\u062F", "\u0643\u064A\u0641", "\u0623\u064A\u0646", "\u062A\u062D\u062A", "\u0641\u0648\u0642",
    "\u0628\u064A\u0646", "\u062D\u064A\u0646", "\u062B\u0645", "\u0623\u064A\u0627\u0646",
    "\u0633\u0628\u062D\u0627\u0646", "\u0645\u0639", "\u0623\u0645\u0627\u0645", "\u062E\u0644\u0641",
    "\u0648\u0631\u0627\u0621", "\u062F\u0648\u0646", "\u0648\u0633\u0637", "\u0642\u0628\u0644", "\u0628\u0639\u062F")}
# v1.1 name: asmaa', ismaan, laqab always name; ism and mawdi' (mawadi') only as is_name says
NAME_ALWAYS = {bare(w) for w in ("\u0623\u0633\u0645\u0627\u0621", "\u0627\u0633\u0645\u0627\u0646", "\u0644\u0642\u0628")}
ISM, MAWDI, MAWADI = (bare(w) for w in ("\u0627\u0633\u0645", "\u0645\u0648\u0636\u0639", "\u0645\u0648\u0627\u0636\u0639"))
# what "ism" names: rajul, imra'a, sha'ir, faras, jabal, wad(i), maa', balad(a), qabila, mawdi', ramla, ard, bi'r,
# naqa, kalb, dhi'b, sanam, qarya, madina, nahr, abi, abu, 'alam, jariya, hayy, batn
NAME_NEXT = {bare(w) for w in (
    "\u0631\u062C\u0644", "\u0627\u0645\u0631\u0623\u0629", "\u0634\u0627\u0639\u0631", "\u0641\u0631\u0633",
    "\u062C\u0628\u0644", "\u0648\u0627\u062F", "\u0648\u0627\u062F\u064A", "\u0645\u0627\u0621", "\u0628\u0644\u062F",
    "\u0628\u0644\u062F\u0629", "\u0642\u0628\u064A\u0644\u0629", "\u0645\u0648\u0636\u0639", "\u0631\u0645\u0644\u0629",
    "\u0623\u0631\u0636", "\u0628\u0626\u0631", "\u0646\u0627\u0642\u0629", "\u0643\u0644\u0628", "\u0630\u0626\u0628",
    "\u0635\u0646\u0645", "\u0642\u0631\u064A\u0629", "\u0645\u062F\u064A\u0646\u0629", "\u0646\u0647\u0631",
    "\u0623\u0628\u064A", "\u0623\u0628\u0648", "\u0639\u0644\u0645", "\u062C\u0627\u0631\u064A\u0629",
    "\u062D\u064A", "\u0628\u0637\u0646")}
STOPS = set(".\u060C\u061B,;:\n")


def peel(word: str) -> list[str]:
    """[word] and the words left after taking off wa-/fa-, bi-/li-/ka- and the article, with vowels."""
    out = [word]
    b = bare(word)
    if len(b) > 3 and b[0] in "\u0648\u0641":
        out.append(_drop_letters(word, 1))
    for w in list(out):
        if len(bare(w)) > 3 and bare(w)[0] in "\u0628\u0644\u0643":
            out.append(_drop_letters(w, 1))
    for w in list(out):
        bw = bare(w)
        if len(bw) > 3 and (bw.startswith("\u0627\u0644") or bw.startswith("\u0644\u0644")):
            out.append(_drop_letters(w, 2))
    return out


def _drop_letters(word: str, n: int) -> str:
    """[word] without its first [n] letters and their marks."""
    letters = 0
    for i, ch in enumerate(word):
        if not _mark(ch):
            letters += 1
            if letters == n + 1:
                return word[i:]
    return ""


def _mark(ch: str) -> bool:
    return 0x064B <= ord(ch) <= 0x0655 or ch in "\u0670\u0640"


def _letters(word: str) -> list[tuple[str, str]]:
    """(letter, its marks) for each letter of the normalized word."""
    out: list[tuple[str, str]] = []
    for ch in normalized(word):
        if _mark(ch):
            if out:
                out[-1] = (out[-1][0], out[-1][1] + ch)
        else:
            out.append((ch, ""))
    return out


def vowels_agree(word: str, lemma: str) -> bool:
    """Whether [word] (prefixes taken off) may be [lemma]: the same letters, and where both mark a
    letter's vowel (the last letter's, the case ending, aside), the same vowel and shadda. A dagger
    alif is read both ways: as an alif, and left out."""
    return any(_agrees(word, v) for v in dict.fromkeys((lemma.replace(DAGGER, ""), lemma.replace(DAGGER, ALIF))))


def _agrees(word: str, lemma: str) -> bool:
    """vowels_agree for a lemma without a dagger alif."""
    a, b = _letters(word), _letters(lemma)
    if [bare(x) for x, _ in a] != [bare(x) for x, _ in b]:
        return False
    for i, ((_, ma), (_, mb)) in enumerate(zip(a, b)):
        if i == len(a) - 1:
            break
        va, vb = [c for c in ma if c in SHORT], [c for c in mb if c in SHORT]
        if va and vb and va != vb:
            return False
        if va and vb and (SHADDA in ma) != (SHADDA in mb):
            return False
    return True


def _before(text: str, start: int) -> str:
    """The last character before [start] that is not a space."""
    i = start - 1
    while i >= 0 and text[i] == " ":
        i -= 1
    return text[i] if i >= 0 else "\n"


def _after(text: str, end: int) -> str:
    i = end
    while i < len(text) and text[i] == " ":
        i += 1
    return text[i] if i < len(text) else "\n"


# Words that open a clause in which a word is explained: wa-amma, amma, fa-huwa, wa-huwa, fa-hiya, wa-hiya.
OPENERS = {bare(w) for w in ("\u0648\u0627\u0645\u0627", "\u0627\u0645\u0627", "\u0641\u0647\u0648", "\u0648\u0647\u0648",
                             "\u0641\u0647\u064A", "\u0648\u0647\u064A")}
HADITH_WORD = re.compile("\u062D\u062F\u064A\u062B\\S*\\s*:?\\s*$")  # hadith, bare, at a line's end
TANWIN = "\u064B\u064C\u064D"
WEAK = set("\u0627\u0648\u064A\u0621\u0623\u0625\u0622\u0624\u0626\u0649")


def quotations(text: str) -> list[tuple[int, int]]:
    """Spans of [text] that quote: a line of poetry (its half-lines joined by ' ... '); a line followed by
    a line that starts with a semicolon, comma, full stop or colon (a quotation set apart): all of it
    after a line ending in 'hadith', else from its last colon."""
    out = []
    lines = text.split("\n")
    at = 0
    for i, line in enumerate(lines):
        nxt = lines[i + 1].lstrip()[:1] if i + 1 < len(lines) else ""
        if " ... " in line:
            out.append((at, at + len(line)))
        elif nxt in ("\u061B", "\u060C", ".", ":"):
            prev = bare(lines[i - 1]) if i else ""
            c = line.rfind(":")
            out.append((at if HADITH_WORD.search(prev) or c < 0 else at + c + 1, at + len(line)))
        at += len(line) + 1
    return out


def _evidence(word: str, lemma: str) -> int:
    """How many letters (the last aside) carry the same short vowel in [word] and [lemma]."""
    a, b = _letters(word), _letters(lemma.replace("\u0670", "\u0627"))
    if len(a) != len(b):
        a, b = _letters(word), _letters(lemma.replace("\u0670", ""))
    n = 0
    for (_, ma), (_, mb) in list(zip(a, b))[:-1]:
        va, vb = [c for c in ma if c in SHORT], [c for c in mb if c in SHORT]
        if va and va == vb:
            n += 1
    return n


def _imperfect(token: str, root: str) -> bool:
    """Whether [token] may be an imperfect of [root] (its letters, spaced or not): ya-, after wa- or
    fa-, then the root's strong letters in order."""
    b = bare(token)
    if b[:1] in "\u0648\u0641" and len(b) > 3:
        b = b[1:]
    if b[:1] != "\u064A":  # Lisan cites a verb with its ya- imperfect; ta- would take in form V and VI
        return False
    strong = [c for c in bare(root.replace(" ", "")) if c not in WEAK]
    it = iter(b[1:])
    return bool(strong) and all(c in it for c in strong)


def usual_spelling(lemma: str) -> str:
    """The Quran's spelling of a lemma as the dictionaries write it: hamza on the line and alif as alif
    madda in the middle (qur'an), as hamza on alif and alif maqsura at the end (ra'a)."""
    w = normalized(lemma)
    w = re.sub("\u0621([\u064E]?)\u0627$", "\u0623\\1\u0649", w)
    return re.sub("\u0621\u064E?\u0627", "\u0622", w)


def is_name(text: str, colon: int) -> bool:
    """v1.1: the meaning after the colon at [colon] names a person, place or thing (see the docstring)."""
    after = TOKEN.search(text, colon + 1)
    if not after or text[colon + 1:after.start()].strip() != "":
        return False
    w = bare(after[0])
    if w in NAME_ALWAYS:
        return True
    if w not in (ISM, MAWDI, MAWADI):
        return False
    rest = text[after.end():after.end() + 3].lstrip(" ")
    if not rest or rest[0] in STOPS:
        return True
    nxt = TOKEN.search(text, after.end())
    if not nxt or text[after.end():nxt.start()].strip() != "":
        return False
    n = bare(nxt[0])
    return n in NAME_NEXT if w == ISM else (n.startswith("\u0628") or n == FI)


def perfect_like(form: str) -> bool:
    """v1.1: [form] looks like a perfect verb: no article, and its last letter, not a ta marbuta, has a
    fatha and no tanween."""
    if bare(form).startswith(ARTICLE):
        return False
    letters = _letters(form)
    if not letters:
        return False
    last, marks = letters[-1]
    return last != TA_MARBUTA and FATHA in marks and not any(c in TANWIN for c in marks)


def _genitive_next(text: str, toks: list, i: int) -> bool:
    """The next word, with the article, ends in a kasra (a construct: subhana llahi)."""
    if i + 1 >= len(toks) or text[toks[i].end():toks[i + 1].start()].strip() != "":
        return False
    nxt = toks[i + 1][0]
    if not bare(nxt).startswith(ARTICLE):
        return False
    letters = _letters(nxt)
    return bool(letters) and KASRA in letters[-1][1]


def choose(records: list[tuple[str, str]], lemma: str, pos: str = "", root_ar: str = "",
           fixes: bool = True) -> tuple[str, int, str, str] | None:
    """(place, offset, word, rule): the first of the root's [records] (place, text) that has a place for
    [lemma]. With the fixes (v1.1), a lemma with a dagger alif is read with an alif first; the reading
    without it is taken only when the first finds no reliable place."""
    def first(reading: str | None):
        for place, text in records:
            p = place_of(text, lemma, pos, root_ar, fixes, reading)
            if p:
                return (place, *p)
        return None
    if fixes and DAGGER in lemma:
        a = first("alif")
        if a and a[3] in RELIABLE:
            return a
        d = first("drop")
        if d and d[3] in RELIABLE:
            return d
        return a or d
    return first(None)


def place_of(text: str, lemma: str, pos: str = "", root_ar: str = "", fixes: bool = True,
             reading: str | None = None) -> tuple[int, str, str] | None:
    """(offset, word, rule) of the place in [text] where [lemma] (a verb when [pos] is 'V') is explained;
    None when it is not there. [fixes]: v1.1's rules (False: 1.0's, for the Quran's words). [reading]:
    the dagger alif read as an alif ('alif') or left out ('drop'); None: either. Rules, in order:
    (a verb tries 'verb' first, and its 'head' has the colon right after it or its run)
        head    the word opens a clause (after a full stop, colon, comma, line start, or wa-amma, fa-huwa
                and the like), alone, in a run of words joined by wa-, or with one word with the article
                after it, and a colon follows
        verb    a verb opening a clause, followed within four words by its imperfect (raja'a yarji'u)
        clause  the word opens a clause, and at least one vowel agrees
        first   the first occurrence with at least one vowel agreeing
        name    (v1.1) a head whose meaning is a name (is_name): tried after all the others
    Never: the entry's heading, poetry or a quotation, a word after 'fi', a word of saying followed by a
    colon (it brings in a quotation), a verb with the article or tanwin; with the fixes, a noun at a
    form that looks like a perfect verb (perfect_like; see the docstring for the exceptions)."""
    lemma = usual_spelling(lemma)
    if reading is None:
        target = {bare(lemma), bare(lemma.replace(DAGGER, ALIF))}
        agree, ev_lemma = (lambda p: vowels_agree(p, lemma)), lemma
    else:
        one = lemma.replace(DAGGER, ALIF if reading == "alif" else "")
        target = {bare(one)}
        agree, ev_lemma = (lambda p: _agrees(p, one)), (lemma.replace(DAGGER, "") if reading == "drop" else lemma)
    toks = list(TOKEN.finditer(text))
    quotes = quotations(text)
    saying = bool(target & SAYING)
    verb = pos == "V"
    end = _letters(lemma)[-1:]
    case_fixed = (not end or any(c in SHORT for c in end[0][1]) or pos in ("LOC", "T", "INTG")
                  or bool({bare(lemma), bare(lemma.replace(DAGGER, ALIF))} & FATHA_BUILT))
    found: dict[str, tuple[int, str]] = {}
    for i, m in enumerate(toks):
        w = m[0]
        if i == 0 and _after(text, m.end()) == ":" and (fixes or not any(_mark(c) for c in w)):
            continue  # the entry's heading, the root and a colon, names the root (1.0: only when bare)
        if any(a <= m.start() < b for a, b in quotes):
            continue
        forms = [p for p in peel(w) if bare(p) in target]
        if verb:
            # a verb: never with the article or tanwin; it may carry a pronoun (baya'ahu)
            forms = [p for p in forms if not bare(p).startswith("\u0627\u0644")] or [
                p[:-len(x)] for p in peel(w) for x in ("\u0647", "\u0647\u0627", "\u0647\u0645")
                if bare(p).endswith(bare(x)) and bare(p)[:-len(bare(x))] in target]
            if any(c in w for c in TANWIN) or any(
                    bare(p).startswith("\u0627\u0644") and bare(p)[2:] in target for p in peel(w)):
                continue
        forms = [p for p in forms if agree(p)]
        if fixes and not verb and not case_fixed and not _genitive_next(text, toks, i):
            forms = [p for p in forms if not perfect_like(p)]
        if not forms:
            continue
        prev = bare(toks[i - 1][0]) if i else ""
        colon_next = _after(text, m.end()) == ":"
        colon_two = i + 1 < len(toks) and _after(text, toks[i + 1].end()) == ":"
        if prev == FI or (saying and (colon_next or colon_two)) or (not saying and any(bare(p) in SAYING for p in peel(w))):
            continue
        # where the clause starts: back over a run joined by wa-, and over an opener (wa-amma, fa-huwa)
        k = i
        while k > 0 and k > i - 3 and bare(toks[k][0]).startswith("\u0648") \
                and text[toks[k - 1].end():toks[k].start()].strip() == "":
            k -= 1
        if k > 0 and bare(toks[k - 1][0]) in OPENERS and text[toks[k - 1].end():toks[k].start()].strip() == "":
            k -= 1
        clause = _before(text, toks[k].start()) in CLAUSE_END
        # a colon after the word, after a run joined by wa-, or after one word with the article
        j, colon = i, colon_next
        while not colon and j + 1 < len(toks) and j < i + 3 and bare(toks[j + 1][0]).startswith("\u0648") \
                and text[toks[j].end():toks[j + 1].start()].strip() == "":
            j += 1
            colon = _after(text, toks[j].end()) == ":"
        if not colon and not verb and i + 1 < len(toks) and bare(toks[i + 1][0]).startswith("\u0627\u0644") \
                and text[m.end():toks[i + 1].start()].strip() == "":
            colon = _after(text, toks[i + 1].end()) == ":"
        evidence = max(_evidence(p, ev_lemma) for p in forms)
        if clause and colon:
            rule = "head"
            c = text.find(":", m.end())
            if fixes and pos != "PN" and c >= 0 and is_name(text, c):
                rule = "name"
        elif verb and clause and root_ar and any(_imperfect(t[0], root_ar) for t in toks[i + 1:i + 5]):
            rule = "verb"
        elif clause and evidence:
            rule = "clause"
        elif evidence:
            rule = "first"
        else:
            continue
        found.setdefault(rule, (m.start(), w))
        if rule == ("verb" if verb else "head"):
            break
    for rule in (("verb", "head") if verb else ("head", "verb")) + ("clause", "first", "name"):
        if rule in found:
            return found[rule][0], found[rule][1], rule
    return None


def lemmas(con: sqlite3.Connection) -> tuple[Counter, dict, dict]:
    """(root_bw, lemma_ar) of every Quran and hadith stem with the times it is used; the part of
    speech each is used as most; each root's letters."""
    out: Counter = Counter()
    pos: dict = defaultdict(Counter)
    roots: dict = {}
    for r, l, p, n in con.execute(
            "SELECT m.root_bw, l.lemma_ar, m.pos, count(*) FROM morph m JOIN lemma l USING (lemma_bw) "
            "WHERE m.segment_type = 'STEM' AND m.root_bw IS NOT NULL GROUP BY 1, 2, 3"):
        out[(r, l)] += n
        pos[(r, l)][p] += n
    for r, ra in con.execute("SELECT root_bw, root_ar FROM root"):
        roots[r] = ra
    for r, l, p, ra, n in con.execute(
            "SELECT root_bw, lemma_ar, pos, max(root_ar), count(*) FROM hadith_morph WHERE segment_type = 'STEM' "
            "AND root_bw IS NOT NULL AND root_bw != '' AND lemma_ar IS NOT NULL AND lemma_ar != '' GROUP BY 1, 2, 3"):
        out[(r, l)] += n
        pos[(r, l)][p] += n
        roots.setdefault(r, ra or "")
    return out, {k: c.most_common(1)[0][0] for k, c in pos.items()}, roots


def quran_lemmas(con: sqlite3.Connection) -> set[tuple[str, str]]:
    """(root_bw, lemma_ar) of every Quran stem with a root: these keep the rules of 1.0."""
    return set(con.execute("SELECT DISTINCT m.root_bw, l.lemma_ar FROM morph m JOIN lemma l USING (lemma_bw) "
                           "WHERE m.segment_type = 'STEM' AND m.root_bw IS NOT NULL"))


def occurrence(text: str, offset: int, word: str) -> int:
    """Which occurrence of [word]'s text, counted from 1 and without overlaps, starts at [offset]."""
    return text[:offset].count(word) + 1


def csv_bytes(rows: list[dict]) -> bytes:
    out = io.StringIO()
    w = csv.DictWriter(out, FIELDS, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


def run(db: Path, reports: Path, folder: Path = d01.TEXT_DIR, check_only: bool = False,
        replace: bool = False) -> dict:
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        lem, pos, roots = lemmas(con)
        quran = quran_lemmas(con)
        entries: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for r, place, text in con.execute(
                "SELECT l.root_bw, l.place, r.text FROM lisan_root_link l JOIN lisan_record r USING (place) "
                "ORDER BY l.root_bw, l.rank"):
            entries[r].append((place, text))
    finally:
        con.close()
    rows = []
    st, wst = Counter(), Counter()
    for (root, lemma), n in sorted(lem.items()):
        if root not in entries:
            st["no entry"] += 1
            wst["no entry"] += n
            continue
        fixes = (root, lemma) not in quran
        hit = choose(entries[root], lemma, pos.get((root, lemma), ""), roots.get(root, ""), fixes)
        if hit:
            hit = (*hit, occurrence(dict(entries[root])[hit[0]], hit[1], hit[2]))
        rule = hit[3] if hit else "not found"
        st[rule] += 1
        wst[rule] += n
        if hit:
            rows.append({"root_bw": root, "lemma_ar": lemma, "place": hit[0], "offset": hit[1], "occurrence": hit[4],
                         "word": hit[2], "rule": hit[3], "weight": n})
    reports.mkdir(parents=True, exist_ok=True)
    with open(reports / "d05_lisan_words.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    path = folder / "words.csv"
    content = csv_bytes([r for r in rows if r["rule"] in RELIABLE])
    if path.exists() and path.read_bytes() == content:
        written = "unchanged"
    elif check_only:
        written = "not written (--check)"
    elif path.exists() and not replace:
        raise SystemExit(f"{path.name} differs from what this run would write: nothing written. "
                         "Run with --replace only after the user's yes.")
    else:
        path.write_bytes(content)
        written = "written"
    quran_n = sum(1 for k in lem if k in quran)
    total, wtotal = sum(st.values()), sum(wst.values())
    lines = [f"# {SCRIPT} v{VERSION}: where Lisan explains each word", "",
             f"words.csv: {written}, {sum(st[k] for k in RELIABLE):,} places (rules {', '.join(RELIABLE)}).",
             f"{quran_n:,} of the {total:,} lemmas are the Quran's: placed by the rules of 1.0.", "",
             "| rule | lemmas | % | uses in Quran and hadith | % |", "|---|---|---|---|---|"]
    for k in ("head", "verb", "clause", "first", "name", "not found", "no entry"):
        lines.append(f"| {k} | {st[k]:,} | {100 * st[k] / total:.1f} | {wst[k]:,} | {100 * wst[k] / wtotal:.1f} |")
    (reports / "d05_lisan_words.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"written": written, "lines": lines, "by_rule": dict(st), "weighted": dict(wst)}


def review(db: Path, reports: Path, quotas: dict[str, int], seed: int = 20261222) -> Path:
    """A page for the user: a sample of places, drawn by weight within each rule, each with the
    clause it is in and the next words; and a sample of lemmas not found."""
    import html
    rows = list(csv.DictReader(open(reports / "d05_lisan_words.csv", encoding="utf-8")))
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    texts = dict(con.execute("SELECT place, text FROM lisan_record"))
    lem = lemmas(con)[0]
    con.close()
    rnd = random.Random(seed)
    def draw(items, k, weight):
        keyed = sorted(items, key=lambda x: rnd.random() ** (1 / max(1, weight(x))), reverse=True)
        return keyed[:k]
    tag = re.compile("<[^<>]*>|\u00AB[0-9\u0660-\u0669]+\u00BB")
    out = ["<!DOCTYPE html><html><head><meta charset='utf-8'><title>Lisan word places: review sample</title>",
           "<style>body{font-family:sans-serif;max-width:900px;margin:auto;padding:16px;background:#fffbf0;color:#1c1b17}"
           ".item{border-top:1px solid #ccc;padding:10px 0}.ar{direction:rtl;font-size:22px;line-height:1.9;"
           "font-family:'Noto Naskh Arabic','Amiri',serif}.hl{background:#cfe9d8;border-radius:4px;padding:0 2px}"
           ".meta{font-size:14px;color:#555}.rule{font-weight:bold;color:#2e6b4f}</style></head><body>",
           "<h1>Where Lisan explains a word: review sample</h1>",
           "<p>For each word, the green word is where the app would open Lisan's entry. Please note the "
           "numbers that are wrong (the place is not where Ibn Manzur explains this word), and any that are "
           "right but could be better. The words are drawn in proportion to how often they are used in the "
           "Quran and hadith.</p>"]
    n = 0
    names = {"head": "word opening a clause, then a colon", "verb": "verb opening a clause, then its imperfect",
             "clause": "word opening a clause, a vowel agrees", "first": "first occurrence where a vowel agrees"}
    for rule, k in quotas.items():
        if rule == "not found":
            continue
        out.append(f"<h2>{html.escape(names[rule])}</h2>")
        for r in draw([x for x in rows if x["rule"] == rule], k, lambda x: int(x["weight"])):
            n += 1
            t, off = texts[r["place"]], int(r["offset"])
            start = max(t.rfind(c, 0, off) for c in ".\n:\u061B") + 1
            start = max(start, off - 300)
            end = min(len(t), off + len(r["word"]) + 220)
            seg = lambda a, b: html.escape(tag.sub("", t[a:b]))
            out.append(f"<div class='item'><div class='meta'><b>{n}.</b> <span class='ar'>{html.escape(r['lemma_ar'])}</span>"
                       f" &nbsp;root {html.escape(r['root_bw'])} &middot; used {int(r['weight']):,} times &middot; "
                       f"entry {html.escape(r['place'])} &middot; <span class='rule'>{rule}</span></div>"
                       f"<div class='ar'>{seg(start, off)}<span class='hl'>{seg(off, off + len(r['word']))}</span>"
                       f"{seg(off + len(r['word']), end)}&hellip;</div></div>")
    found = {(x["root_bw"], x["lemma_ar"]) for x in rows}
    missing = [(k, v) for k, v in lem.items() if k not in found]
    if quotas.get("not found"):
        out.append("<h2>Not found in the root's entry (the app opens the whole entry)</h2><ul>")
        for (root, lemma), w in draw(missing, quotas["not found"], lambda x: x[1]):
            n += 1
            out.append(f"<li><b>{n}.</b> <span class='ar'>{html.escape(lemma)}</span> &nbsp;root {html.escape(root)}"
                       f" &middot; used {w:,} times</li>")
        out.append("</ul>")
    out.append("</body></html>")
    path = reports / "d05_lisan_words_review.html"
    path.write_text("\n".join(out), encoding="utf-8")
    return path


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="everything but writing words.csv")
    ap.add_argument("--replace", action="store_true", help="overwrite a different words.csv (user's yes)")
    args = ap.parse_args()
    r = run(CONTENT_DB, REPORTS_DIR, check_only=args.check, replace=args.replace)
    print("\n".join(r["lines"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
