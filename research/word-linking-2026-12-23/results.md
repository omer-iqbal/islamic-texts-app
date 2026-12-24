# Word-to-dictionary linking: research results (2026-12-22 to 2026-12-23)

Research by session P4. The notes as kept during the work; scripts in `scripts/` (named
`word-linking-research-scripts/` below). Fixes 2 and 4-5 were then put into the pipeline (see the end).

## Test

54 passages (2,145 words) picked at random from Fath al-Bari, five other hadith commentaries, four
tafsirs, Lisan al-Arab and the hadith collections. Every word judged in context by two judges (the
session itself, strict; an in-session Sonnet helper, more lenient). They agree on 94% of verdicts.
A = the app's lookup today; C = the new local method (no LLM: hadith word index + farahidi + CAMeL +
Qalsadi, mark-order fix, vowel check, corpus frequency prior, name rules).

| | A right | C right | A right root | C right root |
|---|---|---|---|---|
| All words (strict / lenient judge) | 73.4% / 77.5% | 84.3% / 89.1% | 87.2% / 87.5% | 95.4% / 95.2% |
| Content words | 68.1% / 71.7% | 82.1% / 86.1% | 84.7% / 84.5% | 94.1% / 94.0% |

By group (strict, all words, A -> C): Fath 84.4 -> 86.6; other commentaries 68.8 -> 84.7;
tafsir 75.2 -> 85.2; Lisan 61.1 -> 80.6; hadith 86.0 -> 82.6 (121 words only; A there uses the stored
per-token hadith analyses).

## C's remaining errors (strict judge: 337 of 2,145 words)

- ~110 small function words: illa, hadha, la-hu/la-ha, an/anna/in/inna, ay/ayy, kadha, la'alla,
  pronouns after wa-, ab in a kunya, abbreviations (thana, na).
- ~80 names: narrators and scholars read as ordinary words (Anas, Malik, al-Shafi'i, al-Azhari...).
- ~65 noun vs verb, or the wrong derived noun (qat' vs qata'a; mulamasa vs mulamis; elatives).
- ~50 the word list merges spellings that differ only in hamza or madda (kana shown as ka'anna;
  form IV verbs merged with form I).
- ~14 rare Lisan words the analysers do not know.
- ~10 confusions between two real roots (zyd/zwd, syr/swr, r'm/rym).
- ~5 print problems (two words joined, misprints).

All but the Lisan rare words are general fixes. The test set is now a development set: the next
round needs fresh passages, and one frozen test set kept for the final number.

## Not yet checked

The second link: right word -> right place in Lane / Lisan / Salmone.

## Round 2 of phase 1 (2026-12-23): general fixes

Scripts: `r2rules.py` (small-word table, names, the word before), `r2analyse.py` (four passes), `r2names.py`
(narrator counts), `r2dev.py` (round-1 passages read again), and the round-2 changes in `l2core.py`,
`l2build.py`, `l2test.py`, `l2score.py`; judging rules `l2judge_instructions_r2.txt`. Round-1 copies:
`word-linking-research-scripts/round1/`.

- Small words: a fixed table matched with the written hamza seat and vowels; the next or previous word
  decides an/anna/in/inna, min/man, ay/ayy, illa/ala, amma/imma, am/umm.
- Vowel and hamza checks: a written sukun is no shadda (also on the last letter); a written hamza seat must
  match (in is never anna); tanween rules out a verb. The word list keeps hamza seats apart (kana never
  merges with ka'anna; form I never with form IV).
- The word before: no verb after a preposition; a verb after qad, lam, lan, sawfa, kay, an; a noun after
  inna/anna and demonstratives. A word ending in ta marbuta prefers a headword that ends in it.
- Names: from the narrator tags of the hadith collections (hadith_word.narrator, 490,652 name words: how
  often each form is a narrator's name; Anas 78%, Malik 51%, Hasan without the article 3%, al-uns 0%), the
  corpus (how often a form stands where names stand), and the words around it: after ibn/abu/umm/bint/banu
  or before ibn (strong); after 'an, haddathana, qala, hadith, riwaya... (the form must be a name at least
  30% of the time); with no cue, only forms that are names 85%+ of the time and 200+ times. A vowelled word
  whose vowels differ from every spelling of the name is not that name (unsun is not Anas). 'ala and 'Ali
  are now told apart (alif maqsura kept): 'Ali is a name 61% of the time, not 19%.
- Hadith passages: the stored per-word analysis is a strong candidate.
- Round 1, names both ways (baseline): precision 95.2% (6 words made names), recall 60.4% (78 names read as
  words, strict judge).

Dev check (round-1 passages read again, `r2dev.py`; compared with the round-1 verdicts): fixed while
developing, all general:
- a hamza seat counts only on the first letter, and a hamza the text writes later must be a hamza in the
  reading (ta'ama is not tamma; al-sada'i keeps its hamza root);
- the word list keeps a hamza root apart from a weak one (sa'il "asking" s'l vs sa'il "flowing" syl);
  an analyser's unsure root letter (#) matches only weak letters or hamza, never a consonant;
- a shadda the text writes on a sun letter after al- is not held against a reading that leaves it out;
- names: after a citing word a narrator form must also start names (al-Sha'ir is a narrator only inside
  "Hajjaj ibn al-Sha'ir": 0 of 61 times first); a name followed by ibn needs bn without alif (ABN usually
  starts a new sentence in Lisan); strong nisbas (al-Sa'idi 77%, al-Madani 83% narrator names) need no
  corpus test; a word right after a name continues it when it is a narrator form with the article or one
  that starts names; 'Abd Allah counts as a name before a nisba;
- a ta marbuta bonus only when the headword needs no more letters split off the front than another
  reading (fi'la, not fa + 'illa).

Test sets: round-2 passages use seed 20261224; the tafsir pool adds al-Baghawi, al-Qurtubi and al-Bahr
al-Muhit, which neither the rules nor the corpus statistics have seen. The frozen test set for the final number of phase 1a uses
seed 777001; it is generated only at the end and not looked at before.

### Round 2 test (2026-12-23): 2,149 words in 52 passages, seed 20261224

Judge 1 is my own reading of every word in context; judge 2 is a Sonnet helper given the same files and rules.
"Right" = the right word; "root" = at least the right root (the dictionary entry is right).

| | C right | C root | C content words | A right | A root | A content words |
|---|---|---|---|---|---|---|
| Round 1 (round-1 passages, judge 1) | 84.3% | 95.4% | 82.1% | 73.4% | 87.2% | 68.1% |
| Round 2 test, judge 1 | 91.8% | 97.2% | 91.2% | 74.3% | 88.1% | 69.8% |
| Round 2 test, judge 2 | 93.9% | 97.7% | 92.8% | 75.6% | 89.1% | 70.6% |
| After the fixes below, judge 1 (same passages: a dev number) | 94.8% | 98.4% | 93.0% | 74.3% | 88.1% | 69.8% |

- C by group, judge 1, test: fath 93.7, other commentaries 92.0, tafsir 91.4, Lisan 87.2, hadith 98.3; after the
  fixes: 96.5, 94.8, 94.5, 91.8, 98.3.
- Names, judge 1: round 1 precision 95.2% / recall 60.4%; round-2 test 96.2% / 87.1% (judge 2: 96.7% / 87.1%);
  after the fixes 99.5% / 89.7% (1 word made a name: thawr; about 20 names still read as words).
- Unseen tafsirs (al-Baghawi, al-Qurtubi, al-Bahr: no rule or statistic saw them), 156 words: C 89.7% (judge 1)
  / 94.2% (judge 2), root 97.4 / 98.7; the old tafsirs 92.2 / 93.3. The rules carry over.
- The judges agree on C's verdict for 2,081 of 2,149 words; most disagreements were the display bug below.
- A (the app's lookup today) read 38 words differently after the app's assets were rebuilt at 00:46 by another
  session (dhalika, hadha now the demonstratives). Scoring keeps A's judged readings from the test run.

Fixes after the test, all general (scripts only):
- Display: a small word from the table is shown in the table's spelling (ay, an, in), not the word list's
  (ayy, anna, inna): about 30 words were judged right-root only for this.
- Small words: laysa with a subject ending (lastu, lasna, lastum: not li + sitt); thani (abbreviation of
  haddathani); 'alayya, ilayya, ladayya only when the shadda and vowels are written (unvowelled 'Ly is often
  'Ali); final ya and alif maqsura match both ways (abi written with alif maqsura); the suffix -ni only on
  verbs and the words that take it (bani is not bi + ni); banu/bani before a name is ibn's plural; la + ma
  after law (lamma is not "when" there).
- Letter names in spelling notes (bi-sukun al-dal, bi-rafi' al-ra', al-ya' al-muthannat): the letter, not
  ra'y or dalla.
- Lisan: a word no tool reads that is built on the entry's own root letters belongs to the entry (al-khura',
  al-burshum, al-a'jama with the long a of a rhyme); a four-letter root's letters in order beat a reading from
  another root. The entry key's alif is a weak letter (EdA is '-d-w/y).
- Names: after qala/'an, a form the corpus mostly finds after such words is a cited scholar or poet (Tha'lab,
  Ru'ba, Kura', al-Kisa'i, al-Bayhaqi, al-Nawawi), unless it has the article (al-sha'ir, al-akthar), a suffix
  or a verb reading; the name with wa/bi taken off when that form is far more often a name (wa-Qatada,
  wa-'Ata'); the alif of tanween taken off (Husaynan). With no cue at all, no name when the analysers read a
  verb far ahead of any proper noun (wa-yazidu fihi), when the next word has the article or the word agrees
  with the noun before it (a noun in construct, an adjective after its noun) - unless the reading has no root.
  With the article after a cue, a rare form is a name only if the corpus finds it in name contexts (al-A'sha,
  al-Kumayt yes; al-shari'a, al-raqim no).
- Round-1 passages read again with the fixes (`r2dev.py`): 19 readings changed besides spelling: 8 wrong or
  right-root became right, 4 wrong became right-root, 7 stayed right; none got worse.

Left for later (findings, not fixed; tracked as issue 59, `code/docs/issue-tracker.md`):
- w and y as the middle root letter (I'ana under '-y-n, Kusa, Ta'ifin): the analysers disagree; fixing it
  means rebuilding the statistics and touches how roots link to the dictionaries (3 words).
- Words the print joins (4 words): split them only when showing them, after the user's yes.
- Names waiting on the imports: narrators and places not in the hadith tags (al-Ahnaf, al-Khadir, al-Basra,
  Faris, 'Ad, 'Iyad, al-Qasim, Dharr, al-Bukhari, al-Shatibi, al-Ra'ish ...) - the rijal books and Mu'jam
  al-Buldan sessions.
- In a Lisan entry, a word with no reading takes an existing headword with the same letters even when the vowels
  differ (al-mullah read as mallah, 'idwa as 'aduww): right root, wrong word.
- Remaining C errors after the fixes (judge 1, 112 words): 60 right root but another word of it (verb or
  verbal noun, singular or plural headword), 18 wrong content words, about 20 names read as words, 11 with no
  reading, 2 small words, 1 word made a name.

## Second-link check (2026-12-23): does a right word open the right place?

Words: the 1,346 content words (not names or small words) of the round-2 test passages. C reads 1,249 right,
A 1,044 (A as judged before the 01:30 rebuild). A right word reaches the dictionaries the way a looked-up word
does in the app: through the hadith analyses that give the same reading (hadith_analysis_link,
salmone_word_link, lisan_word). Run on a frozen copy of the app's databases (01:30 build); C's readings are
the same on it.

Coverage, C's right words (A's in brackets, of 1,044):
- Lane 1,117 placed, 89% (1,019). Not placed: 107 with no hadith analysis of that reading (rare Lisan words,
  commentary terms such as istifham and tawriya, letter names), 13 with the root only, 12 with no root.
- Salmone 1,114, 89% (1,019).
- Lisan 748, 60% (694): 381 have the root but no word place, so the app marks every occurrence of the letters.

Precision, judged in context from three excerpt files:
- Lane: 100 links judged: 91 right paragraph, 5 wrong, 4 doubtful. Of 15 drawn by token (frequent words
  count more), 14 right. Wrong: roots with w or y (sara filed under S-w-r, aba "refused" under '-b-w, na'il
  "gift" under n-y-l, jifa under j-w-f); imra'a tagged as a verbal noun, so it went to mari'a al-ta'am.
  Automatic count: the word written with agreeing vowels as the heading or among the first three Arabic words
  in 972 links (87%). It appears only further down in 66 (6%), and nowhere with its vowels in 79 (7%): mostly
  "see 1" stubs, and verbs that Lane writes with an object.
  "Further down" happens in long paragraphs where the sense comes later: hasiba "thought" inside hasaba's
  paragraph, arada inside arwada's, anzala "sent down" after the camel sense. Jumping to the first agreeing
  occurrence was right in 10 of 15 cases and misleading in 5, where the first occurrence is another sense.
- Salmone: 26 judged: 24 right, 1 wrong (nahy went to nahiya's cross-reference), 1 doubtful (maf'ul, the
  grammar term). Most headwords that differ from the word are Salmone's spelling (ashwara, taawifa,
  uncontracted forms). Those places are right.
- Lisan: 55 marked places judged: 45 right, 6 wrong, 4 doubtful. Wrong:
  - the dagger alif dropped (wahida marked at wihda);
  - phrase headings (junun al-dhubab:, qa'im al-sayf:, nazara al-shay'a:);
  - a noun marked at a verb or the reverse (nazar at nazara, bayna at al-bayn);
  - a verb's later sub-sense (amara 'alayna, "became amir") before its first definition (amarahu bihi).

End to end: the share of the 1,346 content words that open the right place (the precision above applied):

| | A (app) | C |
|---|---|---|
| Lane (x 0.91) | ~69% | ~75% |
| Salmone (x 0.92) | ~70% | ~76% |
| Lisan, word place (x 0.82) | ~42% | ~45% |

Fixes 1-3 below might lift Lane to roughly 80-85% (an estimate: about 90 more words placed, and precision
near 0.94).

C gains less here than in the reading (93% vs 78%), because many of its extra right words have no hadith
analysis to carry a place.

Second-link fixes found (general; pipeline or app changes, not made):
1. Words with no hadith analysis: link C's own lemma with 07's link_words, using the same rules (107 of 1,249,
   8.6%).
2. Roots with w or y: when the analysis's root has no paragraph headed by the word, try its w/y twin (sara:
   S-y-r; aba: '-b-y; na'il: n-w-l). This is the main source of wrong Lane places.
3. Long paragraphs: mark the word's agreeing occurrences inside the Lane paragraph, as the Lisan view does
   (66 links, 6%). Marking every occurrence is safer than jumping to the first.
4. Lisan word places (d04):
   - read the dagger alif as an alif;
   - plain headings before phrase headings;
   - noun or verb told apart by the vowels;
   - a verb's first definition first.
5. Lisan coverage: 381 rooted right words (34%) have no word place.
6. Homographs by part of speech (hawla "around" vs hawl "year"; aswab "more right" vs "more mad").

The 01:30 rebuild (h02 1.12: narrators' names get no analysis) changed A's reading of 271 words. 112 of them
are content words by C, mostly ibn, abu and Allah inside narrator names, which now show no reading by design.
A's figures here are from the run before the rebuild.

Scripts: `word-linking-research-scripts/round3/`. They are `r3link.py`, the three excerpt writers, and
`l2test.py` with `--links`.

## Fixes 1-3 tried in research (2026-12-23)

Research scripts only: the pipeline and the app are unchanged. Same frozen databases (01:30 build) and the same
1,346 content words. Excerpts were read within the CLAUDE.md limits; the user allowed more files for this task.

### Fix 1: words with no hadith analysis

C's own lemma and root are linked with the pipeline's rules: 07 for Lane, 09 for Salmone, d05 for Lisan.

C's word list has no features, so `r4feat.py` derives them from the lemma's pattern (verb form, participle,
verbal noun). It agrees with QAC on 96% of verbs and 94% of nouns (98% and 97% counted by uses).

Of the 107 words without a hadith analysis, 9 are skipped: 5 letter names, 2 words without a root, and 2 roots
with an unknown letter. The other 98 are linked. 7 roots new to Lane are linked as h02 links them, which finds
4 more.

- **Lane** places 80 words. 59 of 68 judged right (87%).
  - Wrong 4. Three are homographs with the same letters and vowels: 'ajam "date stones" goes to "foreigners",
    'ajm to "young camels", mufiq to "she-camel". The fourth, nabiq, goes to an unvowelled phrase heading
    (the headword_letters rule).
  - Doubtful 5: rare senses deep in a verb's paragraph.
- **Salmone** places 78 words. 58 of 67 judged right (87%).
- **Lisan** gives 30 reliable places. 12 of 22 judged right (55%): its "head" rule takes sub-senses and later
  occurrences (fix 4).
- **End to end**, of the 1,346 words:
  - Lane ~75.5% to ~80.7%;
  - Salmone ~76.1% to ~81.2%;
  - Lisan ~45.6% to ~46.8%.

### Fix 2: w/y twin roots

Lane spells a weak verb's forms in their root spelling: abawtu for aba, Taw?fa for Taafa, aTwafa for aTaafa. A
test on headings alone therefore moved aba "father" (1,528 uses) and Taafa "circled" (652) to the wrong root.

The rule that works, in order:
1. A Form I verb of three letters, with no shadda, shows its root by its last letter: alif maqsura for y, alif
   for w. So aba "refused" goes to '-b-y.
2. A verb stays when its own root has a paragraph of its form.
3. A word stays when its own root has a paragraph headed by it. A verb's heading may carry an object pronoun
   or -at.
4. Otherwise the word moves to the twin root, if the twin has a paragraph headed by it.

Results:
- **Sample** (569 of C's right words with w or y in the root): 3 move, all right. They are jifa "carrion", aba
  "refused" and na'il "gift".
- **The whole hadith corpus** (507,430 uses with a w/y root): 54 lemma-root pairs move, 1,954 uses.
  - 29 move for the better (1,088 uses): ma'na "meaning" 673, thayyib 120, safa 65, mala "inclined" 47,
    aqala 37.
  - 9 move for the worse (91 uses). 82 of these uses come from a wrong analysis, such as akl read as kala, or
    hadha "this" read as hadha "raved".
  - 11 are names (762 uses).
  - 5 others (13 uses).
- **Names:** the user decided (2026-12-23) that narrator names get no dictionary link. They will link to the
  rijal books later; see the Lane linking guide, 2.3d (commit 0b7472f). Names that the analysers read as common
  nouns still get links in the matn: Mu'awiya (512 uses) opens "a bitch that howls", al-Mughira (110) "a swift
  horse", Za'ida (79) "increasing". Spelling alone cannot find them, because names are also words.
- **Missed:** sara "became" (S-y-r). The hadith analyses file 125 of its uses under S-w-r, and that root's
  Form I paragraph keeps them.
- **Refinement, tried after** (`r4fix2_hollow.py`). A Form I hollow verb (C-alif-C) is sometimes filed under
  both twin roots. When it is, the forms of both filings decide.
  - The forms that show the middle letter:
    - the imperfect: yasiru shows y, yaqulu shows w;
    - the imperative: qulu shows w;
    - the first-person perfect: qultu shows w. (bi'tu shows nothing, because khiftu has a w root.)
  - The rule decides only when one side has 3 or more such forms and the other none.
  - Of 148 lemmas with such forms, it moves 3: sara (125 uses, right), dana (18 uses: 8 right, 8 a misread
    ladun "near") and hada "menstruated" (1, right).
  - It leaves shaba alone: shaba "mixed" (13 uses, imperatives fa-shubuhu) and shaba "grew grey" are both
    used.

### Fix 3: places inside long Lane paragraphs

Lane paragraphs are long. Of the 1,197 linked paragraphs, 774 have over 1,500 characters and 408 over 4,000.
770 write the word 4 or more times.

Two seeded samples of long paragraphs (seeds 777301 and 777302), 54 links, were judged in context:
- 2 went to the wrong paragraph: fix 1's 'ajm, and darb "kind", sent to the other darb paragraph. 1 was unclear.
- Of the other 51:
  - 40 (78%) give the sense at the start, or as the first sense after a list of forms.
  - 7 (14%) give it later, at one of the word's marked places: la ba'sa bi "no harm in", tashdid "doubling a
    letter", al-qa'iduna 'an "holding back from", wajaba "died", asabaha "befell her", and two more.
  - 4 (8%) give it elsewhere: aya "verse", sama' "clouds", dhakarahu "mentioned it", ya'ni "he means".

Conclusions:
- **Mark every place and open at the start.**
- **Don't rank the places by the sentence.**
  - Plain word overlap found 4 of the 7 later senses, but pointed away from a right start in 6 of 40.
  - Prepositions and content words alone found 1 of 7.
- **Next idea, for fix 6:** pick the sense by matching the sentence's English translation against Lane's English
  glosses. Hadith and tafsir have translations.
- **The word page changed:** it now shows only paragraphs with the matching spelling or the meaning (another
  session's change, 2026-12-23). Fix 3 works inside one paragraph.

Scripts: `word-linking-research-scripts/round4/`. `r4fix2_judged.json` holds the judged fix-2 moves.

### Fix 6: the sense from the hadith's English and Arabic

All seven collections have an English translation (35,264 texts). Of the matn words linked to Lane, 83% open a
paragraph of 600 characters or more with two or more senses (Lane's -b2-, -A2- marks).

**First try** (`r6sense.py`): score each sense by the English words it shares with the whole translation, rarer
words weighing more.
- It moved 13% of words to a later sense, and only 19 of 38 judged moves were right.
- It matched loose words ("take", "made", "ibn").
- It picked senses of another construction: dhahaba bihi "took him away" where the hadith has dhahaba 'anhum
  "left them".

**Second try** (`r6sense2.py`), in order:
1. A later sense is ruled out when the Arabic before its gloss asks for a construction the hadith lacks:
   - a preposition that is not among the three words after the word;
   - a content word that is not within six words (placeholders such as kadha, fulan, al-amr aside).
2. Its English is only its first two italic spans (Lane's signification), found in the translation near the
   word's place.
   - Common verbs (made, took, came) don't count.
   - An English word explained by another word of the hadith doesn't count, when that word has it in its first
     sense and stands nearer to it.
     Example: "roof" is saqf's word, not sama''s.
3. Each Arabic word that a sense shares with the six words around the word adds 5. The corpus's 300 most
   common words don't count.
4. The first sense starts 4 points ahead. A later sense must beat it by 4.

Results:
- Tuned on 80 judged moves, then checked on a fresh seed (6003, 2,479 hadith).
- It moves 1,501 of 61,859 words (2.4%) to a later sense.
- **Of 40 fresh moves, 31 are better, 6 worse and 3 neither.**
  - Better: sawad al-batn "the liver", bayt min qasab "a palace of reed", sab'at ahruf "seven dialects",
    isbal "letting the waist-wrapper hang down".
  - Worse: labbayka sent to lab "affable", ashraf "nobles" to the modern title, habbat khardal "a mustard seed"
    to habbat al-qalb "the heart's core", khatam "a seal ring" to a mare's "ring", rakib "rider" to a palm
    shoot, tawadda'a "made ablution" to "washed the hands of the smell of fat".
- **Counted by uses, the frequent moves are right:**
  - hadith "a tradition" (296 uses), not "new";
  - rasul "a messenger" (70), not "a message";
  - mu'min "a believer" (54);
  - khayr min "better than" (40);
  - bayna "between" (36).
  - In all, 700 of the 743 uses whose sense was judged are better.
- Lane often quotes the hadith itself ("whence the saying of Gabriel ...", "so in the trad. ..."), and the
  Arabic match finds many of these.

Conclusions:
- The picker finds about one in six of the later senses that fix 3 estimated (2.4% of words, against about 14%),
  and about 85% of its moves are right.
- **The fit for it is to mark the likely sense among the marked places, still opening at the start.** Without
  the construction check it is no better than chance.
- App or pipeline work needs the user's go-ahead.

Judged files: `r6sense_judged.json` (80 moves used to tune) and `r6sense2_judged_6003.json` (40 fresh moves).

### Fixes 4-5: Lisan word places

`r5lisan.py` reruns d05's rules with switches on every (root, lemma) of the hadith analyses. The baseline is d05
1.0: 6,509 lemmas with a reliable place (rules head and verb), 830,791 uses. Each switch's changes were sampled
by uses and judged by reading the old and the new place.

A word that is "lost" keeps no reliable place, so the app opens the root's article at its start. A loss is
better when the old place was wrong and the start fits.

| Switch | Changes (lemmas) | Judged: better / worse / same | Uses judged better / worse |
|---|---|---|---|
| dagger: the alif reading first, then the dropped one | 4 moved | 4 / 0 / 0 | 241 / 0 |
| across: a reliable place in a later record first | 4 gained | not judged | |
| phrase: a plain heading before "X al-Y:" | 144 moved | 5 / 14 / 11 | 737 / 6,969 |
| name: a meaning that opens with ism or mawdi' last | 193 lost, 53 moved | 11 / 10 / 9 | 5,802 / 7,881 |
| name2: the same, only when the words name something | 204 lost, 18 moved | 20 / 2 / 20 (of 42) | 8,592 / 1,419 |
| vn: "fa'ala yaf'alu fa'lan" as a reliable place | 136 gained | 4 / 4 / 8 | 632 / 454 |
| nounverb: no noun at its verb; no adverb with al- | 18 lost, 14 moved | 4 / 7 / 1 | 5,116 / 1,994 |
| rootlabel: the vowelled root label is not a place | 29 lost, 31 moved | 5 / 1 / 14 | 457 / 368 |
| verbcase: no noun at a form ending in a fatha | 91 lost, 55 moved | 11 / 5 / 9 | 2,288 / 5,180 |
| verbcase2: verbcase, guarded | 84 lost, 54 moved | 11 / 0 / 8 (of 19) | 2,288 / 0 |

What the judging showed:
- **phrase is worse.** A phrase heading is usually the word's own construct: ba'd al-shay' "part of a thing",
  raht al-rajul "a man's people", 'ird al-rajul "his honour", 'aqib al-na'l "the heel". The later plain heading
  is a rarer sense ("the biting of gnats", "marriage" for bayt) or a place name.
- **name misfires, name2 does not.** Ism also means "noun" or "term", and mawdi' also "the place of". The
  definitions of kull (4,605 uses), baqar, kayfa and jabal open with ism in that sense; those of majlis and jabha
  with mawdi' "the place of" sitting and of prostrating.

  name2 counts a meaning as a name only in these cases:
  - ism followed by a stop or by the kind named: rajul, imra'a, sha'ir, faras, mawdi', qabila, abi and others;
  - mawdi' followed by a stop, bi- or fi;
  - asma', ismani or laqab.

  It removes wrong places such as "Bab: a place" (bab 2,427 uses), "Muslim and Salman: names" (muslim 1,810),
  "'Amal: a man's name" (1,322), "Kathir: a man's name", "Dinar: a name", "Hasan: a sand hill",
  "Kamil: a horse", and "Samn and Samnan: places" for samn "ghee". Its 2 worse moves go from a name to a
  mountain (al-Harith) and to a tribe ('Uthman).
- **vn is half right.** Its errors come from wrong analyses: >abFY, Lisan's "a goat's sickness", given for aba
  "refused" and for abi "my father". It also errs on a verbal noun inside another sense's paragraph (da'wa). Not
  ready.
- **nounverb is worse.** Adjectives are defined by their verb (ghadban and kazim: the definition gives the
  imperfect), and the adverb rule dropped hin's own heading.
- **rootlabel is small and safe.** It moves the edition's vowelled root label (walad:, mala'a:, yawm:) to the first
  definition a few characters on. It sends mala' "the chiefs" from the verb mala'a "filled" to its own heading.
  One worse: walada.
- **verbcase removes verbs that the noun was placed at**:
  - sa' "the measure" at sa'a "bent" (436 uses);
  - ahabb "dearer" at ahabba "the camel knelt" (707);
  - sajad at sajada "submitted";
  - shajar "trees" at shajara "pierced";
  - nazar at nazara "sold on credit";
  - 'ashar at 'ashara "took one of ten".

  It broke words that always end in a fatha: 'inda (4,202 uses), kayfa, subhana. verbcase2 keeps the rule but
  never applies it to:
  - adverbs and interrogatives;
  - a short list of nouns built on a fatha ('inda, kayfa, ayna, tahta, fawqa, bayna, hina, thumma, ma'a,
    qabla, ba'da, duna, subhana and a few more);
  - a form followed by a genitive with the article (subhana llahi).

  It keeps all 11 better moves and none of the 5 worse.

**The four to keep together** (dagger, name2, rootlabel, verbcase2), run as one set:
- 6,195 lemmas keep a reliable place (807,794 uses).
- 314 lose theirs (22,997 uses) and 78 move (13,479 uses): 392 lemmas, 4.4% of the placed uses.
- Of the 85 judged changes behind them, 40 are better, 3 worse and 42 the same.

**End to end, on the test sample:**
- The sample: C's 1,226 rooted right words plus fix 1's words.
- Placed words: 777 before, 762 after.
- 15 lose their place. All 15 places were wrong: a place name, a man's name, a horse, a sand hill or a verb (bab
  5 times, muslim twice, kathir, 'amal, nazar, dar, kamil, hasan, adami, nabit). They now open at the start.
- 6 move. 5 open at the same spot, a few characters on. 1 is slightly worse (walada).
- Precision of the placed words: about 0.81 before, 0.82 after. The share of all words that open the right place
  stays about 46-47%.
- These rules remove misleading places. They do not add right ones.

**Coverage (fix 5) is not solved.** 381 rooted right words still have no place:
- vn adds 136 lemmas (3,143 uses), at half precision;
- across adds 4;
- "a verb's first definition first" (round 3's fourth Lisan item) was not tried.

Scripts: `word-linking-research-scripts/round5/`. Judged samples: `r5lisan_judged.json`, keyed by switch, seed and
Buckwalter lemma.

## In the pipeline (2026-12-23, the user's yes)

Fixes 2 and 4-5 were then written into the pipeline and run on the full data. The user's condition: the
Quran's links do not change.

- **Fix 2: h02 1.13 with `code/pipeline/twin_roots.py`**, step 2e. Only machine-analysed stems move: farahidi,
  CAMeL + Qalsadi, and forms reusing them. Quran forms and the word list never move.
  - 57 (lemma, root) pairs, 2,098 tokens, the same pairs as the research: 1,948 by headings, 6 by the final
    letter, 144 by the hollow rule.
  - Every changed hadith link belongs to a moved token: 2,096 tokens.
  - hadith-roots.csv: 8 rows in, 7 out. Salmone: 2 new root links (Eww, Sww); words.csv 63 rows in, 64
    out, none of them a Quran word's link.
  - Lisan roots.csv: 2 links added (Eww, Sww).
- **Fixes 4-5: d05 1.1**, with dagger, name2, rootlabel and verbcase2 as in `r5lisan.py`.
  - A lemma the Quran uses keeps the 1.0 rules: all 1,696 of the Quran's placed lemmas keep their places.
  - The four rules would have changed 74 Quran lemmas (56 lost, 18 moved; judged 20 better, 1 worse,
    11 the same). They are left for the user to decide.
  - **d05 1.2 (the user's yes, the same day):** the rules apply to the Quran's lemmas too. Only the place
    inside the entry changes: the Quran's roots and lemmas, and the entry each word opens, stay.
  - Hadith-only lemmas: 258 lose a place and 59 move, as in the research. With fix 2, 15 (root, lemma)
    pairs are new and 17 are gone.
  - words.csv: 6,509 to 6,249 places.
