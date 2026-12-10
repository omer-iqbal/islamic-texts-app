"""Compare the printed-edition text (OpenITI / Shamela) with fawazahmed0 and Sanadset
(plan 9.2: an authoritative base text, like KFGQPC for the Quran).

Usage (from the project root):
    python code/pipeline/hadith_print_check.py
    python code/pipeline/hadith_print_check.py --raw data/samples

Print editions (data/raw/hadith/openiti/):
* Bukhari: 0256Bukhari.Sahih.Shamela0001681-ara1 (al-Sultaniyya, Dar Tawq al-Najat
  reprint; hadith start "N - ", numbers as on sunnah.com).
* Muslim: 0261Muslim.Sahih.Shamela0001727-ara1.mARkdown (Abd al-Baqi; each hadith
  starts "### $ N -" (number in its book), then "(N)" = Abd al-Baqi number).

OpenITI texts carry no vowel marks, so the comparison is on letters only.
For each print hadith the script finds the best fawazahmed0 hadith and the best
Sanadset row by content and reports similarity, number agreement, and the most
frequent one-word letter differences as code points.

Output rules: counts, numbers and code points only; no source text.
Report: output/reports/hadith_print_check.md
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arabic import codepoints  # noqa: E402
from common import load_script  # noqa: E402

chk = load_script("hadith_sources_check.py")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORT = PROJECT_ROOT / "output" / "reports" / "hadith_print_check.md"

PRINT = {"bukhari": "0256Bukhari.Sahih.Shamela0001681-ara1",
         "muslim": "0261Muslim.Sahih.Shamela0001727-ara1.mARkdown"}
PAGE = re.compile(r"PageV(\d+)P(\d+)")
MILESTONE = re.compile(r"\bms\d+\b")


def body(path: Path) -> str:
    t = path.read_text(encoding="utf-8")
    i = t.find("#META#Header#End#")
    return t[i + len("#META#Header#End#"):] if i != -1 else t


def pages_index(t: str) -> list[tuple[int, int, int]]:
    """(offset, vol, page): OpenITI puts the page marker at the END of a page.
    Volume-0 markers are placeholders (OpenITI metadata) and are skipped."""
    return [(m.start(), int(m.group(1)), int(m.group(2))) for m in PAGE.finditer(t) if int(m.group(1)) > 0]


def page_at(idx: list[tuple[int, int, int]], pos: int) -> tuple[int, int] | None:
    lo, hi = 0, len(idx)
    while lo < hi:
        mid = (lo + hi) // 2
        if idx[mid][0] < pos:
            lo = mid + 1
        else:
            hi = mid
    return (idx[lo][1], idx[lo][2]) if lo < len(idx) else None


def strip_markup(s: str) -> str:
    s = PAGE.sub(" ", s)
    s = MILESTONE.sub(" ", s)
    # drop section headers inside a unit (book / chapter titles)
    s = "\n".join(l for l in s.split("\n") if not l.startswith("### |"))
    return re.sub(r"[#~|$]", " ", s)


def units_bukhari(t: str) -> list[dict]:
    t = re.sub(r"\n~~", " ", t)
    idx = pages_index(t)
    starts, last = [], 0
    for m in re.finditer(r"(?:(?<=\s)|^)(\d{1,4}) - ", t):
        n = int(m.group(1))
        if last < n <= last + 25:
            starts.append((m.start(), m.end(), n))
            last = n
    out = []
    for k, (s, e, n) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(t)
        out.append({"num": str(n), "overall": n, "page": page_at(idx, s), "text": strip_markup(t[e:end])})
    return out


def units_muslim(t: str) -> list[dict]:
    t = re.sub(r"\n~~", " ", t)
    idx = pages_index(t)
    # "### $ N -", sometimes with a milestone ("### $ N ms12 -") or no number
    heads = list(re.finditer(r"^### \$ *(\d+)?(?: ms\d+)? ?-?", t, flags=re.M))
    out, overall = [], None
    for k, m in enumerate(heads):
        end = heads[k + 1].start() if k + 1 < len(heads) else len(t)
        chunk = t[m.end():end]
        o = re.match(r"\s*#?\s*\((\d+)\)", chunk)
        if o:
            overall = int(o.group(1))
            chunk = chunk[o.end():]
        out.append({"num": m.group(1) or "", "overall": overall if o else None, "carried": overall,
                    "page": page_at(idx, m.start()), "text": strip_markup(chunk)})
    return out


def word_diffs(a: str, b: str, counter: Counter) -> None:
    ta = [chk.letters(w) for w in chk.tokens(a)]
    tb = [chk.letters(w) for w in chk.tokens(b)]
    ta, tb = [w for w in ta if w], [w for w in tb if w]
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
        if tag == "replace" and i2 - i1 == 1 and j2 - j1 == 1:
            counter[(ta[i1], tb[j1])] += 1
        elif tag != "equal":
            counter[(tag, max(i2 - i1, j2 - j1))] += 1


def load_sanadset(raw: Path) -> dict[str, list[tuple[str, str]]]:
    csv.field_size_limit(1 << 30)
    by = {"bukhari": Counter(), "muslim": Counter()}
    rows: dict[str, dict[str, list]] = {"bukhari": {}, "muslim": {}}
    with (raw / "hadith" / "sanadset" / "sanadset.csv").open(encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        h = next(rd)
        H, B, N = h.index("Hadith"), h.index("Book"), h.index("Num_hadith")
        for r in rd:
            b = r[B]
            for c in ("bukhari", "muslim"):
                comp = chk.BUKHARI if c == "bukhari" else chk.MUSLIM
                if chk.SAHIH in b and comp in b and (c == "bukhari" or chk.BUKHARI not in b):
                    by[c][b] += 1
                    rows[c].setdefault(b, []).append((chk.num_key(r[N]), r[H]))
    return {c: rows[c][by[c].most_common(1)[0][0]] if by[c] else [] for c in rows}


def numbering_bukhari(raw: Path, units: list[dict], emit, detail: list[str]) -> None:
    """Pair print hadith N with fawazahmed0 hadith N (sub-numbers joined); then,
    for each number missing from the print, find where fawazahmed0's text for it
    sits in the print: between its neighbours, elsewhere (a repeat), or nowhere."""
    import statistics
    from collections import defaultdict
    fa = chk.load_fawaz(raw, "ara-bukhari")
    by = defaultdict(list)
    for h in fa:
        by[int(float(h["hadithnumber"]))].append(h["text"])
    own = {n: " ".join(x for x in v if x.strip()) for n, v in by.items()}
    sim = Counter()
    low = []
    for u in units:
        n = int(u["num"])
        if not own.get(n):
            sim["fawazahmed0 text empty"] += 1
            continue
        r = chk.compare(u["text"], own[n])[0]
        sim[chk.bucket(r)] += 1
        if r < 0.5:
            low.append(n)
    emit(f"- print hadith N vs fawazahmed0 hadith N: {dict(sorted(sim.items()))}")

    words = [x for x in (chk.letters(y) for y in chk.tokens(" ".join(u["text"] for u in units))) if x]
    pos: dict[tuple, list[int]] = defaultdict(list)
    for i in range(len(words) - 3):
        pos[tuple(words[i:i + 4])].append(i)

    def anchor(n: int):
        r = [x for x in (chk.letters(y) for y in chk.tokens(own.get(n, ""))) if x]
        ps = [pos[g][0] for g in (tuple(r[i:i + 4]) for i in range(len(r) - 3)) if len(pos.get(g, [])) == 1]
        return statistics.median(ps) if ps else None

    anc = {n: anchor(n) for n in range(1, max(by) + 1)}
    seq = [a for n, a in sorted(anc.items()) if a is not None]
    emit(f"- fawazahmed0 hadith placed in the print by their unique word 4-grams: {len(seq)}; order breaks: {sum(1 for a, b in zip(seq, seq[1:]) if b < a)}")
    present = {int(u["num"]) for u in units}
    verdict: dict[str, list[int]] = defaultdict(list)
    for g in range(1, max(by) + 1):
        if g in present:
            continue
        x, a, b = anc.get(g), anc.get(g - 1), anc.get(g + 1)
        if not own.get(g):
            verdict["fawazahmed0 text empty too"].append(g)
        elif x is None:
            verdict["text not found in the print"].append(g)
        elif a is None or b is None:
            verdict["neighbours not placed"].append(g)
        elif a < x < b:
            verdict["text in place, number marker missing"].append(g)
        else:
            verdict["text only elsewhere (repeat?)"].append(g)
    emit(f"- numbers missing from the print: {sum(len(v) for v in verdict.values())}: " + ", ".join(f"{k} {len(v)}" for k, v in verdict.items()))
    detail.append("### Bukhari: numbers missing from the print, by verdict")
    for k, v in verdict.items():
        detail.append(f"- {k} ({len(v)}): {', '.join(map(str, v))}")
    detail.append(f"- print hadith N with similarity < 0.5 to fawazahmed0 N ({len(low)}): {', '.join(map(str, low))}")
    detail.append("")


def numbering_muslim(raw: Path, units: list[dict], emit, detail: list[str]) -> None:
    """Group print hadith and fawazahmed0 hadith by Abd al-Baqi number and compare."""
    from collections import defaultdict
    P, F = defaultdict(list), defaultdict(list)
    for u in units:
        if u["carried"] is not None:
            P[u["carried"]].append(u["text"])
    for h in chk.load_fawaz(raw, "ara-muslim"):
        if h.get("arabicnumber") is not None:
            F[int(float(h["arabicnumber"]))].append(h["text"])
    both = sorted(set(P) & set(F))
    p_only, f_only = sorted(set(P) - set(F)), sorted(set(F) - set(P))
    emit(f"- Abd al-Baqi numbers: print {len(P)}, fawazahmed0 {len(F)}, both {len(both)}, print only {len(p_only)}, fawazahmed0 only {len(f_only)} ({sum(1 for n in f_only if n < 100)} of them below 100)")
    size, grp, low = Counter(), Counter(), []
    for n in both:
        size["same record count" if len(P[n]) == len(F[n]) else "fawazahmed0 more records" if len(F[n]) > len(P[n]) else "print more records"] += 1
        r = chk.compare(" ".join(P[n]), " ".join(F[n]))[0]
        grp[chk.bucket(r)] += 1
        if r < 0.75:
            low.append(n)
    emit(f"- records per number: {dict(size)}")
    emit(f"- similarity per Abd al-Baqi number (all its records joined): {dict(sorted(grp.items()))}")
    detail.append("### Muslim: Abd al-Baqi numbers to check")
    detail.append(f"- similarity < 0.75 ({len(low)}): {', '.join(map(str, low))}")
    detail.append(f"- print only ({len(p_only)}): {', '.join(map(str, p_only))}")
    detail.append(f"- fawazahmed0 only ({len(f_only)}): {', '.join(map(str, f_only))}")
    detail.append("")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=PROJECT_ROOT / "data" / "raw")
    raw = ap.parse_args().raw
    out = ["# Print edition vs fawazahmed0 and Sanadset (counts only)", ""]

    def emit(s: str = "") -> None:
        print(s)
        out.append(s)

    sanad = load_sanadset(raw)
    detail: list[str] = ["## Numbers to check", ""]
    for coll in ("bukhari", "muslim"):
        path = raw / "hadith" / "openiti" / PRINT[coll]
        t = body(path)
        units = units_bukhari(t) if coll == "bukhari" else units_muslim(t)
        emit(f"## {coll}: `{PRINT[coll]}`")
        nums = [int(u["num"]) for u in units if u["num"]]
        emit(f"- hadith units: {len(units)}; empty after markup removal: {sum(1 for u in units if not chk.tokens(u['text']))}")
        if coll == "bukhari":
            emit(f"- numbers: {chk.numbering(nums)}")
        else:
            ov = [u["overall"] for u in units if u["overall"] is not None]
            emit(f"- book-internal numbers: {len(nums)} (books restart at 1: {sum(1 for n in nums if n == 1)}); units without a number: {len(units) - len(nums)}")
            emit(f"- Abd al-Baqi numbers: {chk.numbering(ov)}")
        vols = Counter(u["page"][0] for u in units if u["page"])
        emit(f"- units with a volume/page: {sum(1 for u in units if u['page'])}; volumes: {dict(sorted(vols.items()))}")
        emit(f"- vowel marks in print text: {chk.vowel_stats(u['text'] for u in units)}")
        if coll == "bukhari":
            numbering_bukhari(raw, units, emit, detail)
        else:
            numbering_muslim(raw, units, emit, detail)

        fz_all = chk.load_fawaz(raw, f"ara-{coll}")
        fz = [(chk.num_key(h["hadithnumber"]), h["text"]) for h in fz_all if h["text"].strip()]
        fz_arabic = {chk.num_key(h["hadithnumber"]): h.get("arabicnumber") for h in fz_all}
        src = [(str(i), u["text"]) for i, u in enumerate(units) if chk.tokens(u["text"])]
        ui = {str(i): u for i, u in enumerate(units)}
        fzd, sdd = dict(fz), dict(sanad[coll])
        res_fz = chk.align(src, fz)
        res_sd = chk.align(src, sanad[coll]) if sanad[coll] else [(k, None, 0.0) for k, _ in src]

        for name, res in (("fawazahmed0", res_fz), ("Sanadset", res_sd)):
            got = [(k, b, s) for k, b, s in res if b is not None]
            emit(f"- vs {name}: matched {len(got)}/{len(res)}; similarity {dict(sorted(Counter(chk.bucket(s) for _, _, s in got).items()))}")
            emit(f"  - distinct {name} hadith matched (>= 0.75): {len({b for _, b, s in got if s >= 0.75})}")

        # number agreement with fawazahmed0
        agree = Counter()
        for k, b, s in res_fz:
            if b is None or s < 0.75:
                continue
            u = ui[k]
            if coll == "bukhari":
                agree["same number" if int(float(b)) == int(u["num"]) else "different number"] += 1
            else:
                an = fz_arabic.get(b)
                car = u["carried"]
                if an is None or car is None:
                    agree["no Abd al-Baqi number on one side"] += 1
                else:
                    agree["same Abd al-Baqi number" if int(float(an)) == car else "different Abd al-Baqi number"] += 1
        emit(f"- number agreement with fawazahmed0 (pairs >= 0.75): {dict(agree)}")

        # which digital witness is closer to the print
        closer = Counter()
        for (k, bf, sf), (_, bs, ss) in zip(res_fz, res_sd):
            if max(sf, ss) < 0.75:
                closer["neither >= 0.75"] += 1
            elif abs(sf - ss) < 0.01:
                closer["tie"] += 1
            else:
                closer["fawazahmed0 closer" if sf > ss else "Sanadset closer"] += 1
        emit(f"- closer to the print: {dict(closer)}")

        # word-level letter differences, print -> each witness
        for name, res, d in (("fawazahmed0", res_fz, fzd), ("Sanadset", res_sd, sdd)):
            diffs = Counter()
            words = same = 0
            for k, b, s in res:
                if b is None or s < 0.75:
                    continue
                pa = [w for w in (chk.letters(x) for x in chk.tokens(ui[k]["text"])) if w]
                pb = [w for w in (chk.letters(x) for x in chk.tokens(d[b])) if w]
                sm = difflib.SequenceMatcher(None, pa, pb, autojunk=False)
                words += len(pa)
                same += sum(n for _, _, n in sm.get_matching_blocks())
                word_diffs(ui[k]["text"], d[b], diffs)
            emit(f"- print words found in {name} (letters only): {same}/{words} ({round(same / words, 4) if words else 0})")
            spans = Counter()
            reps = Counter()
            for key, n in diffs.items():
                if key[0] in ("insert", "delete", "replace"):
                    spans[f"{key[0]} {key[1] if key[1] < 5 else '5+'}"] += n
                else:
                    reps[key] += n
            emit(f"  - multi-word / gap differences: {dict(sorted(spans.items()))}")
            emit(f"  - one-word replacements: {sum(reps.values())}; most frequent (print -> {name}):")
            for (a, b), n in reps.most_common(12):
                emit(f"    - {n}: {codepoints(a)} -> {codepoints(b)}")
        emit("")

    out.extend(detail)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"report: {REPORT.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
