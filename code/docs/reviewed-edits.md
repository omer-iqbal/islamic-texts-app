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

## Decided by the user (2026-12-16, comments in the Doc)

- **Everything ships for now.** There is one app, the user's. A verified passage
  has a small badge; when a whole translation or commentary is verified, its name
  says "(verified)". What other people get is decided before general release.
- **The word is "Verified",** not "reviewed", everywhere the app shows it.
- **The text rule** is now in `CLAUDE.md`. All the import changes below are approved.
- **The Arabic hadith text and the dictionaries follow the same rule.** The user
  verifies the Arabic while reading, perhaps against more than one print; a print can
  be an archive.org scan opened on the phone.
- **One tap per passage:** each ayah, hadith and note. No ruku button for now.
- **Each verification records the printed copy,** and readers can see it.
- **The user's own translations are ordinary books:** one English with notes, one
  Urdu with notes. Nothing special in the schema.
- **States Draft, Needs another look, Complete.** All ship, with the state shown.

**Still open:** which GitHub repository, and who pushes (recommended: this project's
own, one commit per pull, a push only on the user's word); the marked-up text below
(the user's idea, worked out here for review).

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

### Changes the imports make (all approved 2026-12-16)

| Script | Change | Count |
|---|---|---|
| h01 (`hm.full_stop`) | final full stop added to hadith English | 31,711 texts |
| 13 (`clean`, `parse`) | `{{N}}` written `[^N]` | 6,077 |
| 13 | HTML entities decoded | 2,034 |
| 13 | spaces at line ends 653, `<br/>` 6, markdown backslashes 7 | 666 |
| 13 | typed markers repaired 3, typed notes split off 3 | 6 |
| h01 (`hm.quotes`) | Arabic: straight quotes to guillemets | 6,314 hadith |

Script 08 (Tanzil) changes nothing. The six repairs in row five are shown to the
user one by one.

## The text: `data/text/`, one marked-up text per book (proposed)

The user's idea: the book is kept as one text with markup, and the tables are
built from it for lookups. The tables can then change at any time without touching
the text.

```
data/text/quran/en.m-asad-message-2003/002.txt        the translation of surah 2
data/text/quran/en.m-asad-message-2003/002.notes.txt  its notes
data/text/hadith/ar.fath-al-bari/001.txt              a commentary, one file per book
data/text/verified.csv                                edition, address, print, date, seal
```

A passage with its tags (English placeholder text):

```
<piece at="2:255" note="25a">
<explain w="2:255:4-5"><phrase>The Living</phrase>: the explanation of these words.</explain>
More on this in <ref to="note:30">note 30</ref> and <ref to="3:2">3:2</ref>.

<piece kind="question">
A second paragraph, which is a question under the same note.
<figure id="map-badr"/>
```

| Tag | Marks | Used for |
|---|---|---|
| `<piece>` | Where a piece starts, what it is about, its kind (note, question, answer, digression) | Verse, Hadith and ruku pages; folding |
| `<explain w>` | An explanation and the words it explains | Word page |
| `<phrase>` | The words quoted from the Quran or hadith | Shown in bold |
| `<ref to>` | A reference to a note, ayah or hadith | A link |
| `<figure id>` | Where a figure or map stands; the picture is a file | Shown in place |
| `[^45]` | A note marker, as today | Opens the note |

Line breaks are the line breaks in the file.

- **Tags, not Markdown's own signs.** Signs that Markdown gives a meaning are real
  characters in these texts: a backtick in 5,253 hadith, `*` in 106, and `[` in
  thousands of texts, unbalanced in 141. `<` is in one. A full Markdown reader would
  misread them. The one `<` is written `&lt;`.
- **Proof:** with the tags removed, the text equals the import character for
  character, apart from approved changes and the user's corrections.
- **Seals cover the text without its tags.** Adding a tag later never cancels
  "Verified". Changing a letter or a comma does.
- **`verified.csv`** can hold several rows for one passage, one per print.
- **Adding tags needs the user's yes,** per kind of tag, with counts and samples. A
  script finds written references: about 4,270 notes have a reference written like
  2:255 (a few may be Bible or hadith numbers), about 2,840 name a note by number. Word explanations are harder: all 17,696 notes are tied to a whole ayah
  today. A script proposes them and the user confirms.
- **Word addresses are checked.** The build stops if a tag points to a word, note or
  hadith that does not exist. Hadith words can shift when the Arabic is corrected, so
  those tags also record the words themselves.
- `.gitattributes`: `data/text/** -text`, so Git never touches line endings.
- **Sessions never print or diff these files.** Reports give counts and addresses.

### Tables built from it

The same two for Quran notes, hadith notes and commentaries:

```
piece (edition_id, seq, parent_seq, kind, at, note_no, text)
      -- text keeps its tags; the app hides them
link  (edition_id, seq, start, end, kind, target_first, target_last)
      -- kind: explain | ref | figure; one row per tag; indexed by target
```

They replace two designs: `commentary` (built, holding 17,696 notes, each on a whole
ayah) and `hadith_commentary` (proposed in `hadith-commentaries.md`, not built). That
table's `phrase_end` becomes `<phrase>`, and its word columns become `<explain>`.
Facts about the book (title, author, language, print) stay in `edition`.

One small parser in Python and one in Dart read the tags, tested on the same cases.

### Script `14_text.py`

Runs after 08, 13 and h01, before `app_bundle.py`.

1. **First run:** writes the files from the approved import and checks that they
   equal the database.
2. **Every later run** compares the import with the files, without tags:

   | Passage | Import differs from the file | Result |
   |---|---|---|
   | untouched | no | fine |
   | untouched | yes | **stops**, lists the addresses for the user |
   | corrected or verified | either | the file's text stays; counted, and listed if the import changed since the last run |
   | added by the user | the import now has one | the file's text stays; listed |

   The user accepts a list with `--accept <list>`. A session runs it only on
   the user's word.
3. **Checks every seal,** then builds `translation_text`, `hadith_translation_text`,
   `piece`, `link` and `verification` from the files.
4. **Proves it:** reads the database back and compares it with the files.

The scripts 08, 13 and h01 keep writing their import, so 14 always has the import to
compare with.

**The gate:** a pipeline unit test recomputes every seal. It needs only tracked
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
      text,          -- the new text; NULL: verified, nothing changed
      draft,         -- unfinished typing; never shown on the reading screens
      verified,      -- 1: the whole passage was checked; 0: a fix only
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
- **Cleared when they arrive:** at start, an edit whose text and verification are in
  the app's database is removed. Others stay and stay visible.
- **Undo** goes back to `base_text` while the edit waits. Undoing an edit that
  is already in the text is a new edit.
- **The badge** reads `verification`, or the waiting edit.
- **Files:** `lib/src/edits/`: `store.dart`, `overlay.dart`, `label.dart`,
  `editor.dart`, `pieces.dart`, `my_edits_screen.dart`, `own_translation.dart`.

### Editor

- **Markers:** each `[^N]` becomes one placeholder character drawn as a raised
  number (a `WidgetSpan` from the controller's `buildTextSpan`), and goes back
  to `[^N]` on save. It is atomic, and the brackets can't flip in RTL text. Phase 1
  tries this on the phone first. Fallback: the plain code in the accent colour,
  deleted as a unit by an input formatter.
- **Other tags** are hidden in the same way and keep their place around the words.
- **Pieces:** text over about 2,000 characters is cut at paragraph and sentence
  ends for editing only. The pieces joined are the text, character for
  character (tested on the full data, counts only).
- **Emphasis** (`*word*`) and newlines stay as typed.
- **Urdu:** `urduDisplay` changes the length of the text, so it can't run in a
  text field. The field shows the stored letters, so the word Allah looks plainer.
  Proposed fix, not tried yet: a copy of the bundled font with one added rule that
  draws the plain letters as the joined word. `urduDisplay` would then go.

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
   - the file's text is `base_text`: it becomes `text`; print, date and seal go in `verified.csv`;
   - the file already has `text`: nothing (the same file pulled twice);
   - anything else: held and listed. The edit keeps waiting on the phone.
4. **If anything changed:** script 14, then `app_bundle.py`, which stops if its
   copy of a text differs from `data/text/`.
5. **Commit** only `data/text/`, message "Text: ..." with counts per edition,
   after the gate passes. The push waits for the open question.

Each build with new text gives the databases new hashes, so the phone copies
them again at the next start. Phase 1 measures it.

`app_bundle.py` also leaves out the editions with `duplicate_of` set, so the app
has one version of each text. Everything else ships.

## Own translations as editions (phase 4)

- `edition` gains a column for what it translates (`quran` | `hadith`), and the
  seven rows of `hadith_translation` move into it. `hadith_translation_text`
  then points at `edition_id`. `loadTranslations` lists only Quran editions.
  The new column re-creates `edition`: run 08, 13 and h01, then 14.
- The notes are `<piece>`s in the same files and tables as every other book's.
- Own translations reach the app through `data/text/` like every other text.
- Notes are numbered by the order of their markers within a hadith, on each save.
- If a hadith key no longer has its `refs` after an import, script 14 stops and
  names the hadith that has them.

## The rule in `CLAUDE.md`

In force since 2026-12-16. Phase 1 adds: `data/text/` is the text, the database and
the app are built from it, and it is never printed or diffed.

## Tests

- **`code/pipeline/tests/`:** seals (one character changed in a verified and in
  an unverified passage must fail; an added tag must not); tags removed equal the text; each row of script 14's table; database and
  bundle equal to `data/text/`; `data/raw` hashes unchanged; apply (base
  matches, same file twice, base differs); no text in any report.
- **`code/app/test/`:** store migrations; overlay in each of the four loaders;
  clearing (arrived, not arrived, edited again after the pull); the two ways to
  save; pieces joined equal the text; markers in English and Urdu; badge, states,
  drafts, own translation with notes.
- **`integration_test/`:** runs inside the installed app, so it opens a test
  file by path, never the user's `edits.sqlite`, and doesn't write to Downloads.

## Phases

Each ends with the gate, a commit and the phone check.

1. **The text files, and Quran translations the whole way round.** Trials on the
   phone first (a Downloads copy and its pull; markers as `WidgetSpan`s; the Urdu
   font). Then `data/text/`, tags, seals; store, Verse screen menu, editor, badge,
   pull, build.
2. **Quran notes.** `piece` and `link`, references as links, pieces, missing notes.
   Then word explanations, proposed by script and confirmed by the user.
3. **Hadith: the Arabic text and the translations,** and My edits. A corrected Arabic
   word changes `hadith_word` and what is built on it, so those are rebuilt.
4. **Own translations.**
5. **The dictionaries.**
6. **Before general release:** what other people get, and how unfinished texts show.

Shared files, claimed for each small edit: `content.dart`, `settings.dart`,
`app.dart`, `app_bundle.py`, `CLAUDE.md`, `check.ps1`. No new package is needed.
