"""r4fix2: research only. Fix 2 of the second-link check: roots with w or y. Analyses often give a hollow or
defective word the root with w where the dictionaries file it under y, or the reverse (sara "became": S-y-r, not
S-w-r). For a right-read word whose root has w or y, the twin root (w and y swapped) is taken:
  1. evidence: when the word as written shows the twin's letter in the weak letter's place (yaEniy has y: E-n-y;
     al-jiyfa has y: j-y-f; abaY with alif maqsura: '-b-y); a word that shows the root's own letter stays;
  2. headings, when the word shows neither (sara, na'il): when no Lane paragraph of the root is headed by the word
     itself and a paragraph of the twin is.
"Headed by the word": the paragraph's first heading word has the word's letters and agreeing vowels, as it stands
(no object pronoun taken off: Lane heads sarahu "inclined it" under S-w-r, sara "became" under S-y-r), and a verb's
paragraph has a form number, a noun's none.
The moved word is linked again under the twin with the pipeline's rules: 07 (Lane), 09 (Salmone), d05 (Lisan).
Measured on C's right words (fix 1's included). Counts on the console; the changes in OUTDIR.
Usage: r4fix2.py ROWS.jsonl FIX1ROWS.jsonl DICT.sqlite OUTDIR"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "code/pipeline")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import arabic  # noqa: E402
import r2rules as R2  # noqa: E402
import r3link as R3  # noqa: E402
import r4fix1 as F1  # noqa: E402
t07 = F1.t07
import word_forms as wf  # noqa: E402

SWAP = {"w": "y", "y": "w"}
ROMAN = {"2": "II", "3": "III", "4": "IV", "5": "V", "6": "VI", "7": "VII", "8": "VIII", "9": "IX", "10": "X"}
BW2AR = {"A": "\u0621", "b": "\u0628", "t": "\u062A", "v": "\u062B", "j": "\u062C", "H": "\u062D", "x": "\u062E",
         "d": "\u062F", "*": "\u0630", "r": "\u0631", "z": "\u0632", "s": "\u0633", "$": "\u0634", "S": "\u0635",
         "D": "\u0636", "T": "\u0637", "Z": "\u0638", "E": "\u0639", "g": "\u063A", "f": "\u0641", "q": "\u0642",
         "k": "\u0643", "l": "\u0644", "m": "\u0645", "n": "\u0646", "h": "\u0647", "w": "\u0648", "y": "\u064A"}
HAMZA_LETTERS = set("\u0621\u0623\u0625\u0624\u0626\u0622\u0627")
PREFIX = re.compile("^(?:[\u0648\u0641])?(?:[\u0628\u0644\u0643])?(?:\u0627\u0644)?")
SUFFIX = re.compile("(?:\u0648\u0627|\u0648\u0646|\u064A\u0646|\u0627\u0646|\u0627\u062A|\u0647\u0645\u0627|\u0647\u0645|"
                    "\u0647\u0627|\u0643\u0645|\u0646\u0627|\u0647|\u0643|\u0627)$")


def twins(root):
    out = []
    idx = [i for i, c in enumerate(root) if c in SWAP]
    for i in idx:
        out.append(root[:i] + SWAP[root[i]] + root[i + 1:])
    if len(idx) > 1:
        out.append("".join(SWAP.get(c, c) for c in root))
    return out


def evidence(token, root, verb=False, lemma=""):
    """{position: 'w' or 'y'} for the root's middle and last weak letters that the written word shows: the root's
    letters found in order in the word (clitics and endings off, a first imperfect prefix skipped), the weak letter's
    place read as waw (w), ya or alif maqsura (y); an alif, a hamza or nothing there shows nothing. A noun's last ya
    may be the pronoun "my" (abiy): not evidence. When the word shows nothing, the lemma as the analysis spells it."""
    out = _shown(token, root)
    b = wf.bare(token)
    if not verb and b.endswith("\u064A"):
        out = {k: v for k, v in out.items() if not _at_end(b, root, k)}
    if not out and lemma:
        out = _shown(lemma, root)
    return out


def _at_end(b, root, k):
    """The weak letter k was read from the word's last letter."""
    return k == len(root) - 1


def _shown(word, root):
    b = wf.bare(word).replace("\u0671", "\u0627")
    for stem in dict.fromkeys([b, PREFIX.sub("", b), SUFFIX.sub("", PREFIX.sub("", b))]):
        if len(stem) < 2:
            continue
        got = _align(stem, root)
        if got is not None:
            return {k: v for k, v in got.items() if k >= 1}
    return {}


def _align(stem, root):
    """Match the root's letters in order in the stem; None when the strong letters are not all found."""
    letters = [BW2AR.get(c, "") for c in root]
    i, ev = 0, {}
    for k, (c, a) in enumerate(zip(root, letters)):
        if c in SWAP:
            if i < len(stem) and stem[i] in ("\u0648", "\u064A", "\u0649"):
                # a waw or ya right where the weak letter stands: unless it is the next strong letter
                nxt = letters[k + 1] if k + 1 < len(letters) else None
                if stem[i] != nxt:
                    ev[k] = "w" if stem[i] == "\u0648" else "y"
                    i += 1
                    continue
            if i < len(stem) and stem[i] in HAMZA_LETTERS:
                i += 1
            continue
        j = stem.find(a, i) if c != "A" else next((m for m in range(i, len(stem)) if stem[m] in HAMZA_LETTERS), -1)
        if j < 0 or (k == 0 and j > 1):
            return None
        i = j + 1
    return ev


def is_verb_par(d, p):
    """A verb's paragraph: a form number, or the entry's unnumbered first paragraph when it is the bare verb (07)."""
    return d.lane_seg[p.id][3] != "" or F1.t07.first_verb_passage(p, d.passages[p.entry])


MARKS = "[\u064B-\u0652]*"
OBJECT = re.compile("(?:\u0647" + MARKS + "(?:\u0645" + MARKS + "(?:\u0627)?|\u0627|\u0646\u0651" + MARKS + ")?|\u0643"
                    + MARKS + "(?:\u0645" + MARKS + ")?|\u0646" + MARKS + "[\u064A\u0627\u0649])" + MARKS + "$")
FEM = re.compile("\u064E?\u062A\u0652?$")       # -at, -t: Lane heads a verb said of women so (Haadat)


def _same(a, lemma):
    """Same letters (madda alif inside a word as alif, a first hamzated or wasla alif as alif) and agreeing vowels."""
    def norm(x):
        x = x[:1] + x[1:].replace("\u0622", "\u0627")
        return re.sub("^[\u0623\u0625\u0671]", "\u0627", x)
    a, lemma = norm(a), norm(lemma)
    return bool(R3.nh(a) & R3.nh(lemma)) and R3.compatible(a, lemma)


def heads_word(hw, lemma):
    """The heading's first word is the word itself, as it stands."""
    first = (hw or "").split(" ")[0]
    return bool(first) and _same(first, lemma)


def heads_verb(hw, lemma):
    """A verb heading's first word is the verb, with an object pronoun (raabanii, Eanaahu) or the feminine ending
    (Haadat) taken off."""
    first = (hw or "").split(" ")[0]
    if not first:
        return False
    forms = {first, OBJECT.sub("", first), FEM.sub("", first), FEM.sub("", OBJECT.sub("", first))}
    return any(f and len(R3.wf.bare(f)) >= 2 and _same(f, lemma) for f in forms)


def _letter(ar, bw):
    """An Arabic letter is the root's (Buckwalter, hamza as A) letter."""
    return re.sub("['><&}|{]", "A", R2.bw(ar)) == bw


def final_letter(token, root, form="1"):
    """A Form I defective verb in the perfect, third person masculine singular (ramaa, daEaa): a final alif maqsura
    shows a y root, a final alif a w root. Only a word of three letters, a conjunction wa or fa taken off."""
    if root[-1] not in SWAP or len(root) != 3 or form != "1" or "\u0651" in token:
        return None
    b = re.sub("[\u064B-\u0652\u0670\u0640]", "", token)     # vowels only: wf.bare writes alif maqsura as ya
    if len(b) == 4 and b[0] in "\u0648\u0641":
        b = b[1:]
    if len(b) != 3 or not (_letter(b[0], root[0]) and _letter(b[1], root[1])):
        return None
    return {"\u0649": "y", "\u0627": "w"}.get(b[2])


class Decider:
    """Fix 2: which of a w/y root and its twin a word is linked under."""

    def __init__(self, d):
        self.d = d
        self.memo = {}

    def cand(self, root):
        d = self.d
        if root not in d.root_links:
            d.link_root(root, arabic.from_buckwalter(root.replace("A", "'"))[0])
        return [p for e, s in d.root_links.get(root, []) for p in d.passages.get(e, []) if s is None or p.id == s]

    def headed(self, root, lemma, verb):
        d = self.d
        return [p.id for p in sorted(self.cand(root), key=lambda p: (p.entry, p.seq))
                if is_verb_par(d, p) == verb and heads_word(d.lane_seg[p.id][1], lemma)]

    def headed_loose(self, root, lemma):
        """A verb paragraph headed by the verb with an object pronoun or the feminine ending."""
        return [p.id for p in self.cand(root) if is_verb_par(self.d, p) and heads_verb(self.d.lane_seg[p.id][1], lemma)]

    def has_form(self, root, form):
        """The root has a paragraph of this verb form (Lane writes a weak verb's forms in their root spelling:
        >aTowafa for >aTaAfa, >abawotu for >abaA)."""
        d = self.d
        return any(d.lane_seg[p.id][3] == form or (form == "1" and t07.first_verb_passage(p, d.passages[p.entry]))
                   for p in self.cand(root))

    def decide(self, lemma, root, verb, form, token):
        """(twin or None, why)."""
        if verb:
            ev = final_letter(token, root, form)
            if ev and ev != root[-1]:
                twin = root[:-1] + ev
                if any(is_verb_par(self.d, p) for p in self.cand(twin)):
                    return twin, "final letter"
            elif ev:
                return None, "kept: the final letter is the root's"
        k = (lemma, root, verb, form)
        if k not in self.memo:
            self.memo[k] = self._decide(lemma, root, verb, form)
        return self.memo[k]

    def _decide(self, lemma, root, verb, form):
        if verb and self.has_form(root, form):
            return None, "kept: the root has a paragraph of the verb's form"
        if self.headed(root, lemma, verb) or (verb and self.headed_loose(root, lemma)):
            return None, "kept: the root has a paragraph headed by the word"
        for t in twins(root):
            if self.headed(t, lemma, verb):
                return t, "headings"
        return None, "kept: no paragraph headed by the word in either root"


def feats_of(kind):
    """07's features from 09's word kind (V2: Form II verb; A4/P4: participles; N8: verbal noun; W: plain)."""
    k, form = kind[:1], kind[1:]
    out = ["STEM"] + ([f"({ROMAN[form]})"] if form in ROMAN else [])
    if k == "A":
        out += ["ACT", "PCPL"]
    elif k == "P":
        out += ["PASS", "PCPL"]
    elif k == "N":
        out += ["VN"]
    return out


def main():
    rows = [json.loads(x) for x in open(sys.argv[1], encoding="utf-8")]
    rows = [r for r in rows if r.get("who") == "C" and "none" not in r]
    fix1 = [json.loads(x) for x in open(sys.argv[2], encoding="utf-8")]
    d = F1.Dicts(sys.argv[3])
    out_dir = Path(sys.argv[4])

    dec = Decider(d)
    st, changes = Counter(), []
    for r in rows + fix1:
        root, lemma, verb, tok = r["root"], r["lemma"], r["pos"] == "V", r["tok"]
        if not any(c in SWAP for c in root):
            continue
        st["right words with w or y in the root"] += 1
        kind = r.get("kind", "W")
        feats = feats_of(kind)
        twin, why = dec.decide(lemma, root, verb, t07.verb_form(feats), tok)
        if not twin:
            st[why] += 1
            continue
        # link again under the twin, with the pipeline's rules
        lane = d.lane(f"{r['key'][0]}#{r['key'][1]}", lemma, twin, r["pos"], feats,
                      arabic.from_buckwalter(twin.replace("A", "'"))[0])
        sal, _ = d.salmone(lemma, twin, r["pos"], feats)
        lis = d.lisan(lemma, twin, r["pos"], arabic.from_buckwalter(twin.replace("A", "'"))[0])
        before = r["lane"].get("sid")
        moved = lane.get("sid") is not None and lane.get("sid") != before
        st["moved by " + why, "lane " + ("new place" if moved else "same or none")] += 1
        if "sid" in sal and sal["sid"] != r["sal"].get("sid"):
            st["moved by " + why, "salmone new place"] += 1
        if "place" in lis and (lis["place"], lis["occ"]) != (r["lis"].get("place"), r["lis"].get("occ")):
            st["moved by " + why, "lisan new place" + (" (had none)" if "none" in r["lis"] else "")] += 1
        changes.append({"key": r["key"], "group": r["group"], "tok": tok, "lemma": lemma, "root": root, "twin": twin,
                        "why": why, "pos": r["pos"], "kind": kind, "before": {k: r[k] for k in ("lane", "sal", "lis")},
                        "after": {"lane": lane, "sal": sal, "lis": lis}})
    (out_dir / "r4fix2_changes.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in changes), encoding="utf-8")
    with open(out_dir / "r4fix2_bw.txt", "w", encoding="ascii", errors="replace") as f:
        for x in changes:
            b, a = x["before"], x["after"]
            f.write(f"{x['key'][0]}.{x['key'][1]} {x['group']} {R2.bw(x['tok'])} | {R2.bw(x['lemma'])} [{x['root']} -> "
                    f"{x['twin']}] {x['pos']} {x['why']} | lane {R2.bw(b['lane'].get('hw', b['lane'].get('none', '')))}"
                    f" -> {R2.bw(a['lane'].get('hw', a['lane'].get('none', '')))} | sal "
                    f"{R2.bw(b['sal'].get('hw', b['sal'].get('none', '')))} -> "
                    f"{R2.bw(a['sal'].get('hw', a['sal'].get('none', '')))} | lis "
                    f"{R2.bw(b['lis'].get('word', b['lis'].get('none', '')))} -> "
                    f"{R2.bw(a['lis'].get('word', a['lis'].get('none', '')))}\n")
    for k in sorted(st, key=str):
        print(k, st[k])


if __name__ == "__main__":
    main()
