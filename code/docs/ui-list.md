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

### Surah facts removed (160a4fb, 2026-12-23)

- **Where:** the Quran's surah list, and the surah page (tap a surah's name:
  the title or the band on a page, the title or the name over ayah 1 in the
  ruku view).
- **Look for:** no "Meccan"/"Medinan", no ayah count, no start page
  anywhere. The list shows the two names; the surah page says only
  "Surah 55". (The user: these are disputed, and the app has no source.)

### Every work's opening shown the same way (2026-12-23)

- **Where:** the surah page, every work's entry; al-Rahman (55) shows it
  best.
- **Look for:** each opening shows its first 12 lines, with "..." and then
  "Read on" when it goes on; a short one is shown whole, with no "Read on".
  Al-Qurtubi's shows his heading and then his next paragraph (before, only
  the heading and "Read on").

## Done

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
