"""Shared, read-only loading for the Lane link review checks in this folder.

Builds the same inputs 07_lane_links.py builds (its Passage and Stem objects, through its own
functions), from a database opened read-only, plus the stored link tables. See
code/docs/lane-linking-review.md.

Output rules for every script here: ASCII only; Buckwalter (headword_bw, lemma_bw, root
keys), ids, counts, and English snippets of at most 40 ASCII characters. Arabic is never
printed (stdout escapes any non-ASCII character as a code point).
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINE))
import common  # noqa: E402

t07 = common.load_script("07_lane_links.py")

PLURAL = {"MP", "FP", "MD", "FD", "P"}
NOUN_HEAD = re.compile(r"[NKFu]~?$")


def ascii_console() -> None:
    sys.stdout.reconfigure(encoding="ascii", errors="backslashreplace")
    sys.stderr.reconfigure(encoding="ascii", errors="backslashreplace")


def db_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--db", type=Path, default=common.CONTENT_DB,
                        help="content.sqlite to read (opened read-only); default %(default)s")


KEY = "w.surah_no || ':' || w.ayah_no || ':' || w.word_position"   # a Quran word's key, s:a:w (morph and lane_word_link name the word by word_id)


def connect_ro(db: Path) -> sqlite3.Connection:
    if not db.exists():
        sys.exit(f"no database at {db}")
    return sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)


def snip(text: str, start: int, end: int, n: int = 40) -> str:
    """At most n (<= 40) ASCII characters of English; Arabic spans shown as #."""
    t = re.sub(r"@\d+@", "#", text[max(0, start):max(0, end)])
    t = re.sub(r"\s+", " ", "".join(c for c in t if c.isascii())).strip()
    return t[:min(n, 40)]


def noun_headed(bw: str) -> bool:
    """A passage headed by a noun: tanween or a diptote's -u on its first word, or the article."""
    w = bw.split(" ")[0]
    return bool(NOUN_HEAD.search(w) or w.startswith("Al"))


@dataclass
class Data:
    lane: dict = field(default_factory=lambda: defaultdict(set))       # lane_key -> entry ids
    passages: dict = field(default_factory=lambda: defaultdict(list))  # entry -> [t07.Passage]
    bodies: dict = field(default_factory=dict)                         # segment id -> body html
    seg: dict = field(default_factory=dict)          # segment id -> (entry, seq, itype, headword_bw)
    entry_key: dict = field(default_factory=dict)    # entry id -> root_key (Buckwalter)
    stems: list = field(default_factory=list)        # [t07.Stem], rooted STEM segments
    det: set = field(default_factory=set)            # word keys with the article prefix
    links: dict = field(default_factory=lambda: defaultdict(list))       # (key, seg_no) -> [(segment_id, rule)]
    root_links: dict = field(default_factory=lambda: defaultdict(list))  # root -> [(entry, segment_id, rule)]
    refs: list = field(default_factory=list)          # (segment_id, ref_segment_id, kind)

    def rule(self, st) -> str:
        """The rule that linked a stem; for stems without a row, why."""
        v = self.links.get((st.key, st.segment_no))
        if v:
            return v[0][1]
        return "whole entry" if st.root in self.root_links else "root not linked"


def load(db: Path) -> Data:
    d = Data()
    con = connect_ro(db)
    try:
        for e, bw, _ in con.execute("SELECT entry_id, root_bw, root_ar FROM dict_entry_root"):
            d.lane[t07.lane_key(bw)].add(e)
        for s, e, seq, itype, hw, har, body in con.execute(
                "SELECT id, entry_id, seq, itype, headword_bw, headword_ar, body_html FROM dict_segment"):
            d.passages[e].append(t07.Passage(s, e, seq, itype or "", t07.headwords(har),
                                             t07.headwords(har, True), hw or ""))
            d.bodies[s] = body or ""
            d.seg[s] = (e, seq, itype or "", hw or "")
        d.entry_key = dict(con.execute("SELECT id, root_key FROM dict_entry"))
        lemmas = dict(con.execute("SELECT lemma_bw, lemma_ar FROM lemma"))
        d.stems = [t07.Stem(k, n, pos or "", (f or "").split("|"), lb or "", lemmas.get(lb), r)
                   for k, n, pos, f, lb, r in con.execute(
                       f"SELECT {KEY}, m.segment_no, m.pos, m.features, m.lemma_bw, m.root_bw FROM morph m "
                       "JOIN word w ON w.word_id = m.word_id "
                       "WHERE m.segment_type = 'STEM' AND m.root_bw IS NOT NULL AND m.root_bw <> '' "
                       "ORDER BY m.word_id, m.segment_no")]
        d.det = {k for (k,) in con.execute(
            f"SELECT DISTINCT {KEY} FROM morph m JOIN word w ON w.word_id = m.word_id "
            "WHERE m.segment_type = 'PREFIX' AND m.pos = 'DET'")}
        for k, n, s, r in con.execute(f"SELECT {KEY}, l.segment_no, l.segment_id, l.rule FROM lane_word_link l "
                                      "JOIN word w ON w.word_id = l.word_id ORDER BY l.word_id, l.segment_no, l.rank"):
            d.links[(k, n)].append((s, r))
        for r, e, s, rule in con.execute("SELECT root_bw, entry_id, segment_id, rule FROM lane_root_link"):
            d.root_links[r].append((e, s, rule))
        d.refs = list(con.execute("SELECT segment_id, ref_segment_id, kind FROM lane_passage_ref"))
    finally:
        con.close()
    return d
