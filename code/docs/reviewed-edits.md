# The reviewed text, and the user's own hadith translations: plan (2026-12-16)

**Status:** proposed, waiting for the user's review in the Claude Doc
https://claude.ai/artifact/GRroHqNmBcB68X9Acw6veq. Nothing is built. The Doc
has the plan in the user's terms and the nine questions; this file adds the
technical design. If the two differ, the Doc and the user's comments win.

**Revised the same day.** The first version kept edits private and beside the
original. The user's correction, which this version is built on:

- The edits make the text match the print. The corrected text is **the** text:
  it goes into the database, is committed to GitHub and ships in the app.
- It is the only version the app contains, and the user can say that a person
  verified it.
- Nobody else (no script, no session) changes a text without the user's
  knowledge and review.
- The downloads in `data/raw` never change.

This replaces the "Your translations" / "Back into the app" sketch in
`study-module-ideas.md` (2026-12-12). It keeps that sketch's `edits.sqlite`, the
Downloads + adb route and the three states.

## Scope

1. **Reviewed text** for Quran translations, Quran notes and hadith
   translations, corrected on the phone against printed copies.
2. **The user's own hadith translations with notes,** in English and Urdu.

## Open questions (the user's)

1. Which GitHub repository, and who pushes (recommended: this project's own,
   one commit per pull, a push only on the user's word).
2. What a build for other people may contain (recommended: only fully reviewed
   translations; hadith by collection).
3. Approval of the changes the imports already make (table below).
4. Whether the rule also covers the Arabic hadith text and the dictionaries
   (recommended: later, the same way).
5. Marking a whole ruku as reviewed with one tap.
6. Recording the printed copy, and showing it to readers.
7. The name over the user's own translations.
8. The states Draft, Needs another look, Complete (only Complete ships).
9. Separate notes for English and Urdu.

## Facts this rests on (2026-12-16, counts from the full data)

- **Sizes:** the pipeline's `content.sqlite` is 882 MB, the app's 73 MB and
  `hadith.sqlite` 189 MB. GitHub refuses files over 100 MB. The texts in scope
  are 45 MB of UTF-8: translations 20 MB (130,955 texts), notes 10 MB (17,696),
  hadith English 15 MB (35,264). The largest one, Maududi's notes, is 6 MB.
- **No Git remote** is set for this repository.
- **Study store:** `Content._ensureCopied` replaces only `content.sqlite`,
  `lane.sqlite` and `hadith.sqlite`. `StudyStore.restoreInto` replaces the whole
  study file, so waiting edits can't live in it.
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

### Changes the imports make today (question 3)

| Script | Change | Count |
|---|---|---|
| h01 (`hm.full_stop`) | final full stop added to hadith English | 31,711 texts |
| 13 (`clean`, `parse`) | `{{N}}` written `[^N]` | 6,077 |
| 13 | HTML entities decoded | 2,034 |
| 13 | spaces at line ends 653, `<br/>` 6, markdown backslashes 7 | 666 |
| 13 | typed markers repaired 3, typed notes split off 3 | 6 |
| h01 (`hm.quotes`) | Arabic: straight quotes to guillemets | 6,314 hadith (question 4) |

Script 08 (Tanzil) changes nothing. What is not approved is undone in the
import before `data/text/` is first written.

## The text: `data/text/`

The master copy, tracked by Git. One JSON Lines file per edition and kind, in
reading order, one passage per line:

```
data/text/quran/en.sahih.jsonl                      {"at": "2:255", "text": "..."}
data/text/quran/en.m-asad-message-2003.notes.jsonl  {"at": "2:255", "note": "25a", "text": "..."}
data/text/hadith/en.siddiqui.muslim.jsonl           {"at": "<sunnah.com number>", "text": "..."}
data/text/hadith/en.own.jsonl, en.own.notes.jsonl   {"at": "<hadith key>", "refs": {...}, "text": "..."}
```

- **Once the user has touched a passage** its line also has `"edited": true` if
  the text differs from the import, and for a review `"reviewed": "<date>"`,
  `"print": "<publisher, year>"` and `"seal": "<SHA-256 of the text>"`.
- **One line per passage** makes each fix an old line and a new line in Git.
- `.gitattributes`: `data/text/** -text`, so Git never touches line endings.
- **Sessions never print or diff these files.** Reports give counts and
  addresses.

### Script `14_text.py`

Runs after 08, 13 and h01, before `app_bundle.py`.

1. **First run:** writes the files from the approved import and checks that they
   equal the database.
2. **Every later run** compares the import with the files:

   | Passage | Import differs from the file | Result |
   |---|---|---|
   | untouched | no | fine |
   | untouched | yes | **stops**, lists the addresses for the user |
   | edited or reviewed | either | the file's text stays; counted, and listed if the import changed since the last run |
   | added by the user | the import now has one | the file's text stays; listed |

   The user accepts a list with `--accept <list>`. A session runs it only on
   the user's word.
3. **Checks every seal,** then writes the files' text into `translation_text`,
   `commentary` and `hadith_translation_text`, and the reviews into
   `passage_review (kind, edition_id, place, part, reviewed_on, print)`.
4. **Proves it:** reads the database back and compares it with the files.

`common.py` gets no text logic. The scripts 08, 13 and h01 keep writing their
import, so 14 always has the import to compare with.

**The gate:** a pipeline unit test recomputes every seal in `data/text/` and
checks that a changed, unsealed line is marked `edited`. It needs only tracked
files. A seal could be recomputed by whoever changes a text, so the Git history
is the second guard: text changes only in "Text:" commits made by the pull.

## On the phone

### `edits.sqlite`: the waiting edits

Beside `study.sqlite`, with its conventions (numbered migrations, a refusal to
open a newer file, UUID v7 ids, `updated_at`, `deleted`, `device_id`). It holds
only what the app's own text does not have yet:

```
edit (id PK, kind, edition_id, place, part,     UNIQUE (kind, edition_id, place, part)
      base_text,     -- the text when the edit began; NULL: there was none
      text,          -- the new text; NULL: reviewed, nothing changed
      draft,         -- unfinished typing; never shown on the reading screens
      reviewed,      -- 1: the whole passage was checked; 0: a fix only
      status,        -- own translations: draft | needs_look | complete
      print, refs, created_at, updated_at, deleted, device_id)
meta (key PK, value)   -- device_id, the printed copy per edition
```

| `kind` | `edition_id` | `place` | `part` |
|---|---|---|---|
| `quran_translation` | `en.sahih` | `2:255` | empty |
| `quran_note` | the edition that owns the note (`notes_edition_id` resolved) | `2:255` | `note_no`: `25a`, `2122-A` |
| `hadith_translation` | `en.siddiqui.muslim` | the sunnah.com number | empty |
| `hadith_translation` | `en.own`, `ur.own` | the hadith key | empty |
| `hadith_note` | `en.own`, `ur.own` | the hadith key | `note_no` |

- **Shown at once:** `lib/src/edits/overlay.dart` puts waiting edits over the
  app's text where it is loaded: `Content.verse`, `Content.hadithData`,
  `contextual/divisions.dart` and `loadNote`.
- **Cleared when they arrive:** at start, an edit whose text and review are in
  the app's database is removed. Others stay and stay visible.
- **Undo** goes back to `base_text` while the edit waits. Undoing an edit that
  is already in the text is a new edit.
- **The label** reads `passage_review`, or the waiting edit.
- **Files:** `lib/src/edits/`: `store.dart`, `overlay.dart`, `label.dart`,
  `editor.dart`, `pieces.dart`, `my_edits_screen.dart`, `own_translation.dart`.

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

## From the phone to the text

`code/pull_edits.ps1`, also the first step of `check.ps1 -Phone`:

1. **The app's copy:** after each save and when the app goes to the background,
   `VACUUM INTO` a new file in `Download/mushaf-study/`, then a rename over
   `edits.sqlite`. After a reinstall Android may refuse to replace the old
   copy; the next free name is used then, and the pull takes every
   `edits*.sqlite` there, the newest `updated_at` for each passage.
2. **Pull and check:** `adb pull`, `PRAGMA integrity_check`, schema version and
   row count. No file on the phone is a pass ("no edits yet"). Any other failure
   stops `check.ps1 -Phone` before it installs or tests anything. The pulled
   file is kept in `output/pulls/`.
3. **Apply** (`apply_edits.py`), per edit:
   - the file's text is `base_text`: it becomes `text`, with review, print and seal;
   - the file already has `text`: nothing (the same file pulled twice);
   - anything else: held and listed. The edit keeps waiting on the phone.
4. **If anything changed:** script 14, then `app_bundle.py`, which stops if its
   copy of a text differs from `data/text/`.
5. **Commit** only `data/text/`, message "Text: ..." with counts per edition,
   after the gate passes. Push as question 1 decides.

Each build with new text gives the databases new hashes, so the phone copies
them again at the next start. Phase 1 measures it.

`app_bundle.py` also leaves out the editions with `duplicate_of` set, so the app
has one version of each text. **`--release`** (phase 5) refuses an edition that
question 2 does not allow, and own translations that are not Complete.

## Own translations as editions (phase 4)

- `edition` gains a column for what it translates (`quran` | `hadith`), and the
  seven rows of `hadith_translation` move into it. `hadith_translation_text`
  then points at `edition_id`. `loadTranslations` lists only Quran editions.
  The new column re-creates `edition`: run 08, 13 and h01, then 14.
- The notes go in `hadith_commentary`, as defined in `hadith-commentaries.md`
  ("Storage"); whichever plan is built first creates it. Own notes fill
  `kind = 'note'`, `note_no`, `hadith_key` and `text`.
- Own translations reach the app through `data/text/` like every other text.
- Notes are numbered by the order of their markers within a hadith, on each save.
- If a hadith key no longer has its `refs` after an import, script 14 stops and
  names the hadith that has them.

## Rules to change in `CLAUDE.md` (phase 1)

The section "Original texts are never changed" becomes, in short:

- Only the user changes a text, to match the print. Scripts and sessions never
  change one without the user's knowledge and review.
- `data/raw` never changes.
- `data/text/` is the text. The database and the app are built from it, and the
  import proves that they are equal.
- A likely misprint is listed for the user, never fixed.
- Never print or diff `data/text/`.

Until then the present section holds for every session.

## Tests

- **`code/pipeline/tests/`:** seals (one character changed in a reviewed and in
  an unreviewed line must fail); each row of script 14's table; database and
  bundle equal to `data/text/`; `data/raw` hashes unchanged; apply (base
  matches, same file twice, base differs); no text in any report.
- **`code/app/test/`:** store migrations; overlay in each of the four loaders;
  clearing (arrived, not arrived, edited again after the pull); the two ways to
  save; pieces joined equal the text; markers in English and Urdu; label, ruku
  marking, drafts, own translation with notes.
- **`integration_test/`:** runs inside the installed app, so it opens a test
  file by path, never the user's `edits.sqlite`, and doesn't write to Downloads.

## Phases

Each ends with the gate, a commit and the phone check.

1. **The text files, and Quran translations the whole way round.** Trials on the
   phone first (a Downloads copy and its pull; markers as `WidgetSpan`s). Then
   the approved import changes, `data/text/` for all three kinds, seals, the
   `CLAUDE.md` rule; store, Verse screen menu, editor, label, pull, build.
2. **Quran notes and whole rukus.** Pieces, missing notes, ruku marking,
   Contextual ticks.
3. **Hadith translations and My edits.**
4. **Own translations.** The edition move, `hadith_commentary`, the writing
   screen.
5. **`--release`.**

Shared files, claimed for each small edit: `content.dart`, `settings.dart`,
`app.dart`, `app_bundle.py`, `CLAUDE.md`, `check.ps1`. No new package is needed.
