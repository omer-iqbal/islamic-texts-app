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


# Bukhari-like: hadith 3 printed on its own line, joined to 2 in the OpenITI copy; 5 printed inside a
# line; 6 not numbered in the copy
OPENITI_B = "\n".join([
    "######OpenITI#", "#META# 000.SortField :: x", "#META#Header#End#", "",
    '<hadith n="1">', "### | 1 - ", f"# {ws(0, 10)}", "</hadith>",
    '<chapter n="1">', f"### || {ws(10, 12)}</chapter>",
    '<hadith n="2">', "### | 2 - ", f"# {ws(12, 22)} {ws(22, 30)}", "</hadith>",
    '<chapter n="2">', f"### || {ws(60, 62)}</chapter>",
    '<hadith n="4">', "### | 4 - ", f"# {ws(30, 40)}", "</hadith>",
    '<hadith n="5">', "### | 5 - ", f"# {ws(40, 45)}", "</hadith>",
    '<hadith n="6">', "### | 6 - ", f"# {ws(45, 55)}", "</hadith>", ""])
COPY_B = {"vol-01.md": "\n".join([
    '<page n="1:1"/>', f"{ind(1)} - {ws(0, 10, True)}",
    '<page n="1:1"/>', f"<span data-type='title' id=toc-1>{ws(10, 12)}</span>",
    '<page n="1:1"/>', f"{ind(2)} - {ws(12, 22)}",
    '<page n="1:2"/>', f"{ind(3)} - {ws(22, 30)}",
    f"{ws(70, 72)}",                                     # the print's heading of chapter 2 (other words)
    f"{ind(4)} - {ws(30, 40)} {ind(5)} - {ws(40, 45)}",
    f"{ws(45, 55)}", ""])}


class ReboundTest(unittest.TestCase):
    def read(self, out):
        import hadith_copy_read as hr
        _, chapters, units = hr.read("bukhari", out, Counter())
        return chapters, units

    def test_hadith_where_their_numbers_are_printed(self):
        st = Counter()
        out = tg.tag_copy(OPENITI_B, dict(COPY_B), st, rebound_=True)
        self.assertEqual(hc.strip_copy(out["vol-01.md"]), COPY_B["vol-01.md"])
        chapters, units = self.read(out)
        self.assertEqual([(u.n, u.num, u.split_from) for u in units],
                         [("1", "1", None), ("2", "2", None), ("3", "3", "2"), ("4", "4", None), ("5", "5", None),
                          ("6", None, None)])
        self.assertEqual(units[1].text, ws(12, 22))         # 3's words are 3's
        self.assertEqual(units[2].text, ws(22, 30))
        self.assertEqual(units[4].text, ws(40, 45))         # 5 ends where 6 starts
        self.assertEqual(units[5].text, ws(45, 55))         # kept where the OpenITI copy's words put it
        self.assertEqual(st["hadith printed on their own that the OpenITI copy joins to another (new keys)"], 1)

    def test_a_heading_puts_its_chapter_around_its_words(self):
        line = COPY_B["vol-01.md"].split("\n").index(ws(70, 72))
        rows = [{"chapter": "2", "file": "vol-01.md", "line": str(line), "col": "0",
                 "end_line": str(line), "end_col": str(len(ws(70, 71)) + 1), "where": "main", "note": ""}]
        out = tg.tag_copy(OPENITI_B, dict(COPY_B), Counter(), rows, rebound_=True)
        chapters, units = self.read(out)
        self.assertEqual([(c.chapter_no, c.title) for c in chapters], [(1, ws(10, 12)), (2, ws(70, 72))])
        self.assertEqual(units[2].text, ws(22, 30))         # 3 ends before the heading
        self.assertEqual([u.chapter_no for u in units], [0, 1, 1, 2, 2, 2])
        # without rebound, a heading inside an element that goes on after it stops the run
        bad = [dict(rows[0], line=str(line + 1), end_line=str(line + 1), col=str(len(ind(4)) + 3),
                    end_col=str(len(ind(4)) + 3 + len(w(30)) + 1))]
        with self.assertRaises(tg.TagError):
            tg.tag_copy(OPENITI_B, dict(COPY_B), Counter(), bad)

    def test_a_heading_ending_in_a_ligature_takes_all_its_words(self):
        lines = COPY_B["vol-01.md"].split("\n")
        line = lines.index(ws(70, 72))
        lines[line] = f"{ws(70, 72)} \ufdfa"
        copy = {"vol-01.md": "\n".join(lines)}
        rows = [{"chapter": "2", "file": "vol-01.md", "line": str(line), "col": "0", "end_line": str(line),
                 "end_col": str(len(ws(70, 72)) + 1), "where": "main", "note": ""}]
        chapters, _ = self.read(tg.tag_copy(OPENITI_B, copy, Counter(), rows, rebound_=True))
        self.assertEqual(chapters[1].title, f"{ws(70, 72)} \ufdfa")

    def test_slips_order_and_numbers_printed_together(self):
        # the OpenITI copy: 1..4 and 8..10; the copy prints 4 where the OpenITI copy has 2 (2 is printed
        # nowhere: a slip), prints 6 after 7 (out of the numbers' order, once; the OpenITI copy has no 6),
        # and prints "10 - 11 - " where the OpenITI copy starts 11 (one hadith, two numbers)
        oi = "\n".join([
            "######OpenITI#", "#META# 000.SortField :: x", "#META#Header#End#", "",
            '<hadith n="1">', "### | 1 - ", f"# {ws(0, 10)}", "</hadith>",
            '<hadith n="2">', "### | 2 - ", f"# {ws(10, 20)}", "</hadith>",
            '<hadith n="3">', "### | 3 - ", f"# {ws(20, 30)}", "</hadith>",
            '<hadith n="4">', "### | 4 - ", f"# {ws(30, 40)}", "</hadith>",
            '<hadith n="5">', "### | 5 - ", f"# {ws(40, 50)}", "</hadith>",
            '<hadith n="7">', "### | 7 - ", f"# {ws(50, 60)} {ws(60, 70)}", "</hadith>",
            '<hadith n="9">', "### | 9 - ", f"# {ws(70, 80)}", "</hadith>",
            '<hadith n="10">', "### | 10 - ", f"# {ws(80, 85)}", "</hadith>",
            '<hadith n="11">', "### | 11 - ", f"# {ws(85, 95)}", "</hadith>", ""])
        copy = {"vol-01.md": "\n".join([
            '<page n="1:1"/>', f"{ind(1)} - {ws(0, 10)}",
            '<page n="1:1"/>', f"{ind(4)} - {ws(10, 20)} {ws(20, 30)}",
            '<page n="1:1"/>', f"{ws(30, 40)}",
            '<page n="1:2"/>', f"{ind(5)} - {ws(40, 50)}",
            '<page n="1:2"/>', f"{ind(7)} - {ws(50, 60)}",
            '<page n="1:2"/>', f"{ind(6)} - {ws(60, 70)}",
            '<page n="1:3"/>', f"{ind(9)} - {ws(70, 80)} {ws(80, 85)}",
            '<page n="1:3"/>', f"{ind(10)} - {ind(11)} - {ws(85, 95)}", ""])}
        st, slips = Counter(), []
        out = tg.tag_copy(oi, dict(copy), st, rebound_=True, slips=slips)
        self.assertEqual(hc.strip_copy(out["vol-01.md"]), copy["vol-01.md"])
        _, units = self.read(out)
        self.assertEqual([(u.n, u.split_from, u.also) for u in units], [
            ("1", None, []), ("2", None, []), ("3", None, []), ("4", None, []), ("5", None, []),
            ("7", None, []), ("6", "7", []), ("9", None, []), ("10", None, ["11"]), ("11", None, [])])
        self.assertEqual(slips, [(4, "2", "vol-01.md", 3)])
        self.assertEqual((units[1].num, units[1].text), ("4", ws(10, 20)))  # 2 where the OpenITI copy has it
        self.assertEqual(units[3].text, ws(30, 40))                       # 4 too
        self.assertEqual(units[6].text, ws(60, 70))
        self.assertEqual(units[7].text, f"{ws(70, 80)} {ws(80, 85)}")     # 10's words go with 9
        self.assertEqual(units[9].text, "")                                # 11: no words of its own
        self.assertEqual(st["likely slips in the copy's numbers (the OpenITI copy's hadith kept)"], 1)
        self.assertEqual(st["hadith of the OpenITI copy printed only with another's number (no words of their own)"], 1)

    def test_runs_of_two_hadith_cut_where_one_ends(self):
        runs = [(1, 2, "isnad", "1", "3"), (3, 5, "matn", "1", "0"), (6, 7, "isnad", "2", "4")]
        self.assertEqual(tg.split_runs(runs, [4, 3]), [
            [(1, 2, "isnad", "1", "3"), (3, 4, "matn", "1", "0")],
            [(1, 1, "matn", "1", "0"), (2, 3, "isnad", "2", "4")]])

    def test_the_english_of_a_split_hadith_goes_with_it(self):
        import common
        h01 = common.load_script("h01_hadith_import.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = hc.print_dir("bukhari", root)
            d.mkdir(parents=True)
            (d / "vol-01.md").write_bytes("\n".join([
                '<page n="1:1"/>', '<hadith n="2">', f"{ind(2)} - {ws(0, 5)}", "</hadith>",
                '<hadith n="3" split="2">', f"{ind(3)} - {ws(5, 9)}", "</hadith>", ""]).encode("utf-8"))
            tid = h01.TRANSLATIONS["bukhari"][0]
            pl = ht.english_path("bukhari", tid, root).parent / "placement.csv"
            pl.parent.mkdir(parents=True)
            pl.write_text("key,seq,n,same\nbukhari:2,1,2,1.0\nbukhari:2,2,3,0.4\n", encoding="utf-8")
            st = tg.place_split_english("bukhari", h01, root, replace=True, arabic={"2": ws(0, 5), "3": ws(5, 9)})
            self.assertEqual(ht.read(pl), "key,seq,n,same\nbukhari:2,1,2,1.0\nbukhari:3,1,3,1.0\n")
            self.assertEqual(st["English records moved to the hadith split off with their number"], 1)

    def test_the_second_english_record_of_n_goes_with_nm(self):
        import common
        h01 = common.load_script("h01_hadith_import.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = hc.print_dir("tirmidhi", root)
            d.mkdir(parents=True)
            (d / "vol-01.md").write_bytes("\n".join([
                '<page n="1:1"/>', '<hadith n="2">', f"{ind(2)} - {ws(0, 5)}", "</hadith>",
                '<hadith n="2m" split="2">', ws(5, 9), "</hadith>",
                '<hadith n="4">', f"{ind(4)} - {ws(9, 12)}", "</hadith>", ""]).encode("utf-8"))
            tid = h01.TRANSLATIONS["tirmidhi"][0]
            pl = ht.english_path("tirmidhi", tid, root).parent / "placement.csv"
            pl.parent.mkdir(parents=True)
            # the record "2.2" went with 2 (seq 1) and 2's own record after it; "4.2" has no hadith split off
            pl.write_text("key,seq,n,same\ntirmidhi:2,1,2.2,0.4\ntirmidhi:2,2,2,1.0\ntirmidhi:4,1,4,1.0\n"
                          "tirmidhi:4,2,4.2,0.9\n", encoding="utf-8")
            st = tg.place_split_english("tirmidhi", h01, root, replace=True,
                                        arabic={"2": ws(0, 5), "2.2": ws(5, 9), "4": ws(9, 12)})
            self.assertEqual(ht.read(pl), "key,seq,n,same\ntirmidhi:2m,1,2.2,1.0\ntirmidhi:2,1,2,1.0\n"
                             "tirmidhi:4,1,4,1.0\ntirmidhi:4,2,4.2,0.9\n")
            self.assertEqual(st["English records moved to the hadith split off with their number"], 1)

    def test_a_split_hadiths_numbers_go_with_it(self):
        import common
        h01 = common.load_script("h01_hadith_import.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = hc.print_dir("tirmidhi", root)
            d.mkdir(parents=True)
            (d / "vol-01.md").write_bytes("\n".join([
                '<page n="1:1"/>', '<hadith n="2">', f"{ind(2)} - {ws(0, 5)}", "</hadith>",
                '<hadith n="2m" split="2">', ws(5, 9), "</hadith>",
                '<hadith n="4">', f"{ind(4)} - {ws(9, 12)}", "</hadith>", ""]).encode("utf-8"))
            tid = h01.TRANSLATIONS["tirmidhi"][0]
            pl = ht.english_path("tirmidhi", tid, root).parent / "placement.csv"
            pl.parent.mkdir(parents=True)
            pl.write_text("key,seq,n,same\ntirmidhi:2,1,2,1.0\ntirmidhi:2m,1,2.2,1.0\ntirmidhi:4,1,4,1.0\n",
                          encoding="utf-8")
            refs = ht.links_dir("tirmidhi", root) / "refs.csv"
            refs.write_text("key,scheme,value,note\ntirmidhi:2,sunnah_com,2,\ntirmidhi:2,sunnah_com_inbook,1:2,\n"
                            "tirmidhi:2,sunnah_com,2.2,\ntirmidhi:2,sunnah_com_inbook,1:3,\ntirmidhi:2,sanadset,10,\n"
                            "tirmidhi:2,sanadset,11,\ntirmidhi:4,sunnah_com,4,\n", encoding="utf-8")
            st = tg.place_split_refs("tirmidhi", h01, root, replace=True, sanad={"10": ws(0, 5), "11": ws(5, 9)})
            self.assertEqual(ht.read(refs), "key,scheme,value,note\ntirmidhi:2,sunnah_com,2,\n"
                             "tirmidhi:2,sunnah_com_inbook,1:2,\ntirmidhi:2,sanadset,10,\ntirmidhi:2m,sunnah_com,2.2,\n"
                             "tirmidhi:2m,sunnah_com_inbook,1:3,\ntirmidhi:2m,sanadset,11,\ntirmidhi:4,sunnah_com,4,\n")
            self.assertEqual(st["sunnah.com numbers moved to the hadith split off with their English"], 1)
            self.assertEqual(st["Sanadset numbers moved to the hadith split off (by its words)"], 1)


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


class HeadingChaptersTest(unittest.TestCase):
    """issue 101: a Shamela heading left inside a hadith's tag is a chapter of its own; issue 78: a hadith the
    print numbers on its own, split off by splits.csv (the user, 2026-12-27)."""

    def copy_with(self, after_heading: str) -> dict[str, str]:
        lines = COPY["vol-01.md"].split("\n")
        at = lines.index(f"{ind(1)} - {ws(2, 12, True)}") + 1
        lines[at:at] = [f"\ufdfd <span data-type='title' id=toc-9>{ws(90, 92)}</span>{after_heading}"]
        return {"vol-01.md": "\n".join(lines)}

    def read(self, out):
        import hadith_copy_read as hr
        _, chapters, units = hr.read("tirmidhi", out, Counter())
        return chapters, units

    def test_a_heading_at_a_hadiths_end_is_a_chapter_numbered_after_the_others(self):
        st = Counter()
        out = tg.tag_copy(OPENITI, self.copy_with(""), st)
        self.assertEqual(hc.strip_copy(out["vol-01.md"]), self.copy_with("")["vol-01.md"])   # the text kept
        chapters, units = self.read(out)
        self.assertEqual([(c.chapter_no, c.toc) for c in chapters], [(1, None), (3, "9"), (2, None)])
        self.assertEqual(chapters[1].title, f"\ufdfd {ws(90, 92)}")     # the Bismillah over it goes with it
        self.assertEqual(units[0].text, ws(2, 12, True))                 # no longer the hadith's last words
        self.assertEqual(st["headings made chapters: at a hadith's end"], 1)

    def test_the_headings_own_words_after_it_are_the_chapters_text(self):
        chapters, units = self.read(tg.tag_copy(OPENITI, self.copy_with(f" {ws(92, 94)}"), Counter()))
        self.assertEqual(chapters[1].intro, [ws(92, 94)])
        self.assertEqual(units[0].text, ws(2, 12, True))

    def test_a_narration_after_it_goes_on_as_a_part_of_the_hadith(self):
        st = Counter()
        chapters, units = self.read(tg.tag_copy(OPENITI, self.copy_with(f" - {ws(92, 94)}"), st))
        self.assertEqual(units[0].text, f"{ws(2, 12, True)} {ws(92, 94)}")
        self.assertEqual(chapters[1].intro, [])                          # the dash before it not shown alone
        self.assertEqual([u.chapter_no for u in units][:1], [1])
        self.assertEqual(st["headings made chapters: a hadith going on after them as a part"], 1)

    def test_no_heading_inside_a_hadith_no_change(self):
        st = Counter()
        self.assertEqual(tg.tag_copy(OPENITI, dict(COPY), st), tg.tag_copy(OPENITI, dict(COPY), Counter()))
        self.assertFalse([k for k in st if k.startswith("headings made")])

    def test_a_hadith_the_print_numbers_on_its_own_is_split_off(self):
        lines = COPY["vol-01.md"].split("\n")
        at = lines.index(f"{ind(4)} - {ws(24, 34)}")
        lines[at] = f"{ind(4)} - {ws(24, 29)} {ind(4)} - {ws(29, 34)}"
        copy = {"vol-01.md": "\n".join(lines)}
        col = lines[at].index(f" {ind(4)} - {ws(29, 34)}") + 1
        row = {"key": "tirmidhi:4m", "split": "tirmidhi:4", "file": "vol-01.md", "line": str(at), "col": str(col), "note": ""}
        st = Counter()
        out = tg.tag_copy(OPENITI, copy, st, splits=[row])
        self.assertEqual(hc.strip_copy(out["vol-01.md"]), copy["vol-01.md"])
        _, units = self.read(out)
        self.assertEqual([(u.n, u.split_from, u.num) for u in units][-2:], [("4", None, "4"), ("4m", "4", "4")])
        self.assertEqual((units[-2].text, units[-1].text), (ws(24, 29), ws(29, 34)))
        with self.assertRaises(tg.TagError):            # the word must be inside the hadith it is split from
            tg.tag_copy(OPENITI, copy, Counter(), splits=[dict(row, split="tirmidhi:2")])


class QuotedMatnTest(unittest.TestCase):
    """issue 115: the words of a quotation inside one chain's isnad run are matn."""

    @staticmethod
    def marks(n: int, opens: int, closes: int) -> tuple[list[str], list[str]]:
        pre, post = [""] * n, [""] * n
        pre[opens - 1], post[closes - 1] = "\u00ab", "\u00bb"
        return pre, post

    def test_the_quotation_is_matn_and_the_words_after_open_the_next_chain(self):
        # as Bukhari 7374: words 1-3 a narrator, 4-15 one run, quotation 5-14, 15 opens chain 2
        pre, post = self.marks(18, 5, 14)
        runs = [(1, 3, "isnad", "1", "1"), (4, 15, "isnad", "1", "0"), (16, 16, "isnad", "2", "2"),
                (17, 18, "matn", "2", "0")]
        self.assertEqual(tg.quoted_matn(pre, post, runs),
                         [(1, 3, "isnad", "1", "1"), (4, 4, "isnad", "1", "0"), (5, 14, "matn", "1", "0"),
                          (15, 15, "isnad", "2", "0"), (16, 16, "isnad", "2", "2"), (17, 18, "matn", "2", "0")])

    def test_text_going_on_after_the_quotation_is_matn_and_a_named_chain_kept(self):
        pre, post = self.marks(16, 3, 11)
        runs = [(1, 14, "isnad", "1", "0")]
        self.assertEqual(tg.quoted_matn(pre, post, runs), [(1, 2, "isnad", "1", "0"), (3, 14, "matn", "1", "0")])
        runs = [(1, 12, "isnad", "1", "0"), (13, 13, "isnad", "1", "4"), (14, 14, "isnad", "1", "0")]
        self.assertEqual(tg.quoted_matn(pre, post, runs),
                         [(1, 2, "isnad", "1", "0"), (3, 11, "matn", "1", "0"), (12, 12, "isnad", "1", "0"),
                          (13, 13, "isnad", "1", "4"), (14, 14, "isnad", "1", "0")])

    def test_a_quotation_over_several_runs_ends_where_it_closes(self):
        pre, post = self.marks(20, 3, 18)
        runs = [(1, 10, "isnad", "1", "0"), (11, 12, "isnad", "0", "3"), (13, 20, "isnad", "1", "0")]
        self.assertEqual(tg.quoted_matn(pre, post, runs),
                         [(1, 2, "isnad", "1", "0"), (3, 20, "matn", "1", "0")])

    def test_short_runs_and_the_first_word_left_alone(self):
        pre, post = self.marks(12, 6, 9)                 # 7 words from the mark to the run's end: too few
        runs = [(1, 12, "isnad", "1", "0")]
        self.assertIs(tg.quoted_matn(pre, post, runs), runs)
        pre, post = self.marks(12, 1, 9)                 # a quotation at the hadith's first word
        self.assertIs(tg.quoted_matn(pre, post, runs), runs)


class SplitOutsideTest(unittest.TestCase):
    def test_a_number_after_every_tag_starts_a_hadith_to_the_end(self):
        # as Tirmidhi 3956: the copy prints a last hadith the OpenITI copy does not have, after 4's tag
        copy = dict(COPY)
        copy["vol-01.md"] = copy["vol-01.md"] + f"{ind(5)} - {ws(70, 75)}\n"
        line = copy["vol-01.md"].split("\n").index(f"{ind(5)} - {ws(70, 75)}")
        row = {"key": "tirmidhi:5", "split": "tirmidhi:4", "file": "vol-01.md", "line": str(line), "col": "0",
               "note": ""}
        out = tg.tag_copy(OPENITI, copy, Counter(), splits=[row])
        self.assertEqual(hc.strip_copy(out["vol-01.md"]), copy["vol-01.md"])
        import hadith_copy_read as hr
        _, _, units = hr.read("tirmidhi", out, Counter())
        self.assertEqual([(u.n, u.split_from, u.num, u.text) for u in units][-1], ("5", "4", "5", ws(70, 75)))


class OpeningVerbTest(unittest.TestCase):
    def test_a_split_hadiths_first_word_is_its_chains_opening(self):
        runs = [(2, 9, "isnad", "1", "3"), (10, 20, "matn", "1", "0")]
        self.assertEqual(tg.opening_verb(runs)[0], (1, 1, "isnad", "0", "0"))
        self.assertEqual(tg.opening_verb(runs)[1:], runs)
        leftover = [(1, 1, "matn", "1", "0"), *runs]       # the matn of the hadith it was joined to ran into it
        self.assertEqual(tg.opening_verb(leftover), [(1, 1, "isnad", "0", "0"), *runs])

    def test_runs_that_cover_the_first_word_or_start_later_stay(self):
        covered = [(1, 9, "isnad", "1", "3")]
        self.assertIs(tg.opening_verb(covered), covered)
        later = [(3, 9, "isnad", "1", "3")]
        self.assertIs(tg.opening_verb(later), later)
        matn = [(2, 9, "matn", "1", "0")]
        self.assertIs(tg.opening_verb(matn), matn)
