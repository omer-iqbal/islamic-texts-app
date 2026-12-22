"""07 - Link Quran roots and words to Lane (plan section 5.1, script 07).

QAC (the Quranic Arabic Corpus) and Lane's Lexicon (Perseus TEI) spell root
keys differently, so an exact key match links only 78% of the Quran's words
that have a root. This script links every QAC root to its Lane entry by
Lane's own spelling rules, tried in this order:

    1 lane_spelling / exact
        Lane writes a non-initial hamza as A^ (QAC: A) and a final weak y as
        Y (QAC: y). That conversion is tried first, then the key as it is,
        then the shortened forms Lane uses for doubled roots: a doubled last
        letter is written once (mnn -> mn) and a reduplicated root by its
        two letters (zlzl -> zl). Every Lane entry under the first key found
        is linked (Lane sometimes has two entries for one key).
    2 weak_variant
        w/y and a final hamza written as a weak letter, or a final weak
        letter dropped (ydy -> yd). Used only when exactly one Lane entry is
        found; more than one is reported, not linked. Passages headed by the
        bare root (rule 3) are linked as well, in case the variant is another
        root whose entry lacks the word.
    3 bare_root_passage
        No entry, but a passage (headword sub-entry) whose headword is the
        bare root: the source files a few roots inside a neighbouring entry
        (jhl inside jhD). The link points to that passage.

Lane's keys are compared after removing vowel marks the source left in a
few keys (mlA^a) and writing its apostrophe hamza as A^ (mrA', also after
an alif). data/overrides/lane_entry_roots.csv gives the roots of entries the
source files under a wrong key (dwrd for dwr; Hd for jHd; dbx, which also
holds the dbr article); a row whose source key no longer matches stops the
run.

Step 2 links each word stem (QAC STEM segment with a root) to the passage
(headword sub-entry) of its linked Lane entries that explains it, first rule
that finds one:

    verb_headword         verbs QAC gives no form (taEa`laY`, tatajaAfaY`,
                          Form VI; talah~aY`, Form V; HaSoHaSa, R. Q. 1):
                          first a derived-form passage headed by both the
                          lemma and the word as written, or by their letters
                          with no vowel contradicting (Lane leaves most of
                          those headwords unvowelled), each as it is or
                          without the imperfect prefix before a Form V or VI
                          ta- (ta-tajaAfaY`). Both, because QAC files Form I
                          words under taEa`laY` (taEolu, Eala), and a Form I
                          imperfect as written (ta>okulu, >aEolamu) has the
                          letters of an unvowelled Form V or IV headword. Not
                          a word with a wasl alif (the Form I imperative
                          {gosilu has the letters of the Form IV Agsl)
    verb_form             verbs: the passage for the verb's form (I..XII)
    verb_headword         verbs: a passage headed by the verb itself, not
                          by a noun (aHalla is not the adjective aHallu)
    verb_form (again)     Form I verbs: the entry's first passage when Lane
                          gives it no form number and it is not a noun
    headword              others: a passage headed by the word's lemma (or,
                          for a sound plural lemma, its singular: -uwn, -iyn,
                          -aAt, and -uwA, the construct plural QAC gives as
                          the lemma of naAkisuwA); noun
                          passages before verb passages, and a numbered
                          (verb form) passage only when Lane heads it by a
                          noun. Where several passages match, a final
                          shadda decides (rabb, not rab), then the lemma's
                          exact form, then noun passages (na'am, cattle,
                          before the particle na'am)
    listed_in_text        others: a passage that gives the lemma, exactly,
                          after "pl." (or dual, fem., n. un., coll.; not
                          "pl. of", which names the singular): a broken
                          plural in its singular's passage (arhaam, wombs,
                          in rahim). The long-a-collapsed headword comes
                          after it, and forgives a long a missing from
                          Lane's headword only where Lane leaves that letter
                          unvowelled (Perseus drops ilah's small alif); a
                          short a, kasra, damma or sukun there is another
                          word (arham, most merciful; qiyma, price). A long
                          a only Lane writes is forgiven only as a small
                          alif (Allah), not a full alif (alaaqa)
    participle_verb_form  participles and verbal nouns: their verb form; a
                          broken plural participle (rawaasi) first goes to
                          the noun passage that mentions it (raasin). When
                          QAC does not mark the word plural or dual, this
                          comes before listed_in_text (shiqaaq, Form III,
                          is not the plural of shuqqa)
    headword_letters      a passage headed by the lemma's letters where one
                          side leaves a vowel out but neither writes another
                          (weaker: the app says so)
    in_passage_text       the passage whose text mentions the word, e.g. a
                          plural inside its singular's passage; mentions
                          after "pl." first (the app says so). Not a verb
                          form passage for a particle (kayfa)

Before all of these, data/overrides/lane_word_overrides.csv decides for the
lemmas it lists (QAC lemma and part of speech): the passages it names, in
order (rule "override"), or none, so the app shows the whole entry (maa',
water: Lane's mwh article has only its verb passages). A row with word keys
decides for those words only, before a row for the whole lemma (jin~ap: the
jinn of al-jinnati wa-l-naas, not the madness of bihi jinnatun). A row may
name a sense of its first passage (A2), stored with the link: where the
app should open the passage.

When the hits come from two Lane entries under one key, only the entry with
more passages (Lane's main article) is kept. QAC gives "sons" the lemma
bunayy, Lane's diminutive; its plural stems are compared as ibn. Two words
Hafs reads with a waw for the hamza (huzuwan, kufuwan) are compared as Lane
writes them, huzu'un and kufu'un (HAFS_WAW_LEMMA, dictionary_spelling(), used
by 09 and h02 too).

Step 3 resolves Lane's cross-references ("see the next paragraph", "see 1",
"see [word]", each also "in art. [root]") to the passages they point to,
so the app can show a referenced passage next to the one that cites it:

    next / previous   the next or preceding passage of the entry ("the next
                      paragraph", "what next follows"; "the next preceding
                      paragraph", "what next precedes")
    form              the passage for verb form N ("see 4")
    word              a passage headed by that word (nearest one if several)
    *_art             the same in another root's entry ("in art. [root]")
A reference to the passage itself, or that finds nothing, is not stored.

Headwords and lemmas are compared after writing the Quran's spellings the
way Lane does: small alif and Uthmani waw/ya with small alif as a long a
(not a waw with its own fatha: rawaasi), a final -i also without its ya
(Lane's indefinite rawaasin), hamza without its seat (also on a tatweel,
Uthmani kursi), alif madda as hamza + a but the Quran's madd sign before a
hamza or a doubled letter as a plain long a, alif maqsura as ya, tanween
before a final alif as fatha (Lane's hudFY), no vowel on a wasl alif (Lane's
Aisom), no definite article, no doubled first letter (from the article), no
case ending (also after a hamza mark, where Unicode puts the vowel first).
See code/docs/lane-linking-review.md for the measured effect of each rule.

Reads (content.sqlite, built by 03 and 05)
    root(root_bw, root_ar)                     QAC roots
    word_root(word_id, root, source, ...)      QAC rows only, for word counts
    dict_entry_root(entry_id, root_bw, root_ar, is_quasi)
    dict_segment(id, entry_id, seq, itype, headword_bw, headword_ar, body_html)
    morph(word_id, segment_no, segment_type, pos, form_ar, features, lemma_bw, root_bw)
    lemma(lemma_bw, lemma_ar)
and data/overrides/lane_entry_roots.csv (reviewed roots of misfiled entries),
    data/overrides/lane_word_overrides.csv (reviewed passages of some lemmas)

Checks (any failure: exit code 1, nothing written)
    inputs    all tables present and not empty
    keys      QAC root keys use only Buckwalter consonants
    letters   for rule 1 links, the Arabic letters of the QAC root and of the
              Lane entry's root agree once hamza seats, alif maqsura and
              doubled letters are normalised (an independent check of the
              spelling rules)
    lemmas    every stem's lemma is in the lemma table
    overrides each word override names a lemma and part of speech the Quran
              has (and, for a word row, a word with that lemma), passages of
              an entry linked to that lemma's root, and a sense its first
              passage has

Writes (data/text/dictionaries/lane/perseus/, dict_text.py: roots.csv, words.csv, refs.csv, the
tables' rows; words.csv names a word by its location s:a:w. A different file already there stops the
run unless --replace, the user's yes. Then the same rows into the tables, which lane_salmone_db.py
rebuilds from those files alone.)
    lane_root_link(root_bw, entry_id, segment_id, rule, lane_key)
        one row per linked (QAC root, Lane entry); segment_id is set only
        for bare_root_passage links
    lane_word_link(word_id, segment_no, segment_id, rule, rank, sense)
                                               (the word's key s:a:w in reports and overrides)
        one row per (word stem, passage); rank orders several passages;
        sense is Lane's sense label (A2) where the app should open the
        passage, from a word override; NULL: its start
    lane_passage_ref(segment_id, ref_segment_id, kind, label, ord)
        one row per resolved cross-reference; label is the form number or
        the Arabic word as Lane wrote it; ord is its order in the passage

Reports
    output/reports/07_lane_links.md    counts and keys only (no text)

Usage (from the project root, after 03, 05, 06 and lane_salmone_db.py)
    python code/pipeline/07_lane_links.py [--replace]
    python code/pipeline/07_lane_links.py --samples
"""

from __future__ import annotations

import csv
import html
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import dict_text as dt  # noqa: E402
from arabic import BUCKWALTER  # noqa: E402

SCRIPT = "07_lane_links.py"
VERSION = "1.11"
ENTRY_ROOTS_FILE = common.OVERRIDES_DIR / "lane_entry_roots.csv"
WORD_OVERRIDES_FILE = common.OVERRIDES_DIR / "lane_word_overrides.csv"

QAC_CONSONANTS = set("$*ADEHSTZbdfghjklmnqrstvwxyz")
HAMZA_SEATS = re.compile("[\u0621\u0622\u0623\u0624\u0625\u0626\u0627]")  # QAC writes hamza as alif
MARKS = re.compile("[\u064B-\u0652\u0670]")


# ---- spelling rules ---------------------------------------------------------

def lane_key(key: str) -> str:
    """A Lane root key as compared: no vowel marks, apostrophe hamza as A^
    (also after an alif, which then is the hamza's seat: mrA' -> mrA^)."""
    return re.sub("[aiuoFNK~]", "", re.sub("A?'", "A^", key))


def lane_root_ar(key: str) -> str:
    """Arabic letters of a Lane root key (Perseus Buckwalter; A^ alif with hamza)."""
    return "".join("\u0623" if c == "^" else chr(BUCKWALTER[c]) for c in key.replace("A^", "^"))


def converted(root: str) -> str:
    """QAC key in Lane's letters: non-initial hamza A^, final weak y as Y."""
    s = root[0] + "".join("A^" if c == "A" else c for c in root[1:])
    return s[:-1] + "Y" if s.endswith("y") else s


def shortened(root: str) -> str | None:
    """Lane's key for a doubled or reduplicated root, or None."""
    if len(root) == 4 and root[:2] == root[2:]:
        return root[:2]
    if len(root) >= 3 and root[-1] == root[-2]:
        return root[:-1]
    return None


def candidates(root: str) -> list[str]:
    """Keys for rule 1, strongest first."""
    out = [converted(root), root]
    short = shortened(root)
    if short:
        out.append(converted(short))
    return list(dict.fromkeys(out))


def weak_variants(key: str) -> set[str]:
    """Rule 2: w/y swaps, final hamza as a weak letter, final weak letter dropped."""
    out = set()
    if key.endswith("Y"):
        out |= {key[:-1] + "y", key[:-1] + "w", key[:-1]}
    if key.endswith("w"):
        out |= {key[:-1] + "Y", key[:-1]}
    if key.endswith("A^"):
        out |= {key[:-2] + "w", key[:-2] + "Y", key[:-2] + "y"}
    for i, c in enumerate(key[1:-1], 1):
        if c in "wy":
            out.add(key[:i] + ("y" if c == "w" else "w") + key[i + 1:])
    if key.startswith("A"):
        out.add("A^" + key[1:])
    return out - {key}


def letters(root_ar: str) -> str:
    """Arabic root letters for the agreement check."""
    a = MARKS.sub("", root_ar or "")
    a = HAMZA_SEATS.sub("\u0621", a).replace("\u0649", "\u064A")
    if len(a) == 4 and a[:2] == a[2:]:
        a = a[:2]
    if len(a) >= 3 and a[-1] == a[-2]:
        a = a[:-1]
    return a


# ---- linking ----------------------------------------------------------------

@dataclass
class Result:
    links: list[tuple] = field(default_factory=list)        # (root_bw, entry_id, segment_id, rule, lane_key)
    rule_of: dict[str, str] = field(default_factory=dict)   # root -> rule, linked roots only
    ambiguous: dict[str, int] = field(default_factory=dict)  # root -> entries found by rule 2
    unlinked: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)


def link(roots: dict[str, str], lane: dict[str, set[int]], lane_ar: dict[int, set[str]],
         heads: dict[str, set[tuple[int, int]]]) -> Result:
    res = Result()
    bad_keys = sorted(r for r in roots if not r or set(r) - QAC_CONSONANTS)
    if bad_keys:
        res.errors.append(f"keys: {len(bad_keys)} QAC root keys with unexpected characters: {bad_keys[:10]}")
    disagree = []
    for root in sorted(roots):
        key = next((k for k in candidates(root) if k in lane), None)
        if key is not None:
            rule = "exact" if key == root else "lane_spelling"
            for e in sorted(lane[key]):
                res.links.append((root, e, None, rule, key))
            if not any(letters(a) == letters(roots[root]) for e in lane[key] for a in lane_ar[e]):
                disagree.append(root)
            res.rule_of[root] = rule
            continue
        found = {(v, e) for k in candidates(root) for v in weak_variants(k) if v in lane for e in lane[v]}
        entries = {e for _, e in found}
        passages = {p for k in candidates(root) for p in heads.get(k, ())}
        if len(entries) == 1:
            v, e = min(found)
            res.links.append((root, e, None, "weak_variant", v))
            # the root's own passages too, when the source files them elsewhere: the
            # weak variant may be another root (dwr -> dyr) whose entry lacks the word
            for e2, s2 in sorted(passages):
                res.links.append((root, e2, s2, "bare_root_passage", root))
            res.rule_of[root] = "weak_variant"
            continue
        if entries:
            res.ambiguous[root] = len(entries)
            continue
        if passages:
            for e, s in sorted(passages):
                res.links.append((root, e, s, "bare_root_passage", root))
            res.rule_of[root] = "bare_root_passage"
            continue
        res.unlinked.append(root)
    if disagree:
        res.errors.append(f"letters: {len(disagree)} rule-1 links whose Arabic root letters differ: {disagree[:10]}")
    if not res.errors:
        res.checks += ["keys: QAC root keys use only Buckwalter consonants",
                       "letters: every rule-1 link agrees with the Lane entry's Arabic root letters"]
    return res


# ---- step 2: word stem -> passage ------------------------------------------

ROMAN = {"II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6", "VII": "7", "VIII": "8",
         "IX": "9", "X": "10", "XI": "11", "XII": "12"}
WORD_RULES = ("verb_form", "verb_headword", "headword", "listed_in_text", "participle_verb_form",
              "headword_letters")
M = "[\u064B-\u0652]*"  # vowel marks after a letter
# QAC lemmas whose plural Lane explains under another word: QAC gives "sons" (banuuna,
# banii) the lemma bunayy, which Lane heads as the diminutive (my little son)
QAC_PLURAL_LEMMA = {"bunaY~": "{bon"}
# Hafs reads two words with a waw where the hamza was (huzuwan, kufuwan); QAC's lemma keeps
# the waw, but Lane and Salmone write the hamza (huzu'un, kufu'un), as the hadith do
HAFS_WAW_LEMMA = {"huzuw": "\u0647\u064F\u0632\u064F\u0624",
                  "kufuw": "\u0643\u064F\u0641\u064F\u0624"}


def dictionary_spelling(lemma_bw: str, lemma_ar: str | None) -> str | None:
    """A lemma as the dictionaries spell it: huzuw as huzu'."""
    return HAFS_WAW_LEMMA.get(lemma_bw, lemma_ar)


def plural_or_dual(features: list[str]) -> bool:
    """QAC marks the word plural or dual (MP, FP, P, MD, FD, 3MD, ...)."""
    return any(re.fullmatch("[123]?[MF]?[PD]", f) for f in features)
HAMZA_SEAT = "(?:\u0621|[\u0627\u0648\u064A\u0649][\u064B-\u0652]*[\u0654\u0655])"


def headword_form(s: str, collapse_long_a: bool = False, keep_sukun: bool = False,
                  keep_final_shadda: bool = False) -> str:
    """A lemma or headword in one spelling, for comparison (see the docstring).
    Long a is kept apart from short a unless collapse_long_a (a fallback:
    Lane writes the long a of some words, such as Allah, that QAC leaves out).
    keep_sukun and keep_final_shadda give the sharper forms that the letters
    rule and the ranking of rabb before rab compare."""
    s = unicodedata.normalize("NFD", s or "").strip()
    # hamza: on a tatweel (Uthmani kursi) a bare hamza with its own vowel; on any seat
    # (alif, waw, ya) also a bare hamza, so Uthmani and Lane seats compare equal
    s = re.sub("\u0640([\u064B-\u0652]*)[\u0654\u0655]", "\u0621\\1", s)
    s = re.sub("[\u0627\u0648\u064A\u0649]([\u064B-\u0652]*)[\u0654\u0655]", "\u0621\\1", s)
    s = re.sub("[\u0640\u06D6-\u06ED]", "", s).replace("\u0671", "\u0627")
    # the Quran's madd sign inside a word before a hamza or a doubled letter only marks length
    s = re.sub("(?<=.)\u0627\u0653(?=" + M + "(?:" + HAMZA_SEAT + "|.[\u064B-\u0650]*\u0651))", "\u0627", s)
    s = s.replace("\u0627\u0653", "\u0621\u064E\u0627")          # alif madda: hamza, fatha, alif
    s = re.sub("\u0653" if keep_sukun else "[\u0652\u0653]", "", s)   # sukun: written or not
    s = re.sub("^\u0627" + M + "\u0644\u0652?(?=." + M + ".)", "", s)   # definite article
    # Uthmani waw + small alif: long a (salaat); not a waw with its own fatha (rawaasi)
    s = re.sub("\u0648(?![\u064B-\u0652]*\u064E)(" + M + ")\u0670", "\\1\u064E\u0627", s)
    s = re.sub("\u0649(" + M + ")\u0670", "\u0649\\1", s)
    s = s.replace("\u0670", "\u064E\u0627")                          # small alif: long a
    s = unicodedata.normalize("NFD", unicodedata.normalize("NFC", s))
    s = re.sub("\u064E+", "\u064E", s).replace("\u0627\u0627", "\u0627")
    if collapse_long_a:
        s = re.sub("\u064E(\u0651?)\u0627", "\u064E\\1", s)
    s = re.sub("^\u0627[\u064E\u064F\u0650](?=[^\u064B-\u0655])", "\u0627", s)  # Lane's vowel on a wasl alif (Aisom)
    s = re.sub("^(." + M + ")\u0651", "\\1", s)                         # no doubled first letter
    s = re.sub("\u064B(?=[\u0627\u0649]$)", "\u064E", s)               # -an before a final alif (hudFY, EaSFA)
    # NFD puts a vowel before a hamza mark: strip a case ending across it
    s = re.sub("[\u064B-\u0650\u0652]+([\u0654\u0655])$", "\\1", s)
    if not keep_final_shadda:
        s = re.sub("\u0651([\u0654\u0655])$", "\\1", s)
    s = s.replace("\u0649", "\u064A")                                  # Lane's final Y for ya (EarabiY~)
    if keep_final_shadda:   # NFD puts the shadda after the case ending: strip the ending before it
        s = re.sub("[\u064B-\u0650\u0652]+(\u0651)$", "\\1", s)
    else:
        s = re.sub("\u0651$", "", s)
    return re.sub("[\u064B-\u0650\u0652]+$", "", s)                  # case ending, tanween


def _groups(s: str) -> list[list[str]]:
    """[letter, marks] per letter."""
    out: list[list[str]] = []
    for c in s:
        if "\u064B" <= c <= "\u0652" and out:
            out[-1][1] += c
        else:
            out.append([c, ""])
    return out


def _implicit(groups: list[list[str]]) -> list[list[str]]:
    """A long vowel letter (ya after kasra, waw after damma) carries an unwritten sukun."""
    for i in range(1, len(groups)):
        c, mk = groups[i]
        prev = groups[i - 1][1]
        if not mk and ((c in "\u064A\u0649" and "\u0650" in prev) or (c == "\u0648" and "\u064F" in prev)):
            groups[i][1] = "\u0652"
    return groups


def long_a_ok(la_m: str, p: "Passage") -> bool:
    """The long-a-collapsed match (la_m: the lemma with sukun kept) forgives a
    long a that the Quran writes and Lane's headword does not, only where Lane
    writes no mark at all on that letter (Perseus drops the small alif of ilah;
    a sukun, written or implied on a long vowel letter, counts as a mark); a
    short a, a kasra or a damma there is another word: arhaam (wombs) is not
    arham (most merciful), qiyaama not qiyma. A long a only Lane writes is
    forgiven only when Lane writes it as a small alif (All~`hu), which QAC's
    lemma leaves out; not a full alif (EalaAqapN is not Ealaqap)."""
    def split(s: str) -> tuple[str, dict[int, str], set[int]]:
        letters, marks, long_at = "", {}, set()
        for c, mk in _implicit(_groups(s)):
            if c == "\u0627" and letters and "\u064E" in marks.get(len(letters) - 1, ""):
                long_at.add(len(letters) - 1)
                continue
            marks[len(letters)] = mk
            letters += c
        return letters, marks, long_at
    q_letters, _, q_long = split(la_m)
    for h in p.marked_heads:
        h_letters, h_marks, h_long = split(h)
        if h_letters != q_letters:
            continue
        if all(i in h_long or not h_marks.get(i) for i in q_long) and (not (h_long - q_long) or "`" in p.bw):
            return True
    return False


def _marked_groups(s: str) -> list[list[str]]:
    """[letter, marks] per letter, long a collapsed, implied sukun added."""
    out: list[list[str]] = []
    for c in re.sub("\u064E(\u0651?)\u0627", "\u064E\\1", s):
        if "\u064B" <= c <= "\u0652" and out:
            out[-1][1] += c
        else:
            out.append([c, ""])
    return _implicit(out)


def compatible(la_m: str, h_m: str) -> bool:
    """For headword_letters: the same letters (long a collapsed) and no letter
    vowelled differently on both sides. One side may leave a mark out (Perseus
    drops some), but not write another (hudFY is not hadoYN)."""
    a, b = _marked_groups(la_m), _marked_groups(h_m)
    if [c for c, _ in a] != [c for c, _ in b]:
        return False
    return all(not x or not y or set(x) == set(y) for (_, x), (_, y) in zip(a, b))


def same_letters(la_m: str, h_m: str) -> bool:
    """For a verb QAC gives no form: the same letters, long a included, and no
    letter vowelled differently on both sides (Lane writes most derived-form
    headwords without vowels: tjAfY)."""
    a, b = _implicit(_groups(la_m)), _implicit(_groups(h_m))
    if [c for c, _ in a] != [c for c, _ in b]:
        return False
    return all(not x or not y or set(x) == set(y) for (_, x), (_, y) in zip(a, b))


# the imperfect prefix before a Form V or VI ta- (ta-tajaAfaY`, ya-tazak~aY`)
IMPF_BEFORE_TA = re.compile("^[\u064A\u062A\u0646\u0623][\u064E\u064F](?=\u062A\u064E)")


def noun_head(p: "Passage") -> bool:
    """Lane heads a noun passage with tanween (kitaabN), a diptote's -u (A^aHal~u) or the article."""
    first = p.bw.split(" ")[0] if p.bw else ""
    return bool(re.search(r"[NKFu]~?$|^Al", first))


def manqus(form: str, lemma_ar: str) -> set[str]:
    """A noun ending in -i (rawaasi): Lane writes it indefinite, without the ya
    (rawaasin). Not -iyy (nabiyy), whose final shadda headword_form drops."""
    tail = unicodedata.normalize("NFD", lemma_ar)[-4:]
    return {form[:-2]} if re.search("\u0650[\u0649\u064A]$", form) and "\u0651" not in tail else set()


def broken_plural(st: "Stem") -> bool:
    """A lemma of a broken plural pattern: faEaAEil/faEaAliy (rawaasi), fuEEaAl
    (fujjaar). (QAC's MP/FP marks the word, not the lemma: ghaalibuun.)"""
    lem = st.lemma_bw.lstrip("~")
    return bool(re.search("^[^aiu]a[wy]?(?:a`|aA)[^aiu~]i[^aiu]?$", lem)
                or re.search("^[^aiu]u[^aiu]~aA[^aiu]$", lem))


def headwords(headword_ar: str | None, collapse_long_a: bool = False, **kw) -> set[str]:
    """The words a passage is headed by: each listed form, and the first word."""
    if not headword_ar:
        return set()
    parts = [p for p in re.split("[,\u060C]| \u0648 ", headword_ar) if p.strip()]
    return {headword_form(p, collapse_long_a, **kw) for p in parts + [headword_ar.split(" ")[0]]} - {""}


def singulars(lemma_bw: str, form: str) -> set[str]:
    """QAC sometimes gives a sound plural as the lemma; Lane heads the singular.
    -uwn/-iyn: drop the ending; -uwA, the construct plural as the Uthmani text
    writes it (naAkisuwA, mulaAquwA): drop it too; -aAt/-a`t: the singular in
    -a + ta marbuta."""
    if lemma_bw.endswith(("uwn", "iyn")) and len(form) > 6:
        return {form[:-3]}
    if lemma_bw.endswith("uwA") and form.endswith("\u064F\u0648\u0627") and len(form) > 6:
        return {form[:-3]}
    for ending in ("\u064E\u0627\u062A", "\u064E\u062A"):  # long a kept or collapsed
        if lemma_bw.endswith(("aAt", "a`t")) and form.endswith(ending):
            return {form[:-len(ending)] + "\u064E\u0629"}
    return set()


def verb_form(features: list[str]) -> str:
    return next((ROMAN[m[1:-1]] for m in features if m[1:-1] in ROMAN and m.startswith("(")), "1")


def form_tagged(features: list[str]) -> bool:
    """QAC tags Forms II..XII; a verb without a tag is taken as Form I."""
    return any(m.startswith("(") and m[1:-1] in ROMAN for m in features)


@dataclass
class Passage:
    id: int
    entry: int
    seq: int
    itype: str
    heads: set[str]        # headwords, long a kept
    loose: set[str]        # headwords, long a collapsed
    bw: str = ""           # headword_bw as Lane wrote it
    marked: set[str] | None = None   # headwords, sukun kept (None: heads)
    sharp: set[str] | None = None    # headwords, final shadda kept (None: heads)

    @property
    def marked_heads(self) -> set[str]:
        return self.heads if self.marked is None else self.marked

    @property
    def sharp_heads(self) -> set[str]:
        return self.heads if self.sharp is None else self.sharp


def make_passage(pid: int, entry: int, seq: int, itype: str, headword_ar: str | None, bw: str) -> Passage:
    """A passage with all its headword forms, from Lane's Arabic headword."""
    return Passage(pid, entry, seq, itype, headwords(headword_ar), headwords(headword_ar, True), bw,
                   headwords(headword_ar, keep_sukun=True), headwords(headword_ar, keep_final_shadda=True))


@dataclass
class Stem:
    key: str
    segment_no: int
    pos: str
    features: list[str]
    lemma_bw: str
    lemma_ar: str
    root: str
    form_ar: str = ""      # the stem as written (QAC morph.form_ar); "" where unknown (hadith)


def first_verb_passage(p: Passage, entry: list[Passage]) -> bool:
    """Lane gives no form number to some first passages: the bare verb (Form I),
    when the entry's first passage is not a noun (tanween) or a phrase with the article."""
    first = min(entry, key=lambda q: q.seq)
    return p is first and p.itype == "" and not re.search(r"[NKF]$|^Al", p.bw.split(" ")[0])


# "pl. X" (or "pl. of pauc. X") lists X as a plural; "pl. of X" (or "fem. of X")
# names its singular instead.
PLURAL_CUE = re.compile(r"\b(?:pl|dual|fem|n\. un|coll)\b(?![^@]*\bof\W*$)[^@]{0,12}$")


def text_words(body: str) -> list[tuple[str, bool]]:
    """Each Arabic word in a passage's text, and whether it follows "pl." (or dual, fem., n. un.)."""
    text, spans = linear(body)
    out = []
    for m in re.finditer(r"@(\d+)@", text):
        cue = bool(PLURAL_CUE.search(re.sub(r"@\d+@", "", text[max(0, m.start() - 30):m.start()])))
        out += [(headword_form(w), cue) for w in spans[int(m[1])][1].split()]
    return out


def link_words(stems: list[Stem], root_links: dict[str, list[tuple[int, int | None]]],
               passages: dict[int, list[Passage]],
               bodies: dict[int, str] | None = None,
               overrides: dict[tuple[str, ...], list[int]] | None = None) -> tuple[list[tuple], Counter, Counter]:
    """overrides: (lemma_bw, pos) or (lemma_bw, pos, word_key) -> passage ids, from
    word_overrides(); an empty list means no passage (the app shows the whole entry)."""
    rows, stats, unmatched = [], Counter(), Counter()
    words_of: dict[int, list[tuple[str, bool]]] = {}

    def mentions(p: Passage) -> list[tuple[str, bool]]:
        if p.id not in words_of:
            words_of[p.id] = text_words((bodies or {}).get(p.id, ""))
        return words_of[p.id]

    def best_mention(cand: list[Passage], forms: set[str]) -> Passage | None:
        """The passage whose text mentions the word: after "pl." first, then most mentions."""
        best = None
        for p in cand:
            hits = [cue for w, cue in mentions(p) if w in forms]
            if hits:
                score = (any(hits), len(hits), -p.entry, -p.seq)
                if best is None or score > best[0]:
                    best = (score, p)
        return best[1] if best else None

    for st in stems:
        links = root_links.get(st.root)
        if not links:
            stats["root not linked"] += 1
            continue
        okey = override_key(overrides, st)
        if okey:
            ids = overrides[okey]
            rows += [(st.key, st.segment_no, sid, "override", i + 1) for i, sid in enumerate(ids)]
            stats["override" if ids else "override (whole entry)"] += 1
            continue
        cand = [p for e, s in links for p in passages.get(e, []) if s is None or p.id == s]
        form, la = verb_form(st.features), headword_form(st.lemma_ar)
        la_m = headword_form(st.lemma_ar, keep_sukun=True)
        forms = {la}
        if st.pos == "V":
            # a verb never takes a passage headed by a noun (aHalla is not the adjective aHallu)
            tries = [("verb_form", lambda p: p.itype == form),
                     ("verb_headword", lambda p: la in p.heads and not noun_head(p)),
                     ("verb_form", lambda p: form == "1" and first_verb_passage(p, passages[p.entry]))]
            if not form_tagged(st.features) and st.form_ar:
                # QAC gives no form to a few derived verbs: a derived-form passage headed by
                # both the lemma and the word as written (or by their letters, each as it is or
                # without the imperfect prefix before a Form V or VI ta-), before the Form I
                # default. Both: QAC files Form I words (taEolu, Eala) under the Form VI lemma
                # taEa`laY`, and a Form I imperfect as written (ta>okulu) has the letters of an
                # unvowelled Form V headword (ta>ak~ala).
                derived = lambda p: p.itype not in ("", "1") and not noun_head(p)  # noqa: E731
                wasl = st.form_ar.startswith("\u0671") or st.lemma_ar.startswith("\u0671")

                def heads_word(s: str) -> Callable[[Passage], bool]:
                    exact = headword_form(s)
                    marked = [headword_form(v, keep_sukun=True)
                              for v in {s, IMPF_BEFORE_TA.sub("", s, count=1)}]
                    return lambda p: exact in p.heads or any(same_letters(v, h) for v in marked
                                                             for h in p.marked_heads)
                by_lemma, by_form = heads_word(st.lemma_ar), heads_word(st.form_ar)
                tries = [("verb_headword", lambda p: derived(p) and not wasl and by_lemma(p) and by_form(p))] + tries
        else:
            forms = {la} | singulars(st.lemma_bw, la) | manqus(la, st.lemma_ar)
            if st.lemma_bw.endswith("FA"):   # adverbial -an (abadan): Lane heads the noun, abadN
                forms |= {la[:-2]}
            loose = {headword_form(st.lemma_ar, True)} | singulars(st.lemma_bw, headword_form(st.lemma_ar, True))
            # a noun takes a numbered (verb form) passage only when Lane heads it by a noun
            # (tabdiyl, jihaad); not the Form IV verb awlaa for the noun awlaa (more worthy)
            nv = lambda p: p.itype == "" or noun_head(p)  # noqa: E731
            tries = [("headword", lambda p: p.itype == "" and bool(forms & p.heads)),  # noun passages first
                     ("headword", lambda p: bool(forms & p.heads) and nv(p)),
                     ("listed_in_text", lambda p: p.itype == "" and any((f, True) in mentions(p) for f in forms)),
                     ("headword", lambda p: p.itype == "" and bool(loose & p.loose) and long_a_ok(la_m, p)),
                     ("headword", lambda p: bool(loose & p.loose) and long_a_ok(la_m, p) and nv(p))]
            if "PCPL" in st.features or "VN" in st.features:
                # a broken plural participle (rawaasi, pl. of raasiya): the noun passage that
                # names it (raasin) before the verb, where Lane explains the singular
                if broken_plural(st):
                    tries.append(("in_passage_text", lambda p: p.itype == "" and p is best_mention(cand, forms)))
                tries.append(("participle_verb_form", lambda p: p.itype == form))
                if not plural_or_dual(st.features):
                    # a verbal noun or participle that is not plural: its verb form before a
                    # homograph listed as some noun's plural (shiqaaq is not pl. of shuqqa)
                    tries = [t for t in tries if t[0] != "listed_in_text"] + \
                            [t for t in tries if t[0] == "listed_in_text"]
            bare = lambda fs: {re.sub("[\u064B-\u0652]", "", f) for f in fs}  # noqa: E731
            lo, lo_loose = bare(forms), bare(loose)
            # same letters, and no letter vowelled differently on both sides
            cm = lambda p: any(compatible(la_m, h) for h in p.marked_heads)  # noqa: E731
            tries.append(("headword_letters", lambda p: p.itype == "" and bool(lo & bare(p.heads)) and cm(p)))
            tries.append(("headword_letters", lambda p: p.itype == "" and bool(lo_loose & bare(p.loose))
                                                 and long_a_ok(la_m, p) and cm(p)))
        for rule, test in tries:
            hits = [p for p in cand if la and test(p)]
            if hits:
                if len({p.entry for p in hits}) > 1:
                    # two Lane entries under one key (kitaab): the main article only
                    main = max({p.entry for p in hits}, key=lambda e: (len(passages.get(e, [])), -e))
                    hits = [p for p in hits if p.entry == main]
                if rule == "headword":
                    # the final shadda decides when some hits keep it: rabb, not rab
                    la_s = headword_form(st.lemma_ar, keep_final_shadda=True)
                    fs_s = {la_s} | singulars(st.lemma_bw, la_s) | manqus(la_s, st.lemma_ar)
                    hits = [p for p in hits if fs_s & p.sharp_heads] or hits
                    # the lemma's own passage first, then noun passages: zaytuun before zayt,
                    # na'am (cattle) before the particle na'am
                    hits.sort(key=lambda p: (p.entry, la not in p.heads, not noun_head(p), p.seq))
                else:
                    hits.sort(key=lambda p: (p.entry, p.seq))
                rows += [(st.key, st.segment_no, p.id, rule, i + 1) for i, p in enumerate(hits)]
                stats[rule] += 1
                break
        else:
            # Last: the passage whose text mentions the word (a plural, say, is
            # given inside its singular's passage); after "pl." first, then most mentions.
            # a particle (kayfa) is not explained by a verb form passage that happens to use it
            pool = cand if st.pos in ("N", "ADJ", "PN", "V") else [p for p in cand if p.itype == ""]
            best = best_mention(pool, forms) if la else None
            if best:
                rows.append((st.key, st.segment_no, best.id, "in_passage_text", 1))
                stats["in_passage_text"] += 1
                continue
            stats["no passage (whole entry)"] += 1
            unmatched[st.lemma_bw] += 1
    return rows, stats, unmatched


# ---- step 3: cross-references between passages -----------------------------

AR_SPAN = re.compile(r'<span class="ar[^"]*"[^>]*?data-bw="([^"]*)"[^>]*>(.*?)</span>', re.S)
SEE = re.compile(
    r"\bsee (?:also )?(?:(@(\d+)@)|(\d{1,2})\b|(the next paragraph|what next follows|what follows)"
    r"|(the next preceding paragraph|the preceding paragraph|what next precedes))"
    r"(?:[ ,]*(?:in \w+ places[ ,]*)?(?:(?:first|last) sentence[ ,]*)?in art\.? @(\d+)@)?", re.I)


def linear(body: str) -> tuple[str, list[tuple[str, str]]]:
    """Passage text with each Arabic span as @i@; the spans as (Buckwalter, Arabic)."""
    spans: list[tuple[str, str]] = []

    def keep(m: re.Match) -> str:
        spans.append((m[1], html.unescape(re.sub("<[^>]+>", "", m[2]))))
        return f" @{len(spans) - 1}@ "
    body = re.sub(r'<span class="pb"[^>]*>.*?</span>', "", body)
    text = re.sub("<[^>]+>", " ", AR_SPAN.sub(keep, body))
    return re.sub(r"\s+", " ", html.unescape(text)), spans


def passage_heads(p: Passage, body: str) -> set[str]:
    """A passage's headwords: its listed headword and every headword span."""
    orths = re.findall(r'<span class="ar orth"[^>]*>(.*?)</span>', body, re.S)
    return p.heads | {headword_form(html.unescape(re.sub("<[^>]+>", "", o))) for o in orths} - {""}


def find_refs(passages: dict[int, list[Passage]], bodies: dict[int, str],
              entries_of_key: dict[str, set[int]]) -> tuple[list[tuple], Counter]:
    rows, stats = [], Counter()
    by_id = {p.id: p for ps in passages.values() for p in ps}
    order = {e: [p.id for p in sorted(ps, key=lambda p: p.seq)] for e, ps in passages.items()}
    heads = {p.id: passage_heads(p, bodies.get(p.id, "")) for p in by_id.values()}
    for p in by_id.values():
        text, spans = linear(bodies.get(p.id, ""))
        seen: set[int] = set()
        for n, m in enumerate(SEE.finditer(text)):
            kind = "word" if m[1] else "form" if m[3] else "next" if m[4] else "previous"
            entries = {p.entry}
            if m[6]:
                kind += "_art"
                entries = entries_of_key.get(lane_key(spans[int(m[6])][0]), set())
            label = spans[int(m[2])][1] if m[1] else (m[3] or "")
            if kind in ("next", "previous"):
                ids = order[p.entry]
                i = ids.index(p.id) + (1 if kind == "next" else -1)
                targets = [ids[i]] if 0 <= i < len(ids) else []
            elif kind.startswith("form"):
                targets = [q for e in sorted(entries) for q in order.get(e, []) if by_id[q].itype == m[3]]
            else:
                w = headword_form(spans[int(m[2])][1])
                targets = [q for e in sorted(entries) for q in order.get(e, []) if w and w in heads[q]]
                # several passages share the form without the final vowel (EatabN, Eataba):
                # the one Lane heads by the word as cited first, then the nearest
                cited = re.sub("^Al", "", spans[int(m[2])][0].split(" ")[0])
                targets.sort(key=lambda q: (by_id[q].entry != p.entry,
                                            re.sub("^Al", "", by_id[q].bw.split(" ")[0]) != cited,
                                            abs(by_id[q].seq - p.seq)))
            targets = [q for q in targets if q != p.id]
            if not targets:
                stats[f"{kind}: not resolved"] += 1
                continue
            stats[f"{kind}: resolved"] += 1
            if targets[0] not in seen:
                seen.add(targets[0])
                rows.append((p.id, targets[0], kind, label, n + 1))
    return rows, stats


def entry_roots(path: Path = ENTRY_ROOTS_FILE) -> tuple[dict[int, tuple[str, list[str]]], str | None]:
    """data/overrides/lane_entry_roots.csv: Lane entries the source files under a
    wrong key; entry id -> (the source's key, the roots the entry explains)."""
    if not path.exists():
        return {}, None
    out: dict[int, tuple[str, list[str]]] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            roots = r["roots"].split()
            bad = [k for k in roots if set(k.replace("A^", "")) - QAC_CONSONANTS - {"Y"}]
            if not roots or bad:
                return {}, f"overrides: {path.name} entry {r['entry_id']}: bad roots {r['roots']!r}"
            out[int(r["entry_id"])] = (r["source_key"], roots)
    return out, None


class WordOverrides(dict):
    """(lemma_bw, pos) -> Lane passage ids in order, for every word of the lemma;
    (lemma_bw, pos, word_key) -> ids for that word, before the lemma's row. An
    empty list means the whole entry. senses: key -> Lane's sense label (A2) in
    the first passage, where the app should open it."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.senses: dict[tuple[str, ...], str] = {}


def override_key(overrides: dict | None, st: "Stem") -> tuple[str, ...] | None:
    """The override that decides for a stem: its word's row, else its lemma's."""
    if not overrides:
        return None
    return next((k for k in ((st.lemma_bw, st.pos, st.key), (st.lemma_bw, st.pos)) if k in overrides), None)


WORD_KEY = re.compile(r"\d+:\d+:\d+")
SENSE_LABEL = re.compile(r"[A-Za-z]\d+")


def word_overrides(path: Path = WORD_OVERRIDES_FILE) -> tuple[WordOverrides, str | None]:
    """data/overrides/lane_word_overrides.csv: (QAC lemma_bw, pos), or with word
    keys (lemma_bw, pos, word_key) for each word listed -> Lane passage ids in
    order; an empty segment_ids cell means the whole entry; sense: a sense label
    of the first passage."""
    out = WordOverrides()
    if not path.exists():
        return out, None
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            lemma, pos = r["lemma_bw"], r["pos"]
            words = (r.get("word_keys") or "").split()
            ids = r["segment_ids"].split()
            sense = (r.get("sense") or "").strip()
            keys = [(lemma, pos, w) for w in words] or [(lemma, pos)]
            if (not lemma or not pos or any(k in out for k in keys) or not all(i.isdigit() for i in ids)
                    or not all(WORD_KEY.fullmatch(w) for w in words)
                    or (sense and (not ids or not SENSE_LABEL.fullmatch(sense)))):
                return WordOverrides(), (f"overrides: {path.name}: bad or repeated row "
                                         f"{(lemma, pos, *words)} {r['segment_ids']!r} {sense!r}")
            for k in keys:
                out[k] = [int(i) for i in ids]
                if sense:
                    out.senses[k] = sense
    return out, None


def has_sense(body: str, label: str) -> bool:
    """Whether a passage has the sense label (A2: <span class="sense" data-type="A" data-n="2">)."""
    m = re.fullmatch(r"([A-Za-z]+)(\d+)", label)
    return bool(m) and f'class="sense" data-type="{m[1]}" data-n="{m[2]}"' in body


def check_word_overrides(overrides: dict[tuple[str, ...], list[int]], stems: list[Stem],
                         root_links: dict[str, list[tuple[int, int | None]]],
                         passages: dict[int, list[Passage]], partial: bool = False,
                         bodies: dict[int, str] | None = None) -> str | None:
    """Each override must name a lemma the stems have (a sample build may lack it),
    for a word row a word with that lemma, passages of an entry linked to its root
    (a rebuilt 03 or 05 could leave a row pointing elsewhere), and a sense its first
    passage has."""
    entry_of = {p.id: e for e, ps in passages.items() for p in ps}
    roots: dict[tuple[str, ...], set[str]] = defaultdict(set)
    for st in stems:
        roots[(st.lemma_bw, st.pos)].add(st.root)
        roots[(st.lemma_bw, st.pos, st.key)].add(st.root)
    name = WORD_OVERRIDES_FILE.name
    for key, ids in overrides.items():
        if key not in roots:
            if partial:
                continue
            if len(key) == 3:
                return f"overrides: {name}: word {key[2]} has no stem with lemma {key[0]!r} and pos {key[1]!r}"
            return f"overrides: {name}: no stem has lemma {key[0]!r} with pos {key[1]!r}"
        entries = {e for r in roots[key] for e, _ in root_links.get(r, [])}
        bad = [i for i in ids if entry_of.get(i) not in entries]
        if bad:
            return (f"overrides: {name}: {key[0]!r} names passages {bad} "
                    f"outside the entries of its root")
        sense = getattr(overrides, "senses", {}).get(key)
        if sense and bodies is not None and not has_sense(bodies.get(ids[0], ""), sense):
            return f"overrides: {name}: {key[0]!r}: passage {ids[0]} has no sense {sense}"
    return None


def load(db: Path, overrides: Path = ENTRY_ROOTS_FILE):
    fixed, err = entry_roots(overrides)
    if err:
        return None, err
    con = common.connect(db)
    try:
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        need = ["root", "word_root", "dict_entry_root", "dict_segment", "morph", "lemma"]
        missing = [t for t in need if t not in have]
        if missing:
            return None, f"inputs: missing tables {missing} (run 03 and 05 first)"
        roots = dict(con.execute("SELECT root_bw, root_ar FROM root"))
        words = Counter(dict(con.execute(
            "SELECT root, count(*) FROM word_root WHERE source = 'QAC' GROUP BY root")))
        lane: dict[str, set[int]] = defaultdict(set)
        lane_ar: dict[int, set[str]] = defaultdict(set)
        stale = []
        for e, bw, ar in con.execute("SELECT entry_id, root_bw, root_ar FROM dict_entry_root"):
            if e in fixed:   # filed under a wrong key in the source: the reviewed roots instead
                if fixed[e][0] != bw:
                    stale.append(e)
                for k in fixed[e][1]:
                    lane[lane_key(k)].add(e)
                    lane_ar[e].add(lane_root_ar(lane_key(k)))
                continue
            lane[lane_key(bw)].add(e)
            lane_ar[e].add(ar)
        heads: dict[str, set[tuple[int, int]]] = defaultdict(set)
        passages: dict[int, list[Passage]] = defaultdict(list)
        bodies: dict[int, str] = {}
        for s, e, seq, itype, hw, har, body in con.execute(
                "SELECT id, entry_id, seq, itype, headword_bw, headword_ar, body_html FROM dict_segment"):
            if hw:
                heads[lane_key(hw)].add((e, s))
            passages[e].append(make_passage(s, e, seq, itype or "", har, hw or ""))
            bodies[s] = body or ""
        lemmas = dict(con.execute("SELECT lemma_bw, lemma_ar FROM lemma"))

        def lemma_ar(lb: str, features: list[str]) -> str | None:
            if lb in QAC_PLURAL_LEMMA and plural_or_dual(features) and QAC_PLURAL_LEMMA[lb] in lemmas:
                return lemmas[QAC_PLURAL_LEMMA[lb]]
            return dictionary_spelling(lb, lemmas.get(lb))
        stems = [Stem(k, n, pos or "", (f or "").split("|"), lb or "", lemma_ar(lb, (f or "").split("|")), r,
                      fa or "")
                 for k, n, pos, f, lb, r, fa in con.execute(
                     "SELECT w.surah_no || ':' || w.ayah_no || ':' || w.word_position k, m.segment_no, m.pos, "
                     "m.features, m.lemma_bw, m.root_bw, m.form_ar FROM morph m JOIN word w USING (word_id) "
                     "WHERE m.segment_type = 'STEM' AND m.root_bw IS NOT NULL AND m.root_bw <> '' "
                     "ORDER BY k, m.segment_no")]
    finally:
        con.close()
    empty = [n for n, v in (("root", roots), ("word_root (QAC)", words), ("dict_entry_root", lane),
                            ("dict_segment headwords", heads)) if not v]
    if empty:
        return None, f"inputs: empty {empty}"
    if stale:
        return None, (f"overrides: {overrides.name} names entries filed under another key than it says "
                      f"(05 rebuilt? review the file): {sorted(stale)}")
    used = {r: roots.get(r) for r in words}
    unknown = sorted(r for r, a in used.items() if a is None)
    if unknown:
        return None, f"inputs: word_root uses {len(unknown)} roots missing from root: {unknown[:10]}"
    no_lemma = sorted({s.lemma_bw for s in stems if s.lemma_ar is None})
    if no_lemma:
        return None, f"lemmas: {len(no_lemma)} stem lemmas missing from lemma: {no_lemma[:10]}"
    return (used, words, lane, lane_ar, heads, stems, passages, bodies), None


LINK_FIELDS = {"roots.csv": ["root_bw", "entry_id", "segment_id", "rule", "lane_key"],
               "words.csv": ["word", "segment_no", "segment_id", "rule", "rank", "sense"],
               "refs.csv": ["segment_id", "ref_segment_id", "kind", "label", "ord"]}


def link_files(res_links: list[tuple], word_rows: list[tuple], ref_rows: list[tuple]) -> dict[str, bytes]:
    out = {}
    for (name, fields), rows in zip(LINK_FIELDS.items(), (res_links, word_rows, ref_rows)):
        out[name] = dt.csv_bytes(fields, [dict(zip(fields, r)) for r in rows])
    return out


def run(db: Path, reports: Path, partial: bool, out_dir: Path | None = None, replace: bool = False) -> int:
    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'full'})")
    if not db.exists():
        print(f"  FAIL missing input {db} (run 01, 03 and 05 first)")
        return 1
    data, err = load(db)
    if err:
        print(f"  FAIL {err}\nNothing written.")
        return 1
    roots, words, lane, lane_ar, heads, stems, passages, bodies = data
    res = link(roots, lane, lane_ar, heads)
    if res.errors:
        for e in res.errors:
            print(f"  FAIL {e}")
        print("Nothing written.")
        return 1
    root_links: dict[str, list[tuple[int, int | None]]] = defaultdict(list)
    for root, e, s, *_ in res.links:
        root_links[root].append((e, s))
    overrides, err = word_overrides(WORD_OVERRIDES_FILE)
    err = err or check_word_overrides(overrides, stems, root_links, passages, partial, bodies)
    if err:
        print(f"  FAIL {err}\nNothing written.")
        return 1
    word_rows, word_stats, unmatched = link_words(stems, root_links, passages, bodies, overrides)
    # a word override's sense, on its first passage
    sense_of = {(st.key, st.segment_no): overrides.senses[k] for st in stems
                if (k := override_key(overrides, st)) in overrides.senses}
    word_rows = [r + ((sense_of.get((r[0], r[1])) if r[3] == "override" and r[4] == 1 else None),)
                 for r in word_rows]
    res.checks.append("lemmas: every stem's lemma is in the lemma table")
    if overrides:
        res.checks.append(f"overrides: the {len(overrides)} word overrides (lemmas or words) name Quran lemmas, "
                          f"words and passages of their roots, and senses those passages have")
    ref_rows, ref_stats = find_refs(passages, bodies, lane)
    source_hash = common.sha256_of(db)
    try:   # data/text first: if it holds other links, nothing is written
        written = dt.write_files(out_dir or dt.folder_for(db, "lane"), link_files(res.links, word_rows, ref_rows),
                                 replace)
    except SystemExit as e:
        print(f"  FAIL {e}")
        return 1
    print(f"  data/text: {written}")
    con = common.connect(db)
    con.execute("PRAGMA busy_timeout = 600000")   # other sessions may be reading
    try:
        with con:
            con.executescript("""
                DROP TABLE IF EXISTS lane_root_link;
                CREATE TABLE lane_root_link (
                    root_bw    TEXT NOT NULL,      -- QAC root key
                    entry_id   INTEGER NOT NULL,   -- dict_entry.id
                    segment_id INTEGER,            -- dict_segment.id, bare_root_passage links only
                    rule       TEXT NOT NULL CHECK (rule IN
                               ('exact', 'lane_spelling', 'weak_variant', 'bare_root_passage')),
                    lane_key   TEXT NOT NULL,      -- the Lane key (normalised) that matched
                    PRIMARY KEY (root_bw, entry_id, segment_id));
                CREATE INDEX lane_root_link_root ON lane_root_link(root_bw);
                DROP TABLE IF EXISTS lane_word_link;
                CREATE TABLE lane_word_link (
                    word_id    INTEGER NOT NULL REFERENCES word (word_id),
                    segment_no INTEGER NOT NULL,   -- morph.segment_no of the stem
                    segment_id INTEGER NOT NULL,   -- dict_segment.id, the passage
                    rule       TEXT NOT NULL CHECK (rule IN ('verb_form', 'verb_headword', 'headword',
                               'listed_in_text', 'participle_verb_form', 'headword_letters',
                               'in_passage_text', 'override')),
                    rank       INTEGER NOT NULL,   -- 1 = first of several passages
                    sense      TEXT,               -- Lane's sense label (A2) to open the passage at; NULL: its start
                    PRIMARY KEY (word_id, segment_no, segment_id));
                DROP TABLE IF EXISTS lane_passage_ref;
                CREATE TABLE lane_passage_ref (
                    segment_id     INTEGER NOT NULL,   -- the passage that says "see ..."
                    ref_segment_id INTEGER NOT NULL,   -- the passage it points to
                    kind           TEXT NOT NULL CHECK (kind IN ('next', 'previous', 'form', 'word',
                                   'form_art', 'word_art')),
                    label          TEXT NOT NULL,      -- form number or Arabic word; '' for next/previous
                    ord            INTEGER NOT NULL,   -- order of the reference in the passage
                    PRIMARY KEY (segment_id, ref_segment_id));
            """)
            con.executemany("INSERT INTO lane_root_link VALUES (?,?,?,?,?)", res.links)
            ids = dict(con.execute("SELECT surah_no || ':' || ayah_no || ':' || word_position, word_id FROM word"))
            con.executemany("INSERT INTO lane_word_link VALUES (?,?,?,?,?,?)", [(ids[r[0]], *r[1:]) for r in word_rows])
            con.executemany("INSERT INTO lane_passage_ref VALUES (?,?,?,?,?)", ref_rows)
            root = common.PROJECT_ROOT if db.resolve().is_relative_to(common.PROJECT_ROOT) else db.parent
            sources = [db] + [f for f in [ENTRY_ROOTS_FILE, WORD_OVERRIDES_FILE]
                              if f.exists() and f.resolve().is_relative_to(root)]
            common.record_provenance(con, ["lane_root_link", "lane_word_link", "lane_passage_ref"], sources, root,
                                     SCRIPT, VERSION)
    finally:
        con.close()
    write_report(reports, res, words, source_hash, partial, word_stats, unmatched, word_rows, ref_stats, ref_rows)
    for c in res.checks:
        print(f"  ok   {c}")
    total = sum(words.values())
    for rule, (n_roots, n_words) in sorted(by_rule(res, words).items()):
        print(f"  {rule:22} roots {n_roots:5,d}  words {n_words:6,d}  {100 * n_words / total:5.1f}%")
    n_stems = sum(word_stats.values())
    for rule, n in sorted(word_stats.items(), key=lambda x: -x[1]):
        print(f"  stems {rule:28} {n:6,d}  {100 * n / n_stems:5.1f}%")
    for k, n in sorted(ref_stats.items()):
        print(f"  refs  {k:28} {n:6,d}")
    print(f"  refs  stored (one per passage pair)  {len(ref_rows):6,d}")
    print(f"Report: {reports / '07_lane_links.md'}")
    return 0


def by_rule(res: Result, words: Counter) -> dict[str, tuple[int, int]]:
    out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for root, rule in res.rule_of.items():
        out[rule][0] += 1
        out[rule][1] += words[root]
    for root in res.ambiguous:
        out["ambiguous (not linked)"][0] += 1
        out["ambiguous (not linked)"][1] += words[root]
    for root in res.unlinked:
        out["not in Lane"][0] += 1
        out["not in Lane"][1] += words[root]
    return {k: (v[0], v[1]) for k, v in out.items()}


def write_report(reports: Path, res: Result, words: Counter, source_hash: str, partial: bool,
                 word_stats: Counter, unmatched: Counter, word_rows: list[tuple],
                 ref_stats: Counter, ref_rows: list[tuple]) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    total = sum(words.values())
    rows = by_rule(res, words)
    several = Counter(r for r, *_ in res.links)
    lines = [
        "# 07 Lane links (roots)", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run.**" if partial else "Full run."), "",
        "Counts and keys only (Buckwalter keys, no text).", "",
        "## Checks", "", *[f"- passed: {c}" for c in res.checks], "",
        f"## Coverage ({len(words):,} QAC roots, {total:,} words with a root)", "",
        "| Rule | Roots | Words | Share of words |", "| --- | ---: | ---: | ---: |",
        *[f"| {k} | {n:,} | {w:,} | {100 * w / total:.1f}% |" for k, (n, w) in sorted(rows.items())], "",
        f"Roots linked to more than one Lane entry: {sum(1 for v in several.values() if v > 1):,}", "",
        "## Ambiguous (rule 2 found several entries; not linked)", "",
        "| Root | Words | Entries |", "| --- | ---: | ---: |",
        *[f"| `{r}` | {words[r]} | {n} |" for r, n in sorted(res.ambiguous.items(), key=lambda x: -words[x[0]])], "",
        "## Not in this copy of Lane", "",
        "| Root | Words |", "| --- | ---: |",
        *[f"| `{r}` | {words[r]} |" for r in sorted(res.unlinked, key=lambda r: -words[r])], "",
        f"## Word stems to passages ({sum(word_stats.values()):,} stems with a root)", "",
        "| Rule | Stems | Share |", "| --- | ---: | ---: |",
        *[f"| {k} | {n:,} | {100 * n / sum(word_stats.values()):.1f}% |"
          for k, n in sorted(word_stats.items(), key=lambda x: -x[1])], "",
        f"Stems with more than one passage: "
        f"{sum(1 for v in Counter((r[0], r[1]) for r in word_rows).values() if v > 1):,}", "",
        f"Links that open their passage at a sense (word overrides): {sum(1 for r in word_rows if r[5]):,}", "",
        "Most frequent lemmas without a passage (Buckwalter, stems):", "",
        "| Lemma | Stems |", "| --- | ---: |",
        *[f"| `{k}` | {n} |" for k, n in unmatched.most_common(30)], "",
        "## Cross-references between passages", "",
        "| Reference | Count |", "| --- | ---: |",
        *[f"| {k} | {n:,} |" for k, n in sorted(ref_stats.items())], "",
        f"Stored: {len(ref_rows):,} (passage, referenced passage) pairs.", "",
        "## Source", "", "| File | SHA-256 (before this run) |", "| --- | --- |",
        f"| content.sqlite | `{source_hash}` |",
        *[f"| data/overrides/{f.name} | `{common.sha256_of(f)}` |"
          for f in (ENTRY_ROOTS_FILE, WORD_OVERRIDES_FILE) if f.exists()],
    ]
    (reports / "07_lane_links.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(out / "content.sqlite", out / "reports", partial=True)
    return run(common.CONTENT_DB, common.REPORTS_DIR, partial=False, replace="--replace" in sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
