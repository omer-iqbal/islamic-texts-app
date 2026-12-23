"""h02 - Hadith words: morphological analysis and links to Lane (plan 9.2; guide
code/docs/lane-linking-guide.md, sections 3.3-3.8).

Every hadith token (hadith_word, built by h01) gets an analysis in the `morph`
schema, then each stem with a root is linked to Lane by 07's own functions
(`link`, `link_words`), so 07's fixes reach hadith on the next run.

0 A narrator's name (`source = 'narrator 1.0'`, v1.12)
    A token h01 marks as part of a narrator's name (hadith_word.narrator > 0)
    is a name: one PN stem, no lemma, no root, so no Lane link (the user,
    2026-12-23: Lane explains words, not people). A few words inside those
    spans are no names (NOT_NAMES: yaEniy, qaAla, abiyhi, jad~ihi, ...): they
    are analysed as any other word.
1 Quran form (`source = 'quran_form'`)
    The token's vowelled form, brought to one spelling with the Quran's
    (review/hadith_lane_reuse.norm), is a Quran word's form that the Quran
    analyses one way and links to one set of passages: the token takes that
    word's QAC segments. Its Lane links then come out as the Quran word's,
    07's per-lemma overrides included. norm() maps KFGQPC's own marks
    (U+065E, U+0657, U+0656) to the plain ones a standard text writes.
    A function word (all its stems particles, pronouns or demonstratives)
    is also found under the spelling without the Quran's dagger alif
    (hlr.defective: haadhaa, dhaalika, haadhihi, laakin, ulaa'ika, with
    their clitics), where that spelling is no Quran word's own form (v1.10;
    farahidi read haadhaa as a verb of root h*w and walaakin as kaana).
1b Quran form without the case ending (`source = 'quran_form_caseless'`)
    A token farahidi has no reading for tries again with the final case
    vowel or tanween dropped on both sides, under the same rule (one
    analysis, one link set), and only for nouns, adjectives and verbs (a
    particle's last vowel is not a case ending). The Quran word's case, mood
    and tanween features are dropped. (Tried before farahidi it takes about 45,000
    tokens, mostly names read as the Quran's words: Yazid as yaziidu.)
1c The reviewed word list (data/overrides/hadith_word_list.csv): exact forms
    take the row's QAC pos, lemma, root and features (`source =
    'hadith_word_list 1.0'`), linked through link_words with 07's overrides.
    Before farahidi since v1.10 (step 6 until then), so a row also corrects a
    form farahidi misreads: inna, whose Quran form has two analyses (QAC's
    lemma at 4:116:1 is >an~), was read as the verb anna "to moan".
2 farahidi (`source = 'farahidi 0.4.0'`, GPL-3.0; only its output is stored)
    AlKhalil Morpho Sys 2 ported to Python. Each hadith is first run through
    its in-context disambiguator (an HMM over the hadith), which picks a
    lemma per token; of the token's own analyses the script keeps one with
    that lemma (else the same lemma letters, else any), preferring a root
    QAC knows, then a root Lane has, then any root. Its fields become QAC's:
    verb -> V, proper noun -> PN, other noun -> N, particle -> P; the verb
    form from the lemma pattern ((II)..(X)); participles PCPL, verbal nouns
    VN (with the verb form of their pattern); number and gender as MS..FP;
    roots in QAC's key (any hamza A, alif maqsura y). Marked "machine
    analysed" in the app. farahidi's raw readings are put in one fixed order
    first (canonical_analyzer): its own order follows the hash seed, so runs
    differed (v1.5).
2b Second opinion on farahidi's root (analyser_vote; guide 2.3b)
    When CAMeL Tools and Qalsadi agree on another root (Voter.overruled),
    the stem is replaced by theirs: root, lemma and V/N, no features,
    `source = 'camel 1.6.0 + qalsadi 0.5.1'`; farahidi's clitics stay. Every
    replacement is listed in the report. CAMeL alone disagreeing is only
    counted.
2c Tokens still unanalysed (names skipped: h01's narrator > 0, and tokens
    with a marked name's letters; Lane explains the word, not the person)
    First Lane's own headwords (lane_headword_lookup; guide 2.3a), kept
    unless CAMeL and Qalsadi agree on another root: the stripped prefixes
    (PREFIX, tagged as farahidi's), the stem and a pronoun suffix (SUFFIX
    PRON), `source = 'lane_headword 1.0'`, linked straight to the passages it
    matched (rule `headword`). The passages depend on the affixes, so they
    are stored: the app keeps one link set per distinct analysis (v1.6; any
    tokens left sharing an analysis with other passages are given one set,
    counted in the report). Else, when CAMeL and Qalsadi agree
    (Voter.agreed), their stem as in 2b, linked through link_words.
2d Tokens still unanalysed after 2c (hadith_gap_rules, form_reuse; guide 2.3c-2.3d)
    (6, the word list, is step 1c since v1.10)
    7 form reuse: strip the question a-, proclitics, a pronoun suffix, a pausal
      -ah, or allow another case ending or spelling; if the form reached is
      analysed in the text (or listed) with one root and lemma, the token takes
      it (`source = 'form_reuse 1.0'`): its clitics as PREFIX and SUFFIX PRON,
      and the stem of one fixed token with that analysis (the Quran's first,
      then the list, farahidi, the vote, the fallback), case, mood, person,
      number and gender features dropped. Linked as that token's stem is
      (a fallback stem's passages are copied).
    8 names: after ibn / bin / abuu / umm / banii / aal / dhuu ... (after dhuu
      not with tanween or a dual ending), a form seen after a person or tribe
      introducer elsewhere, or a word CAMeL reads only as a proper noun: pos
      PN, no root, no Lane link (`source = 'name 1.0'`).
2e w/y twin roots (twin_roots.py, v1.13; the user's yes, 2026-12-23, after research fix 2)
    A machine-analysed stem (farahidi, CAMeL + Qalsadi, or a form reusing one of them; never a
    Quran form or the word list) whose root has w or y may move to its twin root (w and y
    swapped): a Form I hollow verb filed under both by the forms that show its middle letter;
    else by a defective verb's last letter, or when Lane's paragraphs of the root are not headed
    by the word and one of the twin's is (ma'na "meaning": E-n-y, not E-n-w). The stem keeps its
    lemma, features and source; every move is listed in the report.
3 Lane
    Roots: QAC roots reuse lane_root_link; new roots go through t07.link()
    and are stored in hadith_lane_root_link. Stems: t07.link_words(), with
    07's word overrides for Quran-form stems only (they are keyed by QAC
    lemmas). A stem without a passage gets the whole entry, as in the Quran.

Check (report): for a fixed-seed sample of Quran-form tokens with a root,
the farahidi path is run as well; the share whose first Lane passage is the
Quran path's is an estimate (Wilson 95%) of how often the farahidi path
gives the passage the Quran analysis gives, on common words.
A per-rule sample for judging by hand is written to the report folder.

Reads (content.sqlite): hadith_word (h01); word, morph, lemma, root (01, 03);
    dict_* and lane_root_link, lane_word_link (05, 07)
Writes
    data/text/dictionaries/lane/perseus/ (dict_text.py): hadith-roots.csv (hadith_lane_root_link's rows)
    and hadith-words-<collection>.csv (hadith_lane_word_link's, one file per collection to keep
    each file small). A different file already there stops the run unless --replace, the user's yes.
    lane_salmone_db.py rebuilds both tables from these files alone.
    (content.sqlite): hadith_morph, hadith_lane_root_link, hadith_lane_word_link
    output/reports/h02_hadith_lane.md (counts), h02_link_sample.tsv (Buckwalter)

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/h02_hadith_lane.py [--workers N] [--db PATH] [--reports DIR] [--replace]
    (the project .venv: farahidi 0.4.0, camel-tools 1.6.0, qalsadi 0.5.1)
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import os
import random
import re
import unicodedata
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent
sys.path.insert(0, str(PIPELINE))
import common  # noqa: E402
import dict_text  # noqa: E402
import analyser_vote as av  # noqa: E402
import form_reuse as fr  # noqa: E402
import hadith_gap_rules as gr  # noqa: E402
import lane_headword_lookup as lhl  # noqa: E402
import twin_roots as tr  # noqa: E402
from arabic import BUCKWALTER  # noqa: E402

t07 = common.load_script("07_lane_links.py")


def _load_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


hlr = _load_path("hadith_lane_reuse", PIPELINE / "review" / "hadith_lane_reuse.py")

SCRIPT = "h02_hadith_lane.py"
VERSION = "1.13"
REPORT = "h02_hadith_lane.md"
SAMPLE = "h02_link_sample.tsv"
SEED = 20261211
QURAN, QURAN_CASELESS = "quran_form", "quran_form_caseless"

# farahidi's Arabic labels, as escapes (the console is cp1252)
VERB, NOUN, PARTICLE = "\u0641\u0639\u0644", "\u0627\u0633\u0645", "\u062d\u0631\u0641"
PROPER = "\u0627\u0633\u0645 \u0639\u0644\u0645"
ACT_PCPL = ("\u0627\u0633\u0645 \u0641\u0627\u0639\u0644", "\u0645\u0628\u0627\u0644\u063a\u0629 \u0627\u0633\u0645 \u0627\u0644\u0641\u0627\u0639\u0644")
PASS_PCPL = "\u0627\u0633\u0645 \u0645\u0641\u0639\u0648\u0644"
MASDAR = "\u0645\u0635\u062f\u0631"
TENSE = {"\u0645\u0627\u0636": "PERF", "\u0645\u0636\u0627\u0631\u0639": "IMPF", "\u0623\u0645\u0631": "IMPV"}
PASSIVE = "\u0645\u062c\u0647\u0648\u0644"
PERSON = {"\u0645\u062a\u0643\u0644\u0645": "1", "\u0645\u062e\u0627\u0637\u0628": "2", "\u063a\u0627\u0626\u0628": "3"}
GENDER = {"\u0645\u0630\u0643\u0631": "M", "\u0645\u0624\u0646\u062b": "F"}
NUMBER = {"\u0645\u0641\u0631\u062f": "S", "\u0645\u062b\u0646\u0649": "D", "\u062c\u0645\u0639": "P"}

# lemma patterns (Buckwalter, as farahidi.translit writes them) -> verb form
VERB_FORM = {"faE~ala": "II", "faAEala": "III", ">afoEala": "IV", "tafaE~ala": "V", "tafaAEala": "VI",
             "AnofaEala": "VII", "AfotaEala": "VIII", "AfoEal~a": "IX", "AsotafoEala": "X",
             "AfoEawoEala": "XI", "AfoEaw~ala": "XII"}
# participle and verbal-noun patterns of the derived forms (Form I has none)
DERIVED_FORM = {
    "II": ("mufaE~il", "mufaE~al", "tafoEiyl", "tafoEilap", "tafoEiylap", "tafoEaAl"),
    "III": ("mufaAEil", "mufaAEal", "mufaAEalap"),
    "IV": ("mufoEil", "mufoEal", "<ifoEaAl", "<ifoEaAlap"),
    "V": ("mutafaE~il", "mutafaE~al", "tafaE~ul"),
    "VI": ("mutafaAEil", "mutafaAEal", "tafaAEul"),
    "VII": ("munofaEil", "munofaEal", "AinofiEaAl", "AnofiEaAl"),
    "VIII": ("mufotaEil", "mufotaEal", "AifotiEaAl", "AfotiEaAl"),
    "IX": ("mufoEal~", "AifoEilaAl", "AfoEilaAl"),
    "X": ("musotafoEil", "musotafoEal", "AisotifoEaAl", "AsotifoEaAl"),
}
PATTERN_FORM = {p: f for f, ps in DERIVED_FORM.items() for p in ps}
# farahidi's proclitic labels (in Buckwalter) -> QAC part-of-speech tags; a clitic that
# bundles several (wa + al) gets them joined by "+"
PROCLITIC_POS = [("AltEryf", "DET"), ("ETf", "CONJ"), ("jr", "P"), ("AbtdA'", "EMPH"), ("twkyd", "EMPH"),
                 ("l>mr", "IMPV"), ("Al>mr", "IMPV"), ("nSb", "PRP"), ("mstqbl", "FUT"), ("AstfhAm", "INTG")]


def proclitic_pos(description: str | None, bw) -> str:
    tags = []
    for part in bw(description or "").split("+"):
        tag = next((t for k, t in PROCLITIC_POS if k in part), None)
        if tag and tag not in tags:
            tags.append(tag)
    return "+".join(tags) or "P"


HAMZAS = re.compile("[\u0621\u0622\u0623\u0624\u0625\u0626]")
MARKS = re.compile("[\u064b-\u0652\u0670]")


# --------------------------------------------------------------------------
# farahidi (runs in worker processes)
# --------------------------------------------------------------------------

_W: dict = {}


RAW_FIELDS = ("voweled_word", "proclitic", "stem", "part_of_speech", "diac_pattern_stem", "pattern_stem", "lemma",
              "pattern_lemma", "root", "case_or_mood", "enclitic", "priority")


def canonical_analyzer():
    """farahidi's Analyzer with its raw readings in one fixed order. Its own order comes
    partly from iterating sets of strings (candidate roots, clitic splits), so it changes
    with the hash seed, which differs in every process; ties in h02's choice and in the
    disambiguator's lemma order then fell differently from run to run. The disambiguator
    reads the readings through the same method, so it gets the fixed order too."""
    import farahidi

    class CanonicalAnalyzer(farahidi.Analyzer):
        def _process_token(self, word):
            return sorted(super()._process_token(word),
                          key=lambda a: (tuple(getattr(a, f) for f in RAW_FIELDS), repr(a.morph), repr(a.inflection)))
    return CanonicalAnalyzer()


def _init_worker(qac_roots: set[str], lane_roots: set[str]) -> None:
    import farahidi
    from farahidi import translit
    _W.update(farahidi=farahidi, bw=translit.arabic_to_bw, an=canonical_analyzer(),
              qac=qac_roots, lane=lane_roots, cache={})
    _W["dis"] = farahidi.Disambiguator(analyzer=_W["an"])


def qac_root(root_ar: str | None, bw) -> str | None:
    """farahidi's root letters as a QAC root key: any hamza A, alif maqsura y."""
    if not root_ar:
        return None
    r = HAMZAS.sub("\u0627", MARKS.sub("", root_ar)).replace("\u0649", "\u064a")
    key = bw(r)
    return key if key and not set(key) - t07.QAC_CONSONANTS else None


def bare(s: str) -> str:
    return MARKS.sub("", t07.headword_form(s or ""))


def features_of(a, bw) -> tuple[str, list[str]]:
    """(pos, QAC-style feature list) of a farahidi analysis."""
    feats: list[str] = []
    typ = a.type or ""
    if a.pos == VERB:
        pos = "V"
        if a.tense in TENSE:
            feats.append(TENSE[a.tense])
        form = VERB_FORM.get(bw(a.lemma_pattern or ""))
        if form:
            feats.append(f"({form})")
        if a.voice == PASSIVE:
            feats.append("PASS")
        png = PERSON.get(a.person or "", "") + GENDER.get(a.gender or "", "") + NUMBER.get(a.number or "", "")
        if png:
            feats.append(png)
        return pos, feats
    if a.pos == PARTICLE:
        return "P", feats
    pos = "PN" if typ == PROPER else "N"
    pcpl = typ in ACT_PCPL or typ == PASS_PCPL
    if pcpl:
        feats += ["ACT" if typ in ACT_PCPL else "PASS", "PCPL"]
    elif typ.startswith(MASDAR):
        feats.append("VN")
    if pcpl or "VN" in feats:
        form = PATTERN_FORM.get(bw(a.lemma_pattern or "")) or PATTERN_FORM.get(bw(a.pattern or ""))
        if form:
            feats.append(f"({form})")
    gn = GENDER.get(a.gender or "", "") + NUMBER.get(a.number or "", "")
    if gn:
        feats.append(gn)
    return pos, feats


def choose(token: str, ctx_lemma: str | None):
    """The analysis kept for a token, and how many readings were left after the context."""
    cache, bw = _W["cache"], _W["bw"]
    if token not in cache:
        try:
            cache[token] = _W["an"].analyze(token)
        except Exception:   # noqa: BLE001 - a token the analyser cannot read: no analysis
            cache[token] = []
    allr = cache[token]
    if not allr:
        return None, 0

    def rank(ia):
        i, a = ia
        lt = 0 if ctx_lemma and a.lemma == ctx_lemma else 1 if ctx_lemma and bare(a.lemma) == bare(ctx_lemma) else 2
        r = qac_root(a.root, bw)
        rt = 0 if r in _W["qac"] else 1 if r and any(c in _W["lane"] for c in t07.candidates(r)) else 2 if r else 3
        if a.pos == PARTICLE and lt == 0:
            rt = 0
        return (lt, rt, i)
    ranked = sorted(enumerate(allr), key=rank)
    best = ranked[0][1]
    top = rank(ranked[0])[:1]
    left = {(a.lemma, a.root) for i, a in ranked if rank((i, a))[:1] == top}
    return best, len(left)


def analyse_hadith(job: tuple[str, list[str], list[bool]]) -> tuple[str, list, Counter]:
    """Worker: (hadith_key, tokens, need) -> rows per needed token."""
    key, tokens, need = job
    bw, stats = _W["bw"], Counter()
    ctx: list[str | None] = [None] * len(tokens)
    try:
        res = _W["dis"].analyze_text(" ".join(tokens))
        if len(res) == len(tokens):
            ctx = [r.lemma if r.analyzed else None for r in res]
        else:
            stats["hadith whose context tokens do not line up (no context used)"] += 1
    except Exception:   # noqa: BLE001
        stats["hadith the disambiguator failed on (no context used)"] += 1
    out = []
    for pos_i, (tok, nd) in enumerate(zip(tokens, need), 1):
        if not nd:
            continue
        a, left = choose(tok, ctx[pos_i - 1])
        if a is None:
            out.append((pos_i, None))
            continue
        pos, feats = features_of(a, bw)
        segs = []
        for af in a.proclitics:
            segs.append(("PREFIX", proclitic_pos(af.description, bw), af.form, None, None, None, None, []))
        root = qac_root(a.root, bw) if pos != "P" else None
        segs.append(("STEM", pos, a.stem or tok, bw(a.lemma), a.lemma, root,
                     MARKS.sub("", a.root or "") if root else None, feats))
        for af in a.enclitics:
            segs.append(("SUFFIX", "PRON", af.form, None, None, None, None, []))
        out.append((pos_i, (segs, left)))
    return key, out, stats


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def load_quran(con: sqlite3.Connection):
    lemmas = dict(con.execute("SELECT lemma_bw, lemma_ar FROM lemma"))
    roots = dict(con.execute("SELECT root_bw, root_ar FROM root"))
    segs: dict[int, list[tuple]] = defaultdict(list)
    for k, n, st, pos, form, lb, rb, f in con.execute(
            "SELECT word_id, segment_no, segment_type, pos, form_ar, lemma_bw, root_bw, features FROM morph "
            "ORDER BY word_id, segment_no"):
        segs[k].append((n, st, pos, form, lb or None, rb or None, f or ""))
    links: dict[tuple[int, int], tuple] = defaultdict(tuple)
    for k, n, sid in con.execute("SELECT word_id, segment_no, segment_id FROM lane_word_link ORDER BY rank"):
        links[(k, n)] += (sid,)
    words = []
    for k, text in con.execute("SELECT word_id, text FROM word WHERE kind = 'word' ORDER BY word_id"):
        st = [s for s in segs.get(k, []) if s[1] == "STEM"]
        words.append((k, text, st, tuple(frozenset(links.get((k, s[0]), ())) for s in st)))
    usable, defective = usable_forms(words)
    usable_caseless, _ = usable_forms(words, strip=True)
    return lemmas, roots, segs, usable, usable_caseless, defective


def usable_forms(words: list[tuple], strip: bool = False) -> tuple[dict[str, int], dict[str, int]]:
    """({form: first Quran word}, {defective spelling: first Quran word}) for the forms the Quran
    analyses one way (lemma and root of each stem) and links to one set of passages. words:
    (word_id, text, STEM segments as load_quran reads them, link set per stem), in Quran order.
    strip: the form without its final case vowel or tanween, for declinable stems only.
    The defective spellings (hlr.defective) are those of words whose stems are all particles,
    pronouns or demonstratives, kept only where the spelling is no Quran word's own form."""
    by_form: dict[str, set] = defaultdict(set)
    link_sets: dict[str, set] = defaultdict(set)
    first_word: dict[str, int] = {}
    d_form: dict[str, set] = defaultdict(set)
    d_links: dict[str, set] = defaultdict(set)
    d_first: dict[str, int] = {}
    for k, text, st, lk in words:
        f = caseless(hlr.norm(text)) if strip else hlr.norm(text)
        if strip and not all(s[2] in DECLINABLE for s in st):
            continue   # a particle's final vowel is not a case ending (awa is a-wa, not aw)
        an = tuple((s[4], s[5]) for s in st)
        by_form[f].add(an)
        link_sets[f].add(lk)
        first_word.setdefault(f, k)
        if not strip and st and not any(s[2] in DECLINABLE for s in st) and (d := hlr.defective(text)) != f:
            d_form[d].add(an)
            d_links[d].add(lk)
            d_first.setdefault(d, k)
    usable = {f: first_word[f] for f in by_form if len(by_form[f]) == 1 and len(link_sets[f]) == 1}
    defective = {d: d_first[d] for d in d_form
                 if d not in by_form and len(d_form[d]) == 1 and len(d_links[d]) == 1}
    return usable, defective


# a normalised form's final case vowel or tanween (a shadda before it stays: NFD puts the
# vowel first); QAC features that name the case, mood or tanween of the Quran word
CASE_END = re.compile("[\u064B-\u0650](\u0651?)$")
DECLINABLE = {"N", "PN", "ADJ", "IMPN", "V"}   # QAC tags whose final vowel can be a case or mood ending
CASE_FEATURES = re.compile("^(NOM|ACC|GEN|INDEF|MOOD:.*)$")
PERSON_NUMBER = re.compile("^[123]?[MF]?[SDP]?$")   # 3MS, MS, F, 3 ... (and an empty field)
# which analysis a reused form copies, best first (farahidi, not listed, between the list and the vote)
SOURCE_NARRATOR = "narrator 1.0"
# Words h01 marks inside a narrator's span that are no names (bare letters): yaEniy, qaAla, and a
# kinship word with a pronoun (abiyhi, jad~ihi, um~ihi, Eam~ihi, axiyhi, abiyhaA, abiyhimaA, abaAhu,
# jad~atihi). They keep their analysis and their Lane link (the user, 2026-12-23: names only).
NOT_NAMES = frozenset({
    "\u064a\u0639\u0646\u064a", "\u0642\u0627\u0644", "\u0623\u0628\u064a\u0647", "\u062c\u062f\u0647",
    "\u0623\u0645\u0647", "\u0639\u0645\u0647", "\u0623\u062e\u064a\u0647", "\u0623\u0628\u064a\u0647\u0627",
    "\u0623\u0628\u064a\u0647\u0645\u0627", "\u0623\u0628\u0627\u0647", "\u062c\u062f\u062a\u0647"})
MARKS = re.compile("[\u064B-\u0652\u0670\u0640]")


def narrator_name(text: str, narrator: int) -> bool:
    """A token of a narrator's name (h01's narrator > 0), but not one of the few words in NOT_NAMES."""
    return narrator > 0 and MARKS.sub("", unicodedata.normalize("NFC", text or "")) not in NOT_NAMES


REUSE_ORDER = {QURAN: 0, QURAN_CASELESS: 1, gr.SOURCE_LIST: 2, av.SOURCE: 4, lhl.SOURCE: 5}


def reused_features(features: str) -> list[str]:
    """A copied stem's features, without its segment type and pos, and without case, mood,
    person, number and gender, which the reusing token may not share."""
    return [x for x in features.split("|")[2:] if not (CASE_FEATURES.match(x) or PERSON_NUMBER.match(x))]


def reuse_segments(token: str, r: fr.Reuse, stem_row: tuple) -> list[tuple]:
    """A form-reuse match as segments: its proclitics, the copied stem with the token's own
    letters, a pronoun suffix. stem_row is a hadith_morph row (or the word list's, built alike)."""
    pre, stem, enc = fr.split(token, r)
    segs = []
    if pre:
        segs.append(("PREFIX", fr.clitic_tags(pre), pre, None, None, None, None, []))
    _k, _p, _n, _st, pos, _f, lb, la, rb, ra, feats, _src = stem_row
    segs.append(("STEM", pos, stem, lb, la, rb, ra, reused_features(feats)))
    if enc:
        segs.append(("SUFFIX", "PRON", enc, None, None, None, None, []))
    return segs


def caseless(form: str) -> str:
    return CASE_END.sub(r"\1", form)


def bw_to_ar(key: str) -> str:
    return "".join(chr(BUCKWALTER[c]) for c in key if c in BUCKWALTER)


WEAK = str.maketrans("wyA", "###")
SPELLING = str.maketrans({"Y": "y", ">": "'", "<": "'", "&": "'", "}": "'"})


class QuranLemmas:
    """Repairs a farahidi stem with the Quran's analysis of the same lemma: when the
    Quran gives one root to every lemma with these letters (and the same word class,
    verb or not), and farahidi's root is missing or differs only in a weak letter or
    hamza (kaana: kyn for kwn; ibn: bnw for bny; Allah: no root), the Quran's root is
    used, and its lemma when farahidi's has no vowels."""

    def __init__(self, con: sqlite3.Connection, lemmas: dict[str, str], qroots: dict[str, str]):
        self.qroots = qroots
        by: dict[tuple[str, bool], set[tuple[str, str]]] = defaultdict(set)
        for lb, rb, pos in con.execute("SELECT DISTINCT lemma_bw, root_bw, pos FROM morph "
                                       "WHERE segment_type = 'STEM' AND root_bw IS NOT NULL AND root_bw <> ''"):
            la = lemmas.get(lb)
            if la:
                by[(bare(la), pos == "V")].add((lb, rb))
        self.by = by

    def repair(self, stem: tuple, stats: Counter | None = None) -> tuple:
        st, pos, form, lb, la, rb, ra, feats = stem
        if st != "STEM" or pos == "P" or not la:
            return stem
        found = self.by.get((bare(la), pos == "V"), set())
        roots = {r for _, r in found}
        if len(roots) != 1:
            return stem
        q = next(iter(roots))
        if rb and rb != q and rb.translate(WEAK) != q.translate(WEAK):
            return stem
        if rb != q:
            if stats is not None:
                stats["tokens: farahidi root repaired from the Quran's lemma" + (" (it had none)" if not rb else "")] += 1
            if not MARKS.search(la) and len(found) == 1:
                lb = next(iter(found))[0]
                la = _LEMMAS.get(lb, la)
            rb, ra = q, self.qroots.get(q, ra)
        # the Quran's lemma when farahidi spells the same one with ya for alif maqsura or
        # another hamza seat (waHoy: QAC waHoY), so 07 finds the Quran's headword for it
        if lb and lb not in {l for l, _ in found}:
            same = {l for l, _ in found if l.translate(SPELLING) == lb.translate(SPELLING)}
            if len(same) == 1:
                lb = next(iter(same))
                la = _LEMMAS.get(lb, la)
                if stats is not None:
                    stats["tokens: farahidi lemma spelt as the Quran's (ya/alif maqsura, hamza seat)"] += 1
        return (st, pos, form, lb, la, rb, ra, feats)


_LEMMAS: dict[str, str] = {}


# the lookup's prefixes (lane_headword_lookup's own pieces) -> QAC tags, as for farahidi's clitics
PREFIX_TAGS = [(lhl.BI, "P"), (lhl.LI, "P"), (lhl.KA, "P"), (lhl.LA, "EMPH"), (lhl.SA, "FUT")]


def prefix_pos(pre: str) -> str:
    """QAC tags of the prefixes the headword lookup stripped (wa-bi-l- -> CONJ+P+DET)."""
    for c in lhl.CONJ:
        for p, tag in [("", "")] + PREFIX_TAGS:
            for a in ("", lhl.ARTICLE, lhl.ARTICLE_AFTER_LI):
                if re.fullmatch(c + p + a, pre):
                    return "+".join(t for t in ("CONJ" if c else "", tag, "DET" if a else "") if t) or "P"
    return "P"


def fallback_segments(m, bw) -> list[tuple]:
    """A headword-lookup match as segments: its prefixes, the stem it matched, a pronoun suffix.
    The lookup's passages depend on these (ka-anna-hum and anna-hunna share the stem anna but
    not the passages), so they are part of the stored analysis."""
    segs = []
    if m.prefixes:
        segs.append(("PREFIX", prefix_pos(m.prefixes), m.prefixes, None, None, None, None, []))
    segs.append(("STEM", m.pos, m.stem, bw(m.lemma_ar) if m.lemma_ar else None, m.lemma_ar or None,
                 m.root_bw, m.root_ar, []))
    pron = m.suffix.split("|")[0]
    if pron:
        segs.append(("SUFFIX", "PRON", pron, None, None, None, None, []))
    return segs


def one_link_set(links: dict[tuple[str, int], list[tuple]], morph_rows: list[tuple], stats: Counter) -> list[tuple]:
    """The app stores each distinct analysis once with its links, so every token with the same
    analysis must have the same passages. A fallback token whose analysis another token has with
    other passages takes theirs (the set most tokens have; then the first in key order)."""
    seg: dict[tuple[str, int], list] = defaultdict(list)
    for r in morph_rows:
        if (r[0], r[1]) in links:
            seg[(r[0], r[1])].append(r[3:])
    groups: dict[tuple, list[tuple[str, int]]] = defaultdict(list)
    for t in sorted(links):
        groups[tuple(seg[t])].append(t)
    out = []
    for toks in groups.values():
        sets = Counter(tuple((r[3], r[4]) for r in links[t]) for t in toks)
        best = max(sets, key=lambda s: (sets[s], -min(i for i, t in enumerate(toks)
                                                      if tuple((r[3], r[4]) for r in links[t]) == s)))
        for t in toks:
            if tuple((r[3], r[4]) for r in links[t]) != best:
                stats["tokens: Lane headword fallback, passages unified with others of the same analysis"] += 1
            n = links[t][0][2]
            out += [(t[0], t[1], n, sid, rule, r) for r, (sid, rule) in enumerate(best, 1)]
    return out


def lemma_for_stem(lemmas: dict, lb: str, features: list[str]) -> str | None:
    """07's lemma for a QAC stem (its plural-lemma rule and Hafs's huzuw for huzu' included)."""
    if lb in t07.QAC_PLURAL_LEMMA and t07.plural_or_dual(features) and t07.QAC_PLURAL_LEMMA[lb] in lemmas:
        return lemmas[t07.QAC_PLURAL_LEMMA[lb]]
    return t07.dictionary_spelling(lb, lemmas.get(lb))


def wilson(x: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return c - h, c + h


LINK_FILES = re.compile(r"^hadith-(roots|words-[a-z0-9]+)\.csv$")
ROOT_FIELDS = ["root_bw", "entry_id", "segment_id", "rule", "lane_key"]
WORD_FIELDS = ["hadith_key", "position", "segment_no", "segment_id", "rule", "rank"]


def link_files(new_links: list[tuple], link_rows: list[tuple]) -> dict[str, bytes]:
    """hadith-roots.csv, and hadith-words-<collection>.csv for each collection."""
    out = {"hadith-roots.csv": dict_text.csv_bytes(ROOT_FIELDS, [dict(zip(ROOT_FIELDS, r)) for r in sorted(
        new_links, key=lambda r: (r[0], r[1], r[2] or 0))])}
    by_coll: dict[str, list[tuple]] = {}
    for r in link_rows:
        by_coll.setdefault(collection(r[0]), []).append(r)
    for coll, rows in sorted(by_coll.items()):
        rows.sort(key=lambda r: (hadith_order(r[0]), r[1], r[2], r[5], r[3]))
        out[f"hadith-words-{coll}.csv"] = dict_text.csv_bytes(WORD_FIELDS, [dict(zip(WORD_FIELDS, r)) for r in rows])
    return out


def hadith_order(key: str) -> tuple:
    """bukhari:12a -> ('bukhari', 12, 'a'): files in the collection's own order."""
    coll, _, num = key.partition(":")
    m = re.match(r"(\d*)(.*)", num)
    return coll, int(m[1]) if m[1] else -1, m[2]


def run(db: Path, workers: int, reports: Path = common.REPORTS_DIR, out_dir: Path | None = None,
        replace: bool = False) -> int:
    t0 = time.time()
    stats = Counter()
    print(f"{SCRIPT} v{VERSION}")
    data, err = t07.load(db)
    if err:
        print(f"  FAIL {err}")
        return 1
    _roots07, _words, lane, lane_ar, heads, _stems, passages, bodies = data
    con = common.connect(db)
    try:
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for t in ("hadith_word", "lane_word_link", "lane_root_link"):
            if t not in have:
                print(f"  FAIL missing table {t} (run h01 and 07 first)")
                return 1
        lemmas, qroots, qsegs, usable, usable_caseless, defective = load_quran(con)
        _LEMMAS.update(lemmas)
        ql = QuranLemmas(con, lemmas, qroots)
        root_links: dict[str, list[tuple[int, int | None]]] = defaultdict(list)
        for r, e, s in con.execute("SELECT root_bw, entry_id, segment_id FROM lane_root_link"):
            root_links[r].append((e, s))
        hadith: dict[str, list[tuple[int, str]]] = defaultdict(list)
        word_info: dict[tuple[str, int], tuple[str, str, int]] = {}
        for k, p, text, part, nar in con.execute(
                "SELECT hadith_key, position, text, part, narrator FROM hadith_word ORDER BY hadith_key, position"):
            hadith[k].append((p, text))
            word_info[(k, p)] = (text, part or "other", nar or 0)
        headword_ar = dict(con.execute("SELECT id, headword_ar FROM dict_segment"))
    finally:
        con.close()
    lane_roots = set(lane)  # Lane keys; a QAC key is tested through t07.candidates()

    listed, err = gr.word_list()
    if err:
        print(f"  FAIL {err}")
        return 1
    list_rows = {}
    for f_, e in listed.items():
        la = lemmas.get(e.lemma_bw) or e.lemma_ar
        ra = (qroots.get(e.root_bw) or bw_to_ar(e.root_bw)) if e.root_bw else None
        list_rows[f_] = ("", 0, 1, "STEM", e.pos, f_, e.lemma_bw, la, e.root_bw, ra,
                         "|".join(["STEM", f"POS:{e.pos}"] + e.features), gr.SOURCE_LIST)
    steps: dict[str, Counter] = defaultdict(Counter)   # step outcome -> part -> tokens

    # ---- 1 Quran forms: the whole vowelled form (without the final case vowel or tanween only
    # for tokens farahidi then has no reading for: below); 1c the word list
    morph_rows: list[tuple] = []
    quran_tok: dict[tuple[str, int], str] = {}
    caseless_tok: dict[tuple[str, int], str] = {}
    list_tok: list[tuple[str, int]] = []
    narrator_tok: list[tuple[str, int]] = []
    jobs = []
    for k, toks in hadith.items():
        need = []
        for p, text in toks:
            if narrator_name(text, word_info[(k, p)][2]):   # 0: a narrator's name, no analysis
                narrator_tok.append((k, p))
                need.append(False)
                continue
            f = hlr.norm(text)
            w = usable.get(f)
            if w is None and (w := defective.get(f)):
                stats["tokens: Quran form, a function word without the Quran's dagger alif"] += 1
            is_listed = not w and fr.nfc(text) in list_rows
            if w:
                quran_tok[(k, p)] = w
            elif is_listed:
                list_tok.append((k, p))
            elif (c := usable_caseless.get(caseless(f))):
                caseless_tok[(k, p)] = c   # a candidate until farahidi has had its turn
            need.append(not w and not is_listed)
        jobs.append((k, [t for _, t in toks], need))
    stats["tokens"] = sum(len(v) for v in hadith.values())
    stats["tokens: Quran form"] = len(quran_tok)

    def add_quran(k: str, p: int, w: int, src: str) -> None:
        for n, st, pos, form, lb, rb, f in qsegs[w]:
            if src == QURAN_CASELESS:   # the token's case or mood is not the Quran word's
                f = "|".join(x for x in f.split("|") if not CASE_FEATURES.match(x))
            morph_rows.append((k, p, n, st, pos, form, lb, lemmas.get(lb) if lb else None, rb,
                               qroots.get(rb) if rb else None, f, src))
    for (k, p), w in quran_tok.items():
        add_quran(k, p, w, QURAN)

    def add(k: str, p: int, segs: list[tuple], source_of: str, stem_source: str | None = None) -> None:
        for n, (st, pos, form, lb, la, rb, ra, feats) in enumerate(segs, 1):
            f = "|".join([st, f"POS:{pos}"] + feats)
            morph_rows.append((k, p, n, st, pos, form, lb, la, rb, ra, f,
                               stem_source if stem_source and st == "STEM" else source_of))

    # ---- 0 narrators' names: a name, no root, no Lane link (Lane explains words, not people)
    for k, p in narrator_tok:
        text, part, _ = word_info[(k, p)]
        steps["0 a narrator's name (h01): no Lane link"][part] += 1
        add(k, p, [("STEM", "PN", text, None, None, None, None, [])], SOURCE_NARRATOR)
    stats["tokens: a narrator's name"] = len(narrator_tok)

    # ---- 1c the reviewed word list, before farahidi: its forms are ones farahidi misreads or
    # has no reading for
    for k, p in list_tok:
        text, part, _ = word_info[(k, p)]
        row = list_rows[fr.nfc(text)]
        steps["1c word list"][part] += 1
        add(k, p, [("STEM", row[4], text, row[6], row[7], row[8], row[9], row[10].split("|")[2:])], gr.SOURCE_LIST)

    # ---- 2 farahidi, in parallel
    print(f"  {len(quran_tok):,} of {stats['tokens']:,} tokens take a Quran word's analysis; farahidi for the rest "
          f"({workers} workers)")
    fa_rows: dict[tuple[str, int], tuple] = {}
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                             initargs=(set(qroots), lane_roots)) as ex:
        done = 0
        for k, out, st in ex.map(analyse_hadith, jobs, chunksize=40):
            stats.update(st)
            for p, val in out:
                fa_rows[(k, p)] = val
            done += 1
            if done % 2000 == 0:
                print(f"  ... {done:,} of {len(jobs):,} hadith ({time.time() - t0:,.0f} s)")
    import farahidi
    from farahidi.translit import arabic_to_bw as bw
    src = f"farahidi {farahidi.__version__}"
    print(f"  loading CAMeL Tools and Qalsadi ({time.time() - t0:,.0f} s)")
    vote = av.Voter()
    replaced: Counter = Counter()                      # (form, farahidi root, new root) -> tokens
    unanalysed: list[tuple[str, int]] = []
    gaps: list[tuple[str, int]] = []                   # left by steps 4 and 5

    def opinion_stem(o: av.Opinion, form: str) -> tuple:
        la = o.lemma_ar or None
        return ("STEM", o.pos, form, bw(la) if la else None, la, o.root_bw,
                qroots.get(o.root_bw) or bw_to_ar(o.root_bw), [])

    # ---- 2 farahidi, and 3 its root put to CAMeL and Qalsadi
    for (k, p), val in sorted(fa_rows.items()):
        text, part, _ = word_info[(k, p)]
        if val is None:
            stats["tokens: farahidi has no analysis"] += 1
            if (k, p) in caseless_tok:
                stats["tokens: ... a Quran form without the case ending"] += 1
                add_quran(k, p, caseless_tok[(k, p)], QURAN_CASELESS)
            else:
                unanalysed.append((k, p))
            continue
        segs, left = val
        stats["tokens: farahidi"] += 1
        if left > 1:
            stats["tokens: farahidi, more than one reading left after the context"] += 1
        segs = [ql.repair(seg, stats) for seg in segs]
        stem_source = None
        i = next(i for i, s in enumerate(segs) if s[0] == "STEM")
        rb = segs[i][5]
        # overruled() is None whenever CAMeL agrees (weak letters as equal), so ask Qalsadi only then
        if rb and vote.contradicts(text, rb):
            o = vote.overruled(text, rb)
            if o is None:
                steps["3 farahidi: CAMeL alone gives another root (kept)"][part] += 1
            else:
                steps["3 farahidi: overruled by CAMeL and Qalsadi (stem replaced)"][part] += 1
                replaced[(bw(text), rb, o.root_bw)] += 1
                segs[i] = opinion_stem(o, segs[i][2])
                stem_source = av.SOURCE   # farahidi's prefixes and suffixes stay
        add(k, p, segs, src, stem_source)

    # ---- 4 Lane headword fallback, 5 CAMeL and Qalsadi agree; names skipped
    print(f"  {len(unanalysed):,} tokens unanalysed: Lane headwords, then CAMeL and Qalsadi ({time.time() - t0:,.0f} s)")
    idx = lhl.HeadwordIndex(passages, lane_ar, headword_ar)
    forms = lhl.name_forms([t for t, _, nar in word_info.values() if nar > 0])
    fallback_links: dict[tuple[str, int], list[tuple]] = {}
    for k, p in unanalysed:
        text, part, nar = word_info[(k, p)]
        if nar > 0 or lhl.is_name(text, forms):
            steps["4 names skipped"][part] += 1
            continue
        m = idx.lookup(text)
        if m:
            if vote.overruled(text, m.root_bw) is None:
                steps["4 Lane headword fallback kept"][part] += 1
                segs = fallback_segments(m, bw)
                add(k, p, segs, lhl.SOURCE)
                n = next(i for i, sg in enumerate(segs, 1) if sg[0] == "STEM")
                fallback_links[(k, p)] = [(k, p, n, sid, m.rule, r) for r, sid in enumerate(m.passages, 1)]
                continue
            steps["4 Lane headword fallback overruled"][part] += 1
        o = vote.agreed(text)
        if o is None:
            gaps.append((k, p))
            continue
        steps["5 CAMeL and Qalsadi agree" + ("" if o.lemma_ar else " (no lemma: no word link)")][part] += 1
        add(k, p, [opinion_stem(o, text)], av.SOURCE)

    # ---- 7 form reuse, 8 names (the word list, step 6 until v1.9, is now step 1c)
    print(f"  {len(gaps):,} tokens left: form reuse, names ({time.time() - t0:,.0f} s)")
    reuse, canon = fr.FormIndex(), {}
    for row in [r for r in morph_rows if r[3] == "STEM" and r[11] != SOURCE_NARRATOR] + list(list_rows.values()):
        form = word_info[(row[0], row[1])][0] if row[0] else row[5]
        reuse.add(form, row[8], row[7], row[4])
        key, rank = (row[8], fr.letters(row[7] or ""), row[4]), (REUSE_ORDER.get(row[11], 3), row[0], row[1])
        if key not in canon or rank < canon[key][0]:
            canon[key] = (rank, row)
    reused_from: dict[tuple[str, int], str] = {}
    rest = []
    for k, p in gaps:
        text, part, _ = word_info[(k, p)]
        r = reuse.lookup(text)
        if r is None:
            rest.append((k, p))
            continue
        src_row = canon[(r.root_bw, fr.letters(r.lemma_ar), r.pos)][1]
        steps["7 form reuse" + (" (a- question)" if r.step.startswith("a-") else "")][part] += 1
        segs = reuse_segments(text, r, src_row)
        add(k, p, segs, fr.SOURCE)
        reused_from[(k, p)] = src_row[11]
        if src_row[11] == lhl.SOURCE and fallback_links.get((src_row[0], src_row[1])):
            n = next(i for i, sg in enumerate(segs, 1) if sg[0] == "STEM")
            fallback_links[(k, p)] = [(k, p, n, sid, rule, rk) for _k, _p, _n, sid, rule, rk
                                      in fallback_links[(src_row[0], src_row[1])]]
    names = gr.NameList()
    quran_word = {(r[0], r[1]) for r in morph_rows if r[3] == "STEM" and r[11] == QURAN and r[4] != "PN"}
    for (k, p), (text, _, _) in word_info.items():
        prev = word_info.get((k, p - 1))
        names.add_context(text, prev[0] if prev else None, quran_word=(k, p) in quran_word)
    for k, p in rest:
        text, part, _ = word_info[(k, p)]
        prev = word_info.get((k, p - 1))
        if gr.after_introducer(text, prev[0] if prev else None):
            step = "8 name: after ibn / abuu / banii / dhuu ..."
        elif names.has(text):
            step = "8 name: a name seen after one elsewhere"
        elif vote.proper_noun(text):
            step = "8 name: CAMeL reads only a proper noun"
        else:
            steps["9 left unanalysed"][part] += 1
            continue
        steps[step][part] += 1
        add(k, p, [("STEM", "PN", text, None, None, None, None, [])], gr.SOURCE_NAME)

    # ---- 2e w/y twin roots of machine-analysed stems
    print(f"  w/y twin roots ({time.time() - t0:,.0f} s)")
    twin_moves = twin_roots(morph_rows, word_info, reused_from, {src, av.SOURCE}, passages, headword_ar, root_links,
                            (lane, lane_ar, heads), qroots, bw, stats)

    # ---- 3 Lane: roots
    new_roots = {r[8]: r[9] for r in morph_rows if r[8] and r[8] not in root_links and r[3] == "STEM"}
    res = t07.link(new_roots, lane, lane_ar, heads)
    stats["roots: new (not in the Quran)"] = len(new_roots)
    stats["roots: new, linked to Lane"] = len(res.rule_of)
    stats["roots: new, ambiguous (not linked)"] = len(res.ambiguous)
    for e in res.errors:
        stats[f"roots: link() check failed: {e[:60]}"] += 1
    # the letters check fails for a root whose letters farahidi and Lane spell apart: keep the
    # links of the roots that passed it
    bad = set()
    for e in res.errors:
        m = re.search(r"\[(.*)\]", e)
        if m:
            bad |= set(re.findall(r"'([^']+)'", m.group(1)))
    new_links = [l for l in res.links if l[0] not in bad]
    for r, e, s, *_ in new_links:
        root_links[r].append((e, s))

    # ---- 3 Lane: stems
    overrides, err = t07.word_overrides()
    if err:
        print(f"  FAIL {err}")
        return 1
    q_stems, f_stems, v_stems, g_stems, rq_stems, rf_stems = [], [], [], [], [], []
    for k, p, n, st, pos, form, lb, la, rb, ra, f, source in morph_rows:
        # the fallback links its own passages; a form reusing a fallback stem has them copied
        if st != "STEM" or not rb or source == lhl.SOURCE or (source == fr.SOURCE and (k, p) in fallback_links):
            continue
        feats = f.split("|")
        if source == gr.SOURCE_LIST or (source == fr.SOURCE and reused_from[(k, p)] in (QURAN, QURAN_CASELESS,
                                                                                         gr.SOURCE_LIST)):
            lar = lemma_for_stem(lemmas, lb, feats) or la   # QAC lemmas: 07's overrides apply
            if lar:
                (g_stems if source == gr.SOURCE_LIST else rq_stems).append(
                    t07.Stem(f"{k}#{p}", n, pos, feats, lb or "", lar, rb))
        elif source == fr.SOURCE:
            if la:
                rf_stems.append(t07.Stem(f"{k}#{p}", n, pos, feats, lb or "", la, rb))
        elif source in (QURAN, QURAN_CASELESS):
            lar = lemma_for_stem(lemmas, lb, feats)
            if lar:
                q_stems.append(t07.Stem(f"{k}#{p}", n, pos, feats, lb or "", lar, rb))
        elif la:
            (v_stems if source == av.SOURCE else f_stems).append(t07.Stem(f"{k}#{p}", n, pos, feats, lb or "", la, rb))
    q_rows, q_stats, _ = t07.link_words(q_stems, root_links, passages, bodies, overrides)
    f_rows, f_stats, _ = t07.link_words(f_stems, root_links, passages, bodies)
    v_rows, v_stats, _ = t07.link_words(v_stems, root_links, passages, bodies)
    g_rows, g_stats, _ = t07.link_words(g_stems, root_links, passages, bodies, overrides)
    rq_rows, rq_stats, _ = t07.link_words(rq_stems, root_links, passages, bodies, overrides)
    rf_rows, rf_stats, _ = t07.link_words(rf_stems, root_links, passages, bodies)
    link_rows = []
    for key, n, sid, rule, rank in q_rows + f_rows + v_rows + g_rows + rq_rows + rf_rows:
        k, p = key.rsplit("#", 1)
        link_rows.append((k, int(p), n, sid, rule, rank))
    link_rows += one_link_set(fallback_links, morph_rows, stats)
    for name, st_ in (("Quran form", q_stats), ("farahidi", f_stats), ("CAMeL + Qalsadi", v_stats),
                      ("word list", g_stats), ("form reuse", rq_stats + rf_stats)):
        for rule, v in st_.items():
            stats[f"stems ({name}): {rule}"] += v
    copied = sum(1 for t in fallback_links if reused_from.get(t) == lhl.SOURCE)
    stats["stems (Lane headword fallback): headword"] = len(fallback_links) - copied
    stats["stems (form reuse): passages copied from a Lane headword fallback stem"] = copied

    # ---- check: farahidi path on Quran-form tokens (whole form only)
    stats["tokens: without a whole Quran form but with a caseless one (used only when farahidi has none)"] = len(caseless_tok)
    exact = {f"{k}#{p}" for k, p in quran_tok}
    agree = check_agreement(hadith, quran_tok, [r for r in q_rows if r[0] in exact], root_links, passages, bodies,
                            set(qroots), lane_roots, ql)

    # ---- write: data/text first (if it holds other links, nothing is written); then the database, where
    # other sessions may be reading (wait for them, up to 10 minutes)
    try:
        written = dict_text.write_files(out_dir or dict_text.folder_for(db, "lane"), link_files(new_links, link_rows),
                                        replace, LINK_FILES)
    except SystemExit as e:
        print(f"  FAIL {e}")
        return 1
    print(f"  data/text: {written}")
    con = common.connect(db)
    con.execute("PRAGMA busy_timeout = 600000")
    try:
        with con:
            con.executescript("""
                DROP TABLE IF EXISTS hadith_morph;
                CREATE TABLE hadith_morph (
                    hadith_key   TEXT NOT NULL,
                    position     INTEGER NOT NULL,   -- hadith_word.position
                    segment_no   INTEGER NOT NULL,
                    segment_type TEXT NOT NULL CHECK (segment_type IN ('PREFIX', 'STEM', 'SUFFIX')),
                    pos          TEXT NOT NULL,      -- QAC tag (V, N, PN, P, ... )
                    form_ar      TEXT NOT NULL,
                    lemma_bw     TEXT,               -- QAC lemma (quran_form) or farahidi lemma in Buckwalter
                    lemma_ar     TEXT,               -- vowelled lemma
                    root_bw      TEXT,               -- QAC root key
                    root_ar      TEXT,
                    features     TEXT NOT NULL,      -- QAC-style, | separated
                    source       TEXT NOT NULL,      -- quran_form, or the analyser and its version
                    PRIMARY KEY (hadith_key, position, segment_no)) WITHOUT ROWID;
                DROP TABLE IF EXISTS hadith_lane_root_link;
                CREATE TABLE hadith_lane_root_link (   -- roots the Quran does not have; lane_root_link's columns
                    root_bw    TEXT NOT NULL, entry_id INTEGER NOT NULL, segment_id INTEGER,
                    rule       TEXT NOT NULL, lane_key TEXT NOT NULL,
                    PRIMARY KEY (root_bw, entry_id, segment_id));
                DROP TABLE IF EXISTS hadith_lane_word_link;
                CREATE TABLE hadith_lane_word_link (   -- lane_word_link's columns, token key split
                    hadith_key TEXT NOT NULL,
                    position   INTEGER NOT NULL,
                    segment_no INTEGER NOT NULL,
                    segment_id INTEGER NOT NULL,
                    rule       TEXT NOT NULL CHECK (rule IN ('verb_form', 'verb_headword', 'headword',
                               'listed_in_text', 'participle_verb_form', 'headword_letters',
                               'in_passage_text', 'override')),
                    rank       INTEGER NOT NULL,
                    PRIMARY KEY (hadith_key, position, segment_no, segment_id)) WITHOUT ROWID;
            """)
            con.executemany("INSERT INTO hadith_morph VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", morph_rows)
            con.executemany("INSERT INTO hadith_lane_root_link VALUES (?,?,?,?,?)", new_links)
            con.executemany("INSERT INTO hadith_lane_word_link VALUES (?,?,?,?,?,?)", link_rows)
            root = common.PROJECT_ROOT if db.resolve().is_relative_to(common.PROJECT_ROOT) else db.parent
            common.record_provenance(con, ["hadith_morph", "hadith_lane_root_link", "hadith_lane_word_link"],
                                     [db], root, SCRIPT, VERSION)
    finally:
        con.close()
    reports.mkdir(parents=True, exist_ok=True)
    write_sample(reports / SAMPLE, link_rows, morph_rows, passages)
    per_coll = Counter(collection(k) for k, _ in word_info)
    write_report(reports / REPORT, stats, agree, link_rows, morph_rows, steps, replaced, per_coll, time.time() - t0,
                 twin_moves)
    return 0


def twin_roots(morph_rows: list[tuple], word_info: dict, reused_from: dict, machine: set[str], passages: dict,
               headword_ar: dict, root_links: dict, lane_data: tuple, qroots: dict, bw, stats: Counter) -> Counter:
    """Step 2e: machine-analysed stems moved to their w/y twin root, in place in [morph_rows]. Returns
    (lemma_bw, root, twin, rule) -> tokens."""
    lane, lane_ar, heads = lane_data
    cache: dict[str, list] = {}

    def link_root(r: str) -> list:
        """A root the Quran lacks, linked as step 3 will link it, for the decision only."""
        if r not in cache:
            res = t07.link({r: qroots.get(r) or bw_to_ar(r)}, lane, lane_ar, heads)
            cache[r] = [] if res.errors else [(e, s) for _r, e, s, *_ in res.links]
        return cache[r]

    def is_machine(row: tuple) -> bool:
        return row[11] in machine or (row[11] == fr.SOURCE and reused_from.get((row[0], row[1])) in machine)

    hollow, _ = tr.hollow_moves((r[7], r[8], r[9] or "", word_info[(r[0], r[1])][0]) for r in morph_rows
                                if r[3] == "STEM" and r[4] == "V" and r[7] and r[8])
    dec = tr.Decider(passages, headword_ar, root_links, link_root, t07.first_verb_passage)
    moves: Counter = Counter()
    for i, row in enumerate(morph_rows):
        k, p, n, st, pos, form, lb, la, rb, ra, f, source = row
        if st != "STEM" or not rb or not la or not any(c in tr.SWAP for c in rb) or not is_machine(row):
            continue
        new, why = (hollow.get((la, rb)), "hollow") if pos == "V" else (None, "")
        if not new and pos in ("N", "V", "ADJ"):
            new, why = dec.decide(la, rb, pos == "V", t07.verb_form(f.split("|")), word_info[(k, p)][0])
        if new:
            morph_rows[i] = (k, p, n, st, pos, form, lb, la, new, qroots.get(new) or bw_to_ar(new), f, source)
            moves[(lb or bw(la), rb, new, why)] += 1
            stats[f"tokens: moved to the w/y twin root ({why})"] += 1
    return moves


def check_agreement(hadith, quran_tok, q_rows, root_links, passages, bodies, qroots, lane_roots, ql):
    """The farahidi path on a fixed sample of Quran-form tokens with a linked stem."""
    first: dict[str, int] = {}
    for key, n, sid, rule, rank in q_rows:
        if rank == 1:
            first.setdefault(key, sid)
    keys = sorted(first)
    sample = set(random.Random(SEED).sample(keys, min(3000, len(keys))))
    by_h: dict[str, set[int]] = defaultdict(set)
    for key in sample:
        k, p = key.rsplit("#", 1)
        by_h[k].add(int(p))
    _init_worker(qroots, lane_roots)
    stems = []
    for k, ps in by_h.items():
        toks = [t for _, t in hadith[k]]
        _, out, _ = analyse_hadith((k, toks, [i + 1 in ps for i in range(len(toks))]))
        for p, val in out:
            if not val:
                continue
            for n, seg in enumerate(val[0], 1):
                st, pos, form, lb, la, rb, ra, feats = ql.repair(seg)
                if st == "STEM" and rb and la:
                    stems.append(t07.Stem(f"{k}#{p}", n, pos, ["STEM", f"POS:{pos}"] + feats, lb or "", la, rb))
    rows, _, _ = t07.link_words(stems, root_links, passages, bodies)
    f_first = {}
    for key, n, sid, rule, rank in rows:
        if rank == 1:
            f_first.setdefault(key, sid)
    same = sum(1 for key in sample if f_first.get(key) == first[key])
    entry_of = {p.id: e for e, ps in passages.items() for p in ps}
    same_entry = sum(1 for key in sample if key in f_first and entry_of.get(f_first[key]) == entry_of.get(first[key]))
    return len(sample), same, same_entry, sum(1 for key in sample if key in f_first)


def write_sample(path: Path, link_rows, morph_rows, passages) -> None:
    """Per source and rule, machine-analysed stems only: 40 links (all of a smaller rule), fixed
    seed; Buckwalter."""
    seg = {p.id: p for ps in passages.values() for p in ps}
    stem = {(r[0], r[1], r[2]): r for r in morph_rows if r[3] == "STEM"}
    by_rule = defaultdict(list)
    for k, p, n, sid, rule, rank in link_rows:
        m = stem.get((k, p, n))
        if m and m[11] not in (QURAN, QURAN_CASELESS) and rank == 1:
            by_rule[(m[11].split(" ")[0], rule)].append((k, p, n, sid))
    lines = ["id\tsource\trule\thadith_key\tposition\tpos\tfeatures\tlemma_bw\troot_bw\tsegment_id\theadword_bw\t"
             "itype\tjudgment\tnote"]
    rnd = random.Random(SEED)
    for source, rule in sorted(by_rule):
        items = sorted(by_rule[(source, rule)])
        for i, (k, p, n, sid) in enumerate(rnd.sample(items, min(40, len(items))), 1):
            m = stem[(k, p, n)]
            ps = seg.get(sid)
            lines.append(f"{source[:3]}-{rule[:3]}{i}\t{m[11]}\t{rule}\t{k}\t{p}\t{m[4]}\t{m[10]}\t{m[6]}\t{m[8]}\t"
                         f"{sid}\t{ps.bw if ps else ''}\t{ps.itype if ps else ''}\t\t")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def collection(hadith_key: str) -> str:
    """hadith_collection.id of a hadith key ('bukhari:1' -> 'bukhari')."""
    return hadith_key.split(":", 1)[0]


def write_report(path: Path, stats: Counter, agree, link_rows, morph_rows, steps, replaced, per_coll: Counter,
                 secs: float, twin_moves: Counter | None = None) -> None:
    n, same, same_entry, linked = agree
    lo, hi = wilson(same, n)
    lo2, hi2 = wilson(same_entry, n)
    lines = ["# h02 hadith analysis and Lane links (counts only)", "",
             f"Built {dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} by {SCRIPT} {VERSION} "
             f"in {secs:,.0f} s.", ""]
    for k, v in sorted(stats.items()):
        lines.append(f"- {k}: {v:,}")
    tokens_linked = len({(r[0], r[1]) for r in link_rows})
    linked_tok = {(r[0], r[1]) for r in link_rows}
    by_source: dict[tuple[str, int], str] = {}
    for r in morph_rows:
        if r[3] == "STEM" or (r[0], r[1]) not in by_source:
            by_source[(r[0], r[1])] = r[11]
    per, per_linked = Counter(by_source.values()), Counter(s for t, s in by_source.items() if t in linked_tok)
    lines += ["", "## Tokens by source (the stem's)", "", "| source | tokens | with a Lane passage |", "|---|---:|---:|"]
    for so, v in per.most_common():
        lines.append(f"| {so} | {v:,} | {per_linked[so]:,} |")
    lines.append(f"| unanalysed | {stats['tokens'] - len(by_source):,} | 0 |")
    sources = [so for so, _ in per.most_common()]
    c_src: dict[str, Counter] = defaultdict(Counter)
    for (k, _), so in by_source.items():
        c_src[collection(k)][so] += 1
    c_linked = Counter(collection(k) for k, _ in linked_tok)
    lines += ["", "## Per collection", "", "| collection | tokens | with a Lane passage | " + " | ".join(sources)
              + " | unanalysed |", "|---|---:|---:|" + "---:|" * (len(sources) + 1)]
    for coll in sorted(per_coll):
        nc = per_coll[coll]   # not n: that is the check's sample size, printed below
        lines.append(f"| {coll} | {nc:,} | {c_linked[coll]:,} ({100 * c_linked[coll] / max(1, nc):.1f}%) | "
                     + " | ".join(f"{c_src[coll][so]:,}" for so in sources)
                     + f" | {nc - sum(c_src[coll].values()):,} |")
    parts = ["isnad", "matn", "other"]
    lines += ["", "## Steps 0, 1c and 3-9 by part of the hadith", "", "| step | " + " | ".join(parts) + " | all |",
              "|---" * (len(parts) + 2) + "|"]
    for step in sorted(steps):
        c = steps[step]
        lines.append(f"| {step} | " + " | ".join(f"{c[x]:,}" for x in parts) + f" | {sum(c.values()):,} |")
    lines += ["", f"## farahidi roots replaced (CAMeL and Qalsadi agree on another), {len(replaced):,} forms, "
                  f"{sum(replaced.values()):,} tokens", "", "| form (Buckwalter) | farahidi root | new root | tokens |",
              "|---|---|---|---:|"]
    for (form, old, new), v in sorted(replaced.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"| {form.replace('|', '/')} | {old} | {new} | {v:,} |")
    twin_moves = twin_moves or Counter()
    lines += ["", f"## Step 2e: stems moved to the w/y twin root, {len(twin_moves):,} (lemma, root) pairs, "
                  f"{sum(twin_moves.values()):,} tokens", "", "| lemma (Buckwalter) | root | twin | rule | tokens |",
              "|---|---|---|---|---:|"]
    for (lemma, old, new, why), v in sorted(twin_moves.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"| {lemma.replace('|', '/')} | {old} | {new} | {why} | {v:,} |")
    lines += ["", f"- tokens with a Lane passage: {tokens_linked:,} of {stats['tokens']:,} "
                  f"({100 * tokens_linked / max(1, stats['tokens']):.1f}%)", "",
              "## Check: farahidi path against the Quran analysis", "",
              f"Fixed-seed sample (seed {SEED}) of {n:,} Quran-form tokens with a linked stem. The farahidi path "
              f"gives a first passage for {linked:,}.", "",
              f"- same first passage: {same:,} ({100 * same / max(1, n):.1f}%, Wilson 95% {100 * lo:.1f}-{100 * hi:.1f})",
              f"- same Lane entry: {same_entry:,} ({100 * same_entry / max(1, n):.1f}%, Wilson 95% {100 * lo2:.1f}-{100 * hi2:.1f})",
              "", "These are the common words the Quran also has; the farahidi path is used only for the other "
              "words, whose agreement is not measured by this check. The per-rule sample for judging by hand "
              "is h02_link_sample.tsv."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", type=Path, default=common.CONTENT_DB, help="content database (default: the project's)")
    ap.add_argument("--reports", type=Path, default=common.REPORTS_DIR, help="folder for the report and sample")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--replace", action="store_true", help="overwrite different link files (the user's yes)")
    a = ap.parse_args()
    return run(a.db, a.workers, a.reports, replace=a.replace)


if __name__ == "__main__":
    sys.exit(main())
