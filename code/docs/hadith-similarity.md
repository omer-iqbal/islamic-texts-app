# Similar hadith: finding them and showing them together (brainstorm, 2026-12-28)

**Status:** decided (omer-Iqbal, 2026-12-28): the published takhrij works come first, as texts (the
decision below). The brainstorm's own matching, from "Similarity is a relation" on, is kept for the
later computed version. Nothing is built.

## Decision: the published works first, a computed version later (omer-Iqbal, 2026-12-28)

Two things are kept apart:

1. **The takhrij works are texts,** brought in from their digitised copies like any other scholarly
   work (a new type of text; the user's yes, 2026-12-28). Their contents make the links: a script
   reads each work's citations once and writes them into `data/text`, and the database only copies
   them.
   - a. **On each hadith,** a list of the works that cite it. Choosing one opens that work's page
     with its list, as a commentary opens today.
   - b. **Each work can also be opened and browsed** as a book.
2. **Later, not now: a computed version,** made with the APIs (hdith.com and the like) and our own
   matching. It is labelled as computed and kept apart from the published works.

### The order (omer-Iqbal, 2026-12-28)

The takhrij works decide which collections come next: the collections they cite most come first,
so that their lists point at hadith in the app.

1. **Musnad Ahmad and Sunan al-Darimi,** to complete the nine. Their text, keys and hadith numbers
   are already in `data/text`. al-Arna'ut's footnotes to Ahmad give about 41,000 links to the Six
   Books on the first day.
2. **The first takhrij work, with the collections it cites most.** Tuhfat al-Ashraf and Ithaf
   al-Mahara share no book: together they give every route in 17 books (the Six Books; Malik,
   Ahmad, al-Darimi, Musnad al-Shafi'i, Ibn al-Jarud, Ibn Khuzayma, Abu 'Awana, al-Tahawi, Ibn
   Hibban, al-Daraqutni, al-Hakim). Each collection still needs its print scanned online and the
   10-page check against the scan (`hadith-sources.md`).
3. **The numbering table grows with each import** (issue 124), since every collection is cited by
   more than one numbering.

**What the works cite beyond the nine.** Every survey work goes beyond the nine:

- the Tuhfa: al-Nasa'i's al-Kubra and 'Amal al-Yawm, Abu Dawud's al-Marasil, al-Tirmidhi's
  al-Shama'il and al-'Ilal;
- Ithaf al-Mahara: the eleven above;
- al-Musnad al-Jami': al-Humaydi, 'Abd ibn Humayd, Ibn Khuzayma, al-Bukhari's al-Adab al-Mufrad and
  three other small works;
- Majma' al-Zawa'id and Ibn Kathir's Jami' al-Masanid: Abu Ya'la, al-Bazzar, al-Tabarani;
- Kanz al-'Ummal: 92 sources.

**The books al-Arna'ut's footnotes to Ahmad cite with a number** (2026-12-28; a name followed by a
number within 45 characters, in `al-risala-1421/*-editor.md`):

| Book cited | Citations |
|---|---:|
| al-Bayhaqi | 12,041 |
| al-Tabarani | 11,775 |
| al-Bukhari (for comparison) | 9,343 |
| Ibn Hibban | 6,445 |
| al-Tahawi | 5,719 |
| al-Nasa'i's al-Kubra | 5,225 |
| Abu Ya'la | 4,578 |
| Ibn Abi Shayba | 4,116 |
| al-Hakim | 3,924 |
| al-Baghawi | 3,635 |
| Abu 'Awana | 3,544 |
| 'Abd al-Razzaq | 3,107 |
| Ibn Khuzayma | 2,922 |
| al-Bazzar | 2,453 |
| al-Tayalisi | 2,404 |
| al-Daraqutni | 2,391 |
| Abu Nu'aym | 2,051 |
| al-Humaydi | 1,245 |
| 'Abd ibn Humayd | 1,148 |
| 'Amal al-Yawm | 1,022 |
| Musnad al-Shafi'i | 907 |
| Ibn al-Jarud | 791 |
| al-Adab al-Mufrad | 772 |

These counts are rough:

- al-Bayhaqi and al-Tabarani each cover several books.
- A name can also be a narrator's.

Their Shamela copies and Sanadset counts are in `hadith-sources.md`.

Still open: the first takhrij work.

### The numberings the works cite, and which we hold (2026-12-28)

A work's links can be followed only through a numbering we hold. `hadith_ref` holds only the
numberings that came with our sources: the print we copy (`print_number`, `print_vol_page`),
sunnah.com's and Sanadset's numbers, and 'Abd al-Baqi's for Muslim. Nothing else has been added,
because nothing has needed it yet. A reader who meets "Ahmad 3/149" or "Tuhfa 8927" in a book
cannot find the hadith. So a concordance of numberings is needed before most takhrij links work.

| Work | Cites a hadith by | Held? |
|---|---|---|
| Fath al-Bari's atraf | al-Bukhari by 'Abd al-Baqi's number | Yes. *Checked*: hadith 1's list points to the same hadith in ours (shared wording 0.38-0.59) |
| *Sahih al-Kutub al-Tis'a* | a number in each of the nine books | Bukhari, Muslim, Abu Dawud and Tirmidhi seen to match on one page; the rest not checked |
| al-Risala's footnotes | a number in each book; the edition is not named | Bukhari and Muslim seem to be ours; the rest not checked |
| al-Musnad al-Jami' | numbers for most; volume and page for the Muwatta', Ahmad (Maymaniyya), Bukhari (Sultaniyya), Muslim (Istanbul 1329), al-Nasa'i (1348) | Partly; the old prints' pages, no |
| Tuhfat al-Ashraf | its own running number per route, with book name and bab number (Sharaf al-Din) | No |
| Dar al-Ta'sil's Bukhari | its own numbers and the Tuhfa number | No |
| Wensinck's *Concordance* | book and bab in old prints; Muslim and the Muwatta' by book and hadith; Ahmad by volume and page | No |
| hdith.com | its own numbers | No. *Checked*: its Bukhari numbers point elsewhere in ours (0-0.03) |
| *Jami' al-Usul*, *Jam' al-Fawa'id*, *Kanz al-'Ummal* | the source's name only | Text matching only |

Each numbering would become a scheme in `hadith_ref`. Each would be filled from a print that gives
both numbers, or by aligning that edition's text with ours, as sunnah.com's and Sanadset's numbers
were. A hadith could then be found by any numbering a book cites.

The user's request (2026-12-28): find hadith that are similar by their matn, give the similarity a
score, and build on it:

1. on every hadith, a list of the similar hadith, with low, medium or high confidence;
2. a separate "virtual collection", with books and abwab, in which each set of similar hadith from
   all the collections appears once: exhaustive, yet studied together;
3. built so that each collection added later joins the same system.

The user's examples of similarity: (1) the same words; (2) one hadith's words a superset of
another's; (3) common words, each adding a few of its own; (4) the same meaning in slightly
different words.

The user's next step (2026-12-28): first find the classical and modern works in which scholars have
already done this (atraf, jam', zawa'id, takhrij), what each covers, and which are digitised.

## What the data gives already (counts of 2026-12-28)

- **The matn is marked word by word** (`hadith_word.part`). 34,231 hadith of the seven collections
  have five or more matn words (1.39 million matn words). About 94% of matn words have a lemma in
  `hadith_morph` (P3's trial run: the numbers can move when h02 is rerun).
- **A probe of shared wording** (a throwaway script, not kept): matn words without vowels, alif, ya
  and ta marbuta folded, word 3-grams; 3-grams found in more than 100 hadith (formulas) were not used
  to find candidates. Containment = shared 3-grams / the shorter hadith's 3-grams.

  | Two matns share | Pairs across collections | Pairs within one |
  |---|---:|---:|
  | almost all (Jaccard 0.9 or more) | 767 | 329 |
  | 90% or more of the shorter one | 1,548 | 507 |
  | 60-90% | 10,352 | 3,464 |
  | 30-60% | 30,742 | 12,876 |

  29-39% of each collection's hadith have a partner in another collection at 60% or more (6-12% at
  90%). With lemmas in place of letters: 3-5 points more (Muslim 6 points fewer).
- **Shared wording finds about half of the real parallels.** Abd al-Baqi's notes to Ibn Majah say
  "fi al-zawa'id" about 1,320 times (al-Busiri: not in the other five books), so roughly 70% of Ibn
  Majah has a parallel there; the probe finds a partner at 60% for 32% (37% with lemmas). Types 3
  and 4 are most of the work.
- **Linking every similar pair snowballs:** connected groups at 60% grow to 167 hadith (270 with
  lemmas), formulas chaining unrelated hadith. At 90% the largest group has 17.
- **Scholars' judgments already in data/text:**
  - Muslim's own grouping of the chains of one hadith: 1,566 Abd al-Baqi numbers carry 4,903 keys.
  - The compilers' back-references after a further chain: *mithlahu* (like it: the same words),
    *nahwahu* (similar), *bi-ma'nahu* (its meaning). About 400 short matns in Muslim and 165 in Abu
    Dawud end so.
  - The al-Risala Musnad Ahmad's editors' notes (`musnad-ahmad-ibn-hanbal/al-risala-1421/*-editor.md`):
    about 44,000 *akhrajahu* and about 41,000 numbered citations into the six books (Muslim 10.5k,
    Bukhari 9.1k, al-Nasa'i 8.6k, Abu Dawud 4.4k, al-Tirmidhi 4.2k, Ibn Majah 3.7k). Two hadith
    cited in one note are parallels in the editors' judgment.
  - Ibn Majah's zawa'id notes: a test set for how many parallels a method finds.
  - The narrator tags (`hadith_narrator`): the Companion at the end of a chain tells the same hadith
    by another chain (*mutaba'a*) from the same meaning from another Companion (*shahid*).

## What scholars have already done (survey, 2026-12-28)

Four research passes and my own checks. A claim marked *checked* was seen on the page named. The
rest is reported by the cited source (Luhaydan, *Turuq al-takhrij*, Shamela 4067; TDV İslâm
Ansiklopedisi; the Shamela book cards). "HF" is the folder id in the Shamela 4 export that
`hc_download.py` reads; "Shamela" is the shamela.ws book id.

**Is the work already done? No, but large parts of it are.** No work groups all seven of our
collections by matn and gives our hadith numbers. Parts of the work exist as numbered links that
a script can read: within one Companion, among the Six Books plus Ahmad; and in the al-Risala
footnotes, across Companions. No work covers type 4 (same meaning, other words) across all the
collections, except the editors' *shahid* notes.

### A. Works that give hadith numbers a script can read (the best sources)

| Work | What it links | Where | Notes |
|---|---|---|---|
| Fath al-Bari, Salafiyya edition: the "atrafuhu" list after each hadith | every other place of the hadith inside al-Bukhari | HF 1455, Shamela 1673 | *Checked* (hadith 1 → 54, 2529, 3898, 5070, 6689, 6953): the Fath al-Bari numbering, the one our Bukhari uses. |
| Muslim, 'Abd al-Baqi's grouping | the chains of one hadith inside Muslim | already in `data/text` | 1,566 numbers carry 4,903 keys. His vol. 5 lists Muslim's hadith shared with al-Bukhari (its digital copy not checked). |
| al-Risala's takhrij footnotes: Musnad Ahmad (in `data/text`), Abu Dawud and Ibn Majah ed. al-Arna'ut, Ibn Hibban's al-Ihsan | the same hadith in other books, by number, labelled: same chain; other routes to the same narrator; a *shahid* from another Companion | Ahmad in `data/text`; Abu Dawud HF 8151 / Shamela 117359; Ibn Majah HF 8128 / Shamela 98138; al-Ihsan HF 1482 / Shamela 1729 | *Checked* (Abu Dawud p. 440): the Bukhari, Muslim, Tirmidhi and Ibn Majah routes, then a *shahid* from another Companion in Bukhari and Muslim. Ahmad's notes: about 41,000 numbered citations into the Six Books. Which edition's numbers each note cites is not stated; check a sample before use. al-Risala's Tirmidhi (HF 1220) and Nasa'i (HF 1197) are in the export, not checked for footnotes. |
| *Sahih al-Kutub al-Tis'a wa-Zawa'iduh* | one entry per hadith, with its number in each of the nine books that has it | HF 542, Shamela 561 | *Checked* (p. 34; the method page, p. 11). Sahih and hasan only, about 8,905 entries (reported). The Ahmad numbers may follow a numbering other than al-Risala's: not checked. |
| Dar al-Ta'sil's Sahih al-Bukhari | each hadith's Tuhfat al-Ashraf number, and the letters of the Six Books that have it | HF 1167, Shamela 1284 | *Checked* on three pages (Ta'sil 351, 352, 3172). Uses its own numbering, so it must be matched to ours by text. The Tuhfa number joins collections only where they also carry it. Our Tawq al-Najat copy has no Tuhfa numbers, although the print is said to have them in the margin. No other Ta'sil collection is on Shamela. |
| al-Musnad al-Jami' (Bashar 'Awwad and others, 1993) | 21 books, about 17,800 entries: each hadith once, with variants, and every source and chain | HF 4648, Shamela 12748 | Grouped by Companion, then the narrator from him: these are version groups, not meaning families. Sources are cited by number, or by volume and page for the Muwatta', Ahmad, Bukhari (Sultaniyya), Muslim (Istanbul) and al-Mujtaba. The Shamela card warns that this copy differs from the print. |
| al-Musnad al-Musannaf al-Mu'allal (same team, 2013) | 23 books, about 19,500 entries, the numbering of each source stated | HF 5251, Shamela 16953 | *Checked* only that the introduction is there. Reported: arranged by topic. If so, it is a ready set of books and abwab across collections: option (a) below. |

### B. Works that cite by book or chapter name only (to be matched by text)

- **The Six Books, by route.** al-Mizzi's *Tuhfat al-Ashraf* covers the Six Books and some
  smaller works. It cites by Companion, then route, with book names and, in Sharaf al-Din's
  edition, bab numbers decoded through his key volume. It is on Shamela (11385) and in OpenITI
  (`0742Mizzi.TuhfatAshraf`). Bashar's 1999 edition gives hadith numbers, but no text copy was
  found. Ibn Hajar's *al-Nukat al-Zirraf* corrects the Tuhfa.
- **Other books, by route.** Ibn Hajar's *Ithaf al-Mahara* covers ten other books, including
  Malik, Ahmad, al-Darimi and Ibn Hibban (Shamela 26324). His *Itraf al-Musnid* covers Ahmad,
  with symbols for twelve other books at the head of each hadith (Shamela 12220).
- **One entry per hadith, by topic.** Ibn al-Athir's *Jami' al-Usul* covers al-Bukhari, Muslim,
  the Muwatta', Abu Dawud, al-Tirmidhi and al-Nasa'i, with variants under one entry (Shamela
  25800, OpenITI). It is the classical arrangement nearest the virtual collection. It lacks Ibn
  Majah, and its numbers are in the editors' notes, which differ between editions. al-Rudani's
  *Jam' al-Fawa'id* covers 14 books and 10,131 hadith, by source name only (Shamela 36446).
- **The two Sahihs.** al-Humaydi's and 'Abd al-Haqq's *Jam'*, and *al-Lu'lu' wa-l-Marjan* (1,906
  agreed hadith; al-Bukhari by book and chapter).
- **Large compilations, cited by symbol.** Ibn Kathir's *Jami' al-Masanid*, *Kanz al-'Ummal*,
  al-Suyuti's *Jam' al-Jawami'*, *Mishkat*, *al-Masabih* and *al-Taj*.
- **What is not in the others.** al-Busiri's *Misbah al-Zujaja* (Ibn Majah against the other
  five) is a test set. For collections added later: *Majma' al-Zawa'id*, *Kashf al-Astar*,
  *Mawarid al-Zam'an*, *Ithaf al-Khiyara*, *al-Matalib al-'Aliya*.
- **Indexes, not groupings.** Wensinck's *Concordance* (nine books, by book and bab), *Miftah
  Kunuz al-Sunna*, and Zaghlul's *Mawsu'at Atraf al-Hadith* (150 books, alphabetical; not on
  Shamela).

### C. Takhrij databases

- **hdith.com:** a free API with no key, 120 requests a minute, 10,000 a day; it asks for credit
  and a link for each item shown.
  - It holds 68,903 "takhrij groups" over 33 books (276,353 hadith). *Checked*: the group for
    "innama al-a'mal" has 54 narrations in 19 books.
  - Its numbers are not ours. Its Bukhari numbers for that hadith are 1, 54, 2442, 3755, 4873,
    6450 and 6703, against the Fath al-Bari 1, 54, 2529, 3898, 5070, 6689 and 6953. Its Muslim
    numbers are 4970–4971, against 'Abd al-Baqi's 1907. So it must be matched by text.
  - It does not say where its groups come from.
  - Usable as a cross-check, or as a seed after matching by text.
- **Dorar:** an API that needs a token. Its terms forbid bulk extraction and storage, allow
  caching for at most 24–48 hours, and require calls from a server (*checked*). So it is a
  link-out only. Its takhrij terms (*bi-lafzihi*, *bi-nahwihi*, *bi-ma'nahu*, *mukhtasaran*,
  *mutawwalan*, *mulaffaqan*) map onto the user's four types: good labels for ours.
- **KITAB text reuse (passim over OpenITI):** CC BY-NC-SA, 10 GB of alignments between pairs of
  books, by character offsets, with no hadith numbers. It finds only near-exact reuse.
- **No data access:** Jami' Khadim al-Haramayn (Harf), IslamWeb, hadithportal, the Jami' al-Kutub
  al-Tis'a app. At most, manual checks.
- **No published set of "same hadith" pairs** was found in the research literature.
- **Shamela's roadmap** (second half of 1448) plans takhrij services for all hadith books and a
  developer download.

### What this changes

- **Scholars' links become one more signal,** and the strongest, beside the alignment. Ranked by
  value for the work: the al-Risala footnotes (the only source across Companions, labelled),
  *Sahih al-Kutub al-Tis'a*, Fath al-Bari's atraf, Muslim's grouping, and al-Musnad al-Jami'.
- **They also test the method:** the share of the scholars' pairs that the alignment finds.
- **For books and abwab:** al-Musnad al-Musannaf al-Mu'allal or *Jami' al-Usul* (option a), if
  the user wants a classical arrangement.

## Similarity is a relation, not only a number

| The user's type | Relation shown | The scholars' words |
|---|---|---|
| 1. same words | Same words | *bi-lafzihi*, *mithlahu* |
| 2. superset | Longer version / Shorter version (directed) | *mutawwalan* / *mukhtasaran*; al-Bukhari's pieces of one hadith under several chapters |
| 3. common words, each adds | Shares most words | a *ziyada* on each side |
| 4. same meaning | Same meaning, other words | *bi-nahwihi*, *bi-ma'nahu* |

A second axis on every pair: the same Companion, another Companion, or not known.

Traps: nearly the same words with the opposite meaning (a negation added); the same topic is not
the same hadith (two different hadith on wudu). Topic links would be another feature.

## The score: a profile of each pair, then a confidence

- **Alignment** of the two matns word by word, in order (a diff, not a bag of words), at rising
  levels: vowelled form, letters, folded spelling, lemma, root. It gives the share of each hadith
  found in the other, and so the relation: both 0.95 or more, the same words; A covered 0.9 or more
  and B not, A is the shorter version; both 0.4-0.9, shares most words. Order also finds al-Bukhari's
  pieces inside the whole.
- **Meaning:** sentence embeddings of the Arabic matn, perhaps the English as a second view. The
  only signal for type 4. In the pipeline, on the PC; it needs a model installed (the user's yes).
- **The chain:** the same Companion counts for; shared narrators near the Companion count strongly.
- **A scholar's verdict:** Muslim's grouping, a compiler's *mithlahu*, an editor's citation, a
  classical atraf or jam' work (the survey above). The strongest signal, shown as "confirmed by".
- **The user's verdict** from the app overrides everything.

Confidence, by rules first (tuned later on a hand-labelled sample):

- **High:** confirmed by a scholar; or the same words, or one inside the other, on a matn long enough.
- **Medium:** shares most words; or a strong meaning score with the same Companion.
- **Low:** the meaning score alone, partial overlap, or a short matn.

The reader sees the relation and why ("Longer version · same Companion · in Ahmad's takhrij"); the
number only in a details view.

**Before comparing** (for comparing only; the stored text never changes): leave out the formulas,
found by frequency; leave out the compiler's comments and grading lines (al-Tirmidhi's are marked in
`hadith_paragraph`); a chain ending *mithlahu* takes the matn it points to, with the compiler's
label; a matn under about 8 words counts only as an exact match from the same Companion.

## Groups, for the virtual collection

- **A head per group:** the fullest version, which the others are inside or mostly share. A hadith
  joins only if it links to the head at medium or above and to most members: no snowball.
- **Two levels:** a version group (the same Companion: "one hadith" as the muhaddithun count) inside a
  meaning family (the same meaning from other Companions). The virtual collection lists families;
  opening one shows its versions by Companion.
- **Composite hadith** (Jibril's questions, the Farewell Sermon) hold short ones that also stand
  alone. Each hadith is in exactly one group, with "part of" links to the others.

## The virtual collection

Its books and abwab, three ways:

- **a. A classical arrangement** that already lists each hadith once with all its places (candidates in the survey above:
  al-Musnad al-Musannaf al-Mu'allal, or Jami' al-Usul, which lacks Ibn Majah).
- **b. Our own:** map the collections' chapter titles onto one tree; a group goes where most of its
  members are.
- **c. Both:** the classical arrangement where it covers, (b) for the rest. Suggested.

On screen: the head in full, each other version as a diff against it (its extra words marked, what
it lacks shown as "shorter"), with collection, number, Companion and grading; the diff is display
only. A check script: every hadith of every collection appears exactly once. A hadith study plan
could take the virtual collection as its scope, with one hadith and its versions as the unit.

## On each hadith

At the foot of the Hadith screen, "Similar hadith (12)": High, then Medium; Low behind "Show more".
A row: the relation, the Companion note, the reference ("Muslim 2564"), the opening words. A tap
opens it; "Compare" shows the two with the differences marked. "Same hadith" and "Not similar" save
the user's verdict and send it back by the path of the user's translations (export,
`data/overrides`, `data/text`).

## Built to grow

- **A script decides once** and writes `data/text/hadith-similar/`: `pairs.csv` (keys, fingerprints,
  relation, scores, evidence, confidence, method version), `groups.csv`, `decisions.csv` (the user's,
  signed omer-Iqbal). The database step only copies and checks.
- **A new collection** is compared with an index of the others (shingles for words, embeddings for
  meaning). Old pairs do not change: no full rerun. 35k hadith can be compared pair by pair; at
  Sanadset's scale (650k) an approximate index is needed.
- **Stable group ids:** a new hadith joins a group or starts one; a merge leaves a pointer, so notes
  and plans that name a group still work.
- **Changed text is caught:** the key map's fingerprint on each pair flags pairs whose text changed.
  A new method version lists what it would change; nothing is overwritten without the user's yes.

## Order of work

1. The scholars' links already in `data/text`: Muslim's groups, the compilers' *mithlahu*, and
   al-Risala Ahmad's footnotes, which link the other six through Ahmad. Then, with the user's yes,
   the works in table A, starting with the Fath al-Bari atraf and *Sahih al-Kutub al-Tis'a*.
2. The clean-up for comparing and the alignment: feature 1 at High and Medium.
3. Tests: the scholars' pairs and Ibn Majah's zawa'id for how much is found; a read sample (excerpt
   limits) for how much is right, per relation.
4. The Companion of each chain (the last narrator named; simpler than the full rijal linking).
5. The meaning model, after measuring what it adds on the scholars' pairs.
6. Groups and the virtual collection's books and abwab.

## Decisions for the user

1. "One hadith" in the virtual collection: the same Companion, or the same meaning across
   Companions? (Suggested: both levels.)
2. Books and abwab: a classical arrangement, our own, or both?
3. May the pipeline install and use a model for meaning, and use the English as a signal?
4. ~~Texts or only links?~~ Answered (omer-Iqbal, 2026-12-28): texts, browsable, and their links
   made from them. Which works, and in which order, is still open (each download needs the user's yes).
5. ~~hdith.com~~ Answered: later, in the computed version only.

Questions 1-3 belong to the computed version and wait for it.
