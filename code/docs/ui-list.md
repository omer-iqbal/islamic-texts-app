# UI list: bugs and features to build together

The user's list of app bugs and features that a reader can see. They are
built together and checked on the phone in one run, so each one does not
need its own phone run.

**The user adds to this list directly.** Add an item under "To do" with a
short title and a few lines: where it shows, what is wrong or wanted, and
what "done" looks like. Rough notes are fine.

**For the session that builds them:**

1. Claim this file and the app files you will change in `active-work.md`.
2. Build every item under "To do", each with a widget test (`code/app/test/`).
   Run the gate after each one and commit it on its own.
3. When all are in, run the phone gate once (`code\check.ps1 -Phone`) and
   look at every changed screen.
4. Move each item to "Done" with the date and its commit. Leave an item
   in "To do", with a note, if it could not be finished or needs the
   user's answer.

## To do

(Nothing yet.)

## Built, to look at in the next phone check

Whoever runs the next `check.ps1 -Phone` also looks at these briefly, then
moves them to "Done" (or back to "To do" with a note).

### Word matching: Save in "Match words in all translations" (bd3e682, 2026-12-23)

The rest of this item was seen on the phone on 2026-12-23 (see "Done"). Not
seen yet, because a save changes the matches already on the phone (17:1 in
three translations): **the user's to try**, or to say a session may save there.

- **Where:** a translation's ⋮ menu on the Verse screen > "Match words in
  all translations".
- **Look for:** Save says "Matches saved in N translations", and every changed
  translation shows its colours on the Verse screen.

## Done

### The Library by categories (2026-12-24)

**Done 2026-12-24** (seen on the phone): the four categories and their books; al-Tabari's introduction, "2:255"
in his search box (vol. 4, p. 526) and his page mark 1:4, which opened printed p. 4; *Fath al-Bari*'s books, headings
and hadith 1. Titles then made smaller, to fit on one line.

The user's request: the commentaries on the main screen too, readable from their prefaces, and the
books grouped after the Quran by their scholarly terms.

- **Where:** the home screen: Quran, then Tafasir, Hadith, Shuruh al-Hadith, 'Ilm al-Rijal. Each opens
  the list of its books.
- **Look for, a tafsir** (al-Tabari): "The author's introduction" first, then the surahs with volume and page; a
  surah opens where the work begins on it; "2:255" in the search box opens that passage; "previous" and
  "next" go on through the whole book.
- **Look for, a hadith commentary** (*Fath al-Bari*): "Introduction and front matter", then the books of
  the collection; a book lists its headings and hadith.
- **Page marks:** in a tafsir or a hadith commentary with a scan, "‹3:6›" in the text has a small arrow,
  and a tap opens that page on archive.org.
- The first opening of a category takes a few seconds (its database is copied out of the APK).

### Tafsir: "Open the print" (2026-12-24)

**Done 2026-12-24** (seen on the phone, on 5:1): the link of each of the six works opened the right printed
page: al-Tabari 8:5, Ibn Kathir 3:6, al-Kashshaf 1:600, al-Baghawi 3:5, al-Qurtubi 6:31, al-Bahr 4:154. The
labels and the printings under them are right, and al-Razi has no link.

- **Where:** Verse screen > Tafsir > a passage of al-Tabari, Ibn Kathir, al-Kashshaf, al-Baghawi,
  al-Qurtubi or al-Bahr al-Muhit; under the citation.
- **Look for:** "Open the print · vol. V, p. P"; al-Kashshaf and al-Baghawi say "(earlier printing)",
  al-Qurtubi and al-Bahr "(reprint)", with the printing named under the link; al-Razi has no link. A tap opens
  that page on archive.org. Al-Baghawi on 5:1 says vol. 3, p. 5.

### Surah facts removed (160a4fb, 2026-12-23)

**Done 2026-12-23** (seen on the phone): the surah list shows the two names only; al-Rahman's
surah page says "Surah 55", with no Meccan/Medinan, ayah count or start page. (The works' own
text, such as al-Zamakhshari's opening, still names them: that is their text.)

- **Where:** the Quran's surah list, and the surah page (tap a surah's name:
  the title or the band on a page, the title or the name over ayah 1 in the
  ruku view).
- **Look for:** no "Meccan"/"Medinan", no ayah count, no start page
  anywhere. The list shows the two names; the surah page says only
  "Surah 55". (The user: these are disputed, and the app has no source.)

### Every work's opening shown the same way (2026-12-23)

**Done 2026-12-23** (seen on the phone, al-Rahman): long openings stop at 12 lines with "..."
and "Read on"; short ones (al-Tabari's, Abu Hayyan's) are whole; al-Qurtubi's shows his heading
and then his next paragraph.

- **Where:** the surah page, every work's entry; al-Rahman (55) shows it
  best.
- **Look for:** each opening shows its first 12 lines, with "..." and then
  "Read on" when it goes on; a short one is shown whole, with no "Read on".
  Al-Qurtubi's shows his heading and then his next paragraph (before, only
  the heading and "Read on").

### Word matching: phrases, "Grammar rule", several translations (bd3e682, 2026-12-23)

**Done 2026-12-23** (seen on the phone, nothing saved; Save is left above). Phrase colours: the
matches already on the phone at 17:1 give al-Masjid al-Haram one colour, the same as "the
Inviolable Place of Worship" (Pickthall) and its Urdu (Jalandhry); neighbours differ in English
and Urdu. "Grammar rule" and "Understood (hadhf)", no "Added in English"; a word tagged "Grammar
rule" turns grey, and a second tap on the option deselects it. "Match words in all translations":
a block for each translation with its name, its count ("0 of 21 Arabic words matched") and its
own "Not translated"; the Arabic and the options stay at the top; a chip hides a translation and
the choice is kept after reopening (put back as it was).

Seen in passing, not changed (for the user to say):
- On the Galaxy A16 the fixed Arabic and options take about four fifths of the "all translations"
  screen in 17:1, so the chips and blocks scroll in the bottom fifth only.
- Leaving "Match words" with unsaved changes drops them without asking.

See `code/docs/word-matching.md` for how it works. Turn on Settings >
"Colour matched words" first.

- **Phrase colours.**
  - **Where:** the Verse screen of 17:1.
  - **Look for:** match the two Arabic words of al-Masjid al-Haram as one
    phrase in Match words (tap the first Arabic word, long-press the
    second to add it, then tap the English words) and save. On the Verse screen both
    Arabic words have one colour, the same as the English phrase.
    Neighbouring matches still differ in colour, in English and in Urdu.
- **"Grammar rule".**
  - **Where:** Match words (a translation's ⋮ menu > "Match words").
  - **Look for:** the options at the top are "Grammar rule" and
    "Understood (hadhf)"; there is no "Added in English". A word marked
    "Grammar rule" shows grey italic; tapping the option again deselects it.
- **Several translations at once.**
  - **Where:** a translation's ⋮ menu on the Verse screen > "Match words in
    all translations".
  - **Look for:**
    - one block for each translation shown on the Verse screen, each with
      the translator's name, its count and its own "Not translated";
    - the Arabic and the options stay at the top while the blocks scroll;
    - the "Translations" chips hide a translation, and the choice is kept
      after leaving and reopening the screen;
    - Save says "Matches saved in N translations", and every changed
      translation shows its colours on the Verse screen.

### Pencil icon on the "My translation" buttons

**Done 2026-12-21** (547a6aa): the button is laid out left to right on both screens.

- **Where:** the "My translation: English" and "My translation: Urdu"
  buttons at the bottom of the Verse screen and the Hadith screen
  (`code/app/lib/src/edits/own.dart`, `OwnSection`).
- **Bug:** on the Verse screen the pencil comes after the button's words; on
  the Hadith screen it comes before them. The Verse screen's surrounding
  text direction is right to left, which flips the icon to the other side.
- **Done when:** the pencil is on the same side (before the words) on both
  screens.

### Pinch to change the text size

**Done 2026-12-21** (1115bba): `PinchTextSize` (`pinch.dart`) on the Verse, Word, Hadith,
dictionary, Contextual, tafsir and commentary screens, the note sheet and the "My translation"
editor. While two fingers are down, scrolling and swiping stop.
The phone runs on 2026-12-21 passed (on-phone tests, install), but `adb` cannot pinch with
two fingers: **the user checks** the pinch on the Verse and Hadith screens and the "Aa" sliders.

- **Where:** every screen with text except the Mushaf page: Verse, Word,
  Hadith, notes and the "My translation" editor's preview, and any later
  text screen.
- **Wanted:** two fingers pinching out makes the text bigger; pinching in
  makes it smaller. On the Mushaf page, pinch stays as it is now: zoom in
  and out of the page (`code/app/lib/src/zoom.dart`).
- **How it fits:** the size is the same setting as the "Aa" sliders
  (`Settings.arabicSize` and `Settings.englishSize` in
  `code/app/lib/src/settings.dart`), so a pinch moves the sliders too and
  the size is kept for next time. Both sizes change together by the same
  ratio, each within its own minimum and maximum. Urdu follows the English
  size, as it does now.
- **Take care:** one-finger scrolling and swiping between verses must still
  work; a pinch must not also scroll or turn the verse.
- **Done when:** on the phone, pinching out and in on the Verse and Hadith
  screens makes the text bigger and smaller, the "Aa" sliders show the new
  sizes, and the Mushaf page still zooms.
