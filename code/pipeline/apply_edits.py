"""Apply edits - the user's corrections and verifications, pulled from the phone, into data/text/.

The app keeps the edits not yet in the text in edits.sqlite (code/app/lib/src/edits/store.dart)
and copies it to the phone's Downloads. code/pull_edits.ps1 pulls it here. This script puts
each edit into data/text/ (code/docs/reviewed-edits.md, "From the phone to the text"):

    the passage is still the text the edit started from (base_text)  -> it gets the new text
    the passage already has the new text (the same file pulled twice) -> nothing to do
    anything else                                                     -> held: listed, not applied

A correction is listed in data/text/corrections.csv. A verification adds a row with the
print, who verified (the phone's verifier, added to data/text/people.csv with the name the
phone gives), when (the edit's time, UTC) and the seal to data/text/verified.csv. A verification
without a verifier (a file of schema 1) is held.
A verse is verified as a whole: its translation and the notes its markers open (the user,
2026-12-25). The phone sends the notes as they were read (column notes, schema 3); if one of them is no
longer the one in data/text/, the verification is held. A note is not verified alone. A correction to
the translation or to one of its notes ends the verse's earlier verifications, in every translation that
uses the note: they were of another text. An edit that changes only the word-matching tags (code/docs/word-matching.md) is no
correction: it is not listed, and the verifications stay (they cover the words, not the tags). Then run 14_text.py and app_bundle.py.

A comment of a tafsir (kind tafsir, place: the passage's key, '2:1-5') can be verified, not
corrected so far: its row goes into the same verified.csv, its seal is of the whole stored passage,
and t02_tafsir_db.py copies it into the database (run it before app_bundle.py).

The pages of the print on which a verse or a commentary's passage stands (kind page, base_text and text the
old and the new: "306", "306-307" when it goes on to a later page, or "3:5" with a volume: page_spans.py) go into data/text/quran-pages/<edition>.csv, or into
pages.csv beside the commentary's text. They are no correction of the text, and the verifications stay. Pages that
would start before the end of the passage before it, or end after the start of the next one, are held. The page of a note (part:
its number; base_text empty for a note that had none yet) goes into data/text/quran-note-pages/<edition>.csv in the same way.

The groups of verses that a translation's print sets as one flowing text (kind group, base_text and text "first" or
"joined": whether a group starts at the verse, or goes on with the verse before it) go into
data/text/quran-groups/<edition>.csv. They are no correction of the text either.

A hadith's Arabic (kind hadith_text, edition_id: its print's name, place: its key) is corrected and verified like a
verse, without notes: its whole text goes into the reviewed files beside its copy (hadith_reviewed.py), a correction
into data/text/hadith/corrections.csv. Its page (kind page) goes there too. Then run hadith_db.py.

Edits of kinds quran_translation and quran_note are applied, and, for the user's own
translations (data/text/own.csv), also hadith_translation and hadith_note (place: the hadith
key). An own passage needs no import and no verification: its state (draft, needs_look,
complete) goes into data/text/status.csv, and an empty text removes it (a note whose
marker the user deleted). Other kinds are held.
Several files (after a reinstall the app may have to write edits-1.sqlite and so on) are read
together: for each passage the row changed last wins.

Never prints text: counts and addresses only.

Usage (from the project root)
    python code/pipeline/apply_edits.py output/pulls/<when>/edits.sqlite [more files] [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import hadith_reviewed as hv  # noqa: E402
import print_quotes  # noqa: E402
import roman_refs  # noqa: E402
import t02_tafsir_db as t02  # noqa: E402
import translation_groups  # noqa: E402
import page_spans  # noqa: E402
import translation_pages  # noqa: E402

t14 = common.load_script("14_text.py")

SCRIPT = "apply_edits.py"
VERSION = "2.0"
# PRAGMA user_version of an edits.sqlite this script reads; 2 adds verifier, 3 the notes verified with a verse
SCHEMA_VERSIONS = (1, 2, 3)
EDIT_COLUMNS = {"id", "kind", "edition_id", "place", "part", "base_text", "text", "draft", "verified", "status",
                "print", "refs", "created_at", "updated_at", "deleted", "device_id"}
KINDS = {"quran_translation", "quran_note"}
OWN_KINDS = KINDS | {"hadith_translation", "hadith_note"}
TAFSIR_KIND = "tafsir"
PAGE_KIND = "page"
GROUP_KIND = "group"
STATUSES = {"draft", "needs_look", "complete"}


@dataclass
class Edit:
    kind: str
    edition_id: str
    place: str
    part: str
    base_text: str | None
    text: str | None
    verified: bool
    print: str
    updated_at: str
    status: str = ""
    verifier: str = ""          # person_id of who verified it
    verifier_name: str = ""     # the name the phone has for that person
    # The notes read with a verified verse: (edition, 's:a', number, text). None: the app did not say.
    notes: list[tuple[str, str, str, str]] | None = None


@dataclass
class Result:
    applied: Counter = field(default_factory=Counter)        # (edition, what) -> n
    held: list[tuple[str, str]] = field(default_factory=list)  # (address, reason)
    errors: list[str] = field(default_factory=list)


def read_edits(paths: list[Path]) -> tuple[list[Edit], list[str]]:
    """The edits waiting in these files; for each passage the row changed last."""
    errors: list[str] = []
    rows: dict[tuple[str, str, str, str], tuple[str, dict]] = {}
    for path in paths:
        try:
            con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        except sqlite3.Error as e:
            errors.append(f"{path.name}: does not open ({e.__class__.__name__})")
            continue
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                errors.append(f"{path.name}: fails the integrity check")
                continue
            version = con.execute("PRAGMA user_version").fetchone()[0]
            if version not in SCHEMA_VERSIONS:
                errors.append(f"{path.name}: schema version {version}; this script reads "
                              f"{', '.join(map(str, SCHEMA_VERSIONS))}")
                continue
            cols = {r[1] for r in con.execute("PRAGMA table_info(edit)")}
            if not EDIT_COLUMNS <= cols:
                errors.append(f"{path.name}: table edit lacks {', '.join(sorted(EDIT_COLUMNS - cols))}")
                continue
            meta = dict(con.execute("SELECT key, value FROM meta"))
            prints = {k[len("print:"):]: v for k, v in meta.items() if k.startswith("print:")}
            names = {k[len("person:"):]: v for k, v in meta.items() if k.startswith("person:")}
            con.row_factory = sqlite3.Row
            for r in con.execute("SELECT * FROM edit"):
                d = dict(r)
                d["print"] = d["print"] or prints.get(d["edition_id"], "")
                d["verifier"] = d.get("verifier") or ""
                d["verifier_name"] = names.get(d["verifier"], "")
                k = (d["kind"], d["edition_id"], d["place"], d["part"] or "")
                if k not in rows or d["updated_at"] > rows[k][0]:
                    rows[k] = (d["updated_at"], d)
        except sqlite3.Error as e:
            errors.append(f"{path.name}: cannot be read ({e.__class__.__name__})")
        finally:
            con.close()
    edits = [Edit(d["kind"], d["edition_id"], d["place"], d["part"] or "", d["base_text"], d["text"],
                  bool(d["verified"]), d["print"] or "", d["updated_at"], d["status"] or "",
                  d["verifier"], d["verifier_name"], read_notes(d.get("notes")))
             for _, d in sorted(rows.values(), key=lambda x: x[0])
             if not d["deleted"] and (d["text"] is not None or d["verified"])]
    return edits, errors


def read_notes(value: str | None) -> list[tuple[str, str, str, str]] | None:
    """The notes column of a verified verse (store.dart, CoveredNote)."""
    if value is None:
        return None
    return [(n["edition"], n["at"], n["note"], n["text"]) for n in json.loads(value)]


def fits(text: str, paragraphs: bool = False) -> bool:
    """Whether a surah file can hold this text exactly (see 14_text.py). [paragraphs]: a translation, where one
    empty line starts a new paragraph."""
    return (text != "" and "\r" not in text and ("\n\n\n" if paragraphs else "\n\n") not in text and text == text.strip()
            and all(line == line.strip() and not line.startswith("## ") and line != t14.PARAGRAPH
                    and not re.match(r"\[\^[^\]\s]+\]: ", line)
                    for line in text.split("\n")))


def address(e: Edit) -> str:
    return f"{e.edition_id} {e.place}" + (f" note {e.part}" if e.part else "")


def note_order(no: str) -> tuple[int, str]:
    """Where a note's number puts it: 839-A after 839 and before 840."""
    m = re.fullmatch(r"(\d+)-?([A-Za-z]?)", no)
    return (int(m[1]), m[2].lower()) if m else (-1, "")


def place_note(notes: list[tuple[str, str]], number: str, text: str) -> list[tuple[str, str]]:
    """An ayah's [notes] with a new one where its number puts it."""
    at = max((i + 1 for i, (no, _) in enumerate(notes) if note_order(no) <= note_order(number)), default=0)
    return [*notes[:at], (number, text), *notes[at:]]


def apply_groups(edits: list[Edit], root: Path, res: Result, dry_run: bool) -> None:
    """The corrected groups of verses: see the top of this file."""
    kinds = (translation_groups.FIRST, translation_groups.JOINED)
    for eid in sorted({e.edition_id for e in edits}):
        file = root / translation_groups.FOLDER / f"{eid}.csv"
        groups = translation_groups.read(file)[0] if file.exists() else []
        starts, ayahs = translation_groups.starts_of(groups), [(s, x) for s, a, b in groups for x in range(a, b + 1)]
        known, changed = {f"{s}:{a}": (s, a) for s, a in ayahs}, 0
        for e in (e for e in edits if e.edition_id == eid):
            at = known.get(e.place)
            if e.part or at is None or at[1] == 1 or e.text not in kinds:
                res.held.append((address(e), "not a verse whose group can change"))
                continue
            now = kinds[at not in starts]
            if now == e.text:
                res.applied[(eid, "group already in the text")] += 1
            elif now != e.base_text:
                res.held.append((address(e), "the group is no longer the one the correction started from"))
            else:
                starts ^= {at}
                changed += 1
        if changed:
            res.applied[(eid, "group boundary corrected")] += changed
            if not dry_run:
                translation_groups.write(root, eid, translation_groups.from_starts(starts, ayahs))


def out_of_order(places: list, pages: dict, mine: set) -> list:
    """The places of [mine] that start on a page before the last one of the place before, or end on a page after the
    first one of the next, in the same volume."""
    out = []
    for before, at, after in zip([None, *places], places, [*places[1:], None]):
        if at not in mine or pages[at] is None:
            continue
        here = page_spans.parse(pages[at])
        b, a = (page_spans.parse(pages[x]) if x is not None else None for x in (before, after))
        if (b and b.volume == here.volume and b.last > here.first) or (a and a.volume == here.volume and a.first < here.last):
            out.append(at)
    return out


def apply_pages(edits: list[Edit], root: Path, res: Result, dry_run: bool) -> None:
    """The corrected pages: see the top of this file."""
    tafsir = t14.tafsir_editions(root)
    for eid in sorted({e.edition_id for e in edits}):
        mine = [e for e in edits if e.edition_id == eid]
        folder, file = root / "tafsir" / eid, root / translation_pages.FOLDER / f"{eid}.csv"
        if eid in tafsir:
            starts = t02.read_starts(folder)
            pages = {r[1]: t02.pages_text(r[6], r[7]) for r in t02.passage_rows(eid, t02.edition_files(folder)[0], starts)}
        elif file.exists():
            pages = {f"{s}:{a}": str(p) for (s, a), p in translation_pages.read(file)[0].items()}
        else:
            pages = {}
        old = dict(pages)
        changed: dict[str, Edit] = {}
        for e in mine:
            new = page_spans.parse(e.text)
            if e.place not in pages or new is None or (new.volume and eid not in tafsir):
                res.held.append((address(e), "not a page of a passage of data/text/"))
                continue
            now = page_spans.corrected(pages[e.place], e.base_text or "", str(new))
            if now is None:
                res.held.append((address(e), "the page is no longer the one the correction started from"))
            elif now == pages[e.place]:
                res.applied[(eid, "page already in the text")] += 1
            else:
                pages[e.place], changed[e.place] = now, e
        while bad := out_of_order(list(pages), pages, set(changed)):
            for at in bad:
                pages[at] = old[at]
                res.held.append((address(changed.pop(at)), "the page is out of order with the passages beside it"))
        if not changed:
            continue
        res.applied[(eid, "page corrected")] += len(changed)
        if dry_run:
            continue
        if eid in tafsir:
            starts |= {at: pages[at] for at in changed}
            t14.write_csv(folder / t02.STARTS, t02.STARTS_FIELDS,
                          [{"place": at, "page": starts[at]} for at in pages if at in starts])
        else:
            translation_pages.write(root, eid, {tuple(map(int, at.split(":"))): page_spans.parse(p) for at, p in pages.items()})


def apply_note_pages(edits: list[Edit], root: Path, passages: dict, res: Result, dry_run: bool) -> None:
    """The corrected pages of notes, once the notes themselves are in [passages]: one can be new."""
    for eid in sorted({e.edition_id for e in edits}):
        file = root / translation_pages.NOTE_FOLDER / f"{eid}.csv"
        now = translation_pages.read_notes(file)[0] if file.exists() else None
        order = sorted((k[1:] for k in passages if k[0] == eid and k[3]), key=lambda k: (k[0], k[1], note_order(k[2])))
        known = {(f"{s}:{a}", no): (s, a, no) for s, a, no in order}
        pages = {k: str(now[k]) if now and k in now else "" for k in order}
        old, changed = dict(pages), {}
        for e in (e for e in edits if e.edition_id == eid):
            k = known.get((e.place, e.part))
            new = page_spans.parse(e.text)
            if now is None or k is None or new is None or new.volume:
                res.held.append((address(e), "not a page of a note of data/text/"))
                continue
            page = page_spans.corrected(pages[k], e.base_text or "", str(new))
            if page is None:
                res.held.append((address(e), "the page is no longer the one the correction started from"))
            elif page == pages[k]:
                res.applied[(eid, "page already in the text")] += 1
            else:
                pages[k], changed[k] = page, e
        while bad := out_of_order([k for k in order if pages[k]], pages, set(changed)):
            for k in bad:
                pages[k] = old[k]
                res.held.append((address(changed.pop(k)), "the page is out of order with the notes beside it"))
        if changed:
            res.applied[(eid, "page of a note corrected")] += len(changed)
            if not dry_run:
                translation_pages.write_notes(root, eid, {k: page_spans.parse(p) for k, p in pages.items() if p})


def apply_hadith(edits: list[Edit], root: Path, res: Result, verified_rows: list[dict], verifier_problem, record):
    """The hadith's Arabic and its pages, corrected or verified: changes [verified_rows], and returns what writes
    the files."""
    if not edits:
        return lambda: None
    h01 = common.load_script("h01_hadith_import.py")
    listed = hv.read_list(root)
    loaded: dict[str, hv.Collection] = {}
    changed: set[str] = set()
    pages: dict[str, dict[str, Edit]] = {}
    for e in edits:
        coll = hv.COLLECTION.get(e.edition_id)
        if coll is None or e.place.split(":")[0] != coll or e.part:
            res.held.append((address(e), "not a hadith of data/text/hadith/"))
            continue
        c = loaded.get(coll) or loaded.setdefault(coll, hv.Collection.load(h01, coll, root))
        now = c.text(e.place)
        if now is None:
            res.held.append((address(e), "not a hadith of data/text/hadith/"))
        elif e.kind == PAGE_KIND:
            page = c.pages[e.place]
            if not hv.PAGE.fullmatch(e.text or ""):
                res.held.append((address(e), "not a volume and page"))
            elif page == e.text:
                res.applied[(e.edition_id, "page already in the text")] += 1
            elif (page or "") != (e.base_text or ""):
                res.held.append((address(e), "the page is no longer the one the correction started from"))
            else:
                pages.setdefault(coll, {})[e.place] = e
        elif e.text is not None and not (fits(e.text) and "<" not in e.text 
                                          and h01.tokens(e.text, coll, "", [], Counter())):
            res.held.append((address(e), "the new text has no words, a <, spaces at its ends or a blank line"))
        elif now != e.base_text and now != e.text:
            res.held.append((address(e), "the text is no longer what the edit started from" if e.text is not None
                             else "verified a text that is no longer the one in data/text/"))
        elif e.verified and (why := verifier_problem(e)):
            res.held.append((address(e), why))
        else:
            new = e.text if e.text is not None else now
            if new != now:
                c.save(h01, e.place, new)
                hv.list_correction(listed, e.place, c.copy[e.place], new, e.updated_at[:10])
                res.applied[(e.edition_id, "corrected")] += 1
                before = len(verified_rows)
                verified_rows[:] = [r for r in verified_rows if (r["edition_id"], r["at"]) != (e.edition_id, e.place)
                                    or r["seal"] == hv.seal(new)]
                if len(verified_rows) < before:
                    res.applied[(e.edition_id, "earlier verifications ended")] += before - len(verified_rows)
                changed.add(coll)
            elif not e.verified:
                res.applied[(e.edition_id, "already in the text")] += 1
            if e.verified:
                if e.place.split(":", 1)[1] not in c.texts:      # what was checked is kept in full
                    c.save(h01, e.place, new)
                    changed.add(coll)
                record(e, hv.seal(new))
            if new == c.copy[e.place] and not any((r["edition_id"], r["at"]) == (e.edition_id, e.place)
                                                  for r in verified_rows):
                c.drop(e.place)                                  # the copy's text again, and not verified
    for coll, mine in pages.items():
        c = loaded[coll]
        old = dict(c.pages)
        c.pages |= {k: e.text for k, e in mine.items()}
        while bad := out_of_order(list(c.pages), c.pages, set(mine)):
            for at in bad:
                c.pages[at] = old[at]
                res.held.append((address(mine.pop(at)), "the page is out of order with the hadith beside it"))
        if mine:
            c.own_pages |= {k.split(":", 1)[1]: e.text for k, e in mine.items()}
            res.applied[(next(iter(mine.values())).edition_id, "page corrected")] += len(mine)
            changed.add(coll)

    def write() -> None:
        for coll in changed:
            loaded[coll].write()
        if changed:
            hv.write_list(root, listed)
    return write


def apply(edits: list[Edit], root: Path, dry_run: bool = False) -> Result:
    res = Result()
    text = t14.read_text(root)
    if text.errors:
        res.errors = ["data/text/ does not pass its own check; run 14_text.py first"] + text.errors[:10]
        return res
    hadith_edits = [e for e in edits if e.kind == hv.KIND or e.kind == PAGE_KIND and e.edition_id in hv.COLLECTION]
    edits = [e for e in edits if e not in hadith_edits]
    note_pages = [e for e in edits if e.kind == PAGE_KIND and e.part]
    apply_pages([e for e in edits if e.kind == PAGE_KIND and not e.part], root, res, dry_run)
    apply_groups([e for e in edits if e.kind == GROUP_KIND], root, res, dry_run)
    edits = [e for e in edits if e.kind not in (PAGE_KIND, GROUP_KIND)]
    corrections = {k: dict(r) for k, r in text.corrections.items()}
    verified_rows, _ = t14.read_csv(root / "verified.csv", t14.VERIFIED_FIELDS)
    status = {k: dict(r) for k, r in text.status.items()}
    people = dict(text.people)
    files: dict[tuple[str, str, str], list] = {}     # changed files, read once: (book, edition, surah or collection)

    def path(f: tuple[str, str, str]) -> Path:
        book, eid, name = f
        return root / book / eid / (f"{int(name):03d}.md" if book == "quran" else f"{name}.md")

    def entries(f: tuple[str, str, str]) -> list:
        if f not in files:
            x = path(f)
            files[f] = [] if not x.exists() else (
                t14.read_surah(x.read_bytes().decode("utf-8"), int(f[2]))[0] if f[0] == "quran"
                else t14.read_collection(x.read_bytes().decode("utf-8"))[0])
        return files[f]

    refs = roman_refs.read()
    tafsir = t14.tafsir_editions(root)
    comments: dict[str, dict[str, str]] = {}         # tafsir edition -> its passages, read once

    def stands(r: dict[str, str], changed: tuple) -> bool:
        """Whether a verification still holds now that the passage [changed] is another text: its verse's
        translation and the notes its markers open are still the ones sealed."""
        k = t14.key_of(r)
        if (k is None or r["edition_id"] in tafsir or r["edition_id"] in hv.COLLECTION or k[1] != changed[1]
                or changed[0] not in (k[0], text.notes_of.get(k[0]))):
            return True
        return (*k[:3], "") in text.passages and t14.verse_seal(text.passages, text.notes_of, *k[:3]) == r["seal"]

    def has_marker(e: Edit) -> bool:
        """Whether a verse of a new note's surah has its marker, in the text or in an edit of this pull."""
        surah, users = e.place.split(":")[0], {e.edition_id} | {k for k, v in text.notes_of.items() if v == e.edition_id}
        now = {(k[0], f"{k[1]}:{k[2]}"): t for k, t in text.passages.items()
               if k[3] == "" and k[0] in users and str(k[1]) == surah}
        now |= {(x.edition_id, x.place): x.text for x in edits
                if x.kind == "quran_translation" and x.text is not None and x.edition_id in users
                and x.place.split(":")[0] == surah}
        return any(e.part in t14.MARKER.findall(t) for t in now.values())

    def verifier_problem(e: Edit) -> str | None:
        if not e.verifier:
            return "verified before the app recorded who verified: verify it again"
        if e.verifier not in people and not (t14.PERSON_ID.fullmatch(e.verifier) and e.verifier_name.strip()):
            return f"verifier {e.verifier!r} has no name, or a bad id"
        return None

    def record(e: Edit, seal: str) -> None:
        """One row of verified.csv, unless it is there already."""
        if any((r["edition_id"], r["at"], r["note"]) == (e.edition_id, e.place, "") and r["seal"] == seal
               and r["print"] == e.print and r["verifier"] == e.verifier for r in verified_rows):
            res.applied[(e.edition_id, "verification already recorded")] += 1
            return
        if e.verifier not in people:
            people[e.verifier] = e.verifier_name.strip()
            res.applied[("people.csv", f"added {e.verifier}")] += 1
        verified_rows.append({"edition_id": e.edition_id, "at": e.place, "note": "", "print": e.print,
                              "verifier": e.verifier, "verified_at": e.updated_at, "seal": seal})
        res.applied[(e.edition_id, "verified")] += 1
        if not e.print:
            res.applied[(e.edition_id, "verified without a printed copy named")] += 1

    write_hadith = apply_hadith(hadith_edits, root / "hadith", res, verified_rows, verifier_problem, record)
    for e in edits:
        if e.kind == TAFSIR_KIND:
            if e.edition_id in tafsir and e.edition_id not in comments:
                comments[e.edition_id] = t02.passage_texts(root / "tafsir" / e.edition_id)
            stored = comments.get(e.edition_id, {}).get(e.place)
            if stored is None or e.part:
                res.held.append((address(e), "not a passage of data/text/tafsir/"))
            elif e.text is not None:
                res.held.append((address(e), "a commentary can be verified, but not corrected in the app yet"))
            elif stored != e.base_text:
                res.held.append((address(e), "verified a text that is no longer the one in data/text/"))
            elif why := verifier_problem(e):
                res.held.append((address(e), why))
            else:
                record(e, t02.seal_of(stored))
            continue
        own = e.edition_id in text.own
        hadith = e.kind.startswith("hadith_")
        if e.kind not in (OWN_KINDS if own else KINDS):
            res.held.append((address(e), f"kind {e.kind} is not applied yet"))
            continue
        m = re.fullmatch(r"([a-z]+):(\d+)" if hadith else r"(\d+):(\d+)", e.place)
        if (not m or (e.edition_id not in text.books and not own)
                or e.kind.endswith("_note") != (e.part != "")):
            res.held.append((address(e), "not a passage of data/text/"))
            continue
        if own and e.verified:
            res.held.append((address(e), "your own translation is not verified against a print"))
            continue
        if e.verified and e.part and e.text is None:
            res.held.append((address(e), "a note is verified with its verse: verify the verse"))
            continue
        verse = e.verified and not e.part      # a corrected note's own mark says nothing: the verse has it
        if verse and (why := verifier_problem(e)):
            res.held.append((address(e), why))
            continue
        if hadith:
            f, num = ("hadith", e.edition_id, m[1]), int(m[2])
            key, passages = (e.edition_id, e.place, e.part), text.hadith
        else:
            f, num = ("quran", e.edition_id, m[1]), int(m[2])
            key, passages = (e.edition_id, int(m[1]), num, e.part), text.passages
        current = passages.get(key)
        # begun before the note's references to surahs got the print's Roman numerals (roman_refs.py): so does the edit
        note = refs.get((e.place, e.part), {}) if e.edition_id == roman_refs.EDITION else {}
        if note and current != e.base_text and current == roman_refs.restyle(e.base_text or "", note):
            e.base_text, e.text = current, None if e.text is None else roman_refs.restyle(e.text, note)
        # begun before the verses got the print's curly quote marks (print_quotes.py): so does the edit
        if (e.edition_id == print_quotes.EDITION and not e.part and e.base_text and current != e.base_text
                and current == print_quotes.curl(e.place, e.base_text)[0]):
            e.base_text, e.text = current, None if e.text is None else print_quotes.curl(e.place, e.text)[0]
        new = current
        if own and e.text == "":                 # removed: a note whose marker went, or the whole translation
            if current is not None and current != e.base_text:
                res.held.append((address(e), "the text is no longer what the edit started from"))
                continue
            new = None
        elif e.text is not None:
            if not fits(e.text, paragraphs=e.part == ""):
                res.held.append((address(e), "the new text has spaces at its ends, or an empty line too many"))
                continue
            if current == e.text:
                res.applied[(e.edition_id, "already in the text")] += 1
            elif current != e.base_text:
                res.held.append((address(e), "the text is no longer what the edit started from"))
                continue
            elif current is None and e.part and not own and not has_marker(e):
                res.held.append((address(e), "a new note, but no verse of its surah has its marker"))
                continue
            else:
                new = e.text
        elif current is None or current != e.base_text:
            res.held.append((address(e), "verified a text that is no longer the one in data/text/"))
            continue
        if verse:
            notes = [(k[0], f"{k[1]}:{k[2]}", k[3], passages[k])
                     for k in t14.verse_notes(passages, text.notes_of, *key[:3], text=new)]
            if e.notes is None and notes:
                res.held.append((address(e), "verified before the mark covered the notes too: verify it again"))
                continue
            if e.notes is not None and e.notes != notes:
                res.held.append((address(e), "its notes are no longer the ones verified: verify it again"))
                continue

        if new != current:
            items = entries(f)
            it = next((x for x in items if x.ayah == num), None)
            if it is None:
                it = t14.Ayah(0 if hadith else int(m[1]), num)
                items.append(it)
                items.sort(key=lambda x: x.ayah)
            if e.part == "":
                it.text = new
            elif new is None:
                it.notes = [(no, t) for no, t in it.notes if no != e.part]
            elif any(no == e.part for no, _ in it.notes):
                it.notes = [(no, new if no == e.part else t) for no, t in it.notes]
            else:
                it.notes = place_note(it.notes, e.part, new)
            if it.text is None and not it.notes:
                items.remove(it)
            if new is None:
                passages.pop(key, None)
            else:
                passages[key] = new
            only_tags = (new is not None and current is not None
                         and t14.word_tags.plain(new) == t14.word_tags.plain(current))
            what = ("removed" if new is None else "word matches" if only_tags
                    else "corrected" if current is not None else "added")
            res.applied[(e.edition_id, what)] += 1
            if not own and not only_tags:
                old = corrections.get(key)
                corrections[key] = {
                    "edition_id": e.edition_id, "at": e.place, "note": e.part, "date": e.updated_at[:10],
                    "kind": old["kind"] if old else ("added" if current is None else "corrected"),
                    "import_sha256": old["import_sha256"] if old else ("" if current is None else t14.seal_of(current))}
                before = len(verified_rows)
                verified_rows[:] = [r for r in verified_rows if stands(r, key)]
                if len(verified_rows) < before:
                    res.applied[(e.edition_id, "earlier verifications ended")] += before - len(verified_rows)
        if own:
            sk = (e.edition_id, e.place, e.part)
            if new is None:
                status.pop(sk, None)
            elif e.part == "" and e.status in STATUSES and (sk not in status or status[sk]["status"] != e.status):
                status[sk] = {"edition_id": e.edition_id, "at": e.place, "note": "", "status": e.status,
                              "date": e.updated_at[:10]}
                res.applied[(e.edition_id, f"state {e.status}")] += 1
            continue
        if verse:
            record(e, t14.verse_seal(passages, text.notes_of, *key[:3]))

    apply_note_pages(note_pages, root, text.passages, res, dry_run)
    if not dry_run:
        write_hadith()
        for f, items in files.items():
            x = path(f)
            if not items:
                x.unlink(missing_ok=True)
                continue
            x.parent.mkdir(parents=True, exist_ok=True)
            x.write_bytes((t14.write_surah(items) if f[0] == "quran" else t14.write_collection(items)).encode("utf-8"))
        t14.write_csv(root / "corrections.csv", t14.CORRECTIONS_FIELDS, list(corrections.values()))
        t14.write_csv(root / "verified.csv", t14.VERIFIED_FIELDS, verified_rows)
        t14.write_csv(root / "people.csv", t14.PEOPLE_FIELDS,
                      [{"person_id": k, "name": v} for k, v in sorted(people.items())])
        if text.own:
            t14.write_csv(root / "status.csv", t14.STATUS_FIELDS, list(status.values()))
        after = t14.read_text(root).errors + t02.verification_rows(verified_rows, comments, people, set(comments))[1]
        if after:
            res.errors = ["data/text/ fails its own check after the edits: restore it from Git"] + after[:10]
    return res


def run(paths: list[Path], root: Path, dry_run: bool = False) -> int:
    print(f"{SCRIPT} v{VERSION}")
    missing = [p for p in paths if not p.exists()]
    if missing:
        print(f"  Missing: {', '.join(str(p) for p in missing)}")
        return 1
    edits, errors = read_edits(paths)
    if errors:
        for x in errors:
            print(f"  FAIL {x}")
        print("Nothing applied.")
        return 1
    res = apply(edits, root, dry_run)
    if res.errors:
        for x in res.errors:
            print(f"  FAIL {x}")
        return 1
    print(f"  {len(edits)} edits read{' (dry run: nothing written)' if dry_run else ''}")
    for (eid, what), n in sorted(res.applied.items()):
        print(f"  {eid}: {what}: {n:,}")
    for a, why in res.held:
        print(f"  held: {a}: {why}")
    if res.held:
        print(f"  {len(res.held)} held: they stay waiting on the phone.")
    return 0


def main() -> int:
    common.utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    return run(args.files, t14.TEXT_DIR, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
