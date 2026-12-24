"""Tests for word_tags.py: the word-matching tags of a translation (made-up text only).

Run from the project root:
    python -m unittest discover -s code/pipeline/tests
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import word_tags as wt  # noqa: E402
from word_tags import Span  # noqa: E402


class Parse(unittest.TestCase):
    def test_every_kind_and_the_plain_text(self):
        text = ('<w n="1">Thee</w> <w n="2">do we worship</w>,[^21] <w n="3,5">and Thine</w> '
                '<added>is</added> <hadhf>I begin</hadhf><w n="4"/> <w n="6-7">aid</w> <grammar>so</grammar>.')
        plain, spans, errors = wt.parse(text)
        self.assertEqual(errors, [])
        self.assertEqual(plain, "Thee do we worship,[^21] and Thine is I begin aid so.")
        self.assertEqual(plain, wt.plain(text))
        self.assertEqual(spans, [
            Span("match", ((1, 1),), 0, 4),
            Span("match", ((2, 2),), 5, 18),
            Span("match", ((3, 3), (5, 5)), 25, 34),
            Span("added", (), 35, 37),
            Span("hadhf", (), 38, 45),
            Span("untranslated", ((4, 4),), 45, 45),
            Span("match", ((6, 7),), 46, 49),
            Span("grammar", (), 50, 52),
        ])
        self.assertEqual(wt.matched_words(spans), {1, 2, 3, 4, 5, 6, 7})

    def test_offsets_count_utf16_units_as_the_app_does(self):
        plain, spans, _ = wt.parse('\U0001d400 <w n="1">x</w>')   # a character outside the BMP: two units
        self.assertEqual((plain, spans[0].start, spans[0].end), ("\U0001d400 x", 3, 4))

    def test_a_text_without_tags_is_unchanged(self):
        self.assertEqual(wt.parse("Plain, with a note[^2]."), ("Plain, with a note[^2].", [], []))

    def test_italics_are_no_matched_stretch(self):
        text = 'Pay <w n="1"><i>one</i></w><i> </i><w n="2"><i>two</i> three</w>'
        self.assertEqual(wt.parse(text), ("Pay one two three", [
            Span("match", ((1, 1),), 4, 7), Span("match", ((2, 2),), 8, 17)], []))
        self.assertEqual(wt.plain(text), "Pay one two three")

    def test_without_the_matching_the_italics_are_whole_again(self):
        for text, same in (('Pay <w n="1"><i>one</i></w><i> </i><w n="2"><i>two</i> three</w>', "Pay <i>one two</i> three"),
                           ("<i>one</i> <grammar>is</grammar> two", "<i>one</i> is two"), ("plain", "plain")):
            self.assertEqual(wt.without_matching(text), same)

    def test_what_is_refused(self):
        cases = {
            '<w n="1">a <w n="2">b</w></w>': "tags do not nest",
            '<w n="1">a': "is not closed",
            "a</w>": "closes no <w>",
            '<w>a</w>': 'needs n="2"',
            '<w n="0">a</w>': 'needs n="2"',
            '<w n="3-2">a</w>': 'needs n="2"',
            '<w n="3.1">a</w>': 'needs n="2"',        # parts of a word: not used yet
            '<added n="1">a</added>': "takes no n",
            '<grammar n="1">a</grammar>': "takes no n",
            '<w n="1"></w>': "wraps no words",
            "a <b>c</b>": "starts no known tag",
            "<i>a": "is not closed",
            "a</i>": "do not pair",
            "<i>a <i>b</i></i>": "do not pair",
            "<i/>a": "do not pair",
            "a<i></i>": "wraps nothing",
            '<i>a <w n="1">b</w></i>': "<w> inside <i>",
            '<w n="1">a <i>b</w></i>': "</w> inside <i>",
            "1 < 2": "starts no known tag",
        }
        for text, why in cases.items():
            with self.subTest(text=text):
                errors = wt.parse(text)[2]
                self.assertTrue(any(why in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
