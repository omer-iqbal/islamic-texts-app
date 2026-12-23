"""r02 - Taqrib al-Tahdhib: each entry's name forms and facts, read from data/text, written beside it.

For the word-linking research and the later isnad links (code/docs/rijal-isnad-link-plan.md). The
text is not changed: this script reads data/text/rijal/taqrib-al-tahdhib/dar-al-rashid-1406/ (the
records and entries.csv) and writes two lists beside them, once. They are machine-made readings of
Ibn Hajar's wording, to be checked; the stored text stays the authority.

An entry of the Taqrib is one paragraph: the narrator's name (ism, nasab, kunya, nisbas, laqab, where
he settled, whose client he was, other forms "it is also said"), then his grade, his generation
(min al-<tabaqa>), often his death, and last the symbols of the books that cite him. Ibn Hajar spells
hard names out in words ("with fatha ...", "diminutive"); those notes are skipped, not read as names.

names.csv, one row per name form:
    place   the entry's place (entries.csv gives its key: taqrib-al-tahdhib:dar-al-rashid-1406:<place>)
    n       the form's order in the entry
    part    head   the entry's own name, as the entry opens
            alt    another form: after "and it is said", "his name is", "he is"
            ref    an unnumbered entry's own heading (a cross-reference: "Ibn Abi Awfa: he is ...")
    kind    name   the whole name part as printed, up to the grade (once per head, alt and ref)
            ism, nasab ("ibn X", each step), kunya ("Abu X"), nisba (al-...i), laqab (another
            al- word, or after "known as", "nicknamed"), nazil (where he settled), mawla (whose
            client)
    text    the words as printed (spaces between words; brackets and page markers left out)
    match   letters only, no spaces: hadith_narrator.name_match's form, so the two can be compared

facts.csv, one row per numbered entry:
    place, grade (the words between the name and the generation, as printed), tabaqa (1-12),
    tabaqa_text (the phrase as printed), death (from "mat" or "qutil" to the symbols, as printed),
    books (the book symbols, in Buckwalter: x Bukhari, xt Bukhari ta'liq, m Muslim, d Abu Dawud,
    t al-Tirmidhi, s al-Nasa'i, q Ibn Majah, E the six, 4 the four Sunan, and Ibn Hajar's others:
    see code/docs/rijal-sources.md), books_text (the symbols as printed)

A list that already holds different bytes is not overwritten without --replace (the user's yes):
it may have been checked by then.

Usage (from the project root)
    .venv\\Scripts\\python.exe -I code/pipeline/r02_taqrib_names.py [--replace]
Writes names.csv, facts.csv in the edition folder; output/reports/r02_taqrib_names.md, .json
(counts only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arabic import from_buckwalter  # noqa: E402
from common import PROJECT_ROOT, REPORTS_DIR, utf8_console  # noqa: E402
from dict_text import csv_bytes, read_csv, write_files  # noqa: E402
from hadith_sources_check import letters  # noqa: E402
from hc_import import read_records  # noqa: E402
from r01_taqrib_import import FILE, OUT_DIR  # noqa: E402

VERSION = "0.1"
OWN_FILES = re.compile(r"^(names|facts)\.csv$")
NAME_FIELDS = ["place", "n", "part", "kind", "text", "match"]
FACT_FIELDS = ["place", "grade", "tabaqa", "tabaqa_text", "death", "books", "books_text"]


def one(word: str) -> str:
    """An Arabic word from Buckwalter (the code holds no Arabic); | is alef with madda."""
    out = []
    for part in word.split("|"):
        text, unknown = from_buckwalter(part)
        if unknown:
            raise ValueError(f"not Buckwalter: {word!r}")
        out.append(text)
    return "\u0622".join(out)


def ar(*words: str) -> set[str]:
    return {one(w) for w in words}


# Where the name part ends: a grade word, or "min" before a generation (below).
GRADE = ar("vqp", "Sdwq", "mqbwl", "mqbwlp", "mjhwl", "mjhwlp", "DEyf", "DEyfp", "lyn", "mstwr", "mstwrp", "mtrwk",
           "mtrwkp", "SHAby", "SHAbyp", "mthm", "kA*b", "wDAE", "mnkr", "lA", "lh", "fyh", "lys", "rmy", "wrmy", "kvyr",
           "<mAm", "En", "rwY", "m$hwr", "mxDrm", "whw", "wkAn", "kAn", "tAbEy", "$yx", "HAfZ", "fqyh", "yrsl", "AxtlT",
           "tgyr", "tqdm", "tqdmA", "tqdmwA", "y>ty", "y>tyAn", "sy>ty", "wqd", "qd", "ytwhm", "SgyrA", "SAHb", "<lA",
           "mxtlf", "lhA", "kdA")
ALT = ar("wyqAl", "yqAl", "wqyl", "qyl", "Asmh", "wAsmh", "hw", "SwAbh", "wSwAbh", "AsmhA", "wAsmhA")   # another form follows
TABAQA = {one(w): n for w, n in (("Al>wlY", 1), ("AlvAnyp", 2), ("AlvAlvp", 3), ("AlrAbEp", 4), ("AlxAmsp", 5),
                                 ("AlsAdsp", 6), ("AlsAbEp", 7), ("AlvAmnp", 8), ("AltAsEp", 9), ("AlEA$rp", 10),
                                 ("AlHAdyp", 11))}
TEN = one("E$rp")                         # al-hadiya 'ashra = 11, al-thaniya 'ashra = 12
TABAQA_PART = ar("kbAr", "SgAr", ">wsAT", "AwsAT", "Al>wsAT")
MIN = one("mn")
DEATH = ar("mAt", "wmAt", "mAtt", "wmAtt", "qtl", "wqtl", "Astshhd", "wAstshhd", "twfy", "wtwfy")
# Ibn Hajar's book symbols (his preface), and tamyiz ("to tell him apart": in none of the books).
BOOKS = {one(w): w for w in ("x", "xt", "bx", "Ex", "r", "y", "m", "mq", "d", "md", "qd", "xd", "f", "Sd", "l", "kd",
                             "t", "tm", "s", "Es", "kn", "S", "sy", "q", "fq", "E", "tmyyz")}
FOUR = {"4", "\u0664"}
# Spelling notes: one that opens with these words runs on over letter names and positions.
DABT_OPEN = ar("bftH", "bDm", "bksr", "bskwn", "bt$dyd", "btxfyf", "bmhmlp", "bmhmltyn", "bmEjmp", "bmEjmtyn", "bmwHdp",
               "btHtAnyp", "bfwqAnyp", "bAlnwn", "bnwn", "bAlmhmlp", "bAlmEjmp", "bAljym", "bjym", "bAltSgyr", "btqdym",
               "bzAy", "bAlzAy", "brA'", "bAlrA'", "bqAf", "bAlqAf", "bkAf", "bAlfA'", "bfA'", "bAlmvlvp", "bAlmvnAp",
               "bftHtyn", "bDmtyn", "bksrtyn", "bAlftH", "bAlDm", "bAlksr", "bAltxfyf", "bAlt$dyd", "bAlmwHdp", "bAlhA'",
               "bhA'", "bAlyA'", "byA'", "bAlwAw", "bwAw", "bAlEyn", "bEyn", "bAlgyn", "bAlDAd", "bAlSAd", "bSAd",
               "bAlTA'", "bAldAl", "bdAl", "bAl*Al", "bAlsyn", "bAl$yn", "bAlxA'", "bAlHA'", "bAlvA'", "bAltA'",
               "bAlbA'", "bAlmym", "bmym", "bAllAm", "blAm", "bAlkAf", "bAlhmz", "bAlhmzp", "bhmzp", "bAlmd", "bAlqSr",
               "mSgr", "mSgrA", "mSgrp", "mxff", "mxffA", "mvql", "mvqlp", "bAsm", "bAltHtAnyp", "bAlfwqAnyp")
DABT_GO = ar("Almhmlp", "AlmEjmp", "AlmwHdp", "AltHtAnyp", "AlfwqAnyp", "AlrA'", "Almym", "Alnwn", "AllAm", "AlqAf",
             "AlwAw", "AlzAy", "AlhA'", "AlfA'", "Aljym", "AlkAf", "AldAl", "AlTA'", "AlEyn", "Algyn", "AlyA'", "AlbA'",
             "AltA'", "AlvA'", "AlHA'", "AlxA'", "Al*Al", "Alsyn", "Al$yn", "AlSAd", "AlDAd", "AlZA'", "Alhmzp",
             "Almvlvp", "AlmvnAp", "sAknp", "mftwHp", "mkswrp", "mDmwmp", "mhmlp", "mEjmp", "mwHdp", "tHtAnyp",
             "fwqAnyp", "mvlvp", "mvnAp", "xfyfp", "vqylp", "m$ddp", "wskwn", "wftH", "wksr", "wDm", "wt$dyd", "wtxfyf",
             "vm", "bEdhA", "bEdh", ">wlh", "vAnyh", "vAlvh", "|xrh", "w|xrh", "AlmEjmtyn", "Almhmltyn", "Al>wlY",
             "AlvAnyp", "wAlmhmlp", "wAlmEjmp", "wAlmwHdp", "wAlnwn", "wAlrA'", "wAljym", "wAlmym", "wAlqAf",
             "wAlzAy", "wAllAm", "wAlwAw", "wAlhA'", "wAlfA'", "wAlkAf", "wAldAl", "nwn", "zAy", "rA'", "qAf", "jym",
             "mym", "lAm", "mkswrp", "wAlTA'", "wAlEyn", "wAlbA'", "wAltA'", "wAlSAd", "wAlsyn", "wAl$yn",
             "wAltHtAnyp", "wAlfwqAnyp", "wbAlmhmlp", "wbAlmEjmp", "AlHywAn", "w>xrh", "Axrh", ">yDA", "mxffp")
SON = ar("Abn", "bn", "Abnp", "bnt", "wAbn")
FATHER = ar(">bw", ">by", ">bA", ">m", "wbw")
ABD = ar("Ebd")
ALLAH = one("Allh")
BANI = one("bny")
KUNYA_VERB = ar("yknY", "ykny", "knyth", "wknyth")
NAZIL = ar("nzyl", "nzl", "nzylp", "wnzl", "skn", "wskn")
ORIGIN = ar(">Slh", "w>Slh")              # ">Slh mn X": where his family came from
HALIF = ar("Hlyf", "wHlyf")               # an ally of
RELATION = ar(">xw", "w>xw", ">xt", "w>xt", "wAld", "wAldp", "jd", "wjd", "Em", "wEm", "xAl", "zwj", "zwjp",
              "xtn", "wzn", "bwzn", "wwzn")   # "brother of X", "on the pattern of X": X is another name
KIN = ar(">xy", ">xt", "Em", "xAl", "Emp", "xAlp", "jd")   # "ibn akhi X": a name used for him and the like: X is someone else's name
TITLE = ar("qADy", "AlqADy", "<mAm", "Al<mAm", "AlHAfZ", "Alfqyh", "AlzAhd", "AlEAbd", "Almqr}")
MAWLA = ar("mwlY", "mwlAp", "mwlAt", "wmwlY")             # "the client of X"
THEIR_MAWLA = ar("mwlAhm", "mwlAh", "mwlAhA", "mwlAhmA")   # "their client": the tribe named before
LAQAB_WORD = ar("lqbh", "wlqbh", "ylqb", "Almlqb", "AlmErwf", "yErf", "lqb")
KNOWN_BY = ar("ylqb", "Almlqb", "AlmErwf", "yErf")      # "bi-" before the name belongs to the verb
OR = ar(">w")
NOT_NAME = ar("fy", "mn", "En", "ElY", "<lY", "Ahl", "bny", "kmA", "*kr", "qAl", "AlknY", "Asm", "wAsm", "qblh",
              "bEdh", "lh", "SHbp", "SHbth", "brA}yn", "kdA", "byAE")
SKIP_AL = ar("Al|ty", "Al*y", "Alty", "Almtqdm", "AlmErwf", "Almlqb", "Al>kbr", "Al>sgr", "Al>Sgr", "AlmEjmp", "Almhmlp", "AlSHyH", "AlSwAb")
PUNCT = ".,:;()[]{}\"'\u060c\u061b\u061f\u00ab\u00bb!?-"
STRIP = re.compile(r'<page n="[^"<>]*"/>')
HEAD_SPAN = re.compile(r"""^\s*(?:<span data-type=['"]title['"][^>]*>.*?</span>\s*)+""")
TAGS = re.compile(r"<[^>]+>")
BRACKETS = re.compile(r"\[[^\[\]]*\]")
NUMBER = re.compile(r"^\[?[0-9\u0660-\u0669]{1,5}-")


# ---------------------------------------------------------------- reading an entry (tested)

def words_of(text: str) -> list[str]:
    """The entry's words: page markers, the heading tags at its start, other tags, the number, the
    brackets (the other edition's readings and the cross-reference marks) and punctuation left out."""
    t = STRIP.sub("", text)
    t = HEAD_SPAN.sub("", t)
    t = TAGS.sub("", t)
    t = NUMBER.sub("", t.lstrip())
    t = BRACKETS.sub(" ", t)
    return [w.strip(PUNCT) for w in t.split() if w.strip(PUNCT)]


def is_dabt_open(w: str) -> bool:
    return w in DABT_OPEN


def skip_dabt(ws: list[str], i: int) -> int:
    """The index after a spelling note that starts at i."""
    i += 1
    while i < len(ws) and (ws[i] in DABT_GO or ws[i] in DABT_OPEN or (ws[i][:1] == one("w") and ws[i][1:] in DABT_OPEN)):
        i += 1
    return i


def name_end(ws: list[str]) -> int:
    """Where the name part ends: the first grade word, "min" before a generation, a death, or the end.
    A grade word that opens the name or follows "ibn", "Abu", "Abd" is a name (Kathir ibn ...)."""
    for i, w in enumerate(ws):
        named = i == 0 or ws[i - 1] in SON or ws[i - 1] in FATHER or ws[i - 1] in ABD
        if w in GRADE and not named:
            return i
        if w == MIN and i + 1 < len(ws) and (ws[i + 1] in TABAQA or ws[i + 1] in TABAQA_PART):
            return i
        if w in DEATH and not named:
            return i
    return len(ws)


def take_name(ws: list[str], i: int) -> int:
    """The index after one name starting at i: 'Abd X' is two words, 'Abu X' a kunya and its name."""
    if i >= len(ws):
        return i
    if ws[i] in ABD and i + 1 < len(ws):
        return i + 2
    if ws[i] in FATHER and i + 1 < len(ws):
        return take_name(ws, i + 1)
    if i + 1 < len(ws) and ws[i + 1] == ALLAH:          # Ubayd Allah, Hibat Allah
        return i + 2
    return i + 1


def take_person(ws: list[str], i: int) -> int:
    """The index after someone else's name at i: a name or "ibn X", and the "ibn"s that follow it."""
    j = take_name(ws, i + 1) if i < len(ws) and (ws[i] in SON or ws[i] == BANI) else take_name(ws, i)
    while j < len(ws) and ws[j] in SON and j + 1 < len(ws):
        j = take_name(ws, j + 1)
    return j


def is_al(w: str) -> bool:
    return w.startswith(one("Al")) and len(w) > 3


def is_nisba(w: str) -> bool:
    """al-...i(ya), or ...i without al- (Ibn Hajar often writes "Kufi", "Basri"; not ...iya: Mu'awiya)."""
    core = w[2:] if is_al(w) else w
    if not is_al(w):
        return core.endswith(one("y")) and len(core) >= 4
    return (core.endswith(one("y")) or core.endswith(one("yp"))) and len(core) >= 3


def forms(ws: list[str], kind: str = "entry") -> list[tuple[str, str]]:
    """(kind, words) for one stretch of a name: ism, nasab, kunya, nisba, laqab, nazil, asl, mawla, halif.
    The first plain word is the ism, also after a kunya ("Abu Ishaq al-Sabi'i 'Amr ibn ...") and also
    with al- (al-Hasan); in a cross-reference an al- word that opens it and is not followed by "ibn" is
    a laqab (al-A'raj)."""
    out: list[tuple[str, str]] = []
    i, have_ism = 0, False
    while i < len(ws):
        w = ws[i]
        if is_dabt_open(w):
            i = skip_dabt(ws, i)
        elif w in SON and i + 2 < len(ws) and ws[i + 1] in KIN:
            j = take_name(ws, i + 2)
            out.append(("nasab", " ".join(ws[i:j])))
            i = j
        elif w in SON:
            j = take_name(ws, i + 1)
            if j > i + 1:
                out.append(("nasab", " ".join(ws[i:j])))
            i = max(j, i + 1)
        elif w in FATHER:
            j = take_name(ws, i)
            out.append(("kunya", " ".join(ws[i:j])))
            i = j
        elif w in KUNYA_VERB and i + 1 < len(ws) and ws[i + 1] in FATHER:
            j = take_name(ws, i + 1)
            out.append(("kunya", " ".join(ws[i + 1:j])))
            i = j
        elif (w in NAZIL or w in HALIF) and i + 1 < len(ws):
            j = take_name(ws, i + 1)
            out.append(("nazil" if w in NAZIL else "halif", " ".join(ws[i + 1:j])))
            i = j
        elif w in ORIGIN and i + 2 < len(ws) and ws[i + 1] == MIN:
            out.append(("asl", ws[i + 2]))
            i += 3
        elif w in MAWLA:
            j = i + 1
            if j < len(ws) and ws[j] not in GRADE and ws[j] not in MAWLA:
                j = take_person(ws, j)
            if j > i + 1:
                out.append(("mawla", " ".join(ws[i + 1:j])))
            i = j
        elif w in THEIR_MAWLA:
            i += 1
        elif w in RELATION:
            i = take_person(ws, i + 1)
        elif w in LAQAB_WORD and i + 1 < len(ws):
            nxt = ws[i + 1]
            by = nxt[:1] == one("b") and len(nxt) > 2 and (w in KNOWN_BY or nxt[1:3] == one("Al"))
            word = nxt[1:] if by else nxt       # "known as bi-X", "nicknamed bi-X"
            out.append(("laqab", word))
            i += 2
        elif w in TITLE:
            out.append(("laqab", w))
            i += 1
        elif w in OR or w in SKIP_AL or w in DABT_GO or w in NOT_NAME:
            i += 1
        elif is_al(w) and is_nisba(w):
            out.append(("nisba", w))
            i += 1
        elif is_al(w) and (have_ism or i > 0 or (kind == "ref" and not (i + 1 < len(ws) and ws[i + 1] in SON))):
            out.append(("laqab", w))
            i += 1
        elif not have_ism:
            j = take_name(ws, i)
            out.append(("ism", " ".join(ws[i:j])))
            have_ism = True
            i = j
        elif is_nisba(w) and out:
            out.append(("nisba", w))
            i += 1
        else:
            i += 1
    return out


def split_alt(ws: list[str]) -> list[list[str]]:
    """The name part cut where another form starts ("and it is said", "his name is", "he is")."""
    parts, cur = [], []
    for w in ws:
        if w in ALT:
            parts.append(cur)
            cur = []
        else:
            cur.append(w)
    parts.append(cur)
    return parts


def entry_names(ws: list[str], kind: str) -> list[tuple[str, str, str]]:
    """(part, kind, words) for an entry ('entry') or a cross-reference ('ref')."""
    end = name_end(ws)
    pieces = split_alt(ws[:end])
    out = []
    for k, piece in enumerate(pieces):
        if not piece:
            continue
        part = ("ref" if kind == "ref" else "head") if k == 0 else "alt"
        out.append((part, "name", " ".join(piece)))
        out += [(part, f, t) for f, t in forms(piece, kind)]
    return out


def entry_facts(ws: list[str]) -> dict:
    """grade, tabaqa, tabaqa_text, death, books, books_text of a numbered entry."""
    end = name_end(ws)
    tail = len(ws)
    while tail > 0 and (ws[tail - 1] in BOOKS or ws[tail - 1] in FOUR):
        tail -= 1
    books = ws[tail:]
    tab, tab_i, tab_j = "", None, None
    for i in range(end, tail):
        if ws[i] == MIN and i + 1 < tail:
            j = i + 1
            while j < tail and ws[j] in TABAQA_PART:
                j += 1
            if j < tail and ws[j] in TABAQA:
                n = TABAQA[ws[j]]
                k = j + 1
                if n in (2, 11) and k < tail and ws[k] == TEN:
                    n, k = (12 if n == 2 else 11), k + 1
                elif n == 11:
                    n = 11
                tab, tab_i, tab_j = n, i, k
                break
    d_i = next((i for i in range(end, tail) if ws[i] in DEATH), None)
    grade_end = min(x for x in (tab_i, d_i, tail) if x is not None)
    death = " ".join(ws[d_i:tail]) if d_i is not None and (tab_j is None or d_i >= tab_j) else ""
    if d_i is not None and tab_j is not None and d_i < tab_i:
        death = " ".join(ws[d_i:tab_i])
    return {"grade": " ".join(ws[end:grade_end]), "tabaqa": tab,
            "tabaqa_text": " ".join(ws[tab_i:tab_j]) if tab_i is not None else "",
            "death": death, "books": " ".join("4" if b in FOUR else BOOKS[b] for b in books),
            "books_text": " ".join(books)}


# ---------------------------------------------------------------- the run

def build(out_dir: Path, counts: Counter) -> dict[str, bytes]:
    records = dict(read_records((out_dir / FILE).read_text(encoding="utf-8")))
    names, facts = [], []
    for row in read_csv(out_dir / "entries.csv"):
        if row["kind"] not in ("entry", "ref"):
            continue
        ws = words_of(records[row["place"]])
        got = entry_names(ws, row["kind"])
        for n, (part, kind, text) in enumerate(got, 1):
            names.append({"place": row["place"], "n": n, "part": part, "kind": kind, "text": text,
                          "match": "".join(letters(w) for w in text.split())})
            counts[f"forms: {part} {kind}"] += 1
        kinds = {k for p, k, _ in got if p in ("head", "ref")}
        counts[f"{row['kind']}: records"] += 1
        for k in ("ism", "nasab", "kunya", "nisba", "laqab", "nazil", "asl", "mawla", "halif"):
            if k in kinds:
                counts[f"{row['kind']}: with {k}"] += 1
        if any(p == "alt" for p, _, _ in got):
            counts[f"{row['kind']}: with another form"] += 1
        if row["kind"] == "entry":
            f = entry_facts(ws)
            facts.append({"place": row["place"], **f})
            counts["entry: name part ends at a grade or generation"] += name_end(ws) < len(ws)
            counts["entry: with grade"] += bool(f["grade"])
            counts["entry: with tabaqa"] += bool(f["tabaqa"])
            counts["entry: with death"] += bool(f["death"])
            counts["entry: with book symbols"] += bool(f["books"])
            counts["entry: tamyiz (in none of the books)"] += f["books"] == "tmyyz"
    return {"names.csv": csv_bytes(NAME_FIELDS, names), "facts.csv": csv_bytes(FACT_FIELDS, facts)}


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="store_true", help="overwrite different lists (only after the user's yes)")
    args = ap.parse_args(argv)
    counts: Counter = Counter()
    files = build(OUT_DIR, counts)
    status = write_files(OUT_DIR, files, args.replace, OWN_FILES)
    report = REPORTS_DIR / "r02_taqrib_names.md"
    L = [f"# r02 Taqrib al-Tahdhib name forms (v{VERSION})", "",
         f"Folder `{OUT_DIR.relative_to(PROJECT_ROOT).as_posix()}`: names.csv, facts.csv ({status}). Counts only.", ""]
    L += [f"- {k}: {v:,}" for k, v in sorted(counts.items())]
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(L) + "\n", encoding="utf-8")
    report.with_suffix(".json").write_text(json.dumps({"version": VERSION, "status": status, "counts": dict(counts)},
                                                      indent=1) + "\n", encoding="utf-8")
    print(f"names.csv, facts.csv {status}; report {report.relative_to(PROJECT_ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
