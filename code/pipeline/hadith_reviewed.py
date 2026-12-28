"""hadith_reviewed - the hadith's Arabic as the user corrected or verified it against the print (2026-12-28).

The shown text of a hadith comes from its Shamela 4 copy, which never changes (hadith_copy.py). A hadith the
user corrects or verifies in the app gets its whole text in a file beside the copy, and hadith_db.py takes its words
from there: what the user has checked stays as it is, even if another digitized text ever replaces the copy
(the user, 2026-12-28). apply_edits.py writes the files:

    reviewed.md           <hadith n="12"> ... </hadith>: the text as the user saved it, a line break where the
                          print starts a new line (n: the place in its key, as in the copy's tags)
    reviewed-words.csv    n, first, last, base: the words first to last stand for as many words of the
                          copy's text, from word base on. A word in no row is one the user added
    reviewed-pages.csv    n, page ("3:120"): the volume and page where the hadith starts, where the user
                          corrected them

What is written about the copy's words by their position (isnad.csv, the dictionaries' links to hadith words)
stays about the copy's words. The positions are carried through reviewed-words.csv when the database is built, so no
such file changes with a correction, and a correction can be taken back.

A hadith whose words are not the copy's is listed in data/text/hadith/corrections.csv (edition_id: the print's
name; import_sha256: the seal of the copy's text). Verifications are in data/text/verified.csv (edition_id: the
print's name; at: the hadith's key). hadith_db.py stops when the copy's text is another one than the user reviewed.
Then, once the user has said yes to the new copy, this script compares the two texts again, writes the positions and
corrections.csv anew, and says how many differ. The reviewed texts themselves stay as they are.

Usage (from the project root)
    python code/pipeline/hadith_reviewed.py --new-copy
"""
from __future__ import annotations

import difflib
import hashlib
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hadith_text as ht  # noqa: E402

TEXT, WORDS, PAGES = "reviewed.md", "reviewed-words.csv", "reviewed-pages.csv"
WORD_COLUMNS, PAGE_COLUMNS = ["n", "first", "last", "base"], ["n", "page"]
WHY = "reviewed"            # hadith_paragraph.why of a line break in a reviewed text
KIND = "hadith_text"        # the app's edits (edits.sqlite)
PAGE = re.compile(r"[1-9]\d*:[1-9]\d*")
MARKS = re.compile("[\u064b-\u0652\u0670\u0640]")
COLLECTION = {name: coll for coll, name in ht.PRINTS.items()}
Run = tuple[int, int, int]


class ReviewError(SystemExit):
    """The reviewed texts do not fit the copy or each other: nothing read."""


def seal(text: str) -> str:
    """The words and signs of a text, whatever its spaces and line breaks."""
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()


def shown(words, starts) -> str:
    """A hadith as the app gives it to be corrected: its words with their punctuation, a line break before each
    word of [starts]. words: (pre, text, post) in order."""
    return "".join(("" if i == 1 else "\n" if i in starts else " ") + (pre + text + post).strip()
                   for i, (pre, text, post) in enumerate(words, 1))


def starts_of(h01, text: str) -> list[int]:
    """The words of a corrected [text] that start a line (not the first)."""
    out, n = [], 0
    for line in text.split("\n"):
        k = len(h01.tokens(line, "", "", [], Counter()))
        if k and n:
            out.append(n + 1)
        n += k
    return out


def letters(word: str) -> str:
    return MARKS.sub("", word)


def runs_of(base: list[str], new: list[str]) -> list[Run]:
    """Which words of the copy ([base]) the corrected words ([new]) stand for: the same letters in order, and
    between them, where as many words were replaced as written, one for one."""
    pairs: list[tuple[int, int]] = []
    a, b = [letters(w) for w in base], [letters(w) for w in new]
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal" or (op == "replace" and a2 - a1 == b2 - b1):
            pairs += zip(range(b1 + 1, b2 + 1), range(a1 + 1, a2 + 1))
    out: list[Run] = []
    for n, o in pairs:
        if out and n == out[-1][1] + 1 and o == out[-1][2] + n - out[-1][0]:
            out[-1] = (out[-1][0], n, out[-1][2])
        else:
            out.append((n, n, o))
    return out


def base_of(runs: list[Run]) -> dict[int, int]:
    """corrected position -> the copy's."""
    return {n: base + n - first for first, last, base in runs for n in range(first, last + 1)}


def carry(words, base_words, runs: list[Run]) -> list[tuple[int, int, int]]:
    """Gives the corrected [words] the isnad marks of the copy's words they stand for; an added word gets those of
    the word before it (the first: of the one after), and is part of a name only inside one. Returns
    (position, base position, 1 when the letters are the same)."""
    base = base_of(runs)
    out = []
    for i, w in enumerate(words, 1):
        if i in base:
            o = base_words[base[i] - 1]
            w.part, w.chain, w.narrator = o.part, o.chain, o.narrator
            out.append((i, base[i], int(letters(o.text) == letters(w.text))))
    known = sorted(base)
    for i, w in enumerate(words, 1):
        if i in base or not known:
            continue
        before = next((words[k - 1] for k in reversed(known) if k < i), None)
        after = next((words[k - 1] for k in known if k > i), None)
        near = before or after
        w.part, w.chain = near.part, near.chain
        w.narrator = near.narrator if before and after and before.narrator == after.narrator else 0
    return out


def read(folder: Path) -> tuple[dict[str, str], dict[str, list[Run]], dict[str, str]]:
    """(n -> text, n -> runs, n -> page) of one copy's folder; empty without the files."""
    texts: dict[str, str] = {}
    if (folder / TEXT).exists():
        for r in ht.read_english(ht.read(folder / TEXT)):
            if set(r) != {"n", "text"} or r["n"] in texts or not r["text"].strip():
                raise ReviewError(f"hadith_reviewed: {TEXT}: hadith {r.get('n')} twice, empty or with other marks.")
            texts[r["n"]] = r["text"]
    runs: dict[str, list[Run]] = {n: [] for n in texts}
    if (folder / WORDS).exists():
        for r in ht.read_csv(folder / WORDS, WORD_COLUMNS):
            if r["n"] not in texts:
                raise ReviewError(f"hadith_reviewed: {WORDS} names {r['n']}, which {TEXT} does not have.")
            runs[r["n"]].append((int(r["first"]), int(r["last"]), int(r["base"])))
    pages: dict[str, str] = {}
    if (folder / PAGES).exists():
        for r in ht.read_csv(folder / PAGES, PAGE_COLUMNS):
            if r["n"] in pages or not PAGE.fullmatch(r["page"]):
                raise ReviewError(f"hadith_reviewed: {PAGES}: {r['n']} twice, or not a volume and page.")
            pages[r["n"]] = r["page"]
    return texts, runs, pages


def order(n: str) -> tuple:
    return tuple((0, int(x)) if x.isdigit() else (1, x) for x in re.findall(r"\d+|\D+", n))


def write(folder: Path, texts: dict[str, str], runs: dict[str, list[Run]], pages: dict[str, str]) -> None:
    """The three files; one with nothing in it is removed."""
    keys = sorted(texts, key=order)
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in (
            (TEXT, ht.english_md([{"n": n, "text": texts[n]} for n in keys]) if keys else None),
            (WORDS, ht.csv_text(WORD_COLUMNS, [(n, *r) for n in keys for r in runs[n]]) if keys else None),
            (PAGES, ht.csv_text(PAGE_COLUMNS, [(n, pages[n]) for n in sorted(pages, key=order)]) if pages else None)):
        if content is None:
            (folder / name).unlink(missing_ok=True)
        else:
            (folder / name).write_bytes(content.encode("utf-8"))


def files(folder: Path) -> list[Path]:
    return [folder / n for n in (TEXT, WORDS, PAGES) if (folder / n).exists()]


def words_for(h01, key: str, text: str, base_words, runs: list[Run], listed: str | None, base_text: str):
    """(the reviewed hadith's words with their isnad marks, the lines' first words, the base rows). listed: the
    seal of the copy's text in corrections.csv, None for a hadith not corrected: its text is the copy's own."""
    if (listed or seal(text)) != seal(base_text):
        raise ReviewError(f"hadith_reviewed: {key}: the copy's text is no longer the one that was "
                          f"{'corrected' if listed else 'verified'} (hadith_reviewed.py --new-copy).")
    words = h01.tokens(text, key.split(":")[0], key, [], Counter())
    for first, last, base in runs:
        if not (1 <= first <= last <= len(words) and 1 <= base and base + last - first <= len(base_words)):
            raise ReviewError(f"hadith_reviewed: {key}: {WORDS} names words the texts do not have.")
    if listed:
        for w in words:
            w.text, w.source = w.core_print, "review"
    else:                                   # the copy's own words: from where the copy has them
        for w, o in zip(words, base_words):
            w.text, w.core_print, w.source = o.text, o.core_print, o.source
    return words, starts_of(h01, text), carry(words, base_words, runs)


def verification_rows(rows: list[dict], texts: dict[str, str], people, prints: set[str], known) -> tuple[list, list]:
    """(edition_id, hadith_key, print, verifier, verified_at) of verified.csv's rows of these [prints], and what is wrong with
    them. texts: key -> the text as shown; known: whether a time is written right (14_text.VERIFIED_AT)."""
    out, errors = [], []
    for i, r in enumerate(rows, 2):
        if r["edition_id"] not in prints:
            continue
        where = f"verified.csv line {i}: {r['edition_id']} {r['at']}"
        row = (r["edition_id"], r["at"], r["print"], r["verifier"], r["verified_at"])
        if r["at"] not in texts or r["note"] or r["at"].split(":")[0] != COLLECTION[r["edition_id"]]:
            errors.append(f"{where}: is not a hadith of it")
        elif r["verifier"] not in people:
            errors.append(f"{where}: verifier {r['verifier']!r} is not in people.csv")
        elif not known(r["verified_at"]):
            errors.append(f"{where}: verified_at must be a UTC time, 2026-12-19T02:31:06Z")
        elif r["seal"] != seal(texts[r["at"]]):
            errors.append(f"{where}: the text changed since it was verified")
        elif row in out:
            errors.append(f"{where}: listed twice")
        else:
            out.append(row)
    return out, errors


@dataclass
class Collection:
    """One collection, for apply_edits.py and --new-copy: the copy's own texts and what the user reviewed."""
    folder: Path
    copy: dict[str, str]                       # key -> the copy's text as the app shows it
    words: dict[str, list[str]]                # key -> its words
    pages: dict[str, str | None]               # key -> "3:120" as the app shows it, in the print's order
    texts: dict[str, str]
    runs: dict[str, list[Run]]
    own_pages: dict[str, str]

    @classmethod
    def load(cls, h01, coll: str, root: Path = ht.HADITH_DIR) -> "Collection":
        import hadith_copy
        import hadith_db
        out = hadith_db.rows(h01, root, only=coll, reviewed=False)
        folder = hadith_copy.print_dir(coll, root)
        texts, runs, pages = read(folder)
        words: dict[str, list[str]] = {r[0]: [] for r in out["hadith"]}
        for r in out["hadith_word"]:
            words[r[0]].append(r[2])
        shows = {r[0]: f"{r[5]}:{r[6]}" if r[5] and r[6] else None for r in out["hadith"]}
        shows |= {f"{coll}:{n}": p for n, p in pages.items()}
        return cls(folder, hadith_db.shown_texts(out), words, shows, texts, runs, pages)

    def text(self, key: str) -> str | None:
        return self.texts.get(key.split(":", 1)[1], self.copy.get(key))

    def save(self, h01, key: str, text: str) -> None:
        n = key.split(":", 1)[1]
        self.texts[n] = text
        self.runs[n] = runs_of(self.words[key], [w.core_print for w in h01.tokens(text, "", key, [], Counter())])

    def drop(self, key: str) -> None:
        n = key.split(":", 1)[1]
        self.texts.pop(n, None)
        self.runs.pop(n, None)

    def write(self) -> None:
        write(self.folder, self.texts, self.runs, self.own_pages)


def list_correction(rows: list[dict], key: str, copy: str, text: str, date: str) -> None:
    """corrections.csv's [rows] (changed in place) with this hadith's: one row when its words are not the copy's."""
    coll, n = key.split(":", 1)
    name = ht.PRINTS[coll]
    old = next((r for r in rows if (r["edition_id"], r["at"]) == (name, n)), None)
    if seal(copy) == seal(text):
        if old:
            rows.remove(old)
    elif old:
        old |= {"date": date or old["date"], "import_sha256": seal(copy)}
    else:
        rows.append({"edition_id": name, "at": n, "note": "", "date": date, "kind": "corrected",
                     "import_sha256": seal(copy)})


def read_list(root: Path) -> list[dict]:
    path = root / "corrections.csv"
    return ht.read_csv(path, ht.CORRECTION_COLUMNS) if path.exists() else []


def write_list(root: Path, rows: list[dict]) -> None:
    (root / "corrections.csv").write_bytes(
        ht.csv_text(ht.CORRECTION_COLUMNS, [[r[c] for c in ht.CORRECTION_COLUMNS] for r in rows]).encode("utf-8"))


def new_copy(h01, today: str, root: Path = ht.HADITH_DIR) -> Counter:
    """After another digitized text took the copy's place: the reviewed texts stay, and the positions and
    corrections.csv are made anew against it."""
    st: Counter = Counter()
    listed = read_list(root)
    for coll in ht.PRINTS:
        if not (root / coll).exists():
            continue
        c = Collection.load(h01, coll, root)
        gone = [n for n in c.texts if f"{coll}:{n}" not in c.copy]
        if gone:
            raise ReviewError(f"hadith_reviewed: {coll}: the new copy has no hadith {', '.join(gone[:5])}.")
        for n, text in list(c.texts.items()):
            key = f"{coll}:{n}"
            c.save(h01, key, text)
            list_correction(listed, key, c.copy[key], text, "")
            st[f"{coll}: reviewed"] += 1
            st[f"{coll}: not the copy's words"] += seal(c.copy[key]) != seal(text)
        for r in listed:
            r["date"] = r["date"] or today
        if c.texts:
            c.write()
    write_list(root, listed)
    return st


def main() -> int:
    import argparse
    import datetime
    import common
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--new-copy", action="store_true", required=True,
                    help="compare the reviewed texts with a new digitized copy (the user's yes)")
    ap.parse_args()
    for what, n in sorted(new_copy(common.load_script("h01_hadith_import.py"),
                                   datetime.date.today().isoformat()).items()):
        print(f"{what}: {n:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
