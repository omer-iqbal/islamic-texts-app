# Text schema and word-by-word matching (decided 2026-12-19)

Decided by the user in the Claude Doc "Text schema: current tables and word-by-word matching"
(https://claude.ai/artifact/SHGoVpkCgGE6M9ybt7Ng2o; its comments hold the answers). This file is the
technical record; if the two differ, the Doc and the user's comments win.

## Every text is a record with a key (option 2)

- Each ayah's translation, each note and each commentary on an ayah or a hadith is its own record with a
  key, in its own table. Nothing is stored as a whole book or page to be rendered as it stands.
- **A record is complete** (the user, 2026-12-19). A commentary is never cut into several rows to be
  joined back (`seq`/`parent_seq`, kinds such as question or digression): what is inside a record, a word
  explained or a phrase quoted, is marked up in its text. `quran_commentary.parent_seq` and `kind` were
  dropped on 2026-12-19 (all 17,696 rows are notes).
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
| `translation_text` renamed `quran_translation_text`, `commentary` renamed `quran_commentary` | `quran_schema.py`, 08 (v2.2), 13 (v1.1), 14, the app | 7c0efc6 |
| Who verified: one row per person, per print, per check, with the time (UTC) | see below | 5d375d0 |
| Word matching: tags checked by 14 (v1.5), `word_match`, `apply_edits` (v1.3) | pipeline | fb767e1 |
| Tags never shown; kept through edits; "Colour matched words" | app | 2e32365 |
| "Match words" screen | app | next commit |

### Who verified

- `data/text/verified.csv`: `edition_id, at, note, print, verifier, verified_at, seal`.
- `data/text/people.csv`: `person_id, name`. A person id is permanent (`[a-z][a-z0-9-]{0,31}`); the name
  may change. 14 stops on a verifier not in `people.csv` or a time that is not UTC ISO 8601.
- Tables (14 v1.4): `verification (edition_id, surah_no, ayah_no, note_no, print, verifier, verified_at)`
  and `person (person_id, name)`; both ship.
- Since 2026-12-25 a verse's row covers its notes and `note` is always empty; a commentary's rows go
  in the same file (`reviewed-edits.md`, "What Verified covers").
- Phone (`edits.sqlite` schema 2; 3 adds the covered notes): `edit.verifier`; `meta` holds `verifier` (the current id) and
  `person:<id>` (its name). The app asks "Who verifies" (name, and a suggested id) at the first
  verification; Settings > Verifying changes the name (the id stays). The badge says "Verified by NAME
  against PRINT, DATE".
- `apply_edits.py` (v1.4) reads schema 1 to 3. A verification without a verifier (schema 1) is held;
  a new verifier is added to `people.csv` with the phone's name. Two people verifying the same passage
  give two rows.

## Word-by-word matching (built 2026-12-19)

Markup in the ayah's own translation record (the file line and `quran_translation_text.text`):

```
<w n="1">Thee</w> <w n="2">do we worship</w>,[^21] <w n="3">And Thine</w> <w n="4">aid we seek</w>.
```

| Case | Written as |
|---|---|
| One Arabic word, one stretch of English | `<w n="2">do we worship</w>` |
| Several Arabic words | `n="2-3"`, or `n="2,5"` when apart |
| One Arabic word, English words apart | two tags with the same `n` |
| English words that English grammar needs, for no Arabic word | `<grammar>is</grammar>` (2026-12-23) |
| English words that match no Arabic word, no reason given | `<added>is</added>`: still read, no longer offered (the user, 2026-12-23: "there should always be a reason like hadhf") |
| An understood Arabic word brought out (hadhf) | `<hadhf>I begin</hadhf>` |
| An Arabic word left untranslated | `<w n="5"/>` (decided: the build then counts the ayah complete) |
| Part of a word (`n="3.1"`) | only when a case needs it (the user would rather avoid it) |

- `n` is `word.word_position` in the ayah, never the ayah-end marker.
- Tags wrap printed words only; with the tags removed the record must equal the import apart from approved
  changes and the user's corrections (14 proves it). A `<` always starts a tag.
- `<i>zakat</i>` is no matching: it is italic in the print, and comes with the import (2026-12-25; so far only in Wahiduddin
  Khan's English translation). It may stand inside a tag of the table and holds none, so matching a word can cut an
  italic stretch into parts; 14 joins them again before it compares. The app draws it, and keeps it when a verse
  is corrected or matched.
- The underscores of an underlined letter (`__z__uhr`, `reviewed-edits.md`) are part of the text, and of their word: it is matched
  whole.
- Verification covers words and punctuation, not tags: matching a verified ayah keeps it verified.
- An ayah's matching is complete when every Arabic word is in a `<w>` tag; counted, not marked.
- Quran first; hadith translations later with the same tags (`n` = the word's position in the hadith).
- `word_match` (computed by 14, droppable): `(edition_id, surah_no, ayah_no, seq, kind, first_word_id,
  last_word_id, part, start, end)`, offsets into the text with tags removed.
- **Showing it:** Settings > Appearance > "Colour matched words" (off by default). On the Verse screen
  each Arabic word matched in a shown translation takes a colour, and so do its words in every
  translation (decided: every translation, colour not tap; tapping a word keeps opening the Word
  screen). A stretch for several Arabic words (`n="2-3"`) takes the colour of the first. The ruku
  view shows the translations without tags and uncoloured.
- **Colours, revised 2026-12-22 (the reader):** the Urdu is coloured too (it is shown by
  `TranslationText` in Nastaliq). Six colours, chosen per ayah (`wordSlots` in
  `words/word_tags.dart`) so that two words next to each other never share one: not in the Arabic,
  and not in any translation, where two coloured stretches that follow each other count as
  neighbours whatever is between them. All the ayah's translations count, not only those shown, so
  a colour does not change when one is hidden. A word keeps its colour by position where it is free
  (as on the Match words screen); two spare colours are used only if six cannot keep neighbours
  apart. Every colour reads at 4.5:1 or more on its paper (a test checks it). The reader thought
  8-10 colours might do, unsure of them for accessibility: six kept apart was chosen, since more
  hues are harder to tell apart, above all for colour-blind readers.
- **Tap on a translation's matched words (2026-12-22):** lights up their Arabic word (a band of its
  colour behind it) and the same word's stretches in every translation shown; a tap on another
  moves the light, the same one again turns it off. It works with the colours off too (the band is
  the accent colour), so the matching can be seen without telling colours apart. A tap on an
  Arabic word still opens its Word screen.
- **Matching:** a translation's menu on the Verse screen or in the ruku view > "Match words". The text cannot change there.
  Tap an Arabic word (a long press adds more), then its words in the translation; "Grammar rule",
  "Understood (hadhf)" and "Not translated" do the same for the other tags ("Added in English" was
  removed 2026-12-23: an older `<added>` stretch shows struck through, to be given a reason). Neighbouring words matched
  alike become one stretch. Saved through the edits store like a correction; `apply_edits.py` writes it
  to `data/text/` and, since no word changed, lists no correction and keeps the verifications. On the
  phone a matching-only edit shows no "Edited" badge and keeps the verified badge; its menu offers
  "Undo my word matching".
- **Correcting a matched text:** both editors edit the text without its tags and carry them over
  (`carryTags`, a word-by-word alignment): a stretch keeps its tag over the words that stay and those
  that replaced its own; words added between stretches are in none; a stretch whose words were all
  deleted loses its tag. A typed `<` is refused.
- Code: `code/pipeline/word_tags.py` and `code/app/lib/src/words/` read the tags the same way (the
  tests use the same example and offsets).
- Corrections and matches go in separate commits of `data/text/`.

### Seeing the progress (added 2026-12-22)

- **Verse screen:** beside a translation's name, "Words 3/7" once any of its words are matched
  (accent colour when every Arabic word is matched). A tap says how many, and whether the
  matching is still only on the phone. It shows whether or not "Colour matched words" is on.
- **Settings > Verifying > Progress** (`words/progress.dart`): each translation, those with
  progress first, with the ayahs started and complete in word matching, the ayahs verified (with
  their notes), and how many are on the phone only. Below them, each commentary with its passages
  verified. Tap a translation for its ayahs; tap an ayah
  to open it on the Verse screen.
- Both count what the reading screens show: the app's text (`word_match`, `verification`)
  with the reader's waiting edits over it. A waiting correction with no tags takes the build's
  matches away; a correction that is not verified takes the verification away, as the badge does.

### Phrases and several translations at once (added 2026-12-23)

- **A phrase is one colour.** Arabic words that one stretch renders together (`n="1-2"`, such as
  al-masjid al-haram in 17:1, or `n="2,5"`) are one group: one colour on the Verse screen, in the
  Arabic and in every translation, and on the Match words screen. A translation that renders the
  words apart shows both in that colour. Groups next to each other still never share a colour.
- **Matching several translations at once:** a translation's menu > "Match words in all
  translations" opens the Match words screen with every translation shown on the Verse screen. The
  Arabic and the options stay at the top; below, each translation with its count and its own "Not
  translated". Choose an Arabic word once, then tap its words in each translation. Chips at the top
  leave translations out; the choice is kept on the phone (`match_together`). One Save saves every
  translation that changed, each as its own edit.
