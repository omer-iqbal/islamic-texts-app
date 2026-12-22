"""Tests for word_forms.py. The spelling cases are the same as the app's test/lookup_test.dart."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import word_forms  # noqa: E402

# (word, normalized, bare): kitab with vowels; wasla alif and tatweel; alif maqsura; a combining
# hamza; alif madda decomposed; a dagger alif.
CASES = [
    ("\u0643\u0650\u062A\u064E\u0627\u0628\u064C", "\u0643\u0650\u062A\u064E\u0627\u0628\u064C",
     "\u0643\u062A\u0627\u0628"),
    ("\u0671\u0644\u0640\u0644\u0651\u064E\u0647", "\u0627\u0644\u0644\u0651\u064E\u0647", "\u0627\u0644\u0644\u0647"),
    ("\u0641\u0650\u0649", "\u0641\u0650\u064A", "\u0641\u064A"),
    ("\u0627\u0654\u0645\u0631", "\u0623\u0645\u0631", "\u0627\u0645\u0631"),
    ("\u0627\u0653\u0645\u064E\u0646\u064E", "\u0622\u0645\u064E\u0646\u064E", "\u0627\u0645\u0646"),
    ("\u0647\u064E\u0670\u0630\u064E\u0627", "\u0647\u064E\u0670\u0630\u064E\u0627", "\u0647\u0630\u0627"),
]


class SpellingTests(unittest.TestCase):
    def test_cases(self):
        for word, norm, b in CASES:
            self.assertEqual(word_forms.normalized(word), norm)
            self.assertEqual(word_forms.bare(word), b)


class BuildTests(unittest.TestCase):
    def test_index(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "hadith.sqlite"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE hadith_text (hadith_key TEXT PRIMARY KEY, words TEXT NOT NULL)")
            con.execute("CREATE TABLE hadith_analysis (id INTEGER PRIMARY KEY, source TEXT NOT NULL, "
                        "segments TEXT NOT NULL)")
            kitab, bikitab = "\u0643\u0650\u062A\u064E\u0627\u0628\u064D", "\u0628\u0650\u0643\u0650\u062A\u064E\u0627\u0628\u064D"
            stem = "STEM\tN\t\u0643\u0650\u062A\u064E\u0627\u0628\u064D\tL\tktb\t\u0643\u062A\u0628\t"
            con.executemany("INSERT INTO hadith_analysis VALUES (?, 'x', ?)", [
                (1, stem), (2, "PREFIX\tP\t\u0628\u0650\t\t\t\t\n" + stem), (3, stem)])
            # kitab: analysis 1 twice and 3 once; bi-kitab: analysis 2; one word without an analysis
            words = [f"{kitab}\t\t\t\t1", f"{kitab}\t\t\t\t1", f"{kitab}\t\t\t\t3", f"{bikitab}\t\t\t\t2", "x\t\t\t\t"]
            con.execute("INSERT INTO hadith_text VALUES ('h1', ?)", ("\n".join(words),))
            con.commit()
            con.close()
            counts = word_forms.build(db)
            con = sqlite3.connect(db)
            rows = dict(((k, f), a) for k, f, a in con.execute("SELECT kind, form, analyses FROM word_form"))
            con.close()
        self.assertEqual(rows[("v", kitab)], "1*2 3*1")
        self.assertEqual(rows[("b", "\u0643\u062A\u0627\u0628")], "1*2 3*1")
        self.assertEqual(rows[("b", "\u0628\u0643\u062A\u0627\u0628")], "2*1")
        self.assertEqual(rows[("s", "\u0643\u062A\u0627\u0628")], "1*2 2*1 3*1")
        self.assertEqual(counts, {"hadith.word_form.v": 2, "hadith.word_form.b": 2, "hadith.word_form.s": 1})

    def test_at_most_max_analyses(self):
        from collections import Counter
        c = Counter({i: 100 - i for i in range(1, 20)})
        self.assertEqual(len(word_forms._pack(c).split()), word_forms.MAX_ANALYSES)
        self.assertTrue(word_forms._pack(c).startswith("1*99 2*98"))


if __name__ == "__main__":
    unittest.main()
