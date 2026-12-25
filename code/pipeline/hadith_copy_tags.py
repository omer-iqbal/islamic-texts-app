"""hadith_copy_tags - the seven's hadith tags, put in their Shamela 4 copies (the user, 2026-12-25).

The user's decision (omer-Iqbal, 2026-12-25; code/docs/hadith-sources.md, "Decision: Shamela's copies,
backed by the print"): the shown text of the seven is Shamela 4's copy of the print (hadith_copy.py,
data/text/hadith/<collection>/<print>/shamela4/). The tagged OpenITI copy (hadith_text.py) says where
each hadith, chapter title and book title is; this script puts the same tags, in the same order, at the
same words of the Shamela copy, so the keys, chapters, books, references and translations stay as they
are. The tags are hadith_text's: <hadith n="..">, <chapter n="..">, <book n=".." chapter="..">, a line of
their own where a line of the copy starts with the word, else inside the line.

How a tag finds its word: the words of the two copies are lined up (95-100% are the same: the
comparison in hadith-sources.md). A tag goes before the copy's word that the OpenITI word after it lines
up with. Where words around it do not line up, it goes to the first word of a record (a page line of
the copy, which has one record per hadith or title), else of a line, else in proportion; the report
counts each kind.

The copy's text is not changed: hadith_copy.strip_copy() gives it back, and the tags are in the same
order as in the OpenITI copy; else nothing is written. Written once: a copy that holds other tags
stops it (--replace, with the user's yes).

The isnad runs (where each hadith's isnad, matn and each narrator's name is: the OpenITI copy's
isnad.csv) are carried to the copy's words the same way, into isnad.csv beside the copy.
"""
from __future__ import annotations

import argparse
import difflib
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hadith_copy as hc  # noqa: E402
import hadith_text as ht  # noqa: E402

SCRIPT = "hadith_copy_tags.py"
VERSION = "0.2"
SEVEN = tuple(ht.PRINTS)
REPORT = ht.HADITH_DIR.parents[2] / "output" / "reports" / "hadith_copy_tags.md"

# --------------------------------------------------------------------------
# Words: what the two copies are lined up by (letters only, a few spellings made one)
# --------------------------------------------------------------------------

MARKS = "\u064B-\u065F\u0670\u0640"          # vowel marks, superscript alif, tatweel: not compared
LIG = {   # a ligature is the words it stands for (the copies write them either way)
    "\uFD40": "\u0631\u062d\u0645\u0647 \u0627\u0644\u0644\u0647",
    "\uFD41": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647",
    "\uFD42": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647\u0627",
    "\uFD43": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647\u0645",
    "\uFD44": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647\u0645\u0627",
    "\uFD45": "\u0631\u0636\u064a \u0627\u0644\u0644\u0647 \u0639\u0646\u0647\u0646",
    "\uFD47": "\u0639\u0644\u064a\u0647 \u0627\u0644\u0633\u0644\u0627\u0645",
    "\uFD48": "\u0639\u0644\u064a\u0647\u0645 \u0627\u0644\u0633\u0644\u0627\u0645",
    "\uFD49": "\u0639\u0644\u064a\u0647\u0645\u0627 \u0627\u0644\u0633\u0644\u0627\u0645",
    "\uFD4D": "\u0639\u0644\u064a\u0647\u0627 \u0627\u0644\u0633\u0644\u0627\u0645",
    "\uFD4E": "\u062a\u0628\u0627\u0631\u0643 \u0648\u062a\u0639\u0627\u0644\u0649",
    "\uFD4F": "\u0631\u062d\u0645\u0647\u0645 \u0627\u0644\u0644\u0647",
    "\uFDFA": "\u0635\u0644\u0649 \u0627\u0644\u0644\u0647 \u0639\u0644\u064a\u0647 \u0648\u0633\u0644\u0645",
    "\uFDFB": "\u062c\u0644 \u062c\u0644\u0627\u0644\u0647",
    "\uFDFD": "\u0628\u0633\u0645 \u0627\u0644\u0644\u0647 \u0627\u0644\u0631\u062d\u0645\u0646 \u0627\u0644\u0631\u062d\u064a\u0645",
    "\uFDFE": "\u0633\u0628\u062d\u0627\u0646\u0647 \u0648\u062a\u0639\u0627\u0644\u0649",
    "\uFDFF": "\u0639\u0632 \u0648\u062c\u0644",
}
LIGS = "".join(LIG)
# markup, OpenITI's page markers and milestones, Shamela's page turns: no words
SKIP = re.compile(r"<[^<>]*>|\u2997[^\u2998]*\u2998|PageV\d+P\d+|\bms\d+\b")
RUN = re.compile(f"[\u0621-\u063A\u0641-\u064A\u0671\u0660-\u06690-9{MARKS}{LIGS}]+")
PIECE = re.compile(f"[{LIGS}]|[^{LIGS}]+")
STRIP = re.compile(f"[{MARKS}]")
SAME = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0671": "\u0627",
                      "\u0649": "\u064a", "\u0629": "\u0647",
                      **{chr(0x0660 + d): str(d) for d in range(10)}})


def words(line: str) -> list[tuple[str, int]]:
    """The words of a line as compared (no marks; alif, ya and ta marbuta forms made one; digits 0-9),
    each with where it starts in the line. A ligature gives its words, all at its place."""
    clean = SKIP.sub(lambda m: " " * len(m.group()), line)
    out = []
    for m in RUN.finditer(clean):
        for p in PIECE.finditer(m.group()):
            at = m.start() + p.start()
            if p.group() in LIG:
                out += [(w.translate(SAME), at) for w in LIG[p.group()].split()]
            else:
                w = STRIP.sub("", p.group()).translate(SAME)
                if w:
                    out.append((w, at))
    return out


def align(a: list[str], b: list[str], k: int = 6, win: int = 60, g: int = 6) -> list[int | None]:
    """For each word of a, the word of b it lines up with (the same word, in order), or None. Greedy:
    where they differ, the nearest place where k words agree again (within win words), else the anchor
    that skips the fewest words of both: a run of g words found once in the other copy, ahead, with the
    three runs after it in place (text only one copy has, such as an introduction, is skipped)."""
    ia: dict[tuple, list[int]] = defaultdict(list)
    ib: dict[tuple, list[int]] = defaultdict(list)
    for p in range(len(a) - g + 1):
        ia[tuple(a[p:p + g])].append(p)
    for p in range(len(b) - g + 1):
        ib[tuple(b[p:p + g])].append(p)

    def once(x: list[str], at: int, idx: dict, ahead: int) -> int | None:
        hits = idx.get(tuple(x[at:at + g]), ())
        if len(hits) == 1 and hits[0] >= ahead and all(
                idx.get(tuple(x[at + n * g:at + n * g + g]), [None]) == [hits[0] + n * g] for n in (1, 2, 3)):
            return hits[0]
        return None

    m: list[int | None] = [None] * len(a)
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            m[i] = j
            i += 1
            j += 1
            continue
        best = None
        for d in range(1, win):
            for di in range(d + 1):
                dj = d - di
                if i + di + k <= len(a) and j + dj + k <= len(b) and a[i + di:i + di + k] == b[j + dj:j + dj + k]:
                    best = (di, dj)
                    break
            if best:
                break
        if not best:
            for d in range(max(len(a) - i, len(b) - j)):
                if best is not None and d >= best[0] + best[1]:
                    break
                j2 = once(a, i + d, ib, j) if i + d <= len(a) - g else None
                if j2 is not None and (best is None or d + j2 - j < sum(best)):
                    best = (d, j2 - j)
                i2 = once(b, j + d, ia, i) if j + d <= len(b) - g else None
                if i2 is not None and (best is None or i2 - i + d < sum(best)):
                    best = (i2 - i, d)
        if not best:
            break
        i += best[0]
        j += best[1]
    fill_gaps(a, b, m)
    return m


def fill_gaps(a: list[str], b: list[str], m: list[int | None], most: int = 50_000_000) -> None:
    """Between two lined-up words, the words that line up after all (difflib, in runs of 3 or more words, or
    of any length where both gaps are short): what the greedy pass skipped to reach its anchor."""
    pairs = [(-1, -1)] + [(i, j) for i, j in enumerate(m) if j is not None] + [(len(a), len(b))]
    for (i0, j0), (i1, j1) in zip(pairs, pairs[1:]):
        na, nb = i1 - i0 - 1, j1 - j0 - 1
        if na <= 0 or nb <= 0 or na * nb > most:
            continue
        sm = difflib.SequenceMatcher(None, a[i0 + 1:i1], b[j0 + 1:j1], autojunk=False)
        for x, y, size in sm.get_matching_blocks():
            if size >= 3 or (size and na <= 8 and nb <= 8):
                for d in range(size):
                    m[i0 + 1 + x + d] = j0 + 1 + y + d


# --------------------------------------------------------------------------
# The two copies as words and tags
# --------------------------------------------------------------------------

TAG_ANY = re.compile(r"</?(hadith|chapter|book)(\s[^<>]*)?>")


def openiti(text: str) -> tuple[list[str], list[tuple[int, str]]]:
    """The tagged OpenITI copy: its words after the header, and each tag with the word it stands before."""
    body = text.split("#META#Header#End#", 1)[1]
    ws: list[str] = []
    tags: list[tuple[int, str]] = []
    for line in body.split("\n"):
        if ht.TAG_LINE.fullmatch(line):
            tags.append((len(ws), line))
            continue
        at = 0
        for m in ht.TAG_INLINE.finditer(line):
            ws += [w for w, _ in words(line[at:m.start()])]
            tags.append((len(ws), m.group()))
            at = m.end()
        ws += [w for w, _ in words(line[at:])]
    return ws, tags


class Copy:
    """The Shamela copy's volume files as lines, and its words with where each one is."""

    def __init__(self, files: dict[str, str]):
        self.names = sorted(files)
        self.lines = {n: files[n].split("\n") for n in self.names}
        self.words: list[str] = []
        self.where: list[tuple[str, int, int]] = []     # (file, line, offset)
        self.line_start: list[bool] = []                # no word before it on its line but numbers
        self.first_in_line: list[bool] = []             # no word before it on its line
        self.first_in_record: list[bool] = []           # the first word after a page line
        for n in self.names:
            after_page = False
            for li, line in enumerate(self.lines[n]):
                if hc.PAGE_LINE.fullmatch(line):
                    after_page = True
                    continue
                ws = words(line)
                numbers_only = True
                for x, (w, at) in enumerate(ws):
                    self.words.append(w)
                    self.where.append((n, li, at))
                    self.line_start.append(numbers_only)
                    self.first_in_line.append(x == 0)
                    self.first_in_record.append(after_page and x == 0)
                    numbers_only = numbers_only and w.isdigit()
                if ws:
                    after_page = False


# --------------------------------------------------------------------------
# Placing the tags
# --------------------------------------------------------------------------

def targets(tags: list[tuple[int, str]], m: list[int | None], copy: Copy, st: Counter) -> list[int]:
    """For each tag, the copy word it goes before (len(copy.words): after the last). Where the words around
    it do not line up, an opening tag (and what closes just before it) goes just before the copy's words
    for the OpenITI words after it, so text only the copy has goes with what comes before; a tag that
    closes before more words of the OpenITI copy goes just after the copy's words for those before it.
    Then to the nearest first word of a record, else of a line, within the words that do not line up."""
    n_a, n_b = len(m), len(copy.words)
    prev_of = [-1] * (n_a + 1)          # the last lined-up OpenITI word before i
    last = -1
    for i in range(n_a + 1):
        prev_of[i] = last
        if i < n_a and m[i] is not None:
            last = i
    next_of = [n_a] * (n_a + 1)         # the first lined-up OpenITI word at or after i
    nxt = n_a
    for i in range(n_a, -1, -1):
        if i < n_a and m[i] is not None:
            nxt = i
        next_of[i] = nxt
    opens_at = {i for i, t in tags if not t.startswith("</")}
    out = []
    for i, t in tags:
        p, q = prev_of[i], next_of[i]
        pj = m[p] if p >= 0 else -1
        nj = m[q] if q < n_a else n_b
        if nj - pj == 1:
            out.append(nj)
            st["tags: at a word that lines up"] += 1
            continue
        cands = range(pj + 1, nj + 1)
        before, after = i - p - 1, q - i
        lo = min(pj + 1 + before, nj)
        guess = lo if t.startswith("</") and i not in opens_at else max(lo, nj - after)
        rec = [j for j in cands if j < n_b and copy.first_in_record[j]]
        lin = [j for j in cands if j < n_b and copy.first_in_line[j]]
        if rec:
            out.append(min(rec, key=lambda j: abs(j - guess)))
            st["tags: words around differ; at the start of a record"] += 1
        elif lin:
            out.append(min(lin, key=lambda j: abs(j - guess)))
            st["tags: words around differ; at the start of a line"] += 1
        else:
            out.append(guess)
            st["tags: words around differ; just before or after the words"] += 1
    for k in range(1, len(out)):          # the tags stay in their order
        if out[k] < out[k - 1]:
            out[k] = out[k - 1]
            st["tags: moved after the tag before them"] += 1
    return out


def back_over_attached(line: str, at: int) -> int:
    """Where a tag goes before the word at `at`: before what is attached to it (punctuation, markup)."""
    spans = [(x.start(), x.end()) for x in SKIP.finditer(line)]
    while at > 0:
        inside = next((s for s, e in spans if s < at <= e and line[at - 1] == ">"), None)
        if inside is not None:
            at = inside
            continue
        if line[at - 1].isspace() or line[at - 1].isalnum() or unicodedata.category(line[at - 1]) == "Mn":
            break                                   # not over a space or another word
        at -= 1
    return at


def place(copy: Copy, tags: list[tuple[int, str]], where: list[int], st: Counter) -> dict[str, str]:
    """The copy's files with the tags put in."""
    before_line: dict[tuple[str, int], list[str]] = defaultdict(list)   # tag lines before a line
    inline: dict[tuple[str, int], list[tuple[int, str]]] = defaultdict(list)
    at_end: list[str] = []
    used: set[tuple[str, int]] = set()      # lines that have tag lines before them: later tags go inside
    k = 0
    while k < len(tags):
        j = where[k]
        group = [tags[k][1]]
        while k + 1 < len(tags) and where[k + 1] == j:
            k += 1
            group.append(tags[k][1])
        k += 1
        if j >= len(copy.words):
            at_end += group
            continue
        n, li, off = copy.where[j]
        if copy.line_start[j] and (n, li) not in used:
            used.add((n, li))
            opens_from = next((x for x, t in enumerate(group) if not t.startswith("</")), len(group))
            if li > 0 and hc.PAGE_LINE.fullmatch(copy.lines[n][li - 1]) \
                    and all(t.startswith("</") for t in group[:opens_from]):
                # what closes here closes before the record's page line
                before_line[(n, li - 1)] += group[:opens_from]
                before_line[(n, li)] += group[opens_from:]
            else:
                before_line[(n, li)] += group
            st["tag lines"] += len(group)
        else:
            inline[(n, li)].append((back_over_attached(copy.lines[n][li], off), "".join(group)))
            st["tags inside a line"] += len(group)
    out = {}
    for n in copy.names:
        lines = []
        for li, line in enumerate(copy.lines[n]):
            lines += before_line.get((n, li), [])
            for at, t in sorted(inline.get((n, li), []), reverse=True):
                line = line[:at] + t + line[at:]
            lines.append(line)
        out[n] = "\n".join(lines)
    if at_end:
        last = copy.names[-1]
        body = out[last]
        out[last] = body[:-1] + "\n" + "\n".join(at_end) + "\n" if body.endswith("\n") else body + "\n" + "\n".join(at_end)
    return out


# --------------------------------------------------------------------------
# The isnad runs, carried to the copy's words (isnad.csv beside the copy)
# --------------------------------------------------------------------------

def carry_runs(old: list[str], new: list[str], runs: list[tuple]) -> tuple[list[tuple], int]:
    """runs (first, last, part, chain, narrator) on the old words (1-based) put on the new words, by the
    words that line up (difflib): each run's start goes before the new word for the first old word of
    it that lines up, less the old words before that one, as a tag does (targets). The runs of a hadith
    cover its words one after another, so they still do. Returns the runs and how many came out empty."""
    a = [STRIP.sub("", w).translate(SAME) for w in old]
    b = [STRIP.sub("", w).translate(SAME) for w in new]
    m: list[int | None] = [None] * len(a)
    for x, y, size in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for d in range(size):
            m[x + d] = y + d

    def gap(s: int) -> int:
        """the new word (0-based) that the gap before old word s (0-based) stands before"""
        p = next((i for i in range(s - 1, -1, -1) if m[i] is not None), None)
        q = next((i for i in range(s, len(a)) if m[i] is not None), None)
        lo = m[p] + 1 + (s - p - 1) if p is not None else s      # after the new words for the old ones before
        hi = m[q] if q is not None else len(b)                     # the next new word that lines up
        after = (q - s) if q is not None else len(a) - s
        return max(0, min(lo, hi), hi - after)

    out, empty = [], 0
    for first, last, part, chain, nar in runs:
        f, l_ = gap(first - 1) + 1, gap(last)
        if f > l_:
            empty += 1
            continue
        out.append((f, l_, part, chain, nar))
    return out, empty


def carry_isnad(coll: str, h01, root: Path = ht.HADITH_DIR, replace: bool = False) -> Counter:
    """The OpenITI copy's isnad.csv carried to the words of the Shamela copy: isnad.csv beside the copy.
    The words are both copies' hadith text split by h01.tokens, as hadith_db splits them."""
    import hadith_copy_read as hr
    st: Counter = Counter()
    _, _, units = h01.parse_print(coll, ht.print_path(coll, root), Counter())
    place = ht.place_of(coll, h01.keyed_by_number(coll))
    old = {f"{coll}:{place(u)}": u.text for u in units}
    _, _, cunits = hr.read(coll, hr.copy_files(coll, root))
    new = {f"{coll}:{u.n}": u.text for u in cunits}
    runs: dict[str, list[tuple]] = defaultdict(list)
    for r in ht.read_csv(ht.links_dir(coll, root) / "isnad.csv", ht.LINKS["isnad.csv"]):
        runs[r["key"]].append((int(r["first"]), int(r["last"]), r["part"], r["chain"], r["narrator"]))
    rows = []
    for key, rs in runs.items():
        ow = [w.core_print for w in h01.tokens(old[key], coll, key, [], Counter())]
        nw = [w.core_print for w in h01.tokens(new[key], coll, key, [], Counter())]
        got, empty = carry_runs(ow, nw, rs)
        st["isnad runs"] += len(rs)
        st["isnad runs with no word in the copy (left out)"] += empty
        st["hadith with isnad runs"] += 1
        rows += [(key, *r) for r in got]
    out = hc.print_dir(coll, root) / "isnad.csv"
    st["isnad.csv: " + ht.write_once(out, ht.csv_text(ht.LINKS["isnad.csv"], rows), replace)] += 1
    return st


class TagError(SystemExit):
    """The tags could not be put in without changing the copy, or not in the OpenITI copy's order."""


def tag_copy(openiti_text: str, files: dict[str, str], st: Counter) -> dict[str, str]:
    """The volume files of the copy with the OpenITI copy's tags put in; checked."""
    if any(TAG_ANY.search(t) for t in files.values()):
        raise TagError("hadith_copy_tags: the copy already holds tags; it is read as it is.")
    a, tags = openiti(openiti_text)
    copy = Copy(files)
    m = align(a, copy.words)
    st["OpenITI words"] += len(a)
    st["copy words"] += len(copy.words)
    st["OpenITI words lined up"] += sum(1 for x in m if x is not None)
    where = targets(tags, m, copy, st)
    out = place(copy, tags, where, st)
    if {n: hc.strip_copy(t) for n, t in out.items()} != files:
        raise TagError("hadith_copy_tags: the tagged copy does not give the copy back; nothing written.")
    got = [x.group() for n in sorted(out) for x in TAG_ANY.finditer(out[n])]
    if got != [t for _, t in tags]:
        raise TagError("hadith_copy_tags: the tags are not in the OpenITI copy's order; nothing written.")
    return out


def run(colls, root: Path = ht.HADITH_DIR, replace: bool = False, report: Path | None = REPORT) -> dict[str, Counter]:
    done = {}
    for coll in colls:
        st: Counter = Counter()
        d = hc.print_dir(coll, root)
        names = sorted(p.name for p in d.glob("vol-*.md") if not p.name.endswith("-editor.md"))
        now = {n: ht.read(d / n) for n in names}
        plain = {n: hc.strip_copy(t) for n, t in now.items()}
        tagged = tag_copy(ht.read(ht.print_path(coll, root)), plain, st)
        if now != plain and now != tagged and not replace:
            raise TagError(f"hadith_copy_tags: {coll}: the copy holds other tags; nothing written (--replace, "
                           "with the user's yes).")
        for n in names:
            if now[n] != tagged[n]:
                (d / n).write_bytes(tagged[n].encode("utf-8"))
                st["files written"] += 1
            else:
                st["files the same"] += 1
        if (ht.links_dir(coll, root) / "isnad.csv").exists():
            st.update(carry_isnad(coll, common.load_script("h01_hadith_import.py"), root, replace))
        done[coll] = st
    if report is not None:
        write_report(done, report)
    return done


def write_report(done: dict[str, Counter], report: Path) -> None:
    out = [f"# {SCRIPT} {VERSION}: the hadith tags in the Shamela 4 copies", ""]
    for coll, st in done.items():
        out += [f"## {coll}", ""] + [f"- {k}: {v:,}" for k, v in st.items()] + [""]
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(out), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--collection", action="append", choices=SEVEN, help="default: all seven")
    ap.add_argument("--replace", action="store_true", help="replace other tags (only with the user's yes)")
    a = ap.parse_args()
    done = run(a.collection or SEVEN, replace=a.replace)
    for coll, st in done.items():
        print(f"## {coll}")
        for k, v in st.items():
            print(f"- {k}: {v:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
