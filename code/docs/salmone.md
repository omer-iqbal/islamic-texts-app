# Salmone's dictionary

H. Anthony Salmone, *An Advanced Learner's Arabic-English Dictionary* (1889),
from Perseus's TEI XML (`data/raw/Perseus/Salmone/salmone.xml`). Imported and
linked by `06_salmone_import.py`; shown beside Lane on the dictionary screen.

## Decisions

- **Linked by root only (your decision, 2026-12-15).** Salmone opens for any word
  whose analysis gives a root: Quran, hadith, or a text added later. Nothing is
  linked word by word, as Lane is.
- **No text needs to be known in advance.** Every article is linked under its own
  root in QAC's spelling, used or not. A new text whose words carry QAC root keys
  (as `h02` writes for hadith) finds Salmone without a change here. Re-run 06
  after adding one, so that the weaker rules below also see its roots.
- **Own tables** (`salmone_entry`, `salmone_segment`, `salmone_root_link`), not
  05's `dict_*`. Scripts 07 and h02 and the headword lookup read those whole, as
  Lane, and Lane's override files name their row ids: a second dictionary there
  would change Lane's links. Only the `dictionary` table (title, licence) is shared.
- **In the app the tables are in `lane.sqlite`,** the dictionary file that is
  copied in the background. It grew from 95 to 112 MB.

## The source

- 28 letters, 6,654 root articles, 48,691 passages, pages 1 to 1252.
- The Arabic is in the same Perseus Buckwalter as Lane, so 05's converter and
  `lane_transliteration.json` are used. 211 of 81,806 Arabic spans hold a
  character that the table does not cover; it is left as it is.
- Root keys are closer to QAC than Lane's: hamza is `'`, and a doubled root is
  written in full (`dqq`).
- The printed book names noun patterns by number ("27", "3t"). The digital text
  has both the number and the full word, so the number is left out. References by
  number ("see 23t (b)") are written with the word of that article: 6,444 of
  6,832. The other 388 keep the number, because no word or several words have it.
- Long vowels often carry a sukun (`aAo`, `iyo`, `uwo`), but not always: `aAo`
  21,617 times, `aA` without it 16,392. This is the source's own spelling and is
  shown as it is.
- **The digital text has misprints in its root keys,** often f/q/g or d/l/z
  swapped, and then in the article's headwords too. They were found by the
  alphabetical order of the articles and checked against the English senses. The
  Arabic text is not corrected; the app says when an article has a misprinted root.

## Root rules and coverage

| Rule | What it does |
| --- | --- |
| exact | the source's key, hamza written `A` |
| reviewed | `data/overrides/salmone_entry_roots.csv`: the right root of a misprinted or misfiled article, or the passages of an article that another root owns (`brz` inside `br*`) |
| weak_variant | final w/y swapped (`rDw` is under `rDy`) |
| headword_passage | a word filed inside another root's article (`jEfr` in `jEf`): only that passage |

| Text | Roots | Words with a root |
| --- | ---: | ---: |
| Quran | 1,633 of 1,642 (99.5%) | 49,955 of 49,968 (99.97%) |
| Hadith | 3,322 of 3,438 (96.6%) | 1,768,787 of 1,770,166 (99.92%) |

Before the overrides and the weaker rules, 1,587 Quran and 3,170 hadith roots matched.

Quran roots without an entry: `jwE` (5 words), `$wZ`, `Asn`, `Aym`, `SyS`, `dsw`,
`gSS`, `jbt`, `tfv` (1 each). `jwE` (hunger) is not between its neighbours `jwZ`
and `jwf`, where the print would have it: the digital text has probably lost it.

The 116 hadith roots without an entry are mostly names and loan words (`Aws`,
`bhz`, `xzrj`), or roots that the machine analysis gives in a form no dictionary
uses (`An`, `wyH`, `ryA`). The full list, and the weak variants and headword
passages to check, are in `output/reports/06_salmone_import.md`.

**Hadith words with no root** (names, particles, words no analyser could read) show
no dictionary, Lane or Salmone: there is no root to look up.

## Open

- The licence is the Perseus repository's default (CC BY-SA 4.0); the file itself
  names none. Confirm before any release.

## Phone check

Passed on 2026-12-15 (`check.ps1 -Phone`, Galaxy A16). Salmone was also opened by
hand from a hadith word (Bukhari 1, root `Eml`) and a Quran word (56:3:2, root `rfE`).
