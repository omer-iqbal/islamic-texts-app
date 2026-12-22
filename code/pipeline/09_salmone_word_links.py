"""09 - The Salmone passages of each word (06 imported them and linked the roots).

The Word page shows, for a word of the Quran or hadith, what Salmone has for that
word, not the whole article of its root: its own entry, then the phrases that
contain it. The answer depends only on the word (root, lemma and kind), never on
where it stands, so it is stored once per word and a page always shows the same.

A word's kind, from its part of speech and features (the app works it out in the
same way: salmoneKind in salmone.dart):
    V1..V15     a verb of that form (no form given: 1)
    A1.. P1.. N1..   active participle, passive participle, verbal noun
    M           any other name (pos PN): found by its headword only. Umar is not
                the plural of Eumorap, though it is written like it
    W           any other word

Rules, the first that finds passages (only inside the root's linked articles)
    verbs: only verb entries
        headword      a verb of the form, headed by the lemma (a vowel Salmone
                      leaves open, "V", fits either); or, where QAC gives no
                      form, a verb of any form headed by it
        verb_form     the verbs of the form
    other words: never a verb entry by its headword
        headword      a noun entry headed by the lemma, or by another spelling
                      given in its heading. Final endings are not compared; a
                      final shadda decides (rabb before rab). A long a that one
                      side does not write is forgiven as 07 does for Lane
        participle    the entry headed "N. Ag.", "N. P." or "N. Ac." of the form
        plural        an entry whose heading lists the word as its plural
        verbal_noun   a verb entry whose heading lists the word as "n. ac.",
                      or among the words after it with no form of their own
                      ("n. ac. huzo', huzuw^"). QAC's huzuw and kufuw, which
                      Hafs reads with a waw, are compared as 07 spells them
                      for the dictionaries (huzu')
        of_verb       participles and verbal nouns: the verb of the form
        letters       a noun entry with the same letters, no vowel contradicting
    Several passages are kept only where the rule cannot tell them apart (two
    entries with one spelling).
    see               after an entry that only refers to another ("see II (a)"):
                      the entry it names, so that the page gives the meaning.
                      One level; the app says why it is shown
    phrase            besides the above: every entry headed by several words, one
                      of which is the word, as it is or with a prefix, the
                      article, a pronoun, a listed plural or an imperfect's
                      prefix. A verb's phrase is not given to its look-alike noun
    override          data/overrides/salmone_word_links.csv, in place of all but
                      the phrases (passages: "source_no:seq ..."; empty: none)

Reads (content.sqlite)
    morph, lemma (03); hadith_morph (h02, when built); salmone_* (06)
Writes
    data/text/dictionaries/salmone/perseus/words.csv (dict_text.py; a different file already there
    stops the run unless --replace, the user's yes), then the same rows into
    salmone_word_link(root_bw, lemma_ar, kind, segment_id, rule, rank), which lane_salmone_db.py
    rebuilds from that file alone

Checks (any failure: exit code 1, nothing written)
    overrides are current; no verb has a noun entry and no other word a verb
    entry except by verbal_noun and of_verb

Report
    output/reports/09_salmone_word_links.md    counts and Buckwalter keys only

Usage (from the project root, after 06, lane_salmone_db.py and h02)
    python code/pipeline/09_salmone_word_links.py [--replace]
"""

from __future__ import annotations

import csv
import html
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import dict_text as dt  # noqa: E402

t06 = common.load_script("06_salmone_import.py")
t07 = common.load_script("07_lane_links.py")

SCRIPT = "09_salmone_word_links.py"
VERSION = "1.3"
OVERRIDES = common.OVERRIDES_DIR / "salmone_word_links.csv"
VERB_RULES = {"verbal_noun", "of_verb"}      # a noun explained by a verb's entry

MARKS = "[\u064B-\u0652]"
DOUBLED = re.compile("^(\u0623\u064E)([\u0621-\u064A])\u0652([\u0621-\u064A])[\u064E\u064F]\\3" + MARKS + "?$")
IMRU = re.compile("^\u0627\u0645\u0652\u0631\u064E\u0623$")
CLITICS = re.compile("^(?:[\u0648\u0641]" + MARKS + "+)?(?:[\u0628\u0644\u0643]" + MARKS + "+)?")
PRONOUN = re.compile("(?:\u0647\u064F?\u0645\u064F?\u0627?|\u0647\u064E?\u0627|\u0647" + MARKS + "?|\u0647\u064F\u0646\u0651\u064E"
                     "|\u0643\u064F\u0645" + MARKS + "?|\u0643" + MARKS + "?|\u0646\u064E?\u0627|\u0646\u0650?\u064A|\u064A)$")
ARTICLE = re.compile("^\u0627\u0644(?:\u0652|(?=.\u0651)|(?=[\u0621-\u064A]))")
FIVE = re.compile("^[\u0623]\u064E(?:\u0628\u064F\u0648|\u062E\u064F\u0648|\u0628\u064E\u0627|\u062E\u064E\u0627|\u0628\u0650\u064A)\u0652?$")
IMPERFECT = re.compile("^[\u064A\u062A\u0646\u0623][\u064E\u064F]")


def word_kind(pos: str, features: list[str]) -> str:
    form = t07.verb_form(features)
    if pos == "V":
        return "V" + form
    if "PCPL" in features:
        return ("P" if "PASS" in features else "A") + form
    if "VN" in features:
        return "N" + form
    return "M" if pos == "PN" else "W"


@dataclass(frozen=True)
class Word:
    root: str
    lemma_ar: str
    kind: str
    lemma_bw: str = ""


@dataclass
class Head:
    """One Arabic word of a heading, in the spellings the rules compare."""
    role: str
    bw: str
    p: "t07.Passage"
    form: int | None = None


@dataclass
class Segment:
    id: int
    entry: int
    seq: int
    kind: str
    form: int | None
    heads: list[Head] = field(default_factory=list)
    tokens: list[tuple[str, str]] = field(default_factory=list)    # a phrase's words: Buckwalter, Arabic
    see: list["Segment"] = field(default_factory=list)             # when it only refers: the entries it names


def spellings(bw: str, ar: str) -> str:
    """The head as written and as QAC writes it, where Salmone's habit differs:
      a hamza on a joining alif (A_ibon, A_inokataba, A^all~`h): also a plain alif
      a doubled root written out (A^aHoqaqu, A^aSowaba is not one): also A^aHaq~
      fAEil of a hollow root with w or y (maAoyidap): also with a hamza
      AmoraA^ (a man), whose last vowel follows its case: also Amoru& and Amori}"""
    out = [ar]
    if bw.startswith("A_") or bw.startswith("A^al~") or bw.startswith("A^all~"):
        out.append("\u0627" + re.sub("^(?:[\u0622\u0623\u0625]|\u0627[\u0653-\u0655])", "", ar))
    if m := DOUBLED.match(unicodedata.normalize("NFC", ar)):
        out.append(f"{m[1]}{m[2]}\u064E{m[3]}\u0651")
    if re.search("\u064E\u0627\u0652?[\u0648\u064A]\u0650", ar):
        out.append(re.sub("(\u064E\u0627)\u0652?[\u0648\u064A]\u0650", "\\1\u0626\u0650", ar))
    if IMRU.match(ar):
        out += [ar[:-2] + "\u064F\u0624", ar[:-2] + "\u0650\u0626"]
    return ", ".join(out)


def make_head(role: str, bw: str, ar: str, form: int | None = None) -> Head:
    return Head(role, bw, t07.make_passage(0, 0, 0, "", spellings(bw, ar), bw), form)


class Forms:
    """A word's lemma in the spellings the rules compare (07's, for Lane)."""

    def __init__(self, w: Word):
        ar, lb = re.sub("\u064C\u0627$", "\u064C", w.lemma_ar), w.lemma_bw   # imru'un (4:176) has a silent alif
        ar = t07.dictionary_spelling(lb, ar)    # Hafs's huzuw: Salmone writes huzu'
        self.exact = t07.headword_form(ar)
        self.marked = t07.headword_form(ar, keep_sukun=True)
        self.sharp = t07.headword_form(ar, keep_final_shadda=True)
        loose = t07.headword_form(ar, True)
        self.all = {self.exact} | t07.singulars(lb, self.exact) | t07.manqus(self.exact, ar)
        if lb.endswith("FA"):
            self.all.add(self.exact[:-2])
        if re.search("(?<!A)at$", lb):     # a lemma QAC gives in its joined form ({mora>at)
            self.all.add(self.exact[:-1] + "\u0629")
        self.loose = {loose} | t07.singulars(lb, loose)
        self.all.discard("")
        self.loose.discard("")


def bare(forms: set[str]) -> set[str]:
    return {re.sub(MARKS, "", f) for f in forms}


def weak_end(form: str) -> str:
    """A verb's final -aa, written with alif or ya (talaa), in one spelling."""
    return re.sub("\u064E[\u0627\u064A]$", "\u064E\u0627", form)


def has_form(s: Segment, form: int | None) -> bool:
    """A verb entry that gives this form, for its headword or another it lists."""
    return form is not None and any(h.form == form for h in s.heads if h.role in ("head", "alt"))


def verb_passages(w: Word, f: Forms, segs: list[Segment]) -> tuple[str, list[Segment]]:
    verbs = [s for s in segs if s.kind == "verb"]
    form = int(w.kind[1:])

    lemma = weak_end(f.exact)

    def headed(s: Segment, any_form: bool = False) -> bool:
        return any(h.role in ("head", "alt") and (any_form or h.form == form) and (
            lemma in {weak_end(x) for x in h.p.heads} or (
            "V" in h.bw and any(t07.same_letters(f.marked, m) for m in h.p.marked_heads))) for h in s.heads)
    if hits := [s for s in verbs if headed(s)]:
        return "headword", hits
    # QAC gives some derived verbs no form; the source, some verbs none
    if hits := [s for s in verbs if form == 1 and headed(s, True)]:
        return "headword", hits
    return "verb_form", [s for s in verbs if has_form(s, form)]


def nac_heads(s: Segment) -> list[Head]:
    """A verb entry's verbal nouns: its "n. ac." and the words after it with no form of their own."""
    out: list[Head] = []
    after_nac = False
    for h in s.heads:
        after_nac = h.role == "nac" or (after_nac and h.role == "alt" and h.form is None)
        if after_nac:
            out.append(h)
    return out


def noun_passages(w: Word, f: Forms, segs: list[Segment]) -> tuple[str, list[Segment]]:
    nouns = [s for s in segs if s.kind == "noun"]
    form = int(w.kind[1:]) if w.kind[1:] else None
    verbs = [s for s in segs if s.kind == "verb"]

    def having(where: list[Segment], roles: tuple[str, ...], test) -> list[Segment]:
        return [s for s in where if any(h.role in roles and test(h) for h in s.heads)]

    def headword() -> list[Segment]:
        for roles in (("head",), ("alt",)):
            if hits := having(nouns, roles, lambda h: f.all & h.p.heads):
                own = having(hits, roles, lambda h: f.exact in h.p.heads) or hits
                return having(own, roles, lambda h: f.sharp in h.p.sharp_heads) or own
        return having(nouns, ("head", "alt"), lambda h: f.loose & h.p.loose and t07.long_a_ok(f.marked, h.p))

    def listed(role: str, where: list[Segment]) -> list[Segment]:
        return having(where, (role,), lambda h: f.all & h.p.heads)

    def verbal_noun() -> list[Segment]:
        # "n. ac. huzo', huzuw^, ...": the words after the n. ac., with no form of their
        # own, are its other verbal nouns
        return [s for s in verbs if any(f.all & h.p.heads for h in nac_heads(s))]

    def letters() -> list[Segment]:
        return having(nouns, ("head", "alt"), lambda h: bare(f.all) & bare(h.p.heads)
                      and any(t07.compatible(f.marked, m) for m in h.p.marked_heads))
    own_kind = {"A": "nag", "P": "np", "N": "nac"}.get(w.kind[0])
    rules = [("headword", headword),
             ("participle", lambda: [s for s in segs if own_kind and s.kind == own_kind and s.form == form]),
             ("plural", lambda: listed("pl", nouns)),
             ("verbal_noun", verbal_noun),
             ("of_verb", lambda: [s for s in verbs if has_form(s, form)]),
             ("letters", letters)]
    if w.kind[0] == "N":       # a verbal noun is its verb's before it is some noun's plural
        rules = [r for r in rules if r[0] != "plural"] + [r for r in rules if r[0] == "plural"]
    if w.kind == "M":
        rules = [r for r in rules if r[0] in ("headword", "letters")]
    for rule, find in rules:
        if hits := find():
            return rule, hits
    return "none", []


def of_verb_one(rule: str, hits: list[Segment]) -> list[Segment]:
    """Of several verbs of one form (kataba and katiba), an of_verb link takes the first."""
    return hits[:1] if rule == "of_verb" else hits


def token_forms(ar: str) -> set[str]:
    """A phrase's word as it stands, and without prefixes, article and pronoun."""
    out = set()
    short = CLITICS.sub("", ar)
    for s in {ar, short}:
        s = ARTICLE.sub("", s)
        out |= {t07.headword_form(s)}
        if s.startswith("\u0625"):        # A_ibon Als~abiyol
            out.add(t07.headword_form("\u0627" + s[1:]))
        if FIVE.match(s):                 # A^abuw maAlik: the case of A^ab
            out.add(t07.headword_form(s[:-1]))
        cut = PRONOUN.sub("", s)
        if len(re.sub(MARKS, "", cut)) >= 2:
            out |= {t07.headword_form(cut), t07.headword_form(re.sub("\u062A" + MARKS + "?$", "\u0629", cut))}
        out.add(t07.headword_form(re.sub("\u064E\u0627\u0652?\u062A" + MARKS + "?$", "\u064E\u0629", s)))   # -aat
    return out - {""}


def phrase_passages(w: Word, f: Forms, own: list[Segment], segs: list[Segment]) -> list[Segment]:
    verb = w.kind[0] == "V"
    verb_heads = {h.bw for s in segs if s.kind == "verb" for h in s.heads if h.role == "head"}
    noun_forms = set().union(*(h.p.heads for s in segs if s.kind == "noun" for h in s.heads if h.role != "nac"), set())
    forms = set(f.all)
    if not verb:
        forms |= {x for s in own if s.kind == "noun" for h in s.heads if h.role == "pl" for x in h.p.heads}
    strong = len(w.root) == 3 and not set(w.root) & set("Awy") and len(set(w.root)) == 3

    def is_word(bw: str, ar: str) -> bool:
        tf = token_forms(ar)
        if bw in verb_heads:                      # "qaAla ...": the verb, not the noun qaAl
            return verb and bool(forms & tf)
        if verb and forms & tf:
            return not tf & noun_forms
        if forms & tf:
            return True
        # an imperfect of the plain verb of a sound root: yafoEal, laA yaktubu
        return w.kind == "V1" and strong and bool(IMPERFECT.match(ar)) and any(
            re.sub(MARKS, "", x)[1:] == re.sub(MARKS, "", f.exact) for x in tf)
    return [s for s in segs if s.kind == "phrase" and any(is_word(*t) for t in s.tokens)]


def passages_of(w: Word, segs: list[Segment], override: list[int] | None = None) -> list[tuple[int, str, int]]:
    """(segment id, rule, rank) for a word, best first; phrases last."""
    f = Forms(w)
    if not f.exact:
        return []
    if override is not None:
        rule, hits = "override", [s for i in override for s in segs if s.id == i]
    else:
        rule, hits = (verb_passages if w.kind[0] == "V" else noun_passages)(w, f, segs)
        hits = of_verb_one(rule, hits)
    rows = []
    for s in hits:
        rows += [(s.id, rule)] + [(x.id, "see") for x in s.see if x not in hits]
    rows += [(s.id, "phrase") for s in phrase_passages(w, f, hits, segs)]
    first = dict(reversed([(i, r) for i, r in rows]))      # an entry once, by its first rule
    return [(i, first[i], n) for n, i in enumerate(dict.fromkeys(i for i, _ in rows), 1)]


# ---- references ----------------------------------------------------------------

TAG = re.compile(r"<[^>]*>")
NOT_MEANING = re.compile(r"\b(?:see|under|supra|infra|reg|pl|coll|acc|and|also|pers|pron|pass|[IVX]+)\b")
REFERENCE = re.compile(
    r'<i>see(?: also| under)?</i>((?:(?:\s|&amp;|[(),;.]|[a-z]\b)*(?:<span class="measure-ref">[^<]*</span>)?'
    r'(?:<span class="ar[^>]*>[^<]*</span>|<i>N\. ?(?:P|Ag|Ac)\.</i>|\b[IVX]+\b))+)')
TARGET = re.compile(r'data-bw="([^"]*)"|\b([IVX]+)\b')


def only_refers(body: str) -> bool:
    """An entry with no meaning of its own: "X, see Y (a)"."""
    text = html.unescape(TAG.sub(" ", body))
    return bool(re.search(r"\bsee\b", text)) and not re.search(r"[A-Za-z]{3,}", NOT_MEANING.sub(" ", text))


def targets(s: Segment, body: str, article: list[Segment], by_head: dict[str, list[Segment]]) -> list[Segment]:
    """The entries that a referring entry names: a verb form or a word of its own
    article, or a word that heads entries of one other article only."""
    out: list[Segment] = []
    for m in REFERENCE.finditer(body):
        for bw, roman in TARGET.findall(m[1]):
            if roman:
                found = [x for x in article if x.kind == "verb" and has_form(x, t06.FORMS.get(roman))]
            else:
                bw = html.unescape(bw)
                found = [x for x in article if x.heads and x.heads[0].bw == bw] or by_head.get(bw, [])
                if len({x.entry for x in found}) > 1:
                    found = []
            out += [x for x in found[:1] if x is not s and x not in out]
    return out


# ---- input --------------------------------------------------------------------

def load_segments(con: sqlite3.Connection) -> tuple[dict[str, list[Segment]], dict[tuple[int, int], Segment]]:
    by_id: dict[int, Segment] = {}
    by_head: dict[str, list[Segment]] = defaultdict(list)
    for i, e, s, kind, form, bw, ar in con.execute(
            "SELECT id, entry_id, seq, kind, form, headword_bw, headword_ar FROM salmone_segment ORDER BY id"):
        by_id[i] = Segment(i, e, s, kind, form)
        if kind == "phrase" and len(bw.split()) == len(ar.split()):
            by_id[i].tokens = list(zip(bw.split(), ar.split()))
    for i, role, form, bw, ar in con.execute(
            "SELECT segment_id, role, form, bw, ar FROM salmone_head ORDER BY segment_id, ord"):
        by_id[i].heads.append(make_head(role, bw, ar, form))
        if role == "head":
            by_head[bw].append(by_id[i])
    entry: dict[int, list[Segment]] = defaultdict(list)
    for s in by_id.values():
        entry[s.entry].append(s)
    for i, body in con.execute("SELECT id, body_html FROM salmone_segment WHERE body_html LIKE '%<i>see%'"):
        if only_refers(body):
            by_id[i].see = targets(by_id[i], body, entry[by_id[i].entry], by_head)
    roots: dict[str, list[Segment]] = defaultdict(list)
    for root, e, only in con.execute("SELECT root_bw, entry_id, segment_id FROM salmone_root_link "
                                     "ORDER BY entry_id, segment_id"):
        roots[root] += [by_id[only]] if only else entry[e]
    return roots, {(s.entry, s.seq): s for s in by_id.values()}


def load_words(con: sqlite3.Connection) -> dict[str, Counter]:
    """Each text's distinct words, with how often they occur."""
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    out: dict[str, Counter] = {"Quran": Counter()}
    sql = ("SELECT m.root_bw, l.lemma_ar, m.lemma_bw, m.pos, m.features, count(*) FROM morph m "
           "JOIN lemma l USING (lemma_bw) WHERE m.segment_type = 'STEM' AND m.root_bw <> '' GROUP BY 1, 2, 3, 4, 5")
    queries = [("Quran", sql)]
    if "hadith_morph" in have:
        out["Hadith"] = Counter()
        queries.append(("Hadith", "SELECT root_bw, lemma_ar, lemma_bw, pos, features, count(*) FROM hadith_morph "
                                  "WHERE segment_type = 'STEM' AND root_bw <> '' GROUP BY 1, 2, 3, 4, 5"))
    for name, q in queries:
        for root, ar, bw, pos, features, n in con.execute(q):
            out[name][Word(root, ar or "", word_kind(pos, (features or "").split("|")), bw or "")] += n
    return out


def read_overrides(path: Path, at: dict[tuple[int, int], Segment],
                   partial: bool = False) -> dict[tuple[str, str, str], list[int]]:
    """(root, lemma_bw, kind) -> segment ids. [partial]: a database of samples, which
    has only some of the passages."""
    out = {}
    if path.exists():
        with open(path, encoding="utf-8", newline="") as f:
            for n, r in enumerate(csv.DictReader(f), 2):
                where = [tuple(map(int, x.split(":"))) for x in r["passages"].split()]
                bad = [w for w in where if w not in at]
                if bad and partial:
                    continue
                if bad:
                    raise ValueError(f"overrides: {path.name} line {n}: no passage {bad}")
                heads = " ".join(at[w].heads[0].bw for w in where)
                if heads != r["headwords"]:
                    raise ValueError(f"overrides: {path.name} line {n}: the passages are headed {heads}")
                out[(r["root"], r["lemma_bw"], r["kind"])] = [at[w].id for w in where]
    return out


# ---- run ----------------------------------------------------------------------

SCHEMA = """
DROP TABLE IF EXISTS salmone_word_link;
CREATE TABLE salmone_word_link (
    root_bw    TEXT NOT NULL,          -- QAC root key
    lemma_ar   TEXT NOT NULL,          -- as in lemma and hadith_morph
    kind       TEXT NOT NULL,          -- V1.., A1.., P1.., N1.., M or W: see the script
    segment_id INTEGER NOT NULL REFERENCES salmone_segment(id),
    rule       TEXT NOT NULL CHECK (rule IN ('headword', 'verb_form', 'participle', 'plural',
               'verbal_noun', 'of_verb', 'letters', 'override', 'see', 'phrase')),
    rank       INTEGER NOT NULL,       -- 1 = first; phrases last
    PRIMARY KEY (root_bw, lemma_ar, kind, segment_id)) WITHOUT ROWID;
"""


WORD_FIELDS = ["root_bw", "lemma_ar", "kind", "segment_id", "rule", "rank"]


def run(db: Path, reports: Path, overrides: Path = OVERRIDES, partial: bool = False, out_dir: Path | None = None,
        replace: bool = False) -> int:
    print(f"{SCRIPT} v{VERSION}")
    if not db.exists():
        print(f"  FAIL missing input {db}")
        return 1
    con = common.connect(db)
    try:
        roots, at = load_segments(con)
        texts = load_words(con)
        try:
            ov = read_overrides(overrides, at, partial)
        except ValueError as e:
            print(f"  FAIL {e}\nNothing written.")
            return 1
        words = {w for t in texts.values() for w in t}
        if stale := sorted(k for k in ov if k not in {(w.root, w.lemma_bw, w.kind) for w in words}):
            print(f"  FAIL overrides: no text has {stale[:10]}\nNothing written.")
            return 1
        kind_of = {s.id: s.kind for s in at.values()}
        links: dict[Word, list[tuple[int, str, int]]] = {}
        rows: dict[tuple, tuple] = {}
        wrong = []
        for w in sorted(words, key=lambda w: (w.root, w.lemma_ar, w.kind, w.lemma_bw)):
            links[w] = passages_of(w, roots.get(w.root, []), ov.get((w.root, w.lemma_bw, w.kind)))
            for sid, rule, rank in links[w]:
                rows.setdefault((w.root, w.lemma_ar, w.kind, sid), (rule, rank))
                if rule not in ("phrase", "override", "see") and \
                        (kind_of[sid] == "verb") != (w.kind[0] == "V" or rule in VERB_RULES):
                    wrong.append(f"{w.lemma_bw} {w.kind} {rule}")
        if wrong:
            print(f"  FAIL verbs and nouns mixed: {len(wrong)} {wrong[:10]}\nNothing written.")
            return 1
        try:   # data/text first: if it holds other links, nothing is written
            written = dt.write_files(out_dir or dt.folder_for(db, "salmone"), {"words.csv": dt.csv_bytes(
                WORD_FIELDS, [dict(zip(WORD_FIELDS, (*k, *v))) for k, v in rows.items()])}, replace)
        except SystemExit as e:
            print(f"  FAIL {e}")
            return 1
        print(f"  data/text: {written}")
        con.execute("PRAGMA busy_timeout = 600000")   # other sessions may be reading
        with con:
            con.executescript(SCHEMA)
            con.executemany("INSERT INTO salmone_word_link VALUES (?,?,?,?,?,?)", [(*k, *v) for k, v in rows.items()])
            root = common.PROJECT_ROOT if db.resolve().is_relative_to(common.PROJECT_ROOT) else db.parent
            sources = [p for p in (db, overrides) if p.exists() and p.resolve().is_relative_to(root)]
            common.record_provenance(con, ["salmone_word_link"], sources, root, SCRIPT, VERSION)
    finally:
        con.close()
    lines = write_report(reports, texts, links, at, roots, len(rows))
    print("\n".join(lines))
    print(f"Report: {reports / '09_salmone_word_links.md'}")
    return 0


def write_report(reports: Path, texts, links, at, roots, n_rows: int) -> list[str]:
    """Writes the report; returns the lines for the console."""
    reports.mkdir(parents=True, exist_ok=True)
    out, md = [], ["# 09 Salmone passages of each word", "", f"Script `{SCRIPT}` v{VERSION}. Counts and Buckwalter only.",
                   "", f"{n_rows:,} links for {len(links):,} distinct words."]
    for name, words in texts.items():
        total = sum(words.values())
        rules, several, miss, phrases, seen = Counter(), Counter(), Counter(), 0, 0
        for w, n in words.items():
            own = [r for r in links[w] if r[1] not in ("phrase", "see")]
            has = any(r[1] == "phrase" for r in links[w])
            seen += n * any(r[1] == "see" for r in links[w])
            rules[own[0][1] if own else "phrases only" if has else "none"] += n
            several[min(len(own), 4)] += n
            phrases += n * has
            if not links[w]:
                miss[w] += n
        shown = total - rules["none"]
        out.append(f"  {name}: {shown:,} of {total:,} words ({shown / max(total, 1):.1%}) have a passage; "
                   f"{phrases:,} have phrases; {seen:,} an entry that refers, with the one it names")
        out += [f"    {k:14}{n:10,d}  {n / total:6.1%}" for k, n in rules.most_common()]
        out.append("    own passages per word: " + ", ".join(f"{k}{'+' if k == 4 else ''}: {n / total:.1%}"
                                                            for k, n in sorted(several.items())))
        md += ["", f"## {name}: {shown:,} of {total:,} words ({shown / max(total, 1):.1%})", "",
               "| Rule | Words | Share |", "| --- | ---: | ---: |",
               *[f"| {k} | {n:,} | {n / total:.1%} |" for k, n in rules.most_common()],
               "", f"Words with phrases: {phrases:,}. Own passages per word: "
                   + ", ".join(f"{k}{'+' if k == 4 else ''}: {n:,}" for k, n in sorted(several.items())) + ".",
               "", f"### {name}: words without a passage ({len(miss):,}), most frequent first", "",
               ", ".join(f"`{w.lemma_bw}` ({w.root}, {w.kind}) {n:,}" for w, n in miss.most_common(300))]
        for rule in ("letters", "of_verb", "verb_form", "plural", "verbal_noun"):
            top = Counter({w: n for w, n in words.items() if links[w] and links[w][0][1] == rule})
            md += ["", f"### {name}: {rule}, to check", "",
                   ", ".join(f"`{w.lemma_bw}` {w.kind} -> `{seg_head(at, links[w][0][0])}`" for w, _ in top.most_common(80))]
    used = {s for rs in links.values() for s, rule, _ in rs if rule == "phrase"}
    phr = [s for s in at.values() if s.kind == "phrase"]
    in_text = {s.id for r in {w.root for w in links} for s in roots.get(r, []) if s.kind == "phrase"}
    out.append(f"  phrases: {len(phr):,}; in an article a text uses {len(in_text):,}; shown with a word {len(used):,}")
    md += ["", "## Phrases", "", out[-1].strip() + ". The others are in the full entry only:", "",
           ", ".join(f"`{' '.join(t[0] for t in s.tokens)}`" for s in phr if s.id in in_text - used)]
    (reports / "09_salmone_word_links.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    return out


def seg_head(at: dict[tuple[int, int], Segment], sid: int) -> str:
    return next((s.heads[0].bw for s in at.values() if s.id == sid and s.heads), "?")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        return run(common.SAMPLE_BUILD_DIR / "content.sqlite", common.SAMPLE_BUILD_DIR / "reports")
    return run(common.CONTENT_DB, common.REPORTS_DIR, replace="--replace" in sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
