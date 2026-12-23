"""Tests for pdf_text.py on small made-up PDFs: objects, streams, fonts, and where the characters are.

Run from the project root:
    .venv\\Scripts\\python.exe -m unittest discover -s code/pipeline/tests -p "test_pdf_text*"
"""

from __future__ import annotations

import sys
import unittest
import zlib
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))

from pdf_text import MISSING, Lexer, Pdf, cmap_table, glyph_text, unpredict  # noqa: E402

CMAP = b"""1 begincodespacerange <0000> <FFFF> endcodespacerange
2 beginbfchar <0003> <0041> <0004> <00660069> endbfchar
2 beginbfrange <0010> <0012> <0061> <0020> <0021> [<0078> <0079>] endbfrange"""


def stream(data: bytes, extra: bytes = b"", pack: bool = True) -> bytes:
    body = zlib.compress(data) if pack else data
    f = b"/Filter /FlateDecode " if pack else b""
    return b"<< %s%s/Length %d >>\nstream\n" % (f, extra, len(body)) + body + b"\nendstream"


def pdf(objects: dict[int, bytes]) -> bytes:
    """A PDF with a plain cross-reference table; object 1 is the catalogue."""
    out, at = b"%PDF-1.4\n", {}
    for n, body in objects.items():
        at[n] = len(out)
        out += b"%d 0 obj\n" % n + body + b"\nendobj\n"
    start, size = len(out), max(objects) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % size
    for n in range(1, size):
        out += b"%010d 00000 %s \n" % (at.get(n, 0), b"n" if n in at else b"f")
    return out + b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (size, start)


def book(content: bytes) -> dict[int, bytes]:
    return {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>",
        3: b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>",
        4: stream(content),
        5: b"<< /Type /Font /Subtype /TrueType /BaseFont /ABCDEF+Plain /FirstChar 65 /Widths [500 600 700] "
           b"/Encoding << /BaseEncoding /WinAnsiEncoding /Differences [67 /quoteright /oddname] >> >>",
        6: b"<< /Type /Font /Subtype /Type0 /BaseFont /Wide,Italic /ToUnicode 7 0 R /DescendantFonts [8 0 R] >>",
        7: stream(CMAP),
        8: b"<< /Type /Font /DW 900 /W [3 [400 450] 16 18 250] >>",
    }


class Objects(unittest.TestCase):
    def test_the_lexer_reads_every_kind_of_object(self):
        d = Lexer(b"<< /A#20b 1 /C [ 2 0 R (a\\(b\\051\\n(c)) <4142> -.5 true null ] >> % note\n Tj")._value()
        self.assertEqual(d["A b"], 1)
        self.assertEqual((d["C"][0].num, d["C"][1:]), (2, [b"a(b)\n(c)", b"AB", -0.5, True, None]))

    def test_a_cmap_gives_text_for_single_codes_and_ranges(self):
        self.assertEqual(cmap_table(CMAP), {3: "A", 4: "fi", 16: "a", 17: "b", 18: "c", 32: "x", 33: "y"})

    def test_glyph_names(self):
        self.assertEqual([glyph_text(n) for n in ("A", "space", "quoteright", "Euro", "Zcaron", "Ydieresis", "mu", "Agrave",
                                                  "germandbls", "ydieresis", "uni0627", "nothing")],
                         ["A", " ", "\u2019", "\u20ac", "\u017d", "\u0178", "\u00b5", "\u00c0", "\u00df", "\u00ff",
                          "\u0627", MISSING])

    def test_the_png_predictor_is_undone(self):
        # Row 1 as it is, row 2 as the difference from the row above, row 3 from the byte before.
        data = bytes([0, 1, 2, 3, 2, 1, 1, 1, 1, 5, 1, 1])
        self.assertEqual(unpredict(data, {"Predictor": 12, "Columns": 3}), bytes([1, 2, 3, 2, 3, 4, 5, 6, 7]))
        self.assertEqual(unpredict(b"abc", {}), b"abc")


class Characters(unittest.TestCase):
    def glyphs(self, content: bytes):
        doc = Pdf(pdf(book(content)))
        return doc.glyphs(doc.pages()[0])

    def test_text_font_size_and_place(self):
        g = self.glyphs(b"BT /F1 1 Tf 10 0 0 10 100 200 Tm (AB) Tj 0 -1.2 TD (C) Tj ET")
        self.assertEqual([c.text for c in g], ["A", "B", "\u2019"])
        self.assertEqual({c.font for c in g}, {"Plain"})
        self.assertEqual([(round(c.x, 3), round(c.y, 3), c.size) for c in g], [(100, 200, 10), (105, 200, 10), (100, 188, 10)])
        self.assertAlmostEqual(g[1].width, 6.0)

    def test_spacing_moves_the_next_character(self):
        g = self.glyphs(b"BT /F1 10 Tf 1 Tc 100 200 Td [(A) -100 (B)] TJ ET")
        self.assertAlmostEqual(g[1].x, 100 + 5 + 1 + 1)

    def test_a_two_byte_font_with_its_unicode_map(self):
        g = self.glyphs(b"q 2 0 0 2 0 0 cm BT /F2 5 Tf 10 20 Td <000300040010> Tj ET Q")
        self.assertEqual([(c.text, c.x, c.y, c.size, c.font) for c in g],
                         [("A", 20, 40, 10, "Wide,Italic"), ("fi", 24, 40, 10, "Wide,Italic"), ("a", 28.5, 40, 10, "Wide,Italic")])

    def test_the_font_object_of_a_character(self):
        g = self.glyphs(b"BT /F1 10 Tf (A) Tj /F2 10 Tf <0003> Tj ET")
        self.assertEqual([(c.text, c.face) for c in g], [("A", 5), ("A", 6)])

    def test_places_as_a_reader_sees_them_on_a_turned_page(self):
        o = book(b"BT /F1 10 Tf 30 50 Td (A) Tj ET")
        for turn, place in ((b"", (20, 45)), (b"/Rotate 90", (45, 80)), (b"/Rotate 180", (80, 155)), (b"/Rotate 270", (155, 20))):
            with self.subTest(turn=turn):       # the page is 100 wide and 200 high, its corner at 10, 5
                o[2] = book(b"")[2][:-2] + b"/MediaBox [10 5 110 205] " + turn + b" >>"
                doc = Pdf(pdf(o))
                g, = doc.glyphs(doc.pages()[0], upright=True)
                self.assertEqual((g.x, g.y), place)
                g, = doc.glyphs(doc.pages()[0])
                self.assertEqual((g.x, g.y), (30, 50))

    def test_a_character_without_unicode_is_counted_not_dropped(self):
        self.assertEqual([c.text for c in self.glyphs(b"BT /F1 10 Tf (D) Tj /F2 10 Tf <0099> Tj ET")], [MISSING, MISSING])


class Files(unittest.TestCase):
    def test_object_streams_and_a_cross_reference_stream(self):
        o = book(b"BT /F1 10 Tf 0 0 Td (A) Tj ET")
        packed = {n: o[n] for n in (1, 2, 3)}
        head, body = b"", b""
        for n, b in packed.items():
            head += b"%d %d " % (n, len(body))
            body += b + b" "
        out, at = b"%PDF-1.5\n", {}
        for n in (4, 5, 6, 7, 8, 9):
            at[n] = len(out)
            b = stream(head + body, b"/Type /ObjStm /N 3 /First %d " % len(head)) if n == 9 else o[n]
            out += b"%d 0 obj\n" % n + b + b"\nendobj\n"
        rows = [(0, 0, 0)] + [(2, 9, k) for k in range(3)] + [(1, at[n], 0) for n in (4, 5, 6, 7, 8, 9)]
        rows.append((1, len(out), 0))
        table = b"".join(bytes([a]) + b.to_bytes(2, "big") + bytes([c]) for a, b, c in rows)
        start = len(out)
        out += b"10 0 obj\n" + stream(table, b"/Type /XRef /W [1 2 1] /Size 11 /Root 1 0 R ") + b"\nendobj\n"
        doc = Pdf(out + b"startxref\n%d\n%%%%EOF" % start)
        self.assertEqual([g.text for g in doc.glyphs(doc.pages()[0])], ["A"])


if __name__ == "__main__":
    unittest.main()
