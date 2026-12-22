"""Tests for hadith_keys.py and h01's key map check (made-up text, no raw data).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402
import hadith_keys as hk  # noqa: E402

h01 = common.load_script("h01_hadith_import.py")

QAF, ALIF, LAM, AYN, NUN, FATHA = "\u0642", "\u0627", "\u0644", "\u0639", "\u0646", "\u064e"
QALA = QAF + FATHA + ALIF + LAM + FATHA
AN = AYN + NUN


def hadith_row(key: str, vol, page, text_print: str) -> tuple:
    """A row as h01 builds it: key, collection, seq, book, chapter, vol, page, text, text_print, ..."""
    return (key, key.split(":")[0], 1, 1, 1, vol, page, text_print, text_print, 2, 2, 1)


class Fingerprint(unittest.TestCase):
    def test_letters_only_no_marks_digits_or_punctuation(self):
        self.assertEqual(hk.letters(f"12 - {QALA}: ({AN})"), QAF + ALIF + LAM + AN)

    def test_entry_counts_and_hashes_letters_and_stores_no_text(self):
        e = hk.entry("muslim:3", 1, 20, "3", 8, f"{QALA} {AN}")
        self.assertEqual(e["letters"], "5")
        self.assertEqual(len(e["head"]), 8)
        self.assertEqual(e["abd_al_baqi"], "8")
        self.assertFalse(any("\u0600" <= c <= "\u06ff" for v in e.values() for c in v))
        # vowels and numbers do not change it; letters do
        self.assertEqual(hk.entry("muslim:3", 1, 20, "3", 8, f"(9) {QAF}{ALIF}{LAM} {AN}")["fingerprint"],
                         e["fingerprint"])
        self.assertNotEqual(hk.entry("muslim:3", 1, 20, "3", 8, f"{QALA} {AN}{AN}")["fingerprint"],
                            e["fingerprint"])

    def test_empty_values_are_blank(self):
        e = hk.entry("malik:1", None, None, None, None, QALA)
        self.assertEqual((e["vol"], e["page"], e["print_number"], e["abd_al_baqi"]), ("", "", "", ""))


class Compare(unittest.TestCase):
    def setUp(self):
        self.old = {"muslim:1": hk.entry("muslim:1", 1, 1, "1", None, QALA + " " + AN),
                    "muslim:2": hk.entry("muslim:2", 1, 2, "2", 5, AN + " " + AN + " " + QALA)}

    def test_same_map_has_no_differences(self):
        self.assertEqual(hk.compare(self.old, dict(self.old)), [])

    def test_a_shift_is_reported_as_moved(self):
        new = {"muslim:1": dict(self.old["muslim:2"], key="muslim:1"),
               "muslim:2": dict(self.old["muslim:1"], key="muslim:2")}
        self.assertEqual(hk.compare(self.old, new), [("muslim:1", "moved"), ("muslim:2", "moved")])

    def test_missing_new_and_column_changes(self):
        new = {"muslim:2": dict(self.old["muslim:2"], page="3", abd_al_baqi=""),
               "muslim:3": hk.entry("muslim:3", 1, 3, "3", None, QALA)}
        self.assertEqual(hk.compare(self.old, new),
                         [("muslim:1", "missing"), ("muslim:2", "page+abd_al_baqi"), ("muslim:3", "new")])
        self.assertEqual(hk.summary(hk.compare(self.old, new))["muslim: missing"], 1)

    def test_write_and_read_round_trip_in_key_order(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "keys.csv"
            rows = [hk.entry(f"bukhari:{n}", 1, n, str(n), None, QALA) for n in (10, 2, 1)]
            hk.write(p, rows)
            back = hk.read(p)
            self.assertEqual(list(back), ["bukhari:1", "bukhari:2", "bukhari:10"])
            self.assertEqual(back["bukhari:10"], rows[0])


class CheckDb(unittest.TestCase):
    def test_check_db_compares_the_hadith_tables_with_the_map(self):
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE hadith (key TEXT, vol INTEGER, page INTEGER, text_print TEXT)")
        con.execute("CREATE TABLE hadith_ref (hadith_key TEXT, scheme TEXT, value TEXT, note TEXT)")
        con.executemany("INSERT INTO hadith VALUES (?,?,?,?)", [("muslim:1", 1, 5, QALA), ("muslim:2", 1, 6, AN)])
        con.executemany("INSERT INTO hadith_ref VALUES (?,?,?,?)",
                        [("muslim:1", "print_number", "1", None), ("muslim:1", "abd_al_baqi", "1", None),
                         ("muslim:2", "sunnah_com", "2", None)])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "keys.csv"
            hk.write(p, list(hk.from_db(con).values()))
            self.assertEqual(hk.read(p)["muslim:1"]["abd_al_baqi"], "1")
            self.assertEqual(hk.read(p)["muslim:2"]["print_number"], "")
            self.assertEqual(hk.check_db(con, p), [])
            con.execute("UPDATE hadith SET text_print = ? WHERE key = 'muslim:2'", (QALA,))
            self.assertEqual(hk.check_db(con, p), [("muslim:2", "moved")])


class H01KeyMapCheck(unittest.TestCase):
    """h01 stops before writing when its keys differ from the map; --update-key-map accepts."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        d = Path(self.dir.name)
        self.map, self.diff = d / "keys.csv", d / "diff.csv"
        self.rows = [hadith_row("muslim:1", 1, 1, QALA), hadith_row("muslim:2", 1, 2, AN + " " + AN)]
        self.refs = [("muslim:1", "print_number", "1", "as printed"), ("muslim:2", "abd_al_baqi", "2", "as printed")]
        h01.check_key_map(self.rows, self.refs, self.map, True, self.diff)   # the first map

    def tearDown(self):
        self.dir.cleanup()

    def test_same_keys_pass(self):
        self.assertEqual(h01.check_key_map(self.rows, self.refs, self.map, False, self.diff), {})
        self.assertFalse(self.diff.exists())

    def test_a_shifted_key_stops_the_run_and_lists_it(self):
        shifted = [hadith_row("muslim:1", 1, 2, AN + " " + AN), hadith_row("muslim:2", 1, 3, QALA + " " + QALA)]
        before = self.map.read_bytes()
        with self.assertRaises(SystemExit):
            h01.check_key_map(shifted, self.refs, self.map, False, self.diff)
        self.assertEqual(self.map.read_bytes(), before)
        self.assertIn("muslim:1,moved", self.diff.read_text(encoding="utf-8"))

    def test_update_accepts_and_rewrites_the_map(self):
        rows = self.rows + [hadith_row("muslim:3", 1, 3, QALA)]
        counts = h01.check_key_map(rows, self.refs, self.map, True, self.diff)
        self.assertEqual(counts["muslim: new"], 1)
        self.assertIn("muslim:3", hk.read(self.map))
        self.assertEqual(h01.check_key_map(rows, self.refs, self.map, False, self.diff), {})


if __name__ == "__main__":
    unittest.main()
