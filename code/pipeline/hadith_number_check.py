"""Muslim's Abd al-Baqi numbers checked against al-Minhaj's text (issue 97). Count-only, no import.

Usage (from the project root, after hadith_db.py; a few minutes):
    .venv\\Scripts\\python.exe -I code/pipeline/hadith_number_check.py           (report only)
    .venv\\Scripts\\python.exe -I code/pipeline/hadith_number_check.py --write   (and numbers.csv, once)

The app cites Muslim by Abd al-Baqi's numbers. Shamela's copy (the text we show) and the OpenITI copy
(an older export of Shamela's book: data/text/hadith-keys.csv) disagree on some of them, and
sunnah.com's (abd_al_baqi_fawaz) on others; a hadith whose numbers are not all the same is disputed.
The user's rule (2026-12-26): match the hadith with the commentary's text where it has it, and fix
the number; keep the copy's number, so that a reference by either finds the hadith.

al-Minhaj (Shamela 4 copy 1473, Dar Ihya' al-Turath 1392) prints Abd al-Baqi's number where it starts
on each hadith it explains; its record runs from that number to the next. Evidence, for each
candidate number of a disputed hadith:
  - text: the record of that number lands on this hadith: LANDS (the share of the hadith's 5-word
    sequences in the record, and the quoted phrases hc_place places on it among its 8 neighbours
    either side);
  - order: the number fits between the numbers before and after it (the nearest ones both copies
    agree on and that follow on from their own neighbours: a cross-reference to an earlier hadith,
    "(154)" among the 1420s, is passed over);
  - gap: Shamela's copy has the number nowhere else (Abd al-Baqi gives each number once).
The verdict (decide):
  - minhaj:  one candidate's record lands on it, and that number fits the order;
  - order:   no record lands on it, and only the OpenITI copy's number fits the order, and
             sunnah.com has it too;
  - gap:     both fit, the OpenITI copy's is missing from Shamela's copy elsewhere, sunnah.com has it;
  - copy:    the number is Shamela's own (nothing to correct);
  - doubtful: anything else (two records land on it, the text and the order disagree, nothing
             decides): listed for the user and the scans;
  - scan:    read on the print's scan (READ, the user's yes of 2026-12-26 to settle the doubtful ones):
             the number the print gives there, or for its "(...)" the number of the hadith it goes on,
             or where the print leaves a number out ("(...)" for a hadith whose number it has nowhere
             between its neighbours) the number the gap and sunnah.com give. Overrides the rest.
A doubtful hadith next to hadith of the same numbers (one chain of the same group) that were decided
takes their number (same_group). Only hadith the two copies disagree on are corrected (changed, lost):
where they agree and al-Minhaj's text suggests another number (its commentary on one hadith can quote a
parallel version of the next), the verdict is check, listed for the scans, as are the doubtful.

al-Minhaj follows the same print: where the print leaves a number out it quotes those hadith under the
number before (1064 for 1065), so its text cannot settle those; the scans do.

Writes output/reports/hadith-number-check.csv (one row per disputed hadith: keys, numbers, the
evidence and the verdict; no text), hadith-number-check.md, and with --write the corrections to
data/text/hadith/muslim/<print>/numbers.csv (hadith_db.NUMBER_COLUMNS): written once, never over a
different file; with --add as well, rows are added and every row already there must stay as it is. Prints counts and ids only, never text.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402

C = "muslim"
COPY = "shamela4-1473"            # al-Minhaj, Dar Ihya' al-Turath 1392
MAX_NUMBER = 3033                 # Abd al-Baqi's last number in Muslim
WINDOW = 8                        # neighbours either side among which a quoted phrase is placed
NEAR = 5                          # an agreed number this far from its own neighbour follows on from it
KEYS_CSV = PROJECT_ROOT / "data" / "text" / "hadith-keys.csv"
NUMBERS_CSV = PROJECT_ROOT / "data" / "text" / "hadith" / "muslim" / "dar-al-ihya-al-turath-al-arabi" / "numbers.csv"
OUT_CSV = REPORTS_DIR / "hadith-number-check.csv"
OUT_MD = REPORTS_DIR / "hadith-number-check.md"
DECIDED_ON = "2026-12-26"
# read on the print's scans (issue 97): key -> (volume:page, the number the print has)
SCAN = {"muslim:5496": ("4:1993", 4575), "muslim:1606": ("1:563", 722), "muslim:5607": ("4:2023", 2620),
        "muslim:2900": ("2:1042", 1427)}
# read on the scans to settle the doubtful ones (2026-12-26): key -> (volume:page, what the print has
# there, the number, how). A number equal to Shamela's confirms it; another corrects it.
_GAP = "the print has (...) here (p. {p}), and Shamela's copy gives no {n} between {a} and {b}; sunnah.com has {n}"
_CHAIN = "the print has (...) here (p. {p}): a further chain of {n}, {w}"
_BEFORE, _INSIDE = "the hadith before it", "printed in the hadith before it"
READ = {
    "muslim:575": ("1:231", "(...)", 274, _CHAIN.format(p="1:231", n=274, w=_BEFORE)),
    "muslim:1085": ("1:394", "563", 563, "the print has 563 (p. 1:394)"),
    "muslim:1086": ("1:394", "564", 564, "the print has 564 (p. 1:394)"),
    "muslim:1815": ("2:646", "(...)", 937, _GAP.format(p="2:646", n=937, a=936, b=938)),
    **{f"muslim:{k}": (pg, "(...)", 1065, _GAP.format(p=pg, n=1065, a=1064, b=1066) + " for 149 to 153")
       for k, pg in ((2039, "2:745"), (2040, "2:745"), (2041, "2:746"), (2042, "2:746"), (2043, "2:746"))},
    "muslim:2268": ("2:821", "(...)", 1161, _CHAIN.format(p="2:821", n=1161, w="printed at 199 (p. 2:820)")),
    "muslim:2296": ("2:831", "(...)", 1173, _GAP.format(p="2:831", n=1173, a=1172, b=1174)),
    "muslim:2764": ("2:994", "(...)", 1367, _GAP.format(p="2:994", n=1367, a=1366, b=1368)),
    "muslim:3614": ("3:1311", "1689", 1683, "the numbers before and after it (1682, then 1684); the print has "
                    "1689 here (p. 3:1311), the number it gives again at its own place, between 1688 and 1690; "
                    "sunnah.com has 1683"),
    "muslim:4209": ("3:1577", "(...)", 1993, _CHAIN.format(p="3:1577", n=1993, w=_INSIDE)),
    "muslim:4462": ("3:1659", "(...)", 2078, _CHAIN.format(p="3:1659", n=2078, w=_BEFORE)),
    "muslim:6059": ("4:2177", "(...)", 2831, _CHAIN.format(p="4:2177", n=2831, w=_INSIDE)),
    # confirmed: Shamela's number is the print's
    **{f"muslim:{k}": (pg, str(n), n, f"the print has {n} (p. {pg})")
       for k, pg, n in ((2518, "2:916", 1255), (3024, "2:1090", 1467), (3025, "2:1090", 1468),
                        (3089, "2:1123", 1486), (4944, "4:1805", 2310), (5677, "4:2045", 2655),
                        (5691, "4:2049", 2660), (5692, "4:2050", 2661), (6265, "4:2244", 2930))},
    **{f"muslim:{k}": (pg, str(n), n, f"the print has {n} (p. {pg}), a cross-reference")
       for k, pg, n in ((4245, "3:1584", 977), (4580, "4:1704", 2121), (4693, "4:1734", 287))},
    **{f"muslim:{k}": (pg, "(...)", n, _CHAIN.format(p=pg, n=n, w=_BEFORE))
       for k, pg, n in ((3026, "2:1091", 1468), (4581, "4:1704", 2121), (5687, "4:2048", 2658),
                        (5690, "4:2049", 2659), (5804, "4:2081", 2708))},
    # confirmed, and the print starts the next number inside the hadith: "(1993) qala ..."
    **{f"muslim:{k}": (pg, p, n, f"the print has {p} (p. {pg}); it prints ({m}) inside this hadith")
       for k, pg, p, n, m in ((4208, "3:1577", "(...)", 1992, 1993), (4484, "3:1666", "(...)", 2106, 2107),
                              (5328, "4:1940", "2493", 2493, 2492), (5338, "4:1946", "2502", 2502, 2503),
                              (5853, "4:2094", "2733", 2733, 2732), (6058, "4:2177", "2830", 2830, 2831))},
}
# a number Shamela's copy shows in a form the reader does not take (written here with Western digits)
NOT_READ = {"muslim:1556": "(7889", "muslim:2200": "133 (1134)", "muslim:2520": "01256)",
            "muslim:4653": "6 5 - (2195)", "muslim:4870": "4_ (2279)"}
BY = {"minhaj": "al-Minhaj's commentary quotes this hadith under {n}",
      "order": "the numbers before and after it; the OpenITI copy and sunnah.com have {n}",
      "gap": "the numbers before and after it, and Shamela's copy has no {n} elsewhere; "
             "the OpenITI copy and sunnah.com have {n}",
      "group": "a chain of the same hadith as the one next to it, whose number is {n}"}


# ---------------------------------------------------------------- pure helpers (tested)

def disputed(typed: int | None, openiti: int | None, sunnah: set[int]) -> str | None:
    """The class of a hadith whose numbers are not all the same, else None."""
    if typed is None and openiti is None:
        return None
    if typed == openiti:
        return None if not sunnah or typed in sunnah else "same_sunnah_other"
    if typed is None:
        return "lost"
    if openiti is None:
        return None if typed in sunnah else "gained_other" if sunnah else "gained_no_sunnah"
    return "changed"


def lands(share: float, phrases: int) -> bool:
    """A record's text is about this hadith: a tenth of its sequences, two phrases, or one and a twentieth."""
    return share >= 0.1 or phrases >= 2 or (phrases >= 1 and share >= 0.05)


def bounds(i: int, agreed: list[int | None]) -> tuple[int | None, int | None]:
    """The numbers before and after place i: the nearest agreed numbers that follow on from a neighbour of
    their own (an agreed number within NEAR, before or after them), so that a cross-reference is passed
    over. agreed: the number both copies give each hadith in reading order (None: they disagree, or neither
    has one)."""
    def nearest(j, step):
        k = j + step
        while 0 <= k < len(agreed) and agreed[k] is None:
            k += step
        return agreed[k] if 0 <= k < len(agreed) else None

    def in_order(j):
        return any(x is not None and abs(x - agreed[j]) <= NEAR for x in (nearest(j, -1), nearest(j, 1)))

    def walk(rng):
        return next((agreed[j] for j in rng if agreed[j] is not None and in_order(j)), None)
    return walk(range(i - 1, -1, -1)), walk(range(i + 1, len(agreed)))


def fits(n: int, p: int | None, q: int | None) -> bool | None:
    """n between the numbers before and after it, which are at most 3 apart; None when either is unknown."""
    if p is None or q is None or not 0 <= q - p <= 3:
        return None
    return p <= n <= q


def decide(typed: int | None, openiti: int | None, sunnah: set[int], landed: set[int],
           fit: dict[int, bool | None], gaps: set[int]) -> tuple[str, int | None, str]:
    """(verdict, number, why): see the module's note."""
    cands = {x for x in (typed, openiti) if x is not None} | sunnah
    text = sorted(landed & cands)
    if len(text) > 1:
        return "doubtful", None, "al-Minhaj's text quotes it under " + " and ".join(map(str, text))
    if text:
        n = text[0]
        if fit.get(n) is False:
            return "doubtful", None, f"al-Minhaj's text has {n}, which does not fit the order"
        return ("copy" if n == typed else "minhaj"), n, "al-Minhaj's text"
    fitting = sorted(n for n in cands if fit.get(n))
    if openiti is not None and openiti != typed and openiti in sunnah:
        if fitting == [openiti]:
            return "order", openiti, "order"
        if typed is not None and fitting == sorted({typed, openiti}) and openiti in gaps and typed not in gaps:
            return "gap", openiti, "order and gap"
    if typed is not None and fitting == [typed] and (typed in sunnah or typed == openiti):
        return "copy", typed, "order"
    return "doubtful", None, "nothing decides" if not fitting else "the order allows " + " and ".join(map(str, fitting))


def same_group(rows: list[dict]) -> None:
    """A doubtful row next to rows of the same (class, shamela, openiti) takes their number where they were
    decided and agree. rows: the disputed hadith in reading order, with key, place, cls, t, o, v, number, why."""
    i = 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and rows[j + 1]["place"] == rows[j]["place"] + 1 and \
                (rows[j + 1]["cls"], rows[j + 1]["t"], rows[j + 1]["o"]) == (rows[i]["cls"], rows[i]["t"], rows[i]["o"]):
            j += 1
        run = rows[i:j + 1]
        decided = {(r["v"], r["number"]) for r in run if r["v"] in BY and r["v"] != "group"}
        if len({n for _, n in decided}) == 1:
            v, n = sorted(decided)[0]
            for r in run:
                if r["v"] == "doubtful":
                    r["v"], r["number"], r["why"] = "group", n, f"same group as the hadith next to it ({v})"
        i = j + 1


def records_of(starts: list[tuple[int, int]], main: list[tuple[int, int]], n_tokens: int) -> dict[int, list[tuple[int, int]]]:
    """number -> [(start, end)] of al-Minhaj's records: every start (in or out of the in-order run),
    ending where the next start of the in-order run is."""
    bounds_ = sorted(p for p, _ in main)
    out = defaultdict(list)
    for p, n in starts:
        j = bisect.bisect_right(bounds_, p)
        out[n].append((p, bounds_[j] if j < len(bounds_) else n_tokens))
    return out


def copy_note(key: str, typed: int | None, vol_page: str | None) -> str:
    """What the app says of the copy's number: Shamela's, and the print's where it was read on the scan."""
    if key in NOT_READ:
        return "Shamela's copy, in a form the app does not read"
    if typed is None:
        return "Shamela's copy gives no number here"
    read = READ.get(key)
    if read and read[0] == vol_page:
        return f"Shamela's copy and the print (p. {read[0]})" if read[1] == str(typed) else "Shamela's copy"
    seen = SCAN.get(key)
    if not seen or seen[0] != vol_page:
        return "Shamela's copy"
    return (f"Shamela's copy and the print (p. {seen[0]})" if seen[1] == typed
            else f"Shamela's copy; the print has {seen[1]} (p. {seen[0]})")


def may_write(old: str | None, new: str, add: bool) -> bool:
    """numbers.csv is written once: over a different file only with add, and only if every row in it
    stays as it is."""
    if old is None or old == new:
        return True
    return add and set(old.splitlines()) <= set(new.splitlines())


# ---------------------------------------------------------------- the check

def numbers(db: Path):
    """Muslim's keys in reading order, the number Shamela's copy has at each (where numbers.csv corrects it,
    the copy's: abd_al_baqi_copy), the OpenITI copy's, sunnah.com's and each hadith's volume:page."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    keys = [k for (k,) in con.execute("SELECT key FROM hadith WHERE collection = ? ORDER BY seq", (C,))]
    typed, copied, sunnah, vol_page = {}, {}, defaultdict(set), {}
    for k, s, v in con.execute("SELECT hadith_key, scheme, value FROM hadith_ref WHERE hadith_key LIKE ? AND scheme IN "
                               "('abd_al_baqi', 'abd_al_baqi_copy', 'abd_al_baqi_fawaz', 'print_vol_page') "
                               "ORDER BY rowid", (C + ":%",)):
        if s == "abd_al_baqi":
            typed.setdefault(k, int(v))
        elif s == "abd_al_baqi_copy":
            copied[k] = int(v) if v.isdigit() else None
        elif s == "print_vol_page":
            vol_page[k] = v
        else:
            sunnah[k].add(int(v.split(".")[0]))
    con.close()
    for k, v in copied.items():
        if v is None:
            typed.pop(k, None)
        else:
            typed[k] = v
    with open(KEYS_CSV, encoding="utf-8", newline="") as f:
        openiti = {r["key"]: int(r["abd_al_baqi"]) for r in csv.DictReader(f)
                   if r["key"].startswith(C + ":") and r["abd_al_baqi"]}
    return keys, typed, openiti, sunnah, vol_page


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true", help="write the corrections to data/text (once)")
    ap.add_argument("--add", action="store_true", help="with --write: add rows, every row already there kept")
    args = ap.parse_args(argv)
    from hc_check import grams, longest_increasing, load_copy
    from hc_download import COPIES_CSV, MANIFEST, read_copies
    from hc_link import first_page_ids, key_grams, page_map, pieces, shortlist_row, text_from
    from hc_place import Placing, copy_tokens, place
    import hadith_db as hdb

    keys, typed, openiti, sunnah, vol_page = numbers(CONTENT_DB)
    order = {k: i for i, k in enumerate(keys)}
    named = set(typed.values()) | set(openiti.values()) | {n for ns in sunnah.values() for n in ns}
    row = next(r for r in read_copies(COPIES_CSV) if r["copy"] == COPY)
    entry = json.loads(MANIFEST.read_text(encoding="utf-8"))["shamela4"]["copies"][COPY]
    lines, _ = load_copy(row, entry)
    folded, flags, pages, starts = copy_tokens(lines)
    gs = grams(folded)
    vp = page_map(row)
    begin = text_from(pages, first_page_ids(vp), shortlist_row(COPY)["numbers_from"])
    starts = [(p, n) for p, n in starts if p >= begin and 0 < n <= MAX_NUMBER]
    in_named = [(p, n) for p, n in starts if n in named]
    main_run = [in_named[j] for j in longest_increasing([n for _, n in in_named])]
    recs = records_of(starts, main_run, len(folded))
    print(f"al-Minhaj: {len(starts)} numbers at a paragraph start, {len(main_run)} in order", flush=True)
    ours = Placing(CONTENT_DB)
    kg = key_grams(ours, C)

    def landing(n: int, k: str) -> tuple[bool, str]:
        """Whether a record of number n lands on hadith k, and the evidence of its best record."""
        i = order[k]
        window = keys[max(0, i - WINDOW): i + WINDOW + 1]
        best = (False, -1.0, f"{n}: no record")
        for s, e in recs.get(n, []):
            span = set(gs[s:max(s, e - 4)])
            share = len(kg[k] & span) / len(kg[k]) if kg[k] else 0.0
            on, last = 0, (-1, -1)
            for ph in pieces(folded, flags, s, e):
                if len(ph) < 2:
                    continue
                a, kk, st, m = place(ph, window, window, ours.folded, order, last)
                if kk and a in ("phrase", "order") and m >= 2:
                    last = (order[kk], st)
                    on += kk == k
            vol, pg = vp.get(pages[min(s, len(pages) - 1)], ("", ""))
            got = (lands(share, on), share, f"{n}@{vol}:{pg} {share:.2f}/{on}")
            if got[:2] > best[:2]:
                best = got
        return best[0], best[2]

    agreed = [typed.get(k) if typed.get(k) is not None and typed.get(k) == openiti.get(k) and
              disputed(typed.get(k), openiti.get(k), sunnah.get(k, set())) is None else None for k in keys]
    in_copy = set(typed.values())
    found = []
    for i, k in enumerate(keys):
        t, o, f = typed.get(k), openiti.get(k), sunnah.get(k, set())
        cls = disputed(t, o, f)
        if cls is None:
            continue
        cands = sorted({x for x in (t, o) if x is not None} | f)
        p, q = bounds(i, agreed)
        fit = {n: fits(n, p, q) for n in cands}
        landed, notes = set(), []
        for n in cands:
            a, note = landing(n, k)
            notes.append(note)
            if a:
                landed.add(n)
        gaps = {n for n in cands if n not in in_copy}
        v, number, why = decide(t, o, f, landed, fit, gaps)
        found.append({"key": k, "place": i, "cls": cls, "t": t, "o": o, "f": f, "order": f"{p}-{q}", "v": v,
                      "number": number, "why": why, "notes": notes})
    same_group(found)
    for r in found:
        if r["key"] in READ:
            r["v"], r["number"], r["why"] = "scan", READ[r["key"]][2], READ[r["key"]][3]
    missing = sorted(set(READ) - {r["key"] for r in found})
    if missing:
        print("read on the scans but not disputed:", missing)
        return 1
    out_rows, fixes, by_verdict = [], [], Counter()
    for r in found:
        k, cls, t, o, v, number = r["key"], r["cls"], r["t"], r["o"], r["v"], r["number"]
        if v in BY and cls not in ("changed", "lost"):
            v, r["why"] = "check", f"both copies have {t}; " + r["why"] + f" gives {number}"
        by_verdict[(cls, v)] += 1
        out_rows.append([k, cls, "" if t is None else t, "" if o is None else o, " ".join(map(str, sorted(r["f"]))),
                         r["order"], v, number or "", r["why"], " | ".join(r["notes"])])
        if (v in BY or v == "scan") and number != t:
            fixes.append({"key": k, "scheme": "abd_al_baqi", "in_copy": NOT_READ.get(k, "none" if t is None else str(t)),
                          "number": str(number), "by": BY[v].format(n=number) if v in BY else r["why"],
                          "copy_note": copy_note(k, t, vol_page.get(k)), "decided_on": DECIDED_ON})
        print(f"  {k}: {cls} shamela {t} openiti {o} sunnah {sorted(r['f'])} order {r['order']} -> {v} {number or ''}",
              flush=True)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["key", "class", "shamela", "openiti", "sunnah_com", "order", "verdict", "number", "why",
                    "minhaj_records"])
        w.writerows(out_rows)
    proposed = REPORTS_DIR / "hadith-number-check-numbers.csv"
    body = ",".join(hdb.NUMBER_COLUMNS) + "\n" + "".join(
        ",".join(csv_cell(r[c]) for c in hdb.NUMBER_COLUMNS) + "\n" for r in fixes)
    proposed.write_text(body, encoding="utf-8")
    md = ["# Muslim's Abd al-Baqi numbers against al-Minhaj (issue 97)", "",
          f"al-Minhaj ({COPY}): {len(starts)} numbers at a paragraph start, {len(main_run)} in order. "
          f"Disputed hadith: {len(out_rows)}; corrections: {len(fixes)}.", "",
          "| Class | Verdict | Hadith |", "|---|---|---:|"] + [
          f"| {c} | {v} | {n} |" for (c, v), n in sorted(by_verdict.items())] + [
          "", f"Rows: {OUT_CSV.relative_to(PROJECT_ROOT).as_posix()}; the corrections: "
          f"{proposed.relative_to(PROJECT_ROOT).as_posix()}"]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("verdicts", {"/".join(k): v for k, v in sorted(by_verdict.items())})
    print(f"corrections {len(fixes)}; wrote {OUT_MD.relative_to(PROJECT_ROOT).as_posix()}, {OUT_CSV.name}, {proposed.name}")
    if args.write:
        old = NUMBERS_CSV.read_text(encoding="utf-8") if NUMBERS_CSV.exists() else None
        if not may_write(old, body, args.add):
            print(f"{NUMBERS_CSV.name} exists and differs" + (" in a row already there" if args.add else "")
                  + ": not written (the user decides).")
            return 1
        if old and old != body:
            print(f"adds {len(set(body.splitlines()) - set(old.splitlines()))} rows; every row already there kept")
        NUMBERS_CSV.write_text(body, encoding="utf-8", newline="")
        print(f"wrote {NUMBERS_CSV.relative_to(PROJECT_ROOT).as_posix()}")
    return 0


def csv_cell(v: str) -> str:
    return f'"{v}"' if any(c in v for c in ',"\n') else v


if __name__ == "__main__":
    sys.exit(main())
