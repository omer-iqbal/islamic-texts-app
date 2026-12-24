"""Link each record of the shortlisted hadith commentaries to our hadith (count-only, no import).

Usage (from the project root, after hc_check.py; a few minutes):
    .venv\\Scripts\\python.exe -I code/pipeline/hc_link.py
    .venv\\Scripts\\python.exe -I code/pipeline/hc_link.py --copy shamela4-1455

A commentary's text for one hadith is one record (decided by the user 2026-12-19): everything
from where the copy starts on that hadith to where it starts on the next. This script finds
those starts and says which of our hadith each record is about, and how sure that is. The
commentary's own text of the hadith may differ from ours; the link holds when the numbering
agrees and the record shows it is about the same hadith.

1. Records start at the copy's paragraph numbers, in the numbering hc_check confirmed for it
   (the longest in-order run). A number that names several hadith (Abd al-Baqi's numbers for
   Muslim) names the group nearest the previous record. A hadith the copy prints in full
   (hc_check's 5-gram test) that no number reaches starts a record of its own, unless it
   follows a number within AFTER_NUMBER words before that number's own hadith is printed:
   then it is evidence against that number. Where the print sets a hadith's text just before
   its number, the record starts at the text.
   A copy whose editors' introduction has numbered lists of its own (Ibn Raslan's: Abu Dawud's
   437 teachers) would take those for hadith: the shortlist's numbers_from ("V:P", the page
   where the author's own text begins) says from where the numbers and the printed hadith count.
   A copy that gives a chapter's hadith first and then the commentary on each (the shortlist's layout
   "apart": Ibn Raslan) has its records from hc_setout.py instead.
2. Evidence in each record, against the hadith it is linked to:
   - the share of the hadith's 5-word sequences found in the record (printed: 0.5 or more);
   - the phrases quoted after "qawluhu" or in brackets and found in the hadith (2 words or
     more; how many of 3 or more), looked up in it and its 5 neighbours as hc_place does;
   - the same for the neighbours, which is evidence of another hadith.
3. Outcome:
   - number_text:       the number names it, and the text agrees (printed, or at least 2
                        phrases found in it, one of them 3 words or more);
   - number_neighbours: the number names it, nothing in the record shows which hadith it
                        is, but the records numbered before and after it are number_text;
   - number:            the number alone;
   - text:              no number of ours: linked by the printed text (works on the Muwatta);
   - conflict:          the number names one hadith, the record's text is another's;
   - weak:              a printed hadith whose record holds too little of it.
   A control repeats the test against the hadith 37 places later: the rate at which the text
   "agrees" by chance.

Writes output/hadith_commentaries/links/<copy>.csv (one row per record: page, the print's
volume and page, the number as printed, our keys, outcome and the evidence counts) and
output/reports/hadith-commentaries-links.{md,json}. Prints counts and ids only, never text.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import multiprocessing as mp
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CONTENT_DB, PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402
from hc_check import (CONTROL_SHIFT, OUT_DIR, PRINTED, WORK_COLLECTIONS, grams, load_copy,  # noqa: E402
                      longest_increasing)
from hc_download import COPIES_CSV, MANIFEST, read_copies  # noqa: E402
from hc_place import (BRACKET_MAX, LEAD, NEIGHBOURS, OPENS, CLOSES, PHRASE_MAX, QAWL, Placing,  # noqa: E402
                      copy_tokens, nearest_group, place, trusted_scheme)

SHORTLIST = PROJECT_ROOT / "data" / "overrides" / "hadith_commentary_shortlist.csv"
LINK_DIR = PROJECT_ROOT / "output" / "hadith_commentaries" / "links"
AFTER_NUMBER = 200         # words after a number in which a printed hadith belongs to that number
PHRASES_MIN = 2            # phrases found in the hadith that show the record is about it,
LONG_PHRASE = 3            # at least one of them this many words or more
RANK = {"number_text": 5, "text": 4, "number_neighbours": 3, "number": 2, "conflict": 1, "weak": 0}


# ---------------------------------------------------------------- deciding (tested)

def agrees(share: float, phrases: int, long_phrases: int) -> bool:
    """The record's text shows it is about this hadith."""
    return share >= PRINTED or (phrases >= PHRASES_MIN and long_phrases >= 1)


def classify(numbered: bool, own: tuple[float, int, int], other: tuple[float, int, int]) -> str:
    """own and other: (share, phrases, phrases of LONG_PHRASE words or more) for the linked
    hadith and for the best of its neighbours."""
    if agrees(*own):
        return "number_text" if numbered else "text"
    if numbered:
        return "conflict" if agrees(*other) else "number"
    return "weak"


def upgrade_between(outcomes: list[str]) -> list[str]:
    """A numbered record with the number alone, between two number_text records, is
    number_neighbours. outcomes: the numbered records' outcomes in reading order."""
    out = list(outcomes)
    for i in range(1, len(out) - 1):
        if out[i] == "number" and outcomes[i - 1] == "number_text" and outcomes[i + 1] == "number_text":
            out[i] = "number_neighbours"
    return out


def best_per_hadith(records: list[dict]) -> dict[str, str]:
    best: dict[str, str] = {}
    for r in records:
        for k in r["keys"]:
            if k not in best or RANK[r["outcome"]] > RANK[best[k]]:
                best[k] = r["outcome"]
    return best


# ---------------------------------------------------------------- records

def key_grams(ours: Placing, c: str) -> dict[str, set[int]]:
    """Each hadith's 5-word sequences, from the same folded words the copy is read with."""
    cache = ours.__dict__.setdefault("_link_grams", {})
    if c not in cache:
        cache[c] = {k: set(grams(ours.folded.get(k, []))) for k in ours.keys[c]}
    return cache[c]


def printed_starts(c: str, gs: list[int], ours: Placing) -> list[tuple[int, str]]:
    """(position, key) for each hadith the copy prints: half its sequences in the copy, and
    the densest stretch of the sequences that only it has."""
    kg = key_grams(ours, c)
    g2k = defaultdict(set)
    for k, s in kg.items():
        for g in s:
            g2k[g].add(k)
    present = set(gs)
    unique_pos = defaultdict(list)
    for i, g in enumerate(gs):
        ks = g2k.get(g)
        if ks and len(ks) == 1:
            unique_pos[next(iter(ks))].append(i)
    out = []
    for k in ours.keys[c]:
        if not kg[k] or len(kg[k] & present) / len(kg[k]) < PRINTED:
            continue
        ps = unique_pos.get(k, [])
        if len(ps) < 3:
            continue
        span = max(2 * len(ours.folded.get(k, [])), 40)
        j = max(range(len(ps)), key=lambda x: bisect.bisect_right(ps, ps[x] + span) - x)
        out.append((ps[j], k))
    return sorted(out)


def move_back(records: list[dict], printed_at: dict[str, int]) -> None:
    """Where the print sets a hadith's text before its number, the record starts at the text:
    when the text is after the previous record's start and after the previous hadith's text.
    records: the numbered records in reading order; printed_at: key -> where its text is."""
    for i in range(1, len(records)):
        r, prev = records[i], records[i - 1]
        qs = [printed_at[k] for k in r["keys"] if k in printed_at]
        if not qs:
            continue
        q = min(qs)
        prev_text = [printed_at[k] for k in prev["keys"] if k in printed_at]
        floor = max([prev["start"]] + [p for p in prev_text if p < r["start"]])
        if floor < q < r["start"]:
            r["start"] = q
            r["text_before_number"] = True


def text_from(token_pages: list, page_ids: dict[str, int], numbers_from: str) -> int:
    """The token the author's text begins at: the first one of the printed page numbers_from ('V:P'), or 0
    when none is given. page_ids: printed page -> the copy's page_id (its first)."""
    if not numbers_from:
        return 0
    if numbers_from not in page_ids:
        raise ValueError(f"numbers_from {numbers_from}: no such page in the copy")
    return token_pages.index(page_ids[numbers_from])


def build_records(c: str, n_tokens: int, gs: list[int], starts, scheme: str | None, ours: Placing,
                  begin: int = 0) -> list[dict]:
    order = {k: i for i, k in enumerate(ours.keys[c])}
    records = []
    table = ours.numbers[c].get(scheme) if scheme else None
    if table:
        named = [(p, n) for p, n in starts if n in table and p >= begin]
        previous = 0
        for j in longest_increasing([n for _, n in named]):
            p, n = named[j]
            keys = nearest_group(table[n], order, previous)
            previous = order[keys[-1]]
            records.append({"start": p, "number": n, "keys": keys, "numbered": True})
    numbered_keys = {k for r in records for k in r["keys"]}
    printed = [(begin + q, k) for q, k in printed_starts(c, gs[begin:], ours)]
    printed_at = {k: q for q, k in printed}
    move_back(records, printed_at)
    record_starts = [r["start"] for r in records]
    near_number = {}
    for q, k in printed:
        if k in numbered_keys:
            continue
        i = bisect.bisect_right(record_starts, q) - 1
        own_first = any(printed_at.get(x, q) < q for x in records[i]["keys"]) if i >= 0 else False
        if i >= 0 and q - records[i]["start"] <= AFTER_NUMBER and not own_first:
            near_number.setdefault(i, k)      # the text right after a number, not its own: evidence
            continue
        records.append({"start": q, "number": None, "keys": [k], "numbered": False})
    for i, k in near_number.items():
        records[i]["printed_after"] = k
    records.sort(key=lambda r: r["start"])
    for i, r in enumerate(records):
        r["end"] = records[i + 1]["start"] if i + 1 < len(records) else n_tokens
    return records


def pieces(folded: list[str], flags, lo: int, hi: int):
    """The quoted phrases between lo and hi: after each "qawluhu", and inside brackets."""
    i = lo
    while i < hi:
        if folded[i] in QAWL:
            j, phrase = i + 1, []
            while j < len(folded) and len(phrase) < PHRASE_MAX and folded[j] not in QAWL:
                phrase.append(folded[j])
                j += 1
            yield phrase[1:] if phrase and phrase[0] in LEAD else phrase
            i = j
        elif flags[i] & OPENS:
            j, phrase = i, []
            while j < len(folded) and len(phrase) < BRACKET_MAX:
                phrase.append(folded[j])
                j += 1
                if flags[j - 1] & CLOSES:
                    break
            yield phrase
            i = max(j, i + 1)
        else:
            i += 1


def evidence(keys: list[str], span: set[int], phrases: list[list[str]], c: str, ours: Placing) -> dict:
    """Share and phrases for the keys, and for the best of their neighbours."""
    all_keys = ours.keys[c]
    order = {k: i for i, k in enumerate(all_keys)}
    kg = key_grams(ours, c)
    lo = max(0, min(order[k] for k in keys) - NEIGHBOURS)
    hi = min(len(all_keys), max(order[k] for k in keys) + NEIGHBOURS + 1)
    window = all_keys[lo:hi]
    share = {k: (len(kg[k] & span) / len(kg[k]) if kg[k] else 0.0) for k in window}
    found, found3 = Counter(), Counter()
    last = (-1, -1)
    for ph in phrases:
        anchor, k, s, m = place(ph, keys, window, ours.folded, order, last)
        if k and anchor in ("phrase", "order") and m >= 2:
            last = (order[k], s)
            found[k] += 1
            found3[k] += m >= LONG_PHRASE
    own = (max(share[k] for k in keys), sum(found[k] for k in keys), sum(found3[k] for k in keys))
    others = [k for k in window if k not in keys]
    best = max(others, key=lambda k: (agrees(share[k], found[k], found3[k]), share[k], found[k]), default=None)
    other = (share[best], found[best], found3[best]) if best else (0.0, 0, 0)
    return {"own": own, "other": other, "other_key": best if best and agrees(*other) else None}


def shifted(keys: list[str], c: str, ours: Placing) -> list[str]:
    all_keys = ours.keys[c]
    order = {k: i for i, k in enumerate(all_keys)}
    return [all_keys[(order[k] + CONTROL_SHIFT) % len(all_keys)] for k in keys]


def link_against(c: str, folded, flags, gs, starts, scheme, ours: Placing, begin: int = 0,
                 records: list[dict] | None = None) -> tuple[dict, list[dict]]:
    """begin: the token the author's text begins at (text_from); nothing before it is a hadith's record.
    records: hc_setout's, for a copy that sets the hadith apart from the commentary: the hadith's text (matn to
    matn_end) counts as evidence with the record."""
    if records is None:
        records = build_records(c, len(folded), gs, starts, scheme, ours, begin)
    control = Counter()
    for r in records:
        span = set(gs[r["start"]:max(r["start"], r["end"] - 4)])
        if r.get("matn") is not None:
            span |= set(gs[r["matn"]:max(r["matn"], r["matn_end"] - 4)])
        phrases = [p for p in pieces(folded, flags, r["start"], r["end"]) if len(p) >= 2]
        ev = evidence(r["keys"], span, phrases, c, ours)
        if r.get("printed_after") and ev["other_key"] is None and not agrees(*ev["own"]):
            ev["other_key"] = r["printed_after"]
            ev["other"] = (PRINTED, 0, 0)
        r.update(ev)
        r["outcome"] = classify(r["numbered"], ev["own"], ev["other"])
        r["phrases"] = len(phrases)
        cev = evidence(shifted(r["keys"], c, ours), span, phrases, c, ours)
        control["records"] += 1
        control["agrees"] += agrees(*cev["own"])
        control["by_print"] += cev["own"][0] >= PRINTED
        r["by"] = "print" if ev["own"][0] >= PRINTED else "phrases" if agrees(*ev["own"]) else ""
    numbered = [r for r in records if r["numbered"]]
    for r, o in zip(numbered, upgrade_between([r["outcome"] for r in numbered])):
        r["outcome"] = o
    best = best_per_hadith(records)
    per_key = Counter(k for r in records for k in r["keys"])
    outcome = Counter(best.values())
    outcome["unlinked"] = len(ours.keys[c]) - len(best)
    kg, present = key_grams(ours, c), set(gs)
    unlinked = [k for k in ours.keys[c] if k not in best]
    outcome["unlinked_printed"] = sum(1 for k in unlinked if kg[k] and len(kg[k] & present) / len(kg[k]) >= PRINTED)
    result = {"hadith": len(ours.keys[c]), "scheme": scheme, "records": len(records),
              "by_record": dict(Counter(r["outcome"] for r in records)),
              "by_hadith": dict(outcome),
              "hadith_in_several_records": sum(1 for v in per_key.values() if v > 1),
              "text_before_number": sum(1 for r in records if r.get("text_before_number")),
              "control": dict(control),
              "agree_by_print": sum(1 for r in records if r["by"] == "print"),
              "agree_by_phrases": sum(1 for r in records if r["by"] == "phrases")}
    return result, records


def page_map(row: dict) -> dict[int, tuple[str, str]]:
    """Shamela page_id -> (volume, page) as printed."""
    if row["source"] != "shamela4":
        return {}
    out = {}
    for x in open(OUT_DIR / f"shamela4/{int(row['ref'])}/pages.jsonl", encoding="utf-8"):
        if x.strip():
            p = json.loads(x)
            out[p["page_id"]] = (str(p.get("part") or ""), str(p.get("page_num") or ""))
    return out


def first_page_ids(vp: dict[int, tuple[str, str]]) -> dict[str, int]:
    """Printed page 'V:P' -> the first page_id of it, from page_map's."""
    out: dict[str, int] = {}
    for pid in sorted(vp):
        out.setdefault(":".join(vp[pid]), pid)
    return out


def shortlist_row(copy: str) -> dict:
    with open(SHORTLIST, encoding="utf-8", newline="") as f:
        return next((r for r in csv.DictReader(f) if r["copy"] == copy), {"numbers_from": "", "layout": ""})


def apart(layout: str, c: str, lines, folded, flags, gs, scheme, ours: Placing, begin: int):
    """hc_setout's (records, matns) for a copy laid out so in the shortlist, else (None, [])."""
    import hc_setout  # it uses this module's tests of a text
    if not layout:
        return None, []
    if layout != hc_setout.APART:
        raise ValueError(f"layout {layout!r} is not known")
    return hc_setout.build(c, lines, folded, flags, gs, scheme, ours, begin)


def link_copy(row: dict, entry: dict, checks: dict, ours: Placing) -> dict:
    lines, _ = load_copy(row, entry)
    folded, flags, pages, starts = copy_tokens(lines)
    gs = grams(folded)
    vp = page_map(row)
    short = shortlist_row(row["copy"])
    begin = text_from(pages, first_page_ids(vp), short["numbers_from"])
    out = {"copy": row["copy"], "work": row["work"], "collection": row["collection"], "collections": {}}
    rows = []
    for c in WORK_COLLECTIONS.get(row["collection"], (row["collection"],)):
        scheme = trusted_scheme((checks.get(row["copy"]) or {}).get(c))
        res, records = link_against(c, folded, flags, gs, starts, scheme, ours, begin,
                                    apart(short["layout"], c, lines, folded, flags, gs, scheme, ours, begin)[0])
        out["collections"][c] = res
        for i, r in enumerate(records, 1):
            pid = pages[min(r["start"], len(pages) - 1)] if pages else ""
            vol, pg = vp.get(pid, ("", ""))
            rows.append([c, i, pid, vol, pg, "" if r["number"] is None else r["number"], " ".join(r["keys"]),
                         r["outcome"], f"{r['own'][0]:.2f}", r["own"][1], r["own"][2], r["other_key"] or "",
                         f"{r['other'][0]:.2f}", r["other"][1], r["phrases"], int(bool(r.get("text_before_number")))])
    return {"result": out, "rows": rows}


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
        d = link_copy(row, entry, _CHECKS, _OURS)
    except Exception as e:  # noqa: BLE001  one bad copy must not stop the others
        return {"copy": row["copy"], "error": repr(e)[:300]}
    LINK_DIR.mkdir(parents=True, exist_ok=True)
    with open(LINK_DIR / f"{row['copy']}.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["collection", "record", "page_id", "vol", "page", "number", "keys", "outcome", "share",
                    "phrases_found", "phrases_found_3", "other_key", "other_share", "other_phrases", "phrases", "text_before_number"])
        w.writerows(d["rows"])
    return d["result"]


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "-"


OUTCOMES = ("number_text", "number_neighbours", "number", "text", "conflict", "weak")


def write_markdown(results: list[dict], path: Path) -> None:
    L = ["# Hadith commentaries: each record linked to our hadith", "",
         "Count-only, written by `code/pipeline/hc_link.py`. A record is the copy's text on one hadith.",
         "*Number and text*: the copy's number names the hadith and the record prints it or quotes at",
         "least 2 of its phrases (one of 3+ words). *Between confirmed*: the number alone, between two",
         "such records. *Number*: the number alone. *Text*: no number of ours, linked by the printed text.",
         "*Conflict*: the number names one hadith, the text is another's. *Control*: the share of records",
         "whose text would agree with the hadith 37 places later (chance). Hadith counts give each hadith",
         "its best record. *Unlinked (printed)*: our hadith in no record; in brackets those whose text the copy",
         "has all the same (most share every word with another hadith, so no record can be told apart).", "",
         "| Rank | Copy | Work | Numbering | Records | Number and text | Between confirmed | Number | Text | "
         "Conflict | Weak | Control | Hadith linked | by number and text | between | number only | by text | "
         "conflict only | Unlinked (of which printed) | In several records |",
         "|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in results:
        if "error" in r:
            L.append(f"| {r.get('rank', '')} | {r['copy']} | error |" + " |" * 17)
            continue
        for c, x in r["collections"].items():
            b, h, ct = x["by_record"], x["by_hadith"], x["control"]
            linked = sum(h.get(o, 0) for o in OUTCOMES if o not in ("conflict", "weak"))
            L.append(
                f"| {r.get('rank', '')} | {r['copy']} | {r['work']} | {x['scheme'] or '-'} | {x['records']:,} | "
                + " | ".join(f"{b.get(o, 0):,}" for o in OUTCOMES)
                + f" | {pct(ct.get('agrees', 0), ct.get('records', 0))} | {linked:,} of {x['hadith']:,} | "
                + " | ".join(f"{h.get(o, 0):,}" for o in ("number_text", "number_neighbours", "number", "text",
                                                          "conflict"))
                + f" | {h.get('unlinked', 0):,} ({h.get('unlinked_printed', 0):,}) | {x['hadith_in_several_records']:,} |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--copy", action="append", help="only these copies")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args(argv)
    checks = {c["copy"]: c.get("collections", {}) for c in
              json.loads((REPORTS_DIR / "hadith-commentaries-check.json").read_text(encoding="utf-8"))["copies"]}
    shortlist = {r["copy"]: r for r in csv.DictReader(open(SHORTLIST, encoding="utf-8"))}
    rows = [r for r in read_copies(COPIES_CSV) if r["copy"] in shortlist and (not args.copy or r["copy"] in args.copy)]
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entries = {**manifest.get("openiti", {}).get("copies", {}), **manifest.get("shamela4", {}).get("copies", {})}
    rows = [r for r in rows if r["copy"] in entries]
    print(f"{len(rows)} copies to link")
    done = []
    with mp.Pool(args.jobs, initializer=_init, initargs=(str(CONTENT_DB), checks)) as pool:
        for r in pool.imap_unordered(_work, [(r, entries[r["copy"]]) for r in rows]):
            r["rank"] = int(shortlist[r["copy"]]["rank"])
            done.append(r)
            if "error" in r:
                print(f"  {r['copy']}: ERROR {r['error'][:160]}", flush=True)
            else:
                print("  " + r["copy"] + ": " + ", ".join(
                    f"{c} records {x['records']} " + " ".join(f"{o} {v}" for o, v in sorted(x["by_record"].items()))
                    for c, x in r["collections"].items()), flush=True)
    done.sort(key=lambda r: r["rank"])
    suffix = "" if not args.copy else "-partial"
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / f"hadith-commentaries-links{suffix}.json").write_text(
        json.dumps({"copies": done}, indent=1, ensure_ascii=True), encoding="utf-8")
    write_markdown(done, REPORTS_DIR / f"hadith-commentaries-links{suffix}.md")
    print(f"wrote {REPORTS_DIR.name}/hadith-commentaries-links{suffix}.md, .json; "
          f"{LINK_DIR.relative_to(PROJECT_ROOT).as_posix()}/<copy>.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
