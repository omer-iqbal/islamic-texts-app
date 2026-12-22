"""Paths and small helpers shared by the numbered pipeline scripts."""

from __future__ import annotations

import datetime as dt
import hashlib
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
SAMPLES_DIR = PROJECT_ROOT / "data" / "samples"
CONTENT_DB = PROJECT_ROOT / "output" / "content" / "content.sqlite"
REPORTS_DIR = PROJECT_ROOT / "output" / "reports"
OVERRIDES_DIR = PROJECT_ROOT / "data" / "overrides"
# Runs against data/samples/ write here, never over the real build.
SAMPLE_BUILD_DIR = PROJECT_ROOT / "tmp" / "sample-build"


def load_script(filename: str):
    """Import a numbered pipeline script (e.g. 01_text_import.py), whose name
    is not a valid module name, to reuse its functions."""
    import importlib.util
    name = "pipeline_" + Path(filename).stem
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses need the module registered
    spec.loader.exec_module(module)
    return module


def utf8_console() -> None:
    """Windows consoles default to cp1252. Output is ASCII by design, but
    never crash if a path or name contains other characters."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass


# SQLite's lock bytes (os_win.c: PENDING_BYTE, RESERVED_BYTE, then SHARED_SIZE 510): the page
# that holds them is never used for data. Windows will not read them while a connection holds a
# lock, so a script hashing the database it writes failed once the file passed 1 GB (h02, 2026-12-23).
SQLITE_LOCK_BYTES = (0x40000000, 512)


def sha256_of(path: Path, lock_bytes: tuple[int, int] = SQLITE_LOCK_BYTES) -> str:
    """SHA-256 of a file. For an SQLite database, the lock bytes are left out."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        skip = f.read(16) == b"SQLite format 3\x00"
        f.seek(0)
        start, size = lock_bytes
        if skip and path.stat().st_size > start:
            left = start
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    break
                h.update(chunk)
                left -= len(chunk)
            f.seek(start + size)
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    return con


def open_raw_sqlite(path: Path) -> sqlite3.Connection:
    """Read-only, no locks, no journal files next to the raw file."""
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True)


def record_provenance(con: sqlite3.Connection, tables: list[str], sources: list[Path],
                      root: Path, script: str, version: str) -> None:
    con.execute("""CREATE TABLE IF NOT EXISTS provenance (
        table_name TEXT NOT NULL, source_file TEXT NOT NULL, sha256 TEXT NOT NULL,
        script TEXT NOT NULL, script_version TEXT NOT NULL, built_at TEXT NOT NULL)""")
    con.executemany("DELETE FROM provenance WHERE table_name = ?", [(t,) for t in tables])
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = [(t, s.relative_to(root).as_posix(), sha256_of(s), script, version, now)
            for t in tables for s in sources]
    con.executemany("INSERT INTO provenance VALUES (?,?,?,?,?,?)", rows)
