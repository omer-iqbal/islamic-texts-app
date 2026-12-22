"""Tests for t04_qul_tafsir_import.py: QUL's groups read strictly, keys, links, the proof, editions.csv.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_t04_qul*"
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import t04_qul_tafsir_import as t4  # noqa: E402
from t01_tafsir_import import EDITION_FIELDS, merge_editions, read_records  # noqa: E402
from t02_tafsir_db import check_links, link_rows, passage_rows  # noqa: E402

# QUL's rows: (ayah_key, group_ayah_key, from_ayah, to_ayah, ayah_keys, text). A group's text and
# range are on its first row; the group at 1:3 runs on into surah 2.
ROWS = [
    ("1:1", "1:1", "1:1", "1:2", "1:1,1:2", "<p>one</p>"),
    ("1:2", "1:1", "", "", "", ""),
    ("1:3", "1:3", "1:3", "2:1", "1:3,2:1", '<p lang="en">two <quran ref="/2/1-1">q</quran></p>'),
    ("2:1", "1:3", "", "", "", ""),
    ("2:2", "2:2", "2:2", "2:2", "2:2", "<p>three</p>"),
]


class Groups(unittest.TestCase):
    def test_groups_keys_and_links(self):
        groups = t4.qul_groups(ROWS)
        self.assertEqual([g["ayahs"] for g in groups], [[(1, 1), (1, 2)], [(1, 3), (2, 1)], [(2, 2)]])
        self.assertEqual([t4.place_of(g["ayahs"]) for g in groups], ["1:1-2", "1:3", "2:2"])
        self.assertEqual([(r["surah"], r["ayah"], r["place"], r["how"]) for r in t4.links_of(groups)], [
            (1, 1, "1:1-2", "passage"), (1, 2, "1:1-2", "passage"), (1, 3, "1:3", "passage"),
            (2, 1, "1:3", "continued"), (2, 2, "2:2", "passage")])

    def test_the_text_is_stored_unchanged_and_proved(self):
        groups = t4.qul_groups(ROWS)
        files = t4.edition_files(groups)
        self.assertEqual(sorted(files), ["001.md", "002.md", "links.csv"])
        self.assertEqual(read_records(files["001.md"])[1], ("1:3", ROWS[2][5]))
        self.assertEqual(t4.prove(groups, files), [])
        broken = dict(files, **{"002.md": files["002.md"].replace("three", "thre")})
        self.assertNotEqual(t4.prove(groups, broken), [])

    def test_t02_accepts_what_t04_writes(self):
        files = t4.edition_files(t4.qul_groups(ROWS))
        passages = passage_rows("x", [(n, files[n]) for n in ("001.md", "002.md")])
        links = link_rows("x", files["links.csv"])
        self.assertEqual(check_links(passages, links, [(1, 1), (1, 2), (1, 3), (2, 1), (2, 2)]), [])

    def test_anything_the_format_does_not_allow_stops(self):
        bad = {
            "out of order": [ROWS[1], ROWS[0]] + ROWS[2:],
            "text on a later row": [ROWS[0], ROWS[1][:5] + ("<p>x</p>",)] + ROWS[2:],
            "a group not yet started": [ROWS[0], ("1:2", "1:3", "", "", "", "")] + ROWS[2:],
            "a first row without text": [ROWS[0][:5] + ("",)] + ROWS[1:],
            "ayah_keys not the rows": [ROWS[0][:4] + ("1:1",) + ROWS[0][5:]] + ROWS[1:],
            "a group broken by another": [ROWS[0], ("1:2", "1:2", "1:2", "1:2", "1:2", "<p>x</p>"),
                                          ("1:3", "1:1", "", "", "", "")],
        }
        for name, rows in bad.items():
            with self.assertRaises(ValueError, msg=name):
                t4.qul_groups(rows)
        with self.assertRaises(ValueError):
            t4.edition_files(t4.qul_groups([("1:1", "1:1", "1:1", "1:1", "1:1", "a\nb")]))


class Editions(unittest.TestCase):
    def test_other_rows_are_kept(self):
        head = ",".join(EDITION_FIELDS)
        old = head + "\na,w,t,au,p,s,1,h,anchor,\nb,w,t,au,p,s,2,h,anchor,\n"
        row = dict(zip(head.split(","), ["b", "w2", "t", "au", "p", "s", "", "h", "qul_groups", ""]))
        new = merge_editions(old, [row, dict(row, edition_id="c")])
        self.assertEqual([line.split(",")[:2] for line in new.splitlines()[1:]], [["a", "w"], ["b", "w2"], ["c", "w2"]])


if __name__ == "__main__":
    unittest.main()
