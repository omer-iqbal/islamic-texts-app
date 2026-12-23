"""Tests for h02_hadith_lane.py's spelling helpers: KFGQPC's own marks in
hadith_lane_reuse.norm, and the form without its case ending.

Run from the project root (the project .venv: h02 imports analyser_vote):
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_h02*"
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

_spec = importlib.util.spec_from_file_location("h02_hadith_lane", PIPELINE / "h02_hadith_lane.py")
h02 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h02)


def A(codes: str) -> str:
    """Arabic from code points (no Arabic letters in this file)."""
    return "".join(chr(int(c, 16)) for c in codes.split())


class QacLemma(unittest.TestCase):
    def test_hafs_waw_lemma_in_the_dictionaries_spelling(self):   # a hadith huzuwan takes QAC's huzuw
        lemmas = {"huzuw": A("0647 064F 0632 064F 0648"), "kitaAb": A("0643 0650 062A 064E 0627 0628")}
        self.assertEqual(h02.lemma_for_stem(lemmas, "huzuw", ["STEM", "POS:N"]), A("0647 064F 0632 064F 0624"))
        self.assertEqual(h02.lemma_for_stem(lemmas, "kitaAb", ["STEM", "POS:N"]), lemmas["kitaAb"])


class Norm(unittest.TestCase):
    def test_kfgqpc_marks(self):
        # rajulun before idgham (U+065E), -hu and -hi of silah (U+0657, U+0656)
        self.assertEqual(h02.hlr.norm(A("0631 064E 062C 064F 0644 065E")), h02.hlr.norm(A("0631 064E 062C 064F 0644 064C")))
        self.assertEqual(h02.hlr.norm(A("0644 064E 0647 0657")), h02.hlr.norm(A("0644 064E 0647 064F")))
        self.assertEqual(h02.hlr.norm(A("0628 0650 0647 0656")), h02.hlr.norm(A("0628 0650 0647 0650")))


def stem(pos: str, lemma: str, root: str | None = None) -> tuple:
    """A STEM segment as load_quran reads it."""
    return (1, "STEM", pos, "", lemma, root, "")


class UsableForms(unittest.TestCase):
    """Step 1: a hadith function word written without the Quran's dagger alif (v1.10; farahidi
    read haadhaa as a verb of root h*w in 10,113 tokens)."""
    HADHAA_Q = A("0647 064E 0670 0630 064E 0627")          # haadhaa with the dagger alif
    HADHAA = A("0647 064E 0630 064E 0627")                 # haadhaa as the hadith write it
    WA_HADHAA_Q = A("0648 064E 0647 064E 0670 0630 064E 0627")
    RAHMAAN_Q = A("0631 064E 062D 0652 0645 064E 0670 0646")
    RAHMAN = A("0631 064E 062D 0652 0645 064E 0646")
    INNA = A("0625 0650 0646 0651 064E")

    def test_function_word_found_without_the_dagger_alif(self):
        usable, defective = h02.usable_forms([(1, self.HADHAA_Q, [stem("DEM", "ha`*aA")], ((),)),
                                              (2, self.WA_HADHAA_Q, [stem("DEM", "ha`*aA")], ((),))])
        self.assertNotIn(h02.hlr.norm(self.HADHAA), usable)
        self.assertEqual(defective.get(h02.hlr.norm(self.HADHAA)), 1)

    def test_not_for_a_noun_or_verb(self):
        _, defective = h02.usable_forms([(1, self.RAHMAAN_Q, [stem("N", "r~aHoma`n", "rHm")], ((5,),))])
        self.assertNotIn(h02.hlr.norm(self.RAHMAN), defective)

    def test_not_where_the_spelling_is_a_quran_form(self):
        words = [(1, self.HADHAA_Q, [stem("DEM", "ha`*aA")], ((),)),
                 (2, self.HADHAA, [stem("V", "ha*aA", "h*w")], ((9,),))]
        usable, defective = h02.usable_forms(words)
        self.assertEqual(defective, {})
        self.assertEqual(usable[h02.hlr.norm(self.HADHAA)], 2)   # the Quran word's own form wins

    def test_two_analyses_not_usable(self):
        """inna: QAC's lemma is <in~ for 608 words but >an~ at 4:116:1, so the form is not used
        (the word list takes it instead)."""
        usable, _ = h02.usable_forms([(1, self.INNA, [stem("ACC", "<in~")], ((),)),
                                      (2, self.INNA, [stem("ACC", ">an~")], ((),))])
        self.assertNotIn(h02.hlr.norm(self.INNA), usable)

    def test_word_list_has_inna(self):
        entries, err = h02.gr.word_list()
        self.assertIsNone(err)
        e = entries[h02.fr.nfc(self.INNA)]
        self.assertEqual((e.pos, e.lemma_bw, e.root_bw), ("ACC", "<in~", None))


class NarratorNames(unittest.TestCase):
    """Step 0 (v1.12): a token of a narrator's name gets no analysis and no Lane link; the few
    words h01 marks inside a name that are no names keep theirs (the user, 2026-12-23)."""

    def test_a_name_in_the_chain(self):
        # a made-up vowelled name, marked as narrator 2 by h01
        self.assertTrue(h02.narrator_name("\u0632\u064e\u064a\u0652\u062f\u064c", 2))

    def test_not_in_the_chain(self):
        self.assertFalse(h02.narrator_name("\u0632\u064e\u064a\u0652\u062f\u064c", 0))

    def test_words_that_are_no_names_whatever_their_vowels(self):
        for text in ("\u064a\u064e\u0639\u0652\u0646\u0650\u064a",          # yaEniy
                     "\u0623\u064e\u0628\u0650\u064a\u0647\u0650",          # abiyhi
                     "\u0642\u064e\u0627\u0644\u064e",                        # qaAla
                     "\u062c\u064e\u062f\u0651\u0650\u0647\u0650"):         # jad~ihi
            self.assertFalse(h02.narrator_name(text, 1), text.encode("unicode_escape"))


class LinkFiles(unittest.TestCase):
    """h02 writes its links to data/text: one file per collection, rows in the collection's order."""

    def test_one_file_per_collection_in_order(self):
        rows = [("muslim:2", 1, 1, 50, "headword", 1), ("bukhari:10", 2, 1, 7, "verb_form", 1),
                ("bukhari:9a", 1, 1, 8, "headword", 2), ("bukhari:9a", 1, 1, 9, "headword", 1)]
        files = h02.link_files([("xyz", 3, None, "exact", "xyz")], rows)
        self.assertEqual(sorted(files), ["hadith-roots.csv", "hadith-words-bukhari.csv", "hadith-words-muslim.csv"])
        self.assertTrue(all(h02.LINK_FILES.match(n) for n in files))
        lines = files["hadith-words-bukhari.csv"].decode("utf-8").splitlines()
        self.assertEqual(lines, ["hadith_key,position,segment_no,segment_id,rule,rank", "bukhari:9a,1,1,9,headword,1",
                                 "bukhari:9a,1,1,8,headword,2", "bukhari:10,2,1,7,verb_form,1"])
        self.assertEqual(files["hadith-roots.csv"].decode("utf-8").splitlines()[1], "xyz,3,,exact,xyz")


class Caseless(unittest.TestCase):
    def test_final_vowel_or_tanween_dropped(self):
        self.assertEqual(h02.caseless(A("0643 064E 0644 0650 0645 064C")), A("0643 064E 0644 0650 0645"))
        self.assertEqual(h02.caseless(A("0643 064E 0644 0650 0645 064E")), A("0643 064E 0644 0650 0645"))

    def test_final_shadda_kept(self):
        # rab~u: NFD puts the damma before the shadda
        form = h02.hlr.norm(A("0631 064E 0628 0651 064F"))
        self.assertEqual(h02.caseless(form), A("0631 064E 0628 0651"))

    def test_no_final_vowel_unchanged(self):
        self.assertEqual(h02.caseless(A("0645 0650 0646")), A("0645 0650 0646"))

    def test_case_features(self):
        kept = [x for x in "STEM|POS:N|LEM:kalim|ROOT:klm|MS|GEN|INDEF".split("|") if not h02.CASE_FEATURES.match(x)]
        self.assertEqual(kept, ["STEM", "POS:N", "LEM:kalim", "ROOT:klm", "MS"])


class TwinRoots(unittest.TestCase):
    """Step 2e: only machine-analysed stems move to the w/y twin root (made-up Lane headings)."""

    def test_only_machine_analysed_stems_move(self):
        from collections import Counter
        from arabic import from_buckwalter

        def B(s: str) -> str:
            return from_buckwalter(s)[0]
        heads = {1: "EanaA", 2: "Eanowap", 3: "EanaY", 4: "maEonFY"}
        P = h02.t07.make_passage
        passages = {1: [P(1, 1, 1, "1", B(heads[1]), heads[1]), P(2, 1, 2, "", B(heads[2]), heads[2])],
                    2: [P(3, 2, 1, "1", B(heads[3]), heads[3]), P(4, 2, 2, "", B(heads[4]), heads[4])]}
        tok = B("AlmaEonaY")

        def row(p: int, source: str) -> tuple:
            return ("bukhari:1", p, 1, "STEM", "N", tok, "maEonY", B("maEonFY"), "Enw", B("E n w"), "STEM|POS:N", source)
        rows = [row(1, "farahidi 0.4.0"), row(2, h02.QURAN), row(3, h02.fr.SOURCE), row(4, h02.fr.SOURCE),
                row(5, h02.gr.SOURCE_LIST)]
        info = {("bukhari:1", p): (tok, "matn", 0) for p in range(1, 6)}
        reused = {("bukhari:1", 3): "farahidi 0.4.0", ("bukhari:1", 4): h02.QURAN}
        stats = Counter()
        moves = h02.twin_roots(rows, info, reused, {"farahidi 0.4.0"}, passages, {k: B(v) for k, v in heads.items()},
                               {"Enw": [(1, None)]}, ({"Eny": {2}}, {2: {h02.bw_to_ar("Eny")}}, {}), {},
                               lambda s: s, stats)
        self.assertEqual([r[8] for r in rows], ["Eny", "Enw", "Eny", "Enw", "Enw"])
        self.assertEqual(rows[0][9], h02.bw_to_ar("Eny"))
        self.assertEqual(moves, Counter({("maEonY", "Enw", "Eny", "headings"): 2}))
        self.assertEqual(stats["tokens: moved to the w/y twin root (headings)"], 2)


class FallbackPrefixes(unittest.TestCase):
    def test_tags(self):
        self.assertEqual(h02.prefix_pos(A("0648 064E 0628 0650 0627 0644 0652")), "CONJ+P+DET")   # wa-bi-l-
        self.assertEqual(h02.prefix_pos(A("0643 064E")), "P")                                    # ka-
        self.assertEqual(h02.prefix_pos(A("0641 064E 0644 064E")), "CONJ+EMPH")                  # fa-la-
        self.assertEqual(h02.prefix_pos(A("0644 0650 0644 0652")), "P+DET")                      # li-l-
        self.assertEqual(h02.prefix_pos(A("0633 064E")), "FUT")                                  # sa-


class ReusedStem(unittest.TestCase):
    """Step 7: a form-reuse token copies one fixed stem, keeps its own letters and clitics,
    and drops the features it may not share."""
    JANAAZA = A("062C 064E 0646 064E 0627 0632 064E 0629 064D")              # janaazatin
    WA_JANAAZATUHU = A("0648 064E 062C 064E 0646 064E 0627 0632 064E 0629 064F 0647 064F")

    def test_features(self):
        self.assertEqual(h02.reused_features("STEM|POS:N|LEM:janaAzap|ROOT:jnz|FS|GEN|INDEF"),
                         ["LEM:janaAzap", "ROOT:jnz"])
        self.assertEqual(h02.reused_features("STEM|POS:V|PERF|(II)|3MS"), ["PERF", "(II)"])
        self.assertEqual(h02.reused_features("STEM|POS:N|ACT|PCPL|MP|MOOD:SUBJ"), ["ACT", "PCPL"])

    def test_segments(self):
        idx = h02.fr.FormIndex()
        idx.add(self.JANAAZA, "jnz", A("062C 064E 0646 064E 0627 0632 064E 0629"), "N")
        r = idx.lookup(self.WA_JANAAZATUHU)
        row = ("bukhari:1", 3, 1, "STEM", "N", self.JANAAZA, "janaAzap", r.lemma_ar, "jnz", "",
               "STEM|POS:N|FS|GEN", "quran_form")
        segs = h02.reuse_segments(self.WA_JANAAZATUHU, r, row)
        self.assertEqual([(sg[0], sg[1]) for sg in segs], [("PREFIX", "CONJ"), ("STEM", "N"), ("SUFFIX", "PRON")])
        self.assertEqual("".join(sg[2] for sg in segs), self.WA_JANAAZATUHU)   # the token's own letters
        self.assertEqual(segs[1][3:8], ("janaAzap", r.lemma_ar, "jnz", "", []))


class Report(unittest.TestCase):
    def test_check_share_uses_the_sample_size(self):
        """v1.6 printed 0.8% for 2,941 of 3,000: the per-collection table reused n."""
        import tempfile
        from collections import Counter
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "r.md"
            h02.write_report(path, Counter(tokens=10), (3000, 2941, 2950, 2990), [], [], {}, Counter(),
                             Counter(bukhari=10), 1.0)
            text = path.read_text(encoding="utf-8")
        self.assertIn("same first passage: 2,941 (98.0%", text)


# >by, bAb, mAlk, >abiy: farahidi's own order of their readings changes with the hash seed
ORDER_TOKENS = ["0623 0628 064A", "0628 0627 0628", "0645 0627 0644 0643", "0623 064E 0628 0650 064A"]
READINGS = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("h02", sys.argv[1])
h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
an = h.canonical_analyzer()
for t in sys.argv[2:]:
    w = "".join(chr(int(c, 16)) for c in t.split())
    print([tuple(getattr(a, f) for f in h.RAW_FIELDS) for a in an._process_token(w)].__repr__().encode().hex())
"""


class CanonicalOrder(unittest.TestCase):
    def test_same_order_under_two_hash_seeds(self):
        try:
            import farahidi  # noqa: F401
        except ImportError:
            self.skipTest("farahidi is in the project .venv only")
        out = []
        for seed in ("1", "2"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            r = subprocess.run([sys.executable, "-c", READINGS, str(PIPELINE / "h02_hadith_lane.py"), *ORDER_TOKENS],
                               env=env, capture_output=True, text=True, timeout=600)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            out.append(r.stdout)
        self.assertEqual(out[0], out[1])
        self.assertEqual(len(out[0].split()), len(ORDER_TOKENS))


if __name__ == "__main__":
    unittest.main()
