"""r2rules: round 2 of phase 1 (research only; nothing in the pipeline or the app changes).

General rules, the same for every text:
  - small words (particles, pronouns, demonstratives, prepositions with a pronoun, kinship nouns with a pronoun,
    isnad abbreviations) come from a fixed table, matched with the written hamza seat and the written vowels; where
    the letters allow two (an/anna/in/inna, min/man, ay/ayy, illa/ala, amma/imma, am/umm, ana), the next or
    previous word decides;
  - the word before a word says what it can be: after a preposition no verb; after qad, lam, lan, sawfa, kay or
    the particle an, a verb; after inna or anna (no pronoun), or a demonstrative, a noun;
  - a name is decided from the narrator tags of the hadith collections (how often the form is a narrator's name),
    the corpus (how often it stands where names stand), and the words around it: after ibn, abu, umm, bint, banu
    or before ibn (strong); after 'an, haddathana, qala, hadith, riwaya and the like, or in a list after a name
    (weaker, so the form must often be a name); with no cue at all only a form that is nearly always a name.
    A vowelled word whose vowels differ from every spelling of the name is not that name (unsun is not Anas).
The table is written in Buckwalter (ASCII); nothing here prints Arabic.
"""
import sys

sys.path.insert(0, "code/pipeline")
import word_forms as wf  # noqa: E402
import analyser_vote as av  # noqa: E402
from arabic import BUCKWALTER  # noqa: E402

AR = {k: chr(v) for k, v in BUCKWALTER.items()}
BW = {chr(v): k for k, v in BUCKWALTER.items()}
_ALIFS = dict.fromkeys(map(ord, "\u0622\u0623\u0625\u0671"), "\u0627")


def ar(s):
    return "".join(AR.get(c, c) for c in s)


def bw(s):
    return "".join(BW.get(c, c if c.isascii() else "?") for c in s or "")


def bare_h(w):
    """The letters alone, hamza seats and alif maqsura kept (wasla alif as alif)."""
    x = (w or "").replace("\u0640", "").replace("\u0671", "\u0627")
    for a, b in wf._COMPOSE:
        x = x.replace(a, b)
    return x.translate(wf._DROP)


def bare_y(w):
    """bare() with alif maqsura kept apart from ya: 'ala and 'Ali stay two words."""
    return bare_h(w).translate(_ALIFS)


HAMZA_SEATS = set(ar("><|"))
PLAIN_ALIF = ar("A")
SUFS = sorted([ar(s) for s in ("h", "hA", "hmA", "hm", "hn", "k", "kmA", "km", "kn", "y", "nA", "ny")],
              key=len, reverse=True)

# kind: prep / verbal (a verb follows) / nominal (a noun follows) / dem / pron / kin / abbr / other
# flags: s = takes a pronoun suffix; S = only with a suffix; h = the written hamza is required (the letters
# alone are a common other word: kana, lana, bana); c = a clitic preposition may come before it
T = [
    # an and its sisters
    ("an", ">n", ">ano", ">ano", "", "verbal", "c"),
    ("anna", ">n", ">an~a", ">an~a", "", "nominal", "sc"),
    ("in", "<n", "<ino", "<ino", "", "other", ""),
    ("inna", "<n", "<in~a", "<in~a", "", "nominal", "s"),
    ("kaanna", "k>n", "ka>an~a", "ka>an~a", "", "nominal", "sh"),
    ("lakinna", "lkn", "lakin~a", "lakin~a", "", "nominal", "s"),
    ("lakin", "lkn", "lakino", "lakino", "", "other", ""),
    ("laalla", "lEl", "laEal~a", "laEal~a", "", "nominal", "s"),
    ("layta", "lyt", "layota", "layota", "", "nominal", "s"),
    ("annama", ">nmA", ">an~amaA", ">an~amaA", "", "other", "c"),
    ("innama", "<nmA", "<in~amaA", "<in~amaA", "", "other", ""),
    ("kaannama", "k>nmA", "ka>an~amaA", "ka>an~amaA", "", "other", "h"),
    ("lakinnama", "lknmA", "lakin~amaA", "lakin~amaA", "", "other", ""),
    # min / man and other prepositions as words
    ("min", "mn", "mino", "mino", "", "prep", "s"),
    ("man", "mn", "mano", "mano", "", "other", ""),
    ("fi", "fy", "fiy", "fiy", "", "prep", "s"),
    ("an_prep", "En", "Eano", "Eano", "", "prep", "s"),
    ("ala", "ElY", "EalaY", "EalaY", "", "prep", ""),
    ("ala_s", "Ely", "Ealay", "EalaY", "", "prep", "S"),
    ("ila", "<lY", "<ilaY", "<ilaY", "", "prep", ""),
    ("ila_s", "<ly", "<ilay", "<ilaY", "", "prep", "S"),
    ("lada", "ldY", "ladaY", "ladaY", "", "prep", ""),
    ("lada_s", "ldy", "laday", "ladaY", "", "prep", "S"),
    ("hatta", "HtY", "Hat~aY", "Hat~aY", "", "other", ""),
    ("mudh", "m*", "mu*o", "mu*o", "", "other", ""),
    ("mundhu", "mn*", "mun*u", "mun*u", "", "other", ""),
    ("li_s", "l", "li", "li", "", "prep", "S"),
    ("bi_s", "b", "bi", "bi", "", "prep", "S"),
    # ay / ayy, illa / ala / alla, amma / imma / ama, am
    ("ay", ">y", ">ayo", ">ayo", "", "other", ""),
    ("ayy", ">y", ">ay~", ">ay~", "", "other", "sc"),
    ("illa", "<lA", "<il~aA", "<il~aA", "", "other", ""),
    ("ala_q", ">lA", ">alaA", ">alaA", "", "other", ""),
    ("alla", ">lA", ">al~aA", ">al~aA", "", "verbal", "c"),
    ("lialla", "l}lA", "li}al~aA", "li}al~aA", "", "verbal", ""),
    ("kayla", "kylA", "kayolaA", "kayolaA", "", "verbal", ""),
    ("amma", ">mA", ">am~aA", ">am~aA", "", "other", ""),
    ("ama", ">mA", ">amaA", ">amaA", "", "other", ""),
    ("imma", "<mA", "<im~aA", "<im~aA", "", "other", ""),
    ("am", ">m", ">amo", ">amo", "", "other", ""),
    # demonstratives and relatives
    ("hadha", "h*A", "ha*aA", "ha*aA", "", "dem", "c"),
    ("hadhihi", "h*h", "ha*ihi", "ha*ihi", "", "dem", "c"),
    ("hadhani", "h*An", "ha*aAni", "ha*aAni", "", "dem", "c"),
    ("hadhayni", "h*yn", "ha*ayoni", "ha*aAni", "", "dem", "c"),
    ("hatani", "hAtAn", "haAtaAni", "haAtaAni", "", "dem", "c"),
    ("hatayni", "hAtyn", "haAtayoni", "haAtaAni", "", "dem", "c"),
    ("haulai", "h&lA'", "ha&ulaA'i", "ha&ulaA'i", "", "dem", "c"),
    ("dhalika", "*lk", "*alika", "*alika", "", "dem", "c"),
    ("dhaka", "*Ak", "*aAka", "*aAka", "", "dem", "c"),
    ("dhalikum", "*lkm", "*alikumo", "*alika", "", "dem", "c"),
    ("tilka", "tlk", "tiloka", "tiloka", "", "dem", "c"),
    ("ulaika", ">wl}k", ">uwla}ika", ">uwla}ika", "", "dem", "c"),
    ("ulaaika", ">wlA}k", ">uwlaA}ika", ">uwla}ika", "", "dem", "c"),
    ("huna", "hnA", "hunaA", "hunaA", "", "other", "c"),
    ("hunaka", "hnAk", "hunaAka", "hunaAka", "", "other", "c"),
    ("hunalika", "hnAlk", "hunaAlika", "hunaAlika", "", "other", "c"),
    ("hakadha", "hk*A", "hka*aA", "ha`ka*aA", "", "other", ""),
    ("kadha", "k*A", "ka*aA", "ka*aA", "", "other", ""),
    ("kadhalika", "k*lk", "ka*alika", "ka*alika", "", "other", ""),
    ("alladhi", "Al*y", "Al~a*iy", "Al~a*iy", "", "other", "c"),
    ("allati", "Alty", "Al~atiy", "Al~atiy", "", "other", "c"),
    ("alladhina", "Al*yn", "Al~a*iyna", "Al~a*iyna", "", "other", "c"),
    ("allai", "AllA}y", "Al~aA}iy", "Al~aA}iy", "", "other", "c"),
    ("allati_pl", "AllAty", "Al~aAtiy", "Al~aAtiy", "", "other", "c"),
    ("alladhani", "Al*An", "Al~a*aAni", "Al~a*aAni", "", "other", "c"),
    ("lilladhi", "ll*y", "lil~a*iy", "Al~a*iy", "", "other", ""),
    ("lillati", "llty", "lil~atiy", "Al~atiy", "", "other", ""),
    ("lilladhina", "ll*yn", "lil~a*iyna", "Al~a*iyna", "", "other", ""),
    # pronouns
    ("huwa", "hw", "huwa", "huwa", "", "pron", ""),
    ("hiya", "hy", "hiya", "hiya", "", "pron", ""),
    ("hum", "hm", "humo", "humo", "", "pron", ""),
    ("huma", "hmA", "humaA", "humaA", "", "pron", ""),
    ("hunna", "hn", "hun~a", "hun~a", "", "pron", ""),
    ("anta", ">nt", ">anota", ">anota", "", "pron", ""),
    ("antum", ">ntm", ">anotumo", ">anotumo", "", "pron", ""),
    ("antuma", ">ntmA", ">anotumaA", ">anotumaA", "", "pron", ""),
    ("nahnu", "nHn", "naHonu", "naHonu", "", "pron", ""),
    ("ana", ">nA", ">anaA", ">anaA", "", "pron", ""),
    ("iyya", "<yA", "<iy~aA", "<iy~aA", "", "pron", "S"),
    # particles
    ("qad", "qd", "qado", "qado", "", "verbal", ""),
    ("lam", "lm", "lamo", "lamo", "", "verbal", ""),
    ("lan", "ln", "lano", "lano", "", "verbal", ""),
    ("sawfa", "swf", "sawofa", "sawofa", "", "verbal", ""),
    ("kay", "ky", "kayo", "kayo", "", "verbal", ""),
    ("bal", "bl", "balo", "balo", "", "other", ""),
    ("thumma", "vm", "vum~a", "vum~a", "", "other", ""),
    ("aw", ">w", ">awo", ">awo", "", "other", ""),
    ("la", "lA", "laA", "laA", "", "other", ""),
    ("ma", "mA", "maA", "maA", "", "other", ""),
    ("idha", "<*A", "<i*aA", "<i*aA", "", "other", ""),
    ("idh", "<*", "<i*o", "<i*o", "", "other", ""),
    ("idhan", "<*n", "<i*ano", "<i*ano", "", "other", ""),
    ("hal", "hl", "halo", "halo", "", "other", ""),
    ("mata", "mtY", "mataY", "mataY", "", "other", ""),
    ("ayna", ">yn", ">ayona", ">ayona", "", "other", ""),
    ("kayfa", "kyf", "kayofa", "kayofa", "", "other", ""),
    ("kam", "km", "kamo", "kamo", "", "other", ""),
    ("anna_q", ">nY", ">an~aY", ">an~aY", "", "other", ""),
    ("limadha", "lmA*A", "limaA*aA", "limaA*aA", "", "other", ""),
    ("madha", "mA*A", "maA*aA", "maA*aA", "", "other", ""),
    ("lamma", "lmA", "lam~aA", "lam~aA", "", "other", ""),
    ("kama", "kmA", "kamaA", "kamaA", "", "other", ""),
    ("bima", "bmA", "bimaA", "maA", "", "other", ""),
    ("fima", "fymA", "fiymaA", "maA", "", "other", ""),
    ("mimma", "mmA", "mim~aA", "mino", "", "other", ""),
    ("amma_an", "EmA", "Eam~aA", "Eano", "", "other", ""),
    ("mimman", "mmn", "mim~ano", "mino", "", "other", ""),
    ("amman", "Emn", "Eam~ano", "Eano", "", "other", ""),
    ("kullama", "klmA", "kul~amaA", "kul~amaA", "", "other", ""),
    ("rubbama", "rbmA", "rub~amaA", "rub~amaA", "", "other", ""),
    ("haythu", "Hyv", "Hayovu", "Hayovu", "", "other", "c"),
    ("haythuma", "HyvmA", "HayovumaA", "Hayovu", "", "other", ""),
    ("baynama", "bynmA", "bayonamaA", "bayonamaA", "", "other", ""),
    ("mahma", "mhmA", "mahomaA", "mahomaA", "", "other", ""),
    ("law", "lw", "lawo", "lawo", "", "other", ""),
    ("lawla", "lwlA", "lawolaA", "lawolaA", "", "other", ""),
    ("bala", "blY", "balaY", "balaY", "", "other", ""),
    ("ya", "yA", "yaA", "yaA", "", "other", ""),
    # laysa with a subject ending (li + sitt 'for six' is the rarer reading of the letters)
    ("lastu", "lst", "lasotu", "layosa", "lys", "other", "V"),
    ("lasna", "lsnA", "lasonaA", "layosa", "lys", "other", "V"),
    ("lastum", "lstm", "lasotumo", "layosa", "lys", "other", "V"),
    # 'alayya, ilayya, ladayya: only when the shadda and vowels are written (unvowelled 'Ely is often 'Ali)
    ("ala_y", "Ely", "Ealay~a", "EalaY", "", "prep", "w"),
    ("ila_y", "<ly", "<ilay~a", "<ilaY", "", "prep", "w"),
    ("lada_y", "ldy", "laday~a", "ladaY", "", "prep", "w"),
    # kinship nouns with a pronoun: the noun, never a name
    ("abu", ">bw", ">abuw", ">ab", "'bw", "kin", ""),
    ("aba", ">bA", ">abaA", ">ab", "'bw", "kin", ""),
    ("abi", ">by", ">abiy", ">ab", "'bw", "kin", ""),
    ("akhu", ">xw", ">axuw", ">ax", "'xw", "kin", ""),
    ("abu_s", ">bw", ">abuw", ">ab", "'bw", "kin", "S"),
    ("abi_s", ">by", ">abiy", ">ab", "'bw", "kin", "S"),
    ("aba_s", ">bA", ">abaA", ">ab", "'bw", "kin", "S"),
    ("akhu_s", ">xw", ">axuw", ">ax", "'xw", "kin", "S"),
    ("akhi_s", ">xy", ">axiy", ">ax", "'xw", "kin", "S"),
    ("akha_s", ">xA", ">axaA", ">ax", "'xw", "kin", "S"),
    ("umm_s", ">m", ">um~", ">um~", "'mm", "kin", "S"),
    ("ibn_s", "Abn", "Abon", "Abon", "bny", "kin", "S"),
    # banu / bani before a name (bani Hashim); unvowelled bny is also buniya (was built) and bunayya (my son)
    ("banu", "bnw", "banuw", "Abon", "bny", "kin", "n"),
    ("bani", "bny", "baniy", "Abon", "bny", "kin", "n"),
    ("ibna_s", "Abnt", "Abonat", "Abonap", "bny", "kin", "S"),
    ("bint_s", "bnt", "binot", "binot", "bny", "kin", "S"),
    ("jadd_s", "jd", "jad~", "jad~", "jdd", "kin", "S"),
    ("jadda_s", "jdt", "jad~at", "jad~ap", "jdd", "kin", "S"),
    ("amm_s", "Em", "Eam~", "Eam~", "Emm", "kin", "S"),
    ("amma_s", "Emt", "Eam~at", "Eam~ap", "Emm", "kin", "S"),
    ("khal_s", "xAl", "xaAl", "xaAl", "xwl", "kin", "S"),
    ("khala_s", "xAlt", "xaAlat", "xaAlap", "xwl", "kin", "S"),
    ("ukht_s", ">xt", ">uxot", ">uxot", "'xw", "kin", "S"),
    ("zawj_s", "zwj", "zawoj", "zawoj", "zwj", "kin", "S"),
    ("zawja_s", "zwjt", "zawojat", "zawojap", "zwj", "kin", "S"),
    # isnad abbreviations
    ("thana", "vnA", "vnA", "Had~ava", "Hdv", "abbr", ""),
    ("na", "nA", "nA", "Had~ava", "Hdv", "abbr", ""),
    ("thani", "vny", "vny", "Had~ava", "Hdv", "abbr", ""),
]
# the suffix -ni (nun of protection + me) goes on verbs and on these small words only (bani is not bi + ni)
NY_OK = {"min", "an_prep", "inna", "anna", "lakinna", "kaanna", "layta", "laalla", "lada_s"}

ENTRIES = []
BY_KEY = {}
for name, letters_bw, vow, lemma, root, kind, flags in T:
    e = {"name": name, "letters": ar(letters_bw), "cells": av.cells(ar(vow)), "lemma": ar(lemma),
         "root": ar(root), "pc": "N" if kind == "kin" else "V" if kind == "abbr" or "V" in flags else "P",
         "kind": kind, "suf": "s" in flags or "S" in flags, "suf_only": "S" in flags, "need_seat": "h" in flags,
         "clitic": "c" in flags, "written": "w" in flags, "need_name": "n" in flags}
    ENTRIES.append(e)
    BY_KEY.setdefault(bare_y(e["letters"]), []).append(e)

QALA = {bare_y(ar(x)) for x in ["qAl", "wqAl", "fqAl", "qAlt", "wqAlt", "yqwl", "wyqwl", "qAlwA", "qlt", "wqlt",
                                "yqAl", "wyqAl", "tqwl"]}
PREP_CLITIC_OK = {"hadha", "hadhihi", "dhalika", "tilka", "alladhi", "allati", "alladhina", "haythu", "ayy",
                  "annama", "anna", "alla", "huna", "hunaka", "hunalika", "haulai", "ulaika", "ulaaika", "dhaka",
                  "dhalikum", "hadhani", "hadhayni", "hatani", "hatayni", "allai", "allati_pl", "alladhani"}


def letters_match(t, e, need_seat):
    """Token letters t against entry letters e: a missing hamza seat is let pass unless need_seat; a final ya
    may stand for alif maqsura."""
    if len(t) != len(e):
        return False
    for i, (a, b) in enumerate(zip(t, e)):
        if a == b:
            continue
        if a == PLAIN_ALIF and b in HAMZA_SEATS and not need_seat:
            continue
        if i == len(t) - 1 and {a, b} == {"\u064A", "\u0649"}:
            continue      # final ya and alif maqsura: many prints write fi and alladhi with alif maqsura
        return False
    return True


def written_ok(tc, ec):
    """For entries marked w: every shadda and every vowel before the last letter is written in the token."""
    for i, ((_, v1, s1), (_, v2, s2)) in enumerate(zip(tc, ec)):
        if s2 and not s1:
            return False
        if i < len(ec) - 1 and v2 and v2 != "o" and v1 != v2:
            return False
    return True


def core_compat(tc, ec):
    """Written vowels of the token's core against the entry: a vowel may differ only on the last letter
    (case ending or a joining vowel); a shadda must agree everywhere; a sukun is no shadda."""
    if len(tc) != len(ec):
        return False
    n = len(tc)
    for i, ((_, v1, s1), (_, v2, s2)) in enumerate(zip(tc, ec)):
        if s1 and not s2:
            return False
        if s2 and not s1 and v1:
            return False
        if i < n - 1 and v1 and v2 and v1 != v2:
            return False
    return True


def splits(h):
    """(proclitic wa/fa, clitic preposition, core, pronoun suffix) of a token's letters."""
    out = []
    p1s = [""] + ([h[0]] if len(h) > 2 and h[0] in "\u0648\u0641" else [])
    for p1 in p1s:
        r1 = h[len(p1):]
        p2s = [""] + ([r1[0]] if len(r1) > 1 and r1[0] in "\u0628\u0644\u0643" else [])
        for p2 in p2s:
            r2 = r1[len(p2):]
            for suf in [""] + SUFS:
                if suf and (not r2.endswith(suf) or len(r2) == len(suf)):
                    continue
                core = r2[:len(r2) - len(suf)] if suf else r2
                out.append((p1, p2, core, suf))
    return out


def table_matches(token):
    """[(entry, p1, p2, suf)] that the token's letters and written vowels allow."""
    h = bare_h(token)
    cells = av.cells(token)
    if len(cells) != len(h):
        return []
    out = []
    ny = ar("ny")
    for p1, p2, core, suf in splits(h):
        kc = bare_y(core)
        cands = list(BY_KEY.get(kc, []))
        if kc.endswith("\u0649"):
            cands += BY_KEY.get(kc[:-1] + "\u064A", [])
        for e in cands:
            if suf and not e["suf"] or e["suf_only"] and not suf:
                continue
            if suf == ny and e["name"] not in NY_OK:
                continue
            if p2:
                if e["kind"] in ("prep", "pron", "kin", "abbr"):
                    continue
                if e["kind"] in ("nominal", "verbal", "other") and e["name"] not in PREP_CLITIC_OK \
                        and not e["clitic"]:
                    continue
            need = e["need_seat"] or (bool(p2) and e["name"] in ("an", "anna", "annama", "alla"))
            if not letters_match(core, e["letters"], need):
                continue
            k = len(p1) + len(p2)
            if not core_compat(cells[k:k + len(core)], e["cells"]):
                continue
            if e["written"] and not written_ok(cells[k:k + len(core)], e["cells"]):
                continue
            out.append((e, p1, p2, suf))
    if not out:
        return out
    best = min(len(p1) + len(p2) + len(suf) for _, p1, p2, suf in out)   # the longest core wins
    return [x for x in out if len(x[1]) + len(x[2]) + len(x[3]) == best]


# ---------------------------------------------------------------- letter names in spelling notes

_LETTERS = [("Alf", ">alif"), ("bA'", "baA'"), ("tA'", "taA'"), ("vA'", "vaA'"), ("jym", "jiym"), ("HA'", "HaA'"),
            ("xA'", "xaA'"), ("dAl", "daAl"), ("*Al", "*aAl"), ("rA'", "raA'"), ("zAy", "zaAy"), ("syn", "siyn"),
            ("$yn", "$iyn"), ("SAd", "SaAd"), ("DAd", "DaAd"), ("TA'", "TaA'"), ("ZA'", "ZaA'"), ("Eyn", "Eayn"),
            ("gyn", "gayn"), ("fA'", "faA'"), ("qAf", "qaAf"), ("kAf", "kaAf"), ("lAm", "laAm"), ("mym", "miym"),
            ("nwn", "nuwn"), ("hA'", "haA'"), ("wAw", "waAw"), ("yA'", "yaA'"), ("hmzp", "hamozap")]
LETTERS = {bare_y(ar(b)): ar(v) for b, v in _LETTERS}
# with the article these are letters wherever they stand (al-alif 'the thousand', al-'ayn 'the eye', al-dal 'the
# one pointing', ... need a spelling word next to them)
LETTERS_ALWAYS = {bare_y(ar(b)) for b in ["bA'", "tA'", "vA'", "jym", "HA'", "xA'", "*Al", "rA'", "zAy", "syn",
                                          "SAd", "DAd", "TA'", "ZA'", "fA'", "mym", "hA'", "wAw", "yA'"]}
_SPELL = ["ftH", "ksr", "Dm", "skwn", "<skAn", "tskyn", "t$dyd", "txfyf", "nSb", "rfE", "jr", "xfD", "hmz",
          "<mAlp", "tHryk", "ftHp", "ksrp", "Dmp", "qlb", "<bdAl", "mdd"]
SPELL_PREV = {bare_y(ar(p + x)) for x in _SPELL for p in ("", "b", "w", "wb", "f", "fb")}
SPELL_NEXT = {bare_y(ar(p + x)) for x in ["mhmlp", "mEjmp", "mvnAp", "mvlvp", "mwHdp", "tHtAnyp", "fwqAnyp",
                                         "m$ddp", "mxffp", "sAknp", "mftwHp", "mkswrp", "mDmwmp"]
              for p in ("", "Al")}
LAW = {bare_y(ar(x)) for x in ("lw", "wlw", "flw")}


def letter_reading(tokens, i):
    """A letter's name (al-ra', ya'an) in a spelling note, or None."""
    w = tokens[i]
    b = bare_y(w)
    if b.endswith("\u0627") and "\u064B" in w[-3:]:
        b = b[:-1]                           # waw-an: the alif of tanween
    forms = [(b, False)]
    for p in ("\u0648\u0628", "\u0641\u0628", "\u0648", "\u0641", "\u0628", "\u0644", "\u0643"):
        if b.startswith(p) and len(b) > len(p) + 2:
            forms.append((b[len(p):], False))
    for x, _ in list(forms):
        if x.startswith("\u0627\u0644") and len(x) > 4:
            forms.append((x[2:], True))
        elif x.startswith("\u0644") and len(x) > 3:      # li-l-X written lam lam
            forms.append((x[1:], True))
    prev = bare_y(tokens[i - 1]) if i else ""
    nxt = bare_y(tokens[i + 1]) if i + 1 < len(tokens) else ""
    spelling = prev in SPELL_PREV or nxt in SPELL_NEXT
    for x, art in forms:
        if x in LETTERS and (spelling or (art and x in LETTERS_ALWAYS)):
            return {"lemma": LETTERS[x], "root": "", "pc": "L", "kind": "letter", "name": "letter", "suf": ""}
    return None


def decide_function(tokens, i, next_class, next_bare, name_p_next, prev_name):
    """The small word at i, or None. next_class: the next word's likely class ('V', 'N', 'P' or '')."""
    lt = letter_reading(tokens, i)
    if lt is not None:
        return lt
    m = table_matches(tokens[i])
    if any(e["need_name"] for e, *_ in m):
        named = name_p_next >= 0.3 or "\u0628\u064E\u0646" in tokens[i]
        m = [x for x in m if named or not x[0]["need_name"]]
    if not m:
        return None
    names = {e["name"] for e, *_ in m}
    pick = None
    prev = bare_y(tokens[i - 1]) if i else ""
    after_qala = prev in QALA
    if "lamma" in names and not any(s for _, _, s in av.cells(tokens[i])):
        if any(bare_y(t) in LAW for t in tokens[max(0, i - 8):i]):
            return {"lemma": ar("maA"), "root": "", "pc": "P", "kind": "other", "name": "la_ma", "suf": ""}
    if names & {"an", "anna", "in", "inna"}:
        has_suf = any(s for *_, s in m)
        cand = [x for x in m if x[0]["name"] in ("an", "anna", "in", "inna")]
        kinds = {x[0]["name"] for x in cand}
        after_fa = any(x[1] == "\u0641" for x in cand)
        if has_suf:
            want = ["inna", "anna"] if after_qala or after_fa else ["anna", "inna"]
        elif next_class == "V" or next_bare in (ar("lA"), ar("lm"), ar("kAn"), ar("ykn")):
            want = ["in", "an"] if after_qala or after_fa else ["an", "in"]
        else:
            want = ["inna", "anna"] if after_qala or after_fa else ["anna", "inna"]
        for w in want:
            if w in kinds:
                pick = next(x for x in cand if x[0]["name"] == w)
                break
    elif names & {"min", "man"} and len(names & {"min", "man"}) == 2:
        verbish = next_class == "V" or next_bare in (ar("lm"), ar("lA"), ar("ln"), ar("qd"), ar("kAn"))
        pick = next(x for x in m if x[0]["name"] == ("man" if verbish else "min"))
    elif names >= {"ay", "ayy"}:
        h = bare_h(tokens[i])
        prepish = prev in {bare_y(ar(x)) for x in ("fy", "mn", "En", "ElY", "<lY", "HtY")} or len(h) > 2
        pick = next(x for x in m if x[0]["name"] == ("ayy" if prepish else "ay"))
    elif names & {"illa", "ala_q", "alla"}:
        order = ["illa", "alla" if next_class == "V" else "ala_q", "ala_q", "alla"]
        pick = next(x for w in order for x in m if x[0]["name"] == w)
    elif names & {"amma", "ama", "imma"}:
        order = ("amma", "imma", "ama")
        later = [bare_h(t) for t in tokens[i + 1:i + 30]]
        if any(x in (ar("w<mA"), ar("<mA")) for x in later):
            order = ("imma", "amma", "ama")
        pick = next(x for w in order for x in m if x[0]["name"] == w)
    elif "am" in names:
        if next_bare.startswith(ar("Al")) or name_p_next >= 0.3:
            return {"lemma": ar(">um~"), "root": ar("'mm"), "pc": "N", "kind": "kin", "name": "umm"}
        pick = m[0]
    elif "ana" in names and prev_name:
        return {"lemma": ar(">axobara"), "root": ar("xbr"), "pc": "V", "kind": "abbr", "name": "akhbarana"}
    if pick is None:
        pick = m[0]
    e = pick[0]
    return {"lemma": e["lemma"], "root": e["root"], "pc": e["pc"], "kind": e["kind"], "name": e["name"],
            "suf": pick[3]}


# ---------------------------------------------------------------- names

def _ar_set(xs):
    return {bare_y(ar(x)) for x in xs}


INTRO = _ar_set(["Abn", "bn", "bnt", "Abnp", ">bw", ">by", ">bA", ">m", "bnw", "bny"])
BEN = _ar_set(["Abn", "bn", "bnt"])
BEN_SHORT = _ar_set(["bn", "bnt"])       # ibn between two names drops its alif; ABN usually starts a sentence
ALLAH = _ar_set(["Allh", "llh", "Allhm", "bAllh", "tAllh", "wAllh", "AlrHmn", "wAlrHmn", "lrHmn"])
STRONG_PREV = _ar_set(["En", "wEn", "HdvnA", "wHdvnA", ">xbrnA", "w>xbrnA", "vnA", "nA", "Hdvny", ">xbrny",
                       ">nb>nA", "smEt", "wsmEt"])
SOFT_PREV = STRONG_PREV | QALA | _ar_set([
    ">n$d", "w>n$d", "rwAh", "wrwAh", "rwY", "wrwY", "rwAyp", "wrwAyp", "brwAyp", "lrwAyp", "Hdyv", "wHdyv",
    "lHdyv", "bHdyv", "Tryq", "wTryq", "qwl", "wqwl", "lqwl", "bqwl", "End", "wEnd", "*kr", "w*kr", "HkY", "wHkY",
    "zEm", "wzEm", ">xrjh", "w>xrjh", "rwAyAt", "mrsl", "qwlh", "w>jAz", ">jAz", "Hkm", "SHHh", "DEfh", "wvqh"])
NEXT_CUE = _ar_set(["rDy", "rHmh"])
EXCLUDE_AFTER_INTRO = _ar_set(["Em", "xAl", ">x", ">xt", "Alsbyl", "lbwn", "Allbwn", "mxAD", "AlmxAD", "xAlp",
                               "Emp", "Emh", "Alnby", "rswl", "Alrjl"])
WA = "\u0648\u0641"


def is_nisba(b):
    return len(b) >= 5 and b.startswith("\u0627\u0644") and b.endswith("\u064A")


def tanween(w):
    """The tanween written at the end of a word ('' if none)."""
    for c in reversed((w or "").rstrip("\u0627\u0649")):
        if c in "\u064B\u064C\u064D":
            return c
        if not ("\u064B" <= c <= "\u0652"):
            return ""
    return ""


class Names:
    def __init__(self, narr, st):
        self.name, self.iso, self.matn = narr["name"], narr["isnad_other"], narr["matn"]
        self.spell = narr["spell"]
        self.first = narr.get("first", {})
        self.total, self.ctx, self.cue = st["total"], st["namectx"], st.get("aftercue", {})

    def variants(self, b, token=""):
        out = [b]
        if len(b) >= 4 and b[0] in WA:
            out.append(b[1:])
        for x in list(out):
            if len(x) >= 5 and x.startswith("\u0644\u0644"):
                out.append("\u0627" + x[1:])          # li-l-X -> al-X
            elif len(x) >= 4 and x[0] in "\u0628\u0644\u0643":
                out.append(x[1:])
        if token and "\u064B" in token[-3:]:
            out += [x[:-1] for x in out if x.endswith("\u0627")]     # Husaynan: the alif of tanween
        return [x for x in out if len(x) >= 3]

    def mass(self, e):
        return e["nn"] + self.ctx.get(e["v"], 0) + self.cue.get(e["v"], 0)

    def evidence(self, v):
        nn = self.name.get(v, 0)
        tot_h = nn + self.iso.get(v, 0) + self.matn.get(v, 0)
        nr = nn / tot_h if tot_h and nn >= 3 else 0.0
        t = self.total.get(v, 0)
        cr = self.ctx.get(v, 0) / t if t >= 3 else 0.0
        qr = self.cue.get(v, 0) / t if t >= 3 else 0.0
        cq = min(1.0, (self.ctx.get(v, 0) + self.cue.get(v, 0)) / t) if t >= 3 else None
        fs = self.first.get(v, 0)
        fn = fs / nn if nn else 0.0
        return {"v": v, "nn": nn, "tot_h": tot_h, "nr": nr, "cr": cr, "qr": qr, "t": t, "cq": cq, "fs": fs, "fn": fn,
                "p": max(nr, cr), "unknown": tot_h == 0 and t < 3,
                # a narrator form that also starts names, not only one found inside them (Hajjaj ibn al-Sha'ir)
                "starts": nn < 3 or (fs >= 3 and fn >= 0.1),
                "starts2": nn < 3 or (fs >= 5 and fn >= 0.15)}

    def best(self, b, token=""):
        ev = [self.evidence(v) for v in self.variants(b, token)]
        if not ev:
            return None
        full = ev[0]
        top = max(ev, key=self.mass)           # the first of equals: the full form
        # the full form when it is a name itself (Wahb, Fadala), unless the form without wa or bi is far more
        # often one (wa-Qatada: 15 tagged with the wa, thousands without)
        if (full["nn"] >= 3 or full["cr"] >= 0.3) and not (self.mass(top) >= 5 * self.mass(full)
                                                           and self.mass(top) >= 20):
            return full
        return top

    def p(self, b):
        e = self.best(b)
        return e["p"] if e else 0.0

    def vowels_fit(self, token, v):
        sp = self.spell.get(v)
        if not sp or not any(x for _, x, _ in av.cells(token)):
            return True
        tc_all = av.cells(token)
        for s in sp:
            sc = av.cells(s)
            if len(sc) > len(tc_all):
                continue
            tc = tc_all[len(tc_all) - len(sc):]
            ok = True
            for i, ((_, v1, s1), (_, v2, s2)) in enumerate(zip(tc, sc)):
                if i == len(tc) - 1:
                    break
                if v1 and v2 and v1 != v2 and not {v1, v2} <= {"o", ""}:
                    ok = False
                    break
                if s1 != s2 and (v1 and v2):
                    ok = False
                    break
            if ok:
                return True
        return False

    def decide(self, tokens, i, func, prev_func, prev_name, prev_bare, has_pn, analysable, top_class="",
               plain=True, pn_close=True, top_root=True):
        """(is name, cue) for the word at i. has_pn: some reading is a proper noun; pn_close: one not far behind the
        best reading; plain: the best reading has no suffix (yaminihi, akharun are not names); top_root: the best
        reading has a root (Dawud, Ibrahim have none: they cannot be a common word)."""
        w = tokens[i]
        b = bare_y(w)
        if func is not None or len(b) < 3:
            return False, ""
        if b in ALLAH or b in INTRO or b in SOFT_PREV:
            return False, ""
        e = self.best(b, w)
        if e is None:
            return False, ""
        v = e["v"]
        if v in ALLAH or v in INTRO:
            return False, ""
        pb = bare_y(tokens[i - 1]) if i else ""
        pb2 = pb[1:] if len(pb) >= 3 and pb[0] in WA else pb
        nb = bare_y(tokens[i + 1]) if i + 1 < len(tokens) else ""
        chain = prev_name and (len(b) > 3 and b[0] == "\u0648")
        intro_ok = prev_func is None or prev_func.get("kind") == "kin"
        verbish = top_class == "V" and e["nn"] < 3
        after_intro = (pb in INTRO or pb2 in INTRO) and intro_ok
        before_ibn = not verbish and ((nb in BEN_SHORT and (e["p"] >= 0.02 or e["unknown"] or not analysable))
                                      or (nb in BEN and e["p"] >= 0.3))
        between = pb in STRONG_PREV and nb in STRONG_PREV and not verbish
        if (after_intro or before_ibn or between) and v not in EXCLUDE_AFTER_INTRO:
            if e["p"] > 0.01 or e["unknown"] or e["nn"] >= 3 or is_nisba(v) or not analysable:
                return True, "hard"
        if prev_name and is_nisba(v):
            return True, "nisba"
        if is_nisba(v) and not analysable:
            return True, "nisba-unread"
        if prev_name and prev_bare == bare_y(ar("Ebd")):
            return True, "compound"
        if prev_name and v == b and e["nr"] >= 0.5 and e["nn"] >= 20 and self.vowels_fit(w, v) \
                and (v.startswith("\u0627\u0644") or (e["fs"] >= 3 and e["fn"] >= 0.1)):
            return True, "cont"
        soft = pb in SOFT_PREV or nb in NEXT_CUE or chain
        article = v.startswith("\u0627\u0644") and not is_nisba(v)
        corpus_ok = e["cq"] is None or e["cq"] >= 0.25
        if soft:
            if not self.vowels_fit(w, v):
                return False, ""
            if e["p"] >= (0.5 if article else 0.3) and (corpus_ok or e["nr"] >= 0.6) and e["starts"]:
                return True, "soft"
            if is_nisba(v) and (e["p"] >= 0.1 or e["t"] < 30 or e["qr"] >= 0.3):
                return True, "soft-nisba"
            # rare in hadith, read as a proper noun: a poet or grammarian (al-A'sha), but with the article only if
            # the corpus finds the form in name contexts (al-shari'a, al-raqim: never)
            if (e["unknown"] or e["tot_h"] < 3) and (has_pn or not analysable) and corpus_ok \
                    and (not article or (e["cq"] is not None and e["cq"] >= 0.5)):
                return True, "soft-unknown"
            # a form the corpus mostly finds after qala, 'an and the like: a cited scholar or poet (Tha'lab, Ru'ba)
            if (not article or is_nisba(v)) and e["qr"] >= 0.6 and e["t"] >= 30 and plain \
                    and top_class not in ("V", "P"):
                return True, "soft-cited"
        if is_nisba(v) and e["nr"] >= 0.5 and e["nn"] >= 20 and self.vowels_fit(w, v):
            return True, "nisba-form"
        if is_nisba(v) and e["qr"] >= 0.6 and e["t"] >= 30 and self.vowels_fit(w, v):
            return True, "nisba-cited"
        if not corpus_ok or e["cq"] is None or article or not e["starts2"]:
            return False, ""
        # no cue at all: the reading and the words around must not speak against a name
        if top_class == "V" and not pn_close:
            return False, ""                    # wa-yazidu fihi: the analysers read a verb
        if top_root and nb.startswith("\u0627\u0644") and not is_nisba(nb) and nb not in ALLAH:
            return False, ""                    # a noun before al-X is in construct
        tw = tanween(w)
        if top_root and tw and i and tw == tanween(tokens[i - 1]):
            return False, ""                    # amrin hakimin: agreeing with the noun before it
        vowelled = sum(1 for _, x, s in av.cells(w) if x or s) >= 2
        if has_pn and e["p"] >= (0.5 if vowelled else 0.65) and self.vowels_fit(w, v):
            return True, "pn"
        if e["p"] >= 0.85 and e["nn"] >= 200 and self.vowels_fit(w, v):
            return True, "form"
        return False, ""


# ---------------------------------------------------------------- the word before

def context_bonus(prev_func, pc):
    """Score change for a reading of class pc after the small word prev_func (None: no change)."""
    if prev_func is None:
        return 0.0
    k = prev_func["kind"]
    if k == "prep" and not prev_func.get("suf"):
        return -2.5 if pc == "V" else 0.0
    if k == "verbal":
        return 1.5 if pc == "V" else -0.5 if pc == "N" else 0.0
    if k in ("nominal", "dem") and not prev_func.get("suf"):
        return -1.5 if pc == "V" else 0.0
    return 0.0
