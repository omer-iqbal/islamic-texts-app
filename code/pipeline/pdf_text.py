"""pdf_text - The characters of a PDF's text layer with their font, size and place, with the standard library only.

Enough of the PDF format for a book set in one program: cross-reference and object streams, Flate
streams, the page tree, simple and Type0 fonts with a ToUnicode map (or a simple encoding), and the
text operators. It draws nothing. Images, colours and clipping are passed over.

    doc = Pdf(path.read_bytes())
    for page in doc.pages():
        for g in doc.glyphs(page): g.text, g.x, g.y, g.size, g.font, g.width

g.face is the number of the font's object: a PDF can hold several cuts of one font, and where a font's
characters are only shapes, two cuts can have another shape for the same character.
glyphs(page, upright=True) gives the places as a reader sees them, on a page that the PDF turns or shifts.

A PDF object is read as: a dict (names as str keys), a list, Name (a str), bytes (a string), int, float, bool,
None, Ref, or Stream. A character with no Unicode is given as U+FFFD, so that a caller can count it.
"""

from __future__ import annotations

import re
import zlib
from dataclasses import dataclass

WS = b"\x00\t\n\x0c\r "
DELIM = b"()<>[]{}/%"
MISSING = "\ufffd"


class Name(str):
    """A PDF name, without its slash."""


@dataclass(frozen=True)
class Ref:
    num: int
    gen: int


@dataclass
class Stream:
    info: dict
    raw: bytes


class Op(str):
    """An operator or keyword."""


@dataclass
class Glyph:
    text: str
    x: float
    y: float
    size: float
    font: str
    width: float
    face: int = 0


class Lexer:
    def __init__(self, data: bytes, pos: int = 0):
        self.d, self.p = data, pos

    def skip(self) -> None:
        d, n = self.d, len(self.d)
        while self.p < n:
            c = d[self.p]
            if c in WS:
                self.p += 1
            elif c == 0x25:
                while self.p < n and d[self.p] not in b"\r\n":
                    self.p += 1
            else:
                return

    def next(self):
        """The next object or operator; None-like end is the Op ''."""
        self.skip()
        d, p = self.d, self.p
        if p >= len(d):
            return Op("")
        c = d[p]
        if c == 0x2F:
            m = re.compile(rb"/([^\x00\t\n\x0c\r ()<>\[\]{}/%]*)").match(d, p)
            self.p = m.end()
            return Name(re.sub(rb"#([0-9A-Fa-f]{2})", lambda h: bytes([int(h[1], 16)]), m[1]).decode("latin-1"))
        if c == 0x28:
            return self._string()
        if d[p:p + 2] == b"<<":
            self.p += 2
            out = {}
            while True:
                k = self.next()
                if k == ">>" and isinstance(k, Op):
                    return out
                if not isinstance(k, Name):
                    raise ValueError(f"a dictionary key is not a name at {p}")
                out[str(k)] = self._value()
        if c == 0x3C:
            e = d.index(b">", p)
            h = re.sub(rb"[^0-9A-Fa-f]", b"", d[p + 1:e])
            self.p = e + 1
            return bytes.fromhex((h + b"0" * (len(h) % 2)).decode())
        if c == 0x5B:
            self.p += 1
            out = []
            while True:
                v = self._value()
                if isinstance(v, Op) and v == "]":
                    return out
                out.append(v)
        if d[p:p + 2] == b">>":
            self.p += 2
            return Op(">>")
        if c in b"]{})>":
            self.p += 1
            return Op(chr(c))
        m = re.compile(rb"[^\x00\t\n\x0c\r ()<>\[\]{}/%]+").match(d, p)
        self.p = m.end()
        w = m[0]
        if re.fullmatch(rb"[+-]?\d+", w):
            return int(w)
        if re.fullmatch(rb"[+-]?(\d+\.\d*|\.\d+)", w):
            return float(w)
        return {b"true": True, b"false": False, b"null": None}.get(w, Op(w.decode("latin-1")))

    def _value(self):
        """An object, with 'n g R' read as a reference."""
        v = self.next()
        if type(v) is int:
            m = re.compile(rb"[\x00\t\n\x0c\r ]+(\d+)[\x00\t\n\x0c\r ]+R(?![^\x00\t\n\x0c\r ()<>\[\]{}/%])").match(self.d, self.p)
            if m:
                self.p = m.end()
                return Ref(v, int(m[1]))
        return v

    def _string(self) -> bytes:
        d, p, depth, out = self.d, self.p + 1, 1, bytearray()
        esc = {0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12}
        while True:
            c = d[p]
            if c == 0x5C:
                e = d[p + 1]
                m = re.compile(rb"[0-7]{1,3}").match(d, p + 1)
                if m:
                    out.append(int(m[0], 8) & 255)
                    p = m.end()
                    continue
                if e in b"\r\n":
                    p += 3 if d[p + 1:p + 3] == b"\r\n" else 2
                    continue
                out.append(esc.get(e, e))
                p += 2
                continue
            if c == 0x28:
                depth += 1
            elif c == 0x29:
                depth -= 1
                if not depth:
                    self.p = p + 1
                    return bytes(out)
            out.append(c)
            p += 1


def unpredict(data: bytes, parms: dict) -> bytes:
    """Undo a PNG predictor (the only kind cross-reference and object streams use)."""
    if parms.get("Predictor", 1) < 10:
        return data
    n = max(1, parms.get("Colors", 1) * parms.get("BitsPerComponent", 8) // 8)
    w = (parms.get("Colors", 1) * parms.get("BitsPerComponent", 8) * parms.get("Columns", 1) + 7) // 8
    out, prev = bytearray(), bytearray(w)
    for i in range(0, len(data), w + 1):
        kind, row = data[i], bytearray(data[i + 1:i + 1 + w])
        for j in range(len(row)):
            a = row[j - n] if j >= n else 0
            b = prev[j]
            c = prev[j - n] if j >= n else 0
            if kind == 1:
                row[j] = (row[j] + a) & 255
            elif kind == 2:
                row[j] = (row[j] + b) & 255
            elif kind == 3:
                row[j] = (row[j] + (a + b) // 2) & 255
            elif kind == 4:
                q = a + b - c
                pa, pb, pc = abs(q - a), abs(q - b), abs(q - c)
                row[j] = (row[j] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += row
        prev = row
    return bytes(out)


def cmap_table(data: bytes) -> dict[int, str]:
    """A ToUnicode CMap's code -> text."""
    out: dict[int, str] = {}
    uni = lambda b: b.decode("utf-16-be", "replace")  # noqa: E731
    lex, stack = Lexer(data), []
    while True:
        v = lex.next()
        if not isinstance(v, Op):
            stack.append(v)
            continue
        if v == "":
            return out
        if v == "endbfchar":
            for a, b in zip(stack[0::2], stack[1::2]):
                out[int.from_bytes(a, "big")] = uni(b)
        elif v == "endbfrange":
            for a, b, c in zip(stack[0::3], stack[1::3], stack[2::3]):
                lo, hi = int.from_bytes(a, "big"), int.from_bytes(b, "big")
                for k in range(lo, hi + 1):
                    if isinstance(c, list):
                        out[k] = uni(c[k - lo])
                    else:
                        out[k] = uni(c[:-2] + (int.from_bytes(c[-2:], "big") + k - lo).to_bytes(2, "big"))
        stack = []


# The names of the characters of Windows' Latin set, 0x20-0x7E, 0x80-0x9F and 0xA1-0xFF ('.': no name there).
LATIN = [(0x20, """space exclam quotedbl numbersign dollar percent ampersand quotesingle parenleft parenright asterisk
    plus comma hyphen period slash zero one two three four five six seven eight nine colon semicolon less equal
    greater question at A B C D E F G H I J K L M N O P Q R S T U V W X Y Z bracketleft backslash bracketright
    asciicircum underscore grave a b c d e f g h i j k l m n o p q r s t u v w x y z braceleft bar braceright
    asciitilde"""),
         (0x80, """Euro . quotesinglbase florin quotedblbase ellipsis dagger daggerdbl circumflex perthousand Scaron
    guilsinglleft OE . Zcaron . . quoteleft quoteright quotedblleft quotedblright bullet endash emdash tilde
    trademark scaron guilsinglright oe . zcaron Ydieresis"""),
         (0xA1, """exclamdown cent sterling currency yen brokenbar section dieresis copyright ordfeminine
    guillemotleft logicalnot . registered macron degree plusminus twosuperior threesuperior acute mu paragraph
    periodcentered cedilla onesuperior ordmasculine guillemotright onequarter onehalf threequarters questiondown
    Agrave Aacute Acircumflex Atilde Adieresis Aring AE Ccedilla Egrave Eacute Ecircumflex Edieresis Igrave
    Iacute Icircumflex Idieresis Eth Ntilde Ograve Oacute Ocircumflex Otilde Odieresis multiply Oslash Ugrave
    Uacute Ucircumflex Udieresis Yacute Thorn germandbls agrave aacute acircumflex atilde adieresis aring ae
    ccedilla egrave eacute ecircumflex edieresis igrave iacute icircumflex idieresis eth ntilde ograve oacute
    ocircumflex otilde odieresis divide oslash ugrave uacute ucircumflex udieresis yacute thorn ydieresis""")]
GLYPHS = {name: bytes([first + k]).decode("cp1252") for first, names in LATIN
          for k, name in enumerate(names.split()) if name != "."}
GLYPHS |= {"fi": "fi", "fl": "fl", "mu1": "\u00b5"}


def glyph_text(name: str) -> str:
    """The text of a glyph name: a Latin character's name, or uniXXXX."""
    m = re.fullmatch(r"uni([0-9A-F]{4})", name)
    return chr(int(m[1], 16)) if m else GLYPHS.get(str(name), MISSING)


class Font:
    def __init__(self, doc: Pdf, info: dict):
        self.name = str(info.get("BaseFont", "")).split("+")[-1]
        self.face = 0
        self.wide = info.get("Subtype") == "Type0"
        tu = doc.get(info.get("ToUnicode"))
        self.uni = cmap_table(doc.data(tu)) if isinstance(tu, Stream) else {}
        self.widths: dict[int, float] = {}
        self.default = 0.0
        if self.wide:
            d = doc.get(doc.get(info["DescendantFonts"])[0])
            self.default = d.get("DW", 1000)
            w, i = doc.get(d.get("W")) or [], 0
            while i < len(w):
                a, b = w[i], doc.get(w[i + 1])
                if isinstance(b, list):
                    self.widths.update({a + k: doc.get(v) for k, v in enumerate(b)})
                    i += 2
                else:
                    self.widths.update({k: doc.get(w[i + 2]) for k in range(a, b + 1)})
                    i += 3
        else:
            first = info.get("FirstChar", 0)
            self.widths = {first + k: doc.get(v) for k, v in enumerate(doc.get(info.get("Widths")) or [])}
            enc = doc.get(info.get("Encoding"))
            base = enc if isinstance(enc, Name) else (enc or {}).get("BaseEncoding")
            codec = "mac_roman" if base == "MacRomanEncoding" else "cp1252"
            table = {c: bytes([c]).decode(codec, "replace") for c in range(32, 256)}
            if isinstance(enc, dict):
                at = 0
                for v in doc.get(enc.get("Differences")) or []:
                    if isinstance(v, Name):
                        table[at] = glyph_text(v)
                        at += 1
                    else:
                        at = v
            self.uni = {**table, **self.uni}

    def codes(self, s: bytes):
        return [int.from_bytes(s[i:i + 2], "big") for i in range(0, len(s), 2)] if self.wide else list(s)


def mul(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2],
            a[2] * b[1] + a[3] * b[3], a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


class Pdf:
    def __init__(self, data: bytes):
        self.d = data
        self.at: dict[int, tuple] = {}
        self.cache: dict[int, object] = {}
        self.fonts: dict[object, Font] = {}
        self.trailer: dict = {}
        pos = int(re.findall(rb"startxref\s+(\d+)", data)[-1])
        seen = set()
        while pos is not None and pos not in seen:
            seen.add(pos)
            pos = self._xref(pos)

    def _xref(self, pos: int):
        if self.d[pos:pos + 4] == b"xref":
            lex = Lexer(self.d, pos + 4)
            while True:
                a = lex.next()
                if not isinstance(a, int):
                    break
                n = lex.next()
                for k in range(a, a + n):
                    off, _, kind = lex.next(), lex.next(), lex.next()
                    if kind == "n":
                        self.at.setdefault(k, (1, off, 0))
            info = lex.next()
        else:
            s = self._at(pos)
            info, w = s.info, s.info["W"]
            body, size = self.data(s), sum(w)
            idx = info.get("Index") or [0, info["Size"]]
            rows = iter(range(0, len(body), size))
            for a, n in zip(idx[0::2], idx[1::2]):
                for k in range(a, a + n):
                    r = next(rows)
                    f0, f1 = r + w[0], r + w[0] + w[1]
                    kind = int.from_bytes(body[r:f0], "big") if w[0] else 1
                    v = (kind, int.from_bytes(body[f0:f1], "big"), int.from_bytes(body[f1:r + size], "big"))
                    if kind:
                        self.at.setdefault(k, v)
        for k, v in info.items():
            self.trailer.setdefault(k, v)
        return info.get("Prev")

    def _at(self, pos: int):
        lex = Lexer(self.d, pos)
        lex.next(), lex.next()
        if lex.next() != "obj":
            raise ValueError(f"no object at {pos}")
        v = lex._value()
        if isinstance(v, dict):
            lex.skip()
            if self.d[lex.p:lex.p + 6] == b"stream":
                p = lex.p + 6
                p += 2 if self.d[p:p + 2] == b"\r\n" else 1
                n = self.get(v["Length"])
                return Stream(v, self.d[p:p + n])
        return v

    def get(self, v):
        """The object itself: a reference followed."""
        while isinstance(v, Ref):
            if v.num not in self.cache:
                kind, a, b = self.at.get(v.num, (0, 0, 0))
                if kind == 1:
                    self.cache[v.num] = self._at(a)
                elif kind == 2:
                    self._unpack(a)
                else:
                    self.cache[v.num] = None
            v = self.cache[v.num]
        return v

    def _unpack(self, num: int) -> None:
        s = self.get(Ref(num, 0))
        body = self.data(s)
        lex = Lexer(body)
        head = [lex.next() for _ in range(2 * s.info["N"])]
        for n, off in zip(head[0::2], head[1::2]):
            if self.at.get(n, (0, 0))[:2] == (2, num):
                self.cache[n] = Lexer(body, s.info["First"] + off)._value()

    def data(self, s: Stream) -> bytes:
        f, parms = self.get(s.info.get("Filter")), self.get(s.info.get("DecodeParms"))
        if f is None:
            return s.raw
        f, parms = (f if isinstance(f, list) else [f]), (parms if isinstance(parms, list) else [parms])
        out = s.raw
        for name, p in zip(f, parms + [None] * len(f)):
            if name != "FlateDecode":
                raise ValueError(f"filter {name}")
            out = unpredict(zlib.decompressobj().decompress(out), self.get(p) or {})
        return out

    def pages(self) -> list[dict]:
        """Every page in reading order, with the Resources, MediaBox and Rotate it inherits."""
        out = []

        def walk(ref, above):
            n = self.get(ref)
            here = {**above, **{k: n[k] for k in above if k in n}}
            if "Kids" in n:
                for k in self.get(n["Kids"]):
                    walk(k, here)
            else:
                out.append({**n, **here})

        walk(self.get(self.trailer["Root"])["Pages"], {"Resources": None, "MediaBox": None, "Rotate": 0})
        return out

    def font(self, ref) -> Font:
        key = ref if isinstance(ref, Ref) else id(ref)
        if key not in self.fonts:
            self.fonts[key] = Font(self, self.get(ref))
            self.fonts[key].face = ref.num if isinstance(ref, Ref) else 0
        return self.fonts[key]

    def upright(self, page: dict) -> tuple:
        """The matrix from the page's own measures to its picture: its lower left corner is 0, 0."""
        a, b, c, d = (self.get(v) for v in self.get(page["MediaBox"]))
        turn = (self.get(page["Rotate"]) or 0) % 360
        return {0: (1, 0, 0, 1, -a, -b), 90: (0, -1, 1, 0, -b, c), 180: (-1, 0, 0, -1, c, d),
                270: (0, 1, -1, 0, d, -a)}[turn]

    def glyphs(self, page: dict, upright: bool = False) -> list[Glyph]:
        c = self.get(page.get("Contents"))
        parts = [self.get(x) for x in c] if isinstance(c, list) else [c] if c else []
        out: list[Glyph] = []
        ctm = self.upright(page) if upright else (1, 0, 0, 1, 0, 0)
        self._run(b"\n".join(self.data(x) for x in parts), self.get(page["Resources"]) or {}, ctm, out)
        return out

    def _run(self, body: bytes, res: dict, ctm, out: list[Glyph]) -> None:
        fonts, xobj = self.get(res.get("Font")) or {}, self.get(res.get("XObject")) or {}
        lex, st, stack = Lexer(body), [], []
        g = {"ctm": ctm, "font": None, "size": 0.0, "tc": 0.0, "tw": 0.0, "tz": 1.0, "tl": 0.0, "ts": 0.0}
        tm = lm = (1, 0, 0, 1, 0, 0)

        def show(s: bytes):
            nonlocal tm
            f = g["font"]
            for code in f.codes(s):
                w = f.widths.get(code, f.default) / 1000
                m = mul((g["size"] * g["tz"], 0, 0, g["size"], 0, g["ts"]), mul(tm, g["ctm"]))
                size = (m[2] ** 2 + m[3] ** 2) ** 0.5
                adv = (w * g["size"] + g["tc"] + (g["tw"] if code == 32 and not f.wide else 0)) * g["tz"]
                out.append(Glyph(f.uni.get(code, MISSING), m[4], m[5], size, f.name, w * m[0], f.face))
                tm = mul((1, 0, 0, 1, adv, 0), tm)

        def move(x, y):
            nonlocal tm, lm
            tm = lm = mul((1, 0, 0, 1, x, y), lm)

        while True:
            v = lex._value()
            if not isinstance(v, Op):
                st.append(v)
                continue
            if v == "":
                return
            if v == "q":
                stack.append(dict(g))
            elif v == "Q":
                g = stack.pop()
            elif v == "cm":
                g["ctm"] = mul(tuple(st[-6:]), g["ctm"])
            elif v == "BT":
                tm = lm = (1, 0, 0, 1, 0, 0)
            elif v == "Tf":
                g["font"], g["size"] = self.font(fonts[st[-2]]), st[-1]
            elif v in ("Tc", "Tw", "TL", "Ts"):
                g[v.lower()] = st[-1]
            elif v == "Tz":
                g["tz"] = st[-1] / 100
            elif v == "Td":
                move(*st[-2:])
            elif v == "TD":
                g["tl"] = -st[-1]
                move(*st[-2:])
            elif v == "Tm":
                tm = lm = tuple(st[-6:])
            elif v == "T*":
                move(0, -g["tl"])
            elif v == "Tj":
                show(st[-1])
            elif v == "'":
                move(0, -g["tl"])
                show(st[-1])
            elif v == '"':
                g["tw"], g["tc"] = st[-3], st[-2]
                move(0, -g["tl"])
                show(st[-1])
            elif v == "TJ":
                for x in st[-1]:
                    if isinstance(x, bytes):
                        show(x)
                    else:
                        tm = mul((1, 0, 0, 1, -x / 1000 * g["size"] * g["tz"], 0), tm)
            elif v == "BI":
                e = re.compile(rb"[\x00\t\n\x0c\r ]EI(?=[\x00\t\n\x0c\r ]|$)").search(body, lex.p)
                lex.p = e.end()
            elif v == "Do":
                x = self.get(xobj.get(st[-1]))
                if isinstance(x, Stream) and x.info.get("Subtype") == "Form":
                    m = tuple(self.get(x.info.get("Matrix")) or (1, 0, 0, 1, 0, 0))
                    self._run(self.data(x), self.get(x.info.get("Resources")) or res, mul(m, g["ctm"]), out)
            st = []
