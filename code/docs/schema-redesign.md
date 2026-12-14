# Quran tables: schema redesign (proposal, 2026-12-14)

**Status:** proposed. The user agreed with the direction and wants one more
review of the table design before anyone builds it. Nothing below is built.
Not started: it touches most pipeline scripts and the app's queries, so it
waits until the sessions working in those files have committed.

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

## The proposed tables

```
surah         (surah_no PK, ayah_count, revelation_type, revelation_order)
surah_name    (surah_no FK, name, language, is_primary, source)
ayah          (surah_no, ayah_no, sajda)              PK (surah_no, ayah_no)
word          (word_id PK, surah_no, ayah_no, word_position, kind)
              UNIQUE (surah_no, ayah_no, word_position); FK (surah_no, ayah_no) -> ayah

mushaf        (mushaf_id PK, name, page_count, lines_per_page, font)
mushaf_word   (mushaf_id, word_id, page, line, text, glyph)
              PK (mushaf_id, word_id); INDEX (mushaf_id, page, line)
mushaf_line   (mushaf_id, page, line, line_type, is_centered, surah_no, first_word_id, last_word_id)
              PK (mushaf_id, page, line)

division      (division_id PK, name: ruku | juz | hizb_quarter, mushaf_id NULL = all mushafs)
division_unit (division_id, seq, first_surah_no, first_ayah_no, last_surah_no, last_ayah_no, title)
              PK (division_id, seq)

translation_text (translation_id, surah_no, ayah_no, text)   PK (translation_id, surah_no, ayah_no)
morph            (word_id, segment_no, ...)                  PK (word_id, segment_no)
word_root        (word_id, root, ...)
```

- **Names.** A column holds the same name in the table that owns it and in
  the tables that point at it (`surah_no`, `ayah_no`, `word_id`), so joins
  can read `USING (surah_no)`. Open: `word_position` or `word_no` (the user
  leans to `word_position`: it is the word's place in the ayah).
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

## What it touches

- **Pipeline:** `01`, `03`, `07` (Lane links, keyed by word key), `08`, `10`,
  `11`, `12`, `app_bundle.py`, their tests, and the override CSVs keyed by
  word key.
- **App:** `content.dart`, `mushaf.dart`, `verse.dart`, `arabic.dart`,
  `contextual/divisions.dart`, `study/layout.dart`, `study/quran_sections.dart`.
  There are 26 references to Madinah-only columns, plus the tests.
