"""r07 - al-Kashif: each entry's name forms, teachers, students and facts, read from data/text, written beside it.

For the isnad links (code/docs/rijal-isnad-link-plan.md, step 3: teacher and student). The text is not
changed: this script reads data/text/rijal/al-kashif-al-sitta/dar-al-qibla-1413/ (the records and
entries.csv) and writes four lists beside them, once. They are machine-made readings of al-Dhahabi's
wording, to be checked; the stored text stays the authority.

An entry of al-Kashif is one paragraph: the narrator's name, "'an" (from) and some of his teachers,
"wa-'anhu" (and from him) and some of his students, a grade or a critic's words, often his death,
and last the symbols of the books that cite him (in the print they stand above the name). A
companion's entry may say "lahu suhba" (he was a companion) and "'anhu" without "wa".

names.csv, one row per name form, as r02 writes the Taqrib's (r02's rules read the name part):
    place, n, part (head, alt, ref), kind (name, ism, nasab, kunya, nisba, laqab, nazil, asl, mawla,
    halif; and for a cross-reference see: the entry number printed at its end), text, match
teachers.csv, students.csv, one row per person named in the list:
    place, n, text (the words as printed, without the "wa" (and) that joins the person to the list),
    match (letters only, no spaces, as names.csv)
    A list runs from "'an" (teachers) or "wa-'anhu" / "'anhu" (students; "'anha", "'anhuma" for a woman
    or two) to the first word of a remark, grade or death (also "in", "of", "not", and a word before
    "al-hadith"), a number, or the book symbols. "wa-'an" inside a list joins another person. The
    eulogies after the Prophet's or a Companion's name are left out of the reading, and so is an aside
    inside a list ("wa-wa-waththaqahu": and he declared him trustworthy). A person begins at the list's first word and at
    each word that starts with "wa", except after ibn, Abu or 'Abd, and except a name that itself
    starts with the letter waw (Waki', Wahb, Wa'il ...). Words for "and others", "and a group" and the
    like name no one: they are left out and counted.
facts.csv, one row per numbered entry, with r02's columns:
    place, grade (the words after the lists up to the death or the symbols, as printed), tabaqa and
    tabaqa_text (empty: al-Kashif gives no generation), death (from "mat" or "tuwuffiya" to the
    symbols, as printed), books (the symbols in Buckwalter, as r02), books_text (as printed, with
    the words that qualify a symbol, such as "maqrunan")

A list that already holds different bytes is not overwritten without --replace (the user's yes):
it may have been checked by then.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r07_kashif_names.py [--replace]
Writes names.csv, teachers.csv, students.csv, facts.csv in the edition folder; output/reports/
r07_kashif_names.md, .json (counts only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r05_kashif_import as r05  # noqa: E402
from common import PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402
from dict_text import csv_bytes, read_csv, write_files  # noqa: E402
from hadith_sources_check import letters  # noqa: E402
from hc_import import read_records  # noqa: E402
from r02_taqrib_names import (ABD, BOOKS, DEATH, FACT_FIELDS, FATHER, FOUR, GRADE, NAME_FIELDS, PUNCT, SON,  # noqa: E402
                              ar, forms, one)

VERSION = "0.1"
OWN_FILES = re.compile(r"^(names|facts|teachers|students)\.csv$")
PERSON_FIELDS = ["place", "n", "text", "match"]

EN, WEN = one("En"), one("wEn")
STUDENTS = ar("wEnh", "Enh", "wEnhA", "EnhA", "wEnhmA", "EnhmA", "wEnhm", "Enhm")   # and from him, her, them
W = one("w")
HADITH = one("AlHdyv")
# Eulogies after the Prophet's or a Companion's name: left out of the reading ('anhu in one is no list).
EULOGIES = [tuple(one(w) for w in e.split()) for e in ("SlY Allh Elyh wslm", "rDy Allh Enh", "rDy Allh EnhA",
                                                      "rDy Allh EnhmA", "rDy Allh Enhm", "Elyh AlslAm")]
ALT_K = ar("wyqAl", "yqAl", "wqyl", "qyl", "Asmh", "wAsmh", "hw", "whw", "hy", "why", "SwAbh", "wSwAbh", "AsmhA",
           "wAsmhA")
# Words that end a list and the name part: remarks, grades, deaths; also with "wa" before them.
REMARK = ar("vq", "vqh", "vqwh", "vqp", "vbt", "Sdwq", "qAl", "kAn", "qyl", "yqAl", "Ah", "wAh", "hw", "hy", "ld",
            "wld", "mAt", "mAtt", "twfy", "twfY", "qtl", "Astshhd", "DEfh", "DEfwh", "DEf", "DEyf", "DEyfp", "lh",
            "lhA", "qd", "HAfZ", "Hjp", "mjhwl", "mjhwlp", "$yx", "lyn", "mtrwk", "mthm", "kA*b", "fyh",
            "lys", "lA", "AxtlT", "SHAby", "SHAbyp", "SAHb", "yrsl", "rmy", "<mAm", "mstwr", "mqbwl",
            "mtqn", "snp", "wly", "Hdyvh", "Hdv", "rwY", "yrwy", "SAdq", "mHlh", "ElAmp", "jyd", "Edl", "AHtj",
            "mnkr", "*kr", "*krh", "lynh")
# A list also ends at "in", "of", "not", "only", "lived", and at a title (in a name part a title is a laqab).
LIST_END = REMARK | ar("fy", "mn", "lm", "fqT", "EA$", "Al<mAm", "AlHAfZ")
# An aside inside a list, about the person before it ("and he declared him trustworthy"): skipped.
ASIDE = ar("wwvqh", "wwvqwh")
# The first word of an item that names no one: "and several", "and a group", "and others", ...
FILLER = ar("Edp", "jmAEp", "xlq", "gyrh", "gyrhmA", "gyrhm", "gyrhA", "TA}fp", "AlnAs", "Tbqthm", "TbqthmA", "Tbqth",
            "nHwh", "nHwhm", "nHwhmA", ">qrAnh", "jmE", ">mm", "|xrwn", "AxrwN", "jmAEth", "AlkbAr", "kvyr", "kvyrwn",
            "Edth", "bEDhm", "AlSHAbp", "jmAEthm", "AlTbqp", "|xr", "|xrAn")
# Names that themselves start with the letter waw: such a word starts a person and keeps its waw.
W_NAMES = ar("wkyE", "whb", "wA}l", "wASl", "wrqA'", "wrdAn", "wbrp", "wHvy", "wDAH", "wdAEp", "whyb", "wlAd", "wAqd",
             "wAfd", "wvymp", "wqdAn", "wAvlp", "wbr", "wrd", "wlyd")
# Words after a book symbol that qualify it ("coupled with another", "in a follow-up narration").
QUALIFIER = ar("mqrwnA", "tbEA", "mtAbEp", "qrnh", "tElyqA", "fy", "Almqdmp")
PAGE = re.compile(r'<page n="[^"<>]*"/>')


# ---------------------------------------------------------------- reading an entry (tested)

def words_of(text: str) -> list[str]:
    """The record's words: page markers, milestones and JK's markup ('# ', '~~', ' | ') left out, and
    punctuation (JK's quote marks and brackets) around a word."""
    t = PAGE.sub(" ", text)
    t = re.sub(r"\bms\d+\b", " ", t)
    t = t.replace("\n~~", " ")
    t = re.sub(r"^#+ (\|+ )?", "", t, flags=re.M)
    t = re.sub(r" \|(?= |$)", " ", t, flags=re.M)
    return [w.strip(PUNCT) for w in t.split() if w.strip(PUNCT)]


def named(ws: list[str], i: int) -> bool:
    """The word at i follows ibn, Abu or 'Abd: it is part of a name."""
    return i > 0 and (ws[i - 1] in SON or ws[i - 1] in FATHER or ws[i - 1] in ABD)


def is_remark(ws: list[str], i: int, words: set[str] = REMARK) -> bool:
    """A remark, grade or death word (also with 'wa'), a number, or a word before 'al-hadith' (salih al-hadith)."""
    w = ws[i]
    core = w[1:] if w[:1] == W else w
    return (w in words or core in words or (core[:1] == W and core[1:] in words) or w.isdigit()
            or (i + 1 < len(ws) and ws[i + 1] == HADITH))


def ends_name(ws: list[str], i: int) -> bool:
    """The name part ends here: at 'an, wa-'anhu, or a grade, death or remark word that is not part of a
    name (the entry's first word, or a word after ibn, Abu, 'Abd, is a name: Kathir, Salih)."""
    w = ws[i]
    if w in ALT_K:                     # "wa-qila", "huwa": another form of the name follows
        return False
    return w == EN or w in STUDENTS or ((w in GRADE or w in DEATH or is_remark(ws, i)) and not named(ws, i)
                                        and i > 0)


def without_eulogies(ws: list[str]) -> list[str]:
    out, i = [], 0
    while i < len(ws):
        e = next((e for e in EULOGIES if tuple(ws[i:i + len(e)]) == e), None)
        if e:
            i += len(e)
        else:
            out.append(ws[i])
            i += 1
    return out


def book_start(ws: list[str]) -> int:
    """Where the book symbols at the end begin (with the words that qualify one); len(ws) if none."""
    tail = len(ws)
    while tail > 0 and (ws[tail - 1] in BOOKS or ws[tail - 1] in FOUR or ws[tail - 1] in QUALIFIER):
        tail -= 1
    while tail < len(ws) and ws[tail] in QUALIFIER:      # a qualifier needs a symbol before it
        tail += 1
    return tail if any(w in BOOKS or w in FOUR for w in ws[tail:]) else len(ws)


def people(ws: list[str], counts: Counter | None = None) -> list[str]:
    """The persons of one list, each as printed without the 'wa' that joins it; fillers left out."""
    items: list[list[str]] = []
    joined = True
    for i, w in enumerate(ws):
        if w in (EN, WEN):                 # "wa-'an X": X is another person
            joined = True
            continue
        if w in ASIDE:
            if counts is not None:
                counts["asides inside a list (and he declared him trustworthy)"] += 1
            joined = True
            continue
        word, new = w, True
        waw = w[:1] == W and len(w) > 2 and w not in W_NAMES      # "wa-X": and X
        if items and joined:
            word = w[1:] if waw else w
        elif items and named(ws, i):
            new = False
        elif items and waw:
            word = w[1:]
        elif items and w not in W_NAMES:
            new = False
        joined = False
        if new:
            items.append([word])
        else:
            items[-1].append(word)
    out = []
    for item in items:
        if item[0] in FILLER:
            if counts is not None:
                counts["list words that name no one (and others, a group ...)"] += 1
            continue
        out.append(" ".join(item))
    return out


def list_end(ws: list[str], i: int, tail: int, stop: set[str]) -> int:
    while i < tail and ws[i] not in stop and (ws[i] in ASIDE or not (is_remark(ws, i, LIST_END) and not named(ws, i))):
        i += 1
    return i


def read_entry(ws: list[str], counts: Counter | None = None) -> dict:
    """The parts of a numbered entry (its words without the number): name (words), teachers, students
    (persons), grade, death, books_text (words as printed, the eulogies left out)."""
    ws = without_eulogies(ws)
    tail = book_start(ws)
    end = next((i for i in range(tail) if ends_name(ws, i)), tail)
    teachers: list[str] = []
    students: list[str] = []
    i = end
    en = next((k for k in range(end, tail) if ws[k] == EN), None)
    if en is not None:
        j = list_end(ws, en + 1, tail, STUDENTS)
        teachers = people(ws[en + 1:j], counts)
        i = j
    enh = next((k for k in range(i, tail) if ws[k] in STUDENTS), None)
    if enh is not None:
        j = list_end(ws, enh + 1, tail, set())
        students = people(ws[enh + 1:j], counts)
        i = j
    lists_end = max(i, end)
    d = next((k for k in range(lists_end, tail) if ws[k] in DEATH), None)
    return {"name": ws[:end], "teachers": teachers, "students": students,
            "grade": " ".join(ws[lists_end:d if d is not None else tail]),
            "death": " ".join(ws[d:tail]) if d is not None else "", "books_text": " ".join(ws[tail:])}


def books_of(books_text: str) -> str:
    return " ".join("4" if b in FOUR else BOOKS[b] for b in books_text.split() if b in BOOKS or b in FOUR)


def ref_names(ws: list[str]) -> list[tuple[str, str, str]]:
    """(part, kind, words) for a cross-reference: its name up to 'an, a remark or the number, the other
    forms after 'he is', and the number it points to (kind see)."""
    see = ws[-1] if ws and ws[-1].isdigit() else ""
    body = ws[:-1] if see else ws
    end = next((i for i in range(len(body)) if body[i] == EN or body[i] in STUDENTS), len(body))
    out = []
    for k, piece in enumerate(split_alt_k(body[:end])):
        if not piece:
            continue
        part = "ref" if k == 0 else "alt"
        out.append((part, "name", " ".join(piece)))
        out += [(part, f, t) for f, t in forms(piece, "ref")]
    if see:
        out.append(("ref", "see", see))
    return out


def split_alt_k(ws: list[str]) -> list[list[str]]:
    parts, cur = [], []
    for w in ws:
        if w in ALT_K:
            parts.append(cur)
            cur = []
        else:
            cur.append(w)
    parts.append(cur)
    return parts


def entry_names(name: list[str]) -> list[tuple[str, str, str]]:
    out = []
    for k, piece in enumerate(split_alt_k(name)):
        if not piece:
            continue
        part = "head" if k == 0 else "alt"
        out.append((part, "name", " ".join(piece)))
        out += [(part, f, t) for f, t in forms(piece)]
    return out


def match(text: str) -> str:
    return "".join(letters(w) for w in text.split())


# ---------------------------------------------------------------- the run

def build(out_dir: Path, counts: Counter) -> dict[str, bytes]:
    records: dict[str, str] = {}
    for f in sorted(out_dir.glob("vol-*.md")):
        records.update(read_records(f.read_text(encoding="utf-8")))
    names, facts, teachers, students = [], [], [], []
    for row in read_csv(out_dir / "entries.csv"):
        if row["kind"] not in ("entry", "ref"):
            continue
        ws = words_of(records[row["place"]])
        counts[f"{row['kind']}: records"] += 1
        if row["kind"] == "ref":
            got = ref_names(ws)
            counts["ref: with the number it points to"] += any(k == "see" for _, k, _ in got)
        else:
            if ws and ws[0] == row["number"]:
                ws = ws[1:]
            e = read_entry(ws, counts)
            got = entry_names(e["name"])
            for lst, people_ in ((teachers, e["teachers"]), (students, e["students"])):
                for n, text in enumerate(people_, 1):
                    lst.append({"place": row["place"], "n": n, "text": text, "match": match(text)})
            facts.append({"place": row["place"], "grade": e["grade"], "tabaqa": "", "tabaqa_text": "",
                          "death": e["death"], "books": books_of(e["books_text"]), "books_text": e["books_text"]})
            counts["entry: with teachers"] += bool(e["teachers"])
            counts["entry: with students"] += bool(e["students"])
            counts["entry: with grade words"] += bool(e["grade"])
            counts["entry: with death"] += bool(e["death"])
            counts["entry: with book symbols"] += bool(e["books_text"])
            counts["entry: no name part read"] += not e["name"]
        for n, (part, kind, text) in enumerate(got, 1):
            names.append({"place": row["place"], "n": n, "part": part, "kind": kind, "text": text,
                          "match": text if kind == "see" else match(text)})
            counts[f"forms: {part} {kind}"] += 1
    counts["teachers: rows"] = len(teachers)
    counts["students: rows"] = len(students)
    return {"names.csv": csv_bytes(NAME_FIELDS, names), "facts.csv": csv_bytes(FACT_FIELDS, facts),
            "teachers.csv": csv_bytes(PERSON_FIELDS, teachers), "students.csv": csv_bytes(PERSON_FIELDS, students)}


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--replace", action="store_true", help="overwrite lists that differ (only after the user's yes)")
    args = ap.parse_args(argv)
    counts: Counter = Counter()
    files = build(r05.OUT_DIR, counts)
    status = write_files(r05.OUT_DIR, files, args.replace, OWN_FILES)
    report = REPORTS_DIR / "r07_kashif_names.md"
    lines = [f"# r07 al-Kashif: names, teachers, students, facts (v{VERSION})", "",
             f"Folder `{r05.OUT_DIR.relative_to(PROJECT_ROOT).as_posix()}`: {status}. Counts only.", ""]
    lines += [f"- {k}: {v}" for k, v in sorted(counts.items())]
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    report.with_suffix(".json").write_text(json.dumps({"version": VERSION, "status": status,
                                                       "counts": dict(sorted(counts.items()))}, indent=1) + "\n",
                                           encoding="utf-8")
    print(f"al-kashif names: {counts['teachers: rows']} teachers, {counts['students: rows']} students; folder {status}")
    print(f"report: {report.relative_to(PROJECT_ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
