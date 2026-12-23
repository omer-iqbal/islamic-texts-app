# Linking other Arabic texts to Lane's Lexicon: a guide (2026-12-11)

For a developer who has not seen the code. `code/pipeline/07_lane_links.py` links each Quran
word to the passage of Lane's Lexicon that explains it. This guide says which parts of it work
for any Arabic text (hadith, duas, poetry), what a new text needs first, and how to build and
check its links. Its numbers come from the database as built on 2026-12-11 and from the review
of 07 v1.5 (`code/docs/lane-linking-review.md`), whose problem classes are referred to as
"review class N". 07 is now v1.8. v1.6 made the review's fixes (its section "v1.6: the fixes
as built"), v1.7 added the word override file, and v1.8 made the fixes of the user's review of
2026-12-13 (the review's section "v1.8"). What is said below is of v1.6 unless it names another
version. Words are written in Buckwalter transliteration, as everywhere in the code.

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
992 Quran words (v1.6; 1,240 in v1.5) that get a whole entry are such gaps: the entry has no
passage headed by the word under any spelling rule (review, "Source gaps").

### 1.2 Root links

`t07.link(roots, lane, lane_ar, heads)` takes `{root_bw: root_ar}` with QAC-style root keys
(consonants only, `$*ADEHSTZbdfghjklmnqrstvwxyz`) and returns links to Lane entries by four rules,
in order: `exact` / `lane_spelling` (Lane writes a non-initial hamza `A^` and a final weak
letter `Y`; doubled roots once), `weak_variant` (w/y swaps; only when one entry is found),
`bare_root_passage` (a passage headed by the root in another entry). 1,622 of the 1,642 QAC
roots are linked in `lane_root_link`; reuse those rows for any root already there and run
`link()` on new roots only. Lane's source files some articles under a wrong key (review class 7).
07 v1.6 handles them: `lane_key` reads the key `A'` as `A^`. The three misfiled articles (`dwrd`,
`HaAja`, `mrA'`) and the fourteen entries keyed with another root or holding two articles (`Hd`
for jHd, `nSb` for nSt, `dbx` for dbx and dbr) are listed in `data/overrides/lane_entry_roots.csv`. `t07.load()` applies that file, so any text
linked through 07's functions gets them too. Add a row there when a new text finds another such
entry; do not patch around it in your own code.

### 1.3 `headword_form`

`t07.headword_form(s)` brings a vowelled lemma and a Lane headword to one spelling, so they can
be compared as strings. It works in this order:

1. Unicode NFD; remove tatweel and the Quran's signs (U+06D6-06ED).
2. Hamza: a hamza on any seat, or on a kursi, becomes a bare hamza.
3. The madd sign before a hamza or a doubled letter only marks length (`daA^b~ap`), so it
   becomes a plain alif. Any other alif madda becomes hamza + fatha + alif.
4. A wasl alif loses the vowel Lane writes on it (`AisomN`).
5. Tanween before a final alif or alif maqsura becomes a fatha (`hudFY`).
6. An alif maqsura becomes ya (`-iY~` against `-iy~`).
7. Remove sukun and the article. The Uthmani waw with a small alif becomes a long a (*salaat*).
   A small alif becomes fatha + alif, with one fatha before a long alif.
8. No shadda on the first letter. The final shadda is dropped too, unless
   `keep_final_shadda=True`: `link_words` uses that form to prefer the passage that keeps it,
   so *rabb* goes before *rab*.
9. Remove the final vowel or tanween (the case ending), even where NFD puts it before a hamza
   mark or a shadda.

`long_a_ok` and `compatible` then compare the marks that survive. When a long a is written on
one side only, it is forgiven only where the other side writes no mark at that letter. A long
a written only on Lane's side is forgiven only when Lane writes it as a small alif (*Allah*). A
letters-only match whose vowels contradict is rejected.

Everything else in 07 compares through this one function. If a new text shows another
spelling gap, fix it there, once, and every text benefits.

### 1.4 The word rules

`t07.link_words(stems, root_links, passages, bodies)` does not know it is reading the Quran. It
takes `t07.Stem(key, segment_no, pos, features, lemma_bw, lemma_ar, root, form_ar="")` objects
(`form_ar`, the stem as written, since v1.8) and returns rows `(key, segment_no, passage id,
rule, rank)`. The first rule that finds a passage wins:

| Rule | For | Uses from the analysis | Matches | v1.6 precision (n, sample of 2026-12-11) |
|---|---|---|---|---|
| `verb_form` | `pos == "V"` | verb form tag `(II)`..`(XII)` in `features` (none = Form I) | the passage with that `itype` | 100% (n=110) |
| `verb_headword` | verbs | `lemma_ar`; since v1.8, for a verb with no form tag, also `form_ar` | a passage headed by the verb, not by a noun or adjective. An untagged verb first tries a derived-form or R. Q. passage headed by both its lemma and the word as written (letters alone where Lane gives no vowels; no wasl alif) | 100% (all 18; v1.8 adds 19, all reviewed) |
| `verb_form` again | Form I verbs | - | the entry's unnumbered first passage, if not a noun | 275 links, 271 of them *ra>aY*, right |
| `headword` | everything else | `lemma_ar`; `lemma_bw` ending (`-uwn`, `-iyn`, `-aAt`, since v1.8 the construct `-uwA`) for a sound plural's singular | a passage headed by the lemma; the lemma's own noun passage first, the one that keeps a final shadda first | 100%, 4% partly (n=150) |
| `participle_verb_form` | `PCPL` or `VN` in `features`, not plural or dual | verb form tag | the verb form's passage | 100% acceptable (n=40) |
| `listed_in_text` | non-verbs | `lemma_ar` | a noun passage that lists the lemma after "pl." | 97.5%, 7.5% partly (n=40) |
| `headword_letters` | non-verbs | `lemma_ar` without vowels | a headword with the same letters, no vowel contradicting | 100% (n=40) |
| `in_passage_text` | non-verbs | `lemma_ar` | the passage whose text mentions the lemma most; a particle or adverb not a verb-form passage | 100% (n=40) |
| `override` | lemmas, or since v1.8 single words (`word_keys`), listed in `data/overrides/lane_word_overrides.csv` | `lemma_bw`, `pos`, `key` | the passages the file names, or none (whole entry); checked first, a word row before its lemma's row | reviewed by hand |
| (none) | | `root` | the whole entry | - |

An override row can also name a `sense` (`A2`): 07 stores it on the row's first link, in
`lane_word_link.sense`, for the app to open the passage at that sense (v1.8; the app does not
read it yet). The other rules leave `sense` empty.

The table is in v1.6's order: a participle or verbal noun that is not plural or dual tries its
verb form before `listed_in_text`, and a plural or dual one tries it after. When a word's hits
come from two entries of one root, only the entry with more passages is kept. The
`QAC_PLURAL_LEMMA` table maps the QAC lemma *bunaY~*, when plural or dual, to *{bon*. A new
analyser with its own conventions adds its rows there. Overall, 99.97% of linked Quran stems
link to a right or acceptable passage first; counting partly right as half wrong, 98.8%.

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
| ... and the Quran gives that form one analysis and one set of passages | 498,692 | 49.2% |
| ... and that set has a Lane passage (not a particle or pronoun) | 287,554 | 28.4% |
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
| `features`: `MP`, `FP`, `MD`, ... | plural or dual (`plural_or_dual()`): decides whether `listed_in_text` comes before `participle_verb_form`, and maps *bunaY~* | number, if available |
| `lemma_bw` | `singulars()` and `broken_plural()` read its ending and pattern | the lemma in QAC Buckwalter, or adapt those two helpers |
| `lemma_ar` (via `lemma`) | every headword rule | the lemma, fully vowelled, in Arabic |
| `root_bw` | the Lane entry | the root as QAC-style consonants |

| Analyser (per hadith-sources.md) | Licence | Root | Notes for linking |
|---|---|---|---|
| AlKhalil Morpho Sys 2 / farahidi | GPL-3.0 (port) | yes, with lemma and vowelled forms | built from classical dictionaries; first candidate |
| CAMeL Tools, calima-msa-r13 | code MIT, DBs GPL v2 | yes (`root`, `lex`), weak radicals as `#` | MSA only; second opinion (2.3b) |
| Buckwalter BAMA 1.0 | GPL v2 | no | lemmas in Buckwalter like QAC; roots would have to come from our tables |
| Qalsadi | not verified | yes | second opinion (2.3b) |

farahidi is h02's analyser; CAMeL Tools and Qalsadi are measured as second opinions in 2.3b
(2026-12-11). BAMA has not been run. Whether each gives the verb form, the participle and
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

### 2.3a Words no analyser knows: Lane's headwords

An analyser built from modern or partial lexicons misses classical words: farahidi has no
*xul~ap* (friendship) and returns nothing for *xul~apu* in bukhari:467, though the Quran links
the same word (2:254). For such tokens `code/pipeline/lane_headword_lookup.py` looks the token
up among Lane's own headwords. It is a fallback, not an analyser: no verb form, no participle or
number flags, and it links the token directly to the passages it matched.

- **How it reads a token.** It strips prefixes (*wa/fa*, *bi/li/ka/la/sa*, the article) and
  pronoun suffixes, also tries verb endings and sound plurals, reads the token's own vowels to
  tell a noun from a verb, then compares each stem with every passage's headwords by 07's
  `headword_form`. All matches must lie under one root (else "ambiguous", no link). The rules
  and their reasons are in the module's docstring.
- **Only exact headwords.** The letters-only match (`allow_letters=True`) gives one of 07's
  passages for only 15% of Quran words, so it is off.
- **Names.** Lane explains the word a name comes from, not the person: *qutayobapu* would link
  to a passage on a small *qitb*. Skip tokens the text marks as names, and tokens with the same
  letters (`is_name(token, name_forms(...))`). A bare *-a* on a word Lane gives with tanween
  is read as a name (a diptote), and gets no link. Tribe and place names the text does not mark
  (Ghifaar, al-Rabadha) still get through.
- **Measured (2026-12-11, `code/pipeline/review/lane_lookup_check.py`).** On the Quran, from the
  text alone: 17,359 of 48,780 linked words match a headword, and the first passage is one of
  07's for 93.2% [92.8-93.6]. On hadith: of 20,616 tokens h02 left unanalysed, 12,488 are names;
  of the other 8,128, 2,162 match (26.6%) and 280 are ambiguous. A random 100 of those matches
  (seed 31) judged by hand: 84 right or acceptable, 6 partly right, 10 wrong, 5 of them the
  tribe Ghifaar.
- **Storing it.** Write the analysis with `source = 'lane_headword 1.0'` (`SOURCE`), `pos`,
  `lemma_ar` (the first passage's headword) and `root_bw` from the `Match`, and the links from
  `Match.passages` with `Match.rule` (`headword`), ranked in that order. Mark them machine
  analysed, as for any analyser.

### 2.3b Second opinions: CAMeL Tools and Qalsadi

`code/pipeline/analyser_vote.py` runs CAMeL Tools (calima-msa-r13) and Qalsadi on one token
each, drops the readings the token's vowels contradict (neither analyser reads them), and counts
an analyser's root only when one root is left. It needs the project `.venv`
(`code/docs/source-files.md`). Measured with `code/pipeline/review/analyser_vote_check.py`
(2026-12-11) on 3,000 hadith tokens analysed from the Quran (the QAC root as the answer):

| | farahidi (no context) | CAMeL | Qalsadi |
|---|---|---|---|
| one root left | 42.8% | 90.0% | 62.0% |
| ... right | 99.8% | 99.7% (its `#` matching any weak letter) | 95.6% |

Any two that agree are right 1,905 times in 1,906. CAMeL writes a weak or hamza radical as `#`
(*qaala*: `q.#.l`), so its root alone cannot name a Lane entry; when CAMeL and Qalsadi agree
(`agreed()`), Qalsadi's letters are the QAC root exactly for 98.3%, the rest differ in a weak
letter. Uses, as measured:

- **Tokens no analyser knows.** Of 8,128 (names left out), `agreed()` answers for 879 that the
  Lane headword fallback (2.3a) does not match; about 57 of 60 judged by hand are right. They
  carry a lemma, so they go through `link_words` like any analysed stem.
- **A check on the fallback.** `overruled()` (CAMeL and Qalsadi agree on another root) hits 5
  of the fallback's 2,162 matches, all fallback errors. CAMeL alone contradicts 25, about as
  many right as wrong: do not drop on CAMeL alone.
- **A check on farahidi.** On 5,000 of h02's farahidi tokens (with context), CAMeL contradicts
  2.3%; CAMeL and Qalsadi agree on another root for 11, of which 8 are right (*karaEnaA*,
  *fariyDatiy*, *AlHaAjap*) and 3 farahidi's (*saliyniy*, *saluwhu*: sa'ala; *walasotu*: laysa).
  A small sample: replace only on `overruled()`, and list every replacement in the report.

### 2.3c What is still unanalysed, and known-form reuse

After h02 v1.4 (61685d6), 5,009 tokens that are not names have no analysis (matn 4,229, isnad
343, other 437; 2,032 forms, 1,193 of them seen once). Grouped by script, first group that fits:

| Group | Tokens | Examples |
|---|---|---|
| question *a-* on a form analysed elsewhere | 764 | *>a-tadruwna*, *>a-kunta*, *|-nta*, *|-ll~ahu* |
| bare *-a*, no article | 516 | names (*hawaAzina*, *qurayZapa*) but also diptote patterns and construct forms (*magaAfiyra*): 7 of 14 judged were names |
| after *ibn / abuu / umm / banuu / dhuu / aal* | 281 | *saluwla*, *AlHulayfapi*, *qaynuqaAEa*: 11 of 11 judged were names |
| clitics the analysers miss, on an analysed form | 183 | *hunaA-kum*, *bi-Eayni-hi*, *wa-wa-All~ahi* |
| unvowelled or half-vowelled | 113 | mostly from no vowel source |
| case ending, pausal *-ah* or spelling differs from an analysed form | 147 | *Alo|xirah*, *AilaY* |
| other | 3,001 | see below |

Of "other": no analyser knows the letters 818 (mostly names: *EukolK*, *riEolK*, *hu*ayolK*);
CAMeL knows the letters but not these vowels 733 (*AlHulayofapi*, *qubaA'*, *>ay~umaA*); CAMeL or
Qalsadi alone has one root 891 (*qaTo*, *janaAzap*); forms of *zaAla* (*yazal*, *>azal*) about 110;
clitic plus hamza seat 167 (*nisaA}ihi* alone 74).

**The rule that covers most: known-form reuse** (`code/pipeline/form_reuse.py`). Strip the
question *a-*, proclitics and a pronoun suffix, read a pausal *-ah* as ta marbuta, allow another
case ending or another hamza seat / alif / ya / ta marbuta spelling; if the form reached is
analysed elsewhere in the text with one root and lemma, the token takes that analysis.
Measured with `code/pipeline/review/form_reuse_check.py` (2026-12-11):

- Benchmark: 40,000 hadith tokens analysed from the Quran, each with its own form hidden; the
  rule answers 29,130: root right 99.5% [99.4-99.5], lemma 97.3% [97.1-97.5]. With the question
  *a-* first, 91 of 96: the misses are words that begin with *a-* themselves (*>afaA'a*, *>amina*,
  *>abadFA*) whose remainder is also a form.
- On the 5,009: it answers 1,331 (26.6%; matn 1,150), 682 of them by the question *a-* alone.
  59 of 60 judged by hand have the right root (the doubtful one: *lawa* read as *law*).

**What is left** (3,678). A random 100 judged by hand, with two words of context each side:
ordinary words 43 (11 duals without their *n* or with a suffix: *laAbatay*, *vinotay*,
*SiyaAmayoni*, *>abawaAya*; 8 rare nouns with a pronoun: *xuwayodimuka*, *muruwTihin~a*; the rest
rare words: *janaAbi*u*, *magaAfiyr*, *EaraAyaA*); names of tribes, places, people and a camel 30;
verb forms 13 (*yazal*, pausal *tuEoTah*, *>anu&aAxa*u*); particles and interjections 12 (*qaTo*,
*>ay~umaA*, *halum~iy*, *fulu*, *<ixo*); unvowelled 2 (one a line of poetry). No typos. The next
rules by size would be: names (about 1,100 tokens; the *ibn / abuu / banuu / dhuu* context is
precise, the bare *-a* is not), duals in the Lane lookup (about 400), and a short hand list of
particles and *zaAla* forms (about 450 tokens from a dozen forms).

### 2.3d Names by context, and a reviewed word list

`code/pipeline/hadith_gap_rules.py`, measured with `code/pipeline/review/gap_rules_check.py`
(2026-12-11, the project `.venv`). Run in this order, after the steps of 2.3a-2.3c:

1. **The word list** (`data/overrides/hadith_word_list.csv`): 23 frequent forms nothing reads,
   each reviewed by hand with QAC's pos, lemma, root and features: *zaAla*'s imperfect (*lam
   yazal*, *lam >azal*, *lan tazaAluwA*), *>ay~umaA*, *<iHodaAhun~a*, *qaTo*, *>uwluw*,
   *siwaAhun~a*, *taT~aw~aEa*, *janaAzap*, *Ald~ub~aA'*, and the duals *laAbatayohaA*,
   *vinotayo*, *>u*unaAya*, *>abawaAya*, *AloyamaAniyayoni*. 07's `link_words` links each one to
   the passage a reader would want (verb_form *zaAla*, headword *qaT~u*, *dub~aA='N*, *laAbapN*);
   *vinotayo* gets the whole entry, and *>ay~umaA* and *Eanohun~a* get no link, as in the Quran.
   Exact forms: 387 tokens.
2. **Form reuse again**, its index now also holding the list's rows, so *fa>ay~umaA*,
   *bijanaAzapK* and other case endings follow: 1,405 tokens (1,331 without the list).
3. **Names**, stored as pos PN with no root and no Lane link (Lane explains the word a name comes
   from, not the person or the place):
   - *after an introducer*: the previous token, without *wa-/fa-*, is *ibn, bin, bint, abuu,
     abii, abaa, umm* (a person), *banuu, banii, aal* (a tribe) or *dhuu, dhii, dhaat* (a place).
     After *dhuu* the word must have no tanween and no dual ending: *dhii Humatin* ("any creature
     with venom") and *dhuu l-Tufyatayn* ("the snake with two stripes") describe; names there are
     definite or diptote (*dhuu l-Hulayfa*, *bi'r dhii Arwaana*). 271 tokens. Benchmark in the
     isnad, where h01 marks narrators: the next token is a marked name after *bin* 96.4%,
     *abuu* 94.7%, *ibn* 92.5%, *abii* 82.5% (the rest are mostly names h01 leaves unmarked,
     *abii hurayrata*). Judged by hand: all 30 of a sample of person introducers, all 42 tribe
     hits, and all place hits once the guard dropped 11 (6 descriptions, 5 epithets).
   - *the name list*: a vowelled form (case ending, *wa-/fa-* and *bi-/li-/ka-* evened) seen
     after a person or tribe introducer anywhere in the text, unless the Quran's analysis of some
     occurrence is not a proper noun, is a name everywhere (*qurayoZapa* alone, after *banii
     qurayoZapa*). Place introducers do not feed it: *Humap* would then spread. 29 tokens, 29 of 29
     judged names.
   - *CAMeL proper noun* (`analyser_vote.Voter.proper_noun`): every CAMeL reading of the letters
     is a proper noun. On 60,000 Quran-analysed hadith tokens it agrees with QAC 7,246 of 7,294
     (99.3%). 72 tokens (*HiraA'*, *EukaAZ*, *HaDoramawot*, *qaHoTaAn*); 48 of 50 judged names
     (not: *fidFA*, *AlobawaAqiy*).

Of the 5,009, these steps handle 2,164; 2,845 stay unanalysed. h02 v1.7 runs them as its steps 6-8; on all
seven collections they take 4,198 of 10,039 (see `hadith-sources.md`). The next rules by size would be
duals in the Lane lookup (about 400) and names with no introducer (*hawaAzin*, *EukolK*).

**Narrator names (omer-Iqbal, 2026-12-23).** A narrator's name gets no dictionary link (Lane, Salmone or
Lisan), in the isnad or in the matn. Narrators will link to the rijal books later. Since h02 1.12, the names
h01 marks get no analysis. Names that the analysers read as common nouns still get links, mostly in the
matn: *mugiyrap* opens Lane's *>agaAra >aholahu*, and *zaA}idap* opens *zaAda* (laying in provisions).
Spelling alone cannot find them, because names are also words (*>anas*, *Eumar*). A rule needs the context,
and a measure first.

### 2.3e w/y twin roots (h02 1.13, the user's yes, 2026-12-23)

The analysers often give a hollow or defective word the root with *w* where Lane files it under *y*, or
the reverse: *maEonFY* "meaning" is E-n-y, *SaAra* "became" S-y-r. `code/pipeline/twin_roots.py` moves a
machine-analysed stem (farahidi, CAMeL + Qalsadi, or a form reusing one of them; never a Quran form or the
word list) to its twin root by its forms (a Form I hollow verb filed under both roots), a defective verb's
last letter, or Lane's headings (the root's paragraphs are not headed by the word and one of the twin's
is). Lane's headings alone mislead, because Lane spells a weak verb's forms in their root spelling
(*>abawotu* for *>abaY*). In the research (`research/word-linking-2026-12-23/`, fix 2) the moves were 29
better (1,088 uses), 9 worse (91 uses, mostly a wrong analysis already), 11 names; the hollow rule added
*SaAra* (125 uses). h02 1.13 moves 57 (lemma, root) pairs, 2,098 tokens, all listed in its report.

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
   lemma_bw, lemma_ar, root_bw)` for each stem with a root (h02 leaves `form_ar` empty, so
   v1.8's rule for verbs with no form tag does not run on hadith until it is sampled there); build `root_links` as 07's `run()`
   does (`{root: [(entry_id, segment_id or None)]}` from the root links) and load `passages` and
   `bodies` with 07's `load()` (or `code/pipeline/review/lane_review_data.py`, which opens the
   database read-only). Then `t07.link_words(...)`. Write the rows to a table with
   `lane_word_link`'s columns and the token key split:
   `hadith_lane_word_link (hadith_key, position, segment_no, segment_id, rule, rank)`, same
   rule names and the same `CHECK`, so the app's rule labels work unchanged. A stem with no row
   gets the whole entry of its root, as in the Quran.
7. **Rule order.** Call 07's `link_words` rather than a copy for the new text. Its order (1.4)
   is what makes the weak rules safe to run last, and later fixes to 07 then reach the new text
   too.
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
      about something else (*kayfa* to a Form II verb passage; *maA^'* "water" to a Form IV passage). Two cue filters
      were tried and lost more right links than they fixed (class 5). Fix single lemmas in
      `data/overrides/lane_word_overrides.csv` instead (07 v1.7).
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
