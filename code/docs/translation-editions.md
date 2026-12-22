# Translation editions and their notes (2026-12-15)

The app has 21 translation editions: 6 from Tanzil (script 08) and 15 from the
user's corpus, https://github.com/omer-iqbal/islamitexts-corpus (script 13).
Four of the 15 hold notes, 17,696 in all, in table `commentary`: Maududi's
*Towards Understanding the Qur'an* 6,080, Yusuf Ali 1938 6,293, Asad 2003
5,321 and Pickthall 1930 two.

## Decisions

1. **One script per source.** 08 owns the editions whose `source` is
   `Tanzil.net`, 13 those from `islamitexts-corpus`. Each rewrites only its
   own, in any order after 01 (the first corpus run needs 08 before it). If
   the declaration of `edition` changes, run both: 08, then 13.
2. **Ids** are `en.<file name>`, such as `en.yusuf-ali-commentary-1938`.
   Tanzil's ids are unchanged, so saved settings and study plans still hold.
3. **All 15 are imported; three copies are not offered to the reader.**
   `edition.duplicate_of` names the edition a copy repeats, and the app lists
   only editions without it. To offer a copy, clear the column in
   `data/overrides/translations.csv` and run 13 and `app_bundle.py`.

   | Copy (not listed) | Listed instead | Ayahs with the same words |
   |---|---|---|
   | `en.yusuf-ali-web` | `en.yusufali` (Tanzil) | 6,224 of 6,236 |
   | `en.pickthall-web` | `en.pickthall` (Tanzil) | 6,235 of 6,236 |
   | `en.m-asad-web` | `en.m-asad-message-2003` | 5,935 of 6,236; 0.4% of the words differ |

   `en.pickthall-meaning-1930` has the same words as Tanzil's in 6,232
   ayahs, but it is listed: it is the 1930 print's own wording, with 2 notes.
4. **Tanzil's Yusuf Ali is the 1938 text with "God" written "Allah".** With
   that one substitution, 5,695 ayahs are the same. In the other 541, about
   1,100 of 168,107 words differ (0.7%), more than half of them only joined or
   hyphenated otherwise ("Qur-an" / "Quran"); about 450 words (0.3%) are
   really different, added or missing. So the question "which edition is it?"
   (`to_verify`) is settled, and both are recorded as public domain. **Open before a release:** the US copyright term of a work first
   published in the 1930s abroad can run 95 years; check it for 1934/1938.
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
public domain and the other 11 are `private_only`.

**For the user:** some publishers gave permission in an earlier project. Which
ones is not recorded here. For each, set the status to `recorded` and put the
publisher and date in `note`. Decide what ships before any release: nothing
in the build leaves out `private_only` editions yet.

## What the files hold

Counts are in `output/reports/13_corpus_editions.md`. What is odd in them:

- **Pickthall 1930** seemed to have 6,209 ayahs: the key lines of 1:1 to 2:20
  are written `|2|1|v|`. All 6,236 are there, with two notes (2:1, 2:13).
- **Yusuf Ali 1938:**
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
- **The `-web` texts** are shown as they are, such as `__` for a dash in Ayub
  Khan. HTML entities are decoded.

## In the app

- **Choosing:** Settings > Translations has one list for the Verse screen and
  one for the Contextual view. The Verse screen's app bar opens its own list.
  By default the Verse screen shows the six Tanzil editions, as before. A
  study plan keeps its own choice.
- **Notes:** a marker is a small raised number in the translation
  (`lib/src/notes/note_text.dart`), on the Verse screen, in the Contextual
  view and in study plans read ruku by ruku. A tap opens the note in a sheet.

## Phone check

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
