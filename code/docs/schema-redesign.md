# Quran tables: schema redesign (proposed 2026-12-14, reviewed 2026-12-15)

**Status:** reviewed by the user on 2026-12-15 in the Claude Doc
https://claude.ai/artifact/QaPBVecBJXxNFpBna38uA2 (four decisions, below).
Built on `main` in phases 1-5 (2026-12-15; commits 291eda2, 334e72d,
77b257f, c24cb7e): see "Build plan" and its "Progress" note at the end.
The phone check passed on 2026-12-15 (`check.ps1 -Phone`, then by eye: both
mushafs and their juz headers, the ruku view, the verse and word screens,
a Lane link, and the user's study plan, which survived the reinstall).

## The goal

All mushafs are treated the same. No mushaf is built into the shared
tables. Today the Madinah mushaf is (`surah.start_page`, `ayah.text`,
`ayah.page`, `ayah.juz`, `ayah.hizb_quarter`, `word.text`, `word.page`,
`word.line`, `word.glyph_v1`, `mushaf_line`), while the IndoPak mushaf sits in
its own tables (`indopak_word`, `indopak_line`, `indopak_juz`).

## Facts found in the data

- **Juz boundaries differ.** In 7 of the 30 juz the IndoPak juz starts on a
  different ayah (juz 4, 7, 11, 14, 20, 21, 23). So `ayah.juz` is the
  Madinah juz, not a neutral fact.
- **`ayah.ruku` duplicates `division_unit`.** Both hold the same 556 rukus.
- **One word, two ids.** `word.key` ('2:255:3', the Quranic Arabic Corpus
  form) is used by `morph`, `word_root`, the Lane links and the override CSVs.
  `qul_id` (1..83,668, QUL's number) is used by QUL's per-mushaf data.
- **The app's copy drops every key.** `app_bundle.py` copies tables with
  `CREATE TABLE ... AS SELECT`, which keeps no primary key, foreign key or
  `WITHOUT ROWID`. Only the hand-written `INDEXES` list exists in the app.
  This is how the IndoPak ruku view became slow (see `indopak-mushaf.md`).

## The tables

```
surah         (surah_no PK, ayah_count, revelation_type, revelation_order)
surah_name    (surah_no FK, name, language, is_primary, source)
ayah          (surah_no, ayah_no, sajda)              PK (surah_no, ayah_no)
word          (word_id PK, surah_no, ayah_no, word_position, kind)
              UNIQUE (surah_no, ayah_no, word_position); FK (surah_no, ayah_no) -> ayah

mushaf        (mushaf_id PK, page_count, lines_per_page, font)    mushaf_id is a code: 'madinah', 'indopak'
mushaf_name   (mushaf_id, language, name, is_primary)
mushaf_word   (mushaf_id, word_id, page, line, text, glyph)
              PK (mushaf_id, word_id); INDEX (mushaf_id, page, line)
mushaf_line   (mushaf_id, page, line, line_type, is_centered, surah_no, first_word_id, last_word_id)
              PK (mushaf_id, page, line)

division      (division_id PK, name: ruku | juz | hizb_quarter, mushaf_id NULL = all mushafs)
division_unit (division_id, seq, first_surah_no, first_ayah_no, last_surah_no, last_ayah_no)
              PK (division_id, seq)
division_unit_name (division_id, seq, language, name)

edition       (edition_id PK, kind: translation | commentary | tafsir, language, source, year,
              notes_edition_id, duplicate_of)
edition_name  (edition_id, language, name, author)
translation_text (edition_id, surah_no, ayah_no, text)       PK (edition_id, surah_no, ayah_no)
commentary       (edition_id, seq, parent_seq, first_word_id, last_word_id, kind, note_no, text)
                 PK (edition_id, seq); INDEX (edition_id, first_word_id)
morph            (word_id, segment_no, ...)                  PK (word_id, segment_no)
word_root        (word_id, root, ...)
```

## Design rules

- **Names.** A column holds the same name in the table that owns it and in
  the tables that point at it (`surah_no`, `ayah_no`, `word_id`), so joins
  can read `USING (surah_no)`.
- **One word id.** `word_id` is QUL's number. It is the only id other tables
  point at. `(surah_no, ayah_no, word_position)` stays as the readable
  address, so CSVs and reports can still write "2:255:3". The text `key`
  column goes.
- **One set of mushaf tables.** A third mushaf adds rows, not tables or
  code. Lookups stay fast because each key starts with `mushaf_id`.
- **Text per mushaf.** Each printed mushaf is its own text edition, so the
  text is in `mushaf_word` (about 2 MB per mushaf). `glyph` is only filled
  for mushafs drawn with page fonts (Madinah V1).
- **Not stored, derived.** A surah's or a juz's first page in a mushaf is the
  page of its first word in `mushaf_word`, which is one indexed lookup.
- **Juz and hizb are divisions.** The juz of each mushaf is its own division.
  Ruku is shared, and `ayah.ruku` goes.
- **The search text** (`text_norm`) stays in the pipeline database.
- **Both databases, one schema.** The pipeline database and the app's copy
  use the same names. `app_bundle.py` copies the declared keys, not a
  hand-written index list.

## Decisions (user review, 2026-12-15)

1. **The word column is `word_position`:** the word's place in the ayah.
2. **Every displayed string has a name per language.** Anything a reader
   sees, other than the original texts (Quran, hadith), is stored once per
   language. Tables hold codes (`mushaf_id` 'madinah', `revelation_type` as a
   code the app shows in the reader's language). Names live in tables of one
   shape, (id, `language`, name): `surah_name`, `mushaf_name`,
   `division_unit_name` (juz names, for example) and `edition_name`.
   Choosing the interface language is still parked; the schema is ready.
3. **One row per word in each mushaf, for now.** `mushaf_word` is keyed by
   `(mushaf_id, word_id)`, so lookups and joins stay plain equality on
   `word_id`. Both mushafs match word for word today (QUL gives both the same
   83,668 ids), and a further QUL mushaf would too. If a print from another
   source ever differs, two additive fixes cover it without changing existing
   rows or queries:
   - joined words: the first word's row holds the joined text; the second
     word's row has empty text on the same page and line;
   - a split word: add `part` (default 1) and key on
     `(mushaf_id, word_id, part)`; only that mushaf has part 2 rows.

   A different reading (Warsh) has different words: a separate text layer,
   outside this design. (Considered and dropped: a `mushaf_token` table with
   word ranges. It would make every lookup a range search, for a case that
   may never come.)
4. **Translations, their notes and tafsir share one design.** `edition` lists
   every translation, commentary and tafsir. `translation_text` holds the
   translation with an inline marker for each note number. `commentary`
   holds every note and every piece of tafsir (rejected: notes as markdown
   inside the translation text, which can't be listed per ayah, searched,
   or linked note to note).

### How `commentary` works

> **Withdrawn 2026-12-19 (the user's decision).** A commentary is not cut into pieces kept as
> rows and joined back by `seq` and `parent_seq`. Each note or commentary on an ayah or a hadith
> is one complete record, as printed; the parts inside it (a word explained, a quote, a question)
> are marked up in its text (`word-matching.md`, `hadith-commentaries.md`). The table is now
> `quran_commentary (edition_id, seq, first_word_id, last_word_id, note_no, text)`: `parent_seq`
> and `kind` were dropped on 2026-12-19; its 17,696 rows are translators' notes. The design below
> is kept only as the record of what was proposed on 2026-12-14.

Word ids run in Quran order (1..83,668), so any stretch of text is a range
of word ids: one word, a range of words, an ayah (its first word to its end
marker) or a range of ayahs.

| Column | Meaning |
|---|---|
| `seq` | The author's reading order across the whole work. All pieces by `seq` give the work as written. |
| `parent_seq` | Nesting: a passage holds its ayah discussions; an ayah discussion holds its word notes, questions and digressions. |
| `first_word_id`, `last_word_id` | The anchor, set only when a piece is about specific text. A piece without one is about the same text as its nearest anchored parent. |
| `kind` | opening, explanation, question, answer, digression, closing, or note (a translator's numbered note). The app can label pieces and fold long digressions. |
| `note_no` | Set for numbered notes (Yusuf Ali, Urdu), as printed (text: '25a', '2122-A'), which the markers in `translation_text` point to. |

Example, al-Fatiha 1-3:

| seq | parent | Anchor | kind |
|---|---|---|---|
| 1 | none | 1:1 to 1:3 | opening |
| 2 | 1 | 1:2 | explanation |
| 3 | 2 | 1:2:2 | explanation of the word |
| 4 | 2 | none | question, about 1:2 |
| 5 | 4 | none | answer |
| 6 | 1 | none | digression between the ayahs |
| 7 | 1 | 1:3 | explanation |
| 8 | 1 | none | closing |

Each page asks for the pieces whose anchor overlaps what it shows:

- **Ruku page:** the whole passage in `seq` order (1-8), with its
  questions, digressions and closing.
- **Verse page (1:2):** the ayah's piece and everything under it (2-5).
  Pieces about the whole passage (6, 8) are not inline; a line such as
  "More on 1:1-3" opens the ruku-level reading at that point.
- **Word page (1:2:2):** the pieces smaller than the ayah that contain the
  word, and anything under them (3).

Where a question sits says what it is about. A question that bears on two
ayahs gets its own anchor covering both and shows on both verse pages. Yusuf
Ali's and the Urdu notes are top-level pieces with a `note_no`, anchored to
the ayah or to the word their marker follows.

The schema only gives each piece a place. Cutting a source into pieces, and
placing its digressions and questions, is curation work. Arabic tafsir data
stays parked.

## What it touches

- **Pipeline:** `01`, `03`, `07` (Lane links, keyed by word key), `08`, `10`,
  `11`, `12`, `app_bundle.py`, their tests, and the override CSVs keyed by
  word key.
- **App:** `content.dart`, `mushaf.dart`, `verse.dart`, `arabic.dart`,
  `contextual/divisions.dart`, `study/layout.dart`, `study/quran_sections.dart`.
  There are 26 references to Madinah-only columns, plus the tests.
- **Study plans:** `test/study_cut_scenarios_test.dart` must keep passing on
  the real database (604 and 610 pages, the Ramadan juz and paras, strict
  two-page days).

## Build plan (2026-12-15)

Built on `main` in five phases. Each phase moves the pipeline, `app_bundle.py`,
the app's queries and their tests together, re-runs the scripts it changed on
the full data, passes the gate and is committed, so no commit holds a
half-moved schema. The phone check (`check.ps1 -Phone`) runs once at the end.

### Where each table is written

| Script | Writes (only its own rows) |
|---|---|
| `01_text_import.py` | `surah`, `surah_name`, `ayah`, `word` |
| `03_qac_morphology.py` | `morph`, `word_root` (by `word_id`), `lemma`, `root`, `qac_label` |
| `07_lane_links.py` | `lane_word_link` (by `word_id`), `lane_root_link`, `lane_passage_ref` |
| `08_translations_import.py` | `edition`, `edition_name`, `translation_text` of the Tanzil translations |
| `13_corpus_editions.py` | the same three for the corpus translations, and their notes in `commentary` |
| `10_layout.py` | `mushaf` / `mushaf_name` row `madinah`, its `mushaf_word` and `mushaf_line` rows |
| `11_divisions.py` | divisions `ruku` (all mushafs), `madinah_juz`, `madinah_hizb_quarter` (from Tanzil's metadata), and any scholar divisions in `data/overrides/divisions/` |
| `12_indopak_layout.py` | `mushaf` / `mushaf_name` row `indopak`, its `mushaf_word` and `mushaf_line` rows, division `indopak_juz` |

- **One declaration.** The tables' `CREATE` statements live in one module,
  `code/pipeline/quran_schema.py`. A script creates a table that is missing,
  and re-creates one whose declaration changed. It then deletes and writes
  only its own rows (its mushaf, its divisions, its editions), so the scripts
  can run in any order after 01, as long as 10 runs before 11 and 11 before
  12 (the IndoPak paras are checked against the Madinah juz).
- **Order of a full run:** 01, 02, 03, 07, 08, 10, 11, 12, 13, h02, `app_bundle.py`.
  (05 and h01 read none of these tables.)
- **Pipeline-only columns.** `word.text` (the KFGQPC Hafs text the analysis is
  checked against) and `word.text_norm`, `ayah.text_tanzil` and
  `ayah.text_norm` stay in the pipeline database and are not copied.
  Script 10 copies `word.text` into `mushaf_word.text` for `madinah`.
- **Licence columns.** `edition` keeps `direction`, the licence and
  attribution columns of today's `translation` table beside the columns
  listed above.
- **Foreign keys.** Declared as listed above. A script that rebuilds a
  table others point at (01 rebuilding `word`) turns enforcement off while it
  writes, then runs `PRAGMA foreign_key_check` and fails on any row left
  pointing nowhere. Word ids are QUL's and stable, so a re-run of 01 keeps
  every reference valid.

### How the app moves over

- The app keeps the readable address `'2:255:3'` as a word's name on screen
  and in navigation. `Content` turns it into `word_id` with one lookup on
  `UNIQUE (surah_no, ayah_no, word_position)`; Lane links are read by
  `word_id`.
- Every mushaf query reads `mushaf_word` / `mushaf_line` with `mushaf_id =
  MushafEdition.name`, so the two code paths per query become one.
- A surah's first page is the page of its word `s:1:1`; a page's juz is
  the unit of the mushaf's juz division that holds the page's first ayah.
- The Contextual view lists the divisions that belong to no mushaf
  (`mushaf_id IS NULL`), so the juz divisions do not appear as reading
  units. Division and revelation-type codes are shown with English labels
  in the app, as before.
- The study plans read each ayah's ruku from division `ruku` and its juz
  from `<mushaf>_juz`. Plans store ayah keys and `ruku:12`, which do not
  change, so `study.sqlite` needs no migration.

### Phases

1. **The app's copy keeps the declared keys.** `app_bundle.py` 2.0 builds
   each copied table from its declaration in the pipeline database (primary
   key, `UNIQUE`, foreign keys, `WITHOUT ROWID`, and its `CREATE INDEX`
   statements whose columns are all copied) instead of `CREATE TABLE ... AS
   SELECT` and the hand-written index lists. Indexes the app needs that the
   pipeline did not declare are declared by the scripts that make the tables.
   *Equal:* every table's row count, and each query-plan test.
2. **One word id, the new names.** `word(word_id, surah_no, ayah_no,
   word_position, kind)` without `key`; `surah(surah_no, ...)`,
   `surah_name(surah_no, ...)`, `ayah(surah_no, ayah_no, ...)`; `morph`,
   `word_root` and `lane_word_link` by `word_id`; the other tables' surah and
   ayah columns renamed `surah_no` / `ayah_no`, word-key columns
   `first_word_id` / `last_word_id`. Override CSVs keep the readable address.
   *Equal:* word 83,668, ayah 6,236, surah 114, surah_name 342, morph
   128,219, word_root 49,968, lane_word_link 49,420, lane_root_link 1,662,
   lane_passage_ref 26,997; h02's counts and its link sample unchanged.
3. **One set of mushaf tables.** `mushaf`, `mushaf_name`, `mushaf_word`,
   `mushaf_line` for `madinah` (10) and `indopak` (12); `word.page`,
   `word.line`, `word.glyph_v1`, `ayah.text`, `ayah.page`,
   `surah.start_page` and the tables `indopak_word`, `indopak_line` go.
   Script 10 checks each ayah's first page against Tanzil's page markers
   (read from `quran-data.xml`) as it did against `ayah.page`.
   *Equal:* mushaf_word 83,668 per mushaf; mushaf_line 9,046 (Madinah) and
   9,131 (IndoPak); every word's page, line, text and glyph, and every
   surah's first page, as before.
4. **Divisions.** `division(division_id, name, mushaf_id, source, sort)`,
   `division_unit`, `division_unit_name`; ruku, Madinah juz and hizb
   quarters by 11 from Tanzil's metadata, IndoPak juz by 12; `ayah.juz`,
   `ayah.hizb_quarter`, `ayah.ruku` and `indopak_juz` go.
   *Equal:* 556 rukus, 30 juz per mushaf (the same 7 IndoPak differences),
   240 hizb quarters; every page's juz in both mushafs as before.
5. **Editions.** `edition`, `edition_name`, `translation_text` by
   `edition_id`; `commentary` created empty; the table `translation` goes.
   *Equal:* 6 translations, 37,416 translation_text rows.

Each phase also compares the full row counts of every table and every
pipeline report with the run before, and explains any change in its
commit message.

**Progress.** Phase 1 is built (commit 291eda2). Phases 2 and 3 were built
as one commit: once `word.key` goes, every mushaf query has to be rewritten
anyway, so moving them separately would have rewritten the app's queries
twice. The old columns were checked row by row against the new tables
(word, both mushafs' words and lines, surah start pages, ayah pages, morph,
word_root, lane_word_link): all equal.

Phase 4 is built. As built:
- `division` has no `unit_name` or `unit_count`, and `division_unit` no
  `ayah_count` or `title`: the label comes from the `name` code, the counts
  are derived, and titles are in `division_unit_name`.
- Script 11 owns the divisions of no mushaf and of mushaf `madinah`
  (`ruku`, `madinah_juz`, `madinah_hizb_quarter` from `quran-data.xml`, and
  the CSV divisions); script 12 owns those of `indopak` (`indopak_juz`).
  11 needs mushaf `madinah` (10) for its foreign key, 12 needs
  `madinah_juz` (11) for its check; each fails with "run N first".
- The CSV `index.csv` columns are now `id, name, source, note, language`
  (`name` is the unit code). No CSV division exists yet. **Open:** a
  scholar division's own display name has no column; decide it (likely a
  `division_name` table of the same shape) when the first one is added.
- Checked against the run before: every ayah's ruku, Madinah juz and hizb
  quarter, the 556 ruku units, the 30 IndoPak paras (start ayah and page),
  and every page's juz in both mushafs (604 and 610 pages): all equal.

Phase 5 is built. As built:
- `edition` keeps `direction` and the licence columns of the old
  `translation` table (`year`, `license`, `license_status`,
  `license_note`, `source_url`, `source_updated`, `attribution`), plus
  `source` ('Tanzil.net'). `edition_name` holds Tanzil's English `Name` and
  `Translator` (as `author`), in language `en`.
- Script 08 owns the editions of kind `translation` and creates
  `commentary` empty (with its index on `(edition_id, first_word_id)`).
- Translation ids are unchanged (`en.sahih`, ...), so the reader's Settings
  and the study plans' saved translations need nothing.
- Checked against the run before: all 37,416 translation_text rows and the
  6 translations' metadata: all equal.

`commentary` holds the notes of the corpus editions since 2026-12-15 (script
13): see `translation-editions.md`.
