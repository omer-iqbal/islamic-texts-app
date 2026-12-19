# Lane linking review: `07_lane_links.py` v1.5, and v1.6 (2026-12-11)

An independent check of the code that links each Quran word to the passage of Lane's Lexicon
that explains it (`code/pipeline/07_lane_links.py` v1.5, commit 362ae00), done as the prompt in
`code/docs/prompts/lane-linking-review.md` asks. Nothing in the pipeline, its tests, the app or the
database was changed. Every number below comes from a script run on
`content.sqlite` copied to a scratch folder (SHA-256 `bcd8a9a0...aef61a5`, identical to the
real database at the time). The scripts printed only counts, ids, Buckwalter and
English cues of at most 40 characters; no Arabic was read.

How the numbers were made:

* The linker was re-run in memory on the copy: 51,593 word rows, 1,674 root rows and 26,954
  cross-references, identical to the stored tables. So the stored links are exactly what v1.5
  produces, and an instrumented copy of `link_words` could record what every rule would have
  matched, not only the first.
* Precision comes from a stratified random sample of 659 judged links (449 drawn per rule, 210
  per word group), each judged by hand from the lemma's Buckwalter, the passage's `headword_bw`
  and itype, and where needed the 28 to 40 characters of English at the passage's start or
  before the word.
* Every proposed fix was put behind a flag in a patched copy of the linker, run on its own and
  all together on a second scratch copy of the database (a full `run()`, which writes the tables
  and passes the linker's own checks). The changed links were sampled and judged the same way.
  The real database was never written.

Words below are QAC lemmas and Perseus headwords in Buckwalter (QAC's: `>` alif-hamza, `{`
wasl alif, `` ` `` small alif, `^` madda, `_#` hamza on a tatweel; Perseus's: `A^` alif-hamza,
`A_` kasra alif, `=` madda). "Stems" are Quran word occurrences (a word has one stem), so a count
of stems is a count of readers' taps. "W" wrong passage, "P" partly right (the right passage
plus noise, or after a wrong one), "A" acceptable (the verb passage for a participle or verbal
noun, or a phrase passage that uses the word), "R" right.

## v1.6: the fixes as built (added 2026-12-11)

After this review the fixes were built into `07_lane_links.py` v1.6 and run on the real
database. The sections after this one describe v1.5 as it was reviewed; their line numbers are
v1.5's.

What v1.6 does, by class:

* Classes 1, 2, 3, 4, 6, 8, 11 and 12: as measured in "The fixes together".
* Class 7: `lane_key` reads `A'` as `A^`. The three misfiled articles (*dwrd*, *HaAja*, *mrA'*)
  and the 14 entries filed under another root's key are in `data/overrides/lane_entry_roots.csv` (entry id, the source's key, the right root or roots,
  a note). 07 checks each row's source key and stops if the source has changed under it.
* Class 9: a *bunaY~* stem marked plural or dual is matched as *{bon*.
* Class 10: a participle or verbal noun that QAC does not mark plural or dual tries its verb
  form before `listed_in_text`.
* Class 13: when the hits come from two entries, only the entry with more passages is kept.
* Class 5: two cue filters were tried, and both were rejected:
  * Require a defining cue near the mention: 791 stems changed, and right links were lost
    (*hudFY* 85, *n~abiY~* 75, *>uwliY* 45).
  * A narrower version: 286 stems changed. It fixed *kayof* 83 and *maA^'* 63 but lost about 90
    right or acceptable stems (*quw~ap* 30, *m~agofirap* 28).
  What v1.6 does instead is narrow: a word that is neither a noun, an adjective, a proper noun
  nor a verb (a particle, an adverb such as *kayof*) is not linked by `in_passage_text` to a
  numbered verb-form passage. That changed 81 stems, all to better or the same.
* Root links: a `weak_variant` link also adds the bare root's passages.

Measured on a scratch copy before the real run (stems changed, then judgments):

| Change | Stems | Judged |
|---|---:|---|
| The measured bundle alone | as in "The fixes together" | rows identical to the patched copy |
| *bunaY~* | 74 | W to P (right passage first): 18014 *AibonN*, then the phrase 18015 |
| Verb form before a listed homograph | 15 | *$iqaAq* 7 W to R (Form III); *Suduwd* 1 W to R; 8 the same or A |
| Particles kept off verb-form passages | 81 | *kayof* 80 to the whole entry (better); *misaAs* 1 W to R |
| Main entry only | 290 | *kita`b* 260, *makara* 22, ... lose the stray passage; 1 slightly worse (*yasotan[biTu*) |

The run on the real database: 49,483 word rows (48,844 linked stems), 1,662 root rows and 26,997
cross-references. `lane_link_checks.py` now finds no stem in the symptoms of classes 1 and 6.
It finds 1 stem in the "unnumbered non-noun passage first" check (*Ei$oruwn*).
`headword_letters` is down from 946 stems to 174. *<ila`h* has 147 of them, all right in the
sample.

### Precision of v1.6

A fresh sample of 648 links was drawn the same way, with seed 20261211:
`lane_link_sample.py`, `draw()` on the v1.6 tables. 358 of them were links already judged in the
v1.5 sample or the fix sample (the same lemma, part of speech and passages), so those verdicts
were carried over. The other 290 were judged fresh.

| Rule | Stems | n | R | A | P | W | Wrong % [95% CI] |
|---|---:|---:|---:|---:|---:|---:|---|
| headword | 26,918 | 150 | 143 | 1 | 6 | 0 | 0.0 [0.0-2.5] |
| verb_form | 18,979 | 110 | 109 | 1 | 0 | 0 | 0.0 [0.0-3.4] |
| in_passage_text | 1,158 | 40 | 30 | 10 | 0 | 0 | 0.0 [0.0-8.8] |
| participle_verb_form | 1,060 | 40 | 3 | 37 | 0 | 0 | 0.0 [0.0-8.8] |
| listed_in_text | 537 | 40 | 36 | 0 | 3 | 1 | 2.5 [0.4-12.9] |
| headword_letters | 174 | 40 | 40 | 0 | 0 | 0 | 0.0 [0.0-8.8] |
| verb_headword | 18 | 18 | 18 | 0 | 0 | 0 | 0.0 [0.0-17.6] |

Weighted by stems, about 13 of the 48,844 linked stems are estimated wrong: precision is
**99.97%** (+-0.1). About 1,117 stems (2.3%) are partly right. Counting those as half wrong gives
**98.8%**, against 96.7% for v1.5. The confidence intervals of the small rules are wide; at
n=40, a rule with no wrong link in the sample could still be up to 9% wrong.

Known wrong links that remain:

* *maA^'* "water", 63 stems, linked by `in_passage_text` to 31076, a Form IV passage ("he got
  out water"). The sample did not draw it. No general rule separates it from the right mentions.
  Lane's *mwh* article (page 3026, posthumous) has only its Form II and Form IV passages. **Fixed in
  v1.7** by `data/overrides/lane_word_overrides.csv`: one row per QAC lemma and part of speech,
  giving the passages in order (rule `override`), or none for the whole entry. *maA^'* now gets the
  whole entry. 07 checks that each row names a Quran lemma, and passages of its root's entries.
  The run changed exactly those 63 stems.
* *SiyaAm*, 9 stems: `listed_in_text` takes it as the plural of *SaAy^imN*. QAC does not mark it
  as a verbal noun, so the class 10 rule does not apply. 2 of the 4 non-right listed links in the
  sample are of this kind: words QAC does not mark plural or dual. `lane_link_checks.py` counts
  94 such stems (*wa`Hidap* 31, *SiyaAm* 9, ...).
* *l~am~* (89:19, a verbal noun "gathering"), 1 stem: linked to the particle *lamo*.
* Partly right links: *Hay~* (*HaY~N*, then the verbal noun *HaY~a*); *n~aEam* (the right noun
  first, then the particle). Each shows the right passage first.

## v1.8: the user's review of 2026-12-13

The user reported three words. Each had a cause that also touched other words:

| Word | Was | Cause | v1.8 |
|---|---|---|---|
| 32:12:5 *naAkisuwA* (active participle, construct plural) | 32678, Form I *nakasahu*, by `participle_verb_form` | `singulars()` knew the plural endings *-uwn*, *-iyn*, *-aAt*, not the construct *-uwA* | 32684 *naAkisN*, by `headword` |
| 32:16:1 *tatajaAfaY`* (Form VI) | 26389, Form I *jafaA*, by `verb_form` | QAC gives this verb no form tag, and 07 reads no tag as Form I; Lane's Form VI headword *tjAfY* is unvowelled | 26393, Form VI, by `verb_headword` |
| 32:13:14 *al-jin~ati* "the jinn" | 26792 *jin~apN*, by `headword` | Lane's *jin~apN* passage gives only "madness" and, for the jinn, "see its syn. *jin~N*" | 26789 *jin~N*, opened at sense A2, by a word override |

What v1.8 changes:

* **Construct plurals.** A lemma ending in *-uwA* is matched by its singular (*naAkisuwA* to
  *naAkisN*, *SaAluwA* to *SaAlK*).
* **Verbs QAC gives no form.** Before the Form I default, an untagged verb tries a derived-form
  or R. Q. passage headed by both its lemma and the word as written. It matches exactly, or by
  the letters with no vowel contradicting, since Lane leaves most such headwords unvowelled. It
  also tries without the imperfect prefix before a Form V or VI *ta-* (*ta-tajaAfaY`*). Three
  guards came from the dry runs:
  * **The written word.** QAC files some Form I words under the Form VI lemma *taEa`laY`*
    (*taEolu* "do not exalt yourselves", *Eala* "they rose high"), so the lemma alone is not
    enough.
  * **The lemma.** A Form I imperfect as written (*ta>okuluwna*, *>aEolamu*) has the letters of
    an unvowelled Form V or IV headword (*tA^kl~*, *A^aEolama*). A first try with the written
    word alone moved 31 *>akala*, 13 *Hasiba* and 11 *Ealima* stems that way, all wrongly.
  * **No wasl alif.** A Form I imperative (*{gosilu*) has the letters of the unvowelled
    Form IV headword *Agsl*.

  `Stem` gained `form_ar`, the stem as written (QAC `morph.form_ar`). Where it is empty (h02's
  hadith stems) the rule does not run.
* **Word overrides.** `data/overrides/lane_word_overrides.csv` gained two optional columns:
  * `word_keys`: space-separated word keys the row covers, instead of every stem of the lemma.
    A word row wins over a lemma row.
  * `sense`: the sense label (`A2`, `b3`) at which the app should open the row's first passage.

  07 checks that each word is a stem with that lemma and part of speech, and that the first
  passage has the sense. The sense is stored on the rank-1 override link, in the new column
  `lane_word_link.sense`. The *jin~ap* row lists the five words with the article (11:119:13,
  32:13:14, 37:158:4, 37:158:8, 114:6:2). They all go to 26789 at sense A2, so a hadith token
  reusing the form *al-jin~ati* still finds one set of passages. The five indefinite
  *jin~apN* ("madness", 7:184:6 and others) keep the `headword` link to 26792.

The run changed 27 stems, all reviewed:

| Lemma | Stems | Was | Now |
|---|---:|---|---|
| *taEa`laY`*, written *taEa`laY`* | 14 | Form I *EalaA* | Form VI *tEAlY* |
| *jin~ap* (with the article) | 5 | *jin~apN* | *jin~N*, sense A2 (override) |
| *SaAluwA* | 2 | Form I *SalaAhu* | *SaAlK* |
| *naAkisuwA*, *tatajaAfaY`*, *talah~aY`* (Form V) | 3 | Form I | as in the table above; *talah~aY`* to Form V |
| *HaSoHaSa*, *EasoEasa*, *damodama* | 3 | Form I of the doubled root | R. Q. 1 |

The 6 *taEa`laY`* stems written as Form I (*taEolu* 3, *EalaA* 2, *Eala* 1) keep Form I. Word rows
stay 49,420. In the report: `verb_headword` 18 to 37, `override` 0 to 5, and `verb_form`,
`headword` and `participle_verb_form` down by 19, 2 and 3.

Not changed, and left for the user:

* The five indefinite *jin~apN* ("madness") would fit 26797 *junuwnN* better than 26792.
* *jin~apN*'s "see its syn. *jin~N*" is not parsed into `lane_passage_ref`.
* Verbs of *mry* with mixed forms (*tamaAra*: Forms III and VI).

The app does not yet open a passage at its stored sense; that is app work.

## v1.10: Hafs's huzuwan (2026-12-19)

The user reported 31:6:14 *huzuwFA* (هزوا): no passage, so the whole entry was shown. Lane
lists *huzo'N* and *huzuw^N* as verbal nouns in its Form I passage (24559). QAC's lemma
*huzuw* keeps the waw that Hafs reads in place of the hamza, so no spelling matched. The
same holds for *kufuw* (112:4). 07 now compares both as Lane writes them
(`HAFS_WAW_LEMMA`, `dictionary_spelling()`, also used by 09 and h02):

| Lemma | Stems | Was | Now |
|---|---:|---|---|
| *huzuw* | 11 | whole entry | 24559, Form I *hazaA^a minohu*, by `in_passage_text` |
| *kufuw* | 1 | whole entry | 27934 *kafo'N*, by `in_passage_text` |

No other link changed. In the report: `in_passage_text` went from 1,095 to 1,107, and
"no passage" from 992 to 980. In h02, 12 hadith tokens with the Quran's analysis gained the same
passages (11 *kufuw*, 1 *huzuw*); no hadith link was lost. Salmone (09 v1.2): see
`salmone.md`.

## Summary (v1.5)

Estimated precision of the word links today: **97.8%** of the 48,596 linked stems point first to
an acceptable passage (95% CI about +-1.1 points), **96.7%** if partly right links count half
wrong. Most errors sit in two small rules, `headword_letters` (946 stems, half wrong) and
`in_passage_text` (785 stems, a fifth wrong), and in one frequent word, *rabb* (975 stems), whose
first passage is the particle *rab* (P). With the fixes below together (the "bundle"), the 70
sampled lemmas of changed links lose all their wrong links, and an estimated **98.8%** of linked
stems would be right (an estimate from the before/after judgments, not a fresh precision
sample).

Classes ranked by Quran word occurrences affected (stems that link wrongly, partly, to the whole
entry although Lane has the word, or under a wrong label). Line numbers are those of v1.5.
"Changed" counts each fix run alone against v1.5; "passage" means the stem gets other passages,
"label" only another rule name (for example a right passage that was labelled "letters only").

| # | Class | Stems | Lemmas | Fix | Measured effect of the fix | Confidence |
|---|---|---:|---:|---|---|---|
| 1 | Final shadda dropped: *rabb* first goes to *rab* | 993 | 6 | Prefer the hits that match with the final shadda kept (`headword_form` l.274) | 993 stems P to R, none worse | High |
| 2 | `headword_letters` matches another word with the same letters | 946 (about 470 wrong) | 146 | Reject a letters match when a letter carries a different vowel or sukun on both sides | 677 stems change (620 passage, 57 label); in the bundle 778 leave the rule, every sampled wrong one to R, A or the whole entry | High |
| 3 | Uthmani spellings not normalised: madd sign, alif maqsura for ya, tanween before a final alif or alif maqsura, vowel on a wasl alif | 738 (226 + 198 + 194 + 120) | 116 | Four rules in `headword_form` (l.256-275) | 542 passage, 196 label; one wrong passage among the sampled lemmas (*kaA^f~ap* 5) | High |
| 4 | Hamza: case ending after a hamza seat not stripped (Unicode NFD order); kursi hamza; different seats | 226 | 47 | Strip the ending across the hamza mark; compare hamza without its seat | 155 passage, 71 label; 2 lemmas worse alone (18 stems), kept right in the bundle | High |
| 5 | `in_passage_text` lands on an unrelated passage, mostly in thin entries | 785 (about 177 wrong) | 138 | Require a defining cue (pl., inf. n., n. un.) or the root's verb passage; else whole entry | Not measured | Medium |
| 6 | A noun linked to a verb passage, a verb to an adjective passage (final vowel stripped) | 68 | 15 | `verb_headword` and the second headword try only for passages of the right kind | 51 passage, 17 label; *>aHal~a* 20 and *>awolaY`* 11 W to R | High |
| 7 | Lane articles under a wrong key: three key strings (*dwrd*, *HaAja*, *mrA'*), and 14 entries keyed with another root (*Hd* for jHd, *nSb* for nSt, *dbx* holding dbr) | 96 + 80 | 13 + 19 | `lane_key` fix for `A'` (l.138); key overrides by key and by entry id | keys: 59 change, 58 better, 1 worse; entry ids: 50 change, 45 better, 5 the same | High |
| 8 | A noun's passages ranked by sequence: a particle, an unnumbered verb or the singular comes first (*naEamo* "yes" before *naEamN* "cattle") | 1,045 | 13 | Rank the lemma's own noun passage first | In the bundle 53 stems better (P to R), none worse | High |
| 9 | QAC lemma conventions: *bunaY~* for "sons" | 74 | 1 | Map *bunaY~* with plural features to *{bon* | Not measured | High |
| 10 | `listed_in_text` takes a homograph plural or several passages | 477 (about 48 W, 48 P) | 155 | Verbal nouns and participles: the verb form before a listed homograph, unless QAC marks the word plural or dual | Not measured | Medium |
| 11 | `long_a_ok` does not do what its docstring says | 44 wrong (plus the letters stems of class 2) | 7 | Compare with sukun kept; a Lane-only long a forgiven only when Lane writes a small alif (Allah) | 256 stems change alone (252 passage); 4 lemmas worse alone (9 stems), 2 of them kept right in the bundle | High |
| 12 | Cross-references: "see X" goes to the verb passage when X is the noun (or the reverse) | 174 refs | - | Prefer the candidate whose Buckwalter headword is X as cited | 162 references retargeted; in the bundle 3 such references remain | High |
| 13 | Two Lane entries under one key: the stray one adds a second passage | 295 | 11 | Keep hits from the entry with most passages | Not measured; cosmetic (right passage first) | Low |
| - | Source gaps, not code: Lane's posthumous letters (kaf to ya) lack many passages | 1,240 whole-entry stems | 299 | Report them; keep the whole-entry fallback | - | - |

All fixes except 5, 9, 10 and 13 were measured together, plus a safety net for root links (link
both a weak-variant entry and the root's own passages). The bundle changes 2,631 stems (329
lemmas): 2,326 get other passages, 305 only another rule name. Judged: about 1,761 better, 279 as
good, 15 worse (details in "The fixes together").

## Precision per rule

Sample: 659 links in three draws, all with Python's `random.Random(seed)` over the sorted stem
keys of each stratum (`code/pipeline/review/lane_link_sample.py` reproduces it exactly):

* Part A, seed 20261211: per rule, `headword` 60, `verb_form` 50, `participle_verb_form` 40,
  `headword_letters` 40, `in_passage_text` 40, `listed_in_text` 40, `verb_headword` all 29.
* Part C, seed 20261213: 90 more `headword` and 60 more `verb_form`, so the two big rules have
  enough items.
* Part B, seed 20261212: 30 per word group, whatever the rule: nouns with the article, particles
  with a root, participles, plurals, proper nouns, verbs of Forms II-XII, verbal nouns.

| Rule | Stems | Judged | R | A | P | W | Wrong % [95% CI] | Wrong + half partly % |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| `headword` | 26,226 | 150 | 142 | 1 | 6 | 1 | 0.7 [0.1-3.7] | 2.7 |
| `verb_form` | 18,961 | 110 | 109 | 0 | 0 | 1 | 0.9 [0.2-5.0] | 0.9 |
| `participle_verb_form` | 1,172 | 40 | 4 | 36 | 0 | 0 | 0.0 [0-8.8] | 0.0 |
| `headword_letters` | 946 | 40 | 19 | 0 | 1 | 20 | 50.0 [35.2-64.8] | 51.2 |
| `in_passage_text` | 785 | 40 | 20 | 11 | 0 | 9 | 22.5 [12.3-37.5] | 22.5 |
| `listed_in_text` | 477 | 40 | 31 | 1 | 4 | 4 | 10.0 [4.0-23.1] | 15.0 |
| `verb_headword` | 29 | 29 (all) | 9 | 0 | 0 | 20 | 69.0 (census) | 69.0 |
| All linked | 48,596 | 449 | | | | | 2.2 (weighted) | 3.3 |

Weighted by each rule's stems, about 1,065 linked stems are wrong and 1,120 partly right:
**precision 97.8%** (strict) or **96.7%** (partly right counted half). The Wilson intervals of
the two small rules are wide, but both are clearly the weak spots.

Part B (30 per group; stems in the group, wrong): nouns with the article 7,766, 0; proper nouns
2,997, 0; Forms II-XII verbs 6,732, 0; plurals 6,166, 1 (*>uwliY*); verbal nouns 650, 1
(*$iqaAq* to *$uq~apN* 1299); participles 3,487, 2 (*jaA^n~* to the verb *jan~ahu* 26782,
*qaATiEap* to *qiToEapN* 35270); particles with a root 866, 4 (*kayof* three times, *qibal* to
*qibaAlu Al$~ibori* 35064).

The single wrong `headword` link is *bunaY~* (class 9); the single wrong `verb_form` link is
*yun*aruwn*, which QAC tags Form I passive (lemma *na*aro*), so it goes to *na*ara* "vow"
instead of Form IV "warn": a QAC tagging question, not the linker's. The six partly right
`headword` links all have a wrong passage first: *rab~* four times (class 1), *HaZ~* (the verb
*HaZ~a* 11062 before *HaZ~N* 11064) and *z~ayotuwn* (*zayotN* 48014 before *zayotuwnN* 48015;
class 8).
`participle_verb_form` is never wrong: it shows the verb passage where Lane explains the
participle, which is acceptable, though for 133 stems a noun passage exists that the fixes reach
(class 3 and 4).

## Problem classes in detail

### 1. Final shadda dropped (993 stems, 6 lemmas)

* **Cause.** `headword_form` line 274 drops a final shadda, then line 275 strips the case
  ending. The drop is needed for that strip to work at all, because Unicode NFD puts the shadda
  after the tanween (`rab~N` decomposes to *ra, b, tanween, shadda*), but it also makes *rabb*
  equal *rab*. The headword try then returns every passage with those letters, sorted by
  sequence, so the wrong one is shown first.
* **Affected.** *rab~* 975 (first passage *rabo* 35624, then *rabN* 35626, then the right
  *rab~N* 35627), *Hab~* 7 (*Habo* 9391 before *Hab~N* 9392), *man~* 6 (*mano* 31022 before
  *man~N* 31026), *Eam~* 2 (*Eama* 8473 first), *Sad~* 2 (*Sado* 12885), *>ab~* 1 (*A^abN* 2932
  before *A^ab~N* 2933).
* **Fix.** Compute a second form that keeps the final shadda (strip the case ending *before*
  the shadda: `re.sub("[\u064B-\u0650\u0652]+(\u0651)$", r"\1", s)`); when some hits of a
  headword try match that form, keep only those.
* **Measured.** 993 stems lose the wrong passages; no other link changes. **High** confidence.

### 2. `headword_letters` takes another word (946 stems, 146 lemmas; about 470 wrong)

* **Cause.** `link_words` lines 444-446: a passage whose headword has the lemma's letters,
  whatever the vowels, before any look at the passage texts (`in_passage_text` comes last, line
  457). The rule was meant for Perseus's missing or wrong vowels, but in half the sample the
  vowels are those of a different word. The second letters try is gated by `long_a_ok`
  (class 11), which treats a letter with a kasra, a damma or a sukun as "unvowelled" because it
  only looks for a fatha and `headword_form` has already removed the sukun (line 263). Of the 946
  stems, 594 match on the bare letters try and 352 on the loose long-a try.
* **Affected** (20 of 40 sampled wrong; 15 another word, 5 when another passage names the word):
  *qiya`map* 70 to *qiymapN* 35450 "price" (the qwm entry has no passage on the Resurrection);
  *hudFY* 85 to *hadoYN* 25010 (a sacrificial animal) while 25011 *huwa EalaY hudFY* has the
  exact word; *>uwliY* 45 to *A^uwlaY* 4516 and *A^aw~alu* 4521 while *A^uwluw* 4515 gives the
  form; *m~agofirap* 28 to *migofarapN* 23410 (a mail cap) while the verb passage *gafarahu* 23380
  gives it as the verbal noun; *laHom* 12 to *laH~aAmN* 29497 (butcher); *naxol* 11 to *nuxaAlN*
  33070 (bran); *firaAr* to *furaArN* 20711 while *far~a* 20698 gives it; *waHoY* 6 to
  *waHiY~N* 44204 (hasty); *$afa`Eap* 13 to three *$afaEN*-type passages (1236-1238) while the
  verb passage *$afaEahu* 1231 gives it.
* **Fix.** Accept a letters match only when no letter carries a different mark on both sides
  (one side may leave a vowel out; neither may write another), with the unwritten sukun of a long
  vowel letter (ya after kasra, waw after damma) counted as a mark; and fix `long_a_ok` (class
  11). Sketch:

  ```python
  def compatible(la_marked, head_marked):      # both from headword_form with sukun kept
      a, b = groups(collapse_long_a(la_marked)), groups(collapse_long_a(head_marked))
      a, b = implicit_sukun(a), implicit_sukun(b)  # ya after kasra, waw after damma
      return [c for c, _ in a] == [c for c, _ in b] and \
          all(not x or not y or set(x) == set(y) for (_, x), (_, y) in zip(a, b))
  ```
* **Measured.** Alone: 677 stems change (620 to other passages, 57 keep the passage under
  another rule). In the bundle, with the spelling fixes of classes 3-4 that give many of these
  words an exact match, the 946 stems become 249 `headword`, 369 `in_passage_text`, 159 whole
  entry, 1 `listed_in_text`, and 168 stay `headword_letters` (6 others join them: 174). Examples:
  *hudFY* 85 to 25011 *huwa EalaY hudF...*, *>uwliY* 45 to *A^uwluw* 4515, *m~agofirap* 28 to
  *gafarahu* 23380, *firaAr* 4 to *far~a* 20698, *qiya`map* 70, *naxol* 11, *waHoY* 6 to the
  whole entry. In the bundle sample every letters link that was wrong became right, acceptable
  or the whole entry; the 174 left are mostly right (*<ila`h* 147, *>amiyn* 14, Perseus typos).
  **High.**

### 3. Uthmani spellings not normalised (738 stems, 116 lemmas)

Four separate rules, each measured alone:

| Sub-class | Cause (`headword_form`) | Stems / lemmas changed | Examples (before, after) |
|---|---|---|---|
| Madda as the Quran's long-vowel sign | Line 262 turns every alif madda into hamza + fatha + alif. In the middle of a word before a hamza or a doubled letter it only marks length (*samaA^'*, *daA^b~ap*). 1,554 stems carry such a madda; most are verbs that link by form anyway | 226 / 45 | *A^baA'* 64: none, then listed in *A^abN* 3051; *TaA^}ifap* 24: none, then *TaAy^ifapN* 15555; *daA^b~ap* 18: none, then *daAb~apN* 18412; *qaA^}im* 17: verb *qaAma*, then *qaAy^imN* 35458; *jaA^n~* 7: verb *jan~ahu* 26782, then *jaAn~N* 26807 |
| Alif maqsura for ya | Not handled. Perseus writes final *-iY~* where QAC has *-iy~* | 198 / 45 | *Earabiy~* 11, *Ealiy~* 11, *naSoraAniy~* 15: none, then *EarabiY~N* 6441, *EaliY~N* 8444, *naSoraAniY~N* 31989; *>unvaY`* 24: none, then *A^unovay* 4314; *hadoy* 7: *hidoyapN*, then *hadoYN* 25010 |
| Tanween before a final alif or alif maqsura | Not handled. Lane writes *hudFY*, *maA^owFY*, *EaSFA*; QAC's adverb lemma *>abadFA* | 194 / 21 | *ma>owaY`* 22, *mawolaY`* 18, *EaSaA2* 10: right passage under the "letters only" label, then exact; *>abadFA* 28: `in_passage_text`, then `headword` *A^abadN* 2941; *muntahaY`* 3: Form VIII verb, then *munotahFY* 33380 |
| Vowel on a wasl alif | Not handled. Lane writes *AisomN*, *AibonN*; QAC *{som*, *{bon* | 120 / 5 | *{bon* 63, *{som* 39: label "letters only", then exact; *{Toma>an~a* 9 (QAC Form XII): none, then *AiTomaA^an~a* 15352 (itype `Q. Q. 4`) |

* **Fix.** In `headword_form`, before line 262: a non-initial alif madda followed by a hamza or
  a doubled letter becomes a plain alif; after the doubled-first-letter step: tanween before a
  final alif or alif maqsura becomes fatha, and for a QAC lemma ending in `FA` also try the form
  without the ending; an initial bare alif loses its vowel when no hamza mark follows; alif
  maqsura compares equal to ya.
* **Related, not a linking error.** Perseus `A_` is Lane's kasra alif, used both for *hamzat
  al-qat'* (*A_ilaAhN*) and for the wasl alif of Forms VII-X (956 verb passage headwords begin
  `A_i`, such as *A_isota$oba3a*). `05_lane_import.py` writes it as alif with hamza below, so
  those headwords display with a hamza they do not have. This is the question parked in Phase 1;
  the data answer is "both", so 05 should write a kasra alif (plain alif + kasra) and leave the
  hamza to the reader.
* **Measured.** Alone, 738 stems change: 542 to other passages (madda 225, maqsura 198,
  tanween 108, wasl 11) and 196 only lose a weak label. The tanween rule alone also moves
  *bunaY~* 80 (a side effect: 80 of its 108 passage changes); the shadda fix (class 1) undoes
  that in the bundle, where *bunaY~* keeps 18007. Of the sampled lemmas afterwards: madda 17 R,
  2 P, 1 W (*kaA^f~ap* 5, from the whole entry to the phrase passage *naAqapN kaAf~apN* 28453);
  maqsura 16 R, 3 P, 1 A; tanween and wasl all R or A. **High.**

### 4. Hamza (226 stems, 47 lemmas)

* **Cause.** (a) `headword_form` line 275 strips final vowel marks, but in NFD a vowel on a
  hamza seat comes *before* the hamza mark (U+0654 sorts after the vowels), so *nabaA^N* keeps
  its case ending and never equals QAC *naba>*. (b) Uthmani writes some hamzas on a tatweel
  (kursi, QAC `_#`): line 261 deletes the tatweel and its marks fall onto the previous letter.
  (c) Uthmani and Lane put some hamzas on different seats (*ra'uwf*, *raw^uwfN*).
* **Affected.** *mala>* 30, *naba>* 29: right passage under the "letters only" label;
  *say~i_#aAt* 36: none (*say~iy^apN* 41483); *ra'uwf* 11: none (*raw^uwfN* 35556); *ma_#aAb* 9:
  none (*maA=bN* 4479); *r~u'oyaA* 7: none (*ruw^oyaA* 35599); *$aAni}*, *baAri}*, *xaAsi}*,
  *mut~aki_#iyn* 8: the verb passage instead of their noun passages.
* **Fix.** At the start of `headword_form`: a tatweel carrying a hamza becomes a bare hamza with
  its vowel, and alif/waw/ya + hamza mark becomes a bare hamza, on both sides (vowels are kept,
  so seats are the only thing lost). The NFD case-ending problem then disappears too; on its own
  it is fixed by stripping the ending across the hamza mark
  (`re.sub("[\u064B-\u0650\u0652]+([\u0654\u0655])$", r"\1", s)`), which changes 86 stems.
* **Measured.** The seat fix alone changes 226 stems (155 to other passages, 71 label only);
  the ending-across-hamza fix alone 86 (12 passage, 74 label). Examples: *say~i_#aAt* 36 to
  41483, *ra'uwf* 11 to 35556, *ma_#aAb* 9 to *maA=bN* 4479, *r~u'oyaA* 7 to 35599,
  *mut~aki_#iyn* 8 from *Ait~akaA^a* 43961 to *mut~akiy^N* 43963, *xaTiy^_#ap* 8 to
  *xaTiyoy^apN* 45766. Alone, two lemmas get worse (*>amiyn* 14 and *>akol* 4 reach a loose
  long-a match); fixes 6 and 11 block those in the bundle, where they keep their old (right)
  links.
  An earlier variant that read every kursi as a ya seat was worse (the kursi after a fatha is an
  alif seat: *xaTa_#*) and was dropped. **High.**

### 5. `in_passage_text` lands on an unrelated passage (785 stems, 138 lemmas; about 177 wrong)

* **Cause.** `link_words` line 457: the last resort takes the passage that mentions the word most
  (after "pl." first), whatever the mention says. When Lane's entry lacks the word's own passage,
  common in the posthumous letters, the most-mentioning passage is often about something else.
* **Affected.** *kayof* 83 to the Form II passage *kay~afotuhu* 28559 "I gave it a shape" (the
  kyf entry has 4 passages, none on the particle); *maA^'* 63 to *A^amaAha* 31076 "he reached
  water" (the mwh entry has 2 passages, *maw~aha* and *A^amaAha*). 9 of 40 sampled are wrong,
  all of them *kayof* (6) and *maA^'* (3); 11 acceptable (the verb passage that gives the word
  as its verbal noun), 20 right.
* **Fix (not measured).** Take a mention only with a defining cue before it ("pl.", "inf. n.",
  "n. un.", "fem.", "dual", "coll.") or in the passage headed by the root's Form I verb; otherwise
  link the whole entry, which the app already labels honestly. The bundle's other fixes move
  369 letters stems into this rule; in the bundle sample those are right or acceptable, so the
  cue filter should be measured on the old 785 only.
  **Medium.**

### 6. Noun and verb passages confused (68 stems, 15 lemmas)

* **Cause.** `headword_form` strips the final vowel, so a verb headword (*A^awolaY*, Form IV) and
  a noun lemma (*>awolaY`*, "more worthy") can be equal. Line 426: `verb_headword` accepts any
  passage with the verb's form; line 432: the second headword try accepts any passage, including
  numbered verb passages.
* **Affected.** *>aHal~a* (Form IV, "made lawful") 20: `verb_headword` to *A^aHal~u* 11444, an
  adjective (all 20 of the 29 `verb_headword` stems that are wrong). *>awolaY`* 11 to *A^awolaY*
  44482 (Form IV verb), while *fulaAnN A^awolaY bika*aA* 44489 has the word; *<ixoraAj* 6 to the
  Form XI passage *A_ixoraAoj~a* 45018; *sanaA* 1 to the verb *sanaA* 41341. Others reach a verb
  passage that does give them: *qawiY~* 11 (*qawiYa* 35468), *ra$ad* 5, *>aHokam* 2,
  *>aqodamuwn* 1, *>axofaY* 1, *harab* 1, labelled `headword` as if Lane headed them.
* **Fix.** A passage is "headed by a noun" when its first Perseus headword ends in tanween, a
  diptote's *-u*, or starts with *Al*. `verb_headword` skips such passages; for non-verbs the
  second and fifth headword tries accept a numbered passage only when it is headed by a noun
  (Lane heads some form passages by the verbal noun: *tabodiylN*, *jihaAdN*).
* **Measured.** The `verb_headword` guard alone changes 20 stems: *>aHal~a* goes to *HAl~hu*
  11421 (itype 3), whose text has *A^aHal~a All~`hu AlbayoEa* "[Kur ii. 276]" (R). The noun guard
  alone changes 48 stems, 31 to other passages (*>awolaY`* 11 to 44489, R; *<ixoraAj* 6 to the
  Form IV passage *Axrjhu* 45012, A; *sanaA* 1 to *sanFA* 41347, R) and 17 to the same verb
  passage under `in_passage_text` (A, now honestly labelled). Alone, the guard sent *ra$ad*,
  *harab* and *sanaA* to loose long-a matches, which fix 11 blocks in the bundle. **High.**

### 7. Lane articles under a wrong key (96 + about 80 stems)

* **Cause (a), three key strings.** `lane_key` line 138 turns the apostrophe into `A^` but keeps
  the alif before it, so the key `mrA'` becomes `mrAA^` and never matches. The source keys the
  dwr article as `dwrd` and the Hwj article as `HaAja`, with the same Buckwalter in `root_ar`.
  The QAC roots then fall to `weak_variant` and link to the wrong entries: dwr to dyr (1795, a
  monastery), mrA to mrY (3295, to stroke an udder), Hwj to Hyj (1044). `weak_variant` is tried
  before `bare_root_passage`, which would have found passages headed by these roots.
* **Affected (a).** dwr 55 stems (*daAr* 48, *daA^}irap* 3, verbs), mrA 38 (*{mora>at* 26,
  *{mori}* 5, *maro'* 4, *{mora>* 1), Hwj 3 (*HaAjap*). They show the wrong entry as "the full
  entry".
* **Cause (b), entries keyed with another root.** A scan of the entries whose Form I passage
  headword does not start with the key's letters (2,170 sound and doubled keys checked, 25
  mismatches) finds 14 real misfilings in the source: 1645 `dbx` (holds dbx's 2 passages and the
  dbr article), 2417 `Hd` (jHd), 2552 `Hhz` (jhz), 3405 `nxt` (nHt), 3450 `nsH` (n$H), 3459 `nSb`
  (nSt), 3467 `nDH` (nDx), 3500 `tfH` (nfH), 3837 `fm$` (qm$), 4169 `rqs` (rq$), 4294 `sHf`
  (sjf), 4992 `xbv` (xbt and xbv merged), 5227 `rEf` (zEf), and 3698 `nAm` (nwm). The other 11
  mismatches are Perseus headword typos or entries headed by a verbal noun. QAC roots of these
  articles get no exact link and fall to `bare_root_passage` (dbr 44 stems, jHd 12, nwm 9, jhz 4,
  nHt 4, xbt 3, nSt 2, nDx 1, nfH 1: 80 stems), which links only the one passage headed by the
  bare root: *mudobir* 8, *yatadab~aru* 4, *manaAm* 4 and others get the whole entry or the
  wrong passage. (872 `Hrb` also holds the Hrv article; its bare-root link is right.)
* **Fix.** `lane_key`: `re.sub("A?'", "A^", key)` first; an override table in `data/overrides`
  for the two misfiled key strings and their Arabic letters (`dwrd` to dwr, `HaAja` to Hwj), and
  one by entry id for the 14 entries (better: report them to the 05 import, which should give
  each entry its root). The linker's root-letter check then passes once the Arabic letters are
  overridden too.
* **Measured.** Keys alone: 59 stems change: *daAr* 48 to *daArN* 19920, *maro'* 4 to *maro'N*
  29970, *HaAjap* 3 to *HaAjapN* 12149, *{mora>* 1 to *A@moraA^N* 29975, two dwr verbs to their
  form passages (all R); *day~aAr* 1 gets worse (Lane gives it under dyr; now the mention in
  *dayorN* 19922). *{mora>at* 26 stays whole entry, now of the right entry (3130 has no passage
  heading it). Entry ids alone: 50 stems (19 lemmas) change, 45 better (*mudobir* 8 to 18467,
  *manaAm* 4 to *manaAmN* 33408, *>adobara* 4 to *Adbr* 18437, *daAbir* 4 to *daAbirN* 18461,
  *nawom* 3 and *naA^}imuwn* 2 to the nwm passages, *jahaAz* 2 to 26984, *>axobatu* 2 to
  *Axbt* 44565), 5 the same (*yudab~iru* 4 and *mudab~ira`t* 1 still get dbx's *db~x* 18432
  first, then *db~r* 18435: the merged entry needs splitting, not a key). Linking both the
  weak-variant entry and the root's own passages (a general safety net) adds 52 better and none
  worse. **High.**

### 8. A noun's passages ranked by sequence (1,045 stems, 13 lemmas)

* **Cause.** The headword tries (lines 426-446) return every passage whose headword form equals
  the lemma, in sequence order. Because `headword_form` drops the final vowel and shadda, that
  set can hold a particle, an unnumbered Form I passage, or (through `singulars()`, line 336) the
  singular of a word in *-uwn* that is not a plural; whichever comes first in Lane is shown
  first.
* **Affected.** *rab~* 975 (class 1); *n~aEam* 33 (*naEamo* "yes" 33247 before *naEamN* "cattle"
  33248); *HaZ~* 7 (*HaZ~a* 11062 before *HaZ~N* 11064); *z~ayotuwn* 5 (*zayotN* "oil" 48014
  before *zayotuwnN* 48015); *Har~* 3 (*Har~a* 10096 before *Har~N* 10103); *Hajar* 2 (*Hajara*
  9718 before *HajarN* 9727); *Eam~* 2; *gisoliyn* 1 (*gisolN* 23119 before *Algisoliynu* 23126);
  *Eadas* 1; *Ei$oruwn* 1. `singulars()` fires on 1,339 stems and decides 719 links, rightly for
  *ka`firuwn* 129, *Ea`lamiyn* 73, *S~a`liHa`t* 62, *xa`siriyn* 32, *>ajomaEiyn* 26,
  *Zuluma`t* 23; on words QAC does not mark plural it fires on 103 stems, and only for
  *z~ayotuwn* and *gisoliyn* does it put a wrong passage first (*sawo'a`t* and *>aEojamiyn* are
  plurals QAC does not mark, and right).
* **Fix.** For non-verbs sort the hits by (entry, the lemma's exact form not among the
  passage's headwords, passage not headed by a noun, sequence). Restricting `singulars()` to
  stems with a plural feature, the first idea, would also drop right links; ranking is enough.
* **Measured.** Alone 1,045 stems change order only. In the bundle 53 stems go from P to R
  (*n~aEam* 33, *HaZ~* 7, *z~ayotuwn* 5, *Har~* 3, *Hajar* 2, *Eadas* 1, *Ei$oruwn* 1,
  *gisoliyn* 1), and *Hay~* 24 and *Eam~* 2 get their noun passage first; none worse. *>ajal* 52
  keeps the particle *A^ajalN* 3245 first: both passages are headed by a noun-like form, and only
  QAC's POS could separate them. **High.**

### 9. QAC lemma conventions (74 stems)

QAC gives "sons" (*banii*, *baniin*) the lemma *bunaY~*, which is also the diminutive "my little
son": 74 of its 80 stems carry the plural feature MP. All 80 go to *bunaY~N* 18007, the
diminutive; for the 74 the right passage is *AibonN* 18014. Fix: a small mapping, lemma
*bunaY~* with MP to *{bon*. Also seen: *>uwliY* (QAC's lemma is the oblique case of *>uwluw*,
45 stems; fixed by class 2) and *yun*aruwn* (class "Precision per rule"). **High.**

### 10. `listed_in_text` homographs (477 stems, 155 lemmas; about 48 wrong, 48 partly)

* **Cause.** Line 433: a noun passage whose text lists the exact form after "pl." (or dual, fem.,
  n. un., coll.) wins before the verb form, for every noun, plural or not.
* **Affected.** *$iqaAq* 7 (Form III verbal noun "discord") to *$uq~apN* 1299, listed there as
  the plural of *shuqqa*, though the Form III passage 1289 is next; *>asofaAr* (journeys) to
  *siforN* 40224 (book); *manuwn* (fate) to *mano* 31022; *kufuwr* (unbelief) to *kaforN*
  27976. Partly: *Euquwd* to *EaqodN* and *EiqodN* (necklace); *SuHuf* to *SiHaAfN* first.
  120 listed stems are on words QAC does not mark plural or dual (many legitimate: *wa`Hidap* 31
  after "fem.", *<iHodaY* 11).
* **Fix (not measured).** For verbal nouns and participles, try the form passage before a
  listed homograph unless QAC marks the word plural or dual. **Medium.**

### 11. `long_a_ok` does not do what its docstring says (44 wrong stems, plus class 2)

* **Cause.** Lines 289-310. Forward: a long a the Quran writes is forgiven when Lane's letter has
  no *fatha*, so a kasra, a damma, or a sukun that line 263 already removed all pass
  (*qiya`map* to *qiymapN*, *qaATiEap* to *qiToEapN* 35270); this gates the 352 loose letters
  stems of class 2. Reverse: a long a only Lane writes is not checked at all. The loose
  `headword` try links 2,750 stems this way; 2,699 are *Allah*, which Lane writes with a small
  alif.
* **Affected (reverse).** Of the other 51 stems (13 lemmas), 44 in 7 lemmas are wrong:
  *$ajarap* 19 to *$ajaArapN* 285; *xaTiy^_#ap* 8 to *xaATiy^apN* 45769; *jaram* 5 to *jaraAmN*
  25947 (while *laA jarama* 25942 has it); *Ealaqap* 5 to *EalaAqapN* 8311; *qibal* 4 to *qibaAlu
  Al$~ibori* 35064; *>amanap* 2 to *A^amaAnapN* 4267; *malok* 1 to the Form III passage *maAlka
  A^um~ahu* 30997.
* **Fix.** Compare with the sukun kept and implied on long vowel letters; forgive a Lane-only
  long a only when Lane writes it as a small alif (`` ` `` in `headword_bw`). *Allah* keeps its
  link.
* **Measured.** Alone 256 stems change (252 to other passages); of 30 sampled lemmas 20 better,
  6 the same, 4 worse (9 stems: *mawa`liy*, *mawa`liY*, *xaTa_#*, *haniy^_#*; the last two are
  fixed by class 4 in the bundle). In the bundle: *$ajarap* to *$ajarN* 276, *jaram* to 25942,
  *Ealaqap* to *EalaqN* 8296, *qibal* to 35060 *laqiytuhu qibal...*, *malok* to *malakahu*
  30995, *xaTiy^_#ap* to 45766. **High.**

### 12. Cross-references to the wrong passage (174 references)

* **Cause.** `find_refs` line 517 compares the cited word with `headword_form`, which strips the
  final vowel and shadda, so a noun and its verb are equal; line 519 then picks the passage
  nearest in sequence.
* **Affected.** 1,576 stored "see X" references had several candidate passages; in 1,328 a
  stored target has X's own Buckwalter, in 174 none does while another candidate does, in 74 no
  candidate has it exactly. Examples: 9498 "see *HabiqN*" goes to the verb *Habaqa* 9497, not
  *HabiqN* 9500; 2951 "see *A^abada*" to the noun *A^abadN* 2941, not the verb 2937; 5776 "see
  *EatabN*" to the verb *Eataba Ealayohi* 5773, not *EatabN* 5783.
* **Fix.** Sort the candidates by (other entry, Buckwalter headword differs from the cited word,
  distance).
* **Measured.** Alone 162 citing passages get a new target (147 `word`, 15 `word_art`). With the
  whole bundle, 1,499 go to a passage with the cited Buckwalter and 3 do not while another
  candidate does; 26,997 references are stored (26,954 before), the gain coming from the
  spelling fixes (for example 22856 "see *garabN*" gains *garabN* 22863 besides *garaba* 22855).
  **High.**

Unresolved references (not a single class: most need Lane's print to judge), each counted under
the first cause that applies, in the order `find_refs` tries them:

| Cause | `word` | `word_art` |
|---|---:|---:|
| The "art." key is not a Lane key | - | 13 |
| X is a phrase of several words | 339 | 94 |
| Only the citing passage has X as headword | 59 | 3 |
| Found under this review's spelling fixes | 18 | 5 |
| A headword with the same letters, other vowels | 581 | 28 |
| X named in another passage's text, not as a headword | 651 | 31 |
| X is a headword only in another entry, and Lane did not write "in art." | 2,499 | - |
| X not found in Lane at all | 666 | 12 |
| Total | 4,813 | 186 |

Of the 2,499 "another entry" references, 7 are in an entry under the same key and 94 in the
adjacent entry; the rest are the cited word's own article elsewhere in Lane. A global lookup
(when exactly one passage in all of Lane has X as headword) could resolve some of them; its
precision is unknown, so it is listed under "Could not check".

### 13. Two Lane entries under one key (295 stems, 11 lemmas)

* **Cause.** `link` links every entry under the first key found (line 213) and `link_words`
  searches all their passages. 41 roots have two entries.
* **Affected.** *kita`b* 260: *kitaAbN* 27443 (main ktb entry 2614, 24 passages), then *kitaAbN*
  28328, the only passage of a second "ktb" entry 2790, which opens "(same as #) The ceremony";
  *makara* 22 (mkr 3213 and the pointer *makara bihi* in 3326); *l~aj~u* 2, *yuHaA^d~u* 2,
  *HaA^d~a* 2, *nuSibato* 2 and three more stems.
* **Fix (not measured).** When hits come from several entries, keep those of the entry with the
  most passages (Lane's main article). The right passage is already first, so the sample judged
  *kita`b* R; the gain is a cleaner screen, not precision. **Low.**

### Source gaps (not code)

The whole-entry stems (1,240, 299 lemmas) are mostly words Lane's Perseus text has no passage
for. Lane finished the lexicon only to the letter qaf; kaf to ya were edited from his notes and
are thin. Of the 1,240, 982 have no exact form in the entry under any normalisation: verbs whose
form passage does not exist (*naz~ala* 62, nzl has Forms 1, 3, 4, 6, 10 only; *kal~ama* 20;
*m~at~aEo* 18; *yatafak~aru* 17; *laEana* 23, whose entry has two passages, the first a noun)
and nouns (*nisaA^'* 59, *yatiym* 23, *madiynap* 14, *miA}ap* 10, *'aAlaA^'* 34). Six roots are
ambiguous and not linked (mTw, mlw, msw, ndw, qSw, qsw: 77 stems; *naAdaY`* 44 of ndw is among
the 300 most frequent lemmas) and 14 QAC roots have no Lane entry (55 stems; jHm 26, nzg 6, wjl
5, hTE 3). The whole-entry fallback is the right answer here; the report should list these
lemmas so they are not mistaken for linker misses.

## The fixes together

The bundle is classes 1, 2, 3, 4, 6, 7, 8, 11 and 12, plus a safety net for root links (link
both the weak-variant entry and the root's own passages). Left out: a variant of class 4 that
read every kursi as a ya seat, and trying `bare_root_passage` before `weak_variant`; both
measured worse. On the second scratch copy the patched `run()` passes all of 07's checks and
writes 49,781 word rows, the same as its in-memory run. Stems by rule:

| Rule | v1.5 | Bundle |
|---|---:|---:|
| `headword` | 26,226 | 26,918 |
| `verb_form` | 18,961 | 18,979 |
| `in_passage_text` | 785 | 1,238 |
| `participle_verb_form` | 1,172 | 1,045 |
| whole entry | 1,240 | 912 |
| `listed_in_text` | 477 | 552 |
| `headword_letters` | 946 | 174 |
| `verb_headword` | 29 | 18 |
| root not linked | 132 | 132 |

2,631 stems (329 lemmas) change: 2,326 (298 lemmas) get other passages, 305 (31 lemmas) only
another rule name. The largest moves: same rule with fewer passages 1,001 (mostly *rab~*),
letters to `in_passage_text` 369, whole entry to `headword` 341, letters to `headword` 249,
letters to whole entry 159, `participle_verb_form` to `headword` 133, whole entry to
`listed_in_text` 83.

A sample of 70 lemmas, drawn with seed 20261215 with probability proportional to their changed
stems, covers 1,932 of them:

| | R | A | P | W | whole entry |
|---|---:|---:|---:|---:|---:|
| Before (stems) | 202 | 66 | 1,046 | 377 | 241 |
| After (stems) | 1,702 | 30 | 87 | 0 | 113 |

1,653 sampled stems get better, 274 stay as good (207 of them were right but labelled "letters
only" or "mentioned here"), 5 get worse: *mansak* 4 (A to the whole entry; its letters match
was the phrase *manaAsiku AlHaj~i*) and *mawa`qiE* 1 (P to whole entry). Judged apart: the key
fixes (class 7: 58 better, 1 worse; 45 better, 5 the same) and the ranking (class 8: 53
better). Outside every sample, found by looking at what the bundle made worse: *kaA^f~ap* 5
goes from whole entry to a wrong phrase passage, *kawovar* 1 from the al-kawthar passage to
*kaviyrN* (A), *mawa`liy* 1 and *mawa`liY* 2 lose their links. In all about 1,761 judged stems
get better, 279 stay as good and 15 get worse.

With about 500 wrong stems removed and about 10 added, and 328 more stems linked, the estimated
precision of word links rises from 97.8% to about **98.8%**. Partly right links fall from 2.3%
to somewhere between 0.4% and 1%: the before/after sample had no unsampled P lemmas, and some
remain (*{bon* 63 with its phrase passage, *>ajal* 52 with the particle first).

## Root links

v1.5 links 1,622 of the 1,642 QAC roots.

| Rule | Roots | Stems | Stems with a passage | After the bundle |
|---|---:|---:|---:|---|
| exact | 1,280 | 39,151 | 98% | 1,291 roots, 39,289 stems |
| lane_spelling | 321 | 10,360 | 97% | 322, 10,398 |
| weak_variant | 9 | 224 | 58% | 6, 128 (98% with a passage) |
| bare_root_passage | 12 | 101 | 65% | 3, 21 |

The nine weak-variant links: dwr to dyr (55 stems, wrong, class 7), mrA to mrY (38, wrong), Hwj
to Hyj (3, wrong); ydy to yd (*yad* 120, right), Amw to Am (*>amap* 2), dsw to ds, kdy to kd,
tyh to twh (right: Lane files *taAha* there), nAy to nA^ (*na_#aA* 3, no passage). The twelve
bare-root passages: ten are entries filed under another key (class 7: dbr in 1645 dbx, jHd in
2417, jhz in 2552, nHt in 3405, nSt in 3459, nDx in 3465/3467, nfH in 3500, nwm in 3698, xbt in
4992, and Hrv in 872 Hrb), plus $Am (in $m 139 / $ym 203) and hAt (in hyt 2309). Roots with at
least 8 stems and half of them without a passage are either class 7 or source gaps (Abw, nsw,
Alw, Anv, lEn, Twf, ytm, mdn and others above).

## Rule order and helpers, on the whole dataset

| Helper | Fires on | Decides the link for | Comment |
|---|---:|---:|---|
| `singulars()` | 1,339 stems, 359 lemmas | 719 | Class 8 for 6 stems |
| `manqus()` | 105 stems, 31 lemmas | 33 (*A^tiy* 9, *EaAliy* 4, *daAEiY* 4) | Right in all cases looked at |
| `broken_plural()` | 15 stems, 3 lemmas (*rawa`siY*, *fuj~aAr*, *Huk~aAm*) | 14 | QAC gives most broken-plural participles the singular lemma (*saAjid*); the patterns it lacks (*>afoEilap*, *fiEaAl*, *fuEuwl*, *fuEalaA'*) occur among participles and verbal nouns only as verbal nouns (*HisaAb*, *quEuwd*), which are not plurals |
| `long_a_ok()` | 2,750 headword stems (2,699 *Allah*) and 352 letters stems | all of them | Class 11 |
| `first_verb_passage()` | 275 verb stems | 275 (271 *ra>aY*) | Right |
| `PLURAL_CUE` | 10,256 of 524,512 words in passage text (2.0%) | 477 listed links | Class 10 |

Rule-order effects found: `headword_letters` before the passage that names the word (class 2);
the second headword try before `participle_verb_form` lets nouns reach verb passages (class 6);
`listed_in_text` before the verb form for verbal nouns (class 10); `weak_variant` before
`bare_root_passage` (class 7). In the other direction, `participle_verb_form` comes before
`headword_letters`, and for 228 participle stems a letters try would also have hit; those hits
are mostly other words, so that order is right.

## The 300 most frequent lemmas

They cover 32,859 of the 49,968 stems (66%). 26 are flagged in v1.5 (a weak rule, several
passages, or no passage):

* Several passages: *rab~* 975 (class 1), *kita`b* 260 (class 13), *nahaAr* 57 (32791 and the
  phrase 32794), *>ajal* 52 (the particle *A^ajalN* 3245 first, then *A^ajalN* "term" 3246: P),
  *saAEap* 48 (41607 and a phrase), *m~ay~it* 38 (30655, 30656), *n~aEam* 33 (class 8), *{bon*
  63 (*AibonN* 18014 and the phrase *Aibonu All~ayoli* 18015), *>uwliY* 45.
* Letters only: *<ila`h* 147 (*A_ilhN* 4105, the right passage: Perseus dropped the small alif),
  *hudFY* 85, *qiya`map* 70, *{som* 39, *mala>* 30 and the above.
* Mentioned in text: *kayof* 83 and *maA^'* 63 (wrong, class 5), *>aSoHa`b* 78 and *n~abiY~* 75
  (right: *SaAHibN* 12765 lists the plural; *nabiYo'N* 31141 discusses *nabiY~*), *quw~ap* 30
  (*qawiYa* 35468, acceptable).
* No passage: *A^baA'* 64, *naz~ala* 62, *nisaA^'* 59, *daAr* 48, *naAdaY`* 44, *say~i_#aAt* 36,
  *'aAlaA^'* 34.

After the bundle 20 remain flagged (7 several passages, 1 letters only, 7 mentioned, 5 no
passage). *rab~*, *A^baA'*, *daAr*, *{som*, *say~i_#aAt* and *mala>* are no longer flagged;
*hudFY* and *>uwliY* now go to the right passage but under a flagged rule; *kayof*, *maA^'*,
*nisaA^'*, *naz~ala*, *naAdaY`*, *'aAlaA^'* are source gaps or class 5; *qiya`map* goes to the
whole entry (Lane's qwm has no passage on it); *>ajal* still shows the particle first, which no
spelling rule can separate (QAC's POS could: a particle passage for a noun lemma is never right).

## Consistency

Stems with the same lemma and the same features link to the same passages, without exception:
`link_words` uses only the root, POS, features and lemma, and QAC never gives one lemma two
roots. No lemma's stems link to different passage sets for any reason.

## Tests

The 41 tests cover one case per rule and the v1.3-v1.5 additions. Untested, and each of them
broken in the data:

1. A case ending after a hamza seat (*naba>* vs *nabaA^N*), and the kursi hamza.
2. The madda sign before a hamza or doubled letter (*samaA^'*, *daA^b~ap*).
3. Tanween before a final alif or alif maqsura (*hudFY*, *>abadFA*); final *-iY~* for *-iy~*.
4. A vowel on a wasl alif (*AisomN*).
5. Final shadda: *rab~* must not rank *rabo* first.
6. `verb_headword` must not take an adjective passage; a noun must not take a verb passage.
7. `long_a_ok` with a kasra, damma or sukun on Lane's letter, and with a full alif only Lane writes.
8. `headword_letters` must not take a headword vowelled differently; the passage that names the
   word must win.
9. `lane_key("mrA'")`.
10. `find_refs` with a noun and a verb passage of the same letters.
11. Ranking: a singular in *-uwn* (*z~ayotuwn*) and a noun beside a particle of the same
    letters (*n~aEam*) must get their own passage first.
12. Two entries under one key: which passages a word gets.

Proposed tests, in the style of `test_07_lane_links.py` (Arabic only as code points). All 15
were run: each fails on v1.5 and passes on the patched copy with the bundle. The patched
`Passage` carries two more headword sets (sukun kept, final shadda kept), which the helper fills
when they exist; adapt it to whatever shape the real fix takes.

```python
def passage(pid, entry, seq, itype, bw, ar):
    extra = {}
    if "marked" in t07.Passage.__dataclass_fields__:          # fields of the patched copy
        extra = dict(marked=t07.headwords(ar, keep_sukun=True),
                     heads_s=t07.headwords(ar, keep_final_shadda=True))
    return t07.Passage(pid, entry, seq, itype, t07.headwords(ar), t07.headwords(ar, True), bw, **extra)


def first(rows):
    """Passage ids in rank order."""
    return [r[2] for r in sorted(rows, key=lambda r: r[4])]


class ReviewCases(unittest.TestCase):
    """Cases from code/docs/lane-linking-review.md."""

    def test_case_ending_after_hamza_seat(self):              # naba> vs nabaA^N
        self.assertEqual(t07.headword_form(A("0646 064E 0628 064E 0623")),
                         t07.headword_form(A("0646 064E 0628 064E 0623 064C")))

    def test_kursi_hamza(self):                                # say~i_#ap vs say~iy^apN
        self.assertEqual(t07.headword_form(A("0633 064E 064A 0651 0650 0640 0654 064E 0629")),
                         t07.headword_form(A("0633 064E 064A 0651 0650 0626 064E 0629 064C")))

    def test_madda_sign_before_hamza_and_shadda(self):         # samaA^' / daA^b~ap
        self.assertEqual(t07.headword_form(A("0633 064E 0645 064E 0627 0653 0621")),
                         t07.headword_form(A("0633 064E 0645 064E 0627 0621 064C")))
        self.assertEqual(t07.headword_form(A("062F 064E 0627 0653 0628 0651 064E 0629")),
                         t07.headword_form(A("062F 064E 0627 0628 0651 064E 0629 064C")))
        self.assertEqual(t07.headword_form(A("0622 0645 064E 0646")), A("0621 064E 0627 0645 064E 0646"))

    def test_tanween_before_final_alif_maqsura(self):         # hudFY
        self.assertEqual(t07.headword_form(A("0647 064F 062F 064B 0649")),
                         t07.headword_form(A("0647 064F 062F 064E 0649")))

    def test_final_ya_written_alif_maqsura(self):             # Earabiy~ vs EarabiY~N
        self.assertEqual(t07.headword_form(A("0639 064E 0631 064E 0628 0650 064A 0651")),
                         t07.headword_form(A("0639 064E 0631 064E 0628 0650 0649 0651 064C")))

    def test_vowel_on_wasl_alif(self):                         # {som vs AisomN
        self.assertEqual(t07.headword_form(A("0671 0633 0652 0645")),
                         t07.headword_form(A("0627 0650 0633 0652 0645 064C")))

    def test_final_shadda_ranks_rabb_first(self):
        rabo = passage(1, 9, 8, "", "rabo", A("0631 064E 0628 0652"))
        rabb = passage(2, 9, 11, "", "rab~N", A("0631 064E 0628 0651 064C"))
        st = t07.Stem("1:2:3", 1, "N", ["STEM", "POS:N"], "rab~", A("0631 064E 0628 0651"), "rbb")
        rows, _, _ = t07.link_words([st], {"rbb": [(9, None)]}, {9: [rabo, rabb]}, {})
        self.assertEqual(first(rows), [2])

    def test_verb_headword_is_not_an_adjective(self):          # >aHal~a vs A^aHal~u
        adj = passage(1, 9, 26, "", "A^aHal~u", A("0623 064E 062D 064E 0644 0651 064F"))
        st = t07.Stem("2:275:1", 1, "V", ["STEM", "POS:V", "PERF", "(IV)"], ">aHal~a",
                      A("0623 064E 062D 064E 0644 0651 064E"), "Hll")
        rows, _, _ = t07.link_words([st], {"Hll": [(9, None)]}, {9: [adj]}, {})
        self.assertEqual(rows, [])

    def test_noun_is_not_a_form_iv_verb(self):                 # >awolaY` vs A^awolaY (Form 4)
        verb = passage(1, 9, 4, "4", "A^awolaY", A("0623 064E 0648 0652 0644 064E 0649"))
        st = t07.Stem("3:68:2", 1, "N", ["STEM", "POS:N"], ">awolaY`",
                      A("0623 064E 0648 0652 0644 064E 0649 0670"), "wly")
        rows, _, _ = t07.link_words([st], {"wly": [(9, None)]}, {9: [verb]}, {})
        self.assertNotIn(1, [r[2] for r in rows])

    def test_letters_with_other_vowels_are_another_word(self):  # hudFY vs hadoYN; text names hudFY
        hady = passage(1, 9, 5, "", "hadoYN", A("0647 064E 062F 0652 0649 064C"))
        other = passage(2, 9, 6, "", "x", A("0647 064F 0648 064E"))
        body = {2: 'he is rightly directed: <span class="ar" data-bw="hudFY">'
                   + A("0647 064F 062F 064B 0649") + '</span>'}
        st = t07.Stem("2:2:5", 1, "N", ["STEM", "POS:N"], "hudFY", A("0647 064F 062F 064B 0649"), "hdy")
        rows, _, _ = t07.link_words([st], {"hdy": [(9, None)]}, {9: [hady, other]}, body)
        self.assertEqual(first(rows), [2])

    def test_long_a_is_not_forgiven_against_a_kasra(self):    # qiya`map vs qiymapN
        qiyma = passage(1, 9, 13, "", "qiymapN", A("0642 0650 064A 0645 064E 0629 064C"))
        st = t07.Stem("2:85:40", 1, "N", ["STEM", "POS:N"], "qiya`map",
                      A("0642 0650 064A 064E 0670 0645 064E 0629"), "qwm")
        rows, _, _ = t07.link_words([st], {"qwm": [(9, None)]}, {9: [qiyma]}, {})
        self.assertEqual(rows, [])

    def test_lane_key_apostrophe_after_alif(self):
        self.assertEqual(t07.lane_key("mrA'"), "mrA^")

    def test_see_noun_goes_to_noun_passage(self):              # "see EatabN"
        verb = passage(1, 9, 1, "1", "Eataba", A("0639 064E 062A 064E 0628 064E"))
        cite = passage(2, 9, 4, "", "x", "")
        noun = passage(3, 9, 11, "", "EatabN", A("0639 064E 062A 064E 0628 064C"))
        bodies = {2: 'see <span class="ar" data-bw="EatabN">' + A("0639 064E 062A 064E 0628 064C") + '</span>'}
        rows, _ = t07.find_refs({9: [verb, cite, noun]}, bodies, {})
        self.assertEqual([(r[0], r[1]) for r in rows], [(2, 3)])

    def test_singular_noun_in_uwn_ranks_its_own_passage_first(self):   # z~ayotuwn
        zayt = passage(1, 9, 3, "", "zayotN", A("0632 064E 064A 0652 062A 064C"))
        zaytun = passage(2, 9, 4, "", "zayotuwnN", A("0632 064E 064A 0652 062A 064F 0648 0646 064C"))
        st = t07.Stem("6:99:40", 1, "N", ["STEM", "POS:N", "INDEF"], "z~ayotuwn",
                      A("0632 064E 064A 0652 062A 064F 0648 0646"), "zyt")
        rows, _, _ = t07.link_words([st], {"zyt": [(9, None)]}, {9: [zayt, zaytun]}, {})
        self.assertEqual(first(rows)[0], 2)

    def test_noun_passage_before_particle(self):               # n~aEam: naEamN before naEamo
        yes = passage(1, 9, 2, "", "naEamo", A("0646 064E 0639 064E 0645 0652"))
        cattle = passage(2, 9, 9, "", "naEamN", A("0646 064E 0639 064E 0645 064C"))
        st = t07.Stem("6:136:9", 1, "N", ["STEM", "POS:N"], "n~aEam", A("0646 064E 0639 064E 0645"), "nEm")
        rows, _, _ = t07.link_words([st], {"nEm": [(9, None)]}, {9: [yes, cattle]}, {})
        self.assertEqual(first(rows)[0], 2)
```

A regression test on the full build would also help: a
fixed list of (word key, expected passage id) for 50 judged stems (the R items of this review's
sample) checked by `FullBuild`, so a later version cannot silently undo a fix.

## Not problems

* The stored tables equal a fresh in-memory run of v1.5 (51,593 / 1,674 / 26,954 rows), and the
  per-rule counts equal those in `output/reports/07_lane_links.md`.
* `verb_form` (18,961 stems, 0.9% wrong, the one error a QAC tag) and `headword` (0.7%) are
  sound; `participle_verb_form` is never wrong.
* `first_verb_passage()` decides 275 links, all right.
* `manqus()` and `broken_plural()` do what they say; the broken-plural patterns they lack do
  not occur as participle plurals in QAC.
* Same lemma and features always give the same passages.
* The root-letter agreement check holds for every rule-1 link; it caught the patched key
  overrides until their Arabic letters were given, as it should.
* The 144 Lane entries without `dict_entry_root` rows are one-passage "&c." stubs.
* Allah (2,699 stems) links to *All~`hu* 4112; the reverse long-a forgiveness exists for it alone
  among right links.

## Could not check

* What Lane's printed text says where Perseus has no passage, or whether a passage Perseus
  split or merged matches the print. Judgments used headwords, itypes and 40-character cues only.
* Meaning in context: a Quran word whose lemma matches several Lane senses in one passage is
  "right" here if the passage is right.
* Whether QAC's lemmas and roots are right in general (three conventions are noted in class 9).
* The precision of resolving unresolved "see X" globally, and of the `in_passage_text` cue filter
  (class 5): not built.
* The app's display (`content.dart` orders passages by rank, `word.dart` labels the rule); the
  label texts were read, the screens were not run.
* Precision after the fixes was not re-sampled independently; the 98.8% is an estimate from the
  before/after judgments.

## Check scripts

Counts-only scripts kept from this review under `code/pipeline/review/`, read-only on the
database (they open it with `?mode=ro`) and printing ASCII only. Run from the project root; all
take `--db PATH` (default `output/content/content.sqlite`):

* `python -I code/pipeline/review/lane_link_checks.py [--examples N]` counts each problem class
  in the stored `lane_word_link`, `lane_root_link` and `lane_passage_ref`, with the largest
  lemmas of each. Rerun after a fix: the fixed classes should drop to zero or near it (on the
  bundle copy: final shadda 0, `verb_headword` to a noun passage 0, noun to a numbered verb
  passage 0, cross-references with a better candidate 3). Its section on Lane keys counts the
  source's keys, so it does not change until 05 or an override changes them.
* `python -I code/pipeline/review/lane_link_sample.py [--seed 20261211] [--part A|B|C]` draws
  this review's precision sample (the same 659 links for the same database and seed) and prints
  one evidence block per link for judging. `--judgments FILE.tsv` (id, verdict R/A/P/W, note)
  prints the precision table with Wilson intervals and the weighted estimate.
* `python -I code/pipeline/review/hadith_lane_reuse.py` measures how many hadith tokens could
  reuse a Quran word's analysis and links (see `code/docs/lane-linking-guide.md`). About 10 s.

`lane_review_data.py` is their shared loader (the same queries as 07's `load()`, read-only).
