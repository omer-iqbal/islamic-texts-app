"""Tests for twin_roots.py: w/y twin roots of machine-analysed hadith words, on made-up words and
headings (Buckwalter turned into Arabic: no source text).

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_twin_roots*"
"""

from __future__ import annotations

import sys
import unittest
from dataclasses import dataclass
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

import twin_roots as tr  # noqa: E402
from arabic import from_buckwalter  # noqa: E402


def A(s: str) -> str:
    return from_buckwalter(s)[0]


@dataclass
class P:
    """07's Passage, as much of it as the rules read."""
    id: int
    entry: int
    seq: int
    itype: str
    bw: str = ""


def decider(entries: dict[str, list[tuple[int, str, str]]]) -> tr.Decider:
    """A Lane of made-up entries: root -> [(passage id, itype, heading in Buckwalter)], one entry per root."""
    passages, heads, links = {}, {}, {}
    for e, (root, ps) in enumerate(entries.items(), 1):
        passages[e] = [P(i, e, n, it) for n, (i, it, _) in enumerate(ps, 1)]
        heads.update({i: A(h) for i, _, h in ps})
        links[root] = [(e, None)]
    return tr.Decider(passages, heads, {}, lambda r: links.get(r, []), lambda p, entry: False)


class Rules(unittest.TestCase):
    def test_twins(self):
        self.assertEqual(tr.twins("qwm"), ["qym"])
        self.assertEqual(tr.twins("wqy"), ["yqy", "wqw", "yqw"])
        self.assertEqual(tr.twins("ktb"), [])

    def test_final_letter(self):
        self.assertEqual(tr.final_letter(A("ramaY"), "rmw"), "y")
        self.assertEqual(tr.final_letter(A("daEaA"), "dEy"), "w")
        self.assertEqual(tr.final_letter(A("wadaEaA"), "dEy"), "w")     # wa- taken off
        self.assertIsNone(tr.final_letter(A("ramaY"), "rmw", form="2"))
        self.assertIsNone(tr.final_letter(A("ram~aY"), "rmw"))          # a shadda: not Form I
        self.assertIsNone(tr.final_letter(A("ramayotu"), "rmw"))        # not three letters

    def test_middle_letter(self):
        self.assertEqual(tr.middle_letter(A("yaSiyru"), A("S y r")), "y")
        self.assertEqual(tr.middle_letter(A("yaquwlu"), A("q w l")), "w")
        self.assertEqual(tr.middle_letter(A("faquwluwA"), A("q w l")), "w")   # the imperative, after fa-
        self.assertEqual(tr.middle_letter(A("qulotu"), A("q w l")), "w")      # the first-person perfect
        self.assertEqual(tr.middle_letter(A("yanaAmu"), A("n w m")), "a")
        self.assertIsNone(tr.middle_letter(A("SaAra"), A("S y r")))

    def test_the_hollow_verb_filed_under_both(self):
        stems = [(A("SaAr"), "Swr", A("S w r"), A(t)) for t in ("yaSiyru", "taSiyru", "naSiyru", "SaAra")]
        stems.append((A("SaAr"), "Syr", A("S y r"), A("SaArat")))
        moves, why = tr.hollow_moves(stems)
        self.assertEqual(moves, {(A("SaAr"), "Swr"): "Syr"})
        self.assertEqual(why[(A("SaAr"), "Swr")]["y"], 3)
        # one form against: no decision; filed under one root only: nothing to decide
        self.assertEqual(tr.hollow_moves(stems + [(A("SaAr"), "Syr", A("S y r"), A("yaSuwru"))])[0], {})
        self.assertEqual(tr.hollow_moves(stems[:4])[0], {})

    def test_headings(self):
        d = decider({"Enw": [(1, "1", "EanaA"), (2, "", "Eanowap")],
                     "Eny": [(3, "1", "EanaY"), (4, "", "maEonFY")]})
        self.assertEqual(d.decide(A("maEonFY"), "Enw", False, "1", A("AlmaEonaY")), ("Eny", "headings"))
        self.assertEqual(d.decide(A("Eanowap"), "Enw", False, "1", A("Eanowap"))[0], None)  # its own root heads it
        self.assertEqual(d.decide(A("maEonFY"), "Eny", False, "1", A("maEonFY"))[0], None)

    def test_a_verb_stays_with_a_paragraph_of_its_form(self):
        d = decider({"Swr": [(1, "1", "SaArahu")], "Syr": [(2, "1", "SaAra")]})
        self.assertEqual(d.decide(A("SaAra"), "Swr", True, "1", A("SaAra")),
                         (None, "kept: the root has a paragraph of the verb's form"))
        self.assertEqual(d.decide(A("SaAra"), "Swr", True, "2", A("SaAra")), (None, "kept: the root has a paragraph headed by the word"))

    def test_the_final_letter_decides_a_form_i_verb(self):
        d = decider({"Abw": [(1, "1", ">abaA")], "Aby": [(2, "1", ">abaY")]})
        self.assertEqual(d.decide(A(">abaY"), "Abw", True, "1", A(">abaY")), ("Aby", "final letter"))
        self.assertEqual(d.decide(A(">abaA"), "Abw", True, "1", A(">abaA")), (None, "kept: the final letter is the root's"))


if __name__ == "__main__":
    unittest.main()
