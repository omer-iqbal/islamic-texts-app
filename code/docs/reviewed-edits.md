# The reviewed text, and the user's own hadith translations: plan (2026-12-16)

**Extended 2026-12-23:** every text is corrected in the app and kept in `data/text/` with its own
corrections list, so that corrections can be sent back to the source projects: see
`text-corrections.md`.

**Built (phase 1, 2026-12-17/18):**

- `data/text/` for the 21 Quran translations and their notes (plain format, 2,394 surah files,
  148,651 passages); `14_text.py` copies it into the database with the `verification` table, and
  `app_bundle.py` stops if the database's text differs from it.
- The app: `lib/src/edits/` (`store.dart` for `edits.sqlite`, `overlay.dart` puts waiting edits over
  the app's text in the Verse screen, the ruku view and the notes, `label.dart` the "Verified" badge
  and the passage menu, `editor.dart` with `pieces.dart` and `markers.dart`). A translation whose
  every ayah is verified says "(verified)" in its name.
- The way back: each save copies `edits.sqlite` to the phone's `Download/mushaf-study/`;
  `code/pull_edits.ps1` pulls it (first step of `check.ps1 -Phone`, which then installs nothing if
  the pull fails), `-Apply` runs `apply_edits.py`, 14 and the bundle.
- Urdu: the bundled font is a copy with the Allah rule (`code/pipeline/font_allah.py`); the stored
  letters are drawn exactly as `urduDisplay` used to draw them, so `urduDisplay` is gone.
- Not in phase 1: the `passage` and `link` tables (phase 2 with the notes' links; `translation_text`
  and `commentary` stay until then), the markdown format.

**Decided for phase 2 (2026-12-18):** permanent string keys, print editions and source copies,
page markers and quotes, every translation shown: see "Keys, editions and pages" below. Samples of
the format: `code/docs/markup-samples.md`.

**Status:** approved by the user in the Claude Doc
https://claude.ai/artifact/GRroHqNmBcB68X9Acw6veq; phase 1 built (above). The Doc
has the plan in the user's terms; this file adds the technical design. If the two differ, the Doc and the user's comments win.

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
  Changed 2026-12-25, see "What Verified covers" below.
- **Each verification records the printed copy,** and readers can see it.
- **The user's own translations are ordinary books:** one English with notes, one
  Urdu with notes. Nothing special in the schema.
- **States Draft, Needs another look, Complete.** All ship, with the state shown.

### What Verified covers (the user, 2026-12-25)

- **A verse's mark covers its translation and its notes.** A note has no mark of its own. Its notes
  are those that the markers in its text open (`verseNotes` in the app, `verse_notes` in
  `14_text.py`: the ayah's own note of that number, else the first in the surah). An edition that
  shows another edition's notes covers those (`notes_of` in `books.csv`).
- **Correcting a covered note ends the mark,** in every translation that uses that note. So does
  correcting the translation. Matching words does not.
- **It stays in the translation's menu.** "Verified, all translations here" in the same menu marks
  every translation shown on the Verse screen that is not verified yet. It asks once for the printed
  copy of each. If a question is cancelled, nothing is recorded.
- **The ruku view has the same menus,** and "Verify this ruku" at the end of a ruku marks all its verses
  in one go (the user, 2026-12-26; see `contextual-reading.md`).
- **A comment of a Quran commentary can be marked verified:** at the end of the comment, or from its
  menu. It cannot be corrected in the app yet (issue 18). This works for every commentary, not only
  Wahiduddin Khan's. The edition's own print is suggested, except for QUL's texts, whose print is
  not known.
- **Settings > Verifying > Progress** counts the comments verified in each commentary.

The marked-up text below is the user's idea, worked out here for review.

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
| h01 (`hm.full_stop`) | final full stop added to hadith English: since 2026-12-23 not stored; the app adds it when it shows the text | 31,711 texts |
| 13 (`clean`, `parse`) | `{{N}}` written `[^N]` | 6,077 |
| 13 | HTML entities decoded | 2,034 |
| 13 | spaces at line ends 653, `<br/>` 6, markdown backslashes 7 | 666 |
| 13 | typed markers repaired 3, typed notes split off 3 | 6 |
| h01 (`hm.quotes`) | Arabic: straight quotes to guillemets: no longer made (2026-12-23: the quotes show as printed) | 6,314 hadith |
| 15 | Italics of the print kept as `<i>...</i>`, in Wahiduddin Khan's English translation (approved by omer-Iqbal 2026-12-25) | 56 stretches in 52 ayahs |
| 15 | Spaces of Wahiduddin Khan's Urdu translation, which its PDF does not store and we had worked out wrongly: `translation_spaces.csv` (approved by omer-Iqbal 2026-12-25) | 122 places in 120 ayahs |
| 16 | The surahs' numbers in the notes of Yusuf Ali's 1938 edition in Roman numerals, as the print has them ("ii. 255", typed "2:255"): `yusuf_ali_1938_references.csv` (asked for by omer-Iqbal 2026-12-27; `translation-editions.md`) | 2,445 references in 1,791 notes |
| 16 | The same edition's references to the Bible as printed ("Matt. v. 17"), and those to surah 5, which the print numbers otherwise, with both numbers: `[v. 85](quran:5:82)` (omer-Iqbal, 2026-12-27) | 246 and 51 references |
| 16 | The straight quote marks in the verses of Yusuf Ali's 1938 edition curly, as the print has them, one for one (`print_quotes.py`; approved by omer-Iqbal 2026-12-30; `translation-editions.md`). The verified verses stay verified | 4,252 marks in 2,141 verses |

Script 08 (Tanzil) changes nothing. The six repairs in row five are shown to the
user one by one.

Lane (05 v2.0, approved by omer-Iqbal 2026-12-23; details in `lane-salmone-text.md`). The text
stays complete: each change below adds markup, and the proof in 05 reads the source's text back
from it.

| Script | Change | Count |
|---|---|---|
| 05 | U+2015 before each `-bN-` sense marker kept, in `<span class="bar" hidden>`: the app starts the sense on a new line instead (v1 deleted it) | 41,916 |
| 05 | the lone `*` after a main headword kept, in `<span class="star" data-bw="*" hidden>` | see 05's report |
| 05 | Arabic in Perseus's Buckwalter written in Arabic letters, the source's spelling kept in `data-bw` | 390,605 spans |

## The text: one marked-up text per book (proposed)

> **Superseded 2026-12-19** by `word-matching.md`: every text is a record with a key, in its own
> table; no `passage` or `link` table; a commentary on an ayah or a hadith is one complete record,
> never pieces joined back. The markup tags, keys, editions and proof below still hold where
> `word-matching.md` keeps them.

Worked out with the user on 2026-12-16; waiting for their review. Each book is kept
as **one** text with markup in `data/text/`. The printed text and all lookup tables
are derived from it.

### Plain or Markdown

`edition` gets a field `format`:

- `plain`: shown exactly as stored, nothing escaped. Most downloads start this way.
- `markdown`: for a book that needs italics, links, explanations or word matches. A
  script escapes the real `*`, `_`, `[`, `<`, `\` and backticks, and a `#` at the
  start of a line, after the user's yes for each book.
- Another kind of Markdown is converted to ours at import.

### The markup (agreed with the user 2026-12-17)

CommonMark, with GitHub's footnotes, plus our own HTML-style tags, as wikitext
(`<ref>`, `<section>`), MDX and Hugo do. No curly brackets. Changing this later means
rewriting every marked-up passage, so it is fixed.

```
## 2:255                                        where a passage starts
*word*  **word**                                italics, bold
__z__uhr                                        letters underlined in the print
(blank line)  /  backslash at a line's end      new paragraph  /  line break
[^45]   and below it   [^45]: The note          note marker and note
[note 30](note:30)  [3:2](quran:3:2)            references
![Map of Badr](figure:badr)                     figure or map
<w n="2">we worship</w>                         translated words
<hadhf ar="...">I begin</hadhf>  <added>is</added>
<meaning place="1:5:2" term="...">text</meaning> explanation of a word
<question>text</question>  <answer>text</answer>
<topic name="patience">text</topic>             topic of a stretch
<section id="riba">text</section>               a part others may quote
<include ref="quran:2:275" translation="preferred"/>   another text placed here (articles only)
<page n="245"/>  <page ed="salafiyya" n="3:245"/>       where a print turns the page
<q ref="quran:4:163">the words as printed</q>           a quote in a source text
```

- **Headings and notes are standard Markdown.** A heading is needed because 1,342 notes
  and 765 ayah translations have line breaks inside them.
- **Notes sit under their ayah,** in the translation's file. The reader looks a marker up
  within its ayah: in 5 cases a number repeats inside a surah, never inside an ayah.
- A note's later paragraphs are indented by four spaces, as Markdown requires; the
  build removes the indent.
- **Our tags wrap text or are self-closing.** Everything else is plain Markdown.
- **A source's own markup stays as the source has it; what we add is a tag** (the user,
  2026-12-23). For example, the hadith print files keep OpenITI's and Shamela's `###` heading
  marks, `#`/`~~` paragraph marks, `PageV` page markers and `ms` milestones, and mark each
  hadith, chapter and book with our `<hadith>`, `<chapter>` and `<book>` tags
  (`hadith-sources.md`, "The hadith in data/text"). The app hides the source's markup when it
  shows the text.
- **Underlined letters** (the user, 2026-12-30, issue 133): the 1938 print of Yusuf Ali underlines the z of zuhr. The user types
  two underscores on each side of the letters, in a verse or a note, and the text keeps them: `__z__uhr`, `a__dh__an`,
  `*__z__uhr*` in italics. `__dh__` is one line under both letters, `__d____h__` a line under each. The app underlines the
  letters and never shows the underscores, except in the editor. Only letters count: the web copy of Ayub Khan has two
  underscores for a dash (437 of them, none around letters alone), and Markdown would read them as bold.
- **A paragraph inside a verse** (the user, 2026-12-31, issue 136): a line break in a translation is a line of the print, so an
  empty line starts a new paragraph (Yusuf Ali, 6:71). The user leaves one empty line in the editor. In the file, where a blank line
  already parts two lines, a line with only a backslash stands for it. Not at the start or the end, nor two together. In a note
  one line break is a paragraph already, so an empty line is refused there.
- **Tags nest but don't overlap.** For a stretch that must cross a tag, a paired form:
  `<topic start="patience"/>` ... `<topic end="patience"/>`, as wikitext's sections.
- **Questions and answers** are listed on their Verse or Hadith page and by book.
- **Topics** gather stretches from all books. Their names come from one list the user
  controls. A topic stays within one passage.
- `<` is in one text; it is escaped.
- Attribute values are numbers or Arabic, never Buckwalter (its letters include `<`,
  `>`, `|`, `{`, `}` and `*`).
- **Reading the markup:** Markdown libraries exist for Python and Dart, but installing
  one needs the user's yes. Otherwise our own small reader. Both tested on the same cases.

### Articles and includes

An article is a book written by the user, in `data/text/articles/`. It can place other
texts inside itself:

```
# Riba in the classical commentaries
<include ref="quran:2:275" translation="preferred"/>
Ibn Kathir explains:
<include ref="ibn-kathir:2:275#riba" lang="en"/>
```

- `translation="preferred"` uses the reader's chosen translator.
- `#riba` is a `<section id="riba">` in that passage.
- A translation has the same address as the text it translates, so an include can ask
  for the original, a named translation or the reader's choice.
- Included text is not copied: a later correction shows in the article too.
- `link` has one row per include ("quoted in 3 articles"). The build stops if an
  include points to a text or section that does not exist.

### Explanations of words

The place is surah:ayah:word. The term is a dictionary form; it need not occur in the
Quran (then its root is given too). Either may be left out. Example: Maududi's note 6
is attached to 1:5:2 (lemma `Eabada`) and explains the noun `EibaAdat`; only the root
`Ebd` joins the two, so the markup has to name the term.

| Word page | With a term | With a place only |
|---|---|---|
| The word at that place | in full | in full |
| The same lemma elsewhere, Quran or hadith | in full, labelled with book and ayah | one line, opens on a tap |
| The term itself, anywhere | in full, labelled | does not apply |
| Other words of the root | one "Related" line | nothing |

Explanations for the current verse or hadith come first; the rest are folded by book.
This is a lookup rule, not markup. The hadith data has both `EibaAdap` (52) and
`EibaAdat` (9), so the build joins such spellings.

### Matching a translation to the Arabic words

```
<w n="1">You alone</w> <w n="2">we worship</w>, <w n="3">and You alone</w>
<w n="4">we ask for help</w>.
```

| Case | Written as |
|---|---|
| Phrase to phrase | `n="2-3"`, or `n="2,5"` if the Arabic words are apart |
| One Arabic word, English words apart | the same number twice |
| A suppressed word brought out (hadhf) | `<hadhf>`, with the Arabic in `ar` if known |
| A word only English grammar needs | `<added>` |
| An Arabic word left untranslated | nothing; listed once the ayah's matching is complete |

- **One copy.** With the markup removed, the result is the printed translation with its
  italics and notes. The build makes it and proves it.
- **Two editor modes:** "Correct the text" hides the matches; "Match words" locks the text.
- **Correcting a word** keeps its match. If matched words are removed, the ayah is shown
  to the user again.
- **"Verified" and "matching complete" are separate marks.**
- **Script suggestions** stay in a separate file until the user confirms them.
- **Corrections and matches go in separate commits.**
- Parts of an Arabic word can come later (`3.1`).

### Rules for the files

- **Files:** one per surah or hadith book: `quran/en.sahih/002.md`,
  `hadith/ar.fath-al-bari/001.md`.
- **Proof:** with the markup removed, the text equals the import character for
  character, apart from approved changes and the user's corrections.
- **Seals cover the words and punctuation,** not the markup.
- **`data/text/verified.csv`:** edition, address, print, date, seal; several rows for a
  passage checked against several prints. The seal of a verse is the SHA-256 of its text without
  word tags, then of each covered note as `[^N]: note`, with blank lines between. The seal of a
  commentary's passage is that of its stored text. `14_text.py` checks the translations' rows,
  `t02_tafsir_db.py` the commentaries'; each leaves the other's alone.
- **Adding markup by script needs the user's yes,** one kind at a time, with counts and
  samples. About 4,270 notes have a reference written like 2:255 (a few may be Bible or
  hadith numbers); about 2,840 name a note by number.
- **Addresses are checked.** The build stops if one points nowhere. If correcting a
  hadith's Arabic changes its words, its matches and explanations are listed.
- `.gitattributes`: `data/text/** -text`.
- **Sessions never print or diff these files.**

### Keys, editions and pages (decided by the user 2026-12-18)

**Every passage has one permanent key** that always resolves to it, also used in the markup:

```
book:place[:edition[:part]]
```

| Text | Key |
|---|---|
| The Arabic ayah (word table; an address only) | `quran:2:255` |
| An Arabic word | `quran:2:255:3` |
| A translation of it | `quran:2:255:yusufali-1938` |
| A note in that translation | `quran:2:255:yusufali-1938:45` |
| A surah's introduction (before ayah 1; user, 2026-12-21: `intro`, not ayah 0) | `quran:2:intro:maududi-...` |
| A surah's closing section (after its last ayah), if a work has one | `quran:2:ending:...` |
| A section's heading and introduction | `quran:2:21:yusufali-1938:intro` |
| A commentary on several ayahs | `quran:2:1-5:ibnkathir-...` |
| A hadith (word table; an address only) | `bukhari:276` |
| Its translation, its commentary | `bukhari:276:muhsinkhan-...`, `bukhari:276:fathalbari-...` |
| A book or chapter of a collection | `bukhari:kitab1`, `bukhari:bab1` (numbering decided in the hadith phase) |
| A note inside a commentary | `bukhari:276:fathalbari-...:3` |
| A dictionary entry | `lane:` and its headword (rule decided when imported) |
| A dictionary entry, by root (user, 2026-12-21): book:edition:place | `lisan-al-arab:dar-sadir-1414:ktb` (root in Buckwalter, as printed) |

- **A place is numbers** (surah, ayah, word; a hadith's number in the collection's one
  numbering), or `kitabN` / `babN` for a collection's books and chapters, or a surah's `intro` /
  `ending` (`quran:2:intro`; in a file keyed by surah and ayah alone, `2:intro`; never `2:0`). **An edition id starts
  with a letter.** The part is a note number as printed (`45`, `25a`, `2122-A`) or `intro`.
- A translation, note or commentary sits under the place it belongs to, so "everything on 2:255"
  is every key starting `quran:2:255:`.
- **Keys and edition ids are permanent.** The build stops on a duplicate key and on any
  reference or include that resolves to nothing.
- **In a file** the folder gives the book and edition (`quran/yusufali-1938/001.md`), a heading
  gives the place (`## 1:2`, `## 2:21 intro`, `## 1:0`) and a note line its number (`[^20]:`).
  The full key is derived from these.
- **Short references:** `[n. 19](note:19)` is note 19 of the same edition, in the same surah first;
  the build stops if it is still ambiguous. Anything else is written with its full key.
- **Order is `seq`,** the book's reading order; the key is for finding, not for sorting
  (`quran:2:10` sorts before `quran:2:9`).
- **The Arabic of the Quran and of the hadith stays in the word tables** (`word`, `hadith_word`):
  their keys are addresses, not files.

**Editions are of two kinds:**

- **A print edition** is named for its print: `yusufali-1938`. It is what the user verifies and
  corrects to match that print.
- **A source copy** is named for its source: `yusufali-tanzil`. It stays as copied, as a witness.
- The choice is made once, before verification starts: the copy to be corrected toward a print
  gets the print's name. The new name for each of the 21 current editions goes to the user for a
  yes before anything is renamed (cheapest now: no corrections or verifications yet).

**Every translation is shown in the app,** the three web copies included, each labelled with its
source, so the user can compare them while correcting. They are not copies of each other
(2026-12-18, `output/reports/web-editions-differences.html`): Pickthall differs in one word (6:32),
Yusuf Ali in 48 ayahs, and the Asad web copy is another text (4,593 of 6,236 ayahs differ, no
notes). `duplicate_of` no longer hides anything.

**Commentary files follow the book's own order,** one file per volume or kitab, with keys in their
headings, so reading the passages in `seq` order gives the whole book back. Footnotes by a modern
editor are a separate edition (`fathalbari-...-editor`); how their markers sit in the author's text
is settled when the first such book is imported.

**Pages** are self-closing markers where the print turns the page: `<page n="14"/>` for the
edition's own print, `<page ed="salafiyya" n="3:245"/>` for another printing. They may sit
anywhere, inside a passage or a word, and several paginations can share a file. A page is
everything between two markers. Page views are a later phase, for example the Yusuf Ali 1938 page:
the section's heading and introduction, then two columns (Arabic from the word table on the
right, his translation on the left, ayah by ayah), then the page's notes. The columns are a rule of
that view, not markup. Where the print splits an ayah's Arabic across pages, a small layout table
(page, first word) is needed, as for the mushaf.

**Quotes** in a source text keep their printed words and are marked `<q ref="quran:4:163">...</q>`
so the reader can tap through. An `<include>` replaces nothing in a source text: includes are only
for the user's own articles. Adding `<q>` by script is markup: counts and samples to the user
first, kind by kind.

### Tables built from it

```
edition      facts about each book, with `format`        from our list of books
passage      (key PRIMARY KEY, edition_id, seq, text)    THE TEXT, refilled from data/text/ on
                                                         every build; index on (edition_id, seq)
verification (key, print, date, seal)                    copied from verified.csv
link         (kind, key_type, key, show,                 COMPUTED from passage.text
              passage_key, start, end)                   index on (key_type, key)
```

- **`passage` holds every book:** translations, notes and commentaries, Quran and hadith.
  It replaces `translation_text`, `hadith_translation_text`, `commentary` (built, holding
  17,696 notes) and `hadith_commentary` (proposed in `hadith-commentaries.md`, not built).
- `seq` is only the order in the book. No `parent_seq`: nesting is in the markup.
- **`link` can be dropped and rebuilt at any time.** It holds no text and nothing the
  user typed. `start` and `end` are offsets into `passage.text`.
- The Arabic text stays in `word` and `hadith_word`.

**How `link` reaches the Word page.** Maududi's explanation on 1:5 gives four rows:

| `key_type` | `key` | `show` |
|---|---|---|
| place | `1:5:2` | full |
| lemma | `Eabada`, the lemma of 1:5:2 | full |
| lemma | `EibaAdat`, the term | full |
| root | `Ebd` | related |

With a place only, the lemma row has `show` = line and there is no root row. The page
looks up its word's place, lemma and root (from `morph` or `hadith_morph`), then shows
`start` to `end` of each passage found. An explanation found by several keys is shown
once, in its fullest form.

- Word matches are rows of kind `match` with a place key, one for each Arabic word.
- References are rows of kind `mention` ("which notes mention this verse"). Opening a
  link, note or figure needs no table: the address is in the markup.
- Questions are rows with their passage's place as key; topics have the topic's name;
  includes have the address they quote.
- For an edit still waiting on the phone, the app computes that passage's rows itself.

### Script `14_text.py`

Runs after 08, 13 and h01, before `app_bundle.py`.

1. **First run:** writes the files from the approved import and checks that they
   equal the database.
2. **Every later run** compares the import with the files, without markup:

   | Passage | Import differs from the file | Result |
   |---|---|---|
   | untouched | no | fine |
   | untouched | yes | **stops**, lists the addresses for the user |
   | corrected or verified | either | the file's text stays; counted, and listed if the import changed since the last run |
   | added by the user | the import now has one | the file's text stays; listed |

   The user accepts a list with `--accept <list>`. A session runs it only on
   the user's word.
3. **Checks every seal,** copies the files into `passage` and `verification`, then
   computes `link`.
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
      print, refs, created_at, updated_at, deleted, device_id,
      verifier,      -- schema 2: who verified
      notes)         -- schema 3: the notes a verified verse covers, as they were read (JSON)
meta (key PK, value)   -- device_id, the printed copy per edition
```

| `kind` | `edition_id` | `place` | `part` |
|---|---|---|---|
| `quran_translation` | `en.sahih` | `2:255` | empty |
| `quran_note` | the edition that owns the note (`notes_edition_id` resolved) | `2:255` | `note_no`: `25a`, `2122-A`; corrected, never verified alone |
| `tafsir` | the commentary's edition | the passage key: `2:1-5`, `2:intro` | empty; verified, never corrected |
| `page` | a translation, a commentary or a hadith's print | `2:255`, `2:1-5`, `bukhari:12` | empty; the pages of the print it stands on: `base_text` and `text` are pages, `306`, `306-307` when it goes on to a later page (2026-12-31), or `3:5`, `3:5-7` with a volume (2026-12-28); of a hadith only the one it starts on. A commentary's goes into `pages.csv` beside its text, whose page markers stay; a hadith's into `reviewed-pages.csv` beside its copy |
| `group` | a translation | `2:6` | empty; whether a group of verses that the print sets together starts at this verse: `base_text` and `text` are `first` or `joined` (2026-12-30). Goes into `data/text/quran-groups/` |
| `hadith_text` | the print's name, `tawq-al-najat-1422` | the hadith key, `bukhari:12` | empty; a hadith's Arabic, corrected and verified (2026-12-28; "The hadith's Arabic" below) |
| `hadith_translation` | `en.siddiqui.muslim` | the sunnah.com number | empty |
| `hadith_translation` | `en.own`, `ur.own` | the hadith key | empty |
| `hadith_note` | `en.own`, `ur.own` | the hadith key | `note_no` |

- **Shown at once:** `lib/src/edits/overlay.dart` puts waiting edits over the
  app's text where it is loaded: `Content.verse`, `Content.hadithData`,
  `contextual/divisions.dart` and `loadNote`.
- **Cleared when they arrive:** at start, an edit whose text and verification are in
  the app's database is removed. Others stay and stay visible. A commentary's marks are looked at
  when its database is first opened; one whose text is another in the new build is dropped.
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
- **A note that the text lacks** (the user, 2026-12-27: the number is confirmed before the note is written).
  1. Type its marker into the translation, as `[^839-A]`, and save.
  2. The number opens a note without text; if the surah has that number already, it opens that note.
  3. "Edit the text" in the note's menu writes it (`Edits.openedNote`; `base_text` is NULL).

  `apply_edits.py` puts it where its number belongs (839, 839-A, 840) and lists it as `added`. It is held
  if no verse of the surah has its marker. Writing it ends the marks of the verses that open it.
- **Other markup** is hidden in the same way and keeps its place around the words.
- **Pieces:** text over about 2,000 characters is cut at paragraph and sentence
  ends for editing only. The pieces joined are the text, character for
  character (tested on the full data, counts only).
- **Emphasis** (`*word*`) and newlines stay as typed.
- **Urdu:** the bundled font is a copy with one added rule (`code/pipeline/font_allah.py`):
  in its first stage, heh right after lam, lam (no mark between) becomes shadda, dagger
  alif, Urdu heh, which is what `urduDisplay` did to the text. A test draws five words both
  ways and compares the pixels: equal. So text fields show the ligature too, and
  `urduDisplay` is gone (2026-12-18).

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
   - a verified verse whose notes are not the ones read on the phone, or that does not say which
     they were (schema 2, and it has notes): held, to be verified again;
   - anything else: held and listed. The edit keeps waiting on the phone.
4. **If anything changed:** script 14, `t02_tafsir_db.py` (the commentaries' marks), then
   `app_bundle.py`, which stops if its copy of a text differs from `data/text/`.
5. **Commit** only `data/text/`, message "Text: ..." with counts per edition,
   after the gate passes. The push waits for the open question.

Each build with new text gives the databases new hashes, so the phone copies
them again at the next start. Phase 1 measures it.

Every edition ships and is shown, the web copies included (decided 2026-12-18).

## My translations (built 2026-12-18, before phase 2)

The user asked for them early, so that the app is usable while the keys are thought over.
They use the phase 1 files and tables; phase 4 moves them into `passage` with the rest.

- **Editions:** `data/text/own.csv` (edition_id, language, direction, name) lists them:
  `en.own` and `ur.own`, "My translation". An own edition is named `<language>.own`
  (script 14 checks it; the app knows them by it). They have no import, no corrections
  and no verifications: every passage is the user's.
- **Files:** the Quran as every translation, `quran/<own>/NNN.md`. Hadith:
  `hadith/<own>/<collection>.md`, the same form with `## N` headings (the key is
  `collection:N`). Notes are `[^n]:` under their passage, numbered 1, 2, 3 in the order of
  their markers on each save.
- **State:** `data/text/status.csv` (edition_id, at, note, status, date), one row per own
  translation passage: `draft`, `needs_look` (Needs another look) or `complete`.
- **Tables:** script 14 writes the own editions' `edition` and `edition_name` rows (source
  `own`), their Quran text into `translation_text` and `commentary`, their hadith text into
  `hadith_translation` (id `<own>.<collection>`) and `hadith_translation_text`, their hadith
  notes into `hadith_translation_note`, and `status.csv` into `text_status`; it reads all of
  them back. It stops if an own passage is on an ayah or a hadith that does not exist.
- **Phone:** the edit kinds `quran_translation`, `quran_note`, `hadith_translation` and
  `hadith_note`, with the `status` column (no schema change). An empty text removes the
  passage. `apply_edits.py` writes them into the files and `status.csv`.
- **App:** own editions are not in the translation chooser. Under the chosen translations
  each own translation with text is shown with its state and a menu (Edit, Delete); each
  without text has a button "My translation: English" / "Urdu". The editor: the text,
  "Add a note at the cursor", a field per note in marker order, the state, Save. Leaving
  with changes asks first. Own notes open from the marker in a sheet.

### Later, in phase 4

- `edition` gains a column for what it translates (`quran` | `hadith`), and the
  seven rows of `hadith_translation` move into it. `loadTranslations` lists only Quran
  editions. The new column re-creates `edition`: run 08, 13 and h01, then 14.
- The notes become passages in the same table as every other book's.
- If a hadith key no longer has its `refs` after an import, script 14 stops and
  names the hadith that has them.

## The rule in `CLAUDE.md`

In force since 2026-12-16. Phase 1 adds: `data/text/` is the text, the database and
the app are built from it, and it is never printed or diffed.

## Tests

- **`code/pipeline/tests/`:** seals (one character changed in a verified and in
  an unverified passage must fail; added markup must not); markup removed equals the text; each row of script 14's table; database and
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
   font). Then `data/text/`, markup, seals; store, Verse screen menu, editor, badge,
   pull, build.
2. **Keys and Quran notes.** New edition ids (the user's yes first), `passage` with keys in
   place of `translation_text` and `commentary` in the app, every translation shown; then the
   `link` table, references as links, pieces, missing notes.
   Then word explanations, proposed by script and confirmed by the user.
3. **Hadith: the Arabic text** (built 2026-12-28, below) **and the translations** (not started), and My edits.
4. **Own translations.**
5. **Word matching,** starting with one Quran translation.
6. **The dictionaries.**
7. **Page views** (Yusuf Ali 1938, Fath al-Bari), from page markers.
8. **Before general release:** what other people get, and how unfinished texts show.

Shared files, claimed for each small edit: `content.dart`, `settings.dart`,
`app.dart`, `app_bundle.py`, `CLAUDE.md`, `check.ps1`. No new package is needed.

## The hadith's Arabic (the user, 2026-12-28)

- **In the app:** the line "Arabic" above the hadith has the page of the print, the Verified badge
  and the menu: edit the text, correct the page number, verified, undo. The text is edited whole,
  with every mark; a line break starts a new line, as in the print. A correction shows at once.
- **Saved whole:** a hadith the user corrects or verifies has its full text in `reviewed.md`, beside
  the Shamela copy, which never changes. The database takes its words from there. So what was checked
  stays, even if another digitized text replaces the copy.
- **Why there is also a map** (`reviewed-words.csv`): the chain marks (`isnad.csv`) and the dictionary
  links name the copy's words by position. The map says which words of the copy the reviewed words
  stand for, and `app_bundle.py` carries the positions through it. A word the user added has no
  dictionary link; a tap looks it up by its form.
- **What names a hadith's word in `data/text/` counts the copy's words,** never a reviewed text's. A
  script that decides links reads `hadith_db.rows(h01, root, reviewed=False)`.
- **Another digitized text:** after the user's yes to the new copy, `hadith_reviewed.py --new-copy`
  makes the map again and lists in `data/text/hadith/corrections.csv` where the two texts differ.
  `hadith_db.py` stops until that is done.
- **Files:** `hadith_reviewed.py`, `apply_edits.py` (writes them), `hadith_db.py` (tables
  `hadith_reviewed`, `hadith_word_base`, `hadith_text_verification`), and in the app
  `lib/src/edits/hadith_text.dart`.
- **Not built:** correcting the hadith's English translations.
