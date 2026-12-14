"""11 - Divisions of the Quran into units: rukus, the Madinah juz and hizb
quarters, and scholars' divisions for the Contextual reading view.

A division cuts the whole Quran into consecutive units. Every division is
data in three tables (declared in quran_schema.py), never code.

Divisions
    ruku                  from Tanzil's metadata (quran-data.xml); the same
                          in every mushaf (mushaf_id NULL). Unit seq = the
                          ruku number (1..556).
    madinah_juz           the 30 juz of the Madinah mushaf (Tanzil), and
    madinah_hizb_quarter  its 240 hizb quarters; mushaf_id 'madinah'.
                          (The IndoPak paras are written by 12.)
    others                one per row of data/overrides/divisions/index.csv
                          (id, name, source, note, language): name is a code
                          for what one unit is ('section'); the app labels
                          it. Units in data/overrides/divisions/<id>.csv
                          (first_ayah, title): one row per unit, the 's:a' of
                          its first ayah, in order; a title is stored in
                          division_unit_name in the index row's language
                          (default en). A unit runs to the ayah before the
                          next unit's first. mushaf_id NULL.

Reads
    output/content/content.sqlite     ayah (01), mushaf 'madinah' (10)
    tanzil/quran-data.xml             juz, quarter and ruku starts (raw)
    data/overrides/divisions/         other divisions, if any

Checks (any failure: exit code 1, nothing written)
    numbers   ruku, juz and quarter numbers start at 1 and rise by 0 or 1
              from ayah to ayah (each unit is one run of ayahs); 556 rukus,
              30 juz, 240 quarters on a full run
    ids       lower-case letters, digits and _; unique; not a built-in id
    units     each first_ayah is an ayah of the ayah table, in reading
              order, strictly rising; the first unit starts at 1:1
    cover     every division's units cover every ayah exactly once

Writes (deletes and rewrites only its own divisions: those of no mushaf and
those of mushaf 'madinah')
    division(division_id, name, mushaf_id, source, sort)
    division_unit(division_id, seq, first_surah_no, first_ayah_no,
                  last_surah_no, last_ayah_no)          seq 1..n per division
    division_unit_name(division_id, seq, language, name)  titles, if any

Reports
    output/reports/11_divisions.md    counts and keys only (no text)

Console output is counts and keys only, never source text.

Usage (from the project root, after 01 and 10)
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
import quran_schema  # noqa: E402

t01 = common.load_script("01_text_import.py")

SCRIPT = "11_divisions.py"
VERSION = "2.0"

TABLES = ["division", "division_unit", "division_unit_name"]
TANZIL_SOURCE = "Tanzil quran-data metadata (tanzil/quran-data.xml)"
# id, unit code, mushaf, Tanzil's field, units on a full run, sort
BUILT_IN = [
    ("ruku", "ruku", None, "ruku", 556, 0),
    ("madinah_juz", "juz", "madinah", "juz", 30, 100),
    ("madinah_hizb_quarter", "hizb_quarter", "madinah", "quarter", 240, 101),
]
RESERVED = {d[0] for d in BUILT_IN} | {"indopak_juz"}  # indopak_juz: written by 12
OLD_PROVENANCE = ["division", "division_unit"]  # names before 2.0
DIVISIONS_DIR = Path("divisions")  # under data/overrides
ID_RE = re.compile(r"^[a-z0-9_]+$")
KEY_RE = re.compile(r"^\s*(\d+):(\d+)\s*$")

Ayah = tuple[int, int]


@dataclass
class Unit:
    first: int  # index of the first ayah in reading order
    last: int
    title: str | None = None


@dataclass
class Division:
    id: str
    name: str  # a code: what one unit is
    mushaf: str | None
    source: str
    sort: int
    units: list[Unit] = field(default_factory=list)
    language: str = "en"  # of the unit titles


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    divisions: list[Division] = field(default_factory=list)
    sources: list[Path] = field(default_factory=list)
    dropped: dict[str, int] = field(default_factory=dict)  # sample runs: units past the sample's last ayah


def load_ayahs(db: Path) -> tuple[list[Ayah], bool]:
    """(surah, ayah) in reading order, and whether mushaf 'madinah' is there (10 has run)."""
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        ayahs = con.execute("SELECT surah_no, ayah_no FROM ayah ORDER BY surah_no, ayah_no").fetchall()
        have = con.execute("SELECT count(*) FROM sqlite_master WHERE name = 'mushaf'").fetchone()[0] and \
            con.execute("SELECT count(*) FROM mushaf WHERE mushaf_id = 'madinah'").fetchone()[0]
        return ayahs, bool(have)
    finally:
        con.close()


def numbered_division(spec: tuple, numbers: list[int], ayahs: list[Ayah], partial: bool,
                      res: Result) -> Division | None:
    """A division whose units are runs of ayahs numbered 1, 2, ... (Tanzil's ruku, juz, quarter)."""
    did, name, mushaf, _field, expected, sort = spec
    bad = [f"{s}:{a}" for i, (s, a) in enumerate(ayahs)
           if (numbers[i] != 1 if i == 0 else numbers[i] - numbers[i - 1] not in (0, 1))]
    if bad:
        res.errors.append(f"{did}: numbers do not rise by 0 or 1 at {len(bad)} ayahs (first {bad[:5]})")
        return None
    units: list[Unit] = []
    for i, n in enumerate(numbers):
        if n > len(units):
            units.append(Unit(i, i))
        else:
            units[-1].last = i
    if not partial and len(units) != expected:
        res.errors.append(f"{did}: {len(units)} units, expected {expected}")
        return None
    res.checks.append(f"{did}: {len(units)} units, each one run of ayahs, numbered from 1")
    return Division(did, name, mushaf, TANZIL_SOURCE, sort, units)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [{k.strip(): (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(f)]


def csv_divisions(folder: Path, ayahs: list[Ayah], partial: bool, res: Result) -> list[Division]:
    index_path = folder / "index.csv"
    if not index_path.exists():
        return []
    res.sources.append(index_path)
    index = {key: i for i, key in enumerate(ayahs)}
    out: list[Division] = []
    seen = set(RESERVED)
    for sort, row in enumerate(_read_csv(index_path), start=1):
        did = row.get("id", "")
        if not ID_RE.match(did) or did in seen:
            res.errors.append(f"ids: '{did}' is not a new id of a-z, 0-9 and _ (built in: {', '.join(sorted(RESERVED))})")
            continue
        seen.add(did)
        name = row.get("name") or "section"
        if not ID_RE.match(name):
            res.errors.append(f"ids: {did}: name '{name}' is not a code of a-z, 0-9 and _ (what one unit is)")
            continue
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
                if partial and key is not None and key > ayahs[-1]:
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
        out.append(Division(did, name, None, row.get("source") or "", sort, units, row.get("language") or "en"))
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


def run(raw: Path, overrides: Path, db: Path, reports: Path, partial: bool) -> int:
    print(f"{SCRIPT} v{VERSION} ({'samples' if partial else 'raw'})")
    for p, hint in ((db, " (run 01 first)"), (raw / t01.METADATA_XML, "")):
        if not p.exists():
            print(f"  FAIL missing input {p}{hint}")
            return 1
    ayahs, have_madinah = load_ayahs(db)
    if not have_madinah:
        print("  FAIL no mushaf 'madinah' in the database (run 10 first): its juz and hizb quarters belong to it")
        return 1
    positions = t01.tanzil_positions(raw)
    res = Result()
    for spec in BUILT_IN:
        d = numbered_division(spec, [positions[key][spec[3]] for key in ayahs], ayahs, partial, res)
        if d:
            res.divisions.append(d)
    res.divisions += csv_divisions(overrides / DIVISIONS_DIR, ayahs, partial, res)
    res.divisions.sort(key=lambda d: d.sort)
    for d in res.divisions:
        check_cover(d, len(ayahs), res)
    if res.errors:
        for e in res.errors:
            print(f"  FAIL {e}")
        print("Nothing written.")
        return 1

    con = common.connect(db)
    try:
        quran_schema.ensure(con, TABLES)
        with con:
            mine = "SELECT division_id FROM division WHERE mushaf_id IS NULL OR mushaf_id = 'madinah'"
            for t in reversed(TABLES):
                con.execute(f"DELETE FROM {t} WHERE division_id IN ({mine})")
            con.executemany("INSERT INTO division VALUES (?,?,?,?,?)", [
                (d.id, d.name, d.mushaf, d.source, d.sort) for d in res.divisions])
            con.executemany("INSERT INTO division_unit VALUES (?,?,?,?,?,?)", [
                (d.id, k, *ayahs[u.first], *ayahs[u.last])
                for d in res.divisions for k, u in enumerate(d.units, start=1)])
            con.executemany("INSERT INTO division_unit_name VALUES (?,?,?,?)", [
                (d.id, k, d.language, u.title)
                for d in res.divisions for k, u in enumerate(d.units, start=1) if u.title])
            here = [p.resolve() for p in [Path(__file__), *res.sources]]
            common.record_provenance(con, [f"division.{d.id}" for d in res.divisions if d.source != TANZIL_SOURCE],
                                     [p for p in here if p.is_relative_to(common.PROJECT_ROOT)],
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
            tanzil = (raw / t01.METADATA_XML).resolve()
            common.record_provenance(con, [f"division.{d.id}" for d in res.divisions if d.source == TANZIL_SOURCE],
                                     [p for p in [Path(__file__).resolve(), tanzil]
                                      if p.is_relative_to(common.PROJECT_ROOT)],
                                     common.PROJECT_ROOT, SCRIPT, VERSION)
            con.executemany("DELETE FROM provenance WHERE table_name = ?", [(t,) for t in OLD_PROVENANCE])
    finally:
        con.close()

    write_report(reports, res, ayahs, partial)
    for c in res.checks:
        print(f"  ok   {c}")
    for d in res.divisions:
        sizes = [u.last - u.first + 1 for u in d.units]
        print(f"  {d.id:20} {len(d.units):5,d} units, ayahs per unit {min(sizes)}..{max(sizes)}")
    for did, n in res.dropped.items():
        print(f"  {did}: {n} units past the sample's last ayah left out")
    print(f"Report: {reports / '11_divisions.md'}")
    return 0


def write_report(reports: Path, res: Result, ayahs: list[Ayah], partial: bool) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    rows = []
    for d in res.divisions:
        sizes = [u.last - u.first + 1 for u in d.units]
        across = sum(1 for u in d.units if ayahs[u.first][0] != ayahs[u.last][0])
        rows.append(f"| {d.id} | {d.name} | {d.mushaf or 'all'} | {len(d.units):,} | {min(sizes)} "
                    f"| {statistics.median(sizes):g} | {max(sizes)} | {across} | {sum(1 for u in d.units if u.title)} |")
    lines = [
        "# 11 Divisions", "",
        f"Script `{SCRIPT}` v{VERSION}. " + ("**Sample run** (data/samples)." if partial else "Full run."), "",
        "Counts and keys only.", "",
        "## Checks", "",
        *[f"- passed: {c}" for c in res.checks], "",
        "## Divisions", "",
        "| Division | Unit | Mushaf | Units | Fewest ayahs | Median | Most | Units across a surah end | Titled units |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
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
        return run(common.SAMPLES_DIR, common.OVERRIDES_DIR, out / "content.sqlite", out / "reports", partial=True)
    return run(common.RAW_DIR, common.OVERRIDES_DIR, common.CONTENT_DB, common.REPORTS_DIR, partial=False)


if __name__ == "__main__":
    sys.exit(main())
