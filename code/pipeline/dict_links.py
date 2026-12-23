"""dict_links - shared by d12 (al-Mufradat) and d22 (al-Nihaya): the texts' roots linked to a
dictionary's entries, and the letters-only comparison form used to find a quotation in our texts.

Root keys are QAC's spelling (hamza A, alif maqsura y, letters only), as for Lisan (d03_lisan_roots,
whose entry_keys, weak_variant and reduplicated rules are used here unchanged). These two works are
in the order of the first letters, not Lisan's rhyme order, so a final bare alif is always read as a
weak letter (both keys, w and y), never as a hamza without its seat. One rule is added:
    doubled     a two-letter heading (rd) is the doubled root (rdd), as al-Raghib writes them, when no
                entry has the three letters themselves; the two letters stay a key of their own (a
                particle such as mn has no root)
    hollow      a three-letter heading with a bare alif in the middle (bAb, qAl) is a hollow root:
                the keys with w and with y there (bwb, byb), as al-Raghib writes some of them
    madda       a three-letter heading that starts with alif madda (|dm) is that root with a hamza
                first (Adm)
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from d03_lisan_roots import QAC_LETTERS, entry_keys, reduplicated, weak_variant  # noqa: E402

ENTRY_RULES = ["exact", "alif", "doubled", "hollow", "madda"]
FIELDS = ["root_bw", "rank", "place", "rule"]

MARKS = re.compile("[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
NOT_LETTER = re.compile("[^\u0621-\u063A\u0641-\u064A]+")
ALIFS = re.compile("[\u0622\u0623\u0625\u0671]")


def fold(s: str) -> str:
    """Letters only, for comparing a quotation with our text: no vowel marks or tatweel; alif with
    hamza or madda as bare alif; ta marbuta as ha; alif maqsura as ya."""
    s = ALIFS.sub("\u0627", MARKS.sub("", s))
    return s.replace("\u0629", "\u0647").replace("\u0649", "\u064A")


def words(s: str) -> list[str]:
    """The folded words of s (tags and anything not a letter separate words)."""
    return [w for w in NOT_LETTER.split(fold(re.sub(r"<[^>]*>", " ", s))) if w]


def keys(root: str) -> list[tuple[str, str]]:
    """(key, rule) of an entry's heading in Buckwalter (as printed): d03's rules, a final alif always
    weak; a two-letter heading also gives its doubled root (rule doubled); hollow and madda."""
    if len(root) == 3 and root[1] == "A" and root[0] not in "A|":
        return [(k, "hollow") for mid in "wy" for k, _ in entry_keys(root[0] + mid + root[2], False)]
    if len(root) == 3 and root[0] == "|" and "A" not in root[1:] and "|" not in root[1:]:
        return [("A" + k, "madda") for k, _ in entry_keys(root[1:], False)]
    out = entry_keys(root, False)
    if len(root) == 2 and out and out[0][1] == "exact":
        out.append((out[0][0] + out[0][0][-1], "doubled"))
    return out


def link(entries: list[tuple[str, str]], text_roots: set[str]) -> tuple[list[dict], dict]:
    """Rows of roots.csv for [entries] ((place, heading in Buckwalter), in the book's order) and the
    texts' roots; and {"no_key": [...], "unlinked": [...], "rule_of": {key: rule}}. For each key the
    first rule (exact, alif, doubled) that finds an entry links it; a text root no entry has is then
    linked by weak_variant or reduplicated, as for Lisan."""
    found: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    no_key = []
    for place, root in entries:
        ks = keys(root)
        if not ks:
            no_key.append(root)
        for key, rule in ks:
            if place not in found[key][rule]:
                found[key][rule].append(place)
    links: dict[str, tuple[str, list[str]]] = {}
    for key, by_rule in found.items():
        if set(key) - QAC_LETTERS:
            continue
        rule = next(r for r in ENTRY_RULES if r in by_rule)
        links[key] = (rule, by_rule[rule])
    unlinked = []
    for root in sorted(text_roots - links.keys()):
        for rule, other in (("weak_variant", weak_variant(root)), ("reduplicated", reduplicated(root))):
            if other in links and links[other][0] in ENTRY_RULES:
                links[root] = (rule, links[other][1])
                break
        else:
            unlinked.append(root)
    rows = [{"root_bw": key, "rank": n, "place": place, "rule": rule}
            for key, (rule, places) in sorted(links.items()) for n, place in enumerate(places, 1)]
    return rows, {"no_key": no_key, "unlinked": unlinked, "rule_of": {k: r for k, (r, _) in links.items()}}


def check(rows: list[dict], places: set[str]) -> list[str]:
    errors = []
    seen: dict[str, list[int]] = defaultdict(list)
    for r in rows:
        if not r["root_bw"] or set(r["root_bw"]) - QAC_LETTERS:
            errors.append(f"{r['root_bw']!r}: not a QAC root key")
        if r["place"] not in places:
            errors.append(f"{r['root_bw']} -> {r['place']}: not an entry")
        seen[r["root_bw"]].append(r["rank"])
    if len({(r["root_bw"], r["place"]) for r in rows}) != len(rows):
        errors.append("a key lists a place twice")
    errors += [f"{k}: ranks {v}" for k, v in seen.items() if v != list(range(1, len(v) + 1))]
    return errors


def places_of(rows: list[dict]) -> dict[str, set[str]]:
    """Root key -> the entries it links."""
    out: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        out[r["root_bw"]].add(r["place"])
    return out
