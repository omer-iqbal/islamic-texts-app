"""Compare the hadith sources for Sahih al-Bukhari and Sahih Muslim (plan 9.2, step 2).

Usage (from the project root):
    python code/pipeline/hadith_sources_check.py
    python code/pipeline/hadith_sources_check.py --raw data/samples

Reads fawazahmed0/hadith-api (ara-bukhari, ara-muslim, eng-*) and Sanadset 650K
(sanadset.csv) from data/raw/hadith/ and reports, for each collection:

* structure: rows, numbering (range, duplicates, gaps, fractional numbers),
  empty texts;
* vowels: share of words with at least one mark, and marks per letter;
* Sanadset: whether Hadith = Sanad + Matn, and how its numbers line up with
  fawazahmed0's (same number -> same text?);
* agreement: for hadith paired by number, how similar the two texts are
  (letters only, rasm) and, for words whose letters agree, whether the vowels
  agree too.

Output rules: only counts, ratios, numbers and code points are printed or
written. No source text, no book names (Sanadset books are given by their
row index in books.csv order of first appearance).
The report goes to output/reports/hadith_sources_check.md.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arabic import rasm  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORT = PROJECT_ROOT / "output" / "reports" / "hadith_sources_check.md"

# Book titles as they appear in Sanadset's Book column (escaped: no Arabic in code).
SAHIH = "\u0635\u062d\u064a\u062d"                      # sahih
BUKHARI = "\u0627\u0644\u0628\u062e\u0627\u0631\u064a"  # al-bukhari
MUSLIM = "\u0645\u0633\u0644\u0645"                     # muslim

LETTER = range(0x0621, 0x064B)   # hamza .. yeh (base letters)
MARK = range(0x064B, 0x0653)     # fathatan .. sukun
DIGITS = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")


def vowel_stats(texts) -> dict:
    words = voweled = letters = marks = 0
    for t in texts:
        for w in t.split():
            n_l = sum(1 for c in w if ord(c) in LETTER)
            if not n_l:
                continue
            n_m = sum(1 for c in w if ord(c) in MARK)
            words += 1
            letters += n_l
            marks += n_m
            voweled += n_m > 0
    return {"words": words,
            "share_words_with_mark": round(voweled / words, 3) if words else 0,
            "marks_per_letter": round(marks / letters, 3) if letters else 0}


TAG = re.compile(r"</?[A-Za-z_]+>")


def clean(t: str) -> str:
    """Sanadset text without its inline <SANAD>/<MATN>/<NAR>/<IDF> markup."""
    return TAG.sub(" ", t)


def tokens(t: str) -> list[str]:
    return [w for w in clean(t).split() if any(ord(c) in LETTER for c in w)]


def letters(w: str) -> str:
    return "".join(c for c in rasm(w) if ord(c) in LETTER)


def marks_of(w: str) -> str:
    return "".join(c for c in w if ord(c) in MARK)


def compare(a: str, b: str) -> tuple[float, int, int, int]:
    """(rasm similarity of word sequences, words with equal rasm, of which
    both voweled, of which equal vowels)."""
    ta, tb = tokens(a), tokens(b)
    ra, rb = [letters(w) for w in ta], [letters(w) for w in tb]
    sm = difflib.SequenceMatcher(None, ra, rb, autojunk=False)
    same = both = equal = 0
    for i, j, n in sm.get_matching_blocks():
        for k in range(n):
            same += 1
            ma, mb = marks_of(ta[i + k]), marks_of(tb[j + k])
            if ma and mb:
                both += 1
                equal += ma == mb
    return sm.ratio(), same, both, equal


# Words that mark a title as an abridgement, commentary or other derived work.
TITLE_MARKERS = {
    "mukhtasar": "\u0645\u062e\u062a\u0635\u0631",
    "sharh": "\u0634\u0631\u062d",
    "talkhis": "\u062a\u0644\u062e\u064a\u0635",
    "jam_bayn": "\u0627\u0644\u062c\u0645\u0639 \u0628\u064a\u0646",
    "zawaid": "\u0632\u0648\u0627\u0626\u062f",
    "mustakhraj": "\u0645\u0633\u062a\u062e\u0631\u062c",
    "rijal": "\u0631\u062c\u0627\u0644",
    "ibn_hibban": "\u062d\u0628\u0627\u0646",
    "ibn_khuzayma": "\u062e\u0632\u064a\u0645\u0629",
}


def title_info(t: str) -> dict:
    return {"words": len(t.split()), "markers": [k for k, v in TITLE_MARKERS.items() if v in t]}


SHINGLE = 4


def shingles(t: str) -> set[tuple]:
    r = [letters(w) for w in tokens(t)]
    return {tuple(r[i:i + SHINGLE]) for i in range(max(0, len(r) - SHINGLE + 1))}


def align(src_rows: list[tuple[str, str]], target: list[tuple[str, str]]) -> list[tuple[str, str | None, float]]:
    """For each (key, text) in src_rows, the best target key by shared word
    4-grams (letters only), then its sequence similarity."""
    index: dict[tuple, list[int]] = defaultdict(list)
    tsh = []
    for j, (_, t) in enumerate(target):
        s = shingles(t)
        tsh.append(len(s))
        for g in s:
            index[g].append(j)
    out = []
    for k, t in src_rows:
        c = Counter()
        for g in shingles(t):
            lst = index.get(g)
            if lst and len(lst) < 50:  # skip formulaic n-grams shared by many hadith
                c.update(lst)
        if not c:
            out.append((k, None, 0.0))
            continue
        best = max(c.most_common(3), key=lambda jn: compare(t, target[jn[0]][1])[0])[0]
        out.append((k, target[best][0], compare(t, target[best][1])[0]))
    return out


def bucket(r: float) -> str:
    for lim in (0.99, 0.95, 0.9, 0.75, 0.5):
        if r >= lim:
            return f">={lim}"
    return "<0.5"


def num_key(x) -> str:
    return str(x).translate(DIGITS).strip()


def load_fawaz(raw: Path, ed: str) -> list[dict]:
    return json.loads((raw / "hadith" / "fawazahmed0" / f"{ed}.json").read_text(encoding="utf-8"))["hadiths"]


def numbering(nums: list) -> dict:
    c = Counter(nums)
    ints = sorted({int(float(n)) for n in nums if _isnum(n)})
    gaps = (ints[-1] - ints[0] + 1 - len(ints)) if ints else 0
    return {"rows": len(nums), "distinct": len(c), "duplicates": sum(v - 1 for v in c.values() if v > 1),
            "numeric": sum(1 for n in nums if _isnum(n)), "fractional": sum(1 for n in nums if _isnum(n) and not float(n).is_integer()),
            "int_min": ints[0] if ints else None, "int_max": ints[-1] if ints else None, "int_gaps": gaps}


def _isnum(n) -> bool:
    try:
        float(n)
        return True
    except (TypeError, ValueError):
        return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=PROJECT_ROOT / "data" / "raw")
    args = ap.parse_args()
    raw: Path = args.raw
    out: list[str] = ["# Hadith sources check (counts only)", "",
                      f"Raw folder: `{raw.relative_to(PROJECT_ROOT) if raw.is_relative_to(PROJECT_ROOT) else raw}`", ""]

    def emit(line: str = "") -> None:
        print(line)
        out.append(line)

    # ---- fawazahmed0 -----------------------------------------------------
    fawaz = {}
    emit("## fawazahmed0/hadith-api")
    for coll in ("bukhari", "muslim"):
        ar, en = load_fawaz(raw, f"ara-{coll}"), load_fawaz(raw, f"eng-{coll}")
        fawaz[coll] = ar
        emit(f"### {coll}")
        emit(f"- Arabic numbering (hadithnumber): {numbering([h['hadithnumber'] for h in ar])}")
        an = [h.get("arabicnumber") for h in ar]
        emit(f"- arabicnumber present: {sum(a is not None for a in an)}; numbering: {numbering([a for a in an if a is not None])}")
        emit(f"- empty Arabic texts: {sum(1 for h in ar if not h['text'].strip())}; empty English texts: {sum(1 for h in en if not h['text'].strip())}")
        same_nums = [h["hadithnumber"] for h in ar] == [h["hadithnumber"] for h in en]
        emit(f"- English rows: {len(en)}; same hadithnumber sequence as Arabic: {same_nums}")
        emit(f"- Arabic vowels: {vowel_stats(h['text'] for h in ar)}")
        emit("")

    # ---- Sanadset ----------------------------------------------------------
    path = raw / "hadith" / "sanadset" / "sanadset.csv"
    emit("## Sanadset 650K")
    csv.field_size_limit(1 << 30)
    book_order: dict[str, int] = {}
    per_book = Counter()
    rows = defaultdict(list)  # coll -> rows
    header = None
    with path.open(encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        header = next(rd)
        idx = {h: i for i, h in enumerate(header)}
        for r in rd:
            if len(r) != len(header):
                per_book["<bad row>"] += 1
                continue
            b = r[idx["Book"]]
            book_order.setdefault(b, len(book_order))
            per_book[b] += 1
            if SAHIH in b and BUKHARI in b:
                rows[("bukhari", book_order[b])].append(r)
            elif SAHIH in b and MUSLIM in b and BUKHARI not in b:
                rows[("muslim", book_order[b])].append(r)
    emit(f"- columns: {header}")
    emit(f"- rows: {sum(per_book.values())}; books: {len(book_order)}; bad rows: {per_book['<bad row>']}")
    emit(f"- books whose title holds sahih + bukhari / muslim: {[(k[0], k[1], len(v)) for k, v in rows.items()]} (collection, book index, rows)")
    emit("")

    for (coll, bidx), rs in sorted(rows.items()):
        title = next(b for b, i in book_order.items() if i == bidx)
        emit(f"### {coll} (Sanadset book index {bidx})")
        emit(f"- title: {title_info(title)}")
        H, B, N, M, S, L = (idx[k] for k in ("Hadith", "Book", "Num_hadith", "Matn", "Sanad", "Sanad_Length"))
        nums = [num_key(r[N]) for r in rs]
        emit(f"- numbering (Num_hadith): {numbering(nums)}")
        emit(f"- empty Hadith: {sum(1 for r in rs if not r[H].strip())}; empty Matn: {sum(1 for r in rs if not r[M].strip())}; empty/none Sanad: {sum(1 for r in rs if r[S].strip() in ('', '[]', 'No SANAD'))}")
        emit(f"- vowels Hadith: {vowel_stats(clean(r[H]) for r in rs)}")
        tags = Counter(t for r in rs for t in TAG.findall(r[H]))
        emit(f"- inline tags in Hadith: {dict(tags.most_common())}")
        emit(f"- vowels Matn: {vowel_stats(r[M] for r in rs)}")
        sanad_kinds = Counter("list" if r[S].lstrip().startswith("[") else "text" for r in rs)
        emit(f"- Sanad field form: {dict(sanad_kinds)}; Sanad_Length distribution (top): {Counter(r[L] for r in rs).most_common(8)}")
        contains = sum(1 for r in rs if r[M].strip() and "".join(map(letters, tokens(r[M]))) in "".join(map(letters, tokens(r[H]))))
        emit(f"- Matn letters found inside Hadith letters: {contains}/{len(rs)}")

        # pair with fawazahmed0 by number
        fz = {num_key(h["hadithnumber"]): h["text"] for h in fawaz[coll]}
        fz_int = defaultdict(list)
        for h in fawaz[coll]:
            fz_int[int(float(h["hadithnumber"]))].append(h["text"])
        ratios = Counter()
        same = both = equal = paired = 0
        offsets = Counter()
        for r in rs:
            k = r[N]
            t = fz.get(num_key(k))
            if t is None or not t.strip() or not r[H].strip():
                ratios["unpaired"] += 1
                continue
            paired += 1
            ratio, s_, b_, e_ = compare(r[H], t)
            ratios[bucket(ratio)] += 1
            same += s_
            both += b_
            equal += e_
        emit(f"- paired with fawazahmed0 by number: {paired}; rasm similarity of word sequences: {dict(sorted(ratios.items()))}")
        emit(f"- words with equal letters: {same}; both voweled: {both}; same vowels: {equal} ({round(equal / both, 3) if both else 0})")
        # if many pairs are weak, probe a constant offset on a sample
        if ratios.get("<0.5", 0) + ratios.get(">=0.5", 0) > paired * 0.2:
            for r in rs[:: max(1, len(rs) // 200)]:
                try:
                    n = int(float(num_key(r[N])))
                except ValueError:
                    continue
                best = max(range(-40, 41), key=lambda d: max((compare(r[H], t)[0] for t in fz_int.get(n + d, [])), default=0))
                offsets[best] += 1
            emit(f"- weak pairing: best number offset on a 1-in-{max(1, len(rs) // 200)} sample: {offsets.most_common(8)}")

        # content alignment: each Sanadset hadith -> best fawazahmed0 hadith
        if len(rs) > 100:
            target = [(num_key(h["hadithnumber"]), h["text"]) for h in fawaz[coll] if h["text"].strip()]
            res = align([(num_key(r[N]), r[H]) for r in rs], target)
            got = [(k, b, s) for k, b, s in res if b is not None]
            emit(f"- content alignment to fawazahmed0: matched {len(got)}/{len(res)}; similarity {dict(sorted(Counter(bucket(s) for _, _, s in got).items()))}")
            good = [(int(float(k)), float(b)) for k, b, s in got if s >= 0.75]
            mono = sum(1 for (a1, b1), (a2, b2) in zip(good, good[1:]) if b2 >= b1)
            emit(f"- of matches >= 0.75: {len(good)}; in the same order as fawazahmed0: {mono}/{max(1, len(good) - 1)}")
            targets = Counter(b for _, b, s in got if s >= 0.75)
            emit(f"- fawazahmed0 hadith matched (>= 0.75): {len(targets)} distinct of {len(target)}; matched by more than one Sanadset row: {sum(1 for v in targets.values() if v > 1)}")
            # Matn vs fawazahmed0 for the same pairs (is fawazahmed0 isnad+matn too?)
            fzt = dict(target)
            cover = Counter()
            for r, (k, b, s) in zip(rs, res):
                if b is None or s < 0.75:
                    continue
                m, full = "".join(map(letters, tokens(r[M]))), "".join(map(letters, tokens(fzt[b])))
                cover["matn letters inside fawazahmed0 text" if m and m in full else "matn not a substring"] += 1
            emit(f"- {dict(cover)}")
        emit("")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"report: {REPORT.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
