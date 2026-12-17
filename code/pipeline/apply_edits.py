"""Apply edits - the user's corrections and verifications, pulled from the phone, into data/text/.

The app keeps the edits not yet in the text in edits.sqlite (code/app/lib/src/edits/store.dart)
and copies it to the phone's Downloads. code/pull_edits.ps1 pulls it here. This script puts
each edit into data/text/ (code/docs/reviewed-edits.md, "From the phone to the text"):

    the passage is still the text the edit started from (base_text)  -> it gets the new text
    the passage already has the new text (the same file pulled twice) -> nothing to do
    anything else                                                     -> held: listed, not applied

A correction is listed in data/text/corrections.csv. A verification adds a row with the
print, the date and the seal (SHA-256 of the text) to data/text/verified.csv. A correction
without verification ends the earlier verifications of that passage: they were of another
text. Then run 14_text.py and app_bundle.py.

Only edits of kinds quran_translation and quran_note are applied so far; others are held.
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
VERSION = "1.0"
SCHEMA_VERSION = 1   # PRAGMA user_version of an edits.sqlite this script reads
EDIT_COLUMNS = {"id", "kind", "edition_id", "place", "part", "base_text", "text", "draft", "verified", "status",
                "print", "refs", "created_at", "updated_at", "deleted", "device_id"}
KINDS = {"quran_translation", "quran_note"}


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
            if version != SCHEMA_VERSION:
                errors.append(f"{path.name}: schema version {version}; this script reads {SCHEMA_VERSION}")
                continue
            cols = {r[1] for r in con.execute("PRAGMA table_info(edit)")}
            if not EDIT_COLUMNS <= cols:
                errors.append(f"{path.name}: table edit lacks {', '.join(sorted(EDIT_COLUMNS - cols))}")
                continue
            prints = {k[len("print:"):]: v for k, v in con.execute("SELECT key, value FROM meta")
                      if k.startswith("print:")}
            con.row_factory = sqlite3.Row
            for r in con.execute("SELECT * FROM edit"):
                d = dict(r)
                d["print"] = d["print"] or prints.get(d["edition_id"], "")
                k = (d["kind"], d["edition_id"], d["place"], d["part"] or "")
                if k not in rows or d["updated_at"] > rows[k][0]:
                    rows[k] = (d["updated_at"], d)
        except sqlite3.Error as e:
            errors.append(f"{path.name}: cannot be read ({e.__class__.__name__})")
        finally:
            con.close()
    edits = [Edit(d["kind"], d["edition_id"], d["place"], d["part"] or "", d["base_text"], d["text"],
                  bool(d["verified"]), d["print"] or "", d["updated_at"])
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
    files: dict[tuple[str, int], list] = {}          # changed surah files, read once

    def surah(eid: str, s: int) -> list:
        if (eid, s) not in files:
            f = root / "quran" / eid / f"{s:03d}.md"
            files[(eid, s)] = t14.read_surah(f.read_bytes().decode("utf-8"), s)[0] if f.exists() else []
        return files[(eid, s)]

    for e in edits:
        m = re.fullmatch(r"(\d+):(\d+)", e.place)
        if e.kind not in KINDS:
            res.held.append((address(e), f"kind {e.kind} is not applied yet"))
            continue
        if not m or e.edition_id not in text.books or (e.kind == "quran_note") != (e.part != ""):
            res.held.append((address(e), "not a passage of data/text/"))
            continue
        s, a = int(m[1]), int(m[2])
        key = (e.edition_id, s, a, e.part)
        current = text.passages.get(key)
        new = current
        if e.text is not None:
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
            ayahs = surah(e.edition_id, s)
            ay = next((x for x in ayahs if x.ayah == a), None)
            if ay is None:
                ay = t14.Ayah(s, a)
                ayahs.append(ay)
                ayahs.sort(key=lambda x: x.ayah)
            if e.part == "":
                ay.text = new
            elif any(no == e.part for no, _ in ay.notes):
                ay.notes = [(no, new if no == e.part else t) for no, t in ay.notes]
            else:
                ay.notes.append((e.part, new))
            old = corrections.get(key)
            corrections[key] = {
                "edition_id": e.edition_id, "at": e.place, "note": e.part, "date": e.updated_at[:10],
                "kind": old["kind"] if old else ("added" if current is None else "corrected"),
                "import_sha256": old["import_sha256"] if old else ("" if current is None else t14.sha256(current))}
            text.passages[key] = new
            res.applied[(e.edition_id, "corrected" if current is not None else "added")] += 1
            before = len(verified_rows)
            verified_rows = [r for r in verified_rows if t14.key_of(r) != key]
            if len(verified_rows) < before:
                res.applied[(e.edition_id, "earlier verifications ended")] += before - len(verified_rows)
        if e.verified:
            seal = t14.sha256(new)
            if any(t14.key_of(r) == key and r["seal"] == seal and r["print"] == e.print for r in verified_rows):
                res.applied[(e.edition_id, "verification already recorded")] += 1
            else:
                verified_rows.append({"edition_id": e.edition_id, "at": e.place, "note": e.part, "print": e.print,
                                      "date": e.updated_at[:10], "seal": seal})
                res.applied[(e.edition_id, "verified")] += 1
                if not e.print:
                    res.applied[(e.edition_id, "verified without a printed copy named")] += 1

    if not dry_run:
        for (eid, s), ayahs in files.items():
            (root / "quran" / eid / f"{s:03d}.md").write_bytes(t14.write_surah(ayahs).encode("utf-8"))
        t14.write_csv(root / "corrections.csv", t14.CORRECTIONS_FIELDS, list(corrections.values()))
        t14.write_csv(root / "verified.csv", t14.VERIFIED_FIELDS, verified_rows)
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
