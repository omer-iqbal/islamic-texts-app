# Similar hadith: finding them and showing them together (brainstorm, 2026-12-28)

**Status:** a brainstorm only. Nothing is built. The decisions at the end wait for the user.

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
  classical atraf or jam' work (below). The strongest signal, shown as "confirmed by".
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

- **a. A classical arrangement** that already lists each hadith once with all its places (the survey
  below says which exist and what they cover).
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

1. The clean-up for comparing, the alignment, and the scholars' signals already present (Muslim's
   groups, *mithlahu*): feature 1 at High and Medium.
2. Tests: Ibn Majah's zawa'id for how much is found; a read sample (excerpt limits) for how much is
   right, per relation.
3. The Companion of each chain (the last narrator named; simpler than the full rijal linking).
4. The meaning model, after measuring what it adds on the zawa'id set.
5. Groups and the virtual collection's books and abwab.
6. Classical works as confirmation (the survey below).

## Decisions for the user

1. "One hadith" in the virtual collection: the same Companion, or the same meaning across
   Companions? (Suggested: both levels.)
2. Books and abwab: a classical arrangement, our own, or both?
3. May the pipeline install and use a model for meaning, and use the English as a signal?
4. Which classical works to import as texts (a new kind of text: the user's call under `CLAUDE.md`)?
