"""07 - Link Quran roots to Lane's entries (plan section 5.1, script 07, step 1).

QAC (the Quranic Arabic Corpus) and Lane's Lexicon (Perseus TEI) spell root
keys differently, so an exact key match links only 78% of the Quran's words
that have a root. This script links every QAC root to its Lane entry by
Lane's own spelling rules, tried in this order:

    1 lane_spelling / exact
        Lane writes a non-initial hamza as A^ (QAC: A) and a final weak y as
        Y (QAC: y). That conversion is tried first, then the key as it is,
        then the shortened forms Lane uses for doubled roots: a doubled last
        letter is written once (mnn -> mn) and a reduplicated root by its
        two letters (zlzl -> zl). Every Lane entry under the first key found
        is linked (Lane sometimes has two entries for one key).
    2 weak_variant
        w/y and a final hamza written as a weak letter, or a final weak
        letter dropped (ydy -> yd). Used only when exactly one Lane entry is
        found; more than one is reported, not linked.
    3 bare_root_passage
        No entry, but a passage (headword sub-entry) whose headword is the
        bare root: the source files a few roots inside a neighbouring entry
        (jhl inside jhD). The link points to that passage.

Lane's keys are compared after removing vowel marks the source left in a
few keys (mlA^a) and writing its apostrophe hamza as A^ (mrA').

Reads (content.sqlite, built by 03 and 05)
    root(root_bw, root_ar)                     QAC roots
    word_root(word_key, root, source, ...)     QAC rows only, for word counts
    dict_entry_root(entry_id, root_bw, root_ar, is_quasi)
    dict_segment(id, entry_id, headword_bw)

Checks (any failure: exit code 1, nothing written)
    inputs    all tables present and not empty
    keys      QAC root keys use only Buckwalter consonants
    letters   for rule 1 links, the Arabic letters of the QAC root and of the
              Lane entry's root agree once hamza seats, alif maqsura and
              doubled letters are normalised (an independent check of the
              spelling rules)

Writes
    lane_root_link(root_bw, entry_id, segment_id, rule, lane_key)
        one row per linked (QAC root, Lane entry); segment_id is set only
        for bare_root_passage links

Reports
    output/reports/07_lane_links.md    counts and keys only (no text)

Usage (from the project root, after 03 and 05)
    python code/pipeline/07_lane_links.py
    python code/pipeline/07_lane_links.py --samples
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

SCRIPT = "07_lane_links.py"
VERSION = "1.0"

QAC_CONSONANTS = set("$*ADEHSTZbdfghjklmnqrstvwxyz")
HAMZA_SEATS = re.compile("[\u0621\u0622\u0623\u0624\u0625\u0626\u0627]")  # QAC writes hamza as alif
MARKS = re.compile("[\u064B-\u0652\u0670]")


# ---- spelling rules ---------------------------------------------------------

def lane_key(key: str) -> str:
    """A Lane root key as compared: no vowel marks, apostrophe hamza as A^."""
    return re.sub("[aiuoFNK~]", "", key.replace("'", "A^"))


def converted(root: str) -> str:
    """QAC key in Lane's letters: non-initial hamza A^, final weak y as Y."""
    s = root[0] + "".join("A^" if c == "A" else c for c in root[1:])
    return s[:-1] + "Y" if s.endswith("y") else s


def shortened(root: str) -> str | None:
    """Lane's key for a doubled or reduplicated root, or None."""
    if len(root) == 4 and root[:2] == root[2:]:
        return root[:2]
    if len(root) >= 3 and root[-1] == root[-2]:
        return root[:-1]
    return None


def candidates(root: str) -> list[str]:
    """Keys for rule 1, strongest first."""
    out = [converted(root), root]
    short = shortened(root)
    if short:
        out.append(converted(short))
    return list(dict.fromkeys(out))


def weak_variants(key: str) -> set[str]:
    """Rule 2: w/y swaps, final hamza as a weak letter, final weak letter dropped."""
    out = set()
    if key.endswith("Y"):
        out |= {key[:-1] + "y", key[:-1] + "w", key[:-1]}
    if key.endswith("w"):
        out |= {key[:-1] + "Y", key[:-1]}
    if key.endswith("A^"):
        out |= {key[:-2] + "w", key[:-2] + "Y", key[:-2] + "y"}
    for i, c in enumerate(key[1:-1], 1):
        if c in "wy":
            out.add(key[:i] + ("y" if c == "w" else "w") + key[i + 1:])
    if key.startswith("A"):
        out.add("A^" + key[1:])
    return out - {key}


def letters(root_ar: str) -> str:
    """Arabic root letters for the agreement check."""
    a = MARKS.sub("", root_ar or "")
    a = HAMZA_SEATS.sub("\u0621", a).replace("\u0649", "\u064A")
    if len(a) == 4 and a[:2] == a[2:]:
        a = a[:2]
    if len(a) >= 3 and a[-1] == a[-2]:
        a = a[:-1]
    return a


# ---- linking ----------------------------------------------------------------

@dataclass
class Result:
    links: list[tuple] = field(default_factory=list)        # (root_bw, entry_id, segment_id, rule, lane_key)
    rule_of: dict[str, str] = field(default_factory=dict)   # root -> rule, linked roots only
    ambiguous: dict[str, int] = field(default_factory=dict)  # root -> entries found by rule 2
    unlinked: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)


def link(roots: dict[str, str], lane: dict[str, set[int]], lane_ar: dict[int, set[str]],
         heads: dict[str, set[tuple[int, int]]]) -> Result:
    res = Result()
    bad_keys = sorted(r for r in roots if not r or set(r) - QAC_CONSONANTS)
    if bad_keys:
        res.errors.append(f"keys: {len(bad_keys)} QAC root keys with unexpected characters: {bad_keys[:10]}")
    disagree = []
    for root in sorted(roots):
        key = next((k for k in candidates(root) if k in lane), None)
        if key is not None:
            rule = "exact" if key == root else "lane_spelling"
            for e in sorted(lane[key]):
                res.links.append((root, e, None, rule, key))
            if not any(letters(a) == letters(roots[root]) for e in lane[key] for a in lane_ar[e]):
                disagree.append(root)
            res.rule_of[root] = rule
            continue
        found = {(v, e) for k in candidates(root) for v in weak_variants(k) if v in lane for e in lane[v]}
        entries = {e for _, e in found}
        if len(entries) == 1:
            v, e = found.pop()
            res.links.append((root, e, None, "weak_variant", v))
            res.rule_of[root] = "weak_variant"
            continue
        if entries:
            res.ambiguous[root] = len(entries)
            continue
        passages = {p for k in candidates(root) for p in heads.get(k, ())}
        if passages:
            for e, s in sorted(passages):
                res.links.append((root, e, s, "bare_root_passage", root))
            res.rule_of[root] = "bare_root_passage"
            continue
        res.unlinked.append(root)
    if disagree:
        res.errors.append(f"letters: {len(disagree)} rule-1 links whose Arabic root letters differ: {disagree[:10]}")
    if not res.errors:
        res.checks += ["keys: QAC root keys use only Buckwalter consonants",
                       "letters: every rule-1 link agrees with the Lane entry's Arabic root letters"]
    return res


def load(db: Path):
    con = common.connect(db)
    try:
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        need = ["root", "word_root", "dict_entry_root", "dict_segment"]
        missing = [t for t in need if t not in have]
        if missing:
            return None, f"inputs: missing tables {missing} (run 03 and 05 first)"
        roots = dict(con.execute("SELECT root_bw, root_ar FROM root"))
        words = Counter(dict(con.execute(
            "SELECT root, count(*) FROM word_root WHERE source = 'QAC' GROUP BY root")))
        lane: dict[str, set[int]] = defaultdict(set)
        lane_ar: dict[int, set[str]] = defaultdict(set)
        for e, bw, ar in con.execute("SELECT entry_id, root_bw, root_ar FROM dict_entry_root"):
            lane[lane_key(bw)].add(e)
            lane_ar[e].add(ar)
        heads: dict[str, set[tuple[int, int]]] = defaultdict(set)
        for s, e, hw in con.execute("SELECT id, entry_id, headword_bw FROM dict_segment "
                                    "WHERE headword_bw IS NOT NULL AND headword_bw <> ''"):
            heads[lane_key(hw)].add((e, s))
    finally:
        con.close()
    empty = [n for n, v in (("root", roots), ("word_root (QAC)", words), ("dict_entry_root", lane),
                            ("dict_segment headwords", heads)) if not v]
    if empty:
        return None, f"inputs: empty {empty}"
    used = {r: roots.get(r) for r in words}
    unknown = sorted(r for r, a in used.items() if a is None)
    if unknown:
        return None, f"inputs: word_root uses {len(unknown)} roots missing from root: {unknown[:10]}"
    return (used, words, lane, lane_ar, heads), None


def run(db: Path, reports: Path, partial: bool) -> int:
    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'full'})")
    if not db.exists():
        print(f"  FAIL missing input {db} (run 01, 03 and 05 first)")
        return 1
    data, err = load(db)
    if err:
        print(f"  FAIL {err}\nNothing written.")
        return 1
    roots, words, lane, lane_ar, heads = data
    res = link(roots, lane, lane_ar, heads)
    if res.errors:
        for e in res.errors:
            print(f"  FAIL {e}")
        print("Nothing written.")
        return 1
    source_hash = common.sha256_of(db)
    con = common.connect(db)
    try:
        with con:
            con.executescript("""
                DROP TABLE IF EXISTS lane_root_link;
                CREATE TABLE lane_root_link (
                    root_bw    TEXT NOT NULL,      -- QAC root key
                    entry_id   INTEGER NOT NULL,   -- dict_entry.id
                    segment_id INTEGER,            -- dict_segment.id, bare_root_passage links only
                    rule       TEXT NOT NULL CHECK (rule IN
                               ('exact', 'lane_spelling', 'weak_variant', 'bare_root_passage')),
                    lane_key   TEXT NOT NULL,      -- the Lane key (normalised) that matched
                    PRIMARY KEY (root_bw, entry_id, segment_id));
                CREATE INDEX lane_root_link_root ON lane_root_link(root_bw);
            """)
            con.executemany("INSERT INTO lane_root_link VALUES (?,?,?,?,?)", res.links)
            root = common.PROJECT_ROOT if db.resolve().is_relative_to(common.PROJECT_ROOT) else db.parent
            common.record_provenance(con, ["lane_root_link"], [db], root, SCRIPT, VERSION)
    finally:
        con.close()
    write_report(reports, res, words, source_hash, partial)
    for c in res.checks:
        print(f"  ok   {c}")
    total = sum(words.values())
    for rule, (n_roots, n_words) in sorted(by_rule(res, words).items()):
        print(f"  {rule:22} roots {n_roots:5,d}  words {n_words:6,d}  {100 * n_words / total:5.1f}%")
    print(f"Report: {reports / '07_lane_links.md'}")
    return 0


def by_rule(res: Result, words: Counter) -> dict[str, tuple[int, int]]:
    out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for root, rule in res.rule_of.items():
        out[rule][0] += 1
        out[rule][1] += words[root]
    for root in res.ambiguous:
        out["ambiguous (not linked)"][0] += 1
        out["ambiguous (not linked)"][1] += words[root]
    for root in res.unlinked:
        out["not in Lane"][0] += 1
        out["not in Lane"][1] += words[root]
    return {k: (v[0], v[1]) for k, v in out.items()}


def write_report(reports: Path, res: Result, words: Counter, source_hash: str, partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    total = sum(words.values())
    rows = by_rule(res, words)
    several = Counter(r for r, *_ in res.links)
    lines = [
        "# 07 Lane links (roots)", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run.**" if partial else "Full run."), "",
        "Counts and keys only (Buckwalter keys, no text).", "",
        "## Checks", "", *[f"- passed: {c}" for c in res.checks], "",
        f"## Coverage ({len(words):,} QAC roots, {total:,} words with a root)", "",
        "| Rule | Roots | Words | Share of words |", "| --- | ---: | ---: | ---: |",
        *[f"| {k} | {n:,} | {w:,} | {100 * w / total:.1f}% |" for k, (n, w) in sorted(rows.items())], "",
        f"Roots linked to more than one Lane entry: {sum(1 for v in several.values() if v > 1):,}", "",
        "## Ambiguous (rule 2 found several entries; not linked)", "",
        "| Root | Words | Entries |", "| --- | ---: | ---: |",
        *[f"| `{r}` | {words[r]} | {n} |" for r, n in sorted(res.ambiguous.items(), key=lambda x: -words[x[0]])], "",
        "## Not in this copy of Lane", "",
        "| Root | Words |", "| --- | ---: |",
        *[f"| `{r}` | {words[r]} |" for r in sorted(res.unlinked, key=lambda r: -words[r])], "",
        "## Source", "", "| File | SHA-256 (before this run) |", "| --- | --- |",
        f"| content.sqlite | `{source_hash}` |",
    ]
    (reports / "07_lane_links.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(out / "content.sqlite", out / "reports", partial=True)
    return run(common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
