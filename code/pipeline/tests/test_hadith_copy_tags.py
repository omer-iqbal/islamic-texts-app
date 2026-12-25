"""Tests for hadith_copy_tags.py: the OpenITI copy's hadith tags put in a Shamela copy (made-up text)."""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hadith_copy as hc  # noqa: E402
import hadith_copy_tags as tg  # noqa: E402
import hadith_text as ht  # noqa: E402

L = "\u0628\u062a\u062b\u062c\u062d\u062e\u062f\u0630\u0631\u0632\u0633\u0634"
FATHA = "\u064e"


def w(i: int) -> str:
    """A made-up word, different for each i."""
    return L[i % 12] + L[(i // 12) % 12] + L[(i // 144) % 12]


def ws(a: int, b: int, marks: bool = False) -> str:
    return " ".join(w(i) + (FATHA if marks else "") for i in range(a, b))


def ind(n: int) -> str:
    return "".join(chr(0x0660 + int(c)) for c in str(n))


OPENITI = "\n".join([
    "######OpenITI#", "#META# 000.SortField :: x", "#META#Header#End#", "",
    '<book n="1" chapter="1">', f"### | {ws(0, 2)}", "</book>",
    '<hadith n="1">', "### | 1 - ", f"# {ws(2, 12)}", "</hadith>",
    '<chapter n="2">', f"### || {ws(22, 24)}</chapter>", f"# {ws(40, 42)}",
    '<hadith n="2">', "### | 2 - ", f"# {ws(12, 22)}", "</hadith>",
    '<hadith n="3">', "### | 3 - ", f"# {ws(50, 61)}", "</hadith>",
    '<hadith n="4">', "### | 4 - ", f"# {ws(24, 34)} PageV01P003", "</hadith>", ""])

COPY = {
    "vol-00.md": f'<page n="0:1"/>\n{ws(100, 130)}\n',
    "vol-01.md": "\n".join([
        '<page n="1:1"/>', ws(0, 2, True),
        '<page n="1:1"/>', f"{ind(1)} - {ws(2, 12, True)}",
        '<page n="1:2"/>', f"<span data-type='title' id=toc-2>{ws(22, 24)}</span>{ws(40, 42)}",
        f"{ind(2)} - \u00ab{ws(12, 22)}\u00bb", "",
        "\u2997\u0663\u2998",
        '<page n="1:3"/>', f"{ind(4)} - {ws(24, 34)}", ""]),
}


class TagCopyTest(unittest.TestCase):
    def tagged(self):
        return tg.tag_copy(OPENITI, dict(COPY), Counter())

    def test_tags_at_the_words_text_kept(self):
        out = self.tagged()
        self.assertEqual(out["vol-00.md"], COPY["vol-00.md"])      # the introduction only the copy has
        self.assertEqual(out["vol-01.md"], "\n".join([
            '<page n="1:1"/>', '<book n="1" chapter="1">', ws(0, 2, True), "</book>",
            '<page n="1:1"/>', '<hadith n="1">', f"{ind(1)} - {ws(2, 12, True)}", "</hadith>",
            '<page n="1:2"/>', '<chapter n="2">',
            f"<span data-type='title' id=toc-2>{ws(22, 24)}</chapter></span>{ws(40, 42)}",
            '<hadith n="2">', f"{ind(2)} - \u00ab{ws(12, 22)}\u00bb", "",
            "\u2997\u0663\u2998",
            # hadith 3 is not in the copy: its tags stand together, before hadith 4
            "</hadith>", '<page n="1:3"/>', '<hadith n="3">', "</hadith>", '<hadith n="4">',
            f"{ind(4)} - {ws(24, 34)}", "</hadith>", ""]))
        self.assertEqual({n: hc.strip_copy(t) for n, t in out.items()}, COPY)

    def test_a_copy_with_tags_stops(self):
        files = dict(COPY, **{"vol-01.md": COPY["vol-01.md"].replace("<page", '<hadith n="9">\n<page', 1)})
        with self.assertRaises(tg.TagError):
            tg.tag_copy(OPENITI, files, Counter())

    def test_words_compared_without_marks_and_ligatures_spelled_out(self):
        self.assertEqual([x for x, _ in tg.words(f"{w(1)}{FATHA} \ufdfa {ind(12)} <a href='x'>{w(2)}</a>")],
                         [w(1), "\u0635\u0644\u064a", "\u0627\u0644\u0644\u0647", "\u0639\u0644\u064a\u0647",
                          "\u0648\u0633\u0644\u0645", "12", w(2)])

    def test_the_aligner_skips_text_only_one_copy_has(self):
        a = [w(i) for i in range(200)]
        b = [w(i) for i in range(1000, 1100)] + [w(i) for i in range(0, 50)] + [w(999)] + [w(i) for i in range(50, 200)]
        m = tg.align(a, b)
        self.assertEqual(m[:3], [100, 101, 102])
        self.assertEqual(m[50], 151)
        self.assertTrue(all(x is not None for x in m))


class CarryRunsTest(unittest.TestCase):
    def test_runs_follow_the_words_and_still_cover_the_hadith(self):
        old = [w(i) for i in range(6)]
        new = [w(0), w(90), w(1) + FATHA, w(2), w(4), w(5), w(91)]   # one word only the copy has, w(3) gone
        runs = [(1, 1, "isnad", "1", "0"), (2, 3, "isnad", "1", "1"), (4, 4, "isnad", "1", "0"), (5, 6, "matn", "1", "0")]
        self.assertEqual(tg.carry_runs(old, new, runs),
                         ([(1, 2, "isnad", "1", "0"), (3, 4, "isnad", "1", "1"), (5, 7, "matn", "1", "0")], 1))


class RunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old = ht.print_path("abudawud", self.root)
        self.old.parent.mkdir(parents=True)
        self.old.write_bytes(OPENITI.encode("utf-8"))
        self.d = hc.print_dir("abudawud", self.root)
        self.d.mkdir()
        for n, t in COPY.items():
            (self.d / n).write_bytes(t.encode("utf-8"))
        (self.d / "vol-01-editor.md").write_bytes(b"")

    def tearDown(self):
        self.tmp.cleanup()

    def test_written_once_and_other_tags_stop(self):
        st = tg.run(["abudawud"], self.root, report=None)["abudawud"]
        self.assertEqual(st["files written"], 1)
        self.assertEqual(tg.run(["abudawud"], self.root, report=None)["abudawud"]["files the same"], 2)
        p = self.d / "vol-01.md"
        p.write_bytes(ht.read(p).replace('<hadith n="3">\n</hadith>\n', "").encode("utf-8"))
        with self.assertRaises(tg.TagError):
            tg.run(["abudawud"], self.root, report=None)
        tg.run(["abudawud"], self.root, replace=True, report=None)
        self.assertIn('<hadith n="3">', ht.read(p))


if __name__ == "__main__":
    unittest.main()
