"""Place every quoted phrase of the downloaded hadith commentaries on our hadith (count-only, no import).

Usage (from the project root, after hc_check.py; in the background: about 20 minutes):
    .venv\\Scripts\\python.exe -I code/pipeline/hc_place.py                 # every copy
    .venv\\Scripts\\python.exe -I code/pipeline/hc_place.py --copy shamela4-1455

The commentators explain a hadith phrase by phrase: "qawluhu" ("his words") and the words
quoted, or the words in brackets. This script follows each copy in reading order and:

1. knows which hadith is being explained at each point (the *context*): the last hadith the
   copy printed (hc_check's 5-gram test) or named by a paragraph number, in the numbering
   hc_check found confirmed for that copy. A number that several far-apart hadith share
   (Malik's restart in each kitab) is read as the group nearest the previous context.
2. cuts a piece at every "qawluhu" and at every bracket, and looks up the words that follow
   (up to 15, or to the closing bracket) in our text of the context hadith and of the 5
   hadith either side: the longest run of them, starting with the first, found as written
   (letters only; the first word may differ by a leading wa-/fa-).
3. places it:
   - phrase:   2 words or more, at one place;
   - order:    2 words or more, at several places: the first after the last phrase placed;
   - one_word: only the first word, at exactly one place in the context hadith;
   - chapter:  not in the hadith, but in the title or opening text of the context's chapter;
   - none:     not found (a bracket that is not found is not counted: brackets hold much
     else). It then belongs to the hadith as a whole.
   A control looks the same phrase up in the hadith 37 places later, to show how often
   each class happens by chance.
4. counts, for each of our hadith: a phrase placed on its words while it was the context
   (own), a phrase placed on it from a neighbour's comment (neighbour), the context only
   (its number or text is there, no phrase placed on it), or nothing.

Writes output/reports/hadith-commentaries-placement.{md,json}, the hadith with nothing
in hadith-commentaries-uncommented.csv, and one CSV a copy in output/hadith_commentaries/
placement/ (piece, page, kind, context keys, key, first and last word position, words
matched, anchor). Prints counts and ids only, never text. Nothing is imported.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import multiprocessing as mp
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402
from hc_check import (ARABIC_WORD, CONTROL_SHIFT, PRINTED, WORK_COLLECTIONS, Ours, drop_honorifics,  # noqa: E402
                      fold, from_buckwalter, grams, load_copy, longest_increasing, number_at_start)
from hc_download import COPIES_CSV, MANIFEST, read_copies  # noqa: E402

PHRASE_MAX = 15            # words looked at after "qawluhu"
BRACKET_MAX = 30           # words looked at inside a bracket
NEIGHBOURS = 5             # hadith either side of the context that a phrase may fall in
GROUP_GAP = 3              # keys of one number further apart than this are separate groups
SCHEME_TRUST = 0.5         # a numbering is followed when this share of its in-order numbers is confirmed,
SCHEME_OVER_CONTROL = 20   # or when it has this many times its control's confirmations (short glosses
SCHEME_MIN = 100           # quote too little to confirm every number), and at least this many
PLACEMENT_DIR = PROJECT_ROOT / "output" / "hadith_commentaries" / "placement"

QAWL = {fold(w) for w in from_buckwalter("qwlh wqwlh fqwlh qwlhA wqwlhA qwlhm wqwlhm")[0].split()}
OPEN = set("([{" + chr(0xAB))
CLOSE = set(")]}" + chr(0xBB))
CONJ = (chr(0x648), chr(0x641))   # wa-, fa-
# "qawluhu bab ..." quotes a chapter heading; "qawluhu ta'ala ..." a verse: the quote starts after them
# a lone sad is the honorific abbreviated
LEAD = {fold(w) for w in from_buckwalter("bAb tEAlY S")[0].split()}
BAB = fold(from_buckwalter("bAb")[0])
OPENS, CLOSES = 1, 2


# ---------------------------------------------------------------- text helpers (tested)

def tokens_of(line: str) -> list[tuple[str, int]]:
    """(folded word, flags) for each Arabic word of a line, honorifics left out. Flags: OPENS
    when an opening bracket stands before the word, CLOSES when a closing one follows it."""
    ms = [m for m in ARABIC_WORD.finditer(line) if fold(m[0])]
    out = []
    for j, m in enumerate(ms):
        before = line[ms[j - 1].end() if j else 0:m.start()]
        after = line[m.end():ms[j + 1].start() if j + 1 < len(ms) else len(line)]
        flags = (OPENS if OPEN & set(before) else 0) | (CLOSES if CLOSE & set(after) else 0)
        out.append((str(j), fold(m[0]), flags))
    kept = drop_honorifics([(i, f) for i, f, _ in out])
    return [(out[int(i)][1], out[int(i)][2]) for i, _ in kept]


IBN, BN = fold(from_buckwalter("Abn")[0]), fold(from_buckwalter("bn")[0])


def same_word(word: str) -> str:
    """One spelling for comparing words: ibn is written with or without its alef."""
    return BN if word == IBN else word


def loose(word: str) -> str:
    """The word without a leading wa-/fa-, for the first word of a phrase."""
    return word[1:] if len(word) > 3 and word.startswith(CONJ) else word


def longest_prefix(hw: list[str], phrase: list[str]) -> tuple[int, list[int]]:
    """The longest run of the phrase's first words found in hw, and every start where it is."""
    if not phrase:
        return 0, []
    first = loose(phrase[0])
    best, at = 0, []
    for s, w in enumerate(hw):
        if w != phrase[0] and loose(w) != first:
            continue
        n = 1
        while n < len(phrase) and s + n < len(hw) and hw[s + n] == phrase[n]:
            n += 1
        if n > best:
            best, at = n, [s]
        elif n == best:
            at.append(s)
    return best, at


def nearest_group(keys: list[str], order: dict[str, int], previous: int) -> list[str]:
    """The keys of one number that sit together, nearest to (and preferably after) the previous context."""
    ks = sorted(keys, key=order.get)
    groups, cur = [], [ks[0]]
    for k in ks[1:]:
        if order[k] - order[cur[-1]] > GROUP_GAP:
            groups.append(cur)
            cur = []
        cur.append(k)
    groups.append(cur)
    return min(groups, key=lambda g: (order[g[0]] < previous, abs(order[g[0]] - previous)))


def place(phrase: list[str], context: list[str], window: list[str], words: dict[str, list[str]],
          order: dict[str, int], last: tuple[int, int]) -> tuple[str, str | None, int, int]:
    """(anchor, key, start, words matched) for one phrase. `last` is (key order, position) of
    the phrase placed before, so that among several places the next in reading order wins."""
    found = []
    best = 0
    for k in window:
        n, at = longest_prefix(words.get(k, []), phrase)
        if n > best:
            best, found = n, [(k, s) for s in at]
        elif n == best and n:
            found += [(k, s) for s in at]
    if best >= 2:
        found.sort(key=lambda x: (x[0] not in context, order[x[0]], x[1]))
        ctx = [x for x in found if x[0] in context] or found
        after = [x for x in ctx if (order[x[0]], x[1]) >= last]
        k, s = (after or ctx)[0]
        return ("phrase" if len(found) == 1 else "order"), k, s, best
    if best == 1:
        own = [x for x in found if x[0] in context]
        if len(own) == 1 and len(found) == 1 and len(phrase[0]) >= 3:
            return "one_word", own[0][0], own[0][1], 1
    return "none", None, -1, best


def in_chapter(phrase: list[str], context: list[str], window: list[str], ours) -> tuple | None:
    """The chapter (of the window's hadith) whose title or opening text has the phrase's first
    2 words or more, with or without a leading "bab" or "ta'ala". "qawluhu bab" with no words
    found is a comment on the heading itself: the context's chapter."""
    tries = [phrase, phrase[1:]] if phrase and phrase[0] in LEAD else [phrase]
    for ch in dict.fromkeys(ours.chapter.get(k) for k in context + window):
        if any(longest_prefix(ours.chapter_words.get(ch, []), p)[0] >= 2 for p in tries):
            return ch
    if phrase and phrase[0] == BAB:
        return ours.chapter.get(context[0])
    return None


# ---------------------------------------------------------------- our hadith, with positions

class Placing(Ours):
    def __init__(self, db: Path):
        super().__init__(db)
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = defaultdict(list)
        for k, p, t, part in con.execute(
                "SELECT hadith_key, position, text, part FROM hadith_word ORDER BY hadith_key, position"):
            f = fold(t)
            if f:
                rows[k].append((f"{p}|{part or ''}", f))
        self.pos, self.part, self.folded = {}, {}, {}
        for k, ws in rows.items():
            kept = drop_honorifics(ws)
            self.pos[k] = [int(x.split("|")[0]) for x, _ in kept]
            self.part[k] = [x.split("|")[1] for x, _ in kept]
            self.folded[k] = [same_word(f) for _, f in kept]
        self.chapter = {k: (c, ch) for k, c, ch in con.execute("SELECT key, collection, chapter_no FROM hadith")}
        self.chapter_words = {}
        for c, ch, title, intro in con.execute("SELECT collection, chapter_no, title_ar, intro_ar FROM hadith_chapter"):
            self.chapter_words[(c, ch)] = [same_word(fold(w)) for w in ARABIC_WORD.findall(f"{title} {intro}") if fold(w)]
        con.close()


# ---------------------------------------------------------------- one copy

def copy_tokens(lines: list[tuple[str, int]]):
    folded, flags, pages, starts = [], bytearray(), [], []
    for line, page in lines:
        n = number_at_start(line)
        if n is not None:
            starts.append((len(folded), n))
        for f, fl in tokens_of(line):
            folded.append(same_word(f))
            flags.append(fl)
            pages.append(page)
    return folded, flags, pages, starts


def events_for(c: str, folded: list[str], starts, scheme: str | None, ours: Placing) -> list[tuple[int, list[str], str]]:
    """(token position, context keys, how) in reading order: printed hadith and numbers."""
    g2k, k2g = ours.index(c)
    gs = grams(folded)
    hits = [(i, g) for i, g in enumerate(gs) if g in g2k]
    present = {g for _, g in hits}
    order = {k: i for i, k in enumerate(ours.keys[c])}
    unique_pos = defaultdict(list)
    for i, g in hits:
        ks = g2k[g]
        if len(ks) == 1:
            unique_pos[next(iter(ks))].append(i)
    ev = []
    for k in ours.keys[c]:
        if not k2g[k] or len(k2g[k] & present) / len(k2g[k]) < PRINTED:
            continue
        ps = unique_pos.get(k, [])
        if len(ps) < 3:
            continue
        span = max(2 * len(ours.folded.get(k, [])), 40)
        j = max(range(len(ps)), key=lambda x: bisect.bisect_right(ps, ps[x] + span) - x)
        ev.append((ps[j], [k], "printed"))
    table = ours.numbers[c].get(scheme) if scheme else None
    if table:
        named = [(p, n) for p, n in starts if n in table]
        run = [named[j] for j in longest_increasing([n for _, n in named])]
        ev.sort()
        for p, n in run:
            i = bisect.bisect_left(ev, (p,)) - 1
            previous = order[ev[i][1][-1]] if i >= 0 else 0
            ev.insert(i + 1, (p, nearest_group(table[n], order, previous), "number"))
    ev.sort(key=lambda e: e[0])
    return ev


def trusted_scheme(check: dict | None) -> str | None:
    if not check or not check.get("best_scheme"):
        return None
    s = check["schemes"][check["best_scheme"]]
    share = s["in_order"] and s["confirmed"] >= SCHEME_TRUST * s["in_order"]
    over = s["confirmed"] >= max(SCHEME_MIN, SCHEME_OVER_CONTROL * (s["phrase_control"] + 1))
    return check["best_scheme"] if share or over else None


def place_copy(row: dict, entry: dict, checks: dict, ours: Placing) -> dict:
    lines, _ = load_copy(row, entry)
    folded, flags, pages, starts = copy_tokens(lines)
    out = {"copy": row["copy"], "work": row["work"], "collection": row["collection"], "words": len(folded),
           "collections": {}}
    detail = []
    for c in WORK_COLLECTIONS.get(row["collection"], (row["collection"],)):
        scheme = trusted_scheme((checks.get(row["copy"]) or {}).get(c))
        r, d = place_against(c, folded, flags, pages, starts, scheme, ours)
        out["collections"][c] = r
        detail += [(c, *x) for x in d]
    return {"result": out, "detail": detail}


def place_against(c, folded, flags, pages, starts, scheme, ours: Placing):
    keys = ours.keys[c]
    order = {k: i for i, k in enumerate(keys)}
    ev = events_for(c, folded, starts, scheme, ours)
    ev_pos = [e[0] for e in ev]
    counts = Counter()
    control = Counter()
    own, neighbour, contexted = set(), set(), set()
    chapters_commented = set()
    isnad = matn = 0
    detail = []
    last = (-1, -1)
    last_ctx = None
    for _, ks, how in ev:
        contexted.update(ks)
        counts["events_" + how] += 1
    piece = 0
    i = 0
    n = len(folded)
    while i < n:
        f = folded[i]
        if f in QAWL:
            kind, phrase = "qawl", []
            j = i + 1
            while j < n and len(phrase) < PHRASE_MAX and folded[j] not in QAWL:
                phrase.append(folded[j])
                j += 1
        elif flags[i] & OPENS and not (i and folded[i - 1] in QAWL):
            kind, phrase = "bracket", []
            j = i
            while j < n and len(phrase) < BRACKET_MAX:
                phrase.append(folded[j])
                j += 1
                if flags[j - 1] & CLOSES:
                    break
        else:
            i += 1
            continue
        e = bisect.bisect_right(ev_pos, i) - 1
        if e < 0:
            if kind == "qawl":
                counts["qawl_no_context"] += 1
            i += 1
            continue
        context = ev[e][1]
        if context is not last_ctx:
            last, last_ctx = (-1, -1), context
        lo = max(0, min(order[k] for k in context) - NEIGHBOURS)
        hi = min(len(keys), max(order[k] for k in context) + NEIGHBOURS + 1)
        window = keys[lo:hi]
        anchor, k, s, m = place(phrase[1:] if phrase and phrase[0] in LEAD else phrase,
                                context, window, ours.folded, order, last)
        if anchor == "none" and kind == "qawl":
            ch = in_chapter(phrase, context, window, ours)
            if ch:
                anchor = "chapter"
                chapters_commented.add(ch)
        if kind == "bracket" and anchor in ("none", "one_word"):
            i += 1
            continue
        piece += 1
        counts[f"{kind}_{anchor}"] += 1
        counts[kind] += 1
        if anchor in ("phrase", "order") and m >= 3:
            counts[f"{kind}_placed3"] += 1
        if k:
            last = (order[k], s)
            near = "own" if k in context else "neighbour"
            counts[f"{kind}_{anchor}_{near}"] += 1
            (own if near == "own" else neighbour).add(k)
            part = ours.part[k][s:s + m]
            isnad += part.count("isnad")
            matn += part.count("matn")
            first, lastpos = ours.pos[k][s], ours.pos[k][s + m - 1]
        else:
            first = lastpos = None
        detail.append((piece, pages[i], kind, " ".join(context), k or "", first, lastpos, m, anchor))
        # control: the same phrase, the hadith 37 places later
        if kind == "qawl":
            shifted = [keys[(order[x] + CONTROL_SHIFT) % len(keys)] for x in context]
            lo2 = (order[shifted[0]] - NEIGHBOURS) % len(keys)
            win2 = [keys[(lo2 + t) % len(keys)] for t in range(len(window))]
            a2, k2, _, m2 = place(phrase, shifted, win2, ours.folded, order, (-1, -1))
            control[a2] += 1
            if k2:
                control[f"{a2}_{'own' if k2 in shifted else 'neighbour'}"] += 1
            control["placed3"] += a2 in ("phrase", "order") and m2 >= 3
        i += (1 + m) if kind == "qawl" else max(1, m)
    outcome = Counter()
    uncommented = []
    for k in keys:
        if k in own:
            outcome["phrase_own"] += 1
        elif k in neighbour:
            outcome["phrase_neighbour"] += 1
        elif k in contexted:
            outcome["context_only"] += 1
        else:
            outcome["nothing"] += 1
            uncommented.append(k)
            if ours.chapter.get(k) in chapters_commented:
                outcome["nothing_chapter_commented"] += 1
    return ({"hadith": len(keys), "scheme": scheme, "pieces": piece, "counts": dict(counts),
             "control": dict(control), "isnad_words": isnad, "matn_words": matn,
             "outcome": dict(outcome), "uncommented": uncommented}, detail)


# ---------------------------------------------------------------- driver

_OURS = None
_CHECKS = None


def _init(db: str, checks: dict) -> None:
    global _OURS, _CHECKS
    _OURS = Placing(Path(db))
    _CHECKS = checks


def _work(args):
    row, entry = args
    try:
        d = place_copy(row, entry, _CHECKS, _OURS)
    except Exception as e:  # noqa: BLE001  one bad copy must not stop the others
        return {"result": {"copy": row["copy"], "error": repr(e)[:300]}}
    PLACEMENT_DIR.mkdir(parents=True, exist_ok=True)
    with open(PLACEMENT_DIR / f"{row['copy']}.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["collection", "piece", "page", "kind", "context", "key", "first_position", "last_position",
                    "words_matched", "anchor"])
        w.writerows(d["detail"])
    return {"result": d["result"]}


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "-"


def write_markdown(results: list[dict], path: Path) -> None:
    L = ["# Hadith commentaries: every quoted phrase placed on our hadith", "",
         "Count-only, written by `code/pipeline/hc_place.py`. *Qawl*: pieces opened by \"qawluhu\".",
         "*Placed*: the words after it found in the context hadith or its 5 neighbours (2 words or",
         "more: phrase or order; the first word only, once: one word). *Chapter*: found in the chapter's",
         "title or opening text. *Control*: the same phrases looked up in the hadith 37 places later.",
         "*On a neighbour*: phrases placed on a hadith next to the one being explained, against the",
         "control's (a neighbour placement is only as good as its excess over the control).",
         "*Brackets*: bracketed words found in the hadith (2 or more). Hadith: *own*, a phrase placed",
         "on it while it was being explained; *neighbour*, placed from a neighbour's comment; *context*,",
         "its number or text is in the copy but no phrase is placed on it; *nothing*.", "",
         "| Copy | Work | Collection | Numbering | Qawl | Placed | of which order | One word | Chapter | "
         "Not found | Control placed | 3+ words (control) | On a neighbour (control) | Brackets placed | Isnad share | Own | Neighbour | Context only | "
         "Nothing (chapter commented) |",
         "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in results:
        if "error" in r:
            L.append(f"| {r['copy']} | error |" + " |" * 17)
            continue
        for c, x in r["collections"].items():
            k, o, ct = x["counts"], x["outcome"], x["control"]
            q = k.get("qawl", 0)
            placed = k.get("qawl_phrase", 0) + k.get("qawl_order", 0)
            cq = sum(v for a, v in ct.items() if a in ("phrase", "order", "one_word", "none"))
            cp = ct.get("phrase", 0) + ct.get("order", 0)
            nb = k.get("qawl_phrase_neighbour", 0) + k.get("qawl_order_neighbour", 0)
            cnb = ct.get("phrase_neighbour", 0) + ct.get("order_neighbour", 0)
            L.append(
                f"| {r['copy']} | {r['work']} | {c} | {x['scheme'] or '-'} | {q:,} | {placed:,} ({pct(placed, q)}) | "
                f"{k.get('qawl_order', 0):,} | {k.get('qawl_one_word', 0):,} | {k.get('qawl_chapter', 0):,} | "
                f"{k.get('qawl_none', 0):,} ({pct(k.get('qawl_none', 0), q)}) | {pct(cp, cq)} | "
                f"{pct(k.get('qawl_placed3', 0), q)} ({pct(ct.get('placed3', 0), cq)}) | "
                f"{nb:,} ({cnb:,}) | "
                f"{k.get('bracket', 0):,} | {pct(x['isnad_words'], x['isnad_words'] + x['matn_words'])} | "
                f"{o.get('phrase_own', 0):,} | {o.get('phrase_neighbour', 0):,} | {o.get('context_only', 0):,} | "
                f"{o.get('nothing', 0):,} ({o.get('nothing_chapter_commented', 0):,}) |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--copy", action="append", help="only these copies")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args(argv)
    check_json = REPORTS_DIR / "hadith-commentaries-check.json"
    checks = {c["copy"]: c.get("collections", {}) for c in json.loads(check_json.read_text(encoding="utf-8"))["copies"]}
    rows = read_copies(COPIES_CSV)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entries = {**manifest.get("openiti", {}).get("copies", {}), **manifest.get("shamela4", {}).get("copies", {})}
    rows = [r for r in rows if r["copy"] in entries and (not args.copy or r["copy"] in args.copy)]
    rows.sort(key=lambda r: -sum(f.get("size", 0) for f in entries[r["copy"]]["files"]))
    print(f"{len(rows)} copies to place")
    done = []
    with mp.Pool(args.jobs, initializer=_init, initargs=(str(CONTENT_DB), checks)) as pool:
        for d in pool.imap_unordered(_work, [(r, entries[r["copy"]]) for r in rows]):
            done.append(d["result"])
            r = d["result"]
            if "error" in r:
                print(f"  {r['copy']}: ERROR {r['error'][:160]}", flush=True)
            else:
                print("  " + r["copy"] + ": " + ", ".join(
                    f"{c} pieces {x['pieces']} own {x['outcome'].get('phrase_own', 0)} nothing "
                    f"{x['outcome'].get('nothing', 0)}/{x['hadith']}" for c, x in r["collections"].items()), flush=True)
    order = {r["copy"]: i for i, r in enumerate(read_copies(COPIES_CSV))}
    done.sort(key=lambda r: order[r["copy"]])
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    suffix = "" if not args.copy else "-partial"
    with open(REPORTS_DIR / f"hadith-commentaries-uncommented{suffix}.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["copy", "collection", "key"])
        for r in done:
            for c, x in r.get("collections", {}).items():
                for k in x["uncommented"]:
                    w.writerow([r["copy"], c, k])
    slim = [{**r, "collections": {c: {k: v for k, v in x.items() if k != "uncommented"}
                                  for c, x in r.get("collections", {}).items()}} for r in done]
    (REPORTS_DIR / f"hadith-commentaries-placement{suffix}.json").write_text(
        json.dumps({"copies": slim}, indent=1, ensure_ascii=True), encoding="utf-8")
    write_markdown(done, REPORTS_DIR / f"hadith-commentaries-placement{suffix}.md")
    print(f"wrote {REPORTS_DIR.name}/hadith-commentaries-placement{suffix}.md, .json, uncommented CSV; "
          f"{PLACEMENT_DIR.relative_to(PROJECT_ROOT).as_posix()}/<copy>.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
