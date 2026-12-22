"""Tests for common.py's file hash.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_common*"
"""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402

HEADER = b"SQLite format 3\x00"


class Sha256(unittest.TestCase):
    """h02 failed on 2026-12-23 hashing the database it was writing: past 1 GB, Windows will not
    read SQLite's lock bytes while a lock is held. They are left out of an SQLite file's hash."""

    def write(self, d: str, name: str, data: bytes) -> Path:
        p = Path(d) / name
        p.write_bytes(data)
        return p

    def test_sqlite_lock_bytes_left_out(self):
        body = HEADER + bytes(range(16, 64))
        other = body[:32] + b"\xff" * 8 + body[40:]   # differs only in the lock bytes
        with tempfile.TemporaryDirectory() as d:
            a, b = self.write(d, "a.sqlite", body), self.write(d, "b.sqlite", other)
            self.assertEqual(common.sha256_of(a, (32, 8)), common.sha256_of(b, (32, 8)))
            self.assertEqual(common.sha256_of(a, (32, 8)), hashlib.sha256(body[:32] + body[40:]).hexdigest())

    def test_other_files_hashed_whole(self):
        data = b"not a database" + bytes(range(64))
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, "a.bin", data)
            self.assertEqual(common.sha256_of(p, (32, 8)), hashlib.sha256(data).hexdigest())

    def test_small_database_hashed_whole(self):
        body = HEADER + bytes(range(16, 30))   # ends before the lock bytes
        with tempfile.TemporaryDirectory() as d:
            p = self.write(d, "a.sqlite", body)
            self.assertEqual(common.sha256_of(p, (32, 8)), hashlib.sha256(body).hexdigest())
            self.assertEqual(common.sha256_of(p), hashlib.sha256(body).hexdigest())


if __name__ == "__main__":
    unittest.main()
