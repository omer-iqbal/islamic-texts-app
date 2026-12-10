# Linking other Arabic texts to Lane's Lexicon: a guide (2026-12-11)

For a developer who has not seen the code. `code/pipeline/07_lane_links.py` links each Quran
word to the passage of Lane's Lexicon that explains it. This guide says which parts of it work
for any Arabic text (hadith, duas, poetry), what a new text needs first, and how to build and
check its links. Its numbers come from the database as built on 2026-12-11 and from the review
of 07 v1.5 (`code/docs/lane-linking-review.md`), whose problem classes are referred to as
"review class N". Words are written in Buckwalter transliteration, as everywhere in the code.

## 1. What can be reused

### 1.1 Lane itself (05)

`05_lane_import.py` builds Lane from Perseus's TEI files; nothing in it depends on the Quran.

| Table | One row per | Columns used for linking |
|---|---|---|
| `dict_entry` | Lane entry (article), 5,315 | `id`, `root_key` (Perseus Buckwalter, as the source writes it) |
| `dict_entry_root` | root of an entry | `entry_id`, `root_bw`, `root_ar` (the source's own key and letters) |
| `dict_segment` | passage (headword sub-entry), 48,100 | `id`, `entry_id`, `seq`, `itype` (verb form `1`..`12`, or empty for nouns, particles and Form I passages Lane gives no number), `headword_bw`, `headword_ar`, `body_html` (with every Arabic word as a `span` carrying `data-bw`) |
| `lane_passage_ref` | "see ..." cross-reference between passages | `segment_id`, `ref_segment_id`, `kind`, `label`, `ord` |

`lane_passage_ref` (built by 07's step 3) depends only on Lane: reuse it as it is for any text.
Perseus Buckwalter is not QAC's: `A^` alif with hamza above, `A_` kasra alif (used both for a
hamza below and for the wasl alif of Forms VII-X), `A@` wasl alif, `=` madda, `` ` `` small
alif, `y^` and `w^` hamza on ya and waw. `05` converts it with the Lane project's own table
(`data/reference/lane_transliteration.json`); compare Arabic, not Buckwalter, across the two.

Lane's own gaps matter more than any code: Lane finished the lexicon only to the letter qaf;
the letters kaf to ya were completed from his notes and many of their entries lack passages
(verbs without their form passage, common nouns without a passage of their own). Most of the
1,240 Quran words that get a whole entry are such gaps: for 982 of them the entry has no passage
headed by the word under any spelling rule (review, "Source gaps").

### 1.2 Root links

`t07.link(roots, lane, lane_ar, heads)` takes `{root_bw: root_ar}` with QAC-style root keys
(consonants only, `$*ADEHSTZbdfghjklmnqrstvwxyz`) and returns links to Lane entries by four rules,
in order: `exact` / `lane_spelling` (Lane writes a non-initial hamza `A^` and a final weak
letter `Y`; doubled roots once), `weak_variant` (w/y swaps; only when one entry is found),
`bare_root_passage` (a passage headed by the root in another entry). 1,622 of the 1,642 QAC
roots are linked in `lane_root_link`; reuse those rows for any root already there and run
`link()` on new roots only. Before relying on it, apply review class 7: three Lane articles are
filed under a wrong key in the source (`dwrd`, `HaAja`, `mrA'`) and fourteen more entries carry
another root's key or hold two articles (`Hd` for jHd, `nSb` for nSt, `dbx` for dbx and dbr).
The review lists them by entry id; `lane_link_checks.py` counts the candidates.

### 1.3 `headword_form`

`t07.headword_form(s)` brings a vowelled lemma and a Lane headword to one spelling, so they can
be compared as strings. Step by step (07 lines 256-275): Unicode NFD; remove tatweel and the
Quran's signs (U+06D6-06ED); wasl alif to alif; alif madda to hamza + fatha + alif; remove sukun
and the madd sign; remove the article; the Uthmani waw with a small alif becomes a long a
(*salaat*) and an alif maqsura keeps no small alif; small alif to fatha + alif; one fatha before a long alif; no shadda on the first letter
or the last; remove the final vowel or tanween (case ending). Its known gaps (review classes
1, 3, 4 and 11), each a pitfall below:

* NFD puts the vowel before a hamza mark and the tanween before a shadda, so "the final vowel"
  is not always last: `nabaA^N` keeps its case ending; the final shadda had to be dropped,
  which makes *rabb* equal *rab*.
* The Quran's madd sign before a hamza or a doubled letter only marks length (`daA^b~ap`), but
  line 262 reads every alif madda as hamza + long a.
* No rule for: alif maqsura against ya (`-iy~` / Lane `-iY~`), tanween before a final alif or
  alif maqsura (`hudFY`), the vowel Lane writes on a wasl alif (`AisomN`), a hamza on a tatweel,
  or the same hamza on another seat.

Everything else in 07 compares through this one function, so fix it there once (the review
gives each fix with its measured effect) and every text benefits.

### 1.4 The word rules

`t07.link_words(stems, root_links, passages, bodies)` does not know it is reading the Quran. It
takes `t07.Stem(key, segment_no, pos, features, lemma_bw, lemma_ar, root)` objects and returns
rows `(key, segment_no, passage id, rule, rank)`. The first rule that finds a passage wins:

| Rule | For | Uses from the analysis | Matches | v1.5 precision (review sample) |
|---|---|---|---|---|
| `verb_form` | `pos == "V"` | verb form tag `(II)`..`(XII)` in `features` (none = Form I) | the passage with that `itype` | 99.1% (n=110) |
| `verb_headword` | verbs | `lemma_ar` | a passage headed by the verb | 31% (all 29; review class 6) |
| `verb_form` again | Form I verbs | - | the entry's unnumbered first passage, if not a noun | 275 links, 271 of them *ra>aY*, right |
| `headword` | everything else | `lemma_ar`; `lemma_bw` ending (`-uwn`, `-iyn`, `-aAt`) for a sound plural's singular | a passage headed by the lemma | 99.3% (n=150) |
| `listed_in_text` | non-verbs | `lemma_ar` | a noun passage that lists the lemma after "pl." | 90% (n=40) |
| `participle_verb_form` | `PCPL` or `VN` in `features` | verb form tag | the verb form's passage | 100% acceptable (n=40) |
| `headword_letters` | non-verbs | `lemma_ar` without vowels | a headword with the same letters | 50% (n=40) |
| `in_passage_text` | non-verbs | `lemma_ar` | the passage whose text mentions the lemma most | 77.5% (n=40) |
| (none) | | `root` | the whole entry | - |

So a new text needs, per word: a part of speech (only "verb or not" matters), the verb form,
whether it is a participle or verbal noun, a **vowelled** lemma in Arabic, the lemma in QAC
Buckwalter (two helpers read its ending), and a root in QAC's consonant key.

### 1.5 Words the Quran already links

Many hadith words are Quran words. `code/pipeline/review/hadith_lane_reuse.py` brings both texts
to one spelling (Uthmani signs, hamza seats, alif maqsura, the alif after tanween) and matches
whole words, clitics and case ending included:

| Of 1,013,785 hadith tokens | Tokens | Share |
|---|---:|---:|
| the vowelled form is a Quran word's form | 518,449 | 51.1% |
| ... and the Quran gives that form one analysis and one set of passages | 499,024 | 49.2% |
| ... and that set has a Lane passage (not a particle or pronoun) | 287,749 | 28.4% |
| the letters alone are a Quran word's letters | 614,533 | 60.6% |
| ... with one analysis in the Quran | 492,104 | 48.5% |

The Quran has 18,810 distinct vowelled word forms, 18,768 with a single analysis; 6,267 distinct
hadith forms match one of them. A matched token can take over the Quran word's links: about
three in ten hadith tokens get a Lane passage with no analyser at all, at the Quran's
precision. A letters-only match is not the same: one Quran analysis for a set of letters does
not mean the hadith word is that word (the hadith's vocabulary is larger), so letters-only reuse
needs its own precision sample before it is used.

## 2. What a new text needs

### 2.1 A morphological analysis

07 reads the fields QAC gives. What an analyser has to supply, and what
`code/docs/hadith-sources.md` (2026-12-10) found about the candidates:

| QAC field (`morph`) | What 07 does with it | Needed from the analyser |
|---|---|---|
| `segment_type = 'STEM'`, `segment_no` | one link per stem; prefixes and suffixes are skipped | the stem of each token, split from its clitics |
| `pos` | `V` takes the verb rules, anything else the noun rules | verb or not |
| `features`: `(II)`..`(XII)` | verb form, for `verb_form` and `participle_verb_form` | the verb form (from the pattern if the analyser gives one) |
| `features`: `PCPL`, `VN` | sends participles and verbal nouns to their verb form | participle and verbal-noun flags |
| `features`: `MP`, `FP`, ... | not used by v1.5 (the review proposes it for class 10) | number, if available |
| `lemma_bw` | `singulars()` and `broken_plural()` read its ending and pattern | the lemma in QAC Buckwalter, or adapt those two helpers |
| `lemma_ar` (via `lemma`) | every headword rule | the lemma, fully vowelled, in Arabic |
| `root_bw` | the Lane entry | the root as QAC-style consonants |

| Analyser (per hadith-sources.md) | Licence | Root | Notes for linking |
|---|---|---|---|
| AlKhalil Morpho Sys 2 / farahidi | GPL-3.0 (port) | yes, with lemma and vowelled forms | built from classical dictionaries; first candidate |
| CAMeL Tools, calima-msa-r13 | code MIT, DBs GPL v2 | yes (`root`, `lex`) | MSA only, no classical DB; second opinion |
| Buckwalter BAMA 1.0 | GPL v2 | no | lemmas in Buckwalter like QAC; roots would have to come from our tables |
| Qalsadi | not verified | yes | second opinion only |

None of them has been run here. Whether each gives the verb form, the participle and
verbal-noun flags, and a vowelled lemma in a spelling `headword_form` can compare was not
checked; that is the first thing to test on a sample. Whatever the analyser, store its output in
the `morph` schema (below), with Buckwalter converted to QAC's, so the linker and the app read
one format. Mark the results "machine analysed" in the app (plan, and hadith-sources.md).

### 2.2 Vowels

The word rules compare the **lemma**, not the word as written, so the text's own vowels matter
only for choosing the right analysis. Measured on `hadith_word`:

| Tokens | Share | Vowels |
|---|---:|---|
| `vowels_from = 'sanadset'` | 914,211 (90.2%) | vowelled; 75.8% mark the last letter, 43.4% write sukun |
| `vowels_from = 'fawaz'` | 72,906 (7.2%) | vowelled; 76.1% mark the last letter |
| `vowels_from = 'none'` | 26,668 (2.6%) | no marks at all |

Effect on each rule when the text is partly vowelled or unvowelled:

* With an analyser that returns a vowelled lemma from its lexicon, every rule works as it does
  for the Quran; missing vowels only make the analyser's choice harder (more analyses per
  token), and active and passive (*kataba*, *kutiba*) need no choice: both go to one form
  passage.
* An unvowelled lemma can match only through `headword_letters`, the rule that is wrong half the
  time. Do not run the word rules on letters; link such words to the whole entry of their root.
* `listed_in_text` and `in_passage_text` look for the exact vowelled lemma in Lane's text, so
  they need the vowelled lemma too.
* Reusing a Quran word's links (1.5) needs the vowelled form: unvowelled tokens matched a
  vowelled Quran form 255 times in 26,668.

### 2.3 Spelling

The hadith text is in standard spelling; the Quran's is Uthmani. Share of tokens with each
feature:

| Feature | Quran | Hadith (sanadset) |
|---|---:|---:|
| small alif (U+0670) | 12.0% | 0.0% |
| madd sign (U+0653) | 3.5% | 0.0% |
| wasl alif (U+0671) | 17.4% | 0.0% |
| Quran signs (U+06D6-06ED, including its sukun U+06E1) | 45.5% | 0.0% |
| tatweel | 0.7% | 0.0% |
| sukun (U+0652) | 5.1% | 43.4% |
| final alif maqsura | 0.8% | 5.2% |
| alif madda (U+0622) | 3.8% | 0.4% |

So most of `headword_form`'s Uthmani steps do nothing for a hadith word, and the comparison that
matters is between the analyser's lemma and Lane's headword: alif maqsura and ya, the alif after
tanween, hamza seats, Lane's vowel on a wasl alif and its tanween on headwords (review classes
3 and 4). Words in duas and poetry may also carry the pausal or poetic forms; give the analyser
the word as written and let it return the lemma.

## 3. Step by step

1. **Record the sources.** Each new text, translation, analyser and analyser database goes into
   `code/docs/source-files.md` (short name, file, what it is, which script uses it), its raw
   files into `data/raw/` with checksums in `data/raw/SOURCES.md`, and its licence into the
   licence register. GPL analysers: ship only their output (hadith-sources.md).
2. **Tokens.** One row per word with a stable key, like `hadith_word (hadith_key, position)`.
3. **Analysis.** A table in the `morph` schema, one row per segment:
   `(hadith_key, position, segment_no, segment_type, pos, form_bw, form_ar, lemma_bw, root_bw,
   features, source)`, with `source` naming the analyser and its version (or `quran_form` for a
   reused Quran analysis), and each new lemma in `lemma (lemma_bw, lemma_ar, lemma_bare)`.
4. **Reuse Quran words first** (1.5): copy the analysis and the passages of tokens whose
   vowelled form has one analysis in the Quran.
5. **Root links.** Reuse `lane_root_link`; call `t07.link()` for new roots; store new rows in the
   same table, or in one with the same columns (`root_bw, entry_id, segment_id, rule, lane_key`).
6. **Word links.** Build `t07.Stem(f"{hadith_key}:{position}", segment_no, pos, features,
   lemma_bw, lemma_ar, root_bw)` for each stem with a root; build `root_links` as 07's `run()`
   does (`{root: [(entry_id, segment_id or None)]}` from the root links) and load `passages` and
   `bodies` with 07's `load()` (or `code/pipeline/review/lane_review_data.py`, which opens the
   database read-only). Then `t07.link_words(...)`. Write the rows to a table with
   `lane_word_link`'s columns and the token key split:
   `hadith_lane_word_link (hadith_key, position, segment_no, segment_id, rule, rank)`, same
   rule names and the same `CHECK`, so the app's rule labels work unchanged. A stem with no row
   gets the whole entry of its root, as in the Quran.
7. **Rule order.** Keep 07's order (1.4), with the review's fixes applied to 07 first, rather
   than a copy for the new text: the order is what makes the weak rules safe to run last.
8. **Measure.** Count symptoms with `code/pipeline/review/lane_link_checks.py` (point it at the
   new tables, or copy its checks), then draw a precision sample the way
   `code/pipeline/review/lane_link_sample.py` does: per rule, a fixed seed, `random.Random(seed)`
   over the sorted keys of each rule, 40 to 60 links per rule (all of a rule with fewer); judge
   each link R/A/P/W from the lemma, the passage's headword and its first words; report each
   rule's wrong share with its Wilson 95% interval, and the overall estimate weighting each rule
   by its stems. Put the seed, sample sizes and table in the step's report under
   `output/reports/`. Add the analyser's own error: sample the analyses too (right lemma and
   root?), since a wrong lemma gives a wrong passage that the link rules cannot see.
9. **Show it honestly.** The app adds a note to the weaker rules (`headword_letters`: "matched
   by its letters only; the vowels differ"; `in_passage_text` and `listed_in_text`: that Lane
   gives the word inside this passage) and shows the whole entry when there is no passage.
   Keep the rule names so those notes work, and mark analyser output as machine analysed.

## 4. Pitfalls

From the review's problem classes; each was found in the Quran links and would recur:

- [ ] Unicode NFD order: the vowel comes before a hamza mark (U+0654/5) and the tanween
      before a shadda. Strip case endings with that in mind (classes 1 and 4).
- [ ] A final shadda is part of the word: *rabb* is not *rab*; prefer the passage that keeps it
      (class 1).
- [ ] Letters-only matches are another word half of the time (*hudan* is not *hady*,
      *qiyaama* not *qiyma*); prefer a passage that names the exact word (class 2).
- [ ] Alif maqsura and ya, tanween before a final alif or alif maqsura, the vowel Lane writes
      on a wasl alif, hamza seats and the hamza on a tatweel: normalise all of them on both
      sides (classes 3 and 4).
- [ ] Removing the final vowel makes a verb and a noun equal (*A^awolaY* Form IV, *>awolaY`*
      "more worthy"): a noun should not take a numbered verb passage, a verb not an adjective
      passage (class 6).
- [ ] Rank a noun's passages so the lemma's own noun passage comes first, before a particle or
      verb with the same letters (*naEamo* "yes" before *naEamN* "cattle"; *HaZ~a* before
      *HaZ~N*) (class 8).
- [ ] A long a only one side writes: forgive it only where the other side writes no mark at
      all, and a Lane-only long a only when Lane writes it as a small alif (*Allah*) (class 11).
- [ ] "Mentioned in the text" is a fallback: in a thin entry the most-mentioning passage can be
      about something else (*kayfa* to a Form II verb passage) (class 5).
- [ ] "pl. X" also lists homographs: a verbal noun can be another word's plural (*$iqaAq*,
      *kufuwr*) (class 10).
- [ ] Analyser conventions: QAC lemmatises "sons" as *bunaY~* (the diminutive) and gives some
      lemmas in the oblique case (*>uwliY*); a new analyser will have its own (class 9).
- [ ] Lane's source keys: a few entries are filed under a typo or another root, some hold two
      articles, some keys hold two entries; a weak-variant link can land in the wrong root
      (classes 7 and 13).
- [ ] Perseus typos in headwords (`A^amynN` for *A^amiynN*) and `A_` read as hamza below where it is
      a wasl alif (review, class 3).
- [ ] Cross-references compare without the final vowel: "see X" must go to the passage whose
      Buckwalter is X (noun *EatabN*, not verb *Eataba*) (class 12).
- [ ] Measure before trusting: a rule's share of links says nothing about its precision.

## 5. Licences

Nothing may be shipped from a source that is not in `code/docs/source-files.md` with its
licence. For hadith: the Arabic texts (fawazahmed0, Sanadset) and the English translations
(publisher's copyright, private build only) are recorded there and in hadith-sources.md;
an analyser and its databases must be added before their output is stored. Lane is recorded
in `data/raw/SOURCES.md` (Perseus Digital Library, CC BY-SA 4.0, credit Perseus); keep that
credit wherever passages are shown.
