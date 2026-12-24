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
   Tanzil's ids are unchanged. A saved choice or study plan that names a
   Tanzil edition hidden since (decision 3) opens the printed one instead
   (`keptEditions` in `lib/src/notes/editions.dart`; a test compares it with
   the database).
3. **All are imported; copies of a printed edition are not offered to the
   reader** (the user, 2026-12-24: hide the duplicates, web copies and
   Tanzil's too, and keep the printed ones). `edition.duplicate_of` names the
   edition a copy repeats, and the app lists only editions without it: 16 of
   21. To offer a copy, clear the column in `data/overrides/translations.csv`,
   run 08, 13, 14 and `app_bundle.py`, and take it out of `keptEditions`.
   `translation_compare.py` compares each copy with the kept edition:

   | Copy (not listed) | Listed instead | Ayahs with the same words | God/Allah | Other words |
   |---|---|---|---|---|
   | `en.yusufali` (Tanzil) | `en.yusuf-ali-commentary-1938` | 3,974 of 6,236 | 2,949 places | 158 places, 0.19% |
   | `en.yusuf-ali-web` | the same | 3,981 | 2,949 | 151, 0.19% |
   | `en.pickthall` (Tanzil) | `en.pickthall-meaning-1930` | 6,233 | 0 | 2 |
   | `en.pickthall-web` | the same | 6,234 | 0 | 2 |
   | `en.m-asad-web` | `en.m-asad-message-2003` | 5,935 | 0 | 168, 0.18% |

   The rest is spelling and hyphens. Every place is in
   `output/reports/translation_compare.csv`. Not copies, so still listed:
   - the seven `-web` texts with no printed edition here (Arberry, Ayub Khan,
     Darwish and Qaribullah, Daryabadi, Khan and Hilali, Shakir, Sher Ali);
   - Maududi's two works: 18% of the words differ;
   - `en.wahiduddin` (Tanzil). The print of his Tazkirul Quran is in the app
     with its comments only (`tafsir-sources.md`), so this is the one text of
     his translation. The print's own translation was read from the PDF once
     and compared, by a script that was not kept: 6,205 of 6,236 ayahs have
     the same words, and 23 ayahs have other words.
4. **Tanzil's Yusuf Ali is the 1938 text with "God" written "Allah"**, but
   for the 158 places above; 2:260 is worded anew. So the question "which edition is it?"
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
- **Likely slips in the two kept files, for the user to check with the print**
  (found 2026-12-24 by comparing the copies; nothing is changed):
  - Asad 2003 lacks words that the web copy has at or beside 3:32, 4:47, 4:135, 5:62,
    6:114, 9:40, 12:91, 14:41, 25:16, 27:46, 29:66, 43:79 and 46:9; and a few
    words look misread by a scanner.
  - Yusuf Ali 1938 has "sings" where the copy has "signs" 11 times, "day" for
    "nay" or "say" 7 times (7:158 and 96:6 among them), "claw" for "law" at
    4:176 and "cans" for "can" at 6:135.
- **The `-web` texts** are shown as they are, such as `__` for a dash in Ayub
  Khan. HTML entities are decoded.

## In the app

- **Choosing:** Settings > Translations has one list for the Verse screen and
  one for the Contextual view. The Verse screen's app bar opens its own list.
  By default the Verse screen shows the same six translations as before; since
  2026-12-24 Yusuf Ali's and Pickthall's are the printed editions, with notes. A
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

**The hidden copies, checked on 2026-12-24** on the same phone. `check.ps1 -Phone` was run by the print scans session at
`e05c22a`, which includes `5bd9646`; the app on the phone was that build, with the current app data. By eye:

- the Verse screen's list offers 16, each translator's work once; the choice saved before the change now shows the
  printed Yusuf Ali and Pickthall, in the same places (4:107);
- the commentary rows read "Tazkirul Quran (English)", "Tazkirul Quran (Urdu)" and "Maariful Quran (QUL)";
- the repaired Urdu words in the comment on 111:1-5 show as printed.
