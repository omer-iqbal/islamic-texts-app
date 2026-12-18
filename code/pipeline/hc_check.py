"""Validate the downloaded hadith commentaries against our hadith (count-only, no import).

Usage (from the project root, in the background: about 15 minutes):
    .venv\\Scripts\\python.exe -I code/pipeline/hc_check.py                 # every copy
    .venv\\Scripts\\python.exe -I code/pipeline/hc_check.py --copy shamela4-1455

Reads data/raw/hadith/commentaries/ (written by hc_download.py), the copy list
data/overrides/hadith_commentary_copies.csv and our hadith in output/content/content.sqlite.
For every copy, against its collection:

- coverage: for each of our hadith, the share of its word 5-grams that the copy has
  (letters only: marks, tatweel and alef/ya/ta marbuta forms folded). 0.5 or more counts
  as the hadith printed in the copy.
- numbering: the numbers that open a paragraph, each tried against every numbering we hold
  (print_number, abd_al_baqi, abd_al_baqi_fawaz, sunnah_com, sanadset, the key's number).
  A number agrees when the hadith it names is the one the next 200 words quote. The
  numbers kept are the longest increasing run, so numbered lists inside a comment drop out.
  Where the copy does not print the hadith, the comment's text up to the next number is
  tried too: it confirms the number when it shares at least 2 distinctive 3-word phrases
  (found in at most 50 hadith) with the hadith named. A control counts the same against
  the hadith 37 places later, to show how often that happens by chance.
- reached: a hadith printed in the copy, or named by a confirmed number of the best
  numbering. The keys not reached go to a CSV.
- text: where the copy prints a hadith in one place, its words aligned with ours: how many
  hadith are identical in letters, and how many words differ; on words with the same
  letters, how often the vowel marks are the same too.
- copies of one work: the share of each copy's 5-grams (a fixed 1-in-8 sample) found in the
  other, both ways.
- editions: each copy's print card (Shamela's betaka, OpenITI's header and .yml) kept
  verbatim in a JSON report, for the edition record.

Writes output/reports/hadith-commentaries-check.{json,md}, hadith-commentaries-unreached.csv
and hadith-commentary-editions.json. Prints counts and ids only, never text.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import difflib
import hashlib
import json
import multiprocessing as mp
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arabic import from_buckwalter  # noqa: E402
from common import CONTENT_DB, REPORTS_DIR, utf8_console  # noqa: E402
from hc_download import COPIES_CSV, MANIFEST, OUT_DIR, read_copies  # noqa: E402

N = 5                      # gram length, in words
PRINTED = 0.5              # share of a hadith's grams that counts as printed
WINDOW = 200               # words after a number that must quote its hadith
SAMPLE = 8                 # 1 in SAMPLE grams kept for comparing copies
PHRASE = 3                 # phrase length, in words, for numbers whose text does not quote the hadith
PHRASE_COMMON = 50         # a phrase found in more hadith than this says nothing
PHRASE_MIN = 2             # distinct phrases shared with the named hadith that confirm a number
CONTROL_SHIFT = 37         # the control: the hadith this many places later in the collection
SCHEMES = ("print_number", "abd_al_baqi", "abd_al_baqi_fawaz", "sunnah_com", "sanadset", "key")
WORK_COLLECTIONS = {"sahihayn": ("bukhari", "muslim")}

# ---------------------------------------------------------------- text helpers (tested)

MARKS = re.compile("[\u064B-\u065F\u0670\u06D6-\u06ED]")
LETTER_FOLDS = str.maketrans({"\u0622": "\u0627", "\u0623": "\u0627", "\u0625": "\u0627", "\u0671": "\u0627",
                              "\u0649": "\u064A", "\u0629": "\u0647", "\u0624": "\u0648", "\u0626": "\u064A",
                              "\u0640": None})
ARABIC_WORD = re.compile("[\u0621-\u063A\u0640-\u065F\u0670\u0671]+")
LETTER = re.compile("[\u0621-\u063A\u0641-\u064A\u0671]")
DIGITS = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669",
                       "0123456789")
D = "[0-9\u0660-\u0669]"
NUMBER_AT_START = [
    re.compile(rf"^\W{{0,3}}?({D}{{1,5}})\s*[\)\]]?\s*[-\u2013\u2014]"),          # 12 -   (12) -
    re.compile(rf"^\W{{0,3}}?{D}{{1,2}}\s*/\s*({D}{{1,5}})\s*[-\u2013\u2014]"),     # 3/ 12 -
    re.compile(rf"^\s*[\[\(]\s*({D}{{1,5}})\s*[\]\)]"),                              # [12]   (12)
]
OPENITI_HEAD = re.compile(r"^(#+\s*[|$]*\s*)")
TAG = re.compile(r"<[^>]*>")


def fold(word: str) -> str:
    """Letters only, in one spelling: marks and tatweel dropped, alef/ya/hamza seats folded."""
    return MARKS.sub("", word).translate(LETTER_FOLDS)


# Honorifics: prints write them as ligature signs (U+FDFA and others, which are not words
# here) or in full. They are left out on both sides when comparing, as a print convention.
HONORIFICS = ["Sly Allh Elyh wslm", "Sly Allh Elyh wAlh wslm", "rDy Allh Enh", "rDy Allh EnhA",
              "rDy Allh EnhmA", "rDy Allh Enhm", "rDy Allh Enhn", "Elyh AlslAm", "ElyhA AlslAm",
              "ElyhmA AlslAm", "Elyhm AlslAm", "Elyh AlSlAp wAlslAm", "Ez wjl", "jl wElA",
              "sbHAnh wtEAlY", "tbArk wtEAlY", "rHmh Allh", "rHmhm Allh"]


def _folded_phrase(bw: str) -> tuple[str, ...]:
    return tuple(fold(w) for w in from_buckwalter(bw)[0].split())


def drop_honorifics(words: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """The words without honorific phrases written in full (longest phrase first)."""
    out, i, folded = [], 0, [f for _, f in words]
    while i < len(words):
        for ph in _PHRASES:
            if tuple(folded[i:i + len(ph)]) == ph:
                i += len(ph)
                break
        else:
            out.append(words[i])
            i += 1
    return out


def words_of(line: str) -> list[tuple[str, str]]:
    """(as printed, folded) for each Arabic word of a line."""
    out = []
    for w in ARABIC_WORD.findall(line):
        f = fold(w)
        if f:
            out.append((w.replace("\u0640", ""), f))
    return out


_PHRASES = sorted({_folded_phrase(h) for h in HONORIFICS}, key=len, reverse=True)


def number_at_start(line: str) -> int | None:
    """The number that opens a paragraph, in Western or Arabic-Indic digits."""
    for rx in NUMBER_AT_START:
        m = rx.match(line)
        if m:
            return int(m[1].translate(DIGITS))
    return None


def shamela_lines(pages: list[dict]) -> list[tuple[str, int]]:
    """(line, page_id) in print order. Shamela 4's page_id is the print order (its
    sequence_num is not). Lines are split on CR or LF; markup is dropped. Footnotes are
    the editor's and are left out."""
    out = []
    for p in sorted(pages, key=lambda p: p["page_id"]):
        for line in re.split(r"[\r\n]+", p.get("body") or ""):
            line = TAG.sub("", line).strip()
            if line:
                out.append((line, p["page_id"]))
    return out


def openiti_lines(text: str) -> list[tuple[str, int]]:
    """(line, page number) for an OpenITI file: the header is skipped, '~~' continuation
    lines are joined, page markers and milestones are dropped (they close the page)."""
    body = text.split("#META#Header#End#", 1)[-1]
    body = re.sub(r"\n~~", " ", body)
    out, page = [], 0
    for raw in body.split("\n"):
        for m in re.finditer(r"PageV\d+P(\d+)", raw):
            page = int(m[1])
        line = re.sub(r"PageV\d+P\d+|\bms\d+\b", " ", raw)
        line = OPENITI_HEAD.sub("", line).strip()
        if line:
            out.append((line, page))
    return out


def gram_hash(words: list[str]) -> int:
    return int.from_bytes(hashlib.blake2b(" ".join(words).encode("utf-8"), digest_size=8).digest(), "big")


def grams(words: list[str], n: int = N) -> list[int]:
    return [gram_hash(words[i:i + n]) for i in range(len(words) - n + 1)]


def longest_increasing(seq: list[int]) -> list[int]:
    """Indexes of a longest strictly increasing subsequence."""
    tails, tail_idx, prev = [], [], [-1] * len(seq)
    for i, v in enumerate(seq):
        j = bisect.bisect_left(tails, v)
        if j == len(tails):
            tails.append(v)
            tail_idx.append(i)
        else:
            tails[j] = v
            tail_idx[j] = i
        prev[i] = tail_idx[j - 1] if j else -1
    out, i = [], tail_idx[-1] if tail_idx else -1
    while i >= 0:
        out.append(i)
        i = prev[i]
    return out[::-1]


def number_group(keys: list[str], anchors: list[str], order: dict[str, int]) -> set[str]:
    """The hadith a confirmed number reaches: those it was confirmed on, and the others it
    names that sit next to them (one number for several chains, as Abd al-Baqi numbers
    Muslim). Keys far away only share the number (Malik's numbers restart in each kitab)."""
    pos = sorted(order[a] for a in anchors)
    return {k for k in keys if any(abs(order[k] - x) <= len(keys) for x in pos)}


def compare_words(ours: list[tuple[str, str]], theirs: list[tuple[str, str]]) -> dict:
    """Align two word lists on their letters. Counts: our words matched, our words
    differing, and among matched words those whose marks are the same too, when both
    sides have marks."""
    a = [f for _, f in ours]
    b = [f for _, f in theirs]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    matched = marks_both = marks_same = 0
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            matched += 1
            x, y = ours[blk.a + k][0], theirs[blk.b + k][0]
            if MARKS.search(x) and MARKS.search(y):
                marks_both += 1
                marks_same += x == y
    return {"words": len(a), "matched": matched, "differ": len(a) - matched,
            "marks_both": marks_both, "marks_same": marks_same}


# ---------------------------------------------------------------- our hadith

class Ours:
    def __init__(self, db: Path):
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        self.keys = defaultdict(list)
        for k, c in con.execute("SELECT key, collection FROM hadith ORDER BY collection, seq"):
            self.keys[c].append(k)
        words = defaultdict(list)
        for k, t in con.execute("SELECT hadith_key, text FROM hadith_word ORDER BY hadith_key, position"):
            f = fold(t)
            if f:
                words[k].append((t.replace("\u0640", ""), f))
        self.words = defaultdict(list, {k: drop_honorifics(w) for k, w in words.items()})
        self.numbers = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        for k, s, v in con.execute("SELECT hadith_key, scheme, value FROM hadith_ref"):
            if s in SCHEMES and v.strip().isdigit():
                self.numbers[k.split(":")[0]][s][int(v)].append(k)
        for c, ks in self.keys.items():
            for k in ks:
                n = k.split(":", 1)[1]
                if n.isdigit():
                    self.numbers[c]["key"][int(n)].append(k)
        con.close()
        self._index = {}
        self._phrases = {}

    def index(self, c: str):
        """gram -> keys, and each key's distinct grams, for one collection."""
        if c not in self._index:
            g2k, k2g = defaultdict(set), {}
            for k in self.keys[c]:
                gs = set(grams([f for _, f in self.words[k]]))
                k2g[k] = gs
                for g in gs:
                    g2k[g].add(k)
            self._index[c] = (g2k, k2g)
        return self._index[c]

    def phrases(self, c: str) -> dict[str, set[int]]:
        """Each hadith's distinctive 3-word phrases: those found in at most PHRASE_COMMON hadith."""
        if c not in self._phrases:
            k3 = {k: set(grams([f for _, f in self.words[k]], PHRASE)) for k in self.keys[c]}
            df = Counter(g for gs in k3.values() for g in gs)
            self._phrases[c] = {k: {g for g in gs if df[g] <= PHRASE_COMMON} for k, gs in k3.items()}
        return self._phrases[c]


# ---------------------------------------------------------------- one copy

def load_copy(row: dict, entry: dict) -> tuple[list[tuple[str, int]], dict]:
    files = [f["path"] for f in entry["files"] if not f.get("missing_upstream")]
    if row["source"] == "shamela4":
        base = OUT_DIR / f"shamela4/{int(row['ref'])}"
        pages = [json.loads(x) for x in open(base / "pages.jsonl", encoding="utf-8") if x.strip()]
        meta = json.loads((base / "book_metadata.json").read_text(encoding="utf-8"))
        foot = sum(1 for p in pages if (p.get("footnotes") or "").strip())
        return shamela_lines(pages), {"card": meta, "pages": len(pages), "pages_with_footnotes": foot}
    text = (OUT_DIR / files[0]).read_text(encoding="utf-8")
    header = text.split("#META#Header#End#", 1)[0]
    ymls = {Path(p).name: (OUT_DIR / p).read_text(encoding="utf-8") for p in files[1:]}
    return openiti_lines(text), {"card": {"header": header, "yml": ymls}}


def check_copy(row: dict, entry: dict, ours: Ours) -> dict:
    lines, edition = load_copy(row, entry)
    tokens: list[tuple[str, str]] = []
    starts: list[tuple[int, int]] = []          # (token position, number)
    letters = marks = 0
    for line, _page in lines:
        n = number_at_start(line)
        if n is not None:
            starts.append((len(tokens), n))
        ws = drop_honorifics(words_of(line))
        tokens += ws
        for w, _ in ws:
            letters += len(LETTER.findall(w))
            marks += len(MARKS.findall(w))
    folded = [f for _, f in tokens]
    gs = grams(folded)
    sample = sorted({g for g in gs if g % SAMPLE == 0})
    out = {"copy": row["copy"], "work": row["work"], "collection": row["collection"], "source": row["source"],
           "words": len(tokens), "marks_per_letter": round(marks / letters, 3) if letters else 0,
           "paragraph_numbers": len(starts), "collections": {}}
    for c in WORK_COLLECTIONS.get(row["collection"], (row["collection"],)):
        out["collections"][c] = check_against(c, tokens, gs, starts, ours)
    return {"result": out, "sample": sample, "edition": edition}


def check_against(c: str, tokens, gs, starts, ours: Ours) -> dict:
    g2k, k2g = ours.index(c)
    hits = [(i, g) for i, g in enumerate(gs) if g in g2k]
    present = {g for _, g in hits}
    share = {k: (len(k2g[k] & present) / len(k2g[k]) if k2g[k] else 0.0) for k in ours.keys[c]}
    buckets = Counter()
    for v in share.values():
        buckets["0" if v == 0 else "<0.2" if v < .2 else "0.2-0.5" if v < .5 else "0.5-0.9" if v < .9 else ">=0.9"] += 1
    printed = {k for k, v in share.items() if v >= PRINTED}

    # numbering: which hadith does the text after each number quote?
    pos = [i for i, _ in hits]
    quoted_after = []
    for p, n in starts:
        a, b = bisect.bisect_left(pos, p), bisect.bisect_left(pos, p + WINDOW)
        vote = Counter()
        for _, g in hits[a:b]:
            ks = g2k[g]
            if len(ks) <= 8:
                for k in ks:
                    vote[k] += 1 / len(ks)
        quoted_after.append({k for k, v in vote.items() if v >= 2})
    phrases = ours.phrases(c)
    order = {k: i for i, k in enumerate(ours.keys[c])}

    def shares(keys, window: set[int]) -> bool:
        return any(len(phrases.get(k, set()) & window) >= PHRASE_MIN for k in keys)

    def control(keys) -> list[str]:
        return [ours.keys[c][(order[k] + CONTROL_SHIFT) % len(ours.keys[c])] for k in keys]

    schemes = {}
    for s in SCHEMES:
        table = ours.numbers[c].get(s)
        if not table:
            continue
        named = [(i, n) for i, (_, n) in enumerate(starts) if n in table]
        run = [named[j] for j in longest_increasing([n for _, n in named])]
        counts = Counter()
        confirmed = set()
        for i, n in run:
            ks = table[n]
            p = starts[i][0]
            end = min(starts[i + 1][0] if i + 1 < len(starts) else len(tokens), p + 300)
            window = set(grams([f for _, f in tokens[p:end]], PHRASE))
            quoted = [k for k in ks if k in quoted_after[i]]
            phrased = [k for k in ks if shares([k], window)]
            counts["agree"] += bool(quoted)
            counts["quote_other"] += bool(quoted_after[i]) and not quoted
            counts["phrase_agree"] += bool(phrased)
            counts["phrase_control"] += shares(control(ks), window)
            if quoted or phrased:
                counts["confirmed"] += 1
                confirmed.update(number_group(ks, quoted + phrased, order))
        schemes[s] = {"named": len(named), "in_order": len(run), **{x: counts[x] for x in
                      ("agree", "quote_other", "phrase_agree", "phrase_control", "confirmed")},
                      "keys": sorted(confirmed)}
    best = max(schemes, key=lambda s: (schemes[s]["confirmed"], schemes[s]["in_order"]), default=None)
    by_number = set(schemes[best]["keys"]) if best else set()
    reached = by_number | printed

    # text: where a hadith is printed in one place, align it with ours
    unique_pos = defaultdict(list)          # key -> [(copy position, gram)]
    for i, g in hits:
        ks = g2k[g]
        if len(ks) == 1:
            unique_pos[next(iter(ks))].append((i, g))
    text = Counter()
    marks_both = marks_same = 0
    for k in printed:
        hs = unique_pos.get(k, [])
        w = ours.words[k]
        if len(hs) < 3:
            text["shared_text"] += 1
            continue
        ps = [i for i, _ in hs]
        span = max(2 * len(w), 40)
        j = max(range(len(ps)), key=lambda x: bisect.bisect_right(ps, ps[x] + span) - x)
        sel = hs[j:bisect.bisect_right(ps, ps[j] + span)]
        # where these grams sit in our hadith: the window reaches back to its first word
        # and on to its last, even where the isnad's opening is shared with other hadith
        at = {g: n for n, g in reversed(list(enumerate(grams([f for _, f in w]))))}
        start = sel[0][0] - at[sel[0][1]]
        end = sel[-1][0] + (len(w) - at[sel[-1][1]])
        r = compare_words(w, tokens[max(0, start - 5): end + 5])
        d = r["differ"]
        text["identical" if d == 0 else "1-2 words" if d <= 2 else "3-10 words" if d <= 10 else ">10 words"] += 1
        text["words"] += r["words"]
        text["words_differ"] += d
        marks_both += r["marks_both"]
        marks_same += r["marks_same"]
    for s in schemes.values():
        s.pop("keys")
    return {"hadith": len(ours.keys[c]), "share_buckets": dict(buckets), "printed": len(printed),
            "best_scheme": best, "schemes": schemes, "reached_by_number": len(by_number),
            "reached": len(reached), "unreached": [k for k in ours.keys[c] if k not in reached],
            "text": dict(text), "marks_both": marks_both, "marks_same": marks_same}


# ---------------------------------------------------------------- driver

_OURS = None


def _init(db: str) -> None:
    global _OURS
    _OURS = Ours(Path(db))


def _work(args):
    row, entry = args
    try:
        return check_copy(row, entry, _OURS)
    except Exception as e:  # noqa: BLE001  one bad copy must not stop the others
        return {"result": {"copy": row["copy"], "error": repr(e)[:300]}, "sample": [], "edition": {}}


def pairwise(samples: dict[str, list[int]], rows: list[dict]) -> list[dict]:
    by_work = defaultdict(list)
    for r in rows:
        if samples.get(r["copy"]):
            by_work[r["work"]].append(r["copy"])
    out = []
    for work, cs in by_work.items():
        sets = {c: set(samples[c]) for c in cs}
        for i, a in enumerate(cs):
            for b in cs[i + 1:]:
                inter = len(sets[a] & sets[b])
                out.append({"work": work, "a": a, "b": b, "a_in_b": round(inter / len(sets[a]), 3),
                            "b_in_a": round(inter / len(sets[b]), 3)})
    return out


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "-"


def write_markdown(results: list[dict], pairs: list[dict], path: Path) -> None:
    L = ["# Hadith commentaries: validation against our hadith", "",
         "Count-only, written by `code/pipeline/hc_check.py`. *Printed*: at least half of the hadith's",
         "5-grams are in the copy. *Numbering*: the scheme whose paragraph numbers are most often",
         "*confirmed*: the text after the number quotes that hadith, or shares at least 2 distinctive",
         "3-word phrases with it. *Control*: numbers whose text shares as many phrases with the hadith",
         "37 places later (chance). *Reached*: printed, or named by a confirmed number. *Identical* to",
         "*>10*: printed hadith by words differing from ours (letters only, honorifics left out).",
         "*Vowels same*: of words with the same letters and marks on both sides.", "",
         "| Copy | Work | Collection | Words | Marks/letter | Printed | Numbering | Confirmed (control) | Reached | "
         "Identical | 1-2 words | 3-10 | >10 | Vowels same |",
         "|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in results:
        if "error" in r:
            L.append(f"| {r['copy']} | error | | | | | | | | | | | | |")
            continue
        for c, x in r["collections"].items():
            s = x["schemes"].get(x["best_scheme"] or "", {})
            t = x["text"]
            L.append(f"| {r['copy']} | {r['work']} | {c} | {r['words']:,} | {r['marks_per_letter']} | "
                     f"{x['printed']:,} ({pct(x['printed'], x['hadith'])}) | {x['best_scheme'] or '-'} | "
                     f"{s.get('confirmed', 0):,} of {s.get('in_order', 0):,} ({s.get('phrase_control', 0):,}) | {x['reached']:,} ({pct(x['reached'], x['hadith'])}) | "
                     f"{t.get('identical', 0):,} | {t.get('1-2 words', 0):,} | {t.get('3-10 words', 0):,} | "
                     f"{t.get('>10 words', 0):,} | {pct(x['marks_same'], x['marks_both'])} |")
    L += ["", "## Copies of the same work", "", "Share of each copy's 5-grams (1-in-8 sample) found in the other.", "",
          "| Work | Copy A | Copy B | A in B | B in A |", "|---|---|---|---:|---:|"]
    for p in pairs:
        L.append(f"| {p['work']} | {p['a']} | {p['b']} | {p['a_in_b']:.1%} | {p['b_in_a']:.1%} |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--copy", action="append", help="only these copies")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args(argv)
    rows = read_copies(COPIES_CSV)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entries = {**manifest.get("openiti", {}).get("copies", {}), **manifest.get("shamela4", {}).get("copies", {})}
    rows = [r for r in rows if r["copy"] in entries and (not args.copy or r["copy"] in args.copy)]
    # largest first, so the pool ends evenly
    rows.sort(key=lambda r: -sum(f.get("size", 0) for f in entries[r["copy"]]["files"]))
    print(f"{len(rows)} copies to check")
    with mp.Pool(args.jobs, initializer=_init, initargs=(str(CONTENT_DB),)) as pool:
        done = []
        for d in pool.imap_unordered(_work, [(r, entries[r["copy"]]) for r in rows]):
            done.append(d)
            r = d["result"]
            if "error" in r:
                print(f"  {r['copy']}: ERROR {r['error'][:120]}")
            else:
                print("  " + r["copy"] + ": " + ", ".join(
                    f"{c} printed {x['printed']} reached {x['reached']}/{x['hadith']} by {x['best_scheme']}"
                    for c, x in r["collections"].items()), flush=True)
    order = {r["copy"]: i for i, r in enumerate(read_copies(COPIES_CSV))}
    done.sort(key=lambda d: order[d["result"]["copy"]])
    results = [d["result"] for d in done]
    pairs = pairwise({d["result"]["copy"]: d["sample"] for d in done}, rows)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(REPORTS_DIR / "hadith-commentaries-unreached.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["copy", "collection", "key"])
        for r in results:
            for c, x in r.get("collections", {}).items():
                for k in x["unreached"]:
                    w.writerow([r["copy"], c, k])
    slim = [{**r, "collections": {c: {k: v for k, v in x.items() if k != "unreached"}
                                  for c, x in r.get("collections", {}).items()}} for r in results]
    (REPORTS_DIR / "hadith-commentaries-check.json").write_text(
        json.dumps({"copies": slim, "pairs": pairs}, indent=1, ensure_ascii=True), encoding="utf-8")
    (REPORTS_DIR / "hadith-commentary-editions.json").write_text(
        json.dumps({d["result"]["copy"]: d["edition"] for d in done}, indent=1, ensure_ascii=True), encoding="utf-8")
    write_markdown(results, pairs, REPORTS_DIR / "hadith-commentaries-check.md")
    print(f"wrote {REPORTS_DIR.name}/hadith-commentaries-check.md, .json, -unreached.csv, hadith-commentary-editions.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
