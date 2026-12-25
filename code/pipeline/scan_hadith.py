"""scan_hadith - The page each hadith starts on, read off the scan of its print (print scans, step 2 for
the hadith prints).

Why: our hadith page data is where the digital copy's page markers put each hadith, and the copies
mark only some pages (Muslim lacks about 1,000 of its 2,300 page markers, Malik 321 of 986). Where a
marker is missing, a hadith takes the page of the nearest marker: the page before it (a copy whose
marker starts a page, "start") or the page after (a marker that ends a page, "end"). So our page is
only a bound: the hadith starts between its own page and its neighbours'. That is why step 2 could not
read page-exact stretches for these prints, and why a link from our page alone may open a page or two
away. This script reads each hadith's page off the scan instead. The hadith text and its page data
are not touched.

How (counts only; nothing of the text is printed):
1. The item and each volume's PDF and rough gap (scan page - printed page): scan_align's page test,
   as in scan_map.py.
2. Each hadith's window: the pages its own page and its neighbours' allow (above), one page wider
   on each side (SLACK). Pages out of the book's order (a longest non-decreasing run of pages is kept
   per volume) take their window from their neighbours. A word of a hadith lies between its hadith's
   window and the next one's.
3. The volume's words, in the book's order, are cut into one stretch per printed page (an alignment):
   each word counts for the scan page it is put on if that page's OCR has it, weighted 1 / the number
   of scan pages that have it (a word on more than COMMON of them counts nothing). The cut with the
   best total, within the windows widened by REACH, gives each hadith its scan page. That page does
   not depend on the gap; only its printed number does. The volume's gap is the one (within REACH of
   the rough one) that puts the most hadith exactly on our page (our page is right for most); printed
   page = scan page - gap.
4. A hadith takes the page its first word is put on only where the scan pins it ('ocr'): its first
   OPENING_RARE rare words are on that page and clearly fewer on the pages either side (PIN). Else
   ('order') it keeps our own page. Checked by eye: pinned hadith were right where our page was
   wrong (Abu Dawud, Muslim); unpinned ones (a hadith starting at the foot of a page and running on,
   or with common opening words) were sometimes put a page off by the cut alone, so our page, right
   for most hadith, is kept for them; where our page is out of the book's order, the hadith gets
   no page (no link) and is counted in the report.

Writes (once: a different file needs --replace and the user's yes, as scan_map.py)
    data/text/scans/hadith/<collection>/pages.csv   key, vol, page, how: each hadith's printed page as
        the scan shows it. how: 'ocr' (the scan pins it) or 'order' (our page data kept: step 4)
    data/text/scans/hadith/<collection>/scans.csv   for a print that has none yet: scan_map.py's
        columns, one row per volume; pages_tested: the pages the cut puts a hadith on, pages_agreeing:
        those where a hadith's opening words are on the scan. One written before is kept; where its
        gaps differ from the ones found, no pages.csv is written, unless --replace (the user's yes)
        rewrites both (0.3: our pages from Shamela's copies moved Muslim's and Ibn Majah's gaps by one)
    output/reports/scan-hadith.md, .json (counts and keys only)

Usage (from the project root)
    python code/pipeline/scan_hadith.py [--only muslim,bukhari] [--dry] [--replace]
"""

from __future__ import annotations

import argparse
import bisect
import csv
import io
import json
import sqlite3
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scan_align as sa  # noqa: E402
import scan_find as sf  # noqa: E402
import scan_map as sm  # noqa: E402
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402

VERSION = "0.3"
# The item of each print (step 1's OCR test: our printing).
CHOICES = {"malik": "16241406", "abudawud": "04-8461-2", "bukhari": "20201128_20201128_1851",
           "muslim": "20210123_202101", "tirmidhi": "SunanTirmithiHalabi", "ibnmajah": "SunanIbnMajaHalabi",
           "nasai": "IslamSpirit-Mawsoaat-Hadith-PDF-01"}
# How h01 reads the copy's page markers: "start" (sunan format, pages "heading": a marker gives the
# page from where it stands on) or "end" (OpenITI's marker at the end of each page).
STYLE = {"abudawud": "start", "nasai": "start", "ibnmajah": "start", "malik": "start",
         "bukhari": "end", "muslim": "end", "tirmidhi": "end"}
PAGE_FIELDS = ["key", "vol", "page", "how"]
REACH = 2      # gaps tried on either side of the volume's rough gap
EDGE = 3       # pages allowed past the first or last page we know in a volume
SLACK = 1      # pages added on each side of a hadith's window
JUMP = 40      # more pages than this between neighbouring hadith: out of order
OPENING = 15   # a hadith's first words looked for on its page
OPENING_RARE = 8   # its first words that count (weight > 0)
PIN = 2.0      # the opening words' score on its page against the pages either side, to pin a hadith
SEEN = 1.0     # opening words a page needs to count as seen: the rarest one's worth (each word counts its weight / the rarest's)


# ---------------------------------------------------------------- windows (tested)

def in_order(pages: list[int]) -> list[bool]:
    """Which pages are in the book's order: in the longest non-decreasing run, and no more than JUMP
    pages after the one before (Bukhari's copy gives a few hadith a page far past their volume)."""
    n = len(pages)
    if not n:
        return []
    tails: list[int] = []      # index of the smallest tail of each run length
    prev = [-1] * n
    for i, p in enumerate(pages):
        j = bisect.bisect_right([pages[t] for t in tails], p)
        if j:
            prev[i] = tails[j - 1]
        if j == len(tails):
            tails.append(i)
        else:
            tails[j] = i
    keep = [False] * n
    i = tails[-1]
    while i >= 0:
        keep[i] = True
        i = prev[i]
    last = None                # a jump of more than JUMP pages between neighbours is out of order too
    for i in range(n):
        if keep[i]:
            if last is not None and pages[i] - last > JUMP:
                keep[i] = False
            else:
                last = pages[i]
    return keep


def windows(pages: list[int], style: str, slack: int = SLACK) -> list[tuple[int, int]]:
    """(lo, hi): the printed pages each hadith of one volume may start on (see the module's
    docstring). [pages] in the book's order."""
    keep = in_order(pages)
    good = sorted({p for p, k in zip(pages, keep) if k})
    nxt = {a: b for a, b in zip(good, good[1:])}
    prv = {b: a for a, b in zip(good, good[1:])}
    own = []
    for p, k in zip(pages, keep):
        if not k:
            own.append(None)
        elif style == "start":
            own.append((p, nxt.get(p, p + EDGE)))
        else:
            own.append((prv[p] + 1 if p in prv else max(1, p - EDGE), p))
    out = []
    for i, w in enumerate(own):
        if w is None:      # out of order: between the hadith in order around it
            lo = next((own[j][0] for j in range(i - 1, -1, -1) if own[j]), max(1, min(good) - EDGE))
            hi = next((own[j][1] for j in range(i + 1, len(own)) if own[j]), max(good) + EDGE)
            w = (lo, max(lo, hi))
        out.append((max(1, w[0] - slack), w[1] + slack))
    return out


def tokens(text: str) -> list[str]:
    """The words of a text as scan_align counts them, in order."""
    return [w for w in sf.fold(text or "").split() if len(w) > 2 and not w.isdigit()]


def word_bounds(first: list[int], n: int, wins: list[tuple[int, int]]) -> tuple[list[int], list[int]]:
    """(lo, hi) of every word: a hadith's first word in its window, its other words between its window
    and the next hadith's; made non-decreasing along the text."""
    lo, hi = [0] * n, [0] * n
    for h, (a, b) in enumerate(wins):
        end = first[h + 1] if h + 1 < len(first) else n
        nxt = wins[h + 1][1] if h + 1 < len(wins) else b + EDGE
        for i in range(first[h], end):
            lo[i], hi[i] = a, (b if i == first[h] else max(b, nxt))
    for i in range(1, n):
        lo[i] = max(lo[i], lo[i - 1])
    for i in range(n - 2, -1, -1):
        hi[i] = min(hi[i], hi[i + 1])
    return lo, hi


def align(words: list[str], first: list[int], wins: list[tuple[int, int]],
          on_page: Callable[[int], set[str]], weight: Callable[[str], float]) -> tuple[float, list[int], list[bool]]:
    """Cut the words into one stretch per printed page (see the module's docstring): (the best total,
    each hadith's page, whether its opening words are on that page's scan). [first]: each hadith's
    first word (the next hadith's when it has none); [on_page](P): the words of page P's scan."""
    n = len(words)
    if not wins:
        return 0.0, [], []
    if not n:
        return 0.0, [w[0] for w in wins], [False] * len(wins)
    lo, hi = word_bounds(first, n, wins)
    p0, p1 = lo[0], max(hi)
    # allowed first word of page P: after every word that must be on an earlier page, at or before
    # the first word that must be on P or later
    start = {p0: (0, 0)}
    for p in range(p0 + 1, p1 + 1):
        a = bisect.bisect_left(hi, p)          # words with hi < p come before
        b = bisect.bisect_left(lo, p)          # words with lo >= p come after
        start[p] = (min(a, b), b)
    start[p1 + 1] = (n, n)

    def m(p: int, a: int, b: int) -> list[float]:
        ws = on_page(p)
        return [weight(words[i]) if words[i] in ws else 0.0 for i in range(a, b)]

    best = {0: 0.0}
    ptr: dict[int, dict[int, int]] = {}
    for p in range(p0 + 1, p1 + 2):
        qa, qb = start[p - 1]
        a_, b_ = start[p]
        gains = m(p - 1, qa, b_)               # words qa .. b_-1 on page p-1
        cum = [0.0]
        for g in gains:
            cum.append(cum[-1] + g)
        here, back = {}, {}
        run, run_at, k = float("-inf"), None, qa
        for b in range(a_, b_ + 1):
            while k <= min(b, qb):
                if k in best and best[k] - cum[k - qa] > run:
                    run, run_at = best[k] - cum[k - qa], k
                k += 1
            if run_at is not None:
                here[b], back[b] = cum[b - qa] + run, run_at
        if not here:                           # windows that cannot meet: take the earliest cut
            here, back = {a_: max(best.values())}, {a_: max(best, key=best.get)}
        best, ptr[p] = here, back
    total = max(best.values())
    cut = {p1 + 1: max(best, key=best.get)}
    for p in range(p1 + 1, p0, -1):
        cut[p - 1] = ptr[p][cut[p]] if cut[p] in ptr[p] else min(ptr[p].values())
    cut[p0] = 0
    pages, seen = [], []
    order = sorted(cut.items())
    for h, s in enumerate(first):
        p = max(q for q, b in order if b <= s and q <= p1)
        end = min(n, s + OPENING, cut.get(p + 1, n))
        ws = on_page(p)
        pages.append(p)
        seen.append(any(words[i] in ws and weight(words[i]) > 0 for i in range(s, end)))
    return total, pages, seen


def pinned(leaves: list[int], opening: list[list[str]], words_on: Callable[[int], set[str]],
           weight: Callable[[str], float]) -> list[bool]:
    """Whether the scan pins each hadith to the page the cut gave it: its opening words (scored by
    rarity, the rarest counting 1) are on that page at least SEEN and at least PIN times as much as on
    the page before and the page after. A hadith that starts at the foot of a page and runs on, or
    whose opening words are common, is not pinned (checked by eye: the cut alone can be a page off)."""
    out = []
    for leaf, ws in zip(leaves, opening):
        top = max((weight(w) for w in ws), default=0.0)

        def score(q: int) -> float:
            on = words_on(q)
            return sum(weight(w) / top for w in ws if w in on) if top else 0.0
        here = score(leaf)
        out.append(here >= SEEN and here >= PIN * max(score(leaf - 1), score(leaf + 1)))
    return out


def settle_pages(scan: list[int], pin: list[bool], ours: list[int]) -> list[int | None]:
    """The printed page of each hadith: the scan's where it pins the hadith, else our own page. A hadith
    whose page is out of the book's order and not pinned gets none (no link: Bukhari's copy gives a few
    hadith a page far past their volume, and the cut alone is not trusted)."""
    keep = in_order(ours)
    return [s if p else o if k else None for s, p, o, k in zip(scan, pin, ours, keep)]


def volume_gap(leaves: list[int], ours: list[int], wins: list[tuple[int, int]], rough: int) -> tuple[int, dict]:
    """(gap, its counts): the scan page a hadith is put on does not depend on the gap, only its
    printed page does. Our page data is right for most hadith (a missing marker moves only some), so
    the gap is the one within REACH of [rough] that puts the most hadith exactly on our page; a tie
    goes to the one putting most inside their windows, then to the one nearer [rough]."""
    fit = {}
    for g in range(rough - REACH, rough + REACH + 1):
        fit[g] = (sum(1 for leaf, o in zip(leaves, ours) if leaf - g == o),
                  sum(1 for leaf, (lo, hi) in zip(leaves, wins) if lo <= leaf - g <= hi))
    g = max(fit, key=lambda x: (fit[x], -abs(x - rough)))
    return g, {x: list(v) for x, v in sorted(fit.items())}


# ---------------------------------------------------------------- run

def hadith_of(coll: str) -> list[tuple[str, int, int, str]]:
    con = sqlite3.connect(CONTENT_DB)
    try:
        return con.execute("SELECT key, vol, page, text_print FROM hadith WHERE collection = ? AND vol IS NOT NULL "
                           "AND page IS NOT NULL ORDER BY seq", (coll,)).fetchall()
    finally:
        con.close()


def decide(coll: str, ident: str) -> dict:
    meta = sm.item_meta(ident)
    pages = sa.samples("hadith", coll, 10 ** 9)
    test = sa.test_item(ident, meta, {"ours": pages})["sources"]["ours"]
    leaves = sa.item_leaves(ident, sa.ocr_files(meta))
    index = sa.Index(leaves)
    on_leaf = {(f, n): sa.words(t) for f, n, t in leaves}

    def weight(w: str) -> float:
        p = index.post.get(w)
        return 1.0 / len(p) if p and len(p) <= index.limit else 0.0

    found = {v["vol"]: v for v in test["volumes"]}
    rows = hadith_of(coll)
    out = {"coll": coll, "item": ident, "volumes": [], "pages": [], "scans": [], "left": []}
    for vol in sorted({r[1] for r in rows}):
        hs = [r for r in rows if r[1] == vol]
        v = found.get(vol)
        if not v:
            out["left"].append((vol, "no clear match"))
            continue
        f = v["file"]
        rough = max(v["stretches"], key=lambda s: s["points"])["gap"]
        ours = [h[2] for h in hs]
        wins = windows(ours, STYLE[coll], SLACK + REACH)
        words, first = [], []
        for h in hs:
            first.append(len(words))
            words += tokens(h[3])
        total, at, seen = align(words, first, wins, lambda p: on_leaf.get((f, p + rough), set()), weight)
        opening = [[w for w in tokens(h[3]) if weight(w) > 0][:OPENING_RARE] for h in hs]
        leaves = [p + rough for p in at]
        seen = pinned(leaves, opening, lambda leaf: on_leaf.get((f, leaf), set()), weight)
        strict = windows(ours, STYLE[coll], 0)
        gap, fits = volume_gap(leaves, ours, strict, rough)
        printed = settle_pages([leaf - gap for leaf in leaves], seen, ours)
        hows = ["ocr" if s else "order" for s in seen]
        placed = [p for p in printed if p is not None]
        inside = sum(1 for p, (lo, hi) in zip(printed, strict) if p is not None and lo <= p <= hi)
        stat = {"vol": vol, "file": f, "rough": rough, "gap": gap, "fits": fits, "hadith": len(hs), "inside": inside,
                "ocr": hows.count("ocr"), "order": hows.count("order"),
                "moved": sum(1 for p, o in zip(printed, ours) if p is not None and p != o),
                "no_page": len(hs) - len(placed), "no_page_keys": [h[0] for h, p in zip(hs, printed) if p is None],
                "outside_our_bounds": len(placed) - inside, "first": min(placed), "last": max(placed)}
        out["volumes"].append(stat)
        out["pages"] += [{"key": h[0], "vol": vol, "page": p, "how": w} for h, p, w in zip(hs, printed, hows)
                         if p is not None]
        agree = sorted({p for p, w in zip(printed, hows) if p is not None and w == "ocr"})
        out["scans"].append({"vol": vol, "first_page": min(placed), "last_page": max(placed), "item": ident,
                             "file": sm.pdf_name(meta, f) if sm.pdfs(meta) > 1 else "", "gap": gap,
                             "evidence_first": agree[0] if agree else min(placed),
                             "evidence_last": agree[-1] if agree else max(placed),
                             "pages_tested": len(set(placed)), "pages_agreeing": len(agree), "how": "ocr",
                             **sm.chosen(ident)})
    return out


def pages_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=PAGE_FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def existing_gaps(path: Path) -> dict[int, set[int]]:
    with open(path, encoding="utf-8", newline="") as f:
        out: dict[int, set[int]] = {}
        for r in csv.DictReader(f):
            out.setdefault(int(r["vol"]), set()).add(int(r["gap"]))
        return out


def scans_file(path: Path, rows: list[dict], dry: bool, replace: bool) -> tuple[str, bool]:
    """(what became of scans.csv, whether pages.csv may follow it). A file written before is kept
    when its gaps are the ones found; when they differ, pages.csv would not fit it, so neither is
    written unless [replace] (the user's yes) rewrites it."""
    if path.exists():
        have = existing_gaps(path)
        clash = [(s["vol"], s["gap"], sorted(have.get(s["vol"], set()))) for s in rows
                 if s["gap"] not in have.get(s["vol"], set())]
        if not clash:
            return "kept (written before)", True
        if not replace:
            return f"kept; gaps differ, pages not written: {clash}", False
        if dry:
            return f"gaps differ, rewritten with --replace (not written: --dry): {clash}", True
        return f"{sm.write_once(path, sm.to_csv(rows), True)}; gaps were {clash}", True
    if not rows:
        return "none written", True
    if dry:
        return "not written (--dry)", True
    return sm.write_once(path, sm.to_csv(rows), replace), True


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="collections, comma-separated")
    ap.add_argument("--replace", action="store_true", help="overwrite a different file (the user's yes)")
    ap.add_argument("--dry", action="store_true", help="write the report only, no file in data/text")
    args = ap.parse_args(argv)
    report = []
    for coll, ident in CHOICES.items():
        if args.only and coll not in args.only.split(","):
            continue
        r = decide(coll, ident)
        folder = sm.HADITH_SCANS / coll
        r["scans_state"], fits = scans_file(folder / "scans.csv", r["scans"], args.dry, args.replace)
        if not fits:
            r["pages"] = []
        r["pages_state"] = ("nothing to write" if not r["pages"] else "not written (--dry)" if args.dry
                            else sm.write_once(folder / "pages.csv", pages_csv(r["pages"]), args.replace))
        report.append({k: v for k, v in r.items() if k not in ("pages", "scans")}
                      | {"pages_by_how": dict(Counter(p["how"] for p in r["pages"]))})
        print(f"{coll}: {len(r['volumes'])} volumes tested, {len(r['left'])} left out; scans.csv "
              f"{r['scans_state']}; pages.csv {r['pages_state']}", flush=True)
        for v in r["volumes"]:
            print(f"   vol {v['vol']}: gap {v['gap']} (rough {v['rough']}; on our page, inside {v['fits']}), {v['hadith']} "
                  f"hadith: ocr {v['ocr']}, order {v['order']}, no page {v['no_page']}; moved from our page {v['moved']}, outside our "
                  f"bounds {v['outside_our_bounds']}", flush=True)
    write_report(report, REPORTS_DIR / "scan-hadith.md")
    return 0


def write_report(report: list[dict], path: Path) -> None:
    L = [f"# Each hadith's page read off the scan (scan_hadith.py v{VERSION})", "",
         "Counts and keys only. ocr: the hadith's opening words are on the scan page it is put on; order: "
         "placed by the words around it. Moved: the page differs from our page data (a missing page marker "
         "in the copy). Outside: beyond the pages our data allows (its window without SLACK).", "",
         "| Print | Vol | Gap | Hadith | ocr | order | No page | Moved | Outside |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in report:
        for v in r["volumes"]:
            L.append(f"| {r['coll']} | {v['vol']} | {v['gap']:+d} | {v['hadith']:,} | {v['ocr']:,} | "
                     f"{v['order']:,} | {v['no_page']:,} | {v['moved']:,} | {v['outside_our_bounds']:,} |")
    L += ["", "No page: our page is out of the book's order and the scan does not pin the hadith; no link "
          "is made. Keys: " + (", ".join(k for r in report for v in r["volumes"] for k in v["no_page_keys"]) or "none")
          + ".", ""]
    for r in report:
        L.append(f"- **{r['coll']}** ({r['item']}): scans.csv {r['scans_state']}; pages.csv {r['pages_state']} "
                 f"{r['pages_by_how']}; left out: {r['left'] or 'none'}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    path.with_suffix(".json").write_text(json.dumps(report, indent=1, ensure_ascii=True, default=list),
                                         encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
