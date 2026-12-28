"""hadith_shamela_links - what is decided once for Musnad Ahmad and Sunan al-Darimi (issue 100), written beside
each copy in data/text/hadith/<folder>/<print>/, as h01 wrote the seven's (hadith_text.LINKS):

    books.csv      book_no, number (al-Darimi's kitab number as printed), title (the heading as shown, or the
                   toc.csv entry of a book with no heading), name_en (none: no English source), section (none)
    chapters.csv   chapter_no, book_no
    hadith.csv     key, book_no, isnad_split (0 none, 1 Sanadset's tags, 2 hadith_isnad_split's model alone)
    refs.csv       key, scheme, value, note: the Sanadset records placed on the hadith (scheme sanadset, its
                   Num_hadith: Sanadset's own numbering, Ahmad 1 to 26,985, al-Darimi 1 to 3,406)
    isnad.csv      key, first, last, part, chain, narrator: runs of words (h01.tokens of the shown text,
                   hadith_shamela_read's) in the isnad or matn, their chain and narrator mention

The hadith are read by hadith_shamela_read.py. The isnad as h01 does for the seven: Sanadset's records of the
book (by its exact title), in their number order, placed on the hadith by their words (h01.align_ordered, a
record placed at 0.5 or more), their tags carried to the hadith's words (h01.build_words); the hadith with no
tag and the untagged openings split by the model trained on the tagged ones (h01.split_by_model, which also
joins a narrator's honorific to the isnad); then hadith_copy_tags.quoted_matn (issue 115: words inside a
quotation that the tags gave the isnad are matn; it reads guillemets, which al-Darimi's copy has and Ahmad's,
with straight quotes, has not).

Written once: a different file there stops the run (hadith_text.write_once), unless --replace (the user's yes).
Writes output/reports/hadith_shamela_links.md (counts; no text).

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/hadith_shamela_links.py [--collection musnad-ahmad] [--replace]
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_copy_tags as tags  # noqa: E402
import hadith_shamela_read as rd  # noqa: E402
import hadith_text as ht  # noqa: E402

SCRIPT = "hadith_shamela_links.py"
VERSION = "0.1"
REPORT = common.PROJECT_ROOT / "output" / "reports" / "hadith_shamela_links.md"
# Sanadset's book of each, by its exact title
SANADSET_BOOK = {
    "musnad-ahmad": "\u0645\u0633\u0646\u062f \u0623\u062d\u0645\u062f \u0628\u0646 \u062d\u0646\u0628\u0644",
    "sunan-darimi": "\u0633\u0646\u0646 \u0627\u0644\u062f\u0627\u0631\u0645\u064a",
}
PLACED = 0.5
NAMES = ("books.csv", "chapters.csv", "hadith.csv", "refs.csv", "isnad.csv")


def load_sanadset(raw: Path, colls) -> dict[str, list[tuple[str, str]]]:
    """collection -> [(Sanadset number, tagged text)] of its book, in the number order."""
    csv.field_size_limit(1 << 30)
    by_title = {SANADSET_BOOK[c]: c for c in colls}
    out: dict[str, list[tuple[str, str]]] = {c: [] for c in colls}
    with (raw / "hadith" / "sanadset" / "sanadset.csv").open(encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        h = next(r)
        text, book, num = h.index("Hadith"), h.index("Book"), h.index("Num_hadith")
        for row in r:
            c = by_title.get(row[book])
            if c is not None:
                out[c].append((row[num].translate(rd.hs.DIGITS).strip(), row[text]))
    for c in colls:
        out[c].sort(key=lambda x: (int(x[0]) if x[0].isdigit() else 10 ** 9, x[0]))
    return out


def runs_of(key: str, words: list[tuple]) -> list[tuple]:
    """The runs (first, last, part, chain, narrator) of a hadith's words (rows of hadith_word: part is field 7),
    chain and narrator as strings, as isnad.csv has them; words in no part and no chain left out."""
    out: list[list] = []
    for r in words:
        val = (r[7], str(r[8]), str(r[9]))
        if out and out[-1][1] == r[1] - 1 and tuple(out[-1][2:]) == val:
            out[-1][1] = r[1]
        else:
            out.append([r[1], r[1], *val])
    return [tuple(x) for x in out if (x[2], x[3], x[4]) != (None, "0", "0")]


def decide(coll: str, h01, s_rows: list[tuple[str, str]], root: Path = ht.HADITH_DIR,
           st: Counter | None = None) -> dict[str, list[tuple]]:
    """The rows of each file (NAMES) for one collection."""
    st = st if st is not None else Counter()
    d = hc.print_dir(coll, root)
    books, chapters, units = rd.read(coll, rd.copy_files(coll, root), rd.read_toc(d), Counter())
    res = h01.align_ordered([(str(i), t) for i, (_, t) in enumerate(s_rows)],
                            [(str(i), u.text) for i, u in enumerate(units)])
    sd_of: dict[int, list[int]] = defaultdict(list)
    for n, i, s in res:
        if i is not None and s >= PLACED:
            sd_of[i].append(int(n))
            st["sanadset records placed"] += 1
        else:
            st["sanadset records not placed"] += 1
    rows_hadith: list[tuple] = []
    rows_word: list[tuple] = []
    spans: list[tuple[int, int, int]] = []
    refs: list[tuple] = []
    words_of: dict[str, list] = {}
    for i, u in enumerate(units):
        key = f"{coll}:{u.n}"
        s_tok = [t for n in sd_of.get(i, []) for t in h01.tagged_tokens(s_rows[n][1])]
        words = h01.build_words(u.text, s_tok, [], key, coll, [], Counter())
        words_of[key] = words
        rows_hadith.append((key, coll, u.seq, u.book_no, u.chapter_no, u.vol, u.page, "", u.text, len(words), 0,
                            int(bool(s_tok))))
        spans.append((len(rows_hadith) - 1, len(rows_word), len(rows_word) + len(words)))
        rows_word += [(key, w.pos, w.core_print, w.core_print, w.pre, w.post, "shamela4", w.part, w.chain,
                       w.narrator) for w in words]
        refs += [(key, "sanadset", s_rows[n][0], "") for n in sd_of.get(i, [])]
        st["hadith with a sanadset record"] += bool(s_tok)
    stats: dict[str, Counter] = {coll: Counter()}
    h01.split_by_model(rows_hadith, rows_word, spans, stats)
    st.update(stats[coll])
    isnad: list[tuple] = []
    for hi, a, b in spans:
        key = rows_hadith[hi][0]
        runs = runs_of(key, rows_word[a:b])
        w = words_of[key]
        new = tags.quoted_matn([x.pre for x in w], [x.post for x in w], runs, st)
        st["hadith with words re-marked matn inside a quotation (issue 115)"] += new is not runs
        isnad += [(key, *r) for r in new]
        st["hadith with isnad runs"] += bool(new)
    st["isnad runs"] = len(isnad)
    for name, c in Counter(r[-1] for r in rows_hadith).items():
        st[f"hadith: isnad_split {name}"] = c
    return {
        "books.csv": [(b.book_no, b.number or "", b.title, "", "") for b in books],
        "chapters.csv": [(c.chapter_no, c.book_no) for c in chapters],
        "hadith.csv": [(r[0], r[3], r[11]) for r in rows_hadith],
        "refs.csv": refs,
        "isnad.csv": isnad,
    }


def run(colls, raw: Path = common.RAW_DIR, root: Path = ht.HADITH_DIR, replace: bool = False,
        report: Path | None = REPORT) -> dict[str, Counter]:
    h01 = common.load_script("h01_hadith_import.py")
    sanad = load_sanadset(raw, colls)
    done: dict[str, Counter] = {}
    for coll in colls:
        st: Counter = Counter()
        st["sanadset records of the book"] = len(sanad[coll])
        out = decide(coll, h01, sanad[coll], root, st)
        d = hc.print_dir(coll, root)
        for name in NAMES:
            st[f"data/text: {name} {ht.write_once(d / name, ht.csv_text(ht.LINKS[name], out[name]), replace)}"] += 1
            st[f"rows: {name}"] = len(out[name])
        done[coll] = st
    if report is not None:
        lines = [f"# {SCRIPT} {VERSION}: what is decided once for Musnad Ahmad and Sunan al-Darimi", ""]
        for coll, st in done.items():
            lines += [f"## {coll}", ""] + [f"- {k}: {v:,}" for k, v in sorted(st.items())] + [""]
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("\n".join(lines), encoding="utf-8")
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--collection", action="append", choices=sorted(SANADSET_BOOK), help="default: both")
    ap.add_argument("--replace", action="store_true", help="replace different files (only with the user's yes)")
    a = ap.parse_args()
    for coll, st in run(a.collection or list(SANADSET_BOOK), replace=a.replace).items():
        print(f"## {coll}")
        for k, v in sorted(st.items()):
            print(f"- {k}: {v:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
