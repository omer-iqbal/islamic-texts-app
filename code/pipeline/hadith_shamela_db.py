"""hadith_shamela_db - the hadith tables' rows of Musnad Ahmad and Sunan al-Darimi (issue 100), copied from
data/text/hadith alone: each copy, tagged (hadith_shamela_tags.py) and read by hadith_shamela_read.py, and the
files beside it that hadith_shamela_links.py decided once (books.csv, chapters.csv, hadith.csv, refs.csv,
isnad.csv). hadith_db.py adds these rows to the seven's; this module never matches or links.

As for the seven's Shamela copies: the words are the copy's, with its vowels (vowels_from 'shamela4'); the
number printed at each hadith is a print_number reference (hadith_shamela_read's notes: as printed, with mim,
printed with the number before it, the dots of Ahmad's appendix, a number Shamela's copy mistypes: the right
one "corrected: ..." and the copy's under print_number_copy); print_vol_page where the hadith starts; the
Sanadset records as sanadset references. No English translation is matched to either.

hadith_editor_note (new; app_bundle copies it to hadith.sqlite): the editor's notes each hadith cites, in the
order it cites them, each once:
- Ahmad: al-Arna'ut's footnotes (page, mark, the footnote whole: one running on to the next page joined by a
  line break), kept as the copy has them (a takhrij session will link their citations later: issue 124). A
  mark with no footnote on its page (the copy's marks there do not run 1, 2, 3: a likely misprint) gives no
  row; hadith_shamela_db's report lists them.
- al-Darimi: Husayn Asad's grading line (no page, no mark); the app says the copy gives only the grading.

hadith_heading_note (new; app_bundle copies it too): the footnotes Ahmad's book and chapter headings cite,
printed raised after the heading with the note at the page's foot (issue 127). The app leaves their marks out of
the contents lists and shows them as footnotes on the hadith page (the user, 2026-12-29).

Checks: the files beside each copy list its books, chapters and hadith, in order, and only those; every isnad
run and reference names a hadith and words it has.
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hadith_copy as hc  # noqa: E402
import hadith_reviewed as hv  # noqa: E402
import hadith_shamela_links as hl  # noqa: E402
import hadith_shamela_read as rd  # noqa: E402
import common  # noqa: E402
import hadith_text as ht  # noqa: E402

TABLE = "hadith_editor_note"
HEADING_TABLE = "hadith_heading_note"   # the footnotes Ahmad's book and chapter headings cite (issue 127)
SCHEMA = """
DROP TABLE IF EXISTS hadith_editor_note;
CREATE TABLE hadith_editor_note (hadith_key TEXT NOT NULL, seq INTEGER NOT NULL,   -- the order the hadith cites them
    page TEXT,                      -- Ahmad: the page "V:P" the footnote starts on; al-Darimi: NULL
    mark TEXT NOT NULL,             -- Ahmad: the footnote's mark ("1", "*"); al-Darimi: ""
    text TEXT NOT NULL,             -- Ahmad: the footnote as the copy has it; al-Darimi: the grading line
    PRIMARY KEY (hadith_key, seq)) WITHOUT ROWID;
DROP TABLE IF EXISTS hadith_heading_note;
CREATE TABLE hadith_heading_note (collection TEXT NOT NULL,
    kind TEXT NOT NULL,             -- 'book' or 'chapter': whose heading cites the footnote
    number INTEGER NOT NULL,        -- its book_no or chapter_no
    seq INTEGER NOT NULL,           -- the order the heading cites them
    page TEXT NOT NULL,             -- the page "V:P" the footnote starts on
    mark TEXT NOT NULL,             -- the footnote's mark as the heading cites it ("1")
    text TEXT NOT NULL,             -- the footnote as the copy has it
    PRIMARY KEY (collection, kind, number, seq)) WITHOUT ROWID;
"""
COLLECTIONS = {
    "musnad-ahmad": {
        "name_en": "Musnad Ahmad",
        "name_ar": "\u0645\u0633\u0646\u062f \u0623\u062d\u0645\u062f",
        "compiler": "Ahmad ibn Muhammad ibn Hanbal", "death_ah": 241,
        "edition": "ed. Shu'ayb al-Arna'ut, 'Adil Murshid and others, supervised by 'Abd Allah al-Turki, "
                   "Mu'assasat al-Risala, Beirut, 1st ed. 1421/2001 (45 vols); digitisation Shamela 4 (book 6193)",
        "numbering": "al-Risala's numbers, as printed (its parts N/k; the editors' appendix to Musnad al-Ansar "
                     "24009/2 to 24009/92); Sanadset's numbers kept as refs",
    },
    "sunan-darimi": {
        "name_en": "Sunan al-Darimi",
        "name_ar": "\u0633\u0646\u0646 \u0627\u0644\u062f\u0627\u0631\u0645\u064a",
        "compiler": "Abu Muhammad 'Abd Allah ibn 'Abd al-Rahman al-Darimi", "death_ah": 255,
        "edition": "ed. Husayn Salim Asad al-Darani, Dar al-Mughni, Riyadh, 1st ed. 1421/2000 (4 vols); "
                   "digitisation Shamela 4 (book 5869)",
        "numbering": "Husayn Asad's numbers, as printed; Sanadset's numbers kept as refs",
    },
}
REPORT = common.REPORTS_DIR / "hadith_shamela_db.md"
TABLES = ("hadith_collection", "hadith_book", "hadith_chapter", "hadith", "hadith_ref", "hadith_word",
          "hadith_narrator", TABLE, HEADING_TABLE)


class DataError(SystemExit):
    """data/text does not hold what the tables need: nothing written."""


def rows(h01, root: Path = ht.HADITH_DIR, st: dict[str, Counter] | None = None,
         missing: list | None = None, odd: list | None = None) -> dict[str, list[tuple]]:
    """Every table's rows for the two collections, from the files under root. st: counts by collection;
    missing: (key, page, mark) of each footnote mark with no footnote; odd: (page, marks) of each page of
    footnotes whose marks do not run 1, 2, 3 ... (hadith_shamela_read.footnotes)."""
    st = st if st is not None else {}
    out: dict[str, list[tuple]] = {t: [] for t in TABLES}
    for coll, cfg in COLLECTIONS.items():
        s = st.setdefault(coll, Counter())
        d = hc.print_dir(coll, root)
        if not (d / "hadith.csv").exists():
            continue
        if hv.files(d):
            raise DataError(f"hadith_shamela_db: {coll}: reviewed texts beside the copy are not read yet.")
        books, chapters, units = rd.read(coll, rd.copy_files(coll, root), rd.read_toc(d), s)
        links = {name: ht.read_csv(d / name, ht.LINKS[name]) for name in hl.NAMES}
        keys = [f"{coll}:{u.n}" for u in units]
        if [r["key"] for r in links["hadith.csv"]] != keys:
            raise DataError(f"hadith_shamela_db: {coll}: hadith.csv does not list the copy's hadith, in order.")
        if [(int(r["chapter_no"]), int(r["book_no"])) for r in links["chapters.csv"]] != \
                [(c.chapter_no, c.book_no) for c in chapters]:
            raise DataError(f"hadith_shamela_db: {coll}: chapters.csv does not list the copy's chapters.")
        if [(int(r["book_no"]), r["number"], r["title"]) for r in links["books.csv"]] != \
                [(b.book_no, b.number or "", b.title) for b in books]:
            raise DataError(f"hadith_shamela_db: {coll}: books.csv does not list the copy's books.")
        hadith = {r["key"]: r for r in links["hadith.csv"]}
        runs: dict[str, list[tuple]] = defaultdict(list)
        for r in links["isnad.csv"]:
            runs[r["key"]].append((int(r["first"]), int(r["last"]), r["part"] or None, int(r["chain"]),
                                   int(r["narrator"])))
        refs: dict[str, list[tuple]] = defaultdict(list)
        for r in links["refs.csv"]:
            refs[r["key"]].append((r["scheme"], r["value"], r["note"] or None))
        for name, k in [("isnad.csv", k) for k in runs] + [("refs.csv", k) for k in refs]:
            if k not in hadith:
                raise DataError(f"hadith_shamela_db: {coll}: {name} names {k}, which the copy does not have.")
        notes = rd.footnotes(d, s, odd) if coll in rd.FOOTNOTES else {}
        grading = rd.gradings(d) if coll not in rd.FOOTNOTES else {}
        out["hadith_collection"].append((coll, cfg["name_en"], cfg["name_ar"], cfg["compiler"], cfg["death_ah"],
                                         cfg["edition"], cfg["numbering"],
                                         d.relative_to(root.parents[2]).as_posix()))
        for u, key in zip(units, keys):
            words = h01.tokens(u.text, coll, key, [], Counter())
            for w in words:
                w.text, w.source = w.core_print, "shamela4"
            for first, last, part, chain, nar in runs.get(key, []):
                if not 1 <= first <= last <= len(words):
                    raise DataError(f"hadith_shamela_db: {key}: isnad.csv names words {first}-{last} of {len(words)}.")
                for w in words[first - 1:last]:
                    w.part, w.chain, w.narrator = part, chain, nar
            text = " ".join((w.pre + w.text + w.post).strip() for w in words)
            vowelled = sum(1 for w in words if h01.has_marks(w.text))
            if int(hadith[key]["book_no"]) != u.book_no:
                raise DataError(f"hadith_shamela_db: {key}: hadith.csv gives book {hadith[key]['book_no']}.")
            out["hadith"].append((key, coll, u.seq, u.book_no, u.chapter_no, u.vol, u.page, text, u.text, len(words),
                                  vowelled, int(hadith[key]["isnad_split"])))
            out["hadith_word"] += [(key, w.pos, w.text, w.core_print, w.pre, w.post, w.source, w.part, w.chain,
                                    w.narrator) for w in words]
            out["hadith_narrator"] += h01.mentions(key, words)
            mine = list(u.refs)
            if u.vol is not None:
                mine.append(("print_vol_page", f"{u.vol}:{u.page}", "where the hadith starts"))
            out["hadith_ref"] += [(key, a, b, c) for a, b, c in mine + refs.get(key, [])]
            seq, done = 0, set()
            for page, mark in u.notes:
                if (page, mark) in done:
                    continue
                done.add((page, mark))
                text_ = grading.get(mark) if not page else notes.get((page, mark))
                if text_ is None:
                    s["footnote marks with no footnote on their page (no row)"] += 1
                    if missing is not None:
                        missing.append((key, page, mark))
                    continue
                seq += 1
                out[TABLE].append((key, seq, page or None, "" if not page else mark, text_))
                s["editor's notes of hadith"] += 1
            s["hadith with no words in the copy"] += not words
        for b in books:
            out["hadith_book"].append((coll, b.book_no, b.number, b.title, None, None))
        for k, c in enumerate(chapters, 1):
            out["hadith_chapter"].append((coll, c.chapter_no, c.book_no, c.number, c.title, " ".join(c.intro),
                                          c.vol, c.page, None, k))
        for kind, cites in [("book", (b.book_no, b.notes)) for b in books] + \
                [("chapter", (c.chapter_no, c.notes)) for c in chapters]:
            no, seq, done = cites[0], 0, set()
            for page, mark in cites[1]:
                if (page, mark) in done:
                    continue
                done.add((page, mark))
                text_ = notes.get((page, mark))
                if text_ is None:
                    s["footnote marks in headings with no footnote on their page (no row)"] += 1
                    if missing is not None:
                        missing.append((f"{coll}:{kind}:{no}", page, mark))
                    continue
                seq += 1
                out[HEADING_TABLE].append((coll, kind, no, seq, page, mark, text_))
                s[f"editor's notes of {kind} headings"] += 1
        cited = {(p, m) for x in (*units, *chapters, *books) for p, m in x.notes if p}
        s["footnotes no hadith or heading cites"] = sum(1 for k in notes if k not in cited)
    return out


def report(st: dict[str, Counter], missing: list, odd: list, path: Path = REPORT) -> None:
    """The counts, and the likely misprints of the copies' footnote marks for the user (keys, pages and
    marks only: no text)."""
    lines = ["# hadith_shamela_db: Musnad Ahmad and Sunan al-Darimi (issue 100)", "",
             "Counts only; pages are the print's volume:page, marks as the copy types them.", ""]
    for coll, s in st.items():
        lines += [f"## {coll}", ""] + [f"- {k}: {v:,}" for k, v in sorted(s.items())] + [""]
    lines += ["## Footnote marks with no footnote on their page (key, page, mark)", ""]
    lines += [f"- {k} {p} ({m})" for k, p, m in missing] + [""]
    lines += ["## Pages whose footnote marks do not run 1, 2, 3 ... (page: the marks in order)", "",
              "A mark typed twice or skipped: a likely misprint of the copy, listed, never fixed.", ""]
    lines += [f"- {p}: {m}" for p, m in odd] + [""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def sources(root: Path = ht.HADITH_DIR) -> list[Path]:
    """The files the rows are copied from (their provenance)."""
    paths: list[Path] = []
    for coll in COLLECTIONS:
        d = hc.print_dir(coll, root)
        if (d / "hadith.csv").exists():
            paths += sorted(d.glob("vol-*.md")) + [d / "toc.csv"] + [d / n for n in hl.NAMES]
    return paths
