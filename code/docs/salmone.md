# Salmone's dictionary

H. Anthony Salmone, *An Advanced Learner's Arabic-English Dictionary* (1889),
from Perseus's TEI XML (`data/raw/Perseus/Salmone/salmone.xml`). Imported and
linked by root by `06_salmone_import.py`; each word's own entries are found by
`09_salmone_word_links.py`. The Word page shows them above Lane's; the whole
article is beside Lane's on the dictionary screen.

## Decisions

- **The Word page shows the word's own entry (your decision, 2026-12-16),** not only
  a link to the article. This replaces "linked by root only" (2026-12-15); the root
  link still opens the whole article, with the word's entries marked.
- **The text is never changed (your rule, 2026-12-16).** See "What is hidden" below.
- **The page depends only on the word,** never on the verse or hadith it was opened
  from. It shows the word's own entry, and every phrase in the root's article that
  contains the word, in full, under "Phrases" (the lion's heart under heart).
- **A verb finds only verbs, and a noun only nouns.** Without final vowels `qaAla`
  (said) and `qaAl` (a noun) look the same; so do `rab~` and `rab~a`.
- **Two entries are shown only when the rule cannot tell them apart:** the same
  spelling twice, or the forms `kataba` / `katiba` of a verb that QAC gives by
  another spelling.
- **An entry that only says "see ..."** is followed by the entry it names, with a
  note, as Lane's are. One level only.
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
  has both the number and the full word. See "What is hidden".
- The plain verb of 1,396 articles (most roots in w) has no form mark. It is
  known by its place, first in the article, and its vowels.
- Salmone often splits a root between two neighbouring articles: only the plain
  verb under the w key (`Elw`), the rest under the y key (`Ely`). Both are linked
  (rule split_article, 300 links).
- Long vowels often carry a sukun (`aAo`, `iyo`, `uwo`), but not always: `aAo`
  21,617 times, `aA` without it 16,392. This is the source's own spelling and is
  shown as it is.
- **The digital text has misprints in its root keys,** often f/q/g or d/l/z
  swapped, and then in the article's headwords too. They were found by the
  alphabetical order of the articles and checked against the English senses. The
  Arabic text is not corrected; the app says when an article has a misprinted root.

## What is hidden

06 compares the stored text of every passage with the source and stops if one
differs: 48,691 of 48,691 are the same. The app hides these when it draws a passage
(`laneSpan`); the exact text can be shown at any time.

| Marked | What it is |
| --- | --- |
| `measure` | a noun-pattern number with its brackets, "[2]" (43,338). Other brackets, "[coll.]", are shown |
| `measure-ref` | such a number used as a reference, "see 23t". The word it stands for is added after it and shown (6,444). For 388, no word or several have the number: it stays visible |
| `sense-only` | the letter "a" of an entry that has only one sense |

Version 1.0 left the numbers out of the stored text, which showed 5,241 empty "[]".

## Word rules and coverage

`salmone_word_link` has a row per word (root, lemma, kind), not per place in a text.
A kind is a verb with its form, a participle, a verbal noun, a name, or another word;
`word_kind` in 09 and `salmoneKind` in `salmone.dart` must give the same answer, and
their tests share the same cases.

| Rule | Quran | Hadith |
| --- | ---: | ---: |
| headword: the word's own entry | 84.7% | 89.2% |
| verb_form: the verb, spelt differently | 6.9% | 1.6% |
| participle: "N. Ag.", "N. P.", "N. Ac.", headed by the verb | 1.5% | 0.8% |
| plural, verbal_noun: listed inside the entry | 1.6% | 0.6% |
| of_verb: no entry of its own, so its verb's, with a note | 2.4% | 2.3% |
| override: `data/overrides/salmone_word_links.csv` | 0.1% | 0.2% |
| only phrases | 0.1% | 0.0% |
| **words with something of their own** | **48,680 of 49,968 (97.4%)** | **1,678,540 of 1,770,166 (94.8%)** |

Lane, for comparison: 97.6% and 96.3%. Most hadith words without an entry are names.
A name finds only an entry headed by it: Umar is not shown as the plural of `Eumorap`.

**Phrases:** 1,977. 1,707 are in articles that the texts use; 937 of them are shown
with a word. The other 770 hold no word that the texts use in a form that can be
matched with confidence. They are in the full entry only, as are the 270 in other
articles.

## Root rules and coverage

| Rule | What it does |
| --- | --- |
| exact | the source's key, hamza written `A` |
| reviewed | `data/overrides/salmone_entry_roots.csv`: the right root of a misprinted or misfiled article, or the passages of an article that another root owns (`brz` inside `br*`) |
| split_article | besides the root's own article, the one next to it with the other final letter (`Ely` for `Elw`) |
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

**09 v1.2 (2026-12-19), verbal nouns after the first.** Salmone lists a verb's
verbal nouns after "n. ac." (`hazaA^a`: n. ac. `huzo'`, `huzuw^`, `mahozaA^ap`, ...).
v1.1 matched only the first; v1.2 also matches the words after it that have no verb form of
their own. QAC's `huzuw` (11 Quran words, 31:6 among them) and `kufuw` (112:4) are
compared as Lane and Salmone spell them, with the hamza (`huzu'`): Hafs reads them with a
waw (07's `dictionary_spelling`). The run gave 17 more Quran words and 79 more hadith
words a passage (`huzuw` 11, `da>ab` 5, `ruqiy~` 1; in hadith also `binaA'`, `riDaY`,
`jinaAyap`, ...). 13 word links kept their passage and changed from `of_verb` to
`verbal_noun`. No link was lost.

## Open

- The licence is the Perseus repository's default (CC BY-SA 4.0); the file itself
  names none. Confirm before any release.

## Phone check

**The Word page with the word's own entry: passed on 2026-12-16** (`check.ps1 -Phone`,
Galaxy A16, all seven steps). Also looked at by hand: 1:4:1 (its own entry, and marked
in the full entry), 1:4:3 and 2:7:4 (phrases), and in Bukhari 1 the words 26 (its
verb's entry), 63 ("see", with the entry it names) and 52 (`Amori}`, a man).
Word 52 showed no entry at first; 09 v1.1 links `AmoraA^` in all its case spellings (6
Quran and 171 hadith words). Installed and seen the same day: its entry, then the one it
refers to.

The earlier version, with only a link to the article: passed on 2026-12-15 (`check.ps1 -Phone`, Galaxy A16). Salmone was also opened by
hand from a hadith word (Bukhari 1, root `Eml`) and a Quran word (56:3:2, root `rfE`).
