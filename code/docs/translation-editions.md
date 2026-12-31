# Translation editions and their notes (2026-12-15)

The app has 24 translation editions: 6 from Tanzil (script 08), 14 from the
user's corpus, https://github.com/omer-iqbal/islamitexts-corpus (script 13),
since 2026-12-24 2 from the publisher's PDFs of two prints (script 15, below), and
since 2026-12-26 two of Yusuf Ali, 1934 and 1938 (script 16, below).
Three of the 14 hold notes, 11,403 in all, in table `commentary`: Maududi's
*Towards Understanding the Qur'an* 6,080, Asad 2003 5,321 and Pickthall 1930
two. Yusuf Ali's two have 6,290 each.

## Decisions

1. **One script per source.** 08 owns the editions whose `source` is
   `Tanzil.net`, 13 those from `islamitexts-corpus`, 15 those from
   `cpsglobal-pdf`, 16 the two from `yusuf-ali-1934`. Each rewrites only its own, in any order after 01 (on a new
   database: 08, 13, 15, 16). If the declaration of `edition` changes, run all four.
   Then 14, as always.
2. **Ids** are `en.<file name>`, such as `en.yusuf-ali-commentary-1938`.
   Tanzil's ids are unchanged. A saved choice or study plan that names a
   Tanzil edition hidden since (decision 3) opens the printed one instead
   (`keptEditions` in `lib/src/notes/editions.dart`; a test compares it with
   the database).
3. **All are imported; copies of a printed edition are not offered to the
   reader** (the user, 2026-12-24: hide the duplicates, web copies and
   Tanzil's too, and keep the printed ones). `edition.duplicate_of` names the
   edition a copy repeats, and the app lists only editions without it: 17 of
   24. To offer a copy, clear the column in `data/overrides/translations.csv`,
   run 08, 13, 15, 16, 14 and `app_bundle.py`, and take it out of `keptEditions`.
   `translation_compare.py` compares each copy with the kept edition:

   | Copy (not listed) | Listed instead | Ayahs with the same words | God/Allah | Other words |
   |---|---|---|---|---|
   | `en.yusufali` (Tanzil), `en.yusuf-ali-web`, `en.yusuf-ali-ashraf-1934` | `en.yusuf-ali-commentary-1938` | see "Yusuf Ali, 1934 and 1938" below | | |
   | `en.pickthall` (Tanzil) | `en.pickthall-meaning-1930` | 6,233 | 0 | 2 |
   | `en.pickthall-web` | the same | 6,234 | 0 | 2 |
   | `en.m-asad-web` | `en.m-asad-message-2003` | 5,935 | 0 | 168, 0.18% |
   | `en.wahiduddin` (Tanzil) | `en.wahiduddin-khan-goodword-2016` | 6,208 | 0 | 30, 0.05% |

   The rest is spelling and hyphens. Every place is in
   `output/reports/translation_compare.csv`. Not copies, so still listed:
   - the seven `-web` texts with no printed edition here (Arberry, Ayub Khan,
     Darwish and Qaribullah, Daryabadi, Khan and Hilali, Shakir, Sher Ali);
   - Maududi's two works: 18% of the words differ.
4. **None of the three typed "1938" copies is the print's text** (found 2026-12-26; this doc said otherwise before).
   They are one later revision: "Messenger" for the print's "Apostle", other words in places, and Tanzil's and the
   web copy have "Allah" for "God". The Tanzil and web copies are hidden; the third gave its place to the typed text of 1934 (below). All are recorded as public domain. **Open
   before a release:** the US copyright term of a work first published in the 1930s abroad can run 95 years.
5. **Maududi's *The Meaning of the Qur'an* opens the notes of *Towards
   Understanding the Qur'an*.** Its file has 6,077 note markers and no notes.
   The numbers are the other work's: both have the same markers in 6,179 of
   6,236 ayahs. `edition.notes_edition_id` records this, and the note's sheet
   names the work it comes from.
6. **Note numbers are text** (`commentary.note_no`): the prints have 25a,
   2122-A. A number may start again in each surah, so the app looks for the
   note on the same ayah first, then in the same surah.
7. **Each note is one complete record** in `quran_commentary`, in file order
   (`seq`), anchored to its ayah's words from the first word to the end mark.
   Paragraphs are separated by a newline. The table has no `kind` or
   `parent_seq` (dropped 2026-12-19): a note is never cut into pieces. Surah
   introductions, essays and maps come later, from other sources.

## Licences

Statuses in `translations.csv`: `recorded`, `to_verify`, `private_only`.
`private_only` means copyright with no permission recorded: **private build
only.** Of the corpus editions, the two Yusuf Ali and the two Pickthall are
public domain and the other 11 are `private_only`, as are the two prints of
script 15.

**For the user:** some publishers gave permission in an earlier project. Which
ones is not recorded here. For each, set the status to `recorded` and put the
publisher and date in `note`. Decide what ships before any release: nothing
in the build leaves out `private_only` editions yet.

## What the files hold

Counts are in `output/reports/13_corpus_editions.md`. What is odd in them:

- **Pickthall 1930** seemed to have 6,209 ayahs: the key lines of 1:1 to 2:20
  are written `|2|1|v|`. All 6,236 are there, with two notes (2:1, 2:13).
- **Yusuf Ali 1938** (the corpus's file; only its note numbers are used since 2026-12-26):
  - 6,290 notes are marked as notes. Three more (2122-A, 4876-A, 5713-A) were
    typed into other lines; the script splits them off: 6,293.
  - **33 markers have no note in the file** (45-A, 245-A, ...: the report
    lists them). They stay in the text; a tap says that the note is missing.
    They can be typed in from the print later.
  - Notes 334-336 are on both 2:282 and 2:283, with the same text. Numbers
    1-18, 121, 166, 246, 5274 and
    5592 are used nowhere.
- **Towards Understanding the Qur'an:** 6,080 notes: 6,066 with plain numbers
  and 14 with letters. 4,031 paragraphs continue notes; 23 continue the
  translation. Note 58 of surah 29 is on 29:33 and 29:35, with the same text.
- **The Meaning of the Qur'an:** 9:129 is empty in the file, so the app shows
  nothing for it there. Five markers have no note in the other work.
- **Asad 2003:** 5,321 notes, numbered again in each surah, none missing.
- **Likely slips in the two kept files** (found 2026-12-24 by comparing the copies; nothing is changed):
  issue 30 in the tracker.
- **The `-web` texts** are shown as they are, such as `__` for a dash in Ayub
  Khan. HTML entities are decoded.

## Wahiduddin Khan's translations, from the prints (2026-12-24)

The user asked for both translations from the PDFs that already gave the comments (`tafsir-sources.md` has the
prints, the PDFs and how the Urdu one is read): `en.wahiduddin-khan-goodword-2016` and
`ur.wahiduddin-khan-goodword-2023`. `15_print_translations.py` reads them; its report is
`output/reports/15_print_translations.md`. Both have all 6,236 ayahs.

**English.** The PDF holds its characters, so the text is the print's, each character once.

- A line's end is a space: none after a hyphen (all 55 are in compound words) and none beside an em dash.
- 16 spaces of the print are set at the size of a note's letter, or are only a gap. They are spaces here.
- Double spaces inside a line are kept; 9 no-break spaces before the next ayah's number are not.
- **The italics** are stored as `<i>zakat</i>` (the user, 2026-12-25): 56 stretches in 52 ayahs, mostly the opening
  letters of surahs and words such as zakat. They are part of the import, unlike the word-matching tags. A verse's
  Verified mark covers the words, not the italics.
- **Not stored:** the 1,957 letters that point to comments (their places are in the comments' `markers.csv`).
- Against Tanzil's copy: the same words in 6,208 ayahs. 2:2-3 of the copy have leftover codes of a web page in them.
  Several other places read like a later revision of the translation (3:13, 5:67, 33:39, 42:12, 68:18, 80:16).

**Urdu.** The PDF holds shapes, not letters. The comments' table gave most of them. New tables in
`data/overrides/tazkirulquran-ur/`, all made by looking at the drawing:

- `translation_letters.csv`: 344 shapes that the comments do not have, or that stand for something else here.
- `translation_placed.csv`: 1,401 words put together from strokes (79 different ones) and 46 that are pictures.
- `translation_outlined.csv`: the 185 lines of the 13 pages that are pictures altogether, typed from them.
- `translation_words.csv`: about 1,230 words and phrases that settle the spaces. The PDF stores no spaces. Half are fixed
  by the letters and signs; the others come from counting words in QUL's copy of the comments. That copy lacks some of
  the translation's words, and writes others in two ways. 583 rows are words of Tanzil's two Urdu translations; the
  others were judged by reading.

How it was checked:

- each of the 347,448 glyphs is in the text once, or among what is left out (the ayah numbers, 29 juz stars, one foot
  line, the basmala above 109 surahs, which is the text of 1:1);
- each drawn shape has one reading, and 2,219 shapes also stand in the comments, with the same reading;
- the words that no other Urdu text here has, 284 kinds, were looked at one by one;
- 28 lines picked at random were compared with the drawing, letters and spaces: no difference.

**Against QUL's copy** (2026-12-25; `data/raw/tafsir/tarteel/maulana-wahid-uddin-khan-urdu-simple.db`, downloaded by the
user; its `ayah` column repeats the surah's number, `ayah_key` is right):

- 6,204 of 6,236 ayahs have the same letters. In the other 32, QUL has slips of typing, or another wording (2:41, 18:84,
  24:26, 28:47, 66:2, 66:4, 96:12). The places where one letter decides were looked at in the drawing: no letter was
  misread. Three of them could not be drawn (37:98, 43:51, 60:12); ours makes sense there.
- The spaces: 122 of ours, in 120 ayahs, were wrong. They were corrected on 2026-12-25 with the user's yes, after
  seeing the list. Each is a row of `translation_spaces.csv` (the words as the count cuts them, and as they are right);
  15 stops if a row fits no place.
- Compounds are written either way (ours apart, QUL's often together, or the reverse) and are left as they are.

The 289 spaces that were close calls: `output/reports/15_urdu_spaces.csv`. Likely misprints, stored as printed: issue 71. The phone check: issue 77, passed.

## Yusuf Ali, 1934 and 1938 (2026-12-26)

The user asked for his own words ("God", not "Allah") and the print's lines, from a typed text and not from our copy
changed. No typed text of the 1938 printing was found, so one text of 1934 makes two editions (the user, 2026-12-26;
`16_yusuf_ali_1934.py`):

- **`en.yusuf-ali-ashraf-1934`** is the text as typed, never corrected: no print of 1934 is at hand to check it. Hidden
  as a copy.
- **`en.yusuf-ali-commentary-1938`** started as the same text and is corrected to the print of 1938. It is the one the
  app shows; the user verifies and corrects it there. It took the place of the corpus's file of this name.

The text has:

- **The verses** of 1934 as sacred-texts.com typed them, with the print's lines (37,738) and italics. "God" 3,047 times,
  "Allah" never. Checked against the words a machine read from the scan of the 3rd edition, 1938: 97.0% of the runs of
  three words are in it, and 89% of the lines are lines of it, letter for letter.
- **The notes** (6,290) of al-quran.info, 8 of them from the corpus file. They are **not the notes of 1934**: later
  editors revised them, and some end in "(R)" or "Eds.". So the edition's name says "notes as later revised". About 200 differ
  from the scan by six words in a row or more. No typed copy of the first notes was found.
- **References in the notes** (the user, 2026-12-27: change them once, before the notes are verified). The revisers
  wrote "2:255" where the print of 1938 has "ii. 255". The scan was read by machine at each reference
  (`data/overrides/yusuf_ali_1938_references.csv`, `roman_refs.py`); the 1934 edition's stay as typed:
  - 2,445 references to surahs that the scan has at the same words, with the same verse number, are in Roman numerals;
    so are 246 to the Bible or another book ("Matt. v. 17"), seven of them read by eye.
  - **Surah 5:** the print numbers its verses 1 to 3 higher than ours. 51 references have the print's number and keep
    the typed one beside it, in the agreed markup: `[v. 85](quran:5:82)`. The app shows "v. 85 [5:82]" and says under
    the note what the brackets mean (`notes/references.dart`); the editor shows the markup, so the user can correct
    either number, or write such a reference. `14_text.py` stops if the verse does not exist. One of the 51 may be
    a correction by the revisers, not a numbering: 21:21 note 2681, "v. 113" in the print, 5:112-115 typed.
    About 24 other references to surah 5 have the same number in both ("v. 6"), so which verse they mean has to be
    looked at when links are made.
  - The others keep their digits, so digits mean "not confirmed in the print" (`output/reports/16_references_left.csv`,
    from 2026-12-27, 945): 621 are not seen at that place, mostly "(Cf. ...)" that the revisers added; in 308 the scan
    is unclear or the note was not found in it; 16 are to the Bible. In 8 of those the print seems to have another
    chapter or verse: 2:97 n. 101 (viii. 16), 2:259 n. 304 (i. or ii. 12), 7:150 n. 1116 (xxxii. 19), 7:169 n. 1143
    (xxxiv. 27), 14:25 n. 1901 twice (Matt. iv. 14-20 and 30-32), 20:97 n. 2624 (xii. 21), 62:9 n. 5462 (xx. 11).
  - **Only the printed form is stored,** not both: digits follow from the Roman numeral, so a setting could show either.
    Links to verses come later, as the same markup.
  - An edit begun on the phone before this gets the print's form when it is applied (`apply_edits.py`), and the app
    clears it when it comes back with it (`overlay.dart`, `romanAsIn`).
- **Surah 26:** the print's verse 49 is two verses and its 73 is ayahs 72 and 73, so its numbers in between are one more
  than the ayahs'. Each verse stands under the ayah it translates.
- **Curly quote marks in the 1938 edition's verses** (the user, 2026-12-30), as in its print; the typed copy has straight
  ones, and the 1934 edition keeps them. The notes had curly marks already. Each of the 4,252 marks (2,141 verses) became an
  opening or a closing one, one for one, by what stands beside it (`print_quotes.py`); the 139 verses where that could be
  doubted were read. No mark was added, dropped or moved, so a mark that the typist left out, typed twice, or put on the
  wrong side of a space is still so: it is corrected in the app, with the verse. All 55 verses verified by then stay verified.
  - An edit begun on the phone before this gets the marks when it is applied, and the app clears it when it comes back.
    A quote mark typed in the app later stays as it is typed.
- **125 slips of the typist** in 124 ayahs of the 1938 edition were corrected to the scan with the user's yes ("fcr" for
  "for"; many were the print's ornate T read as W, or a note's number read as letters). `corrections.csv` lists the ayahs;
  the import and the 1934 edition keep the typed form.
  One of them moved a line: "Then the Apostle will say:" opens 25:30, not the end of 25:29.
- **37 more slips** of the 1938 edition were corrected with the user's yes (2026-12-26), each as the scan of 1938 has it.
  They come from comparing the text with https://quranyusufali.com, which the user named for a cross-check: another copy
  with "God" and never "Allah", American spellings, no print lines and slips of its own. 5,801 of 6,236 ayahs had the same
  words there. At 39:3 the site has "other than God", but the scan reads "others than God" as our text does: left.
- **The search for slips ended there** (the user, 2026-12-26). About 87 other differences from the site could not be found in the
  scan by a script, and the site has no notes and no lines. What is left is found by verifying against the print, in the app.
- The places where it differs from the other copies: `output/reports/16_differences.csv`. The print's pages:
  `output/reports/16_pages.csv`.
- **Not used yet:** al-quran.info's introductions to the surahs and the running commentary.

The word matches of 2:2 and 2:3 were carried over from the old copy, whose text stays in `data/raw/corpus/` and in Git.

## The prints' pages (2026-12-27)

The pages on which each ayah stands, for the four editions whose print we have, in `data/text/quran-pages/<edition>.csv`
(`translation_pages.py`); 14 copies them into `quran_translation_page`. One page is `890`; an ayah that goes on to a later one
has both, `890-891` (the user, 2026-12-31: a citation needs both; `page_spans.py`, and `page_span.dart` in the app). The Verse
screen and the ruku view show "p. 14" or "pp. 890-891" beside the translator's name. **The user checks the page with the verse:** there is no mark of its own for it. A wrong one
is corrected in the app, from the translation's menu ("Correct the page number", 2026-12-28): `apply_edits.py` writes it
into the file, and holds one that would be out of order with the ayahs beside it. The verification stays. The links to the scans will use them.

| Edition | Pages | From |
|---|---|---|
| `en.yusuf-ali-commentary-1938` | 14 to 1810 | the page numbers in the typed copy of 1934. The 1938 print has the same: its scan has the expected number at 1,293 of 1,586 page turns, the others could not be read, and none is shifted |
| `en.pickthall-meaning-1930` | 21 to 678 | the scan of the print (2026-12-30): `17_pickthall_pages.py`, below |
| `en.wahiduddin-khan-goodword-2016` | 3 to 1750 | the publisher's PDF (its page less 21), each checked against the number on the page |
| `ur.wahiduddin-khan-goodword-2023` | 17 to 1489 | the publisher's PDF (its page less 1), checked against the number on every page (2026-12-28; before that one too high) |

**The last pages** (2026-12-31). `--ends` of 15, 16 and 17 adds the page on which an ayah ends to the file that is there; it
never changes the page on which one starts, nor a page that the user corrected to another. Ayahs that go on to a later page:

| Edition | Ayahs | How it is known |
|---|---|---|
| `en.yusuf-ali-commentary-1938` | 819 | the typed copy has the page number between the lines of the verse. 20:61 (pp. 801-802) and 73:20 (pp. 1636-1638) were settled with the scan; 23:97, 21:48 and 33:9 were looked at on it: right |
| `en.pickthall-meaning-1930` | 245 | the last words of the ayah among the scan's; six ends were read by eye (`SETTLED_ENDS`) |
| `ur.wahiduddin-khan-goodword-2023` | 427 | the publisher's PDF |
| `en.wahiduddin-khan-goodword-2016` | 1 | the publisher's PDF, whose pages end with a verse |

They are written into the files when the user has said yes. A correction from the app says both pages. The app before 2026-12-31 said only the first: the last one then stays.

**Pickthall's pages** (`17_pickthall_pages.py`) come from the scan the user named, https://archive.org/details/in.ernet.dli.2015.216140:
the words a machine read on each page are lined up with our text (98.6% of our words), and an ayah starts where its first
three words stand together. That settles 6,208 ayahs; 9 lie between two ayahs of one page; 19 were read by eye on the scan
and stand in the script (`SETTLED`). The page of the scan is the printed page and 14. Checked on the scan: p. 136 (6:1-4) and
p. 455 (36:74-83).

**The 1930 print numbers some verses otherwise** than our text, which has the Kufan count of the mushaf. The pages follow the
words, not the numbers. The print's number less ours: 1:3-7 (-1), 4:174-176 (+1), 6:74-165 (+1), 10:2-108 (+1), 18:19-108
(+1), 36:36-83 (-1), 38:2-88 (+1).

**The pages of Yusuf Ali's notes** (2026-12-30): `data/text/quran-note-pages/en.yusuf-ali-commentary-1938.csv`, the page that each
of the 6,292 notes is on (14 to 1810), which 14 copies into `quran_note_page`. A long verse's notes run on: 712 notes start
on the page after their verse, two (5776, 5777, on 73:20) two pages after it.

- **From** the scan of the 1938 print, by `18_yusuf_ali_note_pages.py`: the machine's reading of the scan has no page breaks, so
  the pages are placed on it by the numbers at their tops and by each page's verses in the typed 1934 copy; then a note is where
  its first words stand together. That settles 6,193 notes; 41 stand between two notes of one page; 58 were read by eye on the
  scan, or in its page headings, and stand in the script (`SETTLED`). Ten others, drawn at random, were checked on the scan: all right. The page of the
  scan is the printed page and 61.
- **No note goes on to the next page** (2026-12-31): of the 1,601 notes that have the next one on a later page, 1,516 have their
  last words at the end of their own page; the other 85 were read, and end there too. The user found none either. One that does
  is corrected in the app, `890-891` like a verse.
- **In the app** the note's window says "p. 15", and its menu corrects it. It is checked with the verse, as the note's text is. A
  note that the user adds has no page until it is set from the same menu ("Set the page number"). `apply_edits.py` writes both
  into the file; one out of order with the notes beside it is held.

## Verses set together (2026-12-30)

Wahiduddin Khan translated sets of verses so that they flow together, not the same sets in English and in Urdu. They are in
`data/text/quran-groups/<edition>.csv` (first and last ayah of each group; `translation_groups.py`), which 14 copies into
`quran_translation_group`. Every ayah is in one group.

| Edition | Groups | From (`15_print_translations.py`) |
|---|---|---|
| `en.wahiduddin-khan-goodword-2016` | 1,952 | the paragraphs of the translation: a gap or a new page starts one. One that starts inside an ayah belongs to the group before |
| `ur.wahiduddin-khan-goodword-2023` | 1,600 | the translation between two comments: the same ranges as the comments of the Urdu Tazkirul Quran |

- **In the app** the group stands beside the page ("p. 4, verses 2-5"). It is checked with the verse, without a mark of its
  own. A wrong one is corrected from the translation's menu ("Correct the group of verses"): its first and its last verse. The
  groups beside it end before it or start after it. `apply_edits.py` writes the correction into the file.
- **Against the rukus:** 76 English and 90 Urdu groups go over the end of a ruku (442 rukus end inside a surah), such as 2:58-60
  and 2:58-61. The two editions have 1,209 groups in common.
- **The ruku view goes group by group** when a translation with groups is among those chosen (the user's choice of three ways,
  2026-12-30): the group's Arabic together, then its translation as one paragraph with small raised verse numbers, as printed.
  A group that goes over the end of a ruku is shown whole in both rukus, the verses of the other ruku faint, with a line that
  says so: no sentence is cut. "Verify this ruku" still covers the ruku's own verses only. Other translations chosen with it
  follow verse by verse under each group. With both of his translations chosen, the first in the list sets the groups. The
  group's menu verifies all its verses in one go or corrects the group; a tap on a verse opens it, where it has its own menu
  (`lib/src/contextual/verse_group.dart`).
- **The commentary of a group** (the user, 2026-12-30) opens from a link under its translation, in a window like a note's
  (`lib/src/contextual/commentary.dart`): the Tazkirul Quran in the same language. The window has the comment's pages, which its
  menu corrects, and its own Verified mark, apart from the translation's. In Urdu each group has one comment, on the same verses.
  In English 1,504 of the 1,952 groups do; 271 are part of a comment on more verses, 166 have two to four comments, 11 are cut
  otherwise. So every comment on a group has a link, which says the comment's verses: "Commentary on verses 1-5, pp. 3-4".

## In the app

- **Choosing:** Settings > Translations has one list for the Verse screen and
  one for the Contextual view. The Verse screen's app bar opens its own list.
  By default the Verse screen shows the same six translations as before; since
  2026-12-24 Yusuf Ali's, Pickthall's and Wahiduddin Khan's are the printed
  editions. His Urdu translation is not among the six: it is ticked in the list. A
  study plan keeps its own choice.
- **Notes:** a marker is a small raised number in the translation
  (`lib/src/notes/note_text.dart`), on the Verse screen, in the Contextual
  view and in study plans read ruku by ruku. A tap opens the note in a sheet.

## Phone check

Passed on 2026-12-31 at `903ed61`: a note's page and its menu (6:63, notes 886 and 887), letters underlined in the same
notes, the page of Yusuf Ali's 20:57-58 (801), and the commentary links of ruku 109 with their windows and menus, in
English and Urdu. The links were looked at in a temporary test build, which passes the two translations to the ruku view
itself, so the reader's settings stayed as they were. Verifying a comment was checked by the tests only.

Passed on 2026-12-30 at `33baef1`: the ruku view by groups (6:42-45; 2:58-60 and 6:10-11 over a ruku's end; the group's
menu and its Verified badge), the first tap after a search, curly quote marks and the pages on the Verse screen, a plan's
daily progress. Verifying a group or a ruku was checked by the tests only: it would mark the user's texts.

Passed again on 2026-12-25 at `a45c7c4` (issue 77), for Wahiduddin Khan's texts and the Verified
marks: the list has 17, a choice saved with the old English copy shows the printed edition, and
2:1, 2:36, 2:43, 2:282, 10:1 and 30:54 read as they should. Marking and undoing were checked by the
tests only: a mark makes the phone remember the edition's printed copy, even after it is undone.

Passed on 2026-12-15 on the Galaxy A16. `check.ps1 -Phone` was run by the Salmone
session at `c5dd204`, which includes the corpus editions (`b6defcd`). Then, by eye, at 56:1:

- the Verse screen's translation list offers all 18, and the choice shows at once;
- a tap on Yusuf Ali's marker 5222 and on Asad's marker 1 opens the note;
- in the Contextual view the same marker opens the note, not the verse, and the
  basmala's translation carries its marker;
- Settings shows both lists, with the right counts.

A cold start took 0.4 s with the database already copied. **Not measured:** the
first launch after an update, which copies the 73.5 MB `content.sqlite`. Its log line
(`PERF first_launch_copy_content.sqlite`) was no longer in the phone's log. Read it
after the next bundle change.

**The hidden copies, checked on 2026-12-24** on the same phone. `check.ps1 -Phone` was run by the print scans session at
`e05c22a`, which includes `5bd9646`; the app on the phone was that build, with the current app data. By eye:

- the Verse screen's list offers 16, each translator's work once; the choice saved before the change now shows the
  printed Yusuf Ali and Pickthall, in the same places (4:107);
- the commentary rows read "Tazkirul Quran (English)", "Tazkirul Quran (Urdu)" and "Maariful Quran (QUL)";
- the repaired Urdu words in the comment on 111:1-5 show as printed.
