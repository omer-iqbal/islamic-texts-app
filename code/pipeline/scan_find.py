"""scan_find - Step 1 of the print-scans plan: candidates on archive.org for each of our 13 prints.

The plan is code/docs/print-scans-plan.md. For each print (the 7 hadith prints and the 6 other
commentary prints; the Nasa'i print serves the Sunan and both glosses) this script:

1. asks archive.org's search for items whose title has the work's words, and for items that also
   name the publisher anywhere in their record;
2. scores each item by what its catalogue record says: the publisher's words, the editor's, the
   year (in either digits), and whether its language is Arabic. Titles and descriptions are
   Arabic, so they are compared after folding (hamza forms, ta marbuta, alif maqsura, vowel marks)
   and never printed;
3. fetches the full record of the best items to see their files: original PDFs, OCR text,
   archive.org's page-number data, scan pages.

The user then opens the best two or three of each print and says which is the same printing.

Arabic words are written here in Buckwalter and turned into Arabic by arabic.from_buckwalter.
Downloaded records are untrusted data: they are only parsed as JSON and kept in output/scans/ia/.

Usage (from the project root)
    python code/pipeline/scan_find.py [--only <print id>] [--refresh]

Writes
    output/scans/ia/search-*.json, <identifier>.json      archive.org's answers (cache)
    output/reports/scan-candidates.md, .json             identifiers, links and counts only
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arabic import from_buckwalter  # noqa: E402
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402

VERSION = "0.1"
CACHE = PROJECT_ROOT / "output" / "scans" / "ia"
SEARCH = "https://archive.org/advancedsearch.php"
METADATA = "https://archive.org/metadata/"
AGENT = "scan-finder/0.1 (research script)"
FIELDS = ["identifier", "title", "description", "publisher", "creator", "date", "year", "subject",
          "language", "imagecount", "item_size", "format", "volume"]
TEXT_FIELDS = ["title", "description", "publisher", "creator", "date", "year", "subject", "volume", "notes"]
PAUSE = 0.6          # seconds between requests to archive.org
TOP = 12             # items per print whose full record is fetched and reported


def ar(bw: str) -> str:
    text, unknown = from_buckwalter(bw)
    if unknown:
        raise ValueError(f"{bw!r}: not Buckwalter: {sorted(unknown)}")
    return text


# Each print: the works' title words (any one list must all be in the title), the publisher's and
# editor's phrases, years, and where our records cite it (hadith collection or commentary edition).
PRINTS = [
    {"id": "bukhari", "label": "Bukhari: al-Sultaniyya, reprint Dar Tawq al-Najat 1422",
     "title": [["SHyH", "AlbxAry"], ["AljAmE", "AlSHyH", "AlbxAry"]],
     "publisher": ["Twq AlnjAp", "AlslTAnyp", "bwlAq"], "editor": ["zhyr AlnASr"], "years": ["1422", "1311", "2001"],
     "cites": ("hadith", "bukhari")},
    {"id": "muslim", "label": "Muslim: Abd al-Baqi, Dar Ihya' al-Turath al-Arabi 1374",
     "title": [["SHyH", "mslm"]],
     "publisher": ["<HyA' AltrAv", "AHyA' AltrAv", "AlHlby"], "editor": ["Ebd AlbAqy"], "years": ["1374", "1955"],
     "cites": ("hadith", "muslim")},
    {"id": "abudawud", "label": "Abu Dawud: Muhyi al-Din Abd al-Hamid, al-Maktaba al-Asriyya",
     "title": [["snn", "dAwd"]],
     "publisher": ["AlESryp"], "editor": ["mHyy Aldyn", "Ebd AlHmyd"], "years": [],
     "cites": ("hadith", "abudawud")},
    {"id": "tirmidhi", "label": "Tirmidhi: Shakir and others, Mustafa al-Babi al-Halabi 1395",
     "title": [["snn", "Altrm*y"], ["jAmE", "Altrm*y"]],
     "publisher": ["AlHlby", "AlbAby"], "editor": ["$Akr", "Ebd AlbAqy", "EwD"], "years": ["1395", "1975"],
     "cites": ("hadith", "tirmidhi")},
    {"id": "nasai", "label": "Nasa'i and both glosses: Abu Ghudda, Maktab al-Matbu'at al-Islamiyya, Aleppo 1406",
     "title": [["snn", "AlnsA}y"], ["Almjtby"]],
     "publisher": ["AlmTbwEAt Al<slAmyp", "AlmTbwEAt AlAslAmyp", "Hlb"], "editor": ["gdp"], "years": ["1406", "1986"],
     "cites": ("hadith", "nasai")},
    {"id": "ibnmajah", "label": "Ibn Majah: Abd al-Baqi, Dar Ihya' al-Kutub al-Arabiyya (al-Halabi)",
     "title": [["snn", "mAjh"]],
     "publisher": ["<HyA' Alktb AlErbyp", "AHyA' Alktb AlErbyp", "AlHlby"], "editor": ["Ebd AlbAqy"], "years": [],
     "cites": ("hadith", "ibnmajah")},
    {"id": "malik", "label": "Malik: Abd al-Baqi, Dar Ihya' al-Turath al-Arabi",
     "title": [["AlmwT>"], ["mwT>", "mAlk"]],
     "publisher": ["<HyA' AltrAv", "AHyA' AltrAv"], "editor": ["Ebd AlbAqy"], "years": [],
     "cites": ("hadith", "malik")},
    {"id": "fath-al-bari", "label": "Fath al-Bari: al-Salafiyya, Cairo 1380",
     "title": [["ftH", "AlbAry"]],
     "publisher": ["Alslfyp"], "editor": ["Ebd AlbAqy", "AlxTyb"], "years": ["1380", "1379"],
     "cites": ("commentary", "fath-al-bari:salafiyya-1380")},
    {"id": "minhaj", "label": "al-Minhaj: Dar Ihya' al-Turath al-Arabi 1392",
     "title": [["Alnwwy", "mslm"], ["AlmnhAj", "mslm"]],
     "publisher": ["<HyA' AltrAv", "AHyA' AltrAv"], "editor": [], "years": ["1392", "1972"],
     "cites": ("commentary", "minhaj:dar-ihya-1392")},
    {"id": "ibn-raslan", "label": "Ibn Raslan: Dar al-Falah 1437",
     "title": [["rslAn", "dAwd"], ["rslAn", "snn"]],
     "publisher": ["dAr AlflAH", "AlflAH"], "editor": [], "years": ["1437", "2016"],
     "cites": ("commentary", "ibn-raslan:dar-al-falah-1437")},
    {"id": "kifayat-al-hajah", "label": "Kifayat al-Hajah: Dar al-Jil, undated",
     "title": [["Alsndy", "mAjh"], ["kfAyp", "AlHAjp"]],
     "publisher": ["dAr Aljyl", "Aljyl", "dAr Alfkr"], "editor": [], "years": [],
     "cites": ("commentary", "kifayat-al-hajah:dar-al-jil")},
    {"id": "zurqani-muwatta", "label": "al-Zurqani: Maktabat al-Thaqafa al-Diniyya 1424",
     "title": [["AlzrqAny", "AlmwT>"], ["AlzrqAny", "mAlk"]],
     "publisher": ["AlvqAfp Aldynyp"], "editor": ["Th Ebd Alr&wf"], "years": ["1424", "2003"],
     "cites": ("commentary", "zurqani-muwatta:thaqafa-diniyya-1424")},
    {"id": "tuhfat-al-ahwadhi", "label": "Tuhfat al-Ahwadhi: Dar al-Kutub al-Ilmiyya, undated",
     "title": [["tHfp", "Al>Hw*y"]],
     "publisher": ["Alktb AlElmyp"], "editor": [], "years": [],
     "cites": ("commentary", "tuhfat-al-ahwadhi:dar-al-kutub-al-ilmiyya")},
]


# ---------------------------------------------------------------- matching (tested)

MARKS = re.compile("[" + chr(0x610) + "-" + chr(0x61A) + chr(0x64B) + "-" + chr(0x65F) + chr(0x670) + chr(0x640) + "]")
FOLD = str.maketrans({chr(0x623): chr(0x627), chr(0x625): chr(0x627), chr(0x622): chr(0x627), chr(0x671): chr(0x627),
                      chr(0x624): chr(0x648), chr(0x626): chr(0x64A), chr(0x629): chr(0x647), chr(0x649): chr(0x64A),
                      chr(0x6CC): chr(0x64A), chr(0x6A9): chr(0x643)})
DIGITS = str.maketrans({chr(0x660 + i): str(i) for i in range(10)} | {chr(0x6F0 + i): str(i) for i in range(10)})


def fold(s: str) -> str:
    """Arabic text compared loosely: vowel marks and tatweel gone, hamza forms, ta marbuta and alif
    maqsura folded, Arabic-Indic digits as ASCII, runs of anything else as one space."""
    s = MARKS.sub("", s).translate(FOLD).translate(DIGITS)
    return " " + " ".join(re.findall(r"[0-9A-Za-z" + chr(0x621) + "-" + chr(0x64A) + "]+", s)) + " "


def has_phrase(folded: str, phrase: str) -> bool:
    """The phrase (Arabic) as whole words in a folded text; a word may carry the article."""
    prefix = "(?:" + chr(0x648) + ")?(?:" + chr(0x627) + chr(0x644) + ")?"        # wa-, al-
    pat = r"\s" + r"\s+".join(prefix + re.escape(w) for w in fold(phrase).split()) + r"(?=\s)"
    return re.search(pat, folded) is not None


def record_text(doc: dict) -> str:
    out = []
    for f in TEXT_FIELDS:
        v = doc.get(f)
        out += v if isinstance(v, list) else ([] if v is None else [v])
    return fold(" ".join(map(str, out)))


def title_text(doc: dict) -> str:
    v = doc.get("title")
    return fold(" ".join(map(str, v)) if isinstance(v, list) else str(v or ""))


def score(doc: dict, pr: dict) -> dict:
    """What an item's record says about one print. title: all words of one title list are in the
    title. The score: publisher 4 per phrase found (at most 8), editor 2, year 2, Arabic 1."""
    t, rec = title_text(doc), record_text(doc)
    title = any(all(has_phrase(t, ar(w)) for w in words) for words in pr["title"])
    pubs = [p for p in pr["publisher"] if has_phrase(rec, ar(p))]
    eds = [e for e in pr["editor"] if has_phrase(rec, ar(e))]
    years = [y for y in pr["years"] if re.search(rf"(?<!\d){y}(?!\d)", rec)]
    lang = doc.get("language")
    arabic = any(str(x).lower().startswith(("ar", "ara")) for x in (lang if isinstance(lang, list) else [lang]) if x)
    return {"title": title, "publisher": len(pubs), "editor": len(eds), "year": len(years), "arabic": arabic,
            "score": (min(len(pubs), 2) * 4 + (2 if eds else 0) + (2 if years else 0) + (1 if arabic else 0))
            if title else 0}


def numbers_in_title(doc: dict) -> list[int]:
    """The numbers in an item's title (often its volume), read in either digits."""
    return [int(n) for n in re.findall(r"\d+", title_text(doc))][:4]


def files_summary(meta: dict) -> dict:
    fs = meta.get("files", []) or []
    names = [f.get("name", "") for f in fs]
    orig_pdfs = [f for f in fs if f.get("name", "").lower().endswith(".pdf") and f.get("source") == "original"]
    return {"pdfs": len(orig_pdfs),
            "pdf_mb": round(sum(int(f.get("size", 0) or 0) for f in orig_pdfs) / 1e6),
            "ocr": any(n.endswith(("_djvu.txt", "_hocr.html", "_chocr.html.gz")) for n in names),
            "page_numbers": any(n.endswith("_page_numbers.json") for n in names),
            "archives": sum(n.lower().endswith((".rar", ".zip")) and "_jp2" not in n for n in names),
            "leaves": (meta.get("metadata") or {}).get("imagecount"),
            "dark": not fs or bool(meta.get("is_dark"))}


# ---------------------------------------------------------------- archive.org (cached)

def fetch_json(url: str, cache: Path, refresh: bool) -> dict:
    if cache.exists() and not refresh:
        return json.loads(cache.read_text(encoding="utf-8"))
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.loads(r.read().decode("utf-8"))
            break
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    time.sleep(PAUSE)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data, ensure_ascii=True), encoding="utf-8")
    return data


def queries(pr: dict) -> list[str]:
    """Title words in the title; and title words anywhere with a publisher phrase anywhere."""
    out = []
    for words in pr["title"]:
        t = " AND ".join(ar(w) for w in words)
        out.append(f"title:({t}) AND mediatype:texts")
        for p in pr["publisher"]:
            out.append(f'({t}) AND "{ar(p)}" AND mediatype:texts')
    return out


def search(pr: dict, refresh: bool) -> dict[str, dict]:
    docs: dict[str, dict] = {}
    for n, q in enumerate(queries(pr)):
        url = SEARCH + "?" + urllib.parse.urlencode([("q", q)] + [("fl[]", f) for f in FIELDS]
                                                     + [("rows", "200"), ("output", "json")])
        d = fetch_json(url, CACHE / f"search-{pr['id']}-{n}.json", refresh)
        for doc in d.get("response", {}).get("docs", []):
            docs.setdefault(doc["identifier"], doc)
    return docs


def our_pages(pr: dict) -> dict[int, int]:
    """Our highest cited page in each volume of the print."""
    kind, key = pr["cites"]
    con = sqlite3.connect(CONTENT_DB)
    try:
        if kind == "hadith":
            rows = con.execute("SELECT vol, MAX(page) FROM hadith WHERE collection = ? AND vol IS NOT NULL "
                               "GROUP BY vol", (key,)).fetchall()
            return {int(v): int(p) for v, p in rows}
        out: dict[int, int] = {}
        for (lp,) in con.execute("SELECT last_page FROM hadith_commentary WHERE edition_id = ?", (key,)):
            v, _, p = (lp or "").partition(":")
            if v.isdigit() and p.isdigit():
                out[int(v)] = max(out.get(int(v), 0), int(p))
        return dict(sorted(out.items()))
    finally:
        con.close()


# ---------------------------------------------------------------- run

def run(pr: dict, refresh: bool) -> dict:
    docs = search(pr, refresh)
    scored = []
    for ident, doc in docs.items():
        s = score(doc, pr)
        if s["title"]:
            scored.append({"identifier": ident, **s, "title_numbers": numbers_in_title(doc),
                           "imagecount": doc.get("imagecount")})
    scored.sort(key=lambda x: (-x["score"], x["identifier"]))
    for c in scored[:TOP]:
        meta = fetch_json(METADATA + urllib.parse.quote(c["identifier"]), CACHE / f"{c['identifier']}.json", refresh)
        c.update(files_summary(meta))
        c["link"] = f"https://archive.org/details/{c['identifier']}"
    pages = our_pages(pr)
    return {"id": pr["id"], "label": pr["label"], "found": len(docs), "title_matches": len(scored),
            "with_publisher": sum(1 for c in scored if c["publisher"]), "volumes": len(pages),
            "our_pages": pages, "candidates": scored[:TOP]}


def write_report(results: list[dict], path: Path) -> None:
    L = [f"# Scan candidates on archive.org (scan_find.py v{VERSION})", "",
         "Step 1 of `code/docs/print-scans-plan.md`. Identifiers, links and counts only: the items' "
         "titles and descriptions are Arabic and are not printed. Score: publisher named 4 each (up to 8), "
         "editor 2, year 2, Arabic 1. PDFs are the item's original PDFs; OCR: archive.org's text of the scans; "
         "page data: archive.org's printed-page numbers. Volume? is the numbers in the item's title.", "",
         "| Print | Items found | Title matches | Name the publisher | Our volumes |", "|---|---:|---:|---:|---:|"]
    L += [f"| {r['label']} | {r['found']} | {r['title_matches']} | {r['with_publisher']} | {r['volumes']} |"
          for r in results]
    for r in results:
        L += ["", f"## {r['label']}", "",
              "Our highest cited page per volume: " + ", ".join(f"{v}: {p}" for v, p in r["our_pages"].items()) + ".",
              "", "| Item | Score | Publisher | Editor | Year | Volume? | PDFs (MB) | Scan pages | OCR | Page data | Note |",
              "|---|---:|---:|---:|---:|---|---|---:|---|---|---|"]
        for c in r["candidates"]:
            note = "emptied" if c.get("dark") else ("archives, no PDF" if not c.get("pdfs") and c.get("archives") else "")
            L.append(f"| [{c['identifier']}]({c['link']}) | {c['score']} | {c['publisher']} | {c['editor']} | "
                     f"{c['year']} | {', '.join(map(str, c['title_numbers'])) or '-'} | {c.get('pdfs', 0)} "
                     f"({c.get('pdf_mb', 0)}) | {c.get('leaves') or '-'} | {'yes' if c.get('ocr') else 'no'} | "
                     f"{'yes' if c.get('page_numbers') else 'no'} | {note} |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="one print id")
    ap.add_argument("--refresh", action="store_true", help="ask archive.org again instead of the cache")
    args = ap.parse_args(argv)
    prints = [p for p in PRINTS if not args.only or p["id"] == args.only]
    results = []
    for pr in prints:
        r = run(pr, args.refresh)
        results.append(r)
        print(f"{pr['id']}: {r['found']} items, {r['title_matches']} title matches, "
              f"{r['with_publisher']} name the publisher; best score "
              f"{r['candidates'][0]['score'] if r['candidates'] else '-'}")
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    write_report(results, REPORTS_DIR / "scan-candidates.md")
    (REPORTS_DIR / "scan-candidates.json").write_text(json.dumps(results, indent=1, ensure_ascii=True), encoding="utf-8")
    print("report output/reports/scan-candidates.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
