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
from unittest import mock

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import common  # noqa: E402

t07 = common.load_script("07_lane_links.py")

# Buckwalter to Arabic for the letters these cases use (QAC writes hamza as alif).
AR = {"m": "\u0645", "n": "\u0646", "s": "\u0633", "l": "\u0644", "h": "\u0647", "d": "\u062F",
      "y": "\u064A", "T": "\u0637", "E": "\u0639", "Y": "\u0649", "b": "\u0628", "w": "\u0648", "k": "\u0643", "z": "\u0632",
      "H": "\u062D", "j": "\u062C", "D": "\u0636", "q": "\u0642", "A": "\u0627", "^": ""}


def A(codes: str) -> str:
    """Arabic from code points (no Arabic letters in this file)."""
    return "".join(chr(int(c, 16)) for c in codes.split())


def ar(bw: str) -> str:
    """Arabic letters of a key; Lane's A^ is alif with hamza, QAC's A a bare alif."""
    return "".join("\u0623" if c == "#" else AR.get(c, "") for c in bw.replace("A^", "#"))


# QAC root -> words; Lane entries (id, key); passages (id, entry, headword key)
QAC = {"mnn": 9, "sAl": 5, "hdy": 7, "bwA": 3, "kbkb": 1, "zlzl": 2, "mlA": 4, "Hyy": 6,
       "ydy": 8, "ndw": 2, "jhl": 3, "dhq": 1, "kll": 2, "qsT": 3, "HTb": 2, "Alh": 5, "Elm": 2}
LANE = [(1, "mn"), (2, "sA^l"), (3, "hdY"), (4, "bwA"), (5, "bwA^"), (6, "kbkb"), (7, "kb"), (8, "zl"),
        (9, "mlA^a"), (10, "HY"), (11, "yd"), (12, "ndY"), (13, "nd"), (14, "jhD"), (15, "kl"), (16, "kl"),
        (17, "qsT"), (18, "HTb"), (19, "Alh"), (20, "Elm")]
# (id, entry, seq, itype, headword_bw, headword_ar)
PASSAGES = [
    (100, 14, 1, "", "jhD", ""), (101, 14, 9, "", "jhl", ""),
    (102, 1, 1, "1", "man~a Ealayohi", A("0645 064E 0646 0651 064E 0020 0639 064E 0644 064E 064A 0652 0647 0650")),
    (110, 17, 1, "1", "qasaTa", A("0642 064E 0633 064E 0637 064E")),           # verb
    (111, 17, 2, "", "qsoTN", A("0642 0633 0652 0637 064C")),                  # noun, Perseus left out a vowel
    (112, 17, 3, "", "qaAsiTN", A("0642 064E 0627 0633 0650 0637 064C")),      # active participle
    (120, 18, 1, "1", "HaTaba", A("062D 064E 0637 064E 0628 064E")),           # verb
    (121, 18, 2, "", "HaTabN", A("062D 064E 0637 064E 0628 064C")),            # noun, same letters
    (130, 19, 1, "", "All~`hu", A("0627 0644 0644 0651 0670 0647 064F")),      # Lane's small alif
    (140, 20, 1, "", "EalamN", A("0639 064E 0644 064E 0645 064C")),            # short a: a sign
    (141, 20, 2, "", "AlEaAlamu", A("0627 0644 0639 064E 0627 0644 064E 0645 064F")),  # long a: the world
]
# word stems: (key, lemma_bw, lemma_ar, pos, features, root)
STEMS = [
    ("74:6:2", "man~a", A("0645 064E 0646 0651 064E"), "V", "STEM|POS:V|IMPF", "mnn"),
    ("72:15:2", "qa`siTuwn", A("0642 064E 0670 0633 0650 0637 064F 0648 0646"), "N", "STEM|POS:N|ACT|PCPL", "qsT"),
    ("9:9:1", "qisoT", A("0642 0650 0633 0652 0637"), "N", "STEM|POS:N", "qsT"),
    ("72:15:5", "HaTab", A("062D 064E 0637 064E 0628"), "N", "STEM|POS:N", "HTb"),
    ("9:9:2", "HaTiyb", A("062D 064E 0637 0650 064A 0628"), "N", "STEM|POS:N", "HTb"),
    ("1:2:2", "{ll~ah", A("0671 0644 0644 064E 0651 0647"), "PN", "STEM|POS:PN", "Alh"),
    ("1:2:4", "Ea`lamiyn", A("0639 064E 0670 0644 064E 0645 0650 064A 0646"), "N", "STEM|POS:N", "Elm"),
    ("9:9:3", "mamonuwn", A("0645 064E 0645 0652 0646 064F 0648 0646"), "N", "STEM|POS:N|PASS|PCPL", "mnn"),
    ("9:9:4", "kaHiyl", A("0643 064E 062D 0650 064A 0644"), "N", "STEM|POS:N", "dhq"),  # root not in Lane
]


def make_db(path: Path, qac=QAC, lane=LANE, lane_ar=None, stems=STEMS) -> None:
    con = sqlite3.connect(path)
    with con:
        con.executescript("""
            CREATE TABLE root(root_bw TEXT, root_ar TEXT);
            CREATE TABLE word(word_id INTEGER PRIMARY KEY, surah_no INT, ayah_no INT, word_position INT);
            CREATE TABLE word_root(word_id INT, root TEXT, source TEXT, is_primary INT, note TEXT);
            CREATE TABLE dict_entry_root(entry_id INT, root_bw TEXT, root_ar TEXT, is_quasi INT);
            CREATE TABLE dict_segment(id INT, entry_id INT, seq INT, headword_bw TEXT, headword_ar TEXT,
                                      itype TEXT, source_ref TEXT, page TEXT, body_html TEXT);
            CREATE TABLE morph(word_id INT, segment_no INT, segment_type TEXT, pos TEXT, form_ar TEXT,
                               lemma_bw TEXT, root_bw TEXT, features TEXT);
            CREATE TABLE lemma(lemma_bw TEXT, lemma_ar TEXT);
        """)
        ids = {k: i for i, k in enumerate(dict.fromkeys(k for k, *_ in stems), start=1)}
        con.executemany("INSERT INTO word VALUES (?,?,?,?)", [(i, *map(int, k.split(":"))) for k, i in ids.items()])
        con.executemany("INSERT INTO morph VALUES (?, 1, 'STEM', ?, '', ?, ?, ?)",
                        [(ids[k], pos, lb, root, f) for k, lb, _, pos, f, root in stems])
        con.executemany("INSERT INTO morph VALUES (?, 0, 'PREFIX', 'CONJ', '', NULL, NULL, 'PREFIX')",
                        [(ids[k],) for k, *_ in stems])
        con.executemany("INSERT INTO lemma VALUES (?,?)", [(lb, la) for _, lb, la, *_ in stems if la is not None])
        con.executemany("INSERT INTO root VALUES (?,?)", [(r, ar(r)) for r in qac])
        con.executemany("INSERT INTO word_root VALUES (?,?, 'QAC', 1, NULL)",  # word counts per root
                        [(1000 + i, r) for r, n in qac.items() for i in range(n)])
        clean = {k: k.replace("a", "") for _, k in lane}
        con.executemany("INSERT INTO dict_entry_root VALUES (?,?,?,0)",
                        [(e, k, (lane_ar or {}).get(e, ar(clean[k]))) for e, k in lane])
        con.executemany("INSERT INTO dict_segment VALUES (?,?,?,?,?,?,'','','')",
                        [(i, e, seq, hb, har, it) for i, e, seq, it, hb, har in PASSAGES])
    con.close()


# lane_word_link with each word's key s:a:w
LINKS = ("(SELECT x.surah_no || ':' || x.ayah_no || ':' || x.word_position AS word_key, l.* "
         "FROM lane_word_link l JOIN word x USING (word_id))")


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
        cls.words = {}
        for key, _, sid, rule, rank in con.execute(
                f"SELECT word_key, segment_no, segment_id, rule, rank FROM {LINKS} ORDER BY 1, 5"):
            cls.words.setdefault(key, []).append((sid, rule))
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


    # ---- step 2: word stem -> passage
    def test_verb_by_form(self):  # 74:6 tamnun
        self.assertEqual(self.words["74:6:2"], [(102, "verb_form")])

    def test_sound_plural_lemma_finds_the_singular(self):  # 72:15 al-qasitun -> qasit
        self.assertEqual(self.words["72:15:2"], [(112, "headword")])

    def test_noun_passage_before_verb_passage(self):  # hatab: noun, not the verb hataba
        self.assertEqual(self.words["72:15:5"], [(121, "headword")])

    def test_long_a_fallback(self):  # Allah: Lane writes the long a
        self.assertEqual(self.words["1:2:2"], [(130, "headword")])

    def test_long_a_kept_apart_from_short_a(self):  # al-alamin: the world, not a sign
        self.assertEqual(self.words["1:2:4"], [(141, "headword")])

    def test_participle_goes_to_its_verb_form(self):
        self.assertEqual(self.words["9:9:3"], [(102, "participle_verb_form")])

    def test_letters_only_is_its_own_rule(self):
        self.assertEqual(self.words["9:9:1"], [(111, "headword_letters")])

    def test_no_passage_and_no_root(self):
        self.assertNotIn("9:9:2", self.words)
        self.assertNotIn("9:9:4", self.words)
        report = (self.db.parent / "r" / "07_lane_links.md").read_text(encoding="utf-8")
        self.assertIn("| `HaTiyb` | 1 |", report)


class WordRulesV13(unittest.TestCase):
    """v1.3: sukun and the Quran's long-vowel mark, Lane's unnumbered Form I, words found in a passage's text."""

    def test_sukun_and_long_vowel_mark_ignored(self):
        quran = A("0633 064F 0648 0653 0621")          # suw' with the Quran's long-vowel mark
        lane = A("0633 064F 0648 0652 0621 064C")      # suwo'N as Lane writes it
        self.assertEqual(t07.headword_form(quran), t07.headword_form(lane))

    def test_waw_with_fatha_before_small_alif_is_a_consonant(self):
        rawaasi = A("0631 064E 0648 064E 0670 0633 0650 0649 064E")   # rawa`siY (v1.6: final Y read as ya)
        self.assertEqual(t07.headword_form(rawaasi), A("0631 064E 0648 064E 0627 0633 0650 064A"))
        salaat = A("0635 064E 0644 064E 0648 0670 0629")              # Salaw`p: waw is the long a
        self.assertEqual(t07.headword_form(salaat), A("0635 064E 0644 064E 0627 0629"))

    def test_manqus_matches_lane_indefinite(self):
        quran = A("0631 064E 0648 064E 0670 0633 0650 0649")
        lane = A("0631 064E 0648 064E 0627 0633 064D")                 # rawaasin
        self.assertIn(t07.headword_form(lane), t07.manqus(t07.headword_form(quran), quran))
        nabiy = A("0646 064E 0628 0650 064A 0651")                      # nabiyy: no
        self.assertEqual(t07.manqus(t07.headword_form(nabiy), nabiy), set())

    def test_broken_plural_patterns(self):
        S = t07.Stem
        bp = lambda lb: t07.broken_plural(S("k", 1, "N", [], lb, "", "r"))  # noqa: E731
        self.assertTrue(bp("rawa`siY"))
        self.assertTrue(bp("fuj~aAr"))
        self.assertFalse(bp("gaAlib"))
        self.assertFalse(bp("m~usotaqiym"))

    def test_alif_madda_still_hamza_fatha_alif(self):
        self.assertEqual(t07.headword_form(A("0622 0645 064E 0646")), A("0621 064E 0627 0645 064E 0646"))

    def stems_and_passages(self):
        P, S = t07.Passage, t07.Stem
        passages = {
            1: [P(1, 1, 1, "", set(), set(), "raA^aY"), P(2, 1, 2, "2", set(), set(), "raA^~ayotuhu")],
            2: [P(3, 2, 1, "", set(), set(), "dayorN"), P(4, 2, 2, "", set(), set(), "day~aArN")],
        }
        bodies = {
            3: 'a convent; <span class="ar" data-bw="x">' + A("062F 064E 064A 0652 0631") + '</span>',
            4: 'pl. <span class="ar" data-bw="x">' + A("062F 064E 064A 0651 064E 0627 0631 064F 0648 0646") + '</span>'
               ' and <span class="ar" data-bw="y">' + A("062F 064E 064A 0652 0631") + '</span>',
        }
        stems = [
            S("1:1:1", 1, "V", ["STEM", "POS:V", "PERF"], "ra'aA", A("0631 064E 0623 064E 0649"), "rAy"),
            S("1:1:2", 1, "V", ["STEM", "POS:V", "PERF", "(III)"], "raA'aA", A("0631 064E 0627 0621 064E 0649"), "rAy"),
            S("1:1:3", 1, "N", ["STEM", "POS:N", "MP"], "day~aAruwn",
              A("062F 064E 064A 0651 064E 0627 0631 064F 0648 0646"), "dyr"),
            S("1:1:4", 1, "N", ["STEM", "POS:N"], "xyz", A("062E 064E 064A 0652 0632"), "dyr"),
        ]
        return stems, {"rAy": [(1, None)], "dyr": [(2, None)]}, passages, bodies

    def test_form_one_is_the_unnumbered_first_passage(self):
        stems, links, passages, bodies = self.stems_and_passages()
        rows, stats, _ = t07.link_words(stems, links, passages, bodies)
        got = {r[0]: (r[2], r[3]) for r in rows}
        self.assertEqual(got["1:1:1"], (1, "verb_form"))
        self.assertNotIn("1:1:2", got)  # Form III: no passage, no guess
        self.assertEqual(stats["no passage (whole entry)"], 2)

    def test_first_passage_that_is_a_noun_is_not_a_verb(self):
        _, _, passages, _ = self.stems_and_passages()
        self.assertFalse(t07.first_verb_passage(passages[2][0], passages[2]))

    def test_word_in_passage_text_prefers_after_pl(self):
        stems, links, passages, bodies = self.stems_and_passages()
        bodies[3] += ' pl. <span class="ar" data-bw="z">' + A("062F 064E 064A 0651 064E 0627 0631 064F 0648 0646") + '</span>'
        bodies[4] = bodies[4].replace("pl. ", "also ")
        rows, _, _ = t07.link_words(stems, links, passages, bodies)
        self.assertIn(("1:1:3", 1, 3, "listed_in_text", 1), rows)

    def test_word_in_passage_text_without_pl(self):
        stems, links, passages, bodies = self.stems_and_passages()
        bodies[4] = bodies[4].replace("pl. ", "also ")
        rows, _, _ = t07.link_words(stems, links, passages, bodies)
        self.assertIn(("1:1:3", 1, 4, "in_passage_text", 1), rows)

    def test_broken_plural_listed_beats_loose_headword(self):
        # arhaam (wombs, pl. of rahim) must not go to arham (most merciful)
        P, S = t07.Passage, t07.Stem
        arham = A("0623 064E 0631 0652 062D 064E 0645 064F")
        arhaam = A("0623 064E 0631 0652 062D 064E 0627 0645")
        passages = {9: [P(1, 9, 1, "", {t07.headword_form(A("0631 064E 062D 0650 0645 064C"))}, set()),
                        P(2, 9, 2, "", t07.headwords(arham), t07.headwords(arham, True))]}
        bodies = {1: 'the womb; pl. <span class="ar" data-bw="A^aroHaAmN">' + arhaam + A("064C") + '</span>',
                  2: 'most merciful'}
        stems = [S("3:6:5", 2, "N", ["STEM", "POS:N", "MP"], ">aroHaAm", arhaam, "rHm")]
        rows, stats, _ = t07.link_words(stems, {"rHm": [(9, None)]}, passages, bodies)
        self.assertEqual(rows, [("3:6:5", 2, 1, "listed_in_text", 1)])
        rows, _, _ = t07.link_words(stems, {"rHm": [(9, None)]}, passages, {})
        self.assertEqual(rows, [])  # no text: not arham either, whose long a is missing

    def test_loose_match_still_forgives_quran_spelling(self):
        # Allah: QAC leaves out the long a that Lane writes
        P, S = t07.Passage, t07.Stem
        lane = A("0627 0644 0644 0651 064E 0627 0647 064F")
        quran = A("0627 0644 0644 0651 064E 0647")
        passages = {9: [P(1, 9, 1, "", t07.headwords(lane), t07.headwords(lane, True), "All~`hu")]}
        stems = [S("1:1:2", 1, "PN", ["STEM", "POS:PN"], "{ll~ah", quran, "Alh")]
        rows, _, _ = t07.link_words(stems, {"Alh": [(9, None)]}, passages, {})
        self.assertEqual([r[2:4] for r in rows], [(1, "headword")])


class CrossReferences(unittest.TestCase):
    """Step 3: "see ..." in a passage, resolved to the passage it points to."""

    @staticmethod
    def span(bw: str, codes: str) -> str:
        return f'<span class="ar" data-bw="{bw}">{A(codes)}</span>'

    def resolve(self, body: str, at: int = 2) -> list[tuple]:
        P = t07.Passage
        rijz = A("0631 0650 062C 0652 0632 064C")
        passages = {
            1: [P(1, 1, 1, "1", set(), set()), P(2, 1, 2, "", set(), set()),
                P(3, 1, 3, "", {t07.headword_form(rijz)}, set()), P(4, 1, 4, "4", set(), set())],
            2: [P(5, 2, 1, "1", set(), set()), P(6, 2, 2, "4", set(), set())],
        }
        bodies = {at: body}
        rows, _ = t07.find_refs(passages, bodies, {"hjr": {2}})
        return [(r[1], r[2], r[3]) for r in rows]

    def test_next_paragraph(self):  # 74:5 al-rujz: "see the next paragraph, in four places"
        self.assertEqual(self.resolve("a meaning: see the next paragraph, in four places."), [(3, "next", "")])

    def test_preceding_paragraph(self):
        self.assertEqual(self.resolve("see the next preceding paragraph."), [(1, "previous", "")])

    def test_verb_form(self):  # "see 1, in two places"
        self.assertEqual(self.resolve("see 1, in two places; and see also 4."), [(1, "form", "1"), (4, "form", "4")])

    def test_word(self):
        self.assertEqual(self.resolve("see " + self.span("rijozN", "0631 0650 062C 0652 0632 064C") + "."),
                         [(3, "word", A("0631 0650 062C 0652 0632 064C"))])

    def test_form_in_other_root(self):
        self.assertEqual(self.resolve("see 4 in art. " + self.span("hjr", "0647 062C 0631") + "."),
                         [(6, "form_art", "4")])

    def test_self_and_unknown_not_stored(self):
        self.assertEqual(self.resolve("see 4 and see 9 and see 1 in art. " + self.span("xyz", "0632"), at=4), [])

    def test_one_row_per_target(self):
        self.assertEqual(self.resolve("see the next paragraph; and see the next paragraph again."), [(3, "next", "")])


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

    def test_lemma_missing(self):
        make_db(self.db, stems=STEMS + [("9:9:9", "xyz", None, "N", "STEM|POS:N", "qsT")])
        self.assert_fails("lemmas:")

    def test_missing_table(self):
        sqlite3.connect(self.db).close()
        self.assert_fails("inputs:")


@unittest.skipUnless(common.CONTENT_DB.exists(), "full build not present")
class ReviewFixesV16(unittest.TestCase):
    """v1.6: the fixes of code/docs/lane-linking-review.md (class numbers as there)."""

    @staticmethod
    def link(stem, *passages, bodies=None):
        rows, _, _ = t07.link_words([stem], {stem.root: [(9, None)]}, {9: list(passages)}, bodies or {})
        return [r[2] for r in sorted(rows, key=lambda r: r[4])], rows

    def test_case_ending_after_hamza_seat(self):              # 4: naba> vs nabaA^N
        self.assertEqual(t07.headword_form(A("0646 064E 0628 064E 0623")),
                         t07.headword_form(A("0646 064E 0628 064E 0623 064C")))

    def test_kursi_hamza(self):                                # 4: say~i_#ap vs say~iy^apN
        self.assertEqual(t07.headword_form(A("0633 064E 064A 0651 0650 0640 0654 064E 0629")),
                         t07.headword_form(A("0633 064E 064A 0651 0650 0626 064E 0629 064C")))

    def test_madda_sign_before_hamza_and_shadda(self):         # 3: samaA^' / daA^b~ap
        self.assertEqual(t07.headword_form(A("0633 064E 0645 064E 0627 0653 0621")),
                         t07.headword_form(A("0633 064E 0645 064E 0627 0621 064C")))
        self.assertEqual(t07.headword_form(A("062F 064E 0627 0653 0628 0651 064E 0629")),
                         t07.headword_form(A("062F 064E 0627 0628 0651 064E 0629 064C")))
        self.assertEqual(t07.headword_form(A("0622 0645 064E 0646")), A("0621 064E 0627 0645 064E 0646"))

    def test_tanween_before_final_alif_maqsura(self):         # 3: hudFY
        self.assertEqual(t07.headword_form(A("0647 064F 062F 064B 0649")),
                         t07.headword_form(A("0647 064F 062F 064E 0649")))

    def test_final_ya_written_alif_maqsura(self):             # 3: Earabiy~ vs EarabiY~N
        self.assertEqual(t07.headword_form(A("0639 064E 0631 064E 0628 0650 064A 0651")),
                         t07.headword_form(A("0639 064E 0631 064E 0628 0650 0649 0651 064C")))

    def test_vowel_on_wasl_alif(self):                         # 3: {som vs AisomN
        self.assertEqual(t07.headword_form(A("0671 0633 0652 0645")),
                         t07.headword_form(A("0627 0650 0633 0652 0645 064C")))

    def test_final_shadda_ranks_rabb_first(self):              # 1
        rabo = t07.make_passage(1, 9, 8, "", A("0631 064E 0628 0652"), "rabo")
        rabb = t07.make_passage(2, 9, 11, "", A("0631 064E 0628 0651 064C"), "rab~N")
        st = t07.Stem("1:2:3", 1, "N", ["STEM", "POS:N"], "rab~", A("0631 064E 0628 0651"), "rbb")
        self.assertEqual(self.link(st, rabo, rabb)[0], [2])

    def test_verb_headword_is_not_an_adjective(self):          # 6: >aHal~a vs A^aHal~u
        adj = t07.make_passage(1, 9, 26, "", A("0623 064E 062D 064E 0644 0651 064F"), "A^aHal~u")
        st = t07.Stem("2:275:1", 1, "V", ["STEM", "POS:V", "PERF", "(IV)"], ">aHal~a",
                      A("0623 064E 062D 064E 0644 0651 064E"), "Hll")
        self.assertEqual(self.link(st, adj)[1], [])

    def test_noun_is_not_a_form_iv_verb(self):                 # 6: >awolaY` vs A^awolaY (Form 4)
        verb = t07.make_passage(1, 9, 4, "4", A("0623 064E 0648 0652 0644 064E 0649"), "A^awolaY")
        st = t07.Stem("3:68:2", 1, "N", ["STEM", "POS:N"], ">awolaY`",
                      A("0623 064E 0648 0652 0644 064E 0649 0670"), "wly")
        self.assertNotIn(1, self.link(st, verb)[0])

    def test_letters_with_other_vowels_are_another_word(self):  # 2: hudFY vs hadoYN; text names hudFY
        hady = t07.make_passage(1, 9, 5, "", A("0647 064E 062F 0652 0649 064C"), "hadoYN")
        other = t07.make_passage(2, 9, 6, "", A("0647 064F 0648 064E"), "huwa")
        body = {2: 'he is rightly directed: <span class="ar" data-bw="hudFY">'
                   + A("0647 064F 062F 064B 0649") + '</span>'}
        st = t07.Stem("2:2:5", 1, "N", ["STEM", "POS:N"], "hudFY", A("0647 064F 062F 064B 0649"), "hdy")
        self.assertEqual(self.link(st, hady, other, bodies=body)[0], [2])

    def test_long_a_is_not_forgiven_against_a_kasra(self):    # 11: qiya`map vs qiymapN
        qiyma = t07.make_passage(1, 9, 13, "", A("0642 0650 064A 0645 064E 0629 064C"), "qiymapN")
        st = t07.Stem("2:85:40", 1, "N", ["STEM", "POS:N"], "qiya`map",
                      A("0642 0650 064A 064E 0670 0645 064E 0629"), "qwm")
        self.assertEqual(self.link(st, qiyma)[1], [])

    def test_lane_long_a_forgiven_only_as_small_alif(self):   # 11: Ealaqap vs EalaAqapN
        alaaqa = t07.make_passage(1, 9, 3, "", A("0639 064E 0644 064E 0627 0642 064E 0629 064C"), "EalaAqapN")
        st = t07.Stem("96:2:4", 1, "N", ["STEM", "POS:N"], "Ealaqap", A("0639 064E 0644 064E 0642 064E 0629"), "Elq")
        self.assertEqual(self.link(st, alaaqa)[1], [])

    def test_lane_key_apostrophe_after_alif(self):            # 7
        self.assertEqual(t07.lane_key("mrA'"), "mrA^")
        self.assertEqual(t07.lane_root_ar("mrA^"), A("0645 0631 0623"))

    def test_see_noun_goes_to_noun_passage(self):              # 12: "see EatabN"
        verb = t07.make_passage(1, 9, 1, "1", A("0639 064E 062A 064E 0628 064E"), "Eataba")
        cite = t07.make_passage(2, 9, 4, "", "", "x")
        noun = t07.make_passage(3, 9, 11, "", A("0639 064E 062A 064E 0628 064C"), "EatabN")
        bodies = {2: 'see <span class="ar" data-bw="EatabN">' + A("0639 064E 062A 064E 0628 064C") + '</span>'}
        rows, _ = t07.find_refs({9: [verb, cite, noun]}, bodies, {})
        self.assertEqual([(r[0], r[1]) for r in rows], [(2, 3)])

    def test_singular_noun_in_uwn_ranks_its_own_passage_first(self):   # 8: z~ayotuwn
        zayt = t07.make_passage(1, 9, 3, "", A("0632 064E 064A 0652 062A 064C"), "zayotN")
        zaytun = t07.make_passage(2, 9, 4, "", A("0632 064E 064A 0652 062A 064F 0648 0646 064C"), "zayotuwnN")
        st = t07.Stem("6:99:40", 1, "N", ["STEM", "POS:N", "INDEF"], "z~ayotuwn",
                      A("0632 064E 064A 0652 062A 064F 0648 0646"), "zyt")
        self.assertEqual(self.link(st, zayt, zaytun)[0][0], 2)

    def test_noun_passage_before_particle(self):               # 8: n~aEam: naEamN before naEamo
        yes = t07.make_passage(1, 9, 2, "", A("0646 064E 0639 064E 0645 0652"), "naEamo")
        cattle = t07.make_passage(2, 9, 9, "", A("0646 064E 0639 064E 0645 064C"), "naEamN")
        st = t07.Stem("6:136:9", 1, "N", ["STEM", "POS:N"], "n~aEam", A("0646 064E 0639 064E 0645"), "nEm")
        self.assertEqual(self.link(st, yes, cattle)[0][0], 2)

    def test_plural_or_dual(self):                             # 9, 10
        self.assertTrue(t07.plural_or_dual(["STEM", "POS:N", "MP"]))
        self.assertTrue(t07.plural_or_dual(["STEM", "POS:N", "3MD"]))
        self.assertFalse(t07.plural_or_dual(["STEM", "POS:N", "MS", "VN"]))

    def test_verbal_noun_before_listed_homograph(self):       # 10: $iqaAq is not pl. of $uq~ap
        shuqqa = t07.make_passage(1, 9, 20, "", A("0634 064F 0642 0651 064E 0629 064C"), "$uq~apN")
        form3 = t07.make_passage(2, 9, 12, "3", A("0634 064E 0627 0642 0651 064E 0647 064F"), "$Aq~hu")
        shiqaaq = A("0634 0650 0642 064E 0627 0642")
        body = {1: 'a piece; pl. <span class="ar" data-bw="$iqaAqN">' + shiqaaq + A("064C") + '</span>'}
        st = t07.Stem("2:137:12", 1, "N", ["STEM", "POS:N", "VN", "(III)"], "$iqaAq", shiqaaq, "$qq")
        self.assertEqual(self.link(st, shuqqa, form3, bodies=body)[1], [("2:137:12", 1, 2, "participle_verb_form", 1)])
        st.features = ["STEM", "POS:N", "VN", "(III)", "MP"]       # a plural keeps the listed passage
        self.assertEqual(self.link(st, shuqqa, form3, bodies=body)[0], [1])

    def test_main_entry_only(self):                            # 13: kitaab, two entries under ktb
        main = [t07.make_passage(i, 9, i, "", A("0643 064E 062A 064E 0628 064E") if i == 1 else "", f"x{i}")
                for i in range(1, 5)]
        main[1] = t07.make_passage(2, 9, 2, "", A("0643 0650 062A 064E 0627 0628 064C"), "kitaAbN")
        stray = t07.make_passage(20, 8, 1, "", A("0643 0650 062A 064E 0627 0628 064C"), "kitaAbN")
        st = t07.Stem("2:2:2", 1, "N", ["STEM", "POS:N"], "kita`b", A("0643 0650 062A 064E 0670 0628"), "ktb")
        rows, _, _ = t07.link_words([st], {"ktb": [(9, None), (8, None)]}, {9: main, 8: [stray]}, {})
        self.assertEqual([r[2] for r in rows], [2])

    def test_particle_not_explained_by_a_verb_form_passage(self):   # 5: kayfa
        form2 = t07.make_passage(1, 9, 2, "2", A("0643 064E 064A 0651 064E 0641 0652 062A 064F 0647 064F"), "kay~afotuhu")
        kayfa = A("0643 064E 064A 0652 0641 064E")
        body = {1: 'I gave it a shape: <span class="ar" data-bw="kayofa">' + kayfa + '</span>'}
        st = t07.Stem("2:28:1", 1, "INTG", ["STEM", "POS:INTG"], "kayof", A("0643 064E 064A 0652 0641"), "kyf")
        self.assertEqual(self.link(st, form2, bodies=body)[1], [])
        st.pos = "N"                                               # a noun may be: the verbal noun, say
        self.assertEqual(self.link(st, form2, bodies=body)[0], [1])

    def test_entry_roots_override(self):                       # 7: dwrd -> dwr, and a stale key fails
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "lane_entry_roots.csv"
            f.write_text("entry_id,source_key,roots,note,reviewed_on\n1782,dwrd,dwr,x,2026-12-11\n",
                         encoding="utf-8")
            fixed, err = t07.entry_roots(f)
            self.assertIsNone(err)
            self.assertEqual(fixed, {1782: ("dwrd", ["dwr"])})
            f.write_text("entry_id,source_key,roots,note,reviewed_on\n1782,dwrd,d-r,x,2026-12-11\n",
                         encoding="utf-8")
            self.assertIn("bad roots", t07.entry_roots(f)[1])
    def test_word_override(self):                              # maA^': passages named, or the whole entry
        st = t07.Stem("2:22:20", 1, "N", ["STEM", "POS:N"], "maA^'", A("0645 064E 0627 0653 0621"), "mwh")
        p = t07.make_passage(31076, 9, 2, "4", A("0623 064E 0645 064E 0627 0647 064E"), "A^amaAha")
        body = {31076: '<span class="ar" data-bw="maA^\'">' + A("0645 064E 0627 0621") + '</span>'}
        rows, stats, _ = t07.link_words([st], {"mwh": [(9, None)]}, {9: [p]}, body, {("maA^'", "N"): []})
        self.assertEqual((rows, stats["override (whole entry)"]), ([], 1))
        rows, _, _ = t07.link_words([st], {"mwh": [(9, None)]}, {9: [p]}, body, {("maA^'", "N"): [31076]})
        self.assertEqual(rows, [("2:22:20", 1, 31076, "override", 1)])
        self.assertIn("outside the entries", t07.check_word_overrides(
            {("maA^'", "N"): [5]}, [st], {"mwh": [(9, None)]}, {9: [p]}))
        self.assertIn("no stem has", t07.check_word_overrides(
            {("maA^'", "V"): []}, [st], {"mwh": [(9, None)]}, {9: [p]}))
        self.assertIsNone(t07.check_word_overrides(
            {("maA^'", "V"): []}, [st], {"mwh": [(9, None)]}, {9: [p]}, partial=True))
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "lane_word_overrides.csv"
            f.write_text("lemma_bw,pos,segment_ids,note,reviewed_on\nmaA^',N,,x,2026-12-11\nmaA^',N,1,x,2026-12-11\n",
                         encoding="utf-8")
            self.assertIn("repeated", t07.word_overrides(f)[1])
            f.write_text("lemma_bw,pos,segment_ids,note,reviewed_on\nmaA^',N,31076 18,x,2026-12-11\n", encoding="utf-8")
            self.assertEqual(t07.word_overrides(f), ({("maA^'", "N"): [31076, 18]}, None))


class FixesV18(unittest.TestCase):
    """v1.8: the user's review of 2026-12-13 (32:12:5, 32:16:1, 32:13:14)."""

    link = staticmethod(ReviewFixesV16.link)

    def test_construct_plural_lemma_finds_the_singular(self):    # 32:12:5 naAkisuwA -> naAkisN
        verb = t07.make_passage(1, 9, 1, "1", A("0646 064E 0643 064E 0633 064E 0647 064F"), "nakasahu")
        noun = t07.make_passage(2, 9, 7, "", A("0646 064E 0627 0643 0650 0633 064C"), "naAkisN")
        st = t07.Stem("32:12:5", 1, "N", ["STEM", "POS:N", "ACT", "PCPL", "MP", "NOM"], "naAkisuwA",
                      A("0646 064E 0627 0643 0650 0633 064F 0648 0627 06DF"), "nks")
        self.assertEqual(self.link(st, verb, noun)[1], [("32:12:5", 1, 2, "headword", 1)])

    def test_untagged_form_vi_verb_by_its_letters(self):          # 32:16:1 tatajaAfaY`: QAC gives no (VI)
        form1 = t07.make_passage(1, 9, 1, "1", A("062C 064E 0641 064E 0627"), "jafaA")
        form6 = t07.make_passage(5, 9, 5, "6", A("062A 062C 0627 0641 0649"), "tjAfY")   # Lane: no vowels
        word = A("062A 064E 062A 064E 062C 064E 0627 0641 064E 0649 0670")
        st = t07.Stem("32:16:1", 1, "V", ["STEM", "POS:V", "IMPF", "3FS"], "tatajaAfaY`", word, "jfw", word)
        self.assertEqual(self.link(st, form1, form6)[1], [("32:16:1", 1, 5, "verb_headword", 1)])
        st.features = ["STEM", "POS:V", "IMPF", "(VI)", "3FS"]      # tagged: its form, as before
        self.assertEqual(self.link(st, form1, form6)[1], [("32:16:1", 1, 5, "verb_form", 1)])
        st.features = ["STEM", "POS:V", "IMPF", "3FS"]
        st.lemma_ar = st.form_ar = A("062C 064E 0641 064E 0627")
        self.assertEqual(self.link(st, form1, form6)[0], [1])      # a Form I word stays Form I

    def test_form_one_word_under_the_form_vi_lemma(self):         # 17:4:11 taEolu, filed under taEa`laY`
        form1 = t07.make_passage(1, 9, 1, "1", A("0639 064E 0644 064E 0627"), "EalaA")
        form6 = t07.make_passage(6, 9, 6, "6", A("062A 0639 0627 0644 0649"), "tEAlY")
        lemma = A("062A 064E 0639 064E 0670 0644 064E 0649 0670")
        st = t07.Stem("17:4:11", 1, "V", ["STEM", "POS:V", "IMPF", "2MP"], "taEa`laY`", lemma, "Elw",
                      A("062A 064E 0639 0652 0644 064F"))
        self.assertEqual(self.link(st, form1, form6)[1], [("17:4:11", 1, 1, "verb_form", 1)])
        st.key, st.form_ar = "10:18:27", lemma                      # ta'aalaa as written: Form VI
        self.assertEqual(self.link(st, form1, form6)[1], [("10:18:27", 1, 6, "verb_headword", 1)])

    def test_form_one_imperfect_is_not_the_unvowelled_form_v(self):   # ta>okuluwn: Form I, not ta>ak~ala
        form1 = t07.make_passage(1, 9, 1, "1", A("0623 064E 0643 064E 0644 064E 0647 064F"), "A^akalahu")
        form5 = t07.make_passage(5, 9, 5, "5", A("062A 0623 0643 0644 0651"), "tA^kl~")
        st = t07.Stem("16:14:5", 1, "V", ["STEM", "POS:V", "IMPF", "2MP"], ">akala",
                      A("0623 064E 0643 064E 0644 064E"), "Akl", A("062A 064E 0623 0652 0643 064F 0644 064F"))
        self.assertEqual(self.link(st, form1, form5)[1], [("16:14:5", 1, 1, "verb_form", 1)])

    def test_untagged_quadriliteral_by_its_headword(self):        # 81:17 EasoEasa, not Form I of Es
        form1 = t07.make_passage(1, 9, 1, "1", A("0639 064E 0633 0651 064E"), "Eas~a")
        rq1 = t07.make_passage(8, 9, 8, "R. Q. 1", A("0639 064E 0633 0652 0639 064E 0633 064E"), "EasoEasa")
        word = A("0639 064E 0633 0652 0639 064E 0633 064E")
        st = t07.Stem("81:17:4", 1, "V", ["STEM", "POS:V", "PERF", "3MS"], "EasoEasa", word, "EsEs", word)
        self.assertEqual(self.link(st, form1, rq1)[1], [("81:17:4", 1, 8, "verb_headword", 1)])

    def test_wasl_imperative_is_not_the_unvowelled_form_iv(self):  # 5:6 {gosilu: Form I, not Agsl
        form1 = t07.make_passage(1, 9, 1, "1", A("063A 064E 0633 064E 0644 064E"), "gasala")
        form4 = t07.make_passage(4, 9, 4, "4", A("0627 063A 0633 0644"), "Agsl")
        st = t07.Stem("5:6:9", 1, "V", ["STEM", "POS:V", "IMPV", "2MP"], "{gosilu",
                      A("0671 063A 0652 0633 0650 0644 064F"), "gsl", A("0671 063A 0652 0633 0650 0644 064F 0648 0627 06DF"))
        self.assertEqual(self.link(st, form1, form4)[1], [("5:6:9", 1, 1, "verb_form", 1)])

    JINN = '<span class="sense" data-type="b" data-n="2">-b2-</span> x <span class="sense" data-type="A" data-n="2">-A2-</span>'

    def test_word_override_for_some_words_of_a_lemma(self):        # 32:13:14 al-jinnati -> jinn, A2
        jinn = t07.make_passage(26789, 9, 8, "", A("062C 0650 0646 0651 064C"), "jin~N")
        jinnah = t07.make_passage(26792, 9, 11, "", A("062C 0650 0646 0651 064E 0629 064C"), "jin~apN")
        la = A("062C 0650 0646 0651 064E 0629")
        jinn_word = t07.Stem("32:13:14", 2, "N", ["STEM", "POS:N", "F", "GEN"], "jin~ap", la, "jnn")
        madness = t07.Stem("23:25:6", 1, "N", ["STEM", "POS:N", "F", "INDEF", "NOM"], "jin~ap", la, "jnn")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "lane_word_overrides.csv"
            head = "lemma_bw,pos,word_keys,segment_ids,sense,note,reviewed_on\n"
            f.write_text(head + "jin~ap,N,32:13:14 114:6:2,26789,A2,x,2026-12-13\n", encoding="utf-8")
            ov, err = t07.word_overrides(f)
            self.assertIsNone(err)
            self.assertEqual(ov, {("jin~ap", "N", "32:13:14"): [26789], ("jin~ap", "N", "114:6:2"): [26789]})
            self.assertEqual(ov.senses[("jin~ap", "N", "32:13:14")], "A2")
            rows, _, _ = t07.link_words([jinn_word, madness], {"jnn": [(9, None)]}, {9: [jinn, jinnah]}, {}, ov)
            self.assertEqual([r[:4] for r in rows], [("32:13:14", 2, 26789, "override"),
                                                     ("23:25:6", 1, 26792, "headword")])
            ov[("jin~ap", "N")] = []                                  # a lemma row: the word's row still wins
            rows, _, _ = t07.link_words([jinn_word, madness], {"jnn": [(9, None)]}, {9: [jinn, jinnah]}, {}, ov)
            self.assertEqual([r[2] for r in rows], [26789])
            for bad in ("jin~ap,N,32:13:14,26789,A,x,d\n",            # not a sense label
                        "jin~ap,N,32:13:14,,A2,x,d\n",                # a sense needs a passage
                        "jin~ap,N,32-13-14,26789,,x,d\n",             # not a word key
                        "jin~ap,N,32:13:14,26789,,x,d\njin~ap,N,32:13:14,26792,,x,d\n"):   # repeated
                f.write_text(head + bad, encoding="utf-8")
                self.assertIn("bad or repeated", t07.word_overrides(f)[1], bad)
        ov = t07.WordOverrides({("jin~ap", "N", "32:13:14"): [26789]})
        ov.senses[("jin~ap", "N", "32:13:14")] = "A3"
        args = ([jinn_word, madness], {"jnn": [(9, None)]}, {9: [jinn, jinnah]})
        self.assertIn("has no sense A3", t07.check_word_overrides(ov, *args, bodies={26789: self.JINN}))
        ov.senses[("jin~ap", "N", "32:13:14")] = "A2"
        self.assertIsNone(t07.check_word_overrides(ov, *args, bodies={26789: self.JINN}))
        ov = t07.WordOverrides({("jin~ap", "N", "7:184:6"): [26789]})
        self.assertIn("word 7:184:6 has no stem", t07.check_word_overrides(ov, *args))

    def test_sense_stored_on_the_override_link(self):              # the app opens the passage there
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "content.sqlite"
            make_db(db)
            con = sqlite3.connect(db)
            with con:
                con.execute("UPDATE dict_segment SET body_html = ? WHERE id = 112", (self.JINN,))
            con.close()
            f = Path(d) / "lane_word_overrides.csv"
            f.write_text("lemma_bw,pos,word_keys,segment_ids,sense,note,reviewed_on\n"
                         "qa`siTuwn,N,72:15:2,112 110,A2,x,2026-12-13\n", encoding="utf-8")
            with mock.patch.object(t07, "WORD_OVERRIDES_FILE", f):
                code, out = run07(db)
            self.assertEqual(code, 0, out)
            con = sqlite3.connect(db)
            got = con.execute(f"SELECT word_key, segment_id, rule, rank, sense FROM {LINKS} "
                              "WHERE sense IS NOT NULL OR word_key = '72:15:2' ORDER BY rank").fetchall()
            con.close()
            self.assertEqual(got, [("72:15:2", 112, "override", 1, "A2"), ("72:15:2", 110, "override", 2, None)])


class HafsWaw(unittest.TestCase):
    def test_lemma_in_the_dictionaries_spelling(self):    # huzuw: Lane and Salmone write huzu'
        self.assertEqual(t07.dictionary_spelling("huzuw", A("0647 064F 0632 064F 0648")),
                         A("0647 064F 0632 064F 0624"))
        self.assertEqual(t07.dictionary_spelling("kufuw", A("0643 064F 0641 064F 0648")),
                         A("0643 064F 0641 064F 0624"))
        self.assertEqual(t07.dictionary_spelling("Eaduw~", A("0639 064E 062F 064F 0648 0651")),
                         A("0639 064E 062F 064F 0648 0651"))
        self.assertIsNone(t07.dictionary_spelling("xyz", None))


class FullBuild(unittest.TestCase):
    def test_74_6_tamnun_links_to_mn(self):
        con = common.connect(common.CONTENT_DB)
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
            if "lane_root_link" not in tables:
                self.skipTest("07 not run on the full build")
            root = con.execute("SELECT root FROM word_root JOIN word USING (word_id) WHERE surah_no = 74 "
                               "AND ayah_no = 6 AND word_position = 2 AND source = 'QAC'").fetchone()
            self.assertEqual(root, ("mnn",))
            links = con.execute("SELECT e.root_key, s.headword_bw FROM lane_root_link l "
                                "JOIN dict_entry e ON e.id = l.entry_id "
                                "JOIN dict_segment s ON s.entry_id = e.id AND s.seq = 1 "
                                "WHERE l.root_bw = 'mnn'").fetchall()
            self.assertEqual(links, [("mn", "man~a Ealayohi")])
            words = con.execute(f"SELECT w.word_key, s.headword_bw, w.rule FROM {LINKS} w "
                                "JOIN dict_segment s ON s.id = w.segment_id "
                                "WHERE w.word_key IN ('74:6:2', '72:15:2') ORDER BY 1").fetchall()
            self.assertEqual(words, [("72:15:2", "qaAsiTN", "headword"), ("74:6:2", "man~a Ealayohi", "verb_form")])
            water = con.execute("SELECT count(*) FROM lane_word_link w JOIN morph m ON m.word_id = w.word_id "
                                "AND m.segment_no = w.segment_no WHERE m.lemma_bw = ?", ("maA^'",)).fetchone()
            self.assertEqual(water, (0,))                      # lane_word_overrides.csv: the whole entry
            # the user's review of 2026-12-13 (07 v1.8)
            words = con.execute(f"SELECT w.word_key, s.itype, s.headword_bw, w.rule, w.sense FROM {LINKS} w "
                                "JOIN dict_segment s ON s.id = w.segment_id WHERE w.rank = 1 "
                                "AND w.word_key IN ('32:12:5', '32:16:1', '32:13:14') ORDER BY 1").fetchall()
            self.assertEqual(words, [("32:12:5", "", "naAkisN", "headword", None),
                                     ("32:13:14", "", "jin~N", "override", "A2"),
                                     ("32:16:1", "6", "tjAfY", "verb_headword", None)])
            # Hafs's huzuwan (31:6) and kufuwan (112:4): the passages naming huzu'N and kufu'N (07 v1.10)
            words = con.execute(f"SELECT w.word_key, s.itype, s.headword_bw, w.rule FROM {LINKS} w "
                                "JOIN dict_segment s ON s.id = w.segment_id WHERE w.rank = 1 "
                                "AND w.word_key IN ('31:6:14', '112:4:4') ORDER BY 1").fetchall()
            self.assertEqual(words, [("112:4:4", "", "kafo'N", "in_passage_text"),
                                     ("31:6:14", "1", "hazaA^a minohu", "in_passage_text")])
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
