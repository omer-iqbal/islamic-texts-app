# Moving around the app: the bar, the search, the themes

The user's decisions of 2026-12-26, and how they are built.

## The bar at the foot of every page (`nav_bar.dart`)

- **Home, Search and Settings on every page.** The user asked for Settings and Search on every page and a Home
  button "somewhere". They are one bar at the foot, so the top bars keep their room for the title and the page's own
  buttons (text size, translations, vowels).
- It stands outside the navigator (`StudyApp`'s builder), so a new screen has it without doing anything. It is not
  shown while the keyboard is up.
- Home closes every page. A page that asks before it closes (an editor of the reader's own translation with unsaved
  typing) still asks. The other editors keep the typing as a draft, as with Back.
- **Home screen:** the study plans are last, after the books.

## The search (`search/`)

| Typed | Found |
|---|---|
| `6:1` | the verse, with how its Arabic and its first English translation begin |
| `6` | surah 6, page 6, then hadith 6 of every collection |
| `p 50` | a page |
| `bukhari 6`, `hadith 6` | a hadith |
| `baqarah 255` | a verse by its surah's name |
| a name | surahs, then books |

- A hadith is found by the number its collection is cited by (`hadithNumberScheme`), or by its copy's number where
  that was corrected; the list then shows the right number and names the other.
- A number is listed once per book, at its first chain. Malik's numbers start anew in each book, so a collection with
  more than three hits comes after the others, with the book's name.
- The surah and the page show at once; the hadith follow when the database answers (a test holds this under a third
  of a second on the real data).
- Names match by their common spellings (`latinLoose`): Baqarah and Baqara, Yasin and Yaseen.
- A result opens in place of the search, so Back returns to where the search was opened. The last search is kept,
  selected, until the app is closed.
- It does not search the words of the texts.

## Themes (`settings.dart`: `ThemeChoice`, `Palette`)

- Device, Light, Dark and Blue. Blue is a dark theme, its colours after the user's screenshot of another app.
- In every theme the top bar and the bar at the foot have a colour of their own (`Palette.bar`), so that they stand
  apart from the text.
- The titles in the top bars are size 16 on every page, a little bold, their letters level with the middle of the
  bar's buttons (`barTitleStyle`; the user, 2026-12-26).

## One language in the interface (the user, 2026-12-27)

Every string of the interface is English: titles in the bars, buttons, labels, numbers. Arabic is for the actual
Arabic texts, and for the names of surahs and books where a list shows them beside the English. When there is an
Arabic interface, all of its strings will be Arabic. The two are never mixed.

## Where the reader is (the user, 2026-12-26)

- **Mushaf page:** the top bar has the surah's name, the juz and the page: "Al-Baqara", "Juz 3 · Page 42".
- **Ruku view:** the top bar has the ruku, its verses, and the juz of the reader's mushaf; "Juz 8–9" for a ruku that
  runs into the next juz (17 in the Madinah mushaf, 16 in the IndoPak).
- The first line of the ruku says its place: "Ruku 115/556 in Quran · 14/20 in surah" (`unitPlace`).

## The page cut at the keyboard's height (`keyboard_gap.dart`)

After a note was corrected and saved, the page under it stayed cut where the keyboard had been (the user's Galaxy
A16). Not reproduced in a widget test or on the Android emulator (7 timings of save and close). The likely cause:
when the keyboard's animation ends, Flutter 3.50 lays the page out for the insets it saved as the animation began.
So when no text field has the focus and the room is still kept after 0.6 seconds, the app asks Android for the
insets again.
