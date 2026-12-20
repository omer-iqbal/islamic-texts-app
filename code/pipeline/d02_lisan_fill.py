"""d02 - Lisan al-'Arab: fill the places Shamela's copy lacks text, from JK's typing, in data/text/.

The user's decisions (2026-12-21, code/docs/arabic-dictionary-sources.md, "Lisan import"):
  - d01 wrote Shamela 4's copy to data/text/ as it is (one commit); this script fills the 10 places
    where it lacks text, as a commit of its own, so Git shows every change;
  - the text comes from JK's typing of the same Dar Sadir edition (OpenITI JK000880, its editors'
    notes removed by OpenITI, so the author's text alone; no vowel marks); the Shia typing is the
    check;
  - the page markers of the filled text go where the print turns the page (JK's turns, checked
    against Shia's), even where that puts lines Shamela counts on the page before onto the page the
    print has them on ("option 1").

What the loss looks like. In each place Shamela's page before the skip holds the start of its own
page and then, at once, the last lines of the last skipped page (or nothing more): one block of
text is lost from the middle. The script finds the block by aligning Shamela's text (letters only,
hamza seats, alif maqsura and ta marbuta set to one form, which two typings spell differently) with
JK's, and refines each join letter by letter, stepping over differences of up to five letters.
Where Shamela's letters at a join match both sides, Shamela's are kept.

The joins. The block goes after Shamela's last letter before the loss and what belongs to that word
on its line (punctuation, a note mark); it is JK's text from after the same word and what belongs to
it, to the end of its last lost word and what belongs to that. So each gap between two words keeps
its punctuation once, and a line break or page marker goes with the word after it. Each join is
checked: Shamela's 12 letters either side of it, with the block's, must read on in JK's text (and are
checked in Shia's, whose editors' notes sit in the text and can break the run).

The page turns. Each skipped page's marker goes where JK turns the page, if the Shia typing turns it
within 12 letters of that; if not, where Shia turns it, before the letter its page starts with, and
JK's marker for that page is taken out with one space after it. (JK's markers are off by hundreds of
letters near 13:97 and 15:393; Shia's agree with the page lengths of the print.) A turn before the
block goes at its start: Shamela's own page markers are never moved.

New entries. A record is cut inside the block where JK heads a root ('# <root>' then '# ] <root> :'),
when the root keeps the book's order between the entries either side; each is listed.

What changes, and nothing else: the block is inserted; JK's page markers in it are written as ours,
<page n="V:P"/>, for the page they open, or moved as above; OpenITI's markup in it is kept ('# '
paragraphs, '~~' wrapped lines, msN milestones: the app hides it). The proof, from the files written
back: with the blocks taken out, every volume is the text read, character for character; each block,
page markers taken out, is JK's text with its markers taken out (but for the one space after each
moved marker), and was cut from JK as one piece; every file reads and writes back to the same bytes;
no place is used twice; every page away from the fills counts as before. It also updates entries.csv
(new records, first and last pages, copies), pages.csv (the filled pages; which copy each page's
text comes from) and edition.json (each place: filled, the joins, the turns, the share of the block
found in Shia's). A second run does nothing: edition.json says every place is filled.

Usage (from the project root)
    python code/pipeline/d02_lisan_fill.py            write data/text/ (nothing to do once filled)
    python code/pipeline/d02_lisan_fill.py --check    everything but the writing

Writes data/text/dictionaries/lisan-al-arab/dar-sadir-1414/ (vol-NN.md, entries.csv, pages.csv,
edition.json) and output/reports/d02_lisan_fill.md, .json: counts and keys only, never text.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d01_lisan_import as d01  # noqa: E402
from common import PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402
from hc_import import read_records, write_records  # noqa: E402

VERSION = "0.1"
SCRIPT = "d02_lisan_fill.py"
FILL = "jk"
CHECK = "shia"
NORM = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
                      "\u0649": "\u064A", "\u0629": "\u0647", "\u0624": "\u0648", "\u0626": "\u064A"})
LETTER = re.compile(f"[{d01.LET}]")
MARK = re.compile(f"[{d01.MARKS}]")
W = 12              # letters per probe when aligning
MIN_RUN = 30        # an aligned run shorter than this is ignored
JUMP = 200          # letters the witness runs ahead of Shamela at the lost block, at least
SKIP = 5            # letters stepped over, at most, when a join meets a small difference
AGAIN = 8           # letters that must match after such a step
JK_HEAD = re.compile(f"(?m)^# ([{d01.LET}]+)[ \t]*\n# \\][ \t]*([{d01.LET}]+)[ \t]*:")
JK_MARK = re.compile(r"PageV(\d+)P(\d+)")
MARKUP = {"paragraphs": re.compile(r"(?m)^# "), "wrapped lines": re.compile(r"(?m)^~~"),
          "milestones": re.compile(r"\bms\d+"), "other OpenITI tags": re.compile(r"@[A-Z0-9]+@?|\]")}


# ---------------------------------------------------------------- letters and alignment (tested)

def norm_index(raw: str) -> tuple[str, array, array]:
    """The letters of raw (hamza alone left out; its seats, alif maqsura and ta marbuta set to one
    form), with each letter's offset in raw and the offset just after it and its vowel marks."""
    out, at, after = [], array("l"), array("l")
    n = len(raw)
    for i, c in enumerate(raw):
        if c == "\u0621" or not LETTER.match(c):
            continue
        out.append(c.translate(NORM))
        at.append(i)
        j = i + 1
        while j < n and MARK.match(raw[j]):
            j += 1
        after.append(j)
    return "".join(out), at, after


def runs(s: str, t: str) -> list[list[int]]:
    """Stretches of s found in t, in order: [start in s, start in t, length], each at least MIN_RUN."""
    out: list[list[int]] = []
    last = None
    i = 0
    while i + W <= len(s):
        hits = [m.start() for m in re.finditer(f"(?={re.escape(s[i:i + W])})", t)]
        h = None
        if last is not None and last[1] + (i - last[0]) in hits:
            h = last[1] + (i - last[0])
        elif len(hits) == 1:
            h = hits[0]
        if h is not None:
            if out and out[-1][1] + (i - out[-1][0]) == h:
                out[-1][2] = i + W - out[-1][0]
            else:
                out.append([i, h, W])
            last = (i, h)
        i += 1
    return [r for r in out if r[2] >= MIN_RUN]


def extend(s: str, i: int, t: str, k: int, step: int) -> tuple[int, int, int]:
    """From s[i] and t[k], match letter by letter forward (step 1) or backward (step -1; then i and k
    are just past the letters compared), stepping over up to SKIP letters on either side where AGAIN
    letters then match. Returns the new i, k and the letters stepped over."""
    def at(x: str, p: int) -> str | None:
        q = p if step == 1 else p - 1
        return x[q] if 0 <= q < len(x) else None

    def same(a: int, b: int, n: int) -> bool:
        for m in range(n):
            ca, cb = at(s, a + step * m), at(t, b + step * m)
            if ca is None or ca != cb:
                return False
        return True
    stepped = 0
    while True:
        while at(s, i) is not None and at(s, i) == at(t, k):
            i, k = i + step, k + step
        best = None
        for d1 in range(SKIP + 1):
            for d2 in range(SKIP + 1):
                if (d1 or d2) and (best is None or d1 + d2 < best[0] + best[1]) and \
                        same(i + step * d1, k + step * d2, AGAIN):
                    best = (d1, d2)
        if best is None:
            return i, k, stepped
        i, k = i + step * best[0], k + step * best[1]
        stepped += best[0] + best[1]


def find_join(s: str, la: int, t: str, first_skipped: int) -> dict:
    """Where the block lost from s (Shamela's letters of the page before, la of them, and the page
    after) lies in t (the witness's letters): s splits at 's'; the block is t[k:j]. The jump taken is
    the first where t runs ahead by JUMP letters past the start of the first skipped page."""
    rs = runs(s, t)
    jumps = [(a, b) for a, b in zip(rs, rs[1:])
             if b[1] > first_skipped and (b[1] - a[1]) - (b[0] - a[0]) > JUMP]
    if not jumps:
        raise ValueError("no lost block found")
    a, b = jumps[0]
    s1, k1, st1 = extend(s, a[0] + a[2], t, a[1] + a[2], 1)
    s2, j2, st2 = extend(s, b[0], t, b[1], -1)
    if s1 < s2:
        raise ValueError(f"{s2 - s1} letters of Shamela's text match neither side of the block")
    split = la if s2 <= la <= s1 else s1
    return {"s": split, "k": k1 - (s1 - split), "j": j2 + (split - s2), "both_sides": s1 - s2,
            "stepped": st1 + st2, "at_page_end": split == la}


def shared_ngrams(a: str, b: str, n: int = 8) -> float:
    sa = {a[i:i + n] for i in range(len(a) - n + 1)}
    sb = {b[i:i + n] for i in range(len(b) - n + 1)}
    return round(len(sa & sb) / len(sa), 3) if sa else 0.0


# ---------------------------------------------------------------- the fill

def openiti_body(path: Path) -> str:
    return path.read_text(encoding="utf-8").split(d01.OI_HEADER_END, 1)[-1]


def page_spans(body: str, vol: str, lo: int, hi: int) -> tuple[int, int]:
    """Offsets in an OpenITI body of the text of pages lo..hi of a volume (a marker closes its page)."""
    marks = {(str(int(m[1])), int(m[2])): m for m in JK_MARK.finditer(body)}
    return marks[(vol, lo - 1)].end(), marks[(vol, hi)].start()


GAP_BREAK = re.compile(r"\n|PageV\d|<page ")


def gap_head(s: str, a: int) -> int:
    """In the gap of non-letters that starts at s[a]: the end of what belongs to the word before it,
    its punctuation and note marks on the same line, without the spaces after them. A line break or
    a page marker starts what belongs to the next word."""
    e = a
    while e < len(s) and not LETTER.match(s[e]):
        e += 1
    m = GAP_BREAK.search(s, a, e)
    return len(s[:m.start() if m else e].rstrip()) if (m.start() if m else e) > a else a


def place_heads(block: str, before: str, after: str, taken: set[str]) -> list[tuple[int, str, str]]:
    """(offset in block, place, decision) of JK's root headings in the block ('# root' then '# ] root :'):
    cut when the root keeps the book's order between the entry roots before and after the block."""
    out = []
    lo = d01.order_key(before) if before else (0, 0)
    hi = d01.order_key(after) if after else (len(d01.ALPHABET) + 1, len(d01.ALPHABET) + 1)
    for m in JK_HEAD.finditer(block):
        root = m[1]
        if root != m[2] or not d01.MIN_LETTERS <= len(root) <= d01.MAX_LETTERS:
            out.append((m.start(), d01.bw(root), "not cut: heading lines differ"))
            continue
        key = d01.order_key(root)
        if not lo <= key <= hi:
            out.append((m.start(), d01.bw(root), "not cut: out of order"))
            continue
        place, n = d01.bw(root), 1
        while place in taken:
            n += 1
            place = f"{d01.bw(root)}-{n}"
        taken.add(place)
        out.append((m.start(), place, FILL))
        lo = key
    return out


STRIP = re.compile(r'<page n="[^"]*"/>|PageV\d+P\d+')


def without_markers(s: str) -> str:
    """The text with every page marker (ours or JK's) taken out."""
    return STRIP.sub("", s)


def same_but_markers(block: str, raw: str, spaces: int) -> bool:
    """The block is JK's text but for page markers and, after each JK marker taken out, one space."""
    a, b = without_markers(block), without_markers(raw)
    if len(b) - len(a) != spaces:
        return False
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            i, j = i + 1, j + 1
        elif b[j] == " ":
            j += 1
        else:
            return False
    return i == len(a) and b[j:].strip(" ") == ""


def turn_at(s: str, i: int) -> int:
    """Where a page marker goes before the letter s[i]: before the punctuation attached to it (an
    opening bracket, OpenITI's '~~'), not before the rest of a word JK runs into it."""
    while i > 0 and not s[i - 1].isspace() and not LETTER.match(s[i - 1]) and not MARK.match(s[i - 1]):
        i -= 1
    return i + 2 if s.startswith("~~", i) else i


def place_turns(vol: str, nums: list[int], raw: str, jk_raw: str, a: int, shia_raw: str,
                before: str) -> tuple[str, list[dict]]:
    """The block with our page markers, and where each skipped page's turn was put. JK's turn is used
    when Shia's lies within W letters of it; otherwise Shia's, before the letter Shia's page starts with (JK's own marker
    for that page is then taken out). A turn before the block goes at the block's start."""
    letters, at, _after = norm_index(raw)
    base = len(norm_index(jk_raw[:a])[0])
    jk_at = {int(m[2]) + 1: (m, len(norm_index(jk_raw[:m.start()])[0]) - base)
             for m in JK_MARK.finditer(jk_raw) if str(int(m[1])) == vol}
    seq = before + letters
    out, inserts, drop = [], [], []
    for p in nums:
        m, jpos = jk_at[p]
        sm = re.search(f"PageV0*{vol}P0*{p - 1}(?!\\d)", shia_raw)
        probe = norm_index(shia_raw[sm.end():])[0][:2 * W] if sm else ""
        hits = [h.start() - len(before) for h in re.finditer(re.escape(probe), seq)] if probe else []
        spos = min(hits, key=lambda h: abs(h - jpos)) if hits else None
        use_shia = spos is not None and abs(spos - jpos) > W
        pos = max(0, spos if use_shia else jpos)
        if use_shia or jpos < 0:
            if 0 <= m.start() - a < len(raw):
                drop.append(m.start() - a)
            off = 0 if pos == 0 else turn_at(raw, at[pos])
            inserts.append((off, f'<page n="{vol}:{p}"/>'))
        out.append({"page": p, "from": "shia" if use_shia else "jk", "letters_before_in_block": pos,
                    "jk_marker_taken_out": bool(use_shia or jpos < 0) and 0 <= m.start() - a < len(raw),
                    "jk": jpos, "shia": spos, "space_taken_out": False})
    # JK's markers: ours where JK's turn is used, out (with one space after) where Shia's is
    edits = []
    for m in JK_MARK.finditer(raw):
        page = int(m[2]) + 1
        if str(int(m[1])) != vol or page not in nums:
            raise ValueError(f"{vol}:{nums}: a page marker inside the block is not a skipped page's")
        if m.start() in drop:
            end = m.end() + (1 if raw[m.end():m.end() + 1] == " " else 0)
            edits.append((m.start(), end, ""))
            next(x for x in out if x["page"] == page)["space_taken_out"] = end > m.end()
        else:
            edits.append((m.start(), m.end(), f'<page n="{vol}:{page}"/>'))
    edits += [(off, off, mk) for off, mk in inserts]
    edits.sort(key=lambda e: (e[0], e[1]))
    block, pos = "", 0
    for x, y, s in edits:
        block += raw[pos:x] + s
        pos = y
    block += raw[pos:]
    if [int(n) for n in re.findall(f'<page n="{vol}:(\\d+)"/>', block)] != nums:
        raise ValueError(f"{vol}:{nums}: the block's page markers are not the skipped pages in order")
    return block, out


def fill(vol: str, nums: list[int], recs: list[tuple[str, str]], jk_body: str, shia_body: str,
         taken: set[str], root_of: dict[str, str]) -> tuple[list[tuple[str, str]], dict]:
    """One place: the volume's records with JK's block inserted (and new entries cut), and what was done."""
    full = "".join(t for _, t in recs)
    starts, o = [], 0
    for _, t in recs:
        starts.append(o)
        o += len(t)
    a_pg, b_pg = nums[0] - 1, nums[-1] + 1
    mark_a, mark_b = f'<page n="{vol}:{a_pg}"/>', f'<page n="{vol}:{b_pg}"/>'
    ma = full.index(mark_a) + len(mark_a)
    mb = full.index(mark_b)
    nxt = d01.PAGE_MARK.search(full, mb + 1)
    region = full[ma:nxt.start() if nxt else len(full)]
    s, _s_at, s_after = norm_index(region)
    la = len(norm_index(full[ma:mb])[0])

    lo, hi = page_spans(jk_body, vol, a_pg - 1, b_pg + 1)
    jk_raw = jk_body[lo:hi]
    t, t_at, t_after = norm_index(jk_raw)
    first = len(norm_index(jk_raw[:page_spans(jk_body, vol, nums[0], nums[0])[0] - lo])[0])
    jn = find_join(s, la, t, first)
    # cut in the gaps between letters: Shamela's text gets the block after its last letter before the
    # loss and what belongs to that word (punctuation, note mark); the block is JK's from after the
    # same word and what belongs to it to the end of its last lost word and what belongs to that. So
    # each gap keeps its punctuation once, and line breaks and page markers go with the next word.
    ins = ma + gap_head(region, s_after[jn["s"] - 1])
    a = gap_head(jk_raw, t_after[jn["k"] - 1])
    b = gap_head(jk_raw, t_after[jn["j"] - 1])
    raw_block = jk_raw[a:b]
    shia_raw = shia_body[slice(*page_spans(shia_body, vol, a_pg - 1, b_pg + 1))]
    block, turns = place_turns(vol, nums, raw_block, jk_raw, a, shia_raw, norm_index(full[:ins])[0][-400:])
    bl = norm_index(block)[0]

    # each join read across: Shamela's last W letters before the block and its first W, and its last W
    # and Shamela's first W after it, found as one run in JK's and in Shia's text
    pre, post = norm_index(full[:ins])[0][-W:], norm_index(full[ins:])[0][:W]
    joins = {}
    for nm, raw in (("jk", jk_raw), ("shia", shia_raw)):
        whole = norm_index(raw)[0]
        joins[nm] = [pre + bl[:W] in whole, bl[-W:] + post in whole]
    early = [x["page"] for x in turns if x["letters_before_in_block"] == 0]

    k = max(n for n, st in enumerate(starts) if st <= ins)
    before = root_of.get(recs[k][0], "")
    after = next((root_of[pl] for pl, _ in recs[k + 1:] if root_of.get(pl)), "")
    heads = place_heads(block, before, after, taken)
    new_full = full[:ins] + block + full[ins:]
    cuts = [(st if st <= ins else st + len(block), pl) for st, (pl, _) in zip(starts, recs)]
    cuts += [(ins + off, pl) for off, pl, dec in heads if dec == FILL]
    cuts.sort()
    new_recs = [(pl, new_full[st:(cuts[n + 1][0] if n + 1 < len(cuts) else len(new_full))])
                for n, (st, pl) in enumerate(cuts)]
    after_join = region[ins - ma:mb - ma]
    info = {"vol": vol, "pages": nums,
            "join_at_page_end": jn["at_page_end"],
            "shamela_letters_before_join": jn["s"], "shamela_letters_page_before": la,
            "letters_matching_both_sides": jn["both_sides"], "letters_stepped_over": jn["stepped"],
            "letters_inserted": len(norm_index(raw_block)[0]), "characters_inserted": len(raw_block),
            "joins_read_on": joins, "page_markers_before_block": early, "page_turns": turns,
            "shia_shared": shared_ngrams(norm_index(raw_block)[0], norm_index(shia_raw)[0]),
            "markup_kept": {n: len(r.findall(raw_block)) for n, r in MARKUP.items()},
            "shamela_lines_moved_letters": len(norm_index(after_join)[0]),
            "editor_note_marks_moved": len(re.findall("\u00AB[^\u00BB]{1,4}\u00BB", after_join)),
            "entries": [(pl, dec) for _off, pl, dec in heads],
            "_block": block, "_raw": raw_block, "_ins": ins}
    return new_recs, info


# ---------------------------------------------------------------- the files

def csv_rows(b: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(b.decode("utf-8"))))


def copies_of(text: str, a: int, b: int, blocks: list[tuple[int, int]]) -> set[str]:
    """The copies whose letters text[a:b] holds: JK inside the blocks, Shamela outside."""
    got, pos = set(), a
    for x, y in sorted(blocks):
        if y <= a or x >= b:
            continue
        if LETTER.search(text, pos, max(pos, x)):
            got.add(d01.BASE)
        if LETTER.search(text[max(x, a):min(y, b)]):
            got.add(FILL)
        pos = max(pos, y)
    if pos < b and LETTER.search(text[pos:b]):
        got.add(d01.BASE)
    return got


def page_bodies(text: str) -> list[tuple[str, int, int]]:
    """(label, start, end) of each page's text after its marker."""
    marks = list(d01.PAGE_MARK.finditer(text))
    return [(m[0][9:-3], m.end(), marks[n + 1].start() if n + 1 < len(marks) else len(text))
            for n, m in enumerate(marks)]


def rebuild_entries(rows: list[dict], files: dict[str, list[tuple[str, str]]], new: set[str],
                    spans: dict[str, list[tuple[int, int]]]) -> tuple[list[dict], list[str]]:
    """entries.csv in the same order, each new record after the record before it; first and last page
    and copies worked out again for every record of the filled volumes; seq renumbered. Also the
    places (not new) whose row changed."""
    rebuilt: dict[str, dict] = {}
    follow: dict[str, list[str]] = {}
    old = {r["place"]: r for r in rows if not r["merged_into"]}
    for name, recs in files.items():
        page, prev, pos = None, None, 0
        text = "".join(tx for _, tx in recs)
        for pl, tx in recs:
            labels = [m[9:-3] for m in d01.PAGE_MARK.findall(tx)]
            first = labels[0] if labels and tx.startswith('<page n="') else page
            last = labels[-1] if labels else first
            row = dict(old[pl]) if pl in old else {
                **{f: "" for f in d01.FIELDS}, "key": f"{d01.EDITION['key']}:{pl}", "place": pl, "kind": "entry",
                "root_bw": pl.split("-")[0], "vowelled": 0, "found_by": FILL, "file": name}
            row["vol"], row["page"] = first.split(":")
            row["last_vol"], row["last_page"] = last.split(":")
            row["copies"] = ";".join(sorted(copies_of(text, pos, pos + len(tx), spans[name])))
            rebuilt[pl] = row
            if pl in new:
                follow.setdefault(prev, []).append(pl)
            else:
                prev = pl
            page, pos = last, pos + len(tx)
    out, changed = [], []
    for r in rows:
        if r["merged_into"] or r["place"] not in rebuilt:
            out.append(r)
            continue
        nr = rebuilt[r["place"]]
        if any(str(nr[f]) != str(r[f]) for f in d01.FIELDS if f != "seq"):
            changed.append(r["place"])
        out.append(nr)
        out += [rebuilt[pl] for pl in follow.get(r["place"], [])]
    n = 0
    for r in out:
        if not r["merged_into"]:
            n += 1
            r["seq"] = n
    return out, changed


def rebuild_pages(rows: list[dict], texts: dict[str, str], spans: dict[str, list[tuple[int, int]]],
                  errors: list[str]) -> list[dict]:
    """pages.csv with the filled pages after the page before them; letters, vowel marks and copy
    counted again on the filled volumes (an error if a page away from the fills counts otherwise)."""
    counts = {}
    for name, text in texts.items():
        for lab, a, b in page_bodies(text):
            if lab.split(":")[1]:
                body = text[a:b]
                k = len(d01.letters(body))
                counts[lab] = (k, round(100 * len(d01.VOWEL.findall(body)) / k, 1) if k else 0,
                               ";".join(sorted(copies_of(text, a, b, spans[name]))))
    after = {f"{v}:{nums[0] - 1}": (v, nums) for v, nums in d01.MISSING}
    touched = {f"{v}:{p}" for v, nums in d01.MISSING for p in [nums[0] - 1] + nums}
    out = []
    for r in rows:
        r = dict(r)
        lab = f"{r['vol']}:{r['page']}"
        if lab in counts:
            k, vm, cp = counts[lab]
            if lab not in touched and (str(k), str(vm), cp) != (r["letters"], r["vowel_marks"], r["copy"]):
                errors.append(f"pages.csv {lab}: counts differ away from the fills")
            r["letters"], r["vowel_marks"], r["copy"] = k, vm, cp
            if cp != d01.BASE and not r["note"]:
                r["note"] = "part of its text is from JK's typing, where Shamela's copy lacks it"
        out.append(r)
        if lab in after:
            v, nums = after[lab]
            for p in nums:
                k, vm, cp = counts[f"{v}:{p}"]
                out.append({"vol": v, "page": p, "copy": cp, "letters": k, "vowel_marks": vm, "footnotes": 0,
                            "note": "Shamela's copy lacks this page's text: from JK's typing"})
    for n, r in enumerate(out, 1):
        r["seq"] = n
    return out


def run(check_only: bool, folder: Path = d01.TEXT_DIR) -> dict:
    edition = json.loads((folder / "edition.json").read_text(encoding="utf-8"))
    done = [m.get("filled") for m in edition["missing_text"]]
    base = {"script": SCRIPT, "version": VERSION, "places": [], "errors": []}
    if all(done):
        return base | {"written": "unchanged: every place is filled"}
    if any(done) or [(m["vol"], m["pages_skipped"]) for m in edition["missing_text"]] != d01.MISSING:
        raise SystemExit("edition.json: the places to fill are not the ones this script fills: nothing done")
    errors: list[str] = []
    jk_body, shia_body = openiti_body(d01.JK), openiti_body(d01.SHIA)
    old_entries = (folder / "entries.csv").read_bytes()
    old_pages = (folder / "pages.csv").read_bytes()
    entries = csv_rows(old_entries)
    from_bw = {a: c for c, a in d01.TO_BW.items()}
    root_of = {r["place"]: "".join(from_bw[x] for x in r["root_bw"]) for r in entries if r["kind"] == "entry"}
    taken = {r["place"] for r in entries}
    places, files, old_files = [], {}, {}
    for v, nums in d01.MISSING:
        name = f"vol-{int(v):02d}.md"
        if name not in files:
            old_files[name] = (folder / name).read_text(encoding="utf-8")
            files[name] = read_records(old_files[name])
        recs, info = fill(v, nums, files[name], jk_body, shia_body, taken, root_of)
        for p in places:   # a place filled earlier in this volume moves if this block lies before it
            if p["vol"] == v and p["_ins"] >= info["_ins"]:
                p["_ins"] += len(info["_block"])
        files[name] = recs
        info["_file"] = name
        places.append(info)

    # the proof
    spans: dict[str, list[tuple[int, int]]] = {}
    texts = {}
    for name, recs in files.items():
        content = write_records(recs)
        back = read_records(content)
        if write_records(back) != content or back != recs:
            errors.append(f"{name}: reading and writing again does not give the same text")
        text = "".join(tx for _, tx in back)
        texts[name] = text
        mine = sorted((p for p in places if p["_file"] == name), key=lambda p: p["_ins"])
        spans[name] = [(p["_ins"], p["_ins"] + len(p["_block"])) for p in mine]
        rest = text
        for a, b in reversed(spans[name]):
            rest = rest[:a] + rest[b:]
        if rest != "".join(tx for _, tx in read_records(old_files[name])):
            errors.append(f"{name}: with the blocks taken out, the text is not the text read")
        for (a, b), p in zip(spans[name], mine):
            if text[a:b] != p["_block"]:
                errors.append(f"{name}: a block is not where it was put")
    for p in places:
        spaces = sum(1 for x in p["page_turns"] if x["jk_marker_taken_out"] and x["space_taken_out"])
        if not same_but_markers(p["_block"], p["_raw"], spaces) or p["_raw"] not in jk_body:
            errors.append(f"{p['vol']}:{p['pages']}: the block is not JK's text")
    for name, recs in files.items():
        pls = [pl for pl, _ in recs]
        if len(pls) != len(set(pls)):
            errors.append(f"{name}: a place is used twice")
    new = {pl for p in places for pl, dec in p["entries"] if dec == FILL}
    if new & {r["place"] for r in entries}:
        errors.append("a new place is already a place of the book")

    new_entries, changed = rebuild_entries(entries, files, new, spans)
    new_pages = rebuild_pages(csv_rows(old_pages), texts, spans, errors)
    for m, p in zip(edition["missing_text"], places):
        m["filled"] = True
        m["filled_from"] = FILL
        m.update({k: v for k, v in p.items() if not k.startswith("_") and k not in ("vol", "pages")})
    jk_pages = sum(1 for r in new_pages if FILL in str(r["copy"]).split(";"))
    edition["copies"][FILL]["use"] = "the text Shamela's copy lacks, in 10 places (d02_lisan_fill.py)"
    edition["copies"][FILL]["pages_used"] = jk_pages
    edition["copies"][CHECK]["use"] = "a check on the text taken from JK: its page turns and its letters"
    edition["text"] = ("Each page as its copy has it, character for character; Shamela's line break (CR) as LF. "
                       "Added: page markers and record headings. Where Shamela's copy lacks text, JK's text is "
                       "inserted between two words as JK has it, OpenITI's markup included, its page markers "
                       "written as ours (missing_text). Which copy each page comes from: pages.csv; each entry: "
                       "entries.csv.")
    contents = {name: write_records(recs).encode("utf-8") for name, recs in files.items()}
    contents["entries.csv"] = d01.csv_bytes(d01.FIELDS, new_entries)
    contents["pages.csv"] = d01.csv_bytes(d01.PAGE_FIELDS, new_pages)
    contents["edition.json"] = (json.dumps(edition, indent=1, ensure_ascii=True) + "\n").encode("utf-8")
    written = "not written: errors" if errors else "checked, not written" if check_only else "written"
    if not errors and not check_only:
        for name, b in contents.items():
            (folder / name).write_bytes(b)
    return base | {"written": written, "errors": errors,
                   "places": [{k: v for k, v in p.items() if not k.startswith("_")} for p in places],
                   "entries_added": len(new), "entry_rows_changed": changed,
                   "pages_added": len(new_pages) - len(csv_rows(old_pages)), "jk_pages": jk_pages}


def write_report(r: dict, path: Path) -> None:
    L = ["# Lisan al-'Arab: the places Shamela's copy lacks text, filled from JK", "",
         f"Script `{r['script']}` v{r['version']}. Counts and keys (Buckwalter) only, never text. "
         f"data/text: {r['written']}.", ""]
    if not r["places"]:
        path.write_text("\n".join(L) + "\n", encoding="utf-8")
        return
    L += ["**Proof:** " + ("passed. With the inserted blocks taken out, every volume is the text read, character "
                          "for character; each block, page markers taken out, is JK's text with its page markers "
                          "taken out, and the block is cut from JK's text as one piece; every "
                          "file reads and writes back to the same bytes; no place is used twice; every page away "
                          "from the fills counts as before." if not r["errors"] else "FAILED: " + "; ".join(r["errors"])),
          "", f"Places: {len(r['places'])}. Letters inserted: {sum(p['letters_inserted'] for p in r['places']):,}. "
          f"Pages added to pages.csv: {r['pages_added']}; pages with text from JK: {r['jk_pages']}. "
          f"Entries added: {r['entries_added']}. Entry rows changed otherwise (pages or copies): "
          f"{len(r['entry_rows_changed'])}" + (f" ({', '.join(r['entry_rows_changed'])})" if r["entry_rows_changed"] else "")
          + ".", "",
          "- **Join:** the letters of Shamela's page before kept before the block (of all its letters), or 'page "
          "end'. **Both:** letters at the join that match both Shamela's text and the block's (Shamela's are "
          "kept). **Stepped:** letters stepped over where the two typings differ near a join.",
          "- **Reads on:** whether Shamela's last 12 letters before the block and the block's first 12, then the "
          "block's last 12 and Shamela's first 12 after it, are one run in JK's text, then in Shia's (start/end). "
          "Shia has the editors' notes inside the text, and a note at a join breaks the run.",
          "- **Turns:** for each skipped page, the block's letters before its page marker and the copy whose turn "
          "is used; in brackets where JK and Shia turn the page (letters into the block; below 0: before it; ?: "
          "not found). JK's is used where Shia's lies within 12 letters of it, Shia's otherwise. **Early:** pages "
          "whose marker is at the block's start.",
          "- **Shia:** the share of the block's 8-letter runs found in Shia's pages. **Markup:** OpenITI's, kept: "
          "paragraphs, wrapped lines, milestones, other tags.",
          "- **Moved:** the letters of Shamela's page before that now follow the block, so count on the last "
          "skipped page (option 1), and the editors' note marks among them; the notes stay in the editor "
          "records under the page Shamela gives.", "",
          "| Pages | Join | Both | Stepped | Reads on: JK, Shia | Letters | Turns | Early | Shia | Markup | Moved (marks) | Entries |",
          "|---|---|---:|---:|---|---:|---|---|---:|---|---|---|"]
    def reads(j: dict) -> str:
        return ", ".join("/".join("yes" if x else "no" for x in j[c]) for c in ("jk", "shia"))
    for p in r["places"]:
        join = "page end" if p["join_at_page_end"] else \
            f"{p['shamela_letters_before_join']:,} of {p['shamela_letters_page_before']:,}"
        turns = ", ".join(f"{x['page']}: {x['letters_before_in_block']:,} {x['from']} (JK {x['jk']:,}, Shia "
                          + ("?" if x["shia"] is None else f"{x['shia']:,}") + ")" for x in p["page_turns"])
        L.append(f"| {p['vol']}:{', '.join(map(str, p['pages']))} | {join} | {p['letters_matching_both_sides']} | "
                 f"{p['letters_stepped_over']} | {reads(p['joins_read_on'])} | {p['letters_inserted']:,} | {turns} | "
                 f"{', '.join(map(str, p['page_markers_before_block'])) or '-'} | {p['shia_shared']} | "
                 f"{', '.join(str(x) for x in p['markup_kept'].values())} | "
                 f"{p['shamela_lines_moved_letters']:,} ({p['editor_note_marks_moved']}) | "
                 + (", ".join(f"`{pl}` {dec}" for pl, dec in p["entries"]) or "none") + " |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="everything but the writing")
    r = run(ap.parse_args().check)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "d02_lisan_fill.md"
    if r["places"]:      # once every place is filled the report of the run that filled them stays
        write_report(r, path)
        (REPORTS_DIR / "d02_lisan_fill.json").write_text(json.dumps(r, indent=1, ensure_ascii=True),
                                                         encoding="utf-8")
    print(f"lisan fill: {len(r['places'])} places, {r.get('entries_added', 0)} entries added, errors {len(r['errors'])}; "
          f"data/text {r['written']}; wrote {path.relative_to(PROJECT_ROOT).as_posix()}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
