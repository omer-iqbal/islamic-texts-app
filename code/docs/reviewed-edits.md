# Reviewed edits and the user's own hadith translations: plan (2026-12-16)

**Status:** proposed, waiting for the user's review in the Claude Doc
https://claude.ai/artifact/GRroHqNmBcB68X9Acw6veq. Nothing is built. The Doc
has the plan in the user's terms and the nine questions; this file adds the
technical design. If the two differ, the Doc and the user's comments win.

This replaces the "Your translations" / "Back into the app" sketch in
`study-module-ideas.md` (2026-12-12). It keeps that sketch's separate
`edits.sqlite`, its Downloads + adb route and its three states. It changes the
CSV in `data/overrides/` to `data/edits/`, and the button to an automatic copy.

## Scope

1. **Reviewed edits** of Quran translations, Quran notes and hadith
   translations, made on the phone against printed copies, private to the user.
2. **The user's own hadith translations with notes,** in English and Urdu.

The stored source texts are never changed (`CLAUDE.md`). An edit is kept beside
the original, and the app shows the edit in its place. The original stays one
tap away.

## Open questions (the user's)

1. Where the edits are kept on the PC: `data/edits/` with its own private Git
   repository (recommended), committed with the project, or plain files.
2. Whose phone may have a build with the edits inside (recommended: only the
   user's, with a switch to leave them out).
3. Marking a whole ruku as reviewed with one tap.
4. Recording which printed copy was checked, once per edition.
5. Typing in what the source lacks (33 Yusuf Ali notes, Maududi's 9:129).
6. The name over the user's own translations.
7. The states Draft, Needs another look, Complete.
8. Separate notes for English and Urdu.
9. `h01`'s added full stop: move it to display before hadith editing starts.

## Facts this rests on (2026-12-16, counts from the full data)

- **Study store:** `study.sqlite` is the app's own file. `Content._ensureCopied`
  replaces only `content.sqlite`, `lane.sqlite` and `hadith.sqlite`, when their
  hash in `bundle.json` changes. `StudyStore.restoreInto` replaces the whole
  study file, so edits can't live in it.
- **The installed app is a release build,** not debuggable, so `adb run-as`
  can't read its private files. It already writes study backups to
  `/storage/emulated/0/Download` with `VACUUM INTO`, without a permission.
- **Anchors are unique:** 0 of 17,696 notes repeat (edition, ayah, `note_no`);
  0 of 35,264 hadith texts repeat (`translation_id`, `sunnah_number`).
  `commentary.seq` and `hadith_translation_text.seq` are import order: not anchors.
- **Hadith keys:** `<collection>:<printed number>`, except Muslim and the
  Muwatta, keyed by order in the print (`keyed_by_number` in h01), so a parser
  change can shift them.
- **Lengths:** longest note 81,599 characters (141 of Maududi's are over
  5,000), longest hadith 24,677 (78 over 5,000) with no line breaks, longest
  ayah translation 1,759.
- **More than one English text:** 758 hadith have 2 to 10, each with its own
  sunnah.com number. 415 have none.
- **Sizes:** `content.sqlite` 73 MB, `hadith.sqlite` 189 MB.
- **No Git remote** is set for this repository.

## On the phone: `edits.sqlite`

A file of its own beside `study.sqlite`, with the same conventions: numbered
migrations, a refusal to open a newer file, UUID v7 ids, `updated_at`,
`deleted`, `device_id`. One table holds fixes, checks and own translations:

```
passage (id PK, kind, edition_id, place, part,     UNIQUE (kind, edition_id, place, part)
         source_text,   -- the original as shown when it was reviewed; NULL: the source has none;
                        -- for an own translation: the Arabic hadith
         text,          -- the user's version; NULL: checked, nothing changed
         draft,         -- unfinished typing; never shown on the reading screens
         status,        -- reviewed | draft | needs_look | complete
         print,         -- the printed copy checked against
         refs,          -- JSON fallback address (sunnah.com numbers, volume:page) for a hadith key
         reviewed_at, created_at, updated_at, deleted, device_id)
meta    (key PK, value)   -- device_id, the printed copy per edition, the bundle last merged
```

| `kind` | `edition_id` | `place` | `part` |
|---|---|---|---|
| `quran_translation` | `en.sahih` | `2:255` | empty |
| `quran_note` | the edition that owns the note (`notes_edition_id` resolved) | `2:255` | `note_no`: `25a`, `2122-A` |
| `hadith_translation` | `en.siddiqui.muslim` | the sunnah.com number | empty |
| `hadith_translation` | `en.own`, `ur.own` | the hadith key | empty |
| `hadith_note` | `en.own`, `ur.own` | the hadith key | `note_no` |

- **The original in full, not a hash.** It shows what changed, gives "back to
  the original", and needs no hash package in the app. The pipeline hashes when
  it wants to.
- **A deleted edit is a row with `deleted = 1`,** so it can't come back from an
  older build.
- **Reading:** `lib/src/edits/overlay.dart` loads status and `text` (not
  `source_text`) into memory at start. It is applied where the app loads text:
  `Content.verse`, `Content.hadithData`, `contextual/divisions.dart` and
  `loadNote`. Every screen then gets the same version. `TranslationText`,
  `UrduText` and the note sheet only add the label.
- **Files:** `lib/src/edits/`: `store.dart`, `overlay.dart`, `merge.dart`,
  `label.dart`, `editor.dart`, `pieces.dart`, `my_edits_screen.dart`,
  `own_translation.dart`.

### Editor

- **Markers:** each `[^N]` becomes one placeholder character drawn as a raised
  number (a `WidgetSpan` from the controller's `buildTextSpan`), and goes back
  to `[^N]` on save. It is atomic, and the brackets can't flip in RTL text. Phase 1
  tries this on the phone first. Fallback: the plain code in the accent colour,
  deleted as a unit by an input formatter.
- **Pieces:** text over about 2,000 characters is cut at paragraph and sentence
  ends for editing only. The pieces joined are the text, character for
  character (tested on the full data, counts only).
- **Emphasis** (`*word*`) and newlines stay as typed.
- **Urdu:** `urduDisplay` changes the length of the text, so it can't run in a
  text field. The field shows the stored letters.

## From the phone to the project

`code/pull_edits.ps1`, also the first step of `check.ps1 -Phone`:

1. **The app's copy:** after each save and when the app goes to the background,
   `VACUUM INTO` a new file in `Download/mushaf-study/`, then a rename over
   `edits.sqlite`. After a reinstall Android may refuse to replace the old
   copy; the next free name is used then, and the pull takes every
   `edits*.sqlite` there.
2. **Pull and check:** `adb pull`, `PRAGMA integrity_check`, schema version and
   row count. No file on the phone is a pass ("no edits yet"). Any other failure
   stops `check.ps1 -Phone` before it installs or tests anything.
3. **Merge** into `data/edits/edits.jsonl` (UTF-8, one passage per line, sorted
   by kind, edition, place, part): the newest `updated_at` wins for each
   passage. A passage missing from the pulled file is never removed.
4. **If anything changed:** commit in the edits' own repository (if question 1
   says so), run script 14, then `app_bundle.py --edits-only`.

The folder has to be ignored by the project's Git before the first pull
(recommended option). Sessions never print or diff `edits.jsonl`; this rule
goes into `CLAUDE.md` in phase 1.

## Pipeline: `14_reader_edits.py`

Runs after 08, 13 and h01. It never writes a source's row.

- **Reads** `data/edits/edits.jsonl`. With no file it writes empty tables and passes.
- **Writes** `passage_edit` (the rows above plus `source_state`) and, from phase
  4, the editions `en.own` and `ur.own` with their texts and notes.
- **`source_state`:**

  | State | Test |
  |---|---|
  | `same` | `source_text` equals the stored text |
  | `trivial` | equal after runs of spaces are made one and one final full stop is ignored |
  | `fixed_in_source` | the stored text equals `text` |
  | `changed` | anything else |
  | `gone` | no such passage |
  | `now_in_source` | `source_text` is NULL (the user added it) and the source now has text |

  For own translations the Arabic is compared by its letters, without marks.
  If the hadith key no longer has its `refs`, the hadith that has them is
  reported. The edit is not moved without the user.
- **Reports** `output/reports/14_reader_edits.md`: counts per kind, edition,
  status and state, and the addresses of `changed`, `gone` and `now_in_source`.
  Never text.
- **The decision is made on the phone,** in My edits ("Check again"), and comes
  back with the next pull. The PC never edits a passage.

`app_bundle.py` writes `assets/edits.sqlite` with its own hash in
`bundle.json`. `--edits-only` rewrites only that file and its hash; `--no-edits`
leaves it out. The big databases and their hashes don't change, so the phone
doesn't copy them again.

**Merge on the phone:** when the bundle's edits hash is new, a passage the
phone lacks is inserted and one with a newer `updated_at` replaces the phone's;
otherwise the phone's stays. `source_state` is always taken from the bundle
when its `source_text` is the phone's. My edits counts the passages that are
newer than the bundle's as "not in the project yet".

## Own translations as editions (phase 4)

- `edition` gains a column for what it translates (`quran` | `hadith`), and the
  seven rows of `hadith_translation` move into it. `hadith_translation_text`
  then points at `edition_id`. `loadTranslations` lists only Quran editions.
  The new column re-creates `edition`: run 08, 13 and h01, then 14.
- `h01` rewrites only the texts of its own editions, not those of `*.own`.
- New table `hadith_commentary`: the shape of `commentary` with `hadith_key`,
  `first_position`, `last_position` in place of the word ids. Own notes fill
  `kind = 'note'` and `note_no`; a later hadith commentary can use the rest.
- In the private build own translations reach the phone only through
  `edits.sqlite`, so they are not shown twice and `hadith.sqlite` is not rebuilt
  for them.
- Notes are numbered by the order of their markers within a hadith, on each save.

## Tests

- **`code/pipeline/tests/`:** merge (newest wins, nothing removed, the same file
  twice); each `source_state`; a source database unchanged by script 14, table
  by table; no source text in the report; `--edits-only` and `--no-edits`.
- **`code/app/test/`:** store migrations; overlay in each of the four loaders;
  merge from the bundle (fresh install, older bundle, deleted edit); pieces
  joined equal the text; markers in English and Urdu; label, original view,
  ruku marking, drafts, own translation with notes.
- **`integration_test/`:** runs inside the installed app, so it opens a test
  file by path, never the user's `edits.sqlite`, and doesn't write to Downloads.

## Phases

Each ends with the gate, a commit and the phone check.

1. **Quran translations, the whole way round.** Trials on the phone first (a
   Downloads copy and its pull; markers as `WidgetSpan`s). Then the store, Verse
   screen menu, editor, label, pull, script 14, bundle and merge.
2. **Quran notes and whole rukus.** Pieces, missing notes, ruku marking,
   Contextual ticks.
3. **Hadith translations and My edits.** `h01`'s full stop first (question 9).
4. **Own translations.** The edition move, `hadith_commentary`, the writing
   screen.

Shared files, claimed for each small edit: `content.dart`, `settings.dart`,
`app.dart`, `pubspec.yaml` (the new asset), `app_bundle.py`, `CLAUDE.md`,
`check.ps1`. No new package is needed.
