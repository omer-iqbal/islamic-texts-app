# Quran tables: schema redesign (proposed 2026-12-14, reviewed 2026-12-15)

**Status:** reviewed by the user on 2026-12-15 in the Claude Doc
https://claude.ai/artifact/QaPBVecBJXxNFpBna38uA2 (four decisions, below).
Nothing below is built. It touches most pipeline scripts and the app's
queries, so it is built in its own session, when no other session works in
those files.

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

edition       (edition_id PK, kind: translation | commentary | tafsir, language, source, year)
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

Word ids run in Quran order (1..83,668), so any stretch of text is a range
of word ids: one word, a range of words, an ayah (its first word to its end
marker) or a range of ayahs.

| Column | Meaning |
|---|---|
| `seq` | The author's reading order across the whole work. All pieces by `seq` give the work as written. |
| `parent_seq` | Nesting: a passage holds its ayah discussions; an ayah discussion holds its word notes, questions and digressions. |
| `first_word_id`, `last_word_id` | The anchor, set only when a piece is about specific text. A piece without one is about the same text as its nearest anchored parent. |
| `kind` | opening, explanation, question, answer, digression or closing. The app can label pieces and fold long digressions. |
| `note_no` | Set for numbered notes (Yusuf Ali, Urdu), which the markers in `translation_text` point to. |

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
