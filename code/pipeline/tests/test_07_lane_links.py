"""Tests for 07_lane_links.py on a small built database (one case per rule),
plus a check on the full build when it exists.

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

from __future__ import annotations

import contextlib
import io
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t07 = common.load_script("07_lane_links.py")

# Buckwalter to Arabic for the letters these cases use (QAC writes hamza as alif).
AR = {"m": "\u0645", "n": "\u0646", "s": "\u0633", "l": "\u0644", "h": "\u0647", "d": "\u062F",
      "y": "\u064A", "Y": "\u0649", "b": "\u0628", "w": "\u0648", "k": "\u0643", "z": "\u0632",
      "H": "\u062D", "j": "\u062C", "D": "\u0636", "q": "\u0642", "A": "\u0627", "^": ""}


def ar(bw: str) -> str:
    """Arabic letters of a key; Lane's A^ is alif with hamza, QAC's A a bare alif."""
    return "".join("\u0623" if c == "#" else AR.get(c, "") for c in bw.replace("A^", "#"))


# QAC root -> words; Lane entries (id, key); passages (id, entry, headword key)
QAC = {"mnn": 9, "sAl": 5, "hdy": 7, "bwA": 3, "kbkb": 1, "zlzl": 2, "mlA": 4, "Hyy": 6,
       "ydy": 8, "ndw": 2, "jhl": 3, "dhq": 1, "kll": 2}
LANE = [(1, "mn"), (2, "sA^l"), (3, "hdY"), (4, "bwA"), (5, "bwA^"), (6, "kbkb"), (7, "kb"), (8, "zl"),
        (9, "mlA^a"), (10, "HY"), (11, "yd"), (12, "ndY"), (13, "nd"), (14, "jhD"), (15, "kl"), (16, "kl")]
PASSAGES = [(100, 14, "jhD"), (101, 14, "jhl"), (102, 1, "man~a Ealayohi")]


def make_db(path: Path, qac=QAC, lane=LANE, lane_ar=None) -> None:
    con = sqlite3.connect(path)
    with con:
        con.executescript("""
            CREATE TABLE root(root_bw TEXT, root_ar TEXT);
            CREATE TABLE word_root(word_key TEXT, root TEXT, source TEXT, is_primary INT, note TEXT);
            CREATE TABLE dict_entry_root(entry_id INT, root_bw TEXT, root_ar TEXT, is_quasi INT);
            CREATE TABLE dict_segment(id INT, entry_id INT, seq INT, headword_bw TEXT, headword_ar TEXT,
                                      itype TEXT, source_ref TEXT, page TEXT, body_html TEXT);
        """)
        con.executemany("INSERT INTO root VALUES (?,?)", [(r, ar(r)) for r in qac])
        con.executemany("INSERT INTO word_root VALUES (?,?, 'QAC', 1, NULL)",
                        [(f"1:1:{i}", r) for r, n in qac.items() for i in range(n)])
        clean = {k: k.replace("a", "") for _, k in lane}
        con.executemany("INSERT INTO dict_entry_root VALUES (?,?,?,0)",
                        [(e, k, (lane_ar or {}).get(e, ar(clean[k]))) for e, k in lane])
        con.executemany("INSERT INTO dict_segment VALUES (?,?,1,?,'','','','','')", PASSAGES)
    con.close()


def run07(db: Path) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = t07.run(db, db.parent / "r", partial=True)
    return code, buf.getvalue()


class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.tmp.name) / "content.sqlite"
        make_db(cls.db)
        cls.code, cls.out = run07(cls.db)
        con = sqlite3.connect(cls.db)
        cls.links = {}
        for root, e, s, rule, key in con.execute("SELECT * FROM lane_root_link ORDER BY 1, 2"):
            cls.links.setdefault(root, []).append((e, s, rule, key))
        con.close()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_passes(self):
        self.assertEqual(self.code, 0, self.out)

    def test_doubled_root_written_with_two_letters(self):  # 74:6 tamnun
        self.assertEqual(self.links["mnn"], [(1, None, "lane_spelling", "mn")])

    def test_hamza_and_final_y(self):
        self.assertEqual(self.links["sAl"], [(2, None, "lane_spelling", "sA^l")])
        self.assertEqual(self.links["hdy"], [(3, None, "lane_spelling", "hdY")])
        self.assertEqual(self.links["Hyy"], [(10, None, "lane_spelling", "HY")])

    def test_hamza_spelling_beats_a_plain_alif_key(self):
        self.assertEqual(self.links["bwA"], [(5, None, "lane_spelling", "bwA^")])

    def test_reduplicated_root(self):
        self.assertEqual(self.links["kbkb"], [(6, None, "exact", "kbkb")])  # own entry wins
        self.assertEqual(self.links["zlzl"], [(8, None, "lane_spelling", "zl")])

    def test_vowel_marks_in_lane_key(self):
        self.assertEqual(self.links["mlA"], [(9, None, "lane_spelling", "mlA^")])

    def test_two_entries_under_one_key_both_linked(self):
        self.assertEqual([e for e, *_ in self.links["kll"]], [15, 16])

    def test_weak_variant_only_when_unique(self):
        self.assertEqual(self.links["ydy"], [(11, None, "weak_variant", "yd")])
        self.assertNotIn("ndw", self.links)  # ndY and nd: ambiguous

    def test_bare_root_passage(self):
        self.assertEqual(self.links["jhl"], [(14, 101, "bare_root_passage", "jhl")])

    def test_not_found(self):
        self.assertNotIn("dhq", self.links)
        report = (self.db.parent / "r" / "07_lane_links.md").read_text(encoding="utf-8")
        self.assertIn("| `dhq` | 1 |", report)
        self.assertIn("| `ndw` | 2 | 2 |", report)


class Failures(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "content.sqlite"

    def tearDown(self):
        self.tmp.cleanup()

    def assert_fails(self, needle: str):
        code, out = run07(self.db)
        self.assertEqual(code, 1, out)
        self.assertIn(needle, out)
        con = sqlite3.connect(self.db)
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
        con.close()
        self.assertNotIn("lane_root_link", tables)

    def test_letters_disagree(self):
        make_db(self.db, lane_ar={1: "\u0633\u0644"})  # entry mn with the letters of another root
        self.assert_fails("letters:")

    def test_bad_key(self):
        make_db(self.db, qac={**QAC, "m'n": 1})
        self.assert_fails("keys:")

    def test_missing_table(self):
        sqlite3.connect(self.db).close()
        self.assert_fails("inputs:")


@unittest.skipUnless(common.CONTENT_DB.exists(), "full build not present")
class FullBuild(unittest.TestCase):
    def test_74_6_tamnun_links_to_mn(self):
        con = common.connect(common.CONTENT_DB)
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
            if "lane_root_link" not in tables:
                self.skipTest("07 not run on the full build")
            root = con.execute("SELECT root FROM word_root WHERE word_key = '74:6:2' AND source = 'QAC'").fetchone()
            self.assertEqual(root, ("mnn",))
            links = con.execute("SELECT e.root_key, s.headword_bw FROM lane_root_link l "
                                "JOIN dict_entry e ON e.id = l.entry_id "
                                "JOIN dict_segment s ON s.entry_id = e.id AND s.seq = 1 "
                                "WHERE l.root_bw = 'mnn'").fetchall()
            self.assertEqual(links, [("mn", "man~a Ealayohi")])
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
