"""The pages of a passage, '890-891': reading, writing and correcting them (page_spans.py)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import page_spans as ps  # noqa: E402


class Spans(unittest.TestCase):
    def test_read_and_written(self):
        for text, span in (("890", (890, 890, "")), ("890-891", (890, 891, "")), ("3:5", (5, 5, "3")), ("intro:5-7", (5, 7, "intro"))):
            self.assertEqual(ps.parse(text), span)
            self.assertEqual(str(ps.parse(text)), text)
        self.assertEqual(str(ps.parse("5-5")), "5")
        for bad in ("", None, "0", "891-890", "890-", "-890", "890\u2013891", "v", "890-891-892", " 890", "3:5-4:7"):
            self.assertIsNone(ps.parse(bad), bad)

    def test_a_correction(self):
        for now, base, new, then in (
            ("890", "890", "890-891", "890-891"),       # it goes on
            ("890-891", "890-891", "890", "890"),       # it does not
            ("890-891", "890-891", "891-892", "891-892"),
            ("890-891", "889", "890-891", "890-891"),   # already there
            ("", "", "5", "5"),                         # a note had none
            ("890", "889", "891", None),                # it started from another page
            ("890-891", "889-890", "891", None),
        ):
            self.assertEqual(ps.corrected(now, base, new), then, (now, base, new))

    def test_a_correction_of_the_app_that_knew_only_the_first_page_keeps_the_last(self):
        for now, base, new, then in (
            ("890-891", "890", "889", "889-891"),
            ("890-891", "890", "891", "891"),
            ("890-891", "890", "892", "892"),
            ("3:5-7", "3:5", "3:4", "3:4-7"),
            ("3:5-7", "3:5", "4:1", "4:1"),
            ("889-891", "890", "889", "889-891"),       # already there
        ):
            self.assertEqual(ps.corrected(now, base, new), then, (now, base, new))


if __name__ == "__main__":
    unittest.main()
