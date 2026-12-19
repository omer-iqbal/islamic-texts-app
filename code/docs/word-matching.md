# Text schema and word-by-word matching (decided 2026-12-19)

Decided by the user in the Claude Doc "Text schema: current tables and word-by-word matching"
(https://claude.ai/artifact/SHGoVpkCgGE6M9ybt7Ng2o; its comments hold the answers). This file is the
technical record; if the two differ, the Doc and the user's comments win.

## Every text is a record with a key (option 2)

- Each ayah's translation, each note and each piece of commentary is its own record with a key, in its
  own table. Nothing is stored as a whole book or page to be rendered as it stands.
- **No `passage` table.** The 2026-12-18 plan in `reviewed-edits.md` ("one marked-up text per book",
  `passage`, `link`, `<include>`, `<page>`, `<section>`) is dropped or waits for page views.
- **A heading in a `data/text/` file is the record's key,** never text. Nothing displays a file whole.
- **Markup inside a record marks only that record's own words.** Placing other texts or laying out a page
  belongs to page views (later): a page is a layout row (edition, page, first and last record) and rules of
  the view; the Arabic comes from `word`.
- Kept from the 2026-12-18 plan: permanent keys `book:place[:edition[:part]]`, print editions and source
  copies, every translation shown, `verified.csv` with seals, the proof by `14_text.py`.

## Where the texts live

`data/text/` keeps all 21 imported translations, untouched or not, and the user's own (decided
2026-12-19). The reason it exists: the database (882 MB) cannot go to GitHub (100 MB limit), so the texts
are tracked as files (about 36 MB), where each fix shows as one changed line. `data/raw` is never
committed, so only `data/text/` puts the translations on GitHub.

## Built

| What | Where | Commit |
|---|---|---|
| `translation_text` renamed `quran_translation_text`, `commentary` renamed `quran_commentary` | `quran_schema.py`, 08 (v2.2), 13 (v1.1), 14, the app | 3b316bf |
| Who verified: one row per person, per print, per check, with the time (UTC) | see below | this step |

### Who verified

- `data/text/verified.csv`: `edition_id, at, note, print, verifier, verified_at, seal`.
- `data/text/people.csv`: `person_id, name`. A person id is permanent (`[a-z][a-z0-9-]{0,31}`); the name
  may change. 14 stops on a verifier not in `people.csv` or a time that is not UTC ISO 8601.
- Tables (14 v1.4): `verification (edition_id, surah_no, ayah_no, note_no, print, verifier, verified_at)`
  and `person (person_id, name)`; both ship.
- Phone (`edits.sqlite` schema 2): `edit.verifier`; `meta` holds `verifier` (the current id) and
  `person:<id>` (its name). The app asks "Who verifies" (name, and a suggested id) at the first
  verification; Settings > Verifying changes the name (the id stays). The badge says "Verified by NAME
  against PRINT, DATE".
- `apply_edits.py` (v1.2) reads schema 1 and 2. A verification without a verifier (schema 1) is held;
  a new verifier is added to `people.csv` with the phone's name. Two people verifying the same passage
  give two rows.

## Word-by-word matching (being built)

Markup in the ayah's own translation record (the file line and `quran_translation_text.text`):

```
<w n="1">Thee</w> <w n="2">do we worship</w>,[^21] <w n="3">And Thine</w> <w n="4">aid we seek</w>.
```

| Case | Written as |
|---|---|
| One Arabic word, one stretch of English | `<w n="2">do we worship</w>` |
| Several Arabic words | `n="2-3"`, or `n="2,5"` when apart |
| One Arabic word, English words apart | two tags with the same `n` |
| English words that match no Arabic word | `<added>is</added>` |
| An understood Arabic word brought out (hadhf) | `<hadhf>I begin</hadhf>` |
| An Arabic word left untranslated | `<w n="5"/>` (decided: the build then counts the ayah complete) |
| Part of a word (`n="3.1"`) | only when a case needs it (the user would rather avoid it) |

- `n` is `word.word_position` in the ayah, never the ayah-end marker.
- Tags wrap printed words only; with the tags removed the record must equal the import apart from approved
  changes and the user's corrections (14 proves it). No translation has a `<` today (0 of 130,955), so a
  `<` always starts a tag.
- Verification covers words and punctuation, not tags: matching a verified ayah keeps it verified.
- An ayah's matching is complete when every Arabic word is in a `<w>` tag; counted, not marked.
- Quran first; hadith translations later with the same tags (`n` = the word's position in the hadith).
- `word_match` (computed by 14, droppable): `(edition_id, surah_no, ayah_no, seq, kind, first_word_id,
  last_word_id, part, start, end)`, offsets into the text with tags removed.
- **Showing it:** a setting colours each Arabic word and its words in every translation that has matches
  (decided: every translation, colour not tap; tapping a word keeps opening the Word screen).
- **Matching:** the editor's "Match words" mode locks the text; tap an Arabic word, then its English words.
