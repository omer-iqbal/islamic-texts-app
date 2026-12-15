"""06 - Salmone's dictionary: import, and links by root.

Reads Perseus's TEI XML of H. Anthony Salmone, An Advanced Learner's
Arabic-English Dictionary (1889), stores each root article as an entry and each
headword sub-entry (<entryFree>) as a passage with its text as safe HTML, then
links roots to entries. The link is by root only, never by word, so it serves
the Quran, hadith and any later text whose words carry a QAC root key.

Transliteration
    Perseus's Buckwalter, the same as Lane's: converted with 05's converter and
    data/reference/lane_transliteration.json. Salmone adds
      - "V" for a vowel the source leaves open (jaEVla): not written;
      - the digit 4 for the root's fourth letter, beside 05's digits 1-3;
      - noun-measure codes ("27", "3t": numbers of a table in the printed book):
        left out, as the source already writes each word in full. A reference
        by such a code ("see 23t (b)") is written with the word of the article
        that has it; with the code when none or several have. Verb form numbers
        (II, IV) and the vowel of the imperfect (U) stay.

Root keys (tried in this order for every root the texts use)
    exact              the source writes every hamza "'" and a doubled root in
                       full (dqq), so a key needs only its hamza written A and a
                       final Y as y to be a QAC key. A bracketed second spelling
                       ("wql [yql]") and stray marks are dropped
    reviewed           data/overrides/salmone_entry_roots.csv (below)
    weak_variant       a final w written y or y written w (Salmone files rDw
                       under rDy). A middle w/y or a hamza is not swapped: it is
                       too often another root (myz is not mwz); the right ones
                       are in the overrides
    headword_passage   no entry, but a passage headed by a word with exactly the
                       root's letters: Salmone files many four-letter words
                       inside a three-letter root (jaEofar in jEf). Only that
                       passage is linked. A three-letter root needs three strong
                       letters, and one entry only with such passages
Every entry is also linked under its own key, whether or not a text uses that
root yet: a text added later needs no change here for those roots.

Overrides (data/overrides/salmone_entry_roots.csv; source_no is the article's
position in the source, checked against source_key)
    action roots       the article's right root or roots, replacing the source's
                       key (a misprint: rqn for tqn)
    action passages    roots that own only some of the article's passages
                       (column passages: "17-19")

Reads
    data/raw/Perseus/Salmone/salmone.xml
    data/reference/lane_transliteration.json, data/overrides/salmone_entry_roots.csv
    content.sqlite: word_root (03) and, when built, hadith_morph (h02)

Writes (content.sqlite)
    dictionary          one row, id "salmone" (the table is shared with 05)
    salmone_entry(id, root_key, root_ar, source_ar, page)     id: source_no
    salmone_segment(id, entry_id, seq, headword_bw, headword_ar, page, body_html)
    salmone_root_link(root_bw, entry_id, segment_id, rule)    segment_id: only this passage
    Not 05's dict_* tables: 07, h02 and the headword lookup read those whole, as Lane.

Checks (any failure: exit code 1, nothing written)
    overrides are current; every text root key uses only QAC letters; every
    exact link's root has the entry's letters; no entry without passages

Report
    output/reports/06_salmone_import.md    counts and Buckwalter keys only

Usage (from the project root, after 03; again after h02 when its roots change)
    python code/pipeline/06_salmone_import.py
    python code/pipeline/06_salmone_import.py --samples
"""

from __future__ import annotations

import csv
import html
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

t05 = common.load_script("05_lane_import.py")

SCRIPT = "06_salmone_import.py"
VERSION = "1.0"
SOURCE = Path("Perseus/Salmone/salmone.xml")
OVERRIDES = common.OVERRIDES_DIR / "salmone_entry_roots.csv"
DICT_ID = "salmone"

QAC_LETTERS = set("$*ADEHSTZbdfghjklmnqrstvwxyz")
WEAK = set("Awy")
ROOT_AR_HAMZA = "\u0623"
PUNCTUATION = set("()[].,-?")          # printed inside some Arabic spans; not letters to convert
ROMAN = re.compile(r"(?:I{1,3}|IV|VI{0,3}|IX|XI{0,3}|XIV|XV)$")


# ---- keys -------------------------------------------------------------------

def qac_key(source_key: str) -> str:
    """The source's root key as a QAC root key; "" when it holds other characters."""
    k = re.sub(r"\s*(\[.*|-.*)$", "", source_key.strip())
    k = re.sub(r"A\^|'", "A", k).replace("Y", "y")
    k = re.sub(r"[\^`=]", "", k)
    return k if k and not set(k) - QAC_LETTERS else ""


def root_ar(key: str, conv: "t05.Lane") -> str:
    """Arabic letters of a QAC root key, hamza on alif (as a dictionary heads a root)."""
    return "".join(ROOT_AR_HAMZA if c == "A" else conv.chars[c] for c in key)


def weak_variant(root: str) -> str | None:
    """The root with its final w written y, or y written w."""
    return root[:-1] + {"w": "y", "y": "w"}[root[-1]] if len(root) >= 3 and root[-1] in "wy" else None


def headword_letters(bw: str) -> str:
    """A headword's letters in QAC spelling, without vowels, long vowels or ending -ap."""
    s = re.sub(r"A\^|A_|A=|w\^|y\^|Y\^|'", "@", bw)
    s = re.sub(r"aA|iyo?(?![aiu~])|uwo?(?![aiu~])", "", s)
    s = re.sub(r"p$", "", s)
    s = re.sub(r"(.)~", r"\1\1", s)
    return re.sub(r"[aiuoFNKV`=^_]", "", s).replace("@", "A").replace("Y", "y")


# ---- overrides ----------------------------------------------------------------

@dataclass
class Overrides:
    roots: dict[int, list[str]] = field(default_factory=dict)
    passages: list[tuple[int, str, list[int]]] = field(default_factory=list)   # (source_no, root, seqs)
    keys: dict[int, str] = field(default_factory=dict)


def read_overrides(path: Path) -> Overrides:
    ov = Overrides()
    if not path.exists():
        return ov
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            no, roots = int(row["source_no"]), row["roots"].split()
            if set("".join(roots)) - QAC_LETTERS or not roots:
                raise ValueError(f"overrides: row {no}: roots are not QAC keys: {row['roots']}")
            if ov.keys.setdefault(no, row["source_key"]) != row["source_key"]:
                raise ValueError(f"overrides: row {no}: two source keys")
            match row["action"]:
                case "roots":
                    ov.roots[no] = roots
                case "passages":
                    seqs = []
                    for part in row["passages"].split():
                        a, _, b = part.partition("-")
                        seqs += range(int(a), int(b or a) + 1)
                    if not seqs:
                        raise ValueError(f"overrides: row {no}: no passages given")
                    ov.passages += [(no, r, seqs) for r in roots]
                case other:
                    raise ValueError(f"overrides: row {no}: unknown action {other}")
    return ov


# ---- TEI -> HTML ----------------------------------------------------------------

def squeeze(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "")


class Renderer:
    """One <entryFree> as HTML. Only span, i and the attributes class, lang, dir, hidden
    and data-* are produced, the subset the app's laneSpan draws; all text is escaped."""

    ITALIC = {"usg", "mood", "number", "gen", "case", "gram", "subc", "lbl", "hi", "lang"}

    CODE = re.compile(r"(?<![\w.])\d+[a-z]{0,3}(?![\w.])")

    def __init__(self, conv: "t05.Lane", stats: Counter, unconverted: Counter, root: str, page: list,
                 coded: dict[str, set[str]] | None = None):
        self.conv, self.stats, self.unconverted, self.root, self.page = conv, stats, unconverted, root, page
        self.coded = coded or {}   # measure code -> the article's headwords with it
        self.headed = False        # the entry's headword is written (marked as Lane's: tei-form, orth)

    def convert(self, bw: str) -> tuple[str, set[str]]:
        bw = squeeze(bw).strip()
        if "V" in bw:
            self.stats["open vowels (V) not written"] += bw.count("V")
            bw = bw.replace("V", "")
        # 05 fills 1-3 from a key in Lane's letters; the hamza has a one-letter form there
        root = self.root.replace("A", "'")
        if "4" in bw and len(root) >= 4:
            bw = bw.replace("4", root[3])
        ar, bad = self.conv.convert(bw, root)
        return ar, bad - PUNCTUATION

    def arabic(self, el: ET.Element, cls: str = "ar") -> str:
        bw = squeeze("".join(el.itertext())).strip()
        return self.arabic_span(bw, cls) if bw else ""

    def reference(self, m: re.Match) -> str:
        words = self.coded.get(m[0], set())
        if len(words) != 1:
            self.stats["references by a code no word, or several, have (kept)"] += 1
            return m[0]
        self.stats["references by a code written with the word"] += 1
        return self.arabic_span(next(iter(words)), "ar")

    def arabic_span(self, bw: str, cls: str) -> str:
        ar, bad = self.convert(bw)
        self.stats["Arabic spans"] += 1
        if bad:
            self.stats["Arabic spans with unconverted characters"] += 1
            self.unconverted.update(bad)
            cls += " unconverted"
        return (f'<span class="{cls}" lang="ar" dir="rtl" data-bw="{html.escape(bw)}">'
                f"{html.escape(unicodedata.normalize('NFC', ar), quote=False)}</span>")

    def text(self, s: str | None) -> str:
        return html.escape(squeeze(s), quote=False)

    def inner(self, el: ET.Element) -> str:
        return self.text(el.text) + "".join(self.element(c) + self.text(c.tail) for c in el)

    def element(self, el: ET.Element) -> str:
        tag, value = el.tag, squeeze("".join(el.itertext())).strip()
        if tag == "pb":
            self.page[0] = el.get("n")
            return f'<span class="pb" data-page="{html.escape(el.get("n") or "")}"></span>'
        if tag == "itype" and el.get("lang") != "ar":
            if el.get("type") in ("conj", "vowel") or ROMAN.match(value):
                return f' <span class="tei-itype">{html.escape(value)}</span>'
            self.stats["noun-measure codes left out"] += 1
            return ""
        if el.get("lang") == "ar":
            if tag == "orth" and not self.headed and value:
                self.headed = True
                return f'<span class="tei-form">{self.arabic(el, "ar orth")}</span>'
            return self.arabic(el)
        if tag == "sense":
            return self.sense(el)
        if tag == "ref" and not len(el):
            return self.CODE.sub(self.reference, self.text(el.text))
        if tag in self.ITALIC or (tag == "foreign" and el.get("lang") == "xlar"):
            return f"<i>{self.inner(el).strip()}</i>" + (" " if (el.text or "").endswith((" ", "\n", "\t")) else "")
        return self.inner(el)

    def sense(self, el: ET.Element, label: bool = True) -> str:
        n, body = el.get("n"), self.inner(el)
        if not re.search(r"[A-Za-z\u0600-\u06FF]", re.sub(r"<[^>]*>", "", body)):
            # "see I (a), (j).": the source took the "(j)" for a sense of its own
            self.stats["empty senses run on as a reference"] += 1
            return f" ({html.escape(n)}){body.strip()}" if n else body
        if not n or not label:
            return " " + body
        return f'<span class="sense" data-type="" data-n="{html.escape(n)}"></span>{body}'

    def entry(self, el: ET.Element) -> str:
        senses = [c for c in el if c.tag == "sense"]
        single = len(senses) == 1 and senses[0].get("n") == "a"   # "(a)" alone says nothing
        out = [self.text(el.text)]
        for c in el:
            out.append(self.sense(c, label=not single) if c.tag == "sense" else self.element(c))
            out.append(self.text(c.tail))
        s = re.sub(r"\s+", " ", "".join(out)).strip()
        s = re.sub(r"([(\[]) ", r"\1", s)                 # the source's line breaks inside brackets
        s = re.sub(r" ([),;\]]|\.(?!\.))", r"\1", s)
        return s


# ---- parsing ----------------------------------------------------------------------

@dataclass
class Segment:
    headword_bw: str
    headword_ar: str
    page: str | None
    body: str


@dataclass
class Entry:
    no: int
    key: str
    roots: list[str]        # QAC keys; empty when the source's key is not a root
    page: str | None
    segments: list[Segment]


def headword(el: ET.Element) -> str:
    for o in el.iter("orth"):
        t = squeeze(o.text).strip()
        if t:
            return t
    return squeeze(el.get("key")).strip()


def measure_codes(article: ET.Element) -> dict[str, set[str]]:
    """Noun-measure code -> the headwords of [article] that carry it."""
    out: dict[str, set[str]] = defaultdict(set)
    for ent in article.iter("entryFree"):
        for form in ent.iter("form"):         # the innermost form that holds the headword
            kids = list(form)
            at = next((i for i, c in enumerate(kids) if c.tag == "orth" and squeeze(c.text).strip()), None)
            if at is None:
                continue
            if at + 1 < len(kids) and kids[at + 1].tag == "itype" and kids[at + 1].get("type") is None:
                out[squeeze(kids[at + 1].text).strip()].add(squeeze(kids[at].text).strip())
            break
    return out


def parse(path: Path, conv: "t05.Lane", ov: Overrides, stats: Counter, unconverted: Counter) -> list[Entry]:
    body = ET.parse(path).getroot().find("text/body")
    entries, no, page = [], 0, [None]
    for el in body.iter():
        if el.tag == "pb":        # the last page start before the entry
            page[0] = el.get("n")
        if el.tag != "div2" or el.get("type") != "root":
            continue
        no += 1
        key = squeeze(el.get("n")).strip()
        own = qac_key(key)
        roots = ov.roots.get(no, [own] if own else [])
        at = [page[0]]
        segments, coded = [], measure_codes(el)
        for ent in el.iter("entryFree"):
            hw, start = headword(ent), at[0]
            r = Renderer(conv, stats, unconverted, roots[0] if roots else "", at, coded)
            segments.append(Segment(hw, r.convert(hw)[0], start, r.entry(ent)))
        entries.append(Entry(no, key, roots, page[0], segments))
    return entries


# ---- linking ----------------------------------------------------------------------

@dataclass
class Links:
    rows: list[tuple[str, int, int | None, str]] = field(default_factory=list)   # root, entry, seq, rule
    rule_of: dict[str, str] = field(default_factory=dict)
    key_of: dict[str, str] = field(default_factory=dict)      # weak_variant: the key found


def link(entries: list[Entry], roots: set[str], ov: Overrides) -> Links:
    """Links every root of [entries], and every text root in [roots] that has one."""
    res = Links()
    by_key: dict[str, list[int]] = defaultdict(list)
    heads: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for e in entries:
        for r in e.roots:
            by_key[r].append(e.no)
            rule = "reviewed" if e.no in ov.roots else "exact"
            res.rows.append((r, e.no, None, rule))
            if res.rule_of.get(r) != "exact":
                res.rule_of[r] = rule
        for seq, s in enumerate(e.segments, 1):
            for letters in {headword_letters(s.headword_bw), headword_letters(s.headword_bw.replace("~", ""))}:
                if len(letters) >= 4 or letters == headword_letters(s.headword_bw):
                    heads[letters].append((e.no, seq))     # jahan~am: jhnnm and jhnm
    for no, root, seqs in ov.passages:
        res.rows += [(root, no, seq, "reviewed") for seq in seqs]
        res.rule_of.setdefault(root, "reviewed")
    for root in sorted(roots - set(res.rule_of)):
        key = weak_variant(root)
        if key in by_key:
            res.rows += [(root, n, None, "weak_variant") for n in by_key[key]]
            res.rule_of[root], res.key_of[root] = "weak_variant", key
            continue
        if len(root) < 4 and set(root) & WEAK:
            continue
        passages = heads.get(root, [])
        if passages and (len(root) >= 4 or len({n for n, _ in passages}) == 1):
            res.rows += [(root, n, s, "headword_passage") for n, s in passages]
            res.rule_of[root] = "headword_passage"
    return res


def text_roots(con) -> dict[str, Counter]:
    """The roots each text uses, with word counts: the Quran's (QAC), hadith's (h02) when built."""
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    out = {"Quran": Counter(dict(con.execute(
        "SELECT root, count(*) FROM word_root WHERE source = 'QAC' GROUP BY root")))}
    if "hadith_morph" in have:
        out["Hadith"] = Counter(dict(con.execute(
            "SELECT root_bw, count(*) FROM hadith_morph WHERE segment_type = 'STEM' AND root_bw <> '' "
            "GROUP BY root_bw")))
    return out


SCHEMA = """
CREATE TABLE IF NOT EXISTS dictionary (id TEXT PRIMARY KEY, title TEXT NOT NULL, language TEXT NOT NULL,
    author TEXT, edition TEXT, license TEXT, source_url TEXT, attribution TEXT);
DROP TABLE IF EXISTS salmone_root_link;
DROP TABLE IF EXISTS salmone_segment;
DROP TABLE IF EXISTS salmone_entry;
CREATE TABLE salmone_entry (
    id       INTEGER PRIMARY KEY,      -- the article's position in the source
    root_key TEXT NOT NULL,            -- as the source writes it, misprints included
    root_ar  TEXT NOT NULL,            -- the reviewed root's letters; the source's key when it is no root
    source_ar TEXT,                    -- the source's misprinted root, when the review corrected it: the
                                       -- article's headwords may carry the same misprint
    page     TEXT);                    -- of the 1889 edition
CREATE TABLE salmone_segment (
    id          INTEGER PRIMARY KEY,
    entry_id    INTEGER NOT NULL REFERENCES salmone_entry(id),
    seq         INTEGER NOT NULL,
    headword_bw TEXT NOT NULL,
    headword_ar TEXT NOT NULL,
    page        TEXT,
    body_html   TEXT NOT NULL,
    UNIQUE (entry_id, seq));
CREATE TABLE salmone_root_link (
    root_bw    TEXT NOT NULL,          -- QAC root key, of any text
    entry_id   INTEGER NOT NULL REFERENCES salmone_entry(id),
    segment_id INTEGER REFERENCES salmone_segment(id),   -- only this passage; NULL: the whole entry
    rule       TEXT NOT NULL,          -- exact, reviewed, weak_variant, headword_passage
    UNIQUE (root_bw, entry_id, segment_id));
"""


def run(raw: Path, db: Path, reports: Path, partial: bool, overrides: Path = OVERRIDES,
        mapping: Path = t05.MAPPING) -> int:
    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    source = raw / SOURCE
    for p in (db, source, mapping):
        if not p.exists():
            print(f"  FAIL missing input {p}")
            return 1
    stats, unconverted, errors = Counter(), Counter(), []
    conv = t05.Lane(mapping)
    try:
        ov = Overrides() if partial else read_overrides(overrides)
    except ValueError as e:
        print(f"  FAIL {e}")
        return 1
    entries = parse(source, conv, ov, stats, unconverted)
    by_no = {e.no: e for e in entries}
    stale = sorted(no for no, key in ov.keys.items() if no not in by_no or by_no[no].key != key)
    if stale:
        errors.append(f"overrides: the source has another key at {stale}")
    errors += [f"overrides: {by_no[no].key} has no passage {s}" for no, _, seqs in ov.passages
               if no in by_no for s in seqs if s > len(by_no[no].segments)]
    if not partial and len(entries) < 6500:
        errors.append(f"only {len(entries)} entries, expected about 6,650")
    if empty := [e.key for e in entries if not e.segments]:
        errors.append(f"entries without passages: {empty[:10]}")

    con = common.connect(db)
    try:
        texts = text_roots(con)
        used = set().union(*texts.values())
        if bad := sorted(r for r in used if set(r) - QAC_LETTERS):
            errors.append(f"keys: {len(bad)} text roots with other characters: {bad[:10]}")
        res = link(entries, used, ov)
        for root, no, _, rule in res.rows:
            if rule == "exact" and root_ar(root, conv) != root_ar(qac_key(by_no[no].key), conv):
                errors.append(f"letters: {root} and entry {no} differ")
        if errors:
            for e in errors:
                print(f"  FAIL {e}")
            print("Nothing written.")
            return 1
        with con:
            con.executescript(SCHEMA)
            con.execute("DELETE FROM dictionary WHERE id = ?", (DICT_ID,))
            con.execute("INSERT INTO dictionary VALUES (?,?,?,?,?,?,?,?)", (
                DICT_ID, "An Advanced Learner's Arabic-English Dictionary", "en", "H. Anthony Salmone",
                "1889 (reprint Librairie du Liban, Beirut); TEI XML by the Perseus Digital Library",
                "CC BY-SA 4.0", "https://github.com/PerseusDL/lexica",
                "Text provided by Perseus Digital Library, with funding from The National Science Foundation."))
            sid, seg_id = 0, {}
            for e in entries:
                own = qac_key(e.key)
                shown = " / ".join(root_ar(r, conv) for r in e.roots) or conv.convert(e.key)[0]
                misprint = None if e.no not in ov.roots or own in e.roots else \
                    root_ar(own, conv) if own else conv.convert(e.key)[0]
                con.execute("INSERT INTO salmone_entry VALUES (?,?,?,?,?)", (e.no, e.key, shown, misprint, e.page))
                for seq, s in enumerate(e.segments, 1):
                    sid += 1
                    seg_id[(e.no, seq)] = sid
                    con.execute("INSERT INTO salmone_segment VALUES (?,?,?,?,?,?,?)",
                                (sid, e.no, seq, s.headword_bw, s.headword_ar, s.page, s.body))
            con.executemany("INSERT INTO salmone_root_link VALUES (?,?,?,?)",
                            [(r, n, seg_id[(n, s)] if s else None, rule) for r, n, s, rule in res.rows])
            root = common.PROJECT_ROOT if db.resolve().is_relative_to(common.PROJECT_ROOT) else db.parent
            sources = [p for p in (source, mapping, overrides) if p.exists() and p.resolve().is_relative_to(root)]
            common.record_provenance(con, ["salmone_entry", "salmone_segment", "salmone_root_link"],
                                     sources, root, SCRIPT, VERSION)
    finally:
        con.close()

    stats["entries (root articles)"] = len(entries)
    stats["passages"] = sid
    stats["links"] = len(res.rows)
    stats["passages without a page number"] = sum(s.page is None for e in entries for s in e.segments)
    stats["source keys that are not roots (not linked)"] = sum(not e.roots for e in entries)
    write_report(reports, entries, texts, res, stats, unconverted, source, partial)
    for k, v in sorted(stats.items()):
        print(f"  {v:7,d}  {k}")
    for name, words in texts.items():
        hit = [r for r in words if r in res.rule_of]
        print(f"  {name}: {len(hit):,} of {len(words):,} roots linked; "
              f"{sum(words[r] for r in hit):,} of {sum(words.values()):,} words with a root")
    print(f"Report: {reports / '06_salmone_import.md'}")
    return 0


def write_report(reports: Path, entries: list[Entry], texts: dict[str, Counter], res: Links, stats: Counter,
                 unconverted: Counter, source: Path, partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    by_no = {e.no: e for e in entries}
    total: Counter = sum(texts.values(), Counter())
    lines = [
        "# 06 Salmone import and root links", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run**." if partial else "Full run."),
        "Counts and Buckwalter keys only.", "",
        f"Source `salmone.xml`, SHA-256 `{common.sha256_of(source)}`.", "",
        "## Counts", "", "| Item | Count |", "| --- | ---: |",
        *[f"| {k} | {v:,} |" for k, v in sorted(stats.items())], "",
        "Unconverted characters: " + (", ".join(f"U+{ord(c):04X} x{n}" for c, n in unconverted.most_common()) or "none"),
    ]
    for name, words in texts.items():
        roots, tokens = Counter(), Counter()
        for r, n in words.items():
            rule = res.rule_of.get(r, "not in Salmone")
            roots[rule] += 1
            tokens[rule] += n
        all_words = sum(words.values())
        linked = [r for r in words if r in res.rule_of]
        lines += ["", f"## {name}: {len(linked):,} of {len(words):,} roots, "
                      f"{sum(words[r] for r in linked):,} of {all_words:,} words with a root", "",
                  "| Rule | Roots | Words | Share of words |", "| --- | ---: | ---: | ---: |",
                  *[f"| {k} | {n:,} | {tokens[k]:,} | {tokens[k] / max(all_words, 1):.1%} |"
                    for k, n in roots.most_common()]]
        miss = sorted((r for r in words if r not in res.rule_of), key=lambda r: (-words[r], r))
        lines += ["", f"### {name}: roots without an entry ({len(miss)})", "",
                  ", ".join(f"`{r}` {words[r]:,}" for r in miss) or "none"]
    weak = sorted((r for r, k in res.rule_of.items() if k == "weak_variant"), key=lambda r: (-total[r], r))
    lines += ["", f"## Weak variants, to check ({len(weak)})", "",
              ", ".join(f"`{r}` -> `{res.key_of[r]}`" for r in weak) or "none"]
    heads: dict[str, list[str]] = defaultdict(list)
    for r, no, seq, rule in res.rows:
        if rule == "headword_passage":
            heads[r].append(f"`{by_no[no].segments[seq - 1].headword_bw}` in `{by_no[no].key}`")
    lines += ["", f"## Headword passages, to check ({len(heads)})", "",
              *[f"- `{r}`: {'; '.join(v)}" for r, v in sorted(heads.items())]]
    lines += ["", "## Source keys that are not roots", "",
              ", ".join(f"{e.no} `{e.key}`" for e in entries if not e.roots) or "none"]
    (reports / "06_salmone_import.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(common.SAMPLES_DIR, out / "content.sqlite", out / "reports", partial=True)
    return run(common.RAW_DIR, common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
