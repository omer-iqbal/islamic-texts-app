# Lane, Salmone and the hadith word links (P3): decisions

Project P3 of the audit of 2026-12-22 ("Project audit: the gaps so far",
https://claude.ai/artifact/63uJiGU5nJRio3ZCUSRXtx). These are the decisions made, with the counts
the user saw when making them. The work itself is described in the scripts' docstrings.

## Decisions of omer-Iqbal, 2026-12-23

1. **Lane's U+2015 bars are stored, hidden in the app.** 05 has deleted all 41,916 since it was
   written (2026-12-10, before the text rule of 2026-12-16). It copied lane.pl, the Lane's Lexicon
   parser, which deletes them too. Each bar stands right before one of Perseus's `-bN-` sense markers,
   and every `-bN-` marker has one. The bar is most likely Perseus's copy of the dash Lane prints
   between meanings. The app already starts each such meaning on a new line with a bold label, so the
   bar is kept in the stored text as a hidden mark and `lane_html.dart` does not draw it.
2. **Lane and Salmone move to `data/text/dictionaries/` together with the 05 fix** (H5 with H11).
   05 also stores the text outside `<entryFree>`, turns the page at every `<pb>`, and proves its
   text. A copy-only database script builds the tables from data/text, as d04 does for Lisan.
3. **Hadith Lane links are stored per word** in data/text: today 1,858,063 rows
   (`hadith_lane_word_link`), about 60 MB of CSV. The other choices were per analysis
   (30,580 rows) or per root and lemma (15,312 rows).
4. **Names in a chain of narrators get no Lane link** (as the plan says). Today 379,409 of
   490,652 narrator tokens link to Lane, and 26,539 show "Not analysed". The app is to show them
   as names, from a bundled narrator flag.
5. **The six ambiguous Quran roots link to the weak root's entry** (77 Quran words). In each case
   rule 2 of 07 found a doubled root and a weak root. Rows in `data/overrides/lane_entry_roots.csv`:
   ndw -> ndY (3614), mlw -> mlY (3333), qsw -> qsY (3923), qSw -> qSY (3932), mTw -> mTY (3315),
   msw -> msY (3302).
6. **The dictionary order on the Word screen is a user setting**, like the translations
   (today: Salmone, Lane, Lisan). Where d05 gives a place in Lisan for the word, the Word screen
   shows that place and links to the full entry.

## Step 1: hadith function words (h02 1.10)

farahidi read inna as the verb anna ("to moan"), haadhaa as a verb of root h*w, walaakin as kaana,
and dhaalika, haadhihi and bihaadhaa as a noun. Two causes:

- The Quran writes these words with a dagger alif (haadhaa, dhaalika, laakin, ulaa'ika), which
  standard spelling leaves out, so the hadith spelling was no Quran form. h02 now also looks a
  function word up under its spelling without the dagger alif (`hadith_lane_reuse.defective`). It does
  this only for words whose stems are all particles, pronouns or demonstratives, and only where that
  spelling is no Quran word's own form. 78 such spellings qualify.
- Bare inna has two analyses in QAC: the lemma is <in~ for 608 words but >an~ at 4:116:1. A
  word-list row now gives inna the Quran's analysis, and the word list is applied before farahidi
  (it was step 6, after it). The six new rows cover inna (two spellings), lakin, and unvowelled
  haadhaa, dhaalika and haadhihi.

## Steps 2 and 3: Lane and Salmone in data/text (05 v2.0, 06 v3.0)

The folders, one per dictionary, each with its edition folder and its corrections list
(`code/docs/text-corrections.md`, the user's rule of 2026-12-23):

    data/text/dictionaries/lane/corrections.csv            starts empty; apply_edits.py adds rows
    data/text/dictionaries/lane/perseus/                   05: edition.json, entries.csv,
                                                           entry-roots.csv, passages.csv, text-NN.md
                                                           07: roots.csv, words.csv, refs.csv
                                                           h02: hadith-roots.csv, hadith-words-<collection>.csv
    data/text/dictionaries/salmone/corrections.csv
    data/text/dictionaries/salmone/perseus/                06: edition.json, entries.csv, passages.csv,
                                                           heads.csv, roots.csv, text-01.md; 09: words.csv

- **The text** is the base copy of PerseusDL/lexica as downloaded on 2026-12-09 (each file's
  SHA-256 is in `edition.json` and `data/raw/SOURCES.md`). Passage ids are the database's ids
  before the move, so links and study files keep working; passages of text outside `<entryFree>`
  (37 in Lane) are numbered after them. `passages.csv` keeps Perseus's references and the page.
- **The check.** 05 proves each passage, article and file against the source. Then 05 and 06
  compare data/text with their fresh import: a passage may differ only where `corrections.csv`
  lists it, and there the stored text is kept, even with `--replace`. Any other difference stops
  them, unless `--replace` (the user's yes). Dictionary corrections in the app are project P9.
- **Links** are written by the script that decides them, once (`dict_text.write_files`): a
  different file stops it unless `--replace`. Hadith links are split by collection, so that no
  file is near GitHub's size limit.
- **The database** is filled by `lane_salmone_db.py`, which only copies and checks. The order:
  05, 06, `lane_salmone_db.py`, 07, h02, 09, `app_bundle.py`. 07, h02 and 09 also fill their own
  tables, so the database does not have to be copied again after them; `test_app_bundle` checks that
  the copy script gives the same rows.
- `hadith_morph` (h02's analyses) is still written to the database only: it is analysis, not text
  or links. Whether it moves to data/text is for the user to decide.

## Step 4: narrators' names (h02 1.12)

A token h01 marks as part of a narrator's name (`hadith_word.narrator > 0`, from Sanadset) gets one
PN stem, no lemma and no root (`source = 'narrator 1.0'`), so no Lane or Salmone link; the Word
screen says why (`Content.hadithSourceNote`). A few words h01 marks inside a name are no names and
are analysed as any other word (`NOT_NAMES`, by their letters: yaEniy, qaAla, and a kinship word with
a pronoun: abiyhi, jad~ihi, um~ihi, Eam~ihi, axiyhi, abiyhaA, abiyhimaA, abaAhu, jad~atihi). Counts
are in the commit message.

## Step 5: the app

- A full Lane or Salmone entry opened from the Word screen starts at the first passage that
  explains the word (`open_at.dart`); the passages before it are above.
- A reviewed Lane link that names a sense (07's `sense`, 5 links) shows its passage from that
  sense on.
- Settings > Dictionaries: the order of Salmone, Lane and Lisan on the Word screen.

## Step 6: precision samples

Drawn on 2026-12-23 from the full data (after fd4d49c), into
`output/review/precision-2026-12-23/`, a folder no pipeline script writes, so a judged sample stays:

- `lane_07_part_A.txt` (307 links), `_B.txt` (210), `_C.txt` (150): `review/lane_link_sample.py
  --seed 20261223 --part A|B|C`, the parts and sizes of `lane-linking-review.md`, printed once into
  these files (its loader now reads morph and lane_word_link by word_id). Judgments go in a file
  of lines `id <TAB> R|A|P|W <TAB> note`; `--judgments FILE` gives precision with Wilson intervals.
- `salmone_09.tsv` (282 links): `review/salmone_link_sample.py` (new), 40 first-ranked links per
  rule (fewer where a rule has fewer); it refuses to overwrite a file. Judged in its own columns.
- `h02_analyses.tsv` (754 links): h02's own sample (`h02_link_sample.tsv`, 40 links per source and rule,
  machine-analysed stems only), copied out of `output/reports/`, which each h02 run rewrites.

The user's decision (2026-12-23): the samples are kept in git, in `research/precision-2026-12-23/`
(copied there; `research/README.md` says how to judge them). The judgments go in those files.
