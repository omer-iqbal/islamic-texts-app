# Study module: ideas (2026-12-11)

Status: ideas only, nothing built. Waiting for your choice of first slice.

**Recommendation.** Start with three pieces that replace your Anki and
Google Sheet routine:

1. A reading plan with a page log and a "difficult" flag.
2. One review queue for hadith, with your own translation shown as the
   standard.
3. A "this word elsewhere" concordance, with word cards that show a
   different context at each review.

All your data lives in a new `study.sqlite`, apart from the generated
databases.

Counts below come from `output/content/content.sqlite` and
`code/app/assets/bundle.json` as of 2026-12-11.

## 0. What the app already has

| Area | Data | Count | Shown today on |
|---|---|---|---|
| Quran text | ayahs, words with page and line | 6,236 ayahs; 77,432 words on 604 pages | Mushaf, Verse |
| Morphology (QAC) | segments with POS, lemma, root, features | 128,219 segments; 4,832 lemmas; 1,642 roots | Word |
| Lemma frequency | stem occurrences per lemma | 1,994 lemmas occur once; 1,407 occur 2-4 times; 924 occur 5-19 times; 507 occur 20+ times | (not shown) |
| Root families | lemmas per root | 2.8 on average, 22 at most | (not shown) |
| Lane | entries, passages, "see ..." references | 5,315 entries; 48,100 passages; 26,997 references | Word, Dictionary |
| Word to Lane | stem to its own passage | 49,420 links (91.6% of stems reach their own passage) | Word |
| Translations | Quran | 6 (Pickthall, Sahih Intl, Wahiduddin, Yusuf Ali; 2 Urdu) | Verse |
| Hadith | 7 collections | 34,870 hadith: Bukhari 7,380, Muslim 6,355, Nasa'i 5,757, Abu Dawud 5,274, Ibn Majah 4,341, Tirmidhi 3,937, Muwatta 1,826 | Collection, Hadith |
| Isnad and matn | words marked isnad or matn | 92% of hadith split; 1.47M matn words, 0.78M isnad words | Hadith (isnad lighter) |
| Hadith words | analysis per word, Lane links | 98% of 2.39M stems have a lemma; 1.70M words reach a Lane passage | Word |
| Hadith English | one translation per collection | 7, all "private build only" by licence | Hadith |
| Narrators | name mentions in the isnad | 201,583 mentions, 14,686 spellings; **not shipped to the app**, no biographies | (not shown) |
| Numbering | reference schemes | sunnah.com, in-book, print volume/page, print number, Abd al-Baqi | Hadith |

What is missing for study:

- **No reverse index.** The app goes from a hadith word to its analysis, but
  it cannot list the hadith that use a lemma. A lemma-to-hadith index has
  about 1.46M (lemma, hadith) pairs, or 1.05M if isnad words are left out.
  This is a pipeline addition; it needs no new source.
- **The lemma keys differ.** 96.5% of hadith stems analysed from Quran
  forms use QAC lemma keys. Only 31% of stems analysed by farahidi do.
  1.19M stems come from each route. Matching on the Arabic lemma, 3,015 of
  the Quran's 4,817 lemmas occur in hadith, with a median of 13 hadith
  each. Cross-text links must join on a normalised Arabic lemma plus
  root, not on the Buckwalter key alone.
- **Almost no user state.** The app stores only the last page, the theme
  and the two text sizes, all in SharedPreferences. Notes are designed
  (plan 3.4, 3.5) but not built.

## 1. Use cases

### 1.1 Your routine today, and what the app should do instead

| You do today | What is clunky | In the app |
|---|---|---|
| **Reading goal.** 2 Quran pages a day, to finish in a year. You study the translation and unfamiliar words, note difficult pages, and log progress in a Google Sheet. | Logging is manual and separate from reading. Difficult pages live in a separate note. Nothing tells you whether you are ahead or behind. | A **reading plan**: you set "2 pages a day" or "finish by a date" and the app works out today's pages. A tick on the page logs it. A flag marks it difficult, and flagged pages come back for revision on a schedule. The Sheet becomes a progress screen plus a CSV export. |
| **Hadith in Anki.** You rate Hard, Good or Easy; your rules bring a card back in days, months, years or never. You add your own translation and notes and tag those cards. Weekly counts go in the Sheet. | Cards are copies of the text, cut off from the words, Lane and the other numbering schemes. Your translation stays in Anki. Counts are typed by hand. | A **hadith review queue** whose card *is* the hadith screen: Arabic first, English and your notes on reveal, every word tappable. Rating buttons follow your rules, plus "Retire". **Your translation** is saved on the hadith, shown first and credited to you, and can be filtered ("all hadith I translated"). Weekly counts come from the review log. |
| **Difficult words as Anki cards.** | A bare word, or one sentence, is too little context. | **Words are learned through their uses.** From the Word screen, "Elsewhere" lists every Quran verse and hadith with the same lemma or root. "Learn" makes a card keyed on the lemma; each review shows it in a *different* verse or hadith, preferring ones you have read. |
| **Hifz** with Anki and Tarteel; you study the translation and words of the surahs you memorise, out of order. | (Testing in Tarteel is fine.) Pre-study of a surah's vocabulary is manual. | A **surah vocabulary pack**: the lemmas of a surah or page range that you have not learned yet, in order of first use, added to your word cards in one tap. Memorisation testing stays in Tarteel. |

### 1.2 How others study, and which fit you

You already read grammar and Lane fluently, so the useful methods are
about vocabulary in context, reading volume and retention, not drills.

| Who studies how | Method | Fits a serious learner on a phone? |
|---|---|---|
| Anki users | Spaced repetition. Anki's FSRS scheduler (built in since 23.10) predicts recall and aims at a retention you choose, such as 90%. | **Yes.** It is the engine for hadith, words and difficult pages. |
| Quranic Arabic courses | **Vocabulary by root**: learn a root, then its family of forms. | **Yes.** Lane is ordered by root. The data has 1,642 roots and 2.8 lemmas per root on average. |
| Frequency courses ("80% of Quran words") | Learn the most frequent words first. | **Partly.** You know most frequent words already. Frequency is useful as a *view*: how much of a page you know. |
| LingQ and reading apps | **Known-word tracking.** Each word is new, learning or known, and every text shows its share of unknown words. | **Yes.** Per lemma: it shows which words on today's pages are new to you. |
| Sentence-mining learners (Refold, Clozemaster) | Cards made from real sentences you met while reading, often as cloze (gap) cards. | **Yes.** Every verse and hadith is a ready sentence with word analysis. |
| Hifz schools | **Sabaq / sabqi / manzil**: the new lesson, recent revision, then old revision in a cycle. | **Yes,** as a pattern for revising what you read: new pages, last week's pages, older flagged pages. |
| Readers using Readwise | **Resurfacing** highlights and notes from past reading. | **Yes.** "Last week" and "random notes" views. |
| Students of a shaykh | Reading a hadith with its grammar (i'rab) and a commentary. | **Partly.** The Word screen already gives the analysis; commentaries need new sources (parked). |
| Teachers and khatibs | **Preparing a lesson**: collect verses, hadith and dictionary passages on a theme, then export. | **Partly.** Useful if you teach; otherwise it is a lighter form of notes. |
| Students of rijal | Studying narrators and chains. | **Needs a new source** (narrator biographies). The names are extracted but not shipped. |
| Matn memorisers (Forty Nawawi, Umdat al-Ahkam) | Memorise a fixed list of hadith. | **Needs a list** (small; you could build it yourself as a collection). |

Sources: [FSRS for Dart (pub.dev)](https://pub.dev/packages/fsrs),
[LingQ statuses](https://lingq-support.groovehq.com/help/can-you-explain-a-lingqs-status),
[sabaq, sabqi and manzil](https://www.quransheikh.com/quran-hifz-revision-schedule/).
The other rows are well-known practice and were not looked up.

## 2. Ideas

Effort: **S** is up to one working session, **M** is 2-4 sessions, **L**
is more, or needs pipeline work and a phone check of several screens.
Value is to you, judged from section 1.1.

| # | Idea | Effort | Value | New source? |
|---|---|---|---|---|
| 1 | Study store: notes, marks, backup | M | High (all others need it) | No |
| 2 | Reading plan and daily log | S-M | High | No |
| 3 | One review engine (FSRS) | M | High | No |
| 4 | Hadith review deck | M | High | No |
| 5 | Your translation as the standard | M | High | No |
| 6 | "Elsewhere": lemma and root concordance | M-L | Very high | No (pipeline index) |
| 7 | Word cards with rotating context | M | Very high | No |
| 8 | Root family view | S-M | Medium-high | No |
| 9 | Known words and page coverage | M | Medium-high | No |
| 10 | Surah or page vocabulary pack | S (after 9) | Medium | No |
| 11 | Self-tests: cloze and meaning | M | Medium | No |
| 12 | Progress views and CSV export | S-M | Medium-high | No |
| 13 | "Last week" revision and resurfacing | S | Medium | No |
| 14 | Quran quotations in hadith, both ways | M-L | Medium-high | No (pipeline script) |
| 15 | Collections for lesson preparation | M | Medium | No |
| - | Narrator study, commentaries, Arabic lexicons | L | - | **Yes** (parked or later) |

### Idea 1. Study store: notes, marks and backup

- **Does:** keeps all your data in `study.sqlite`, with these parts:
    - notes on a verse, word, page, hadith or Lane passage (Markdown, any
      language, plan 3.4);
    - marks: "difficult", "bookmark" and free tags;
    - a backup that exports the whole file to the phone's share sheet and
      imports it back.
- **Builds on:** the stable keys the app already uses: `2:255`,
  `2:255:3`, page numbers, `bukhari:1`. Also the notes design in plan
  3.4 and 3.5.
- **New state:** `note`, `mark`, `meta` (section 3.3).
- **Effort:** M. **Value:** everything else stands on it. Today an
  uninstall would lose nothing; afterwards it would lose your work, hence
  the backup.
- **Risks:**
    - Key stability across rebuilds. Hadith keys follow the print number
      (Bukhari) or print order (Muslim), so also store the sunnah.com
      number as a fallback. Lane passages need a source key, not
      `dict_segment.id`.
    - Sync is Phase 4, so until then the phone holds the only copy.

### Idea 2. Reading plan and daily log

- **Does:**
    - You set a goal, such as "Quran, 2 pages a day from page 1", "finish
      by 2027-12-11", or "Bukhari, 50 hadith a week".
    - The app shows today's target and whether you are ahead or behind.
    - On the Mushaf page, a tick in the header logs the page as read and a
      flag marks it difficult (with an optional note).
    - Hadith are logged the same way from the Hadith screen.
- **Builds on:** Mushaf and Hadith screens, `ayah.page`, hadith order
  (`seq`, `book_no`), and the existing `last_page`.
- **New state:** `plan`, `read_log`; marks from idea 1.
- **Effort:** S-M. **Value:** high. It replaces the Sheet for reading.
- **Risks:**
    - An automatic "read" (for example after 30 s on a page) would log
      pages you only passed through. An explicit tick is safer.
    - Plans that run behind should not nag. Show the new date you would
      finish on, not a lost streak.

### Idea 3. One review engine (FSRS)

- **Does:** one scheduler for every kind of card: hadith, word (lemma),
  difficult page, verse. The ratings are Again, Hard, Good and Easy, plus
  **Retire** (never again). You choose a target retention, or your own
  fixed rules if you prefer them (open question 2). A "Today" screen shows
  what is due, per kind.
- **Builds on:** nothing on screen; a pure-Dart scheduler with unit tests.
- **New state:** `card`, `review_log`.
- **Effort:** M. **Value:** high. It is the core of ideas 4, 7 and the
  revision of difficult pages.
- **Risks:**
    - The FSRS package (`fsrs` on pub.dev, pure Dart) is a new dependency
      that needs your OK. Writing the scheduler ourselves is about 200
      lines but has to be tested.
    - Too many due cards after a break. Use a daily cap and "spread the
      backlog over N days".

### Idea 4. Hadith review deck

- **Does:**
    - You add one hadith, a chapter or a book to the deck from the
      Collection or Hadith screen.
    - The review card is the Hadith screen in "review mode": the matn
      first, the isnad folded, and the English plus your note hidden until
      you tap "Show".
    - You rate it, and swipe to the next due card.
    - Optionally, the history of your existing Anki deck is imported.
- **Builds on:** Hadith screen, `hadith_ref` (to match Anki cards by
  sunnah.com number), isnad/matn marks, Word screen.
- **New state:** `card` with kind `hadith`, `review_log`, and an Anki
  import map (used once).
- **Effort:** M, plus S for the Anki import. **Value:** high. It is your
  main daily routine.
- **Risks:**
    - The Anki import needs your export file and a reliable number on each
      card.
    - In 8% of hadith there is no isnad/matn split, so the whole text shows.
    - Long hadith need scrolling during review.

### Idea 5. Your translation becomes the standard

- **Does:**
    - The Hadith screen (and the Verse screen) gets "My translation" and
      "My note" editors.
    - Your translation is shown first, marked as yours, with the published
      one a tap away.
    - It sets a mark, so "all hadith with my translation" is one filter,
      and those hadith can form a review list of their own.
- **Builds on:** plan 3.5, the `user_translation` overlay. It never
  overwrites source text.
- **New state:** `user_text` (kind, target, language, body,
  checked_against). Later it is exported to `data/overrides/` so that a
  rebuild and a fresh install carry it.
- **Effort:** M. **Value:** high. Also, every English hadith translation
  is licensed "private build only". Your own translation is the one text
  a public release could ship without asking anyone.
- **Risks:**
    - Typing long Arabic-English text on a phone is slow. The Windows build
      of the app (plan 3.5) is better for long work.
    - Exporting to Git makes your translations part of the repository (open
      question 5).

### Idea 6. "Elsewhere": lemma and root concordance

- **Does:**
    - From the Word screen, "Elsewhere (N)" opens a list of every
      occurrence of the word's lemma:
        - first in the Quran: verse key, the verse with the word
          highlighted (KWIC lines);
        - then in hadith, grouped by collection, Bukhari and Muslim first.
    - A switch widens the list to the whole root.
    - Filters: matn only, a collection, "hadith I have read", "in my deck".
    - Tapping a line opens the verse or hadith at that word.
- **Builds on:** `morph.lemma_bw` and `word_root` for the Quran;
  `hadith_morph` (lemma, root) for hadith; the Word, Verse and Hadith
  screens.
- **New state:** none of yours. It needs a **pipeline** table in
  `hadith.sqlite`: lemma (normalised Arabic + root) to hadith keys and word
  positions, packed. That is about 1.0-1.5M pairs, an estimated 5-10 MB.
  It also needs an index on `morph(lemma_bw)` in `content.sqlite`.
- **Effort:** M-L (pipeline, `app_bundle.py`, one screen). **Value:**
  very high. It is exactly your use case 3, and nothing else in the app
  connects the Quran with hadith yet.
- **Risks:**
    - Hadith analyses are machine-made (farahidi, CAMeL), so some lines
      will be wrong. Show the source of each analysis, as the Word screen
      does.
    - The lemma keys differ between analysers (section 0); join on the
      normalised Arabic lemma and measure the match in the script's report.
    - Very frequent lemmas (for example "qala") have tens of thousands of
      lines, so the list must page and filter.
    - The APK grows.

### Idea 7. Word cards with rotating context

- **Does:**
    - "Learn" on the Word screen makes a card for the **lemma**, not the
      word form.
    - The front shows one verse or hadith with the word highlighted. Each
      review picks a different one, preferring texts you have read or have
      in a deck.
    - The back shows the Lane passage linked to *that* occurrence, the
      other passages of the root, and your own gloss.
    - You can pin a context you like.
- **Builds on:** idea 6's index, `lane_word_link` and
  `hadith_analysis_link` (the passage for each occurrence), Lane
  "see ..." references, Word screen.
- **New state:** `card` with kind `lemma`; `review_log.context_key` (which
  usage was shown); `note` for your gloss.
- **Effort:** M (after 3 and 6). **Value:** very high. It fixes the
  "not enough context" problem with your Anki word cards.
- **Risks:**
    - Same-lemma words can have different senses. Your gloss can name the
      sense, and a card per sense can come later.
    - A context from a wrong machine analysis. Prefer Quran (QAC, checked
      by hand) and Quran-form hadith analyses.

### Idea 8. Root family view

- **Does:**
    - A Root screen, reached from the Word and Dictionary screens.
    - It lists every lemma of the root in the Quran, with counts and
      verb forms, then the extra lemmas that appear only in hadith.
    - Each lemma carries its Lane headword passage and your status
      (new, learning or known).
    - Tapping a lemma opens "Elsewhere".
- **Builds on:** `morph`, `lemma`, `root`, `dict_entry`, `dict_segment`
  headwords, and `lane_word_link` to pick each lemma's passage.
- **New state:** none, or lemma status from idea 9.
- **Effort:** S-M. **Value:** medium-high. It is the classical way to
  learn, and Lane is already ordered by root.
- **Risks:**
    - Disputed roots (`word_root` has several rows for some words):
      show both, labelled.
    - Hadith-only lemmas come from machine analysis.

### Idea 9. Known words and page coverage

- **Does:**
    - Each lemma has a status: new, learning, known or ignored (ignored is
      for names and particles).
    - The Verse and Hadith screens tint the lemmas you have not learned.
    - The Mushaf header shows "known: 94% of this page".
    - A bulk start: "mark every lemma that occurs 20+ times as known", or
      "mark every lemma of surahs 1 and 78-114 as known".
- **Builds on:** `morph` (lemmas per page through `word.page`),
  `hadith_morph`, lemma frequency.
- **New state:** `lemma_status`.
- **Effort:** M. **Value:** medium-high. It tells you what to pre-study
  and shows real progress.
- **Risks:**
    - Setting up 4,832 lemmas is tedious without the bulk start.
    - Tinting words on the Mushaf page touches the glyph spans and the
      page-turn performance work, so keep tinting to the Verse and Hadith
      screens.

### Idea 10. Surah or page vocabulary pack

- **Does:** for a surah, a page range or today's plan pages, it lists the
  lemmas you have not learned, in order of first use, each with its count
  in the Quran. "Add all to cards" is one tap. This is the pre-study for
  hifz (sabaq) and for the reading plan.
- **Builds on:** ideas 7 and 9, `morph`, `word.page`.
- **New state:** none beyond idea 9.
- **Effort:** S once 9 exists. **Value:** medium. It covers your use
  case 4 without touching Tarteel.
- **Risks:** few.

### Idea 11. Self-tests: cloze and meaning

- **Does:** test modes that use your cards:
    - **cloze:** a verse or hadith with one of your learning words hidden;
      you recall it, then reveal;
    - **meaning:** the word in context; you recall the gloss;
    - **root:** which root, and which verb form.
- **Builds on:** ideas 3 and 7, morphology (verb forms are in the QAC
  `features`).
- **New state:** card variants, or `review_log.mode`.
- **Effort:** M. **Value:** medium. Recognition in context (idea 7) does
  most of the work; cloze adds active recall.
- **Risks:** it can feel like drill. Keep it optional.

### Idea 12. Progress views and CSV export

- **Does:**
    - Week by week: pages read, hadith read, hadith reviewed, new cards,
      words learning and known.
    - The share of Quran words you know, weighted by frequency.
    - A calendar strip of the days you studied.
    - CSV export, in case you still want the Sheet.
- **Builds on:** `read_log`, `review_log`, `lemma_status`.
- **New state:** none (computed).
- **Effort:** S-M. **Value:** medium-high. It replaces the Sheet.
- **Risks:** charts need a package or hand-drawn painting; simple bars in
  `CustomPaint` are enough.

### Idea 13. "Last week" revision and resurfacing

- **Does:** a screen with the last 7 days' pages and hadith, flagged and
  noted items first. You re-read them or rate them for review. Each day it
  also brings back one random old note or translation of yours.
- **Builds on:** `read_log`, `mark`, `note`.
- **New state:** none.
- **Effort:** S. **Value:** medium. This is the sabqi step for reading,
  not memorisation.
- **Risks:** it overlaps with the review queue. It could become a filter
  on the Today screen instead of a screen of its own.

### Idea 14. Quran quotations in hadith, both ways

- **Does:**
    - The Verse screen shows "Quoted in 12 hadith" and lists them.
    - The Hadith screen highlights quoted verses and links to them.
- **Builds on:** Quran word text, hadith words, plan 9.2 step 7 (planned,
  not built).
- **New state:** none of yours. A pipeline script finds the quotations by
  matching word sequences; the table goes to `hadith.sqlite`.
- **Effort:** M-L. **Value:** medium-high. It gives the verse context
  for hadith and the reverse.
- **Risks:**
    - Short quotations (2-3 words) match by chance; it needs a minimum
      length and a review list.
    - Variant readings in hadith.

### Idea 15. Collections for lesson preparation

- **Does:** named, ordered lists of verses, hadith, Lane passages and
  notes ("Patience", "Friday khutbah"). You can reorder them and export
  them as Markdown with the Arabic, the translation and your notes.
- **Builds on:** idea 1, all content screens.
- **New state:** `collection`, `collection_item`.
- **Effort:** M. **Value:** medium. It is high if you teach, and it is
  also how you would build a "Forty hadith" list yourself.
- **Risks:** export of licensed translations; keep exports personal.

### Ideas that need new sources (not in any slice now)

- **Narrator study:**
    - The narrator names are extracted (201,583 mentions) but not shipped.
    - Biographies and grading need a rijal source.
- **Commentaries and Arabic lexicons:** parked, as in the plan.
- **Hadith grading** (sahih, hasan, da'if) per hadith, for Tirmidhi, Abu
  Dawud and the others: none of the current sources is checked for this.

## 3. Recommended first slice

Three pieces, built in this order. Each one is useful on its own.

| Step | Ideas | Effort | Replaces |
|---|---|---|---|
| A | 1 (store, marks, notes, backup) + 2 (reading plan and log) | M | The Google Sheet for reading; the separate list of difficult pages |
| B | 3 (review engine) + 4 (hadith deck) + the core of 5 (your translation shown first) | M-L | Anki for hadith |
| C | 6 ("Elsewhere") + 7 (word cards with rotating context) | M-L | Anki word cards |

If you want only two, take A and B: they replace tools you use every day.
C has the most new value but needs a pipeline step first.

### 3.1 Screens

The sketches are in English; the app stays right to left.

**Home** gains a Today card above the Library:

```
+--------------------------------------------+
| Today                                 Sat  |
|  Quran plan    p. 51-52   [ 1 of 2 done ]  |
|  Hadith due    14  (3 new)       [Review]  |
|  Words due      6                [Review]  |
|  Difficult pages to revisit   2            |
+--------------------------------------------+
| Library                                    |
|  Quran                                     |
|  Sahih al-Bukhari                          |
|  ...                                       |
+--------------------------------------------+
```

**Mushaf page header**: a tick and a flag, next to the page number.

```
+--------------------------------------------+
| [x]  [flag]     al-Baqarah  juz 1   p. 51  |
|                                            |
|            (15 mushaf lines)               |
```

The tick logs the page as read. A long press on the flag opens a short
note ("why difficult").

**Hadith review mode**: the Hadith screen with a bar at the bottom.

```
+--------------------------------------------+
| X                    Review  14 left       |
| Bukhari 52 . (book) . (chapter)            |
| > isnad (folded)                           |
| [ matn in Arabic, every word tappable ]    |
|                                            |
|            [ Show translation ]            |
|--------------------------------------------|
| My translation (shown first once written)  |
| Muhsin Khan (tap to show)                  |
| My note . tags                             |
|--------------------------------------------|
| [Again] [Hard] [Good] [Easy]    [Retire]   |
|  1d      3d     12d    40d                 |
+--------------------------------------------+
```

The intervals under the buttons are examples; they come from the
scheduler.

**Word screen** gains two buttons under the analysis:

```
| [Learn this word]   [Elsewhere: 41 Quran . 286 hadith] |
```

**Elsewhere**: a concordance list.

```
+--------------------------------------------+
| X   Elsewhere: lemma  (root: switch)       |
| [Quran 41] [Bukhari 60] [Muslim 52] [...]  |
| [ ] matn only   [ ] read by me             |
|--------------------------------------------|
| 2:153  ... word highlighted in its verse   |
| 3:200  ...                                 |
| Bukhari 1469  ... word highlighted ...     |
+--------------------------------------------+
```

**Word card review**:

```
+--------------------------------------------+
| front: a verse or hadith, one word marked  |
|        (a different one each review)       |
|               [ Show ]                     |
| back:  lemma . root . form                 |
|        Lane passage for this occurrence    |
|        My gloss                            |
|        [Pin this context]                  |
| [Again] [Hard] [Good] [Easy]    [Retire]   |
+--------------------------------------------+
```

### 3.2 Navigation

- **Entry points:**
    - Home shows the Today card; its rows open the plan, the hadith review
      and the word review.
    - Actions on the existing screens: the tick and flag on the Mushaf
      header; "Add to deck", "My translation" and "Note" on the Hadith
      screen; "Learn" and "Elsewhere" on the Word screen; "Note" and
      "Flag" on the Verse screen.
- **Same stack, same transitions.**
    - Every new screen is pushed with `SlideFromRight` and closed with
      the X (`closeAction`).
    - The review screens reuse the Hadith and Word bodies, so a word
      tapped during review opens the normal Word screen, and X returns to
      the review.
- **No tab bar.** The app is a stack from Home today. One Today card keeps
  it that way.

### 3.3 Data model: `study.sqlite`

- **Where it lives.**
    - It is created by the app in the databases folder, next to
      `content.sqlite` (whose path comes from `getDatabasesPath()`), as a
      file of its own.
    - It is never shipped in `assets/`, never written by the pipeline,
      and never replaced when `bundle.json` hashes change.
    - `content.sqlite`, `lane.sqlite` and `hadith.sqlite` stay read-only.
- **Versioned.**
    - `PRAGMA user_version` holds the schema version.
    - Migrations are numbered Dart functions, run in order inside one
      transaction at open.
    - Each migration has a test that starts from the previous schema with
      data in it.
    - A downgrade (an older APK on a newer file) refuses to open the file
      and offers the backup, rather than guessing.
- **Syncable later.** Rows have a UUID v7 `id`, `updated_at`, a `deleted`
  tombstone and `device_id`, as in plan 3.4. Phase 4 can then sync them
  unchanged.
- **Keys, not row ids.** Every target is a stable text key:

| Target | Key | Note |
|---|---|---|
| Page | `page:51` | |
| Verse | `2:255` | |
| Quran word | `2:255:3` | |
| Hadith | `bukhari:52` | Also store `sunnah_com` as a fallback |
| Hadith word | `bukhari:52#17` | |
| Lemma | `lemma:<normalised Arabic lemma>:<root_bw>` | Bridges QAC and the hadith analysers |
| Root | `root:<root_bw>` | |
| Lane passage | `lane:<source_ref>` | Not `dict_segment.id`, which a rebuild can renumber |

Tables for steps A to C:

```sql
meta(key TEXT PRIMARY KEY, value TEXT)            -- device_id, created_at

note(id TEXT PRIMARY KEY, kind TEXT,              -- note | question
     target_key TEXT, quote TEXT, body TEXT,      -- Markdown
     tags TEXT, created_at, updated_at, deleted, device_id)

mark(id TEXT PRIMARY KEY, target_key TEXT,
     mark TEXT,                                   -- difficult | bookmark | tag:<name>
     created_at, updated_at, deleted, device_id,
     UNIQUE (target_key, mark))

user_text(id TEXT PRIMARY KEY,
          kind TEXT,                              -- user_translation | text_correction
          target_key TEXT, language TEXT, body TEXT,
          checked_against TEXT, created_at, updated_at, deleted, device_id)

plan(id TEXT PRIMARY KEY, kind TEXT,              -- quran_pages | hadith
     scope TEXT,                                  -- 'page:1-604' or 'bukhari'
     per_day REAL, start_date TEXT, end_date TEXT,
     active INTEGER, updated_at, deleted, device_id)

read_log(id TEXT PRIMARY KEY, target_key TEXT, plan_id TEXT,
         read_on TEXT,                            -- local date, for daily and weekly counts
         created_at, deleted, device_id)

card(id TEXT PRIMARY KEY,
     kind TEXT,                                   -- hadith | lemma | page | verse
     target_key TEXT, state TEXT,                 -- new | learning | review | retired
     due TEXT, stability REAL, difficulty REAL,
     reps INTEGER, lapses INTEGER, last_review TEXT,
     pinned_context TEXT, created_at, updated_at, deleted, device_id,
     UNIQUE (kind, target_key))

review_log(id TEXT PRIMARY KEY, card_id TEXT, reviewed_at TEXT,
           rating INTEGER,                        -- 1-4, or 0 = retired
           scheduled_days REAL, elapsed_days REAL, duration_ms INTEGER,
           context_key TEXT,                      -- which verse or hadith was shown
           device_id)
```

Later: `lemma_status` (idea 9), `collection` and `collection_item`
(idea 15).

The review log is append-only. The card's schedule can always be
recomputed from it, which also allows a later change of scheduler or of
your rules.

### 3.4 Code layout (when you choose)

- **New files** under `code/app/lib/src/study/`:
    - `store.dart`: opens `study.sqlite` and runs migrations;
    - `migrations.dart`;
    - `scheduler.dart`: pure Dart, unit-tested;
    - `today.dart`, `plan.dart`, `review.dart`, `elsewhere.dart`.
- **Small edits to shared files**, each claimed in `active-work.md`:
    - `app.dart`: open the store, add a `StudyScope`;
    - `home.dart`: the Today card;
    - `pubspec.yaml`: only if you allow `fsrs`;
    - `app_bundle.py`: the concordance table, step C;
    - one button each on the Mushaf, Hadith and Word screens.
- **Tests:**
    - unit tests for the scheduler and the migrations;
    - widget tests for the Today card and review mode;
    - a pipeline test for the concordance index;
    - the phone check for the changed screens.

## 4. Open questions

1. **Ratings.** Keep your three buttons (Hard, Good, Easy), or add Again
   for "forgot"? Is "Retire / never" a separate button?
2. **Scheduler.** FSRS through the `fsrs` package (a new dependency that
   needs your OK), FSRS written by us, or your current fixed Anki rules?
   If your rules, what are they (the interval for each rating)?
3. **Anki import.** Import your hadith deck's history, notes and
   translations? This needs an export (`.apkg` or CSV) and the number your
   cards use (sunnah.com, print, or other).
4. **What counts as "read".** An explicit tick (recommended), or automatic
   after some time on the page?
5. **Your translation.**
    - Hadith only, or verses too?
    - Shown *instead of* the published English, or above it?
    - Exported to `data/overrides/` in Git? That would put it in the
      repository.
6. **Word card unit.** The lemma (recommended), the root, or a lemma plus
   one Lane sense?
7. **Concordance scope.**
    - All 7 collections, or Bukhari and Muslim first?
    - Include isnad words (mostly names and "haddathana")?
8. **Weekly targets.** Which day does your week start? What are the
   targets: hadith read, hadith reviewed, or both?
9. **Hifz.** Should the app record which surahs you have memorised (only
   to drive vocabulary packs), or leave all of that to Tarteel?
10. **Backup.** Is a manual export file enough until sync (Phase 4), or
    should there be an automatic weekly copy to the phone's Downloads
    folder?
11. **Your message was cut off** after "Version its". This doc assumes
    "version its schema with migrations" (section 3.3). Please send the
    rest of the user-data rules.
