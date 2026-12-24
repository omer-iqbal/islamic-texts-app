"""scan_align - Step 2 test of the print-scans plan: which archive.org candidates are our printing.

The plan is code/docs/print-scans-plan.md; the candidates come from scan_find.py. For each print,
the best-ranked candidates that have archive.org's OCR text are tested:

1. Our side: samples of text whose printed page we know. For a hadith print, the text surely on
   each printed page (see hadith_pages); for a commentary print, whole printed pages, cut at the
   <page n="V:P"/> markers in data/text (each marker is where a page starts).
2. Their side: archive.org's OCR of every scan page of every PDF in the item (the small
   _hocr_searchtext.txt.gz, cut into scan pages by _hocr_pageindex.json.gz).
3. Each sample goes to the scan page that shares the most rare words with it (a word's weight is
   1 / the number of scan pages it is on). A match counts only if it is clear: its score at least
   1.5 times the next scan page's.
4. For each volume: its main PDF, and the gap (scan page minus printed page) read from
   neighbouring pages pooled (see pooled), with stretches that return to the gap they left folded
   in (see settle). Our printing shows one gap, or a few long stretches of one gap. Another
   printing of the same text shows a gap that drifts every few pages.

Arabic is never printed: only folded words are compared, and the report has counts only.
Downloaded files are untrusted data: parsed as JSON or text and kept in output/scans/ia/.

Usage (from the project root)
    python code/pipeline/scan_align.py [--only <print id>] [--items N] [--samples N]

Writes
    output/scans/ia/ocr/<identifier>/...               archive.org's OCR text (cache)
    output/reports/scan-align.md, .json               counts and gaps only
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import random
import re
import sqlite3
import sys
import urllib.parse
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scan_find as sf  # noqa: E402
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402

VERSION = "0.2"
OCR = sf.CACHE / "ocr"
TEXT = PROJECT_ROOT / "data" / "text" / "hadith-commentary"
PAGE_MARK = re.compile(r'<page n="(\d+):(\d+)"/>')
TAG = re.compile(r"<[^>]*>")
SEARCHTEXT = "_hocr_searchtext.txt.gz"
PAGEINDEX = "_hocr_pageindex.json.gz"
CLEAR = 1.5           # a match counts when its score is this many times the runner-up's
MIN_WORDS = 8         # a sample needs this many distinct words
COMMON = 0.05         # words on more than this share of scan pages are not looked up
MAX_FILES = 120       # PDFs read per item
HEAD = 25            # words taken from the start of the last hadith on a page
WINDOW = 9            # neighbouring pages pooled when reading a gap
EDGE = 5              # a stretch shorter than this at a volume's start or end is folded
REACH = 4             # gaps tried on either side of a volume's most common one
MAX_LOOKUPS = 40      # catalogue records read per print while looking for items with OCR

# Extra samples for a print that more than one of our texts cites (the Nasa'i print).
ALSO = {"nasai": [("commentary", "hashiyat-al-sindi-nasai:matbuat-islamiyya-1406")]}


# ---------------------------------------------------------------- pure parts (tested)

def words(text: str) -> set[str]:
    return {w for w in sf.fold(text).split() if len(w) > 2 and not w.isdigit()}


def leaves_of(searchtext: str, pageindex: list) -> list[str]:
    """archive.org's OCR text cut into scan pages: pageindex[i] = [start, end, ...] in the text."""
    return [searchtext[a:b] for a, b, *_ in pageindex]


def pages_of(md: str) -> list[tuple[int, int, str]]:
    """(vol, page, text) for each printed page of a data/text volume: from its marker to the next."""
    marks = list(PAGE_MARK.finditer(md))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(md)
        out.append((int(m.group(1)), int(m.group(2)), TAG.sub(" ", md[m.end():end])))
    return out


def hadith_pages(found: list[tuple[int, int, str]], head: int = HEAD) -> list[tuple[int, int, str]]:
    """Text that is surely on a printed page of a hadith collection: every hadith that starts on it
    and ends before the next one starts there, whole, and the first `head` words of the page's last
    hadith (which may run on to the next page). `found` is in the collection's order."""
    pages: dict[tuple[int, int], list[str]] = {}
    for vol, page, text in found:
        pages.setdefault((int(vol), int(page)), []).append(text or "")
    return [(v, p, " ".join(t[:-1] + [" ".join(t[-1].split()[:head])])) for (v, p), t in sorted(pages.items())]


class Index:
    """The scan pages of one item, for finding the page a text is on."""

    def __init__(self, leaves: list[tuple[str, int, str]]):
        self.where = [(f, n) for f, n, _ in leaves]
        self.post: dict[str, list[int]] = {}
        for i, (_, _, text) in enumerate(leaves):
            for w in words(text):
                self.post.setdefault(w, []).append(i)
        self.limit = max(3, int(COMMON * len(leaves)))

        self.at = {w: i for i, w in enumerate(self.where)}

    def scores(self, text: str) -> Counter:
        """Each scan page's score for a text: the rare words they share, each weighted 1 / the number
        of scan pages it is on."""
        score: Counter = Counter()
        for w in words(text):
            p = self.post.get(w)
            if p and len(p) <= self.limit:
                for i in p:
                    score[i] += 1.0 / len(p)
        return score

    def best(self, text: str) -> tuple[int, float, float] | None:
        """(leaf, its score, the runner-up's score) for the scan page sharing most rare words."""
        top = self.scores(text).most_common(2)
        if not top:
            return None
        return top[0][0], top[0][1], (top[1][1] if len(top) > 1 else 0.0)


def runs(points: list[tuple[int, int]], window: int = 5, least: int = 3) -> list[dict]:
    """Stretches of one gap: points are (printed page, gap) sorted by page. Each gap is replaced by
    the median of its neighbours (window) so that a stray match does not split a stretch; stretches
    shorter than `least` points are dropped."""
    if not points:
        return []
    gaps = [g for _, g in points]
    h = window // 2
    smooth = [sorted(gaps[max(0, i - h):i + h + 1])[len(gaps[max(0, i - h):i + h + 1]) // 2] for i in range(len(gaps))]
    out: list[dict] = []
    for (page, _), g in zip(points, smooth):
        if out and out[-1]["gap"] == g:
            out[-1]["last"] = page
            out[-1]["points"] += 1
        else:
            out.append({"gap": g, "first": page, "last": page, "points": 1})
    return [r for r in out if r["points"] >= least]


def summarize(points: list[dict]) -> list[dict]:
    """Per (vol, file): points, the most common gap, the share at it and within one of it, runs."""
    groups: dict[tuple, list] = {}
    for p in points:
        groups.setdefault((p["vol"], p["file"]), []).append((p["page"], p["leaf"] - p["page"]))
    out = []
    for (vol, file), pts in sorted(groups.items(), key=lambda kv: (kv[0][0], -len(kv[1]))):
        pts.sort()
        c = Counter(g for _, g in pts)
        gap, n = c.most_common(1)[0]
        near = sum(v for g, v in c.items() if abs(g - gap) <= 1)
        out.append({"vol": vol, "file": file, "points": len(pts), "gap": gap, "at_gap": round(n / len(pts), 2),
                    "within_one": round(near / len(pts), 2), "pages": [pts[0][0], pts[-1][0]], "runs": runs(pts)})
    return out


def pooled(rows: list[tuple[int, dict[int, float]]], window: int = WINDOW, least: int = 3) -> list[dict]:
    """Stretches of one gap from the evidence of neighbouring pages together. rows: (printed page,
    {gap: this page's score at that gap, as a share of its best score}) sorted by page. Each page
    votes for its own best gap; each page takes the gap most voted for over the `window` pages
    around it (ties: the higher total score), so that a near copy of its text on a neighbouring
    page does not move it. Votes, not summed scores: a gap that is nearly as good on every page
    (text running on to the next page) must not beat the gap that is best on most pages. Where the
    gap changes, the edge goes where the votes on either side fit best. Stretches shorter than
    `least` are dropped.
    Each stretch also says how many of its pages had their own best score at its gap."""
    h = window // 2
    own = [max(sorted(sc), key=lambda g: sc[g]) if sc else None for _, sc in rows]
    gaps = []
    for i in range(len(rows)):
        votes = Counter(g for g in own[max(0, i - h):i + h + 1] if g is not None)
        total: Counter = Counter()
        for _, sc in rows[max(0, i - h):i + h + 1]:
            total.update(sc)
        gaps.append(max(sorted(votes), key=lambda g: (votes[g], total[g])) if votes else None)
    # Where the gap changes, the pooling blurs the edge: put it where the pages' own votes fit best.
    for i in range(1, len(gaps)):
        a, b = gaps[i - 1], gaps[i]
        if a == b or a is None or b is None:
            continue
        lo, hi = max(0, i - h), min(len(gaps), i + h + 1)
        lo = max([lo] + [k + 1 for k in range(lo, i) if gaps[k] != a])
        hi = min([hi] + [k for k in range(i, hi) if gaps[k] != b])
        fit = lambda j: sum(own[k] == a for k in range(lo, j)) + sum(own[k] == b for k in range(j, hi))
        j = max(range(lo, hi + 1), key=lambda j: (fit(j), -abs(j - i)))
        gaps[lo:hi] = [a] * (j - lo) + [b] * (hi - j)
    out: list[dict] = []
    for i, (page, _) in enumerate(rows):
        gap = gaps[i]
        alone = own[i] is not None and own[i] == gap
        if out and out[-1]["gap"] == gap:
            out[-1].update(last=page, points=out[-1]["points"] + 1, alone=out[-1]["alone"] + alone)
        else:
            out.append({"gap": gap, "first": page, "last": page, "points": 1, "alone": int(alone)})
    return [r for r in out if r["points"] >= least and r["gap"] is not None]


def settle(stretches: list[dict], edge: int = EDGE) -> tuple[list[dict], int]:
    """A scan that drops or adds a page keeps the new gap from there on, so a stretch that returns
    to the gap it left is not the scan but our side: it is folded into its neighbours, if it is
    smaller than both (the smallest first). A stretch of fewer than `edge` pages at a volume's
    start or end, smaller than its neighbour, is folded into it too. Returns the stretches left and
    how many were folded."""
    st = [dict(r) for r in stretches]

    def join(i: int, j: int) -> None:          # stretch j joins i (neighbours); i keeps its gap
        lo, hi = min(i, j), max(i, j)
        st[i].update(first=st[lo]["first"], last=st[hi]["last"], points=st[i]["points"] + st[j]["points"],
                     alone=st[i]["alone"] + (st[j]["alone"] if st[j]["gap"] == st[i]["gap"] else 0))
        del st[j]

    folded = 0
    while True:
        i = 1
        while i < len(st):                     # neighbours with one gap (a short stretch between them dropped)
            if st[i - 1]["gap"] == st[i]["gap"]:
                join(i - 1, i)
            else:
                i += 1
        cand = [i for i in range(1, len(st) - 1) if st[i - 1]["gap"] == st[i + 1]["gap"]
                and st[i]["points"] < min(st[i - 1]["points"], st[i + 1]["points"])]
        if len(st) > 1:
            cand += [i for i, n in ((0, 1), (len(st) - 1, len(st) - 2))
                     if st[i]["points"] < edge and st[i]["points"] < st[n]["points"]]
        if not cand:
            return st, folded
        i = min(cand, key=lambda k: (st[k]["points"], k))
        join(i - 1 if i > 0 else 1, i)
        folded += 1


# ---------------------------------------------------------------- our samples

def samples(kind: str, key: str, n: int, seed: int = 1) -> list[tuple[int, int, str]]:
    if kind == "hadith":
        con = sqlite3.connect(CONTENT_DB)
        try:
            found = con.execute("SELECT vol, page, text_print FROM hadith WHERE collection = ? AND vol IS NOT NULL "
                                "AND page IS NOT NULL ORDER BY seq", (key,)).fetchall()
        finally:
            con.close()
        rows = hadith_pages(found)
    else:
        book, edition = key.split(":")
        rows = []
        for f in sorted((TEXT / book / edition).glob("vol-[0-9][0-9].md")):
            rows += pages_of(f.read_text(encoding="utf-8"))
    rows = [r for r in rows if len(words(r[2])) >= MIN_WORDS]
    random.Random(seed).shuffle(rows)
    return sorted(rows[:n], key=lambda r: (r[0], r[1]))


# ---------------------------------------------------------------- archive.org

def ocr_files(meta: dict) -> list[str]:
    names = {f.get("name", "") for f in meta.get("files", []) or []}
    return sorted(n[: -len(SEARCHTEXT)] for n in names if n.endswith(SEARCHTEXT) and n[: -len(SEARCHTEXT)] + PAGEINDEX in names)


def fetch_bytes(url: str, cache: Path) -> bytes:
    if cache.exists():
        return cache.read_bytes()
    req = sf.urllib.request.Request(url, headers={"User-Agent": sf.AGENT})
    for attempt in range(3):
        try:
            with sf.urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
            break
        except OSError:
            if attempt == 2:
                raise
            sf.time.sleep(5 * (attempt + 1))
    sf.time.sleep(sf.PAUSE)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(data)
    return data


def cache_name(base: str) -> str:
    """The cached name of a PDF's OCR: from the PDF's own name (Arabic, long), never its place in a list:
    the same item read with fewer of its files would then get another PDF's text."""
    return hashlib.md5(base.encode("utf-8")).hexdigest()[:12]


def item_leaves(ident: str, bases: list[str]) -> list[tuple[str, int, str]]:
    out = []
    for base in bases[:MAX_FILES]:
        url = f"https://archive.org/download/{ident}/" + urllib.parse.quote(base)
        at = OCR / ident / cache_name(base)
        st = gzip.decompress(fetch_bytes(url + SEARCHTEXT, at.with_name(at.name + SEARCHTEXT))).decode("utf-8", "replace")
        pi = json.loads(gzip.decompress(fetch_bytes(url + PAGEINDEX, at.with_name(at.name + PAGEINDEX))))
        out += [(base, n, text) for n, text in enumerate(leaves_of(st, pi))]
    return out


def items_with_ocr(pr: dict, want: int, lookups: int = MAX_LOOKUPS) -> list[tuple[dict, dict]]:
    """The best-ranked title matches that have OCR text: (score row, catalogue record)."""
    docs = sf.search(pr, False)
    ranked = sorted(((sf.score(d, pr), i) for i, d in docs.items()), key=lambda x: (-x[0]["score"], x[1]))
    out = []
    for n, (s, ident) in enumerate(r for r in ranked if r[0]["title"]):
        if len(out) >= want or n >= lookups:
            break
        meta = sf.fetch_json(sf.METADATA + urllib.parse.quote(ident), sf.CACHE / f"{ident}.json", False)
        if ocr_files(meta):
            out.append(({"identifier": ident, **s}, meta))
    return out


# ---------------------------------------------------------------- run

def test_item(ident: str, meta: dict, ours: dict[str, list]) -> dict:
    bases = ocr_files(meta)
    leaves = item_leaves(ident, bases)
    index = Index(leaves)
    by_source = {}
    for source, rows in ours.items():
        points, kept = [], []
        for vol, page, text in rows:
            sc = index.scores(text)
            kept.append((vol, page, sc))
            top = sc.most_common(2)
            if top and top[0][1] >= CLEAR * (top[1][1] if len(top) > 1 else 0.0):
                f, leaf = index.where[top[0][0]]
                points.append({"vol": vol, "page": page, "file": f, "leaf": leaf})
        groups = summarize(points)
        by_source[source] = {"tried": len(rows), "clear": len(points), "groups": groups,
                             "volumes": pool_volumes(index, kept, groups)}
    return {"identifier": ident, "files": len(bases), "leaves": len(leaves), "sources": by_source}


def pool_volumes(index: Index, kept: list, groups: list[dict]) -> list[dict]:
    """For each volume: its main PDF, the one where the most clear matches share one gap (a sharp
    peak; a second copy of some pages in another PDF scatters), and the stretches of one gap read
    from all its samples pooled (gaps within REACH of that peak)."""
    main: dict[int, dict] = {}
    peak = lambda g: g["at_gap"] * g["points"]
    for g in groups:
        if g["vol"] not in main or peak(g) > peak(main[g["vol"]]):
            main[g["vol"]] = g
    out = []
    for vol, g in sorted(main.items()):
        rows = []
        for v, page, sc in kept:
            if v != vol:
                continue
            best = max(sc.values()) if sc else 0.0
            here = {}
            for gap in range(g["gap"] - REACH, g["gap"] + REACH + 1):
                i = index.at.get((g["file"], page + gap))
                if i is not None and best > 0:
                    here[gap] = sc.get(i, 0.0) / best
            rows.append((page, here))
        st, folded = settle(pooled(rows))
        covered = sum(r["points"] for r in st)
        out.append({"vol": vol, "file": g["file"], "samples": len(rows), "stretches": st, "folded": folded,
                    "covered": round(covered / len(rows), 2) if rows else 0.0,
                    "alone": round(sum(r["alone"] for r in st) / covered, 2) if covered else 0.0})
    return out


def verdict(src: dict) -> str:
    """Our printing: every volume found, nearly all its pages in a few stretches of one gap. Another
    printing of the same text drifts, needing a new stretch every few pages."""
    vols = src.get("volumes", [])
    if src["clear"] < 20 or not vols:
        return "too few matches"
    samples = sum(v["samples"] for v in vols)
    covered = sum(v["covered"] * v["samples"] for v in vols) / samples
    worst = max(len(v["stretches"]) for v in vols)
    if covered >= 0.9 and worst <= 3:
        return "our printing"
    if covered >= 0.8 and worst <= 8:
        return "likely; check the changes"
    return "another printing or text"


def run(pr: dict, items: int, n: int, lookups: int = MAX_LOOKUPS) -> dict:
    ours = {pr["cites"][1]: samples(*pr["cites"], n)}
    for kind, key in ALSO.get(pr["id"], []):
        ours[key] = samples(kind, key, n)
    tested = []
    for s, meta in items_with_ocr(pr, items, lookups):
        r = test_item(s["identifier"], meta, ours)
        r["score"] = s["score"]
        for src in r["sources"].values():
            src["verdict"] = verdict(src)
        tested.append(r)
        main = r["sources"][pr["cites"][1]]
        print(f"  {s['identifier']}: {r['files']} PDFs, {r['leaves']} scan pages, {main['clear']}/{main['tried']} "
              f"clear, {main['verdict']}", flush=True)
    return {"id": pr["id"], "label": pr["label"], "main": pr["cites"][1], "samples": {k: len(v) for k, v in ours.items()}, "items": tested}


def gaps_line(src: dict) -> str:
    """Each volume's gaps in order, e.g. "1: -2; 2: -2, -3"."""
    return "; ".join(f"{v['vol']}: " + ", ".join(str(x["gap"]) for x in v["stretches"]) for v in src.get("volumes", []))


def write_report(results: list[dict], path: Path) -> None:
    L = [f"# Which archive.org scans are our printing (scan_align.py v{VERSION})", "",
         "Each sample (a hadith where it starts, or a whole commentary page) is matched to the scan page sharing "
         f"the most rare words; *clear* = its score is at least {CLEAR} times the runner-up's. *Gap* = scan page "
         "(counted from 0 in its PDF, as archive.org's viewer counts) minus printed page. Our printing keeps one gap "
         "over long stretches; a hadith may sit one page later when it starts at a page's foot. Counts only.", "",
         "| Print | Item | PDFs | Scan pages | Clear matches | Gaps per volume | Verdict |", "|---|---|---:|---:|---:|---|---|"]
    for r in results:
        for it in r["items"]:
            for key, src in it["sources"].items():
                label = r["id"] if key == r["main"] else f"{r['id']} ({key.split(':')[0]})"
                L.append(f"| {label} "
                         f"| [{it['identifier']}](https://archive.org/details/{it['identifier']}) | {it['files']} | "
                         f"{it['leaves']} | {src['clear']}/{src['tried']} | {gaps_line(src)} | {src['verdict']} |")
        if not r["items"]:
            L.append(f"| {r['id']} | none with OCR text | | | | | |")
    for r in results:
        L += ["", f"## {r['label']}", ""]
        for it in r["items"]:
            for key, src in it["sources"].items():
                L += [f"### {it['identifier']}: {key} ({src['verdict']})", "",
                      "| Vol | PDF | Samples | Covered | Own best at the gap | Folded | Stretches (pages: gap) |",
                      "|---:|---|---:|---:|---:|---:|---|"]
                for v in src.get("volumes", []):
                    st = "; ".join(f"{x['first']}-{x['last']}: {x['gap']}" for x in v["stretches"]) or "-"
                    L.append(f"| {v['vol']} | {v['file'][-40:]} | {v['samples']} | {v['covered']} | {v['alone']} | "
                             f"{v['folded']} | {st} |")
                L.append("")
    path.write_text("\n".join(L) + "\n", encoding="ascii", errors="backslashreplace")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="print ids, comma-separated")
    ap.add_argument("--items", type=int, default=6, help="candidates with OCR tested per print")
    ap.add_argument("--samples", type=int, default=400, help="our samples per text")
    ap.add_argument("--lookups", type=int, default=MAX_LOOKUPS, help="catalogue records read per print")
    ap.add_argument("--out", default="scan-align", help="report name in output/reports/")
    args = ap.parse_args(argv)
    results = []
    out = REPORTS_DIR / f"{args.out}.json"
    for pr in sf.PRINTS:
        if args.only and pr["id"] not in args.only.split(","):
            continue
        print(pr["id"], flush=True)
        results.append(run(pr, args.items, args.samples, args.lookups))
        out.write_text(json.dumps(results, indent=1, ensure_ascii=True), encoding="utf-8")
        write_report(results, REPORTS_DIR / f"{args.out}.md")
    print(f"report output/reports/{args.out}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
