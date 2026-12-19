"""Apply edits - the user's corrections and verifications, pulled from the phone, into data/text/.

The app keeps the edits not yet in the text in edits.sqlite (code/app/lib/src/edits/store.dart)
and copies it to the phone's Downloads. code/pull_edits.ps1 pulls it here. This script puts
each edit into data/text/ (code/docs/reviewed-edits.md, "From the phone to the text"):

    the passage is still the text the edit started from (base_text)  -> it gets the new text
    the passage already has the new text (the same file pulled twice) -> nothing to do
    anything else                                                     -> held: listed, not applied

A correction is listed in data/text/corrections.csv. A verification adds a row with the
print, who verified (the phone's verifier, added to data/text/people.csv with the name the
phone gives), when (the edit's time, UTC) and the seal (SHA-256 of the text) to
data/text/verified.csv. A verification without a verifier (a file of schema 1) is held. A correction
without verification ends the earlier verifications of that passage: they were of another
text. An edit that changes only the word-matching tags (code/docs/word-matching.md) is no
correction: it is not listed, and the verifications stay (they cover the words, not the tags). Then run 14_text.py and app_bundle.py.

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
import re
import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

t14 = common.load_script("14_text.py")

SCRIPT = "apply_edits.py"
VERSION = "1.3"
SCHEMA_VERSIONS = (1, 2)   # PRAGMA user_version of an edits.sqlite this script reads; 2 adds verifier
EDIT_COLUMNS = {"id", "kind", "edition_id", "place", "part", "base_text", "text", "draft", "verified", "status",
                "print", "refs", "created_at", "updated_at", "deleted", "device_id"}
KINDS = {"quran_translation", "quran_note"}
OWN_KINDS = KINDS | {"hadith_translation", "hadith_note"}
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
                  d["verifier"], d["verifier_name"])
             for _, d in sorted(rows.values(), key=lambda x: x[0])
             if not d["deleted"] and (d["text"] is not None or d["verified"])]
    return edits, errors


def fits(text: str) -> bool:
    """Whether a surah file can hold this text exactly (see 14_text.py)."""
    return (text != "" and "\r" not in text and "\n\n" not in text and text == text.strip()
            and all(line == line.strip() and not line.startswith("## ") and not re.match(r"\[\^[^\]\s]+\]: ", line)
                    for line in text.split("\n")))


def address(e: Edit) -> str:
    return f"{e.edition_id} {e.place}" + (f" note {e.part}" if e.part else "")


def apply(edits: list[Edit], root: Path, dry_run: bool = False) -> Result:
    res = Result()
    text = t14.read_text(root)
    if text.errors:
        res.errors = ["data/text/ does not pass its own check; run 14_text.py first"] + text.errors[:10]
        return res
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

    for e in edits:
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
        if e.verified and not e.verifier:
            res.held.append((address(e), "verified before the app recorded who verified: verify it again"))
            continue
        if e.verified and e.verifier not in people and not (
                t14.PERSON_ID.fullmatch(e.verifier) and e.verifier_name.strip()):
            res.held.append((address(e), f"verifier {e.verifier!r} has no name, or a bad id"))
            continue
        if hadith:
            f, num = ("hadith", e.edition_id, m[1]), int(m[2])
            key, passages = (e.edition_id, e.place, e.part), text.hadith
        else:
            f, num = ("quran", e.edition_id, m[1]), int(m[2])
            key, passages = (e.edition_id, int(m[1]), num, e.part), text.passages
        current = passages.get(key)
        new = current
        if own and e.text == "":                 # removed: a note whose marker went, or the whole translation
            if current is not None and current != e.base_text:
                res.held.append((address(e), "the text is no longer what the edit started from"))
                continue
            new = None
        elif e.text is not None:
            if not fits(e.text):
                res.held.append((address(e), "the new text has spaces at its ends or a blank line"))
                continue
            if current == e.text:
                res.applied[(e.edition_id, "already in the text")] += 1
            elif current != e.base_text:
                res.held.append((address(e), "the text is no longer what the edit started from"))
                continue
            else:
                new = e.text
        elif current is None or current != e.base_text:
            res.held.append((address(e), "verified a text that is no longer the one in data/text/"))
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
                it.notes.append((e.part, new))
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
                verified_rows = [r for r in verified_rows if t14.key_of(r) != key]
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
        if e.verified:
            seal = t14.seal_of(new)
            if any(t14.key_of(r) == key and r["seal"] == seal and r["print"] == e.print
                   and r["verifier"] == e.verifier for r in verified_rows):
                res.applied[(e.edition_id, "verification already recorded")] += 1
            else:
                if e.verifier not in people:
                    people[e.verifier] = e.verifier_name.strip()
                    res.applied[("people.csv", f"added {e.verifier}")] += 1
                verified_rows.append({"edition_id": e.edition_id, "at": e.place, "note": e.part, "print": e.print,
                                      "verifier": e.verifier, "verified_at": e.updated_at, "seal": seal})
                res.applied[(e.edition_id, "verified")] += 1
                if not e.print:
                    res.applied[(e.edition_id, "verified without a printed copy named")] += 1

    if not dry_run:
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
        after = t14.read_text(root)
        if after.errors:
            res.errors = ["data/text/ fails its own check after the edits: restore it from Git"] + after.errors[:10]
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
