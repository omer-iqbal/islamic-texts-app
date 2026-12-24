# Hadith commentaries: import log

What was done to bring the classical hadith commentaries (shuruh) in, step by step, and what the
app needs in order to show them. Read this before importing the next work or building the screens.
The research and the decisions behind it are in `hadith-commentaries.md`. Add new steps at the
end of "Log" as they happen.

## Where things stand (2026-12-22)

| Work | Key (book:edition) | `data/text/` | Database | App |
|---|---|---|---|---|
| Ibn Hajar, *Fath al-Bari* (Bukhari) | `fath-al-bari:salafiyya-1380` | yes | yes (`hc_db.py`) | yes (2026-12-21): the Hadith screen's Commentary section, `commentary.sqlite` |
| al-Nawawi, *al-Minhaj* (Muslim) | `minhaj:dar-ihya-1392` | yes (2026-12-22) | yes | in `commentary.sqlite` (the same screen reads every edition); not yet checked on the phone |
| Ibn Raslan, *Sharh Sunan Abi Dawud* (Abu Dawud) | `ibn-raslan:dar-al-falah-1437` | yes (2026-12-22) | yes | in `commentary.sqlite`; not yet checked on the phone |
| al-Sindi, *Kifayat al-Hajah* (Ibn Majah) | `kifayat-al-hajah:dar-al-jil` | yes (2026-12-22) | yes | in `commentary.sqlite`; not yet checked on the phone |
| al-Zurqani, *Sharh* on the Muwatta (Malik) | `zurqani-muwatta:thaqafa-diniyya-1424` | yes (2026-12-22) | yes | in `commentary.sqlite`; not yet checked on the phone |
| al-Mubarakfuri, *Tuhfat al-Ahwadhi* (Tirmidhi) | `tuhfat-al-ahwadhi:dar-al-kutub-al-ilmiyya` | yes (2026-12-22) | yes | in `commentary.sqlite`; not yet checked on the phone |
| al-Sindi, *Hashiya* on al-Nasa'i | `hashiyat-al-sindi-nasai:matbuat-islamiyya-1406` | yes (2026-12-22) | yes | in `commentary.sqlite`; not yet checked on the phone |
| al-Suyuti, *Zahr al-Ruba* on al-Nasa'i | `zahr-al-ruba:matbuat-islamiyya-1406` | yes (2026-12-22) | yes | in `commentary.sqlite`; not yet checked on the phone |
| The other 16 shortlisted works | decided when each is imported | no | no | no |

The shortlist is `data/overrides/hadith_commentary_shortlist.csv`. Its `key` column holds a work's
book:edition once the user has said yes to importing it, and `hc_import.py` refuses a copy that
has no key yet.

## The user's rules for this import

- **The user's decisions are signed `omer-Iqbal`** (the user's GitHub user name, 2026-12-22), in
  the `decided_by` column of any decisions file, such as `books-decided.csv`.
- **Keys** (2026-12-21): `book:edition:place`, e.g. `fath-al-bari:salafiyya-1380:52`. Keys are
  permanent.
- **One complete record per hadith** (2026-12-19), never pieces joined back. No `parent_seq`, no
  `kind`. Markup goes inside the record.
- **Only what the source holds** (2026-12-19): "If it's not in the source, we don't have it." The
  Shamela copies mark no isnad, matn or printed hadith, so none of these is marked.
- **The editors' footnotes are imported** and recorded as the editor's (2026-12-19).
- **Page numbers come in** because the source has them (2026-12-19). They are stored for every
  record, so the app can cite the print for scholars (2026-12-21).
- **Both hadith texts are shown for now:** ours, and the one printed in the commentary, so the
  user can check them against the print. **Conflicts are shown under both hadith, labelled,** so
  the user can decide on them while studying (2026-12-19).
- **The database first, the screens later** (2026-12-21): the screens will be built for all the
  sources being imported now, together.
- **The original text is never changed** (CLAUDE.md). The user corrects `data/text/` to match the
  print, and a re-import never overwrites it unasked.
- **Everything is in `data/text/`** (2026-12-21): "the text is never modified but we will add
  links, markup etc." Links and markup are written to files in `data/text/`, kept under version
  control. "The rule is to be able to drop the DB and recreate from texts without requiring
  additional processing."
  - So `hc_db.py` only copies `data/text/hadith-commentary/` into the database. It does no
    matching and no linking; it only checks that the keys point to our hadith, books and chapters.
  - The scripts that decide links (`hc_link.py`, `hc_chapters.py`) write their answers into
    `data/text/`. They are not run again on a rebuild.

## The pipeline, in order

All scripts are in `code/pipeline/` and run from the project root with
`.venv\Scripts\python.exe -I`. Steps 1 to 4 were done once for all the works, and steps 5 to 7
are run for each work.

| Step | Script | What it does | Writes |
|---|---|---|---|
| 1 | `hc_download.py` | Downloads every copy listed in `data/overrides/hadith_commentary_copies.csv` (Shamela 4 pages from Hugging Face, OpenITI texts), each pinned to a revision and checksummed | `data/raw/hadith/commentaries/`, `manifest.json` |
| 2 | `hc_check.py` | Checks each copy: pages, vowels, numbers, how much of our hadith it prints | `output/reports/hadith-commentaries-check.{md,json}` |
| 3 | `hc_place.py` | Finds the phrases a commentary quotes in our hadith | reports |
| 4 | `hc_link.py` | Links each record of a copy to our hadith: by number and text, number only, text only, and so on | `output/hadith_commentaries/links/`, reports |
| 5 | `hc_import.py --copy <copy>` | Cuts the copy into records and writes them as text files, then proves that the files give back the source | `data/text/hadith-commentary/<book>/<edition>/`, `editions.csv`, `output/reports/hc_import-<book>-<edition>.md` |
| 5b | `hc_chapters.py --edition <book:edition>` | Links each heading to our book or chapter, in the book's order | `.../<book>/<edition>/chapters.csv`, `output/reports/hc_chapters-<book>-<edition>.md` |
| 6 | `hc_db.py` | Copies `data/text/hadith-commentary/` into the database as it is, then reads it back to prove it | tables in `output/content/content.sqlite`, `output/reports/hc_db.md` |
| 7 | `app_bundle.py` | Builds the app's databases; the commentary tables go into `commentary.sqlite`, a file of their own | `code/app/assets/` |

- **`hc_import.py` and `data/text/`:**
  - A run that would write the same bytes changes nothing.
  - A run that would write a different text stops, because the folder may hold the user's
    corrections.
  - `--replace` overwrites the folder, and is run only after the user's yes.
- **Re-linking:** `hc_link.py` depends on our hadith text (`content.sqlite`). Once a work is in
  `data/text/`, its links are frozen in `links.csv`; re-linking means re-importing with the user's
  yes.

## The text files

They are in `data/text/hadith-commentary/`, tracked by Git. Sessions never print or diff them.

```
editions.csv                         one row per edition (columns below)
verified.csv                         key, print, verifier, verified_at, seal (header only so far)
fath-al-bari/salafiyya-1380/
    vol-01.md ... vol-13.md          the records, one file per printed volume, in the book's order
    vol-01-editor.md ...             the editor's footnotes, one record per page that has any
    links.csv                        one row per record: its hadith and how it was linked
    chapters.csv                     one row per heading linked to our book or chapter
```

- **A file is a list of records,** each written as `## <place>`, then a blank line, then the
  record's text, then a newline. Records are separated by a blank line. Reading a file and writing
  it again gives the same bytes, and `hc_import.py` checks this.
- **Record places:**

| Place | The record |
|---|---|
| `52` | A hadith record: from the line of the copy's number 52 (or from where the print sets the hadith's text, just before its number) to the next record |
| `1541-1542` | Two consecutive hadith numbers that start on the same line of the print, so they are one record |
| `matn:778` | The hadith's text where the print gives it apart from the commentary (Ibn Raslan): shown with record `778` |
| `text:5` | A hadith the copy prints without one of our numbers, found by its text |
| `head:6:12` | One of the copy's own headings (a kitab, a bab), on vol. 6, p. 12, up to the next record. `-2`, `-3` are added when a page has several |
| `vol:7` | A volume's opening lines, before its first record |
| `intro` | Text before the first record of the work (none in the Fath) |
| `editor:6:629` | The editor's footnotes of vol. 6, p. 629, in the `-editor.md` files |

- **Added to the source's text:**
  - a page marker `<page n="V:P"/>` where each printed page starts;
  - the `## place` headings;
  - Shamela's line breaks (CR) written as LF.

  Nothing else was added. Without the markers, the records give back the source pages
  character for character.
- **From the source, kept as is:**
  - the copy's heading tags, `<span data-type='title' id=toc-N>...</span>`, with a few written
    `data-type="title"` and no id;
  - pictures, as `<img src='data:image/jpg;base64,...'>`: 2 in the Fath;
  - footnote markers in the text: `(` + U+00AC + a number + `)`;
  - HTML entities (`&lt;`, `&gt;`);
  - Shamela's vowels;
  - the number as the copy prints it. The Fath prints Arabic-Indic digits.
- **`links.csv` columns:** `place, hadith_key, last_hadith_key, number, linked_by,
  other_hadith_key, vol, page, file, merged_into`.
  - A row with `merged_into` is a record that starts on the same line as another record. Its text
    is in that record: for example, hadith 1542 is in `1541-1542`, and 78 heading tags wrap a
    hadith's number line.

- **`chapters.csv` columns:** `place, record, collection, book_no, chapter_no, title_dice, hadith`.
  - `place` is a heading (`head:6:12`).
  - `record` is the record that holds the heading's text: the heading's own record, or (78 times)
    the hadith record whose first line the heading tag shares.
  - `chapter_no` is empty when the heading is one of our books (a *kitab*).
  - `title_dice` (0 to 1) measures how far the heading's title words agree with our title's.
  - `hadith` tells where the first hadith after the heading is: `agree` (in that chapter or book),
    `differ` (in another) or `none` (no hadith follows).
  - `hc_chapters.py` writes it once. A different file stops a re-run unless `--replace` is given
    (after the user's yes). `hc_import.py` leaves the file alone.

## The database

`hc_db.py` writes these tables to `output/content/content.sqlite`. They are rebuilt on every run,
and `app_bundle.py` does not copy them into the app yet.

```
hadith_commentary_edition (edition_id PK 'fath-al-bari:salafiyya-1380', work 'fath-al-bari',
    edition 'salafiyya-1380', collection 'bukhari', title, author, print, source 'shamela4-1455',
    shamela_id, pages_sha256 (of the source's pages.jsonl), left_out)

hadith_commentary (
    key PK            'fath-al-bari:salafiyya-1380:52'    = edition_id || ':' || place
    edition_id, collection, place
    seq               reading order in the work (1, 2, ...): read a whole work ORDER BY seq
    hadith_key        'bukhari:52' (NULL for headings and volume openings)
    last_hadith_key   'bukhari:1542' for a range, else NULL
    other_hadith_key  a conflict: the hadith whose text the record carries, else NULL
    number            the number as printed (Arabic-Indic digits in the Fath); NULL if none
    linked_by         number_text | number_neighbours | number | text | weak | conflict
                      | heading | volume
    first_page        'V:P': the print's page where the record starts
    last_page         'V:P': the page where it ends
    text              the record, exactly as in its file
    UNIQUE (edition_id, place); INDEX (edition_id, seq); INDEX (hadith_key, edition_id))

hadith_commentary_link (hadith_key, edition_id, place, how)  PK (hadith_key, edition_id, place)
    how = record   the record is about this hadith (each hadith of a range; a record merged into
                   another points to the one that holds its text)
          other    a conflicting record whose text is this hadith's

hadith_commentary_editor (key PK 'fath-al-bari:salafiyya-1380:editor:6:629', edition_id,
    place 'editor:6:629', page '6:629', text)

hadith_commentary_chapter (edition_id, place 'head:6:12', record, collection, book_no,
    chapter_no (NULL for a book), title_dice, hadith)   PK (edition_id, place)
    INDEX (collection, chapter_no)                        copied from chapters.csv

hadith_verification (key, edition_id, place, print, verifier, verified_at)   INDEX (key)
```

- **Checks:** `hc_db.py` stops, and writes nothing, if:
  - a record has no row in `links.csv`, or a row has no record;
  - a hadith key is not one of ours, or a key repeats;
  - a verification's seal is not the SHA-256 of the record's text;
  - a verifier is not in `data/text/people.csv`;
  - the text read back from the database is not the files' text.
- **`hadith_verification`** is separate from `verification`, which is keyed by surah, ayah and
  note (the user's answer, 2026-12-19). It is filled from `data/text/hadith-commentary/verified.csv`,
  one row per check.

## For the app (the screens, built later)

**Built (2026-12-21)** in `code/app/lib/src/commentary.dart`, drawn by `shamela_text.dart`
(shared with the tafsir), tests in `test/commentary_test.dart`:

- **The Hadith screen's Commentary section**, under the translations: a row for each linked
  record, with the label below and its pages. Conflicts and weak links have their label in the
  accent colour. A hadith with no record says so.
- **A chapter's commentary** is a row "On the chapter", shown above the first hadith of the
  chapter, with the weaker chapter links labelled as below. It is left out when it is the
  hadith's own record.
- **The record's screen:**
  - the citation, then the label, then the text;
  - page markers are drawn as small labels;
  - Arabic-Indic digits are drawn in the system font, because Hafs draws them as ayah-end
    ornaments (the hadith numbers at the start of a record looked like ayah numbers);
  - a footnote marker is a small number in a tinted box with a finger-sized target. It opens
    the editor's notes of its page in a sheet, headed as the modern editor's and not Ibn
    Hajar's;
  - buttons for the record before and after;
  - pinch to change the text size.
- **Not built yet:**
  - the settings "Turn on diacritics" and "Show the hadith from the commentary as well";
  - the hadith printed in the commentary is shown as part of the record, as the print has it;
  - reading a whole work from its start.
- **Size:** `commentary.sqlite` is 70.4 MB. Fath al-Bari's text is 62 MB, the rest indexes and
  links.


**Records under a hadith** (the Hadith screen's Commentary section):

```sql
SELECT c.*, l.how, e.title, e.author, e.print
FROM hadith_commentary_link l
JOIN hadith_commentary c ON c.edition_id = l.edition_id AND c.place = l.place
JOIN hadith_commentary_edition e ON e.edition_id = c.edition_id
WHERE l.hadith_key = ?
ORDER BY e.edition_id, c.seq;
```

**The label for each record**, worded from `hadith-commentaries.md` and `number`:

| `linked_by` | Label |
|---|---|
| `number_text` | "No. 52 in the print: number and text agree" |
| `number_neighbours` | "No. 52 in the print: the records before and after agree" |
| `number` | "No. 52 in the print: number only" |
| `text` | "Found by its text: the print gives no number of ours" |
| `weak` | "Found by its text, but the record holds little of it: check" |
| `conflict` | Under the hadith the number names (`how` = record): "Conflict: numbered 3634; its text is 3633's". Under the other (`how` = other): the same words. The user decides while studying |

A range, such as `1541-1542`, is shown under each of its hadith, with a note that it covers them
all.

**Showing the text** (the stored text stays complete; only the display changes):

- **`<page n="V:P"/>`:** hide it, or show it as a small page break ("6:630").
- **`<span data-type='title' ...>...</span>`:** show its content as a heading.
- **`<img src='data:image/jpg;base64,...'>`:** show the picture.
- **Footnote markers** `(` + U+00AC + N + `)`: show them as a raised N. Tapping one opens the
  editor's note of the same page: the record `edition_id:editor:V:P`, where V:P is the last page
  marker before it.
- **Editor's notes** are labelled as the modern editor's, not the author's.
- **Vowels:** a setting, "Turn on diacritics (provided by Shamela)", hides them on display.
- **The hadith as printed in the commentary:** a setting, "Show the hadith from the commentary as
  well". For now it is shown, folded, beside ours, so the user can check it against the print.
  The commentary text is not cut: the app shows the record's opening, where the print sets the
  hadith.

**Citing the print** (for scholars), from `hadith_commentary_edition` and the record's pages:

> Ibn Hajar al-'Asqalani, *Fath al-Bari bi-Sharh Sahih al-Bukhari* (al-Maktaba al-Salafiyya, Cairo,
> 1380-1390 AH), vol. 6, pp. 629-631.

`first_page` and `last_page` give the range: one page is "p. 629". A record never runs across
two volumes (`hc_db.py` counts this: 0 in the Fath). To cite a passage inside a record, use the
last page marker before it.

**A chapter's commentary** (Ibn Hajar on Bukhari's chapter title, from the Chapter view or above a
hadith):

```sql
SELECT c.* FROM hadith_commentary_chapter h
JOIN hadith_commentary c ON c.edition_id = h.edition_id AND c.place = h.record
WHERE h.collection = ? AND h.chapter_no = ?;   -- a book: h.book_no = ? AND h.chapter_no IS NULL
```

- When `record` is a hadith record (the heading shares its line), show that record: the chapter
  title is its first line.
- Label the weaker links: `hadith` = agree with `title_dice` < 0.5 means "found by its hadith; the
  title differs from ours"; `differ` means "title agrees; the hadith after it are in another
  chapter".

**Reading a whole work:** `WHERE edition_id = ? ORDER BY seq`. Heading records (`head:`) and
volume openings (`vol:`) are part of the book and have no hadith.

**Size and storage:** the Fath is 62 MB of text. The plan in `hadith-commentaries.md` ("Size") is
a database file of its own, `commentary.sqlite`, added to `app_bundle.py` when the screens are
built, after measuring on the phone.

## Log

### 2026-12-17 to 2026-12-19: research, download, linking

- **Research:** 76 classical commentaries were researched, with authors who died in 1353 AH or
  earlier. Every copy was downloaded (78 Shamela 4 books and 81 OpenITI versions) and checked.
  Commits `baa323d`, `6f1e1e2`, `58adad3`.
- **Shortlist:** quoted phrases were placed in our hadith, and 24 works were shortlisted, one copy
  each. Commits `13ba54e`, `a658321`.
- **Linking:** `hc_link.py` was written (commit `6cf10c3`). In the Fath, 7,167 records agree by
  number and text.
- **Schema:** the user cancelled pieces joined back into notes. `quran_commentary.parent_seq` and
  `kind` were dropped (commit `d91d01c`).

### 2026-12-19: trial import of the Fath (output/ only)

- `hc_import.py` v0.1 wrote the trial to `output/` (commit `694fec1`), and the user reviewed it.

### 2026-12-21: the Fath into data/text and the database

**The user's go-ahead**, with the key `fath-al-bari:salafiyya-1380:<no>`, page numbers for every
record (for citations), and the screens left for later.

**Changes:**

- **Shortlist:** new columns `key`, `title` and `author`, filled for the Fath.
- **`hc_import.py` v0.2:**
  - writes `data/text/hadith-commentary/fath-al-bari/salafiyya-1380/` and `editions.csv`;
  - never overwrites a different text without `--replace`.
- **`data/text/hadith-commentary/verified.csv`:** created, with its header only.
- **`hc_db.py` v0.1:** new, with the tables above.

**Ran:**

```
python code/pipeline/hc_import.py --copy shamela4-1455
python code/pipeline/hc_db.py
python code/pipeline/app_bundle.py
```

**Results:**

- **The source:**
  - 7,996 pages: 7,508 with text, and 488 empty. The introduction volume (*Hady al-Sari*) has no
    text in this copy, so it is not in the import.
  - 13 volumes with text.
  - 4,137 heading tags; 505 pages of editor's footnotes, with 575 markers in the text; 2
    pictures.
  - 2 literal `<ToRem>` (as `&lt;ToRem&gt;`), probably left over from Shamela. They are listed
    for the user and kept.
- **Added:**
  - 7,508 page markers;
  - the record headings;
  - 73,470 CRs written as LF.
- **Records:** 11,423.
  - 7,355 hadith records: number_text 7,167, number_neighbours 9, text 160, weak 15, conflict 4.
  - 4,057 headings and 11 volume openings.
  - 505 editor records.
  - 86 merges: 80 heading tags on a hadith's line, and 6 ranges (`1541-1542`, `2278-2279`,
    `5855-5856`, `6014-6015`, `6575-6576`, `7015-7016`).
- **Proof:**
  - `hc_import`: the files give back every page and every footnote, character for character.
    The files are byte for byte the trial's.
  - `hc_db`: the database's text, read back, equals the files' text.
- **Links:**
  - 7,361 of our 7,380 Bukhari hadith have a record.
  - 19 have none: `bukhari:1298, 2153, 2497, 2574, 3391, 3429, 3955, 4187, 4239, 4253, 4258,
    4259, 5525, 5617, 5815, 6332, 6888, 7193, 7368`. Most are probably inside a neighbouring
    record, to be looked at when verifying.
- **Conflicts** (each shown under both hadith):

| Record | Its number names | Its text is | Page |
|---|---|---|---|
| 3633 | 3633 | 3634 | 6:629 |
| 3634 | 3634 | 3633 | 6:629 |
| 4291 | 4291 | 4290 | 8:18 |
| 7558 | 7558 | 7557 | 13:528 |

- **Pages:**
  - every record has a first page;
  - 3,737 records run over several pages, the longest over 31;
  - none crosses a volume.
- **`app_bundle.py`:** the app's databases are unchanged. `content.sqlite` grew by 28 KB: the
  provenance rows of the new tables.

**Open, for the user:**

- ~~The spelling of the edition in the key~~: `salafiyya-1380` approved by the user (2026-12-21).
- The keys table in `reviewed-edits.md` still shows the commentary key as `bukhari:276:fathalbari-...`.
  It is updated to `fath-al-bari:salafiyya-1380:<place>` once that table is free; the Lisan
  session holds it on 2026-12-21.
- *Hady al-Sari* (the introduction volume) needs another source if it is wanted.

### 2026-12-21: the headings linked to our books and chapters

**The user's go-ahead** for the link. Links and markup go in `data/text/`, and the database can
always be dropped and rebuilt from it.

**Changes:**

- **`hc_chapters.py` v0.1:** new. It writes `chapters.csv`.
- **`hc_import.py`:** its overwrite check now looks only at its own files (volume files, editor
  files, `links.csv`), so it never touches `chapters.csv`.
- **`hc_db.py` v0.2:** copies `chapters.csv` into `hadith_commentary_chapter` and checks each row.

**Ran:**

```
python code/pipeline/hc_chapters.py --edition fath-al-bari:salafiyya-1380
python code/pipeline/hc_db.py
python code/pipeline/app_bundle.py
```

**How the matching works:**

- The Fath's heading tags: 4,137, of which 4,057 are heading records and 80 are inside a hadith
  record.
  - By their first word: 97 *kitab*, 3,916 *bab*, 124 other (sub-headings, *fasl*).
- **Books:** the 97 *kitab* headings were aligned with our 97 books in order, and all were
  linked:
  - 85 agree by title and by the hadith that follow;
  - 8 by the hadith only;
  - 4 by title, with the next hadith in another of our books.
- **Chapters:** within each book, the other headings were aligned with that book's chapters in
  order. A pair counts only if the titles agree (Dice >= 0.5) or the hadith after the heading is
  in that chapter. In all, 3,850 headings were linked, and 3,753 of our 3,811 chapters have one:
  - 3,557 agree by title and hadith;
  - 85 by title alone (chapters with no hadith);
  - 203 by the hadith alone (the titles differ);
  - 5 by title, with the next hadith in another chapter.
- **Title agreement:** 3,096 links have Dice 0.9 or more, and 52 have under 0.1. These are
  labelled in the app (above), for the user to verify.
- **Not linked:** 287 headings, mostly sub-headings inside a chapter that already has its
  heading. They still belong to the hadith after them by the book's order. The list is in
  `output/reports/hc_chapters-fath-al-bari-salafiyya-1380.json`.
- **Our chapters with no heading:** 58, 25 of them with hadith.
- **A second run** gives the same file ("unchanged").
- **`hc_db`:** 97 book links and 3,753 chapter links, all checked against our tables.
- **`app_bundle.py`:** the app's databases are unchanged except for the provenance rows.

### 2026-12-22: *al-Minhaj* into data/text and the database

**The user's go-ahead** (2026-12-22): "Go ahead with al-minhaj, we will use the key
minhaj:dar-ihya-1392". The copy is Shamela 4 book 1711 (`shamela4-1473`), after the print of Dar
Ihya' al-Turath al-Arabi, Beirut, 2nd printing 1392 AH, 18 parts bound in 9 volumes. A page is
cited by part and page (`<page n="5:40"/>` is part 5, p. 40), as the print numbers them.

**Changes:**

- **Shortlist:** the row of `shamela4-1473` now has its key, title ("al-Minhaj Sharh Sahih Muslim
  ibn al-Hajjaj") and author ("Yahya ibn Sharaf al-Nawawi (d. 676 AH)").
- **`hc_import.py` v0.3**, two fixes in `ranges()` (where two consecutive hadith that start on one
  line become one record, `2002-2003`), each with a test. The Fath never had either case, and its
  files are unchanged by them ("unchanged" on a rerun):
  - a heading tag on the same line was taken for one of the pair's hadith, which stopped the run;
  - a conflict on the pair's second hadith lost the hadith its text is (4 records).
- **`hc_chapters.py` v0.2**: some title tags of this copy are never closed in their record (their
  `</span>` comes after the next hadith starts), so 150 or so headings, among them the opening of
  books 6, 7, 12, 42 and 43, read as empty. Now a tag left open is read to the end of its line; a
  tag alone on its line that holds the next tag is read to the first `</span>`, as before. Tested.
  - For the Fath this changes one row of its `chapters.csv`: `head:4:129`, an unclosed tag, keeps
    its chapter (1166) and its score goes from 0.00 to 0.24. Rewritten on the user's yes
    (2026-12-22, below).

**Ran:**

```
python code/pipeline/hc_import.py --copy shamela4-1473
python code/pipeline/hc_chapters.py --edition minhaj:dar-ihya-1392
python code/pipeline/hc_db.py
python code/pipeline/app_bundle.py
```

**The source:** 4,086 pages, none empty; 18 parts; 1,144 heading tags; no editor footnotes and no
pictures. **Added:** 4,086 page markers, the record headings; Shamela's CR written as LF (6,386).
**Proof passed:** the records, page markers removed, give back every page's text in order,
character for character, and every file reads and writes back to the same bytes.

**Records:** 3,251, in `vol-01.md` .. `vol-18.md` (11.6 MB):

- 2,127 hadith records, linked by: number and text 948, number between confirmed 215, number only
  768, text only 73, weak 59, conflict 64;
- 1,117 heading records and 7 part openings;
- 80 starts shared a line and became one record (53 hadith, 27 heading tags);
- a record's number is the copy's, Abd al-Baqi's (`108` names our `muslim:286`); `hadith_key` is
  ours. A record often covers several of our hadith (Nawawi explains a group at once), so the
  links name 4,244 of our 6,355 hadith.

**Why 2,111 of Muslim's hadith have no record:** Nawawi passes over many hadith (1,765 by
phase 1's count, in `hadith-commentaries.md`), and 768 records are linked by number only, because the copy does not print the hadith. More rest
on the number than in the Fath, so the labels per `linked_by` matter more here.

**Conflicts:** 64, listed in `output/reports/hc_db.md` with their pages (the first: record 108 is
numbered for our 286 but its text is 284's, 2:115). 4 of them are a pair record whose text is the
pair's other hadith, so that hadith already has the record.

**Headings (`chapters.csv`):** 1,144 headings (kitab 52, bab 1,002, other 90); 978 linked.

- **Books:** 50 of our 56. Not linked: book 1 (the introduction, which has no kitab) and books 14,
  18, 21, 23 and 27, where the copy has no tagged kitab heading (nothing is guessed).
- **Chapters:** 928 of our 1,445 have a heading. The copy tags about 1,000 bab headings, so 476
  of our chapters with hadith have none.
- **Evidence:** title and hadith agree 749; title only 91; hadith only 136; title, with the next
  hadith elsewhere 2. Dice 0.9 or more: 511; under 0.1: 49. Not linked: 166 headings.

**Database (`hc_db.py`):** both editions, the text read back equal to the files. The Fath's
counts are unchanged. *al-Minhaj*: 3,251 records, 4,244 hadith with a record (31 with two or
more), links: record 4,215, other 60; 1,795 records over several pages, none over two parts.

**App bundle:** `commentary.sqlite` 70.4 MB to 84.6 MB (14,674 records, 11,640 links, 4,828
heading links). The app's Commentary section queries every edition by hadith key, so Muslim's
hadith now show Nawawi's records with no app change.

**Open:**

- Checking Muslim's Commentary section on the phone (the phone was held by another session).
- The user verifies the links and the 64 conflicts.

### 2026-12-22: the Fath's chapters.csv rewritten with hc_chapters v0.2

**The user's yes** (2026-12-22): "go ahead and rewrite it. It's version controlled."

```
python code/pipeline/hc_chapters.py --edition fath-al-bari:salafiyya-1380 --replace
python code/pipeline/hc_db.py
python code/pipeline/app_bundle.py
```

One row changed: `head:4:129` (book 30, chapter 1166, hadith agree), title score 0.00 to 0.24,
because its title tag, never closed, is now read. Every other row, and every count of `hc_db.py`,
is the same (3,850 headings linked; 97 books; 3,753 chapters).

### 2026-12-22: Ibn Raslan on Abu Dawud into data/text and the database

**The user's go-ahead** (2026-12-22): "Go ahead with Ibn Raslan for Abu Dawud next"; the key
`ibn-raslan:dar-al-falah-1437`, chosen by the user. The copy is Shamela 4 book 131521
(`shamela4-8254`), after the print of Dar al-Falah, Fayyum, 1437 AH / 2016, 20 vols. Shortlist:
title "Sharh Sunan Abi Dawud", author "Ibn Raslan al-Ramli (d. 844 AH)". No script changed.

```
python code/pipeline/hc_import.py --copy shamela4-8254
python code/pipeline/hc_chapters.py --edition ibn-raslan:dar-al-falah-1437
python code/pipeline/hc_db.py
python code/pipeline/app_bundle.py
```

**The source:** 13,108 pages, none empty, in 19 volumes (the print has 20; the copy holds no
pages of a 20th); 2,015 heading tags; the editor's footnotes on 12,650 pages; no pictures.
**Added:** 13,108 page markers and the record headings; CR written as LF (45,878). **Proof
passed.** 26 MB of text files.

**Records:** 7,291: hadith 5,268, headings 2,004, volume openings 19; 15 shared a line and became
one (4 hadith, 11 heading tags). Hadith records by link: number and text 4,673, number between
confirmed 118, number only 446, text only 24, weak 1, conflict 6. The copy's numbers are ours.

**Database:** 5,272 of our 5,274 hadith have a record. The two without are `abudawud:3311`
(book 22) and `abudawud:4437` (book 40). Records over several pages: 2,418; none over two volumes.

**Conflicts (6):**

| Record | Its number names | Its text is | Page |
|---|---|---|---|
| 565 | 565 | 566 | 3:587 |
| 1557 | 1557 | 1556 | 7:422 |
| 3034 | 3034 | 3029 | 13:107 |
| 3454 | 3454 | 3455 | 14:356 |
| 3622 | 3622 | 3623 | 15:11 |
| 4333 | 4333 | 4334 | 17:178 |

**Headings (`chapters.csv`):** 2,015 headings (kitab 42, bab 1,881, other 92); 1,832 linked.

- **Books:** 40 of our 43. Books 7, 24 and 30 have headings in the copy whose titles match ours
  (7:5, 14:257, 15:655), but they do not start with the word kitab, which is what
  `hc_chapters.py` looks for. They are left unlinked; a later version could also accept a
  heading whose title matches a book.
- **Chapters:** 1,792 of 1,920 have a heading (128 without, 87 of them with hadith).
- **Evidence:** title and hadith agree 1,668; title only 152; hadith only 12. Dice 0.9 or more:
  1,731; under 0.1: 8. Not linked: 183 headings.

**For the app: this copy's footnote markers differ from the Fath's.** The text marks a footnote
with a plain "(1)", not "(" + U+00AC + "1)". Each editor record starts with "(1) " (12,444 of
12,650). A record starting with "=" (about 190) continues the previous page's last footnote, as
in the print. A plain "(1)" in the text can also be something else, so the app should match the
marker against the page's editor record before treating it as a footnote. The text is stored
as it is.

**App bundle:** `commentary.sqlite` 84.6 MB to 118.0 MB, mostly the editor's footnotes (13,155
editor records in all three editions).

**Open:** checking Abu Dawud's Commentary section on the phone; the user verifies the links and
the 6 conflicts. (Books 7, 24 and 30: linked the same day, below.)

### 2026-12-24: Ibn Raslan's hadith 1 to 437 were a list in the editors' introduction (hc_import v0.5)

**The user's yes** (2026-12-24): "fix the links too".

**What was wrong:** the editors' introduction (vol. 1, up to p. 290) has a numbered list of Abu Dawud's 437
teachers (pp. 19-92). `hc_link.py` keeps the longest in-order run of the copy's numbers, and the list's
were the run's beginning, so hadith 1 to 437 opened biographies of teachers ("number only").

**Change (tested):** the shortlist has a column `numbers_from`, the printed page the author's own text begins on
(`1:291` here, Ibn Raslan's preface; empty for every other work). No number and no printed hadith before it counts.

**Ran:** `hc_import.py --copy shamela4-8254 --replace`, `hc_chapters.py --edition ibn-raslan:dar-al-falah-1437
--replace`, `hc_db.py`, `scan_db.py`, `app_bundle.py`.

- **The text is the same,** character for character, in all 19 volumes; only where records begin changed
  (vols. 1-4, 11 and 12).
- **Hadith 1 to 437:** all linked in vols. 1-3 (number and text 423, between confirmed 11, by text 3).
- **The work:** number and text 4,673 to 5,094, between confirmed 118 to 129, number only 446 to 10, text only
  24 to 28, weak 1 and conflict 6 as before; 7,291 records to 7,288.
- **Phone check (2026-12-24):** Abu Dawud 1 shows "number and text agree", vol. 1, pp. 304-308, and opens Ibn
  Raslan's commentary on it.
- **Headings:** 1,900 linked to 1,901, none to another chapter than before; title and following hadith agree on 1,898
  (was 1,749).

**Then open, now done (next section):** in 3,029 of the 5,239 numbered records the commentary "[n]" stood in a
neighbour's record.

### 2026-12-24: Ibn Raslan's hadith open with their commentary (hc_setout, hc_import v0.6, hc_db v0.3)

**The user's yes** (2026-12-24): "Yes, fix it so when the user opens 778, it shows the Hadith (is in Ibn Raslan's
book) and then the commentary."

**The print:** a chapter's hadith come first ("778 -", "779 -"), then "* * *", then the commentary on each
("[778]", "[779]"). A record started at either number, so most held the short hadith text only.

**The rule** (`hc_setout.py`, for a copy whose `layout` is `apart` in `hadith_commentary_shortlist.csv`; only this
one):
- A hadith's record starts at its "[n]", or where the chapter's hadith end if it is the first commentary
  after them (the heading given again and his words on it stay with it).
- The hadith's text is a record of its own, `matn:<n>`, `linked_by` = `matn` (`how` = `matn` in the database).
  The app shows the two together: "The hadith in this book", then "The commentary", each with its page in the
  print. The lists and "previous" and "next" go from commentary to commentary.
- A hadith whose text is followed at once by its commentary stays one record.
- A misprinted number is settled by the text; a hadith in parts ("4512/ 1 -", "[2299/ 1]") starts at the first.

**Counts:**
- **Text:** identical to before in all 19 volumes; only the `##` place headings moved.
- **Records:** 7,288 to 11,707: matn 4,401 (new), number_text 5,094 to 5,244, text 28 to 27, conflict 6 to 3,
  number, number_neighbours and weak 140 to 0, headings 2,001 to 2,013, volumes 19.
- **Our hadith with a record:** 5,272 to 5,274 of 5,274.
- **Opening on their own commentary:** 5,128. For 145 the book has no commentary under that number, so the record
  is its text and what follows. One ("[2505]") stands in a heading's record of vol. 1.
- **Records that also hold another hadith's "[n]":** 7 (441, 657, 1593, 2718, 3101, 3307, 4595).
- **Conflicts:** the book's 749, 750 and 751 are our 751, 749 and 750: shown under both numbers.
- **Chapters:** 1,901 linked, none to another chapter than before.
- **The other seven works:** every count the same.

A heading's record that holds only its title (1,770 of 2,013) is no longer shown as commentary on the chapter.

**Checked on the phone** (2026-12-24, at 82ec118): 778 shows its hadith (vol. 4, p. 434; the link opens that page)
and then "[778]" (p. 438); 777, whose hadith the copy numbers "77", the same; 789, alone in its chapter, reads
through as one record; the book's list gives each hadith once, by its own first words. "Previous" opened a line
too low: fixed (82ec118), looked at again.

**Open, for the user to decide: the editors' footnotes of this work do not open.** Its marks are a plain "(2)", not
the marker the app knows from the Fath, so they are drawn as text. Of 67,007 such marks, 65,699 have a note of
that number on their page, 753 are on a page whose notes lack the number, and 555 on a page without notes.

### 2026-12-22: books not titled kitab (hc_chapters v0.3)

**The user's yes** (2026-12-22): "Yes, link books 7, 24 and 30".

**Why they were missed:** in our data, Abu Dawud's books 7, 24 and 30 are not titled "kitab": they
are "bab tafri' abwab al-sujud wa-kam sajda fi al-Qur'an", "abwab al-ijara" and "bab fi al-kahin"
(Buckwalter checked). The copy's headings have the same titles (7:6, 14:257, 15:655), but step 1
matched only headings starting with kitab.

**Change (`hc_chapters.py` v0.3, tested):** after the kitab headings are aligned, a book of ours
still without a heading takes the first other heading that meets all three conditions:
- it lies between the headings of the books around it;
- its title words are all the book's (Dice 1.0);
- the hadith after it are in that book.

The chapters inside the book are then aligned as usual.

**Ran:** `hc_chapters.py` on all three editions (Ibn Raslan with `--replace`, on the user's yes),
`hc_db.py`, `app_bundle.py`.

- **The Fath and al-Minhaj:** unchanged. Al-Minhaj's six books without a heading have no heading
  that meets the three conditions.
- **Ibn Raslan:** books 43 of 43 (was 40); chapters 1,857 of 1,920 (was 1,792; 63 without a
  heading, 21 of them with hadith); 1,900 headings linked (was 1,832).
  - One earlier row changed: `head:14:257` was linked to our chapter 1299 ("abwab al-ijara", at the
    end of book 23, no hadith), and is now book 24, whose title it is. Chapter 1299 is an empty
    copy of book 24's title in our data.
  - Our chapters 481 and 1502 have their book's title (books 7 and 30) and no heading of their
    own: the book's heading stands for them.
- **App bundle:** `commentary.sqlite` 118.0 to 118.1 MB (6,728 heading links).

### 2026-12-22: al-Sindi on Ibn Majah into data/text and the database

**The user's go-ahead** (2026-12-22): "Go ahead with al-Sindi for Ibn Majah next"; the key
`kifayat-al-hajah:dar-al-jil`, chosen by the user (the work's own title, which tells it from
al-Sindi's gloss on al-Nasa'i). The copy is Shamela 4 book 9810 (`shamela4-3538`), after Dar
al-Jil, Beirut, undated (the same pages as Dar al-Fikr's 2nd printing), 2 volumes; the gloss is
printed with the Sunan, so the records hold the hadith text too (stored, as everything is).
Shortlist: title "Kifayat al-Hajah fi Sharh Sunan Ibn Majah", author "Abu al-Hasan Nur al-Din
al-Sindi (d. 1138 AH)".

**A fix first (`hc_import.py` v0.4, tested):** this copy splits each printed page into several
Shamela pages: 5,204 Shamela pages for 1,246 printed pages (2 to 9 each, always consecutive). The
headings' places (`head:V:P`, `-2`, `-3`) were numbered per Shamela page, so hundreds of places
repeated and the proof stopped the run ("a place is used twice"; nothing was committed). They are
now numbered per printed page. The other three copies have one Shamela page per printed page and
rerun "unchanged".

- **For the app:** the page marker is written where each Shamela page starts, as for every copy,
  so here the same marker (`<page n="1:59"/>`) comes several times in a row. They are one printed
  page: cite and show it once.

```
python code/pipeline/hc_import.py --copy shamela4-3538
python code/pipeline/hc_chapters.py --edition kifayat-al-hajah:dar-al-jil
python code/pipeline/hc_db.py
python code/pipeline/app_bundle.py
```

**The source:** 5,204 Shamela pages (1,246 printed), none empty, 2 volumes; 1,576 heading tags;
editor's footnotes on 1 page; no pictures. **Added:** 5,204 page markers and the record headings;
CR written as LF (9,205). **Proof passed.**

**Records:** 5,837: hadith 4,337, headings 1,499, volume opening 1; 80 shared a line and became
one (3 hadith pairs, 77 heading tags). Hadith records by link: number and text 4,309, number
between confirmed 27, text only 1. **No conflicts.** The copy's numbers are ours.

**Database:** 4,340 of our 4,341 hadith have a record; the one without is the last,
`ibnmajah:4341` (book 37, chapter 1456). Records over several pages: 891; none over two volumes.

**Headings (`chapters.csv`):** 1,576 headings (kitab 74, bab 1,498, other 4); 1,423 linked.

- **Books:** 38 of 38. The copy has 74 kitab headings, most books' heading coming twice (in the
  Sunan's text and in the gloss); the second is left unlinked.
- **Chapters:** 1,385 of 1,456 have a heading (71 without, 35 of them with hadith).
- **Evidence:** title and hadith agree 1,418; hadith only 4; title only 1. Dice 0.9 or more:
  1,400. Not linked: 153 headings.

**App bundle:** `commentary.sqlite` 118.1 MB to 129.7 MB (27,802 records in four editions).

**Open:** checking Ibn Majah's Commentary section on the phone; the user verifies the links.

### 2026-12-22: al-Zurqani on the Muwatta into data/text and the database

**The user's go-ahead** (2026-12-22): "Go ahead with al-Zurqani for Malik next"; the key
`zurqani-muwatta:thaqafa-diniyya-1424`, chosen by the user (al-Zurqani also wrote a sharh on
*al-Mawahib al-Ladunniyya*). The copy is Shamela 4 book 551 (`shamela4-532`), after Maktabat
al-Thaqafa al-Diniyya, Cairo, 1424 AH / 2003, ed. Taha Abd al-Ra'uf Sa'd, 4 vols. It weaves the
whole Muwatta into the commentary (stored, as everything is). Shortlist: title "Sharh al-Zurqani
'ala Muwatta' al-Imam Malik", author "Muhammad ibn Abd al-Baqi al-Zurqani (d. 1122 AH)". No
script changed.

```
python code/pipeline/hc_import.py --copy shamela4-532
python code/pipeline/hc_chapters.py --edition zurqani-muwatta:thaqafa-diniyya-1424
python code/pipeline/hc_db.py
python code/pipeline/app_bundle.py
```

(The first `app_bundle.py` run stopped on "Permission denied" while reading an asset file that
another session's process held; the rerun a minute later went through.)

**The source:** 4,163 Shamela pages, none empty, for 2,489 printed pages (split as in al-Sindi's
copy, so a page marker may repeat; `hc_import` v0.4 numbers the headings per printed page);
4 volumes; 765 heading tags; no editor footnotes; no pictures. **Added:** 4,163 page markers
and the record headings; CR written as LF (14,963). **Proof passed.** 15.2 MB of text files.

**Records:** 2,509: hadith 1,792, headings 717. 66 shared a line and became one (18 hadith, 48
heading tags); a hadith merged into another's record is linked to that record. The copy prints
no number of ours, so every hadith record is found by its text (place `text:<our number>`): text
1,783, weak 9. **No conflicts.**

**Database:** 1,810 of our 1,826 hadith have a record. The 16 without: `malik:` 29, 95, 159, 617,
622, 623, 652, 717, 729, 730, 828, 850, 1079, 1301, 1542, 1589. Records over several pages:
1,335; none over two volumes.

**Headings (`chapters.csv`):** 765 headings (kitab 83, bab 623, other 59); 681 linked.

- **Books:** 57 of our 61. Books 48, 49, 50 and 54 have the editor's bracketed book headings, but
  worded otherwise than ours, so the rule (all title words agree) leaves them unlinked
  (Buckwalter checked):
  - 48: "[bab al-malabis]", ours "kitab al-libas" (no word shared);
  - 49: "[bab sifat al-nabi ... wa-qadaya ukhra]", ours "kitab sifat al-nabi ..." (0.67);
  - 50: "[bab al-'ayn wa-l-marad]", ours "kitab al-'ayn" (0.67);
  - 54: "[bab al-isti'dhan wa-l-suwar wa-l-tamathil ...]", ours "kitab al-isti'dhan" (0.29).
  For the user to decide.
- **Chapters:** 624 of 763 have a heading (139 without, 78 of them with hadith).
- **Evidence:** title and hadith agree 622; title only 55; hadith only 3; title, with the next
  hadith elsewhere 1. Dice 0.9 or more: 668. Not linked: 84 headings.

**App bundle:** `commentary.sqlite` 129.7 MB to 147.4 MB (al-Zurqani's text is 15.2 MB of it).

**Open:** checking Malik's Commentary section on the phone; the user verifies the links. (Books
48, 49, 50 and 54: linked on the user's yes the same day, below.)

### 2026-12-22: the user's links for Malik's books 48, 49, 50 and 54 (hc_chapters v0.4)

**The user's yes** (2026-12-22): "Yes, link Malik books 48, 49, 50 and 54".

**How it is recorded:** not by a looser rule, which would also decide links in other works
unseen, but in a file of the user's decisions beside the text:
`data/text/hadith-commentary/zurqani-muwatta/thaqafa-diniyya-1424/books-decided.csv`, with the
columns `place, book_no, decided_by, decided_on, note`, one row per heading:

| Heading | Book | Why the rules did not link it |
|---|---|---|
| `head:4:422-2` | 48 | "[bab al-malabis]", ours "kitab al-libas": no title word shared |
| `head:4:440` | 49 | "[bab sifat al-nabi ... wa-qadaya ukhra]": Dice 0.67 |
| `head:4:505-2` | 50 | "[bab al-'ayn wa-l-marad]": Dice 0.67 |
| `head:4:575` | 54 | "[bab al-isti'dhan wa-l-suwar wa-l-tamathil ...]": Dice 0.29 |

For 48 and 50 the copy gives the title tag twice; the first (`-2`) is the book, as the rules chose
for books 47 and 51. `decided_by` is the user's GitHub user name, `omer-Iqbal` (the user,
2026-12-22: "Add my github user name ... We will do this for all the future decisions I make").
It was `user` for the first hour, before the user said so.

**`hc_chapters.py` v0.4 (tested):** reads `books-decided.csv` if there is one and applies it after
the kitab headings. It stops if a place is not a heading, a book is not ours or already has a
heading, or the heading is not between the headings of the books around it. The row's
`title_dice` and `hadith` are computed as for any row. `hc_import.py` and `hc_db.py` leave the file
alone (it is not theirs).

**Ran:** `hc_chapters.py` on all five editions (al-Zurqani with `--replace`, on the user's yes),
`hc_db.py`, `app_bundle.py`.

- **The other four:** unchanged.
- **Al-Zurqani:** books 61 of 61 (was 57); chapters 667 of 763 (was 624; 96 without a heading, 35
  of them with hadith); 728 headings linked (was 681). Only rows were added (47), none changed:
  the chapters inside the four books now line up too.
- **App bundle:** `commentary.sqlite` 147.4 MB (8,879 heading links).

### 2026-12-22: *Tuhfat al-Ahwadhi* on Tirmidhi into data/text and the database

**The user's go-ahead** (2026-12-22): "Go ahead with Tuhfat al-Ahwadhi for Tirmidhi next"; the key
`tuhfat-al-ahwadhi:dar-al-kutub-al-ilmiyya`, chosen by the user. The copy is Shamela 4 book 21662
(`shamela4-5801`), after Dar al-Kutub al-Ilmiyya, Beirut, 10 vols, undated. It does not print the
hadith. Shortlist: title "Tuhfat al-Ahwadhi bi-Sharh Jami' al-Tirmidhi", author "Muhammad Abd
al-Rahman al-Mubarakfuri (d. 1353 AH)".

**Caution for the user:** the copy's hadith numbers in brackets were added by Shamela, not printed
(see `hadith-commentaries.md`). They agree with ours, which is how the records are linked, and a
record's place is that number (`tuhfat-al-ahwadhi:dar-al-kutub-al-ilmiyya:249`). The page markers
are the print's.

```
python code/pipeline/hc_import.py --copy shamela4-5801
python code/pipeline/hc_chapters.py --edition tuhfat-al-ahwadhi:dar-al-kutub-al-ilmiyya
python code/pipeline/hc_db.py
python code/pipeline/app_bundle.py
```

**The source:** 4,874 Shamela pages (4,873 printed pages), none empty, 10 volumes; 1,841 heading
tags; no editor footnotes; no pictures. **Added:** 4,874 page markers and the record headings; CR
written as LF (38,898). **Proof passed.** 20.9 MB of text files.

**Records:** 4,169: hadith 2,327, headings 1,840, volume openings 2; 1 heading tag shared a
hadith's line. Hadith records by link: number and text 2,112, number between confirmed 104,
number only 20, text only 22, weak 16, conflict 53 (listed in `output/reports/hc_db.md`; two of
them, 2657 and 2658, on one page, 7:348).

**Database:** 2,374 of our 3,937 hadith have a record (1,563 without), the weakest so far: the
copy does not print the hadith, and it explains some books only in part. The most without a
record: book 47 (tafsir) 297, book 2 163, book 27 136, book 43 120, book 49 104, book 48 91.
Records over several pages: 2,388; none over two volumes.

**A fix in `hc_chapters.py` v0.5 (tested):** our Tirmidhi books are all titled "abwab ..." (49 of
49; e.g. "abwab al-tahara 'an rasul Allah ..."), and so are the copy's book headings ("abwab
al-tahara"). Step 1 took only kitab headings, so the first run linked 24 of 49 books and 883
chapters. Now, where most of our books in a collection are titled "abwab", a heading starting with
abwab is a book heading too, its title words all kept. Only Tirmidhi qualifies (Bukhari has 11
such books of 97), and the other five editions rerun unchanged.

**Headings (`chapters.csv`):** 1,841 headings (book-level 52, bab 1,780, other 9); 1,777 linked.

- **Books:** 48 of 49. Book 30 ("abwab al-wasaya", 9 hadith) has no heading in the copy and none
  of its hadith has a record. Books 31, 44 and 46 are linked by title (Dice 0.50 to 0.57; ours
  adds "'an rasul Allah ..."); their `hadith` reads "differ" because none of their hadith has a
  record here.
- **Chapters:** 1,729 of 2,268 have a heading (539 without, 481 of them with hadith).
- **Evidence:** title and hadith agree 1,256; title only 454; hadith only 43; title, with the next
  hadith elsewhere 24. Dice 0.9 or more: 1,295; under 0.1: 15. Not linked: 64 headings.

**App bundle:** `commentary.sqlite` 147.4 MB to 172.7 MB.

**Open:** checking Tirmidhi's Commentary section on the phone; the user verifies the links and the
53 conflicts.

### 2026-12-22: al-Sindi and al-Suyuti on al-Nasa'i into data/text and the database

**The user's go-ahead** (2026-12-22): "Finish the last book", then "Both"; the keys
`hashiyat-al-sindi-nasai:matbuat-islamiyya-1406` and `zahr-al-ruba:matbuat-islamiyya-1406`, chosen
by the user. Both glosses are printed with the Sunan (al-Mujtaba) in Maktab al-Matbu'at
al-Islamiyya, Aleppo, 2nd printing 1406 AH / 1986, 8 vols, so their page markers are the Sunan's
pages; neither copy prints the hadith. No script changed.

| | al-Sindi | al-Suyuti |
|---|---|---|
| Shamela copy | book 522 (`shamela4-503`) | book 360 (`shamela4-340`) |
| Shortlist title, author | *Hashiyat al-Sindi 'ala Sunan al-Nasa'i*, Abu al-Hasan Nur al-Din al-Sindi (d. 1138 AH) | *Zahr al-Ruba 'ala al-Mujtaba*, Jalal al-Din al-Suyuti (d. 911 AH) |
| Pages (all with text) | 2,103 | 1,125 |
| Heading tags | 52 | 34 |
| Records | 2,221: hadith 2,168, headings 52, volume 1 | 958: hadith 922, headings 34, volume 2 |
| Hadith records by link | number only 2,054, number and text 92, neighbours 1, conflict 21 | number only 867, number and text 50, neighbours 3, conflict 2 |
| Our hadith with a record | 2,187 of 5,757 | 924 of 5,757 |
| Books linked | 46 of 51 | 33 of 51 |
| Chapters linked | 5 of 2,583 | 0 of 2,583 |
| Text files | 2.4 MB | 1.5 MB |

**Proof passed** for both; no editor footnotes, no pictures.

**Why most links rest on the number:** a gloss quotes only a word or two of the hadith, too little
for the text to confirm the number. The labels per `linked_by` say so in the app.

**Why so few chapter links:** the copies tag book headings only; the chapter headings are the
Sunan's, which these copies leave out. Nothing is guessed.

**Books not linked:** al-Sindi 6, 12, 13, 30, 47; al-Suyuti 2, 3, 4, 6, 12, 13, 18, 21, 31, 32, 33,
34, 38, 41, 42, 43, 45, 46 (al-Suyuti comments on only some books). The records in them still
belong to their hadith by number.

**Conflicts:** al-Sindi 21, al-Suyuti 2 (1003, whose text is 996's, 2:171; 3228, 6:67), listed in
`output/reports/hc_db.md`.

**App bundle:** `commentary.sqlite` 172.7 MB to 178.8 MB. Every one of the seven collections now
has at least one commentary.

**Open:** checking Nasa'i's Commentary section on the phone; the user verifies the links and the
conflicts.
