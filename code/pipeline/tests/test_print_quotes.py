"""Curly quote marks in Yusuf Ali's verses (print_quotes.py). Every text here is made up."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import print_quotes as pq  # noqa: E402


def curled(text: str, at: str = "1:1") -> str:
    """curl() with the four marks written so that they are seen: <<, >>, < and >."""
    out, unclear = pq.curl(at, text)
    assert pq.straight(out) == text and not unclear, (out, unclear)
    return out.replace("\u201c", "<<").replace("\u201d", ">>").replace("\u2018", "<").replace("\u2019", ">")


class CurlTest(unittest.TestCase):
    def test_opening_and_closing(self):
        self.assertEqual(curled('He said: "Go!"\n"Where?" (they asked), "now?"'), "He said: <<Go!>>\n<<Where?>> (they asked), <<now?>>")
        self.assertEqual(curled('("Go")\u2014"stay"\u2014and "wait"\u2026 here'), "(<<Go>>)\u2014<<stay>>\u2014and <<wait>>\u2026 here")

    def test_an_apostrophe_is_a_closing_mark(self):
        self.assertEqual(curled("The King's men, the kings' men"), "The King>s men, the kings> men")

    def test_marks_that_stand_together_go_together(self):
        self.assertEqual(curled("\"'Be, and it is.'\""), "<<<Be, and it is.>>>")
        self.assertEqual(curled("''Be,'' he said"), "<<Be,>> he said")         # typed as two single marks: left two

    def test_a_space_too_many_or_too_few(self):
        self.assertEqual(curled('Say:"Go", and "wait ".'), "Say:<<Go>>, and <<wait >>.")

    def test_the_listed_misplaced_marks_close(self):
        text = 'He said: "Come: "and they came.'
        self.assertEqual(curled(text, "2:34"), "He said: <<Come: >>and they came.")
        self.assertEqual(curled(text), "He said: <<Come: <<and they came.")

    def test_tags_and_note_markers_are_not_seen_and_not_changed(self):
        out, unclear = pq.curl("1:1", 'Say: <w n="1">"Go</w>[^12]" <i>"now</i>"')
        self.assertEqual((out, unclear), ('Say: <w n="1">\u201cGo</w>[^12]\u201d <i>\u201cnow</i>\u201d', []))

    def test_once_is_enough(self):
        for at, text in (("1:1", "\"'Be,' he said.\""), ("2:34", 'He said: "Come: "and they came.')):
            once = pq.curl(at, text)[0]
            self.assertEqual(pq.curl(at, once), (once, []))

    def test_a_mark_whose_sides_do_not_tell_is_left_and_reported(self):
        self.assertEqual(pq.curl("1:1", 'one"two " three'), ('one"two " three', [3, 8]))


if __name__ == "__main__":
    unittest.main()
