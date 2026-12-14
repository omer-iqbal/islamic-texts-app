"""11 - Divisions of the Quran into reading units (the Contextual reading view).

A division cuts the whole Quran into consecutive units: rukus today,
other scholars' divisions later. The app's Contextual reading view shows
one unit at a time, so every division is data in two tables, never code.

Divisions
    ruku          built in: from ayah.ruku (Tanzil metadata, stored by 01).
                  Unit seq = the ruku number (1..556).
    others        one per row of data/overrides/divisions/index.csv
                  (id, name, unit_name, source, note), with its units in
                  data/overrides/divisions/<id>.csv (first_ayah, title):
                  one row per unit, the 's:a' of its first ayah, in order.
                  A unit runs to the ayah before the next unit's first.

Reads
    output/content/content.sqlite     ayah (built by 01)
    data/overrides/divisions/         other divisions, if any

Checks (any failure: exit code 1, nothing written)
    ruku      numbers start at 1 and rise by 0 or 1 from ayah to ayah
              (each ruku is one run of ayahs); 556 rukus on a full run
    ids       lower-case letters, digits and _; unique; 'ruku' is built in
    units     each first_ayah is an ayah of the ayah table, in reading
              order, strictly rising; the first unit starts at 1:1
    cover     every division's units cover every ayah exactly once

Writes
    division(id, name, unit_name, source, sort, unit_count)
    division_unit(division_id, seq, first_surah, first_ayah, last_surah,
                  last_ayah, ayah_count, title)      seq 1..n per division

Reports
    output/reports/11_divisions.md    counts and keys only (no text)

Console output is counts and keys only, never source text.

Usage (from the project root, after 01)
    python code/pipeline/11_divisions.py
    python code/pipeline/11_divisions.py --samples
"""

from __future__ import annotations

import csv
import re
import statistics
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

SCRIPT = "11_divisions.py"
VERSION = "1.1"

RUKUS = 556
DIVISIONS_DIR = Path("divisions")  # under data/overrides
ID_RE = re.compile(r"^[a-z0-9_]+$")
KEY_RE = re.compile(r"^\s*(\d+):(\d+)\s*$")


@dataclass
class Unit:
    first: int  # index of the first ayah in reading order
    last: int
    title: str | None = None


@dataclass
class Division:
    id: str
    name: str
    unit_name: str
    source: str
    units: list[Unit] = field(default_factory=list)


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    divisions: list[Division] = field(default_factory=list)
    sources: list[Path] = field(default_factory=list)
    dropped: dict[str, int] = field(default_factory=dict)  # sample runs: units past the sample's last ayah


def load_ayahs(db: Path) -> list[tuple[int, int, int]]:
    """(surah, ayah, ruku) in reading order."""
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        return con.execute("SELECT surah_no, ayah_no, ruku FROM ayah ORDER BY surah_no, ayah_no").fetchall()
    finally:
        con.close()


def ruku_division(ayahs: list[tuple[int, int, int]], partial: bool, res: Result) -> Division | None:
    bad = [f"{s}:{a}" for i, (s, a, r) in enumerate(ayahs)
           if (r != 1 if i == 0 else r - ayahs[i - 1][2] not in (0, 1))]
    if bad:
        res.errors.append(f"ruku: numbers do not rise by 0 or 1 at {len(bad)} ayahs (first {bad[:5]})")
        return None
    units: list[Unit] = []
    for i, (_, _, r) in enumerate(ayahs):
        if r > len(units):
            units.append(Unit(i, i))
        else:
            units[-1].last = i
    if not partial and len(units) != RUKUS:
        res.errors.append(f"ruku: {len(units)} rukus, expected {RUKUS}")
        return None
    res.checks.append(f"ruku: {len(units)} rukus, each one run of ayahs, numbered from 1")
    return Division("ruku", "Ruku", "Ruku", "Tanzil quran-data metadata (ayah.ruku, stored by 01_text_import.py)",
                    units)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [{k.strip(): (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(f)]


def csv_divisions(folder: Path, ayahs: list[tuple[int, int, int]], partial: bool, res: Result) -> list[Division]:
    index_path = folder / "index.csv"
    if not index_path.exists():
        return []
    res.sources.append(index_path)
    index = {(s, a): i for i, (s, a, _) in enumerate(ayahs)}
    out: list[Division] = []
    seen = {"ruku"}
    for row in _read_csv(index_path):
        did = row.get("id", "")
        if not ID_RE.match(did) or did in seen:
            res.errors.append(f"ids: '{did}' is not a new id of a-z, 0-9 and _ ('ruku' is built in)")
            continue
        seen.add(did)
        path = folder / f"{did}.csv"
        if not path.exists():
            res.errors.append(f"units: {did}: missing {path.name}")
            continue
        res.sources.append(path)
        firsts: list[tuple[int, str | None]] = []
        dropped = 0
        for n, u in enumerate(_read_csv(path), start=2):  # line 1 is the header
            m = KEY_RE.match(u.get("first_ayah", ""))
            key = (int(m.group(1)), int(m.group(2))) if m else None
            if key is None or key not in index:
                if partial and key is not None and key > (ayahs[-1][0], ayahs[-1][1]):
                    dropped += 1  # past the sample's last ayah
                    continue
                res.errors.append(f"units: {did}: line {n}: first_ayah is not an ayah of the ayah table")
                continue
            firsts.append((index[key], u.get("title") or None))
        if dropped:
            res.dropped[did] = dropped
        if not firsts or firsts[0][0] != 0:
            res.errors.append(f"units: {did}: the first unit must start at 1:1")
            continue
        back = [n for n in range(1, len(firsts)) if firsts[n][0] <= firsts[n - 1][0]]
        if back:
            res.errors.append(f"units: {did}: {len(back)} units do not start after the one before (first: unit "
                              f"{back[0] + 1})")
            continue
        units = [Unit(f, (firsts[k + 1][0] - 1 if k + 1 < len(firsts) else len(ayahs) - 1), t)
                 for k, (f, t) in enumerate(firsts)]
        out.append(Division(did, row.get("name") or did, row.get("unit_name") or "Section",
                            row.get("source") or "", units))
        res.checks.append(f"units: {did}: {len(units)} units from 1:1, in reading order")
    return out


def check_cover(d: Division, count: int, res: Result) -> None:
    pos = 0
    for u in d.units:
        if u.first != pos or u.last < u.first:
            res.errors.append(f"cover: {d.id}: units leave a gap or overlap near ayah index {pos}")
            return
        pos = u.last + 1
    if pos != count:
        res.errors.append(f"cover: {d.id}: units end at ayah index {pos}, expected {count}")
        return
    res.checks.append(f"cover: {d.id}: {len(d.units)} units cover all {count} ayahs once")


def run(overrides: Path, db: Path, reports: Path, partial: bool) -> int:
    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    if not db.exists():
        print(f"  FAIL missing input {db} (run 01 first)")
        return 1
    ayahs = load_ayahs(db)
    res = Result()
    ruku = ruku_division(ayahs, partial, res)
    if ruku:
        res.divisions.append(ruku)
    res.divisions += csv_divisions(overrides / DIVISIONS_DIR, ayahs, partial, res)
    for d in res.divisions:
        check_cover(d, len(ayahs), res)
    if res.errors:
        for e in res.errors:
            print(f"  FAIL {e}")
        print("Nothing written.")
        return 1

    con = common.connect(db)
    try:
        with con:
            con.executescript("""
                DROP TABLE IF EXISTS division_unit;
                DROP TABLE IF EXISTS division;
                CREATE TABLE division (
                    id         TEXT PRIMARY KEY,
                    name       TEXT NOT NULL,     -- 'Ruku', or a scholar's division
                    unit_name  TEXT NOT NULL,     -- one unit: 'Ruku 12'
                    source     TEXT NOT NULL,
                    sort       INTEGER NOT NULL,  -- order in Settings
                    unit_count INTEGER NOT NULL) WITHOUT ROWID;
                CREATE TABLE division_unit (
                    division_id TEXT NOT NULL REFERENCES division(id),
                    seq         INTEGER NOT NULL, -- 1..n in reading order (ruku: its number)
                    first_surah INTEGER NOT NULL,
                    first_ayah  INTEGER NOT NULL,
                    last_surah  INTEGER NOT NULL,
                    last_ayah   INTEGER NOT NULL,
                    ayah_count  INTEGER NOT NULL,
                    title       TEXT,             -- the scholar's heading, if any
                    PRIMARY KEY (division_id, seq)) WITHOUT ROWID;
            """)
            con.executemany("INSERT INTO division VALUES (?,?,?,?,?,?)", [
                (d.id, d.name, d.unit_name, d.source, n, len(d.units)) for n, d in enumerate(res.divisions)])
            con.executemany("INSERT INTO division_unit VALUES (?,?,?,?,?,?,?,?)", [
                (d.id, k, *ayahs[u.first][:2], *ayahs[u.last][:2], u.last - u.first + 1, u.title)
                for d in res.divisions for k, u in enumerate(d.units, start=1)])
            sources = [p.resolve() for p in [Path(__file__), *res.sources]]
            common.record_provenance(con, ["division", "division_unit"],
                                     [p for p in sources if p.is_relative_to(common.PROJECT_ROOT)],
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
    finally:
        con.close()

    write_report(reports, res, ayahs, partial)
    for c in res.checks:
        print(f"  ok   {c}")
    for d in res.divisions:
        sizes = [u.last - u.first + 1 for u in d.units]
        print(f"  {d.id:12} {len(d.units):5,d} units, ayahs per unit {min(sizes)}..{max(sizes)}")
    for did, n in res.dropped.items():
        print(f"  {did}: {n} units past the sample's last ayah left out")
    print(f"Report: {reports / '11_divisions.md'}")
    return 0


def write_report(reports: Path, res: Result, ayahs: list[tuple[int, int, int]], partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    rows = []
    for d in res.divisions:
        sizes = [u.last - u.first + 1 for u in d.units]
        across = sum(1 for u in d.units if ayahs[u.first][0] != ayahs[u.last][0])
        rows.append(f"| {d.id} | {len(d.units):,} | {min(sizes)} | {statistics.median(sizes):g} | {max(sizes)} "
                    f"| {across} | {sum(1 for u in d.units if u.title)} |")
    lines = [
        "# 11 Divisions", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run** (data/samples)." if partial else "Full run."), "",
        "Counts and keys only.", "",
        "## Checks", "",
        *[f"- passed: {c}" for c in res.checks], "",
        "## Divisions", "",
        "| Division | Units | Fewest ayahs | Median | Most | Units across a surah end | Titled units |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        *rows, "",
    ]
    if res.dropped:
        lines += ["Sample run: units past the sample's last ayah left out: "
                  + ", ".join(f"{k} {v}" for k, v in res.dropped.items()), ""]
    (reports / "11_divisions.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    common.utf8_console()
    if "--samples" in sys.argv[1:]:
        out = common.SAMPLE_BUILD_DIR
        return run(common.OVERRIDES_DIR, out / "content.sqlite", out / "reports", partial=True)
    return run(common.OVERRIDES_DIR, common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
