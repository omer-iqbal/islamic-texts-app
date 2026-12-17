"""Font: a copy of Noto Nastaliq Urdu that draws the word Allah as its ligature from the plain letters.

The font draws its calligraphic Allah only when the text has lam, lam, shadda, dagger alif, heh.
Urdu sources store lam, lam, heh (Urdu heh U+06C1, or Arabic heh U+0647). lib/src/urdu.dart's
urduDisplay adds the two marks before drawing, but a text field must show the stored letters,
so in the editor the word looked plain (code/docs/reviewed-edits.md, "Editor").

This adds one rule to the font's first stage (ccmp), for every Arabic-script language: heh
right after lam, lam (no mark between) becomes shadda, dagger alif, Urdu heh: the same change
urduDisplay makes, done by the font, so the text itself is never changed. Everything else in
the font is as it was; the family name says it is a modified copy.

Usage (from the project root)
    python code/pipeline/font_allah.py      writes code/app/fonts/NotoNastaliqUrdu-Allah.ttf
"""

from __future__ import annotations

import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot

FONTS = Path(__file__).resolve().parents[1] / "app" / "fonts"
SOURCE = FONTS / "NotoNastaliqUrdu.ttf"
TARGET = FONTS / "NotoNastaliqUrdu-Allah.ttf"
LAM, HEH, HEH_URDU, SHADDA, DAGGER_ALEF = 0x644, 0x647, 0x6C1, 0x651, 0x670


def coverage(glyphs: list[str]) -> ot.Coverage:
    c = ot.Coverage()
    c.glyphs = glyphs
    return c


def lookup(kind: int, sub) -> ot.Lookup:
    look = ot.Lookup()
    look.LookupType, look.LookupFlag, look.SubTable, look.SubTableCount = kind, 0, [sub], 1
    return look


def add_rule(font: TTFont) -> int:
    """Adds the rule; returns how many ccmp features got it."""
    cmap = font.getBestCmap()
    lam, heh, heh_urdu = cmap[LAM], cmap[HEH], cmap[HEH_URDU]
    marks = [cmap[SHADDA], cmap[DAGGER_ALEF]]
    gsub = font["GSUB"].table
    lookups = gsub.LookupList.Lookup

    multiple = ot.MultipleSubst()
    multiple.Format = 1
    multiple.mapping = {heh: [*marks, heh_urdu], heh_urdu: [*marks, heh_urdu]}
    lookups.append(lookup(2, multiple))
    insert = len(lookups) - 1

    chain = ot.ChainContextSubst()
    chain.Format = 3
    chain.BacktrackCoverage = [coverage([lam]), coverage([lam])]   # nearest first
    chain.InputCoverage = [coverage(sorted([heh, heh_urdu], key=font.getGlyphID))]
    chain.LookAheadCoverage = []
    record = ot.SubstLookupRecord()
    record.SequenceIndex, record.LookupListIndex = 0, insert
    chain.SubstLookupRecord = [record]
    chain.BacktrackGlyphCount, chain.InputGlyphCount, chain.LookAheadGlyphCount, chain.SubstCount = 2, 1, 0, 1
    lookups.append(lookup(6, chain))
    rule = len(lookups) - 1
    gsub.LookupList.LookupCount = len(lookups)

    n = 0
    for rec in gsub.FeatureList.FeatureRecord:
        if rec.FeatureTag == "ccmp":
            rec.Feature.LookupListIndex = [rule, *rec.Feature.LookupListIndex]
            rec.Feature.LookupCount = len(rec.Feature.LookupListIndex)
            n += 1
    return n


def rename(font: TTFont) -> None:
    for rec in font["name"].names:
        if rec.nameID in (1, 3, 4, 6, 16):
            text = rec.toUnicode()
            rec.string = text.replace("Noto Nastaliq Urdu", "Noto Nastaliq Urdu Allah").replace(
                "NotoNastaliqUrdu", "NotoNastaliqUrduAllah")


def main() -> int:
    font = TTFont(SOURCE, recalcTimestamp=False)   # the same bytes on every run
    n = add_rule(font)
    rename(font)
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else TARGET
    font.save(target)
    print(f"font_allah.py: the rule is in {n} ccmp features; written {target.name}")
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
