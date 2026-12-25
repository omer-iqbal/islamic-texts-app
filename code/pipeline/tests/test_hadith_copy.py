"""Tests for hadith_copy.py: a Shamela 4 copy of a hadith print written to data/text, the editor's notes apart."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hadith_copy as hc  # noqa: E402
import hadith_text as ht  # noqa: E402

QAL, AN, NAFI = "\u0642\u0627\u0644", "\u0639\u0646", "\u0646\u0627\u0641\u0639"
NOTE = f'<span data-type="title">[{hc.TALIQ}]</span> {QAL}'
TITLE = f"<span data-type='title' id=toc-2>{NAFI}</span>"


def rec(i: int, part: str, page: int | None, body: str, foot: str | None = None) -> dict:
    return {"page_id": 100 + i, "book_id": 1, "shamela_page_id": i, "part": part, "page_num": page,
            "sequence_num": 1, "body": body, "footnotes": foot, "hints": None, "services_raw": None}


AHMAD = [  # the file's order is not the book's: shamela_page_id is
    rec(3, "1", 178, f"2 - {AN} (1)", f"(1) {NAFI}\r= {QAL}"),
    rec(1, "1", 1, f"{QAL}\r\r{AN}"),
    rec(2, "1", 177, f"{TITLE}\r1 - {QAL} {AN}"),
    rec(4, "2", 5, f"3 - {QAL}", f"(1) {AN}"),
    rec(5, "2", 5, f"{NAFI}", f"(2) {QAL}"),         # a page the copy gives twice
]
AHMAD_TOC = [  # title_id (the toc's own), its parent's title_id; shamela_title_id is the text's toc-N
    {"title_id": 50, "book_id": 1, "page_id": 102, "parent_id": 40, "shamela_title_id": 2, "title_text": NAFI},
    {"title_id": 40, "book_id": 1, "page_id": 102, "parent_id": None, "shamela_title_id": 1, "title_text": QAL},
]
DARIMI = [
    rec(1, "1", None, f"{QAL}\r{AN}"),
    rec(2, "1", 153, f"1 - {QAL} \u2997\u0661\u0665\u0664\u2998 {AN} \r{NOTE}"),
    rec(3, "1", 154, f"2 - {AN}\r{NOTE}\r\r3 - {NAFI}\r{NOTE} {AN}"),
]


class Copy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raw = Path(self.tmp.name) / "raw"
        self.root = Path(self.tmp.name) / "text"
        man = {"shamela4": {}, "shamela4_revision": "rev"}
        for coll, recs, toc in (("musnad-ahmad", AHMAD, AHMAD_TOC), ("sunan-darimi", DARIMI, [])):
            p = hc.source(coll, self.raw)
            p.parent.mkdir(parents=True)
            p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
            t = p.with_name("toc.jsonl")
            t.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in toc), encoding="utf-8")
            man["shamela4"][hc.COPIES[coll]["shamela4"]] = {"folder": "x", "files": {
                n: {"sha256": hashlib.sha256(f.read_bytes()).hexdigest()} for n, f in (("pages.jsonl", p), ("toc.jsonl", t))}}
        (self.raw / "hadith" / hc.MANIFEST.name).write_text(json.dumps(man), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_copy(self, replace=False):
        return hc.run(["musnad-ahmad", "sunan-darimi"], self.raw, self.root, replace=replace, report=None)

    def test_one_of_the_seven_beside_its_openiti_copy(self):
        # one record per hadith, pages repeated, footnotes per record, and a part named in words (volume 0)
        intro = "\u0627\u0644\u0645\u0642\u062f\u0645\u0629"
        recs = [rec(1, intro, 1, QAL), rec(2, "1", 3, f"1 - {AN}", f"(1) {NAFI}"),
                rec(3, "1", 3, f"2 - {QAL}", f"(1) {AN}"), rec(4, "1", 4, f"3 - {NAFI}")]
        p = hc.source("bukhari", self.raw)
        p.parent.mkdir(parents=True)
        p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
        p.with_name("toc.jsonl").write_text("", encoding="utf-8")
        man = {"shamela4_revision": "rev", "shamela4": {"1458": {"folder": "x", "files": {
            n: {"sha256": hashlib.sha256(p.with_name(n).read_bytes()).hexdigest()} for n in ("pages.jsonl", "toc.jsonl")}}}}
        (self.raw / "hadith" / hc.SEVEN_MANIFEST).write_text(json.dumps(man), encoding="utf-8")
        old = self.root / "bukhari" / ht.PRINTS["bukhari"] / "bukhari.md"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"openiti")
        hc.run(["bukhari"], self.raw, self.root, report=None)
        d = hc.print_dir("bukhari", self.root)
        self.assertEqual(d, old.parent / "shamela4")
        self.assertEqual(old.read_bytes(), b"openiti")       # the OpenITI copy is not touched
        self.assertEqual(ht.read(d / "vol-00.md"), f'<page n="0:1"/>\n{QAL}\n')
        self.assertEqual(ht.read(d / "vol-01.md"), f'<page n="1:3"/>\n1 - {AN}\n<page n="1:3"/>\n2 - {QAL}\n'
                                                   f'<page n="1:4"/>\n3 - {NAFI}\n')
        self.assertEqual(ht.read(d / "vol-01-editor.md"),
                         f'<note page="1:3">\n(1) {NAFI}\n</note>\n<note page="1:3-2">\n(1) {AN}\n</note>\n')
        meta = json.loads(ht.read(d / "copy.json"))
        self.assertEqual(meta["parts named in words (volume: the copy's part)"], {"0": intro})

    def test_two_parts_named_in_words_stop(self):
        with self.assertRaises(hc.CopyError):
            hc.volumes("bukhari", [rec(1, "a", 1, QAL), rec(2, "b", 1, QAL)])

    def test_ahmad_pages_in_order_footnotes_apart(self):
        self.run_copy()
        d = hc.print_dir("musnad-ahmad", self.root)
        self.assertEqual(ht.read(d / "vol-01.md"),
                         f'<page n="1:1"/>\n{QAL}\n\n{AN}\n'
                         f'<page n="1:177"/>\n{TITLE}\n1 - {QAL} {AN}\n'
                         f'<page n="1:178"/>\n2 - {AN} (1)\n')
        self.assertEqual(ht.read(d / "vol-01-editor.md"), f'<note page="1:178">\n(1) {NAFI}\n= {QAL}\n</note>\n')
        self.assertEqual(ht.read(d / "vol-02-editor.md"),
                         f'<note page="2:5">\n(1) {AN}\n</note>\n<note page="2:5-2">\n(2) {QAL}\n</note>\n')
        meta = json.loads(ht.read(d / "copy.json"))
        self.assertEqual(meta["print"], "musnad-ahmad-ibn-hanbal:al-risala-1421")
        self.assertEqual(meta["counts"]["editor notes"], 3)
        # the toc: in the text's order; a title only where the text has no tag for it (toc-1)
        self.assertEqual(ht.read(d / "toc.csv"), f"id,parent,page,title\n1,,1:177,{QAL}\n2,1,1:177,\n")

    def test_a_toc_entry_on_another_page_than_its_tag_stops(self):
        recs = hc.read_records(hc.source("musnad-ahmad", self.raw))
        with self.assertRaises(hc.CopyError):
            hc.toc_rows("musnad-ahmad", recs, [dict(AHMAD_TOC[0], page_id=103)])

    def test_darimi_notes_cut_out_and_put_back(self):
        self.run_copy()
        d = hc.print_dir("sunan-darimi", self.root)
        self.assertEqual(ht.read(d / "vol-01.md"),
                         f'<page n="1"/>\n{QAL}\n{AN}\n'
                         f'<page n="1:153"/>\n1 - {QAL} \u2997\u0661\u0665\u0664\u2998 {AN} \n<note n="1"/>\n'
                         f'<page n="1:154"/>\n2 - {AN}\n<note n="2"/>\n\n3 - {NAFI}\n<note n="3"/>\n')
        self.assertEqual(ht.read(d / "vol-01-editor.md"),
                         f'<note n="1">\n{NOTE}\n</note>\n<note n="2">\n{NOTE}\n</note>\n<note n="3">\n{NOTE} {AN}\n</note>\n')

    def test_read_back_gives_the_records(self):
        recs = hc.read_records(hc.source("sunan-darimi", self.raw))
        contents = hc.files("sunan-darimi", recs)
        back = hc.read_back("sunan-darimi", contents)
        self.assertEqual([r["body"] for r in back], [r["body"] for r in recs])
        broken = dict(contents)
        broken["vol-01.md"] = broken["vol-01.md"].replace(f"{AN} \n", f"{AN}\n")
        with self.assertRaises(hc.CopyError):
            hc.prove("sunan-darimi", recs, broken)

    def test_written_once_tags_kept_and_a_change_stops(self):
        self.run_copy()
        p = hc.print_dir("musnad-ahmad", self.root) / "vol-01.md"
        tagged = ht.read(p).replace("1 - ", '<hadith n="1">\n1 - ', 1)
        p.write_bytes(tagged.replace(f"{AN}\n<page n=\"1:178\"/>", f"{AN}\n</hadith>\n<page n=\"1:178\"/>").encode())
        done = self.run_copy()
        self.assertEqual(done["musnad-ahmad"]["files"]["same (with the hadith tags)"], 1)
        p.write_bytes(ht.read(p).replace(QAL, AN, 1).encode())
        with self.assertRaises(ht.WriteError):
            self.run_copy()

    def test_strip_copy_takes_out_tag_lines_and_tags_inside_lines(self):
        plain = f'<page n="1:3"/>\n{QAL} {AN}\n<page n="1:4"/>\n{NAFI}\n'
        tagged = (f'<page n="1:3"/>\n<chapter n="2">\n{QAL} </chapter>{AN}\n</hadith>\n<page n="1:4"/>\n'
                  f'<hadith n="7" part="2">\n{NAFI}\n</hadith>\n')
        self.assertEqual(hc.strip_copy(tagged), plain)

    def test_a_line_feed_or_a_tag_in_the_copy_stops(self):
        p = hc.source("sunan-darimi", self.raw)
        p.write_text(json.dumps(dict(DARIMI[0], body=f"{QAL}\n{AN}")) + "\n", encoding="utf-8")
        with self.assertRaises(hc.CopyError):
            hc.read_records(p)
        p.write_text(json.dumps(dict(DARIMI[0], body='<page n="1"/>')) + "\n", encoding="utf-8")
        with self.assertRaises(hc.CopyError):
            hc.read_records(p)

    def test_a_note_inside_a_line_stops(self):
        recs = [rec(1, "1", 5, f"{QAL} {NOTE}")]
        with self.assertRaises(hc.CopyError):
            hc.files("sunan-darimi", recs)

    def test_another_download_stops(self):
        p = hc.source("musnad-ahmad", self.raw)
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaises(hc.CopyError):
            self.run_copy()


if __name__ == "__main__":
    unittest.main()
