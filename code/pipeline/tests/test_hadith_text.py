"""Tests for hadith_text.py: where the hadith print text lives in data/text."""

from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common  # noqa: E402
import hadith_text as ht  # noqa: E402

h01 = common.load_script("h01_hadith_import.py")

QAL, AN, NAFI, BAB, SAD = "\u0642\u0627\u0644", "\u0639\u0646", "\u0646\u0627\u0641\u0639", "\u0628\u0627\u0628", "\u0635"
KITAB = "\u0643\u062a\u0627\u0628"
HEAD = ["######OpenITI#", "#META#Header#End#"]


def tagged(coll: str, body: list[str]) -> tuple[str, str]:
    """(a made-up print file, the same with its tags)"""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / f"{coll}.md"
        p.write_text("\n".join(HEAD + body) + "\n", encoding="utf-8", newline="")
        return ht.tagged_from_parse(h01, coll, p)


class Paths(unittest.TestCase):
    def test_a_print_is_a_folder_of_its_collection(self):
        root = Path("x")
        self.assertEqual(ht.print_path("bukhari", root),
                         root / "bukhari" / "tawq-al-najat-1422" / "bukhari.md")

    def test_names_have_no_slash_or_capitals(self):
        for name in ht.PRINTS.values():
            self.assertRegex(name, r"^[a-z][a-z0-9-]*$")

    def test_sources_list_each_print_where_it_is(self):
        with ht.SOURCES.open(encoding="utf-8", newline="") as f:
            rows = {r["collection"]: r for r in csv.DictReader(f)}
        self.assertEqual(set(rows), set(ht.PRINTS))
        for coll, r in rows.items():
            self.assertEqual(r["print"], ht.PRINTS[coll])
            self.assertEqual(ht.HADITH_DIR / r["file"], ht.print_path(coll))
            self.assertTrue(ht.print_path(coll).exists(), coll)


class Tags(unittest.TestCase):
    def test_bukhari_preface_titles_labels_and_a_bare_number(self):
        text, t = tagged("bukhari", [
            "# PageV00P000",
            f"### | [{KITAB} {QAL}]",            # the preface's title (chapter 0)
            f"# {AN}",
            "### | 1 - ",                         # a numbered title: text outside any hadith
            f"# {BAB}",
            f"### | {NAFI}",                      # chapter 1
            f"### | 1 - {QAL} {AN} {NAFI} {QAL}",
            "~~PageV01P006",
            f"### | [{SAD}: 7]",                  # page of another edition: inside the hadith
            f"### | [{AN} {QAL}]",                # a label: inside the hadith
            "",
            f"### | {BAB} {AN}",
            "### | 2 - ",                         # heads hadith 3
            f"### | 3 - {QAL} {AN}",
        ])
        self.assertEqual(t, "\n".join(HEAD + [
            "# PageV00P000",
            '<chapter n="0">', f"### | [{KITAB} {QAL}]", "</chapter>",
            f"# {AN}", "### | 1 - ", f"# {BAB}",
            '<chapter n="1">', f"### | {NAFI}", "</chapter>",
            '<hadith n="1">', f"### | 1 - {QAL} {AN} {NAFI} {QAL}", "~~PageV01P006", f"### | [{SAD}: 7]",
            f"### | [{AN} {QAL}]", "</hadith>",
            "",
            '<chapter n="2">', f"### | {BAB} {AN}", "</chapter>",
            '<hadith n="3">', "### | 2 - ", f"### | 3 - {QAL} {AN}", "</hadith>",
            ""]))
        self.assertEqual(ht.strip(t), text)
        self.assertEqual(ht.counts(t), {"chapter": 3, "hadith": 2})

    def test_a_title_ending_at_a_span_closes_inside_the_line(self):
        text, t = tagged("bukhari", [
            f"### | 1 - {QAL}",
            f"### | {BAB}",
            f"# {NAFI}</span> {AN}",
            f"### | 2 - {AN}",
        ])
        self.assertIn(f'<chapter n="1">\n### | {BAB}\n# {NAFI}</chapter></span> {AN}\n<hadith n="2">', t)
        self.assertEqual(ht.strip(t), text)

    def test_sunan_divisions_wrapped_titles_and_a_number_printed_again(self):
        long_title = f"{BAB} " + f"{QAL} " * 14            # Shamela wraps it: the rest is the next paragraph
        text, t = tagged("tirmidhi", [
            f"### | {KITAB} {QAL}",                         # a division: book 1, chapter 1
            f"### || {long_title}",
            f"# {AN} {NAFI}",
            "### ||| 1 - " + QAL,
            f"# {AN}",
            f"### || {BAB} {NAFI}",
            "### ||| 1 - " + NAFI,                          # 1 again: h01 reads one hadith, going on
            f"# {QAL}",
            "### ||| 2 - " + AN,
        ])
        self.assertEqual(t, "\n".join(HEAD + [
            '<book n="1" chapter="1">', f"### | {KITAB} {QAL}", "</book>",
            '<chapter n="2">', f"### || {long_title}", f"# {AN} {NAFI}", "</chapter>",
            '<hadith n="1">', "### ||| 1 - " + QAL, f"# {AN}", "</hadith>",
            '<chapter n="3">', f"### || {BAB} {NAFI}", "</chapter>",
            '<hadith n="1" part="2">', "### ||| 1 - " + NAFI, f"# {QAL}", "</hadith>",
            '<hadith n="2">', "### ||| 2 - " + AN, "</hadith>",
            ""]))
        self.assertEqual(ht.strip(t), text)

    def test_muslim_books_and_joined_numbers(self):
        text, t = tagged("muslim", [
            f"### | 1 - {KITAB}",
            f"### || 1 - {BAB} {QAL}",
            "### $ 1 -",                       # a number with no text ...
            f"### $ {AN} {QAL}",               # ... then its text: one hadith, from the number
            "### $ 2",                         # the next chapter's number printed before it
            f"### || 2 - {BAB} {AN}",
            f"### $ 3 - {QAL}",
        ])
        self.assertEqual(t, "\n".join(HEAD + [
            '<book n="1" chapter="1">', f"### | 1 - {KITAB}", "</book>",
            '<chapter n="2">', f"### || 1 - {BAB} {QAL}", "</chapter>",
            '<hadith n="2">', "### $ 1 -", f"### $ {AN} {QAL}", "</hadith>",
            "### $ 2",
            '<chapter n="3">', f"### || 2 - {BAB} {AN}", "</chapter>",
            '<hadith n="4">', f"### $ 3 - {QAL}", "</hadith>",
            ""]))

    def test_strip_gives_the_file_back_and_text_like_a_tag_stops(self):
        self.assertEqual(ht.strip('<hadith n="1">\na\n</hadith>\nb</chapter>c'), "a\nbc")
        with self.assertRaises(ht.TagError):
            ht.tag("a <hadith n=1> b", [], [], [], [], str)

    def test_check_stops_on_a_moved_tag(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "tirmidhi.md"
            p.write_text("\n".join(HEAD + ["### ||| 1 - " + QAL, f"# {AN}"]), encoding="utf-8", newline="")
            _, t = ht.tagged_from_parse(h01, "tirmidhi", p)
            p.write_text(t, encoding="utf-8", newline="")
            ht.check(h01, "tirmidhi", p)
            p.write_text(t.replace(f"# {AN}\n</hadith>", f"</hadith>\n# {AN}"), encoding="utf-8", newline="")
            with self.assertRaises(ht.TagError):
                ht.check(h01, "tirmidhi", p)


if __name__ == "__main__":
    unittest.main()
