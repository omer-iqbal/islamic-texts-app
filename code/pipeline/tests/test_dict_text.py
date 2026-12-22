"""Tests for dict_text.py: the files of data/text/dictionaries/ read back as written, a changed
file is never overwritten without the user's yes, and the proof's text. Made-up text only.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402
import dict_text as dt  # noqa: E402


class Records(unittest.TestCase):
    def test_round_trip(self):
        recs = [("1", "one <i>line</i>"), ("2", "two\n\nparagraphs"), ("10", "x")]
        self.assertEqual(dt.read_records(dt.write_records(recs)), recs)

    def test_text_that_would_not_read_back_is_refused(self):
        for text in (" lead", "trail\n", "a\n## 3\n\nb"):
            with self.assertRaises(ValueError):
                dt.write_records([("1", text)])

    def test_a_damaged_file_is_noticed(self):
        with self.assertRaises(ValueError):
            dt.read_records("text before\n## 1\n\nx\n")
        with self.assertRaises(ValueError):
            dt.read_records("## 1\n\nx\n## 2\n\ny\n")   # no blank line between records


class WriteFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "d"

    def tearDown(self):
        self.tmp.cleanup()

    def test_unchanged_written_and_refused(self):
        files = {"a.csv": b"x\n1\n"}
        self.assertEqual(dt.write_files(self.dir, files, False), "written")
        self.assertEqual(dt.write_files(self.dir, files, False), "unchanged")
        with self.assertRaises(SystemExit):
            dt.write_files(self.dir, {"a.csv": b"x\n2\n"}, False)
        self.assertEqual((self.dir / "a.csv").read_bytes(), b"x\n1\n")
        self.assertEqual(dt.write_files(self.dir, {"a.csv": b"x\n2\n"}, True), "written")
        self.assertEqual((self.dir / "a.csv").read_bytes(), b"x\n2\n")

    def test_a_new_file_beside_others_needs_no_yes(self):
        dt.write_files(self.dir, {"a.csv": b"1\n"}, False)
        self.assertEqual(dt.write_files(self.dir, {"b.csv": b"2\n"}, False), "written")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["a.csv", "b.csv"])

    def test_own_files_no_longer_made_go_others_stay(self):
        own = re.compile(r"text-\d+\.md$")
        dt.write_files(self.dir, {"text-01.md": b"1", "text-02.md": b"2", "roots.csv": b"r"}, False)
        dt.write_files(self.dir, {"text-01.md": b"1"}, True, own)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["roots.csv", "text-01.md"])

    def test_csv_round_trip_with_empty_values(self):
        dt.write_files(self.dir, {"a.csv": dt.csv_bytes(["k", "v"], [{"k": "1", "v": None}, {"k": "2", "v": "a,b"}])},
                       False)
        self.assertEqual(dt.read_csv(self.dir / "a.csv"), [{"k": "1", "v": ""}, {"k": "2", "v": "a,b"}])


class Folder(unittest.TestCase):
    def test_only_the_project_database_writes_the_project_text(self):
        self.assertEqual(dt.folder_for(common.CONTENT_DB, "lane"), dt.LANE_DIR)
        self.assertEqual(dt.folder_for(common.CONTENT_DB, "salmone"), dt.SALMONE_DIR)
        other = Path(tempfile.gettempdir()) / "x" / "content.sqlite"
        self.assertEqual(dt.folder_for(other, "lane"), other.parent / "text" / "lane" / "perseus")


class Proof(unittest.TestCase):
    def test_source_and_stored_text(self):
        el = ET.fromstring("<p>One <hi>two</hi>\n <foreign lang='ar'>ktb</foreign> &amp; three</p>")
        self.assertEqual(dt.source_text(el), "Onetwoktb&three")
        body = 'One <i>two</i> <span class="ar" data-bw="ktb">\u0643\u062a\u0628</span> &amp; three'
        self.assertEqual(dt.stored_text(body), dt.source_text(el))

    def test_a_lost_word_is_seen(self):
        el = ET.fromstring("<p>One two three</p>")
        self.assertNotEqual(dt.stored_text("One three"), dt.source_text(el))

    def test_what_the_app_adds_is_left_out(self):
        added = re.compile(r'<span class="label">[^<]*</span>')
        self.assertEqual(dt.stored_text('<span class="label">b2</span>text', added), "text")


if __name__ == "__main__":
    unittest.main()
