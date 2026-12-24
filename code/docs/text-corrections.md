# Corrections to every text, and reports back to the sources

Decided by the user on 2026-12-23. This extends `reviewed-edits.md`, the plan the Quran
translations were built on, to every text, and adds the way back to the source projects.

## The decision

- **Every text is corrected in the app,** the way the Quran translations are now. The user
  checks a passage against a print and fixes it on the phone. `code/pull_edits.ps1` and
  `apply_edits.py` bring the fix into `data/text/`. No session corrects a text by hand.
- **Every text is kept in `data/text/`,** including the hadith and their translations,
  which the 2026-12-21 rule left out. The Quran's Arabic text stays as decided: QUL,
  unchanged, read from `data/raw`.
- **Why:** some source projects ask for corrections to be sent back. Each correction must be
  findable again, with its place in the source's own terms and the print it was checked
  against. Git alone does not give that. Its diffs mix corrections with re-cuts, link files
  and approved formatting, and commit ids have already changed once.

## A text in `data/text/`

1. **Base copy.** The import writes the text exactly as the source has it, as one commit (the
   rule of 2026-12-21). The files keep the source's own references: volume, page, hadith number,
   entry id. The commit message names the source's version: its release, commit or download
   date, and where it came from.
2. **Approved formatting** (`reviewed-edits.md`) comes in later commits of its own, or the check
   applies it as a rule. It is never listed as a correction: the sources do not want it.
3. **Corrections** come only from the app. `apply_edits.py` writes the new text and one row in
   the text's corrections list. The verification (print, verifier, time and seal) goes into
   `verified.csv`, as for the translations.
4. **The check.** Each text's import check rebuilds the import from `data/raw`, applies the
   approved rules, and compares the result with `data/text/`. It stops on a difference that is
   not listed, or on a listed place that is not in the text. `14_text.py` already does this for
   the translations.
5. **The database** is copied from `data/text/` and read back. Nothing on the way matches,
   links or changes the text.

## The corrections list

There is one list per text, in its own folder: `data/text/<folder>/corrections.csv`. The
translations keep theirs at `data/text/corrections.csv`. Every list has the translations'
columns, so one report script reads them all:

| Column | Holds |
|---|---|
| `edition_id` | the edition |
| `at` | the place: the source's own reference, or a key that maps to it |
| `note` | the note's number, when the correction is in a note; empty otherwise |
| `date` | when the correction was made |
| `kind` | `corrected` or `added` |
| `import_sha256` | a fingerprint of the source's text there when it was corrected |

- **No text in the list.** The old and new text are not copied in: the report reads them from
  the import and from `data/text/`, so the list cannot drift from the text.
- **Source updates.** `import_sha256` shows when a new version of a source changed the text
  under a correction. The source may have fixed it.
- **Shared files.** `verified.csv` and `people.csv` stay shared by every text. The commentaries on
  the Quran use it since 2026-12-25 (`reviewed-edits.md`, "What Verified covers").

## Reports back to the sources

- **The report script** (still to build) writes, for one source, the corrections not yet sent,
  and those changed since they were sent. For each one it gives the place in the source's
  terms, the source's text, the corrected text, the print it was checked against (from
  `verified.csv`) and the date. The user sends it the way that project asks.
- **What was sent:** `data/text/reported.csv` has one row per correction sent: `edition_id`, `at`,
  `note`, `date`, `where` (an issue link or the project's channel) and `answer` (empty,
  `accepted`, `declined` or `fixed in <version>`). The row is added when the report goes out.
  The checks do not read this file.
- **A new version of a source** is downloaded beside the old one: `data/raw` never changes. Its
  import is compared with the old base copy. A correction the source now has can be closed.
  Every other change in the source is shown to the user before `data/text/` takes it.

## Who builds what

These are the projects from the audit of 2026-12-22 ("Project audit: the gaps so far").

- **Each text's project** puts its text into `data/text/` as a base copy with an empty
  corrections list, and makes its check read the list:
  - P2: the hadith;
  - P3: Lane and Salmone;
  - P4: Lisan;
  - P5: tafsir;
  - P6: the hadith commentaries.

  Tafsir, the commentaries and Lisan are in `data/text/` already: they need only the list and
  the check. The hadith's list is `data/text/hadith/corrections.csv` (2026-12-23); the base
  copies are `data/text/hadith/<collection>/<print>/<collection>.md` and the English
  `data/text/hadith/<collection>/<translation id>/<collection>.md` (`hadith-sources.md`).
- **P9, corrections in the app for every text,** builds the rest:
  - the app's edit kinds, editor and Verified badge for each text;
  - `apply_edits.py` writing to each text's list;
  - `reported.csv` and the report script.

  It starts with the Quran translations, which already have their list and check, and takes
  on each other text once that text has both.
