# Contextual reading view and divisions

The Contextual reading view is the Quran read one **unit** at a time (a
ruku today), each ayah followed by its translation(s). In Settings it is
offered instead of the page view (the mushaf). Built 2026-12-13.

## What the reader sees

- **Settings → Reading → "Open the Quran in":** Page view (the default) or
  Contextual. This decides what the surah list opens:
  - a surah, `2:255` or `p 50` from the search;
  - "Continue reading", which continues the last ruku in Contextual, or
    the last page in Page view.

  In Contextual, a page search opens the ruku that holds the page's first
  ayah.
- **Changed while the Quran is open** (the user, 2026-12-27): the view and
  the mushaf follow Settings at once, at the same verse (`QuranReader` in
  `quran_open.dart`). From a page, the ruku of the first verse that starts
  on it; from a ruku, the page it starts on, or the page the reader came
  from if they did not move. A study plan keeps its own.
- **One ruku per screen:** its ayahs in order, each in Arabic (Hafs font,
  ending with its ayah mark), then the chosen translations under it. A
  surah's calligraphic name stands before its first ayah. The title reads
  "Ruku 35 · al-Baqarah 254–257".
- **The basmala** stands under the surah's name, before its first ayah
  (added 2026-12-14, the user's request). It is centred, has no ayah number
  and can't be tapped, as it is not an ayah of that surah.
  - Its Arabic is al-Fatiha's first ayah (1:1), in the chosen mushaf's
    script.
  - Under it come the chosen translations of 1:1.
  - It is left out before at-Tawbah (surah 9), which has none, and before
    al-Fatiha, whose first ayah is the basmala itself.
    (`basmalaBefore` in `divisions.dart`)
- **Moving between rukus:** swipe sideways, as with mushaf pages (RTL: the
  next ruku comes in from the left). The buttons at the end of each ruku
  do the same ("Next: Ruku 36" on the left, the previous ruku on the
  right). This was the user's choice: "Swipe plus buttons".
- **Translations:** zero, one or several, ticked in Settings →
  Translations. They show in the order of that list, each with its
  translator's name when more than one is ticked. The default is Saheeh
  International. Urdu uses `UrduText` (session C's Nastaliq font). Settings
  opens from the bar at the foot of every page (`app-navigation.md`).
- **Checking the text** (the user, 2026-12-26; `verify_unit.dart`): each translation has the Verse screen's
  three-dot menu (edit, match words, verified), with its "Verified" and "Words 3/7" marks.
  - "Verify this ruku", after the last ayah, marks all its verses in one go. It asks which of the translations shown
    were checked (the only one is ticked already), and once for the printed copy. The message can undo it.
  - Verses already verified are left as they are. A verse is verified with its notes. The basmala above a surah is
    not part of the ruku.
- **Tap an ayah:** the verse view opens there, with a band above the verse:
  - the band shows the unit and its range ("Ruku 35 · 2:254–257"), the
    ayah's place ("Ayah 2 of 4") and a tick for each ayah of the unit;
  - swiping on carries into the next ruku (the user's choice: "Carry on if
    the user can see the context of the ruku and that the next one is
    started");
  - the last ayah of a ruku says "Last ayah · next: Ruku 36", and the
    first ayah of a new ruku is highlighted: "Ruku 36 begins".
  - Closing the verse view returns to the ruku of the last ayah seen,
    scrolled into view. The tapped ayah's colour is gone then, as in the page
    view (the user, 2026-12-27). A verse opened from search has its colour
    until the first touch.

## Divisions are data

A **division** cuts the whole Quran into consecutive units. The app knows
no division by name: it reads three tables of `content.sqlite` (declared in
`code/pipeline/quran_schema.py`, see `schema-redesign.md`), written by
`code/pipeline/11_divisions.py` (and 12 for the IndoPak paras) and copied
by `app_bundle.py`:

- `division(division_id, name, mushaf_id, source, sort)`. `name` is a code
  for what one unit is (`ruku`, `juz`, `hizb_quarter`, `section`); the app
  shows an English label for it (`divisionLabel`). `mushaf_id` is NULL for
  a division that is the same in every mushaf.
- `division_unit(division_id, seq, first_surah_no, first_ayah_no,
  last_surah_no, last_ayah_no)`. Units are numbered 1..n in reading order
  and cover every ayah once.
- `division_unit_name(division_id, seq, language, name)`: a unit's own
  heading, if it has one. The view shows the English one.

**Today:** `ruku` (mushaf NULL) from Tanzil's metadata: its `seq` is the
ruku number (1..556, 1 to 53 ayahs, none across a surah end). Each mushaf's
juz are divisions too (`madinah_juz`, `indopak_juz`), as are the Madinah
hizb quarters (`madinah_hizb_quarter`); the Contextual view lists only the
divisions of no particular mushaf, so these are not reading units there.

**Adding a scholar's division** (no app code):

1. Add a row to `data/overrides/divisions/index.csv` with the columns
   `id, name, source, note, language`. `id` is lower case, for example
   `islahi`. `name` is a code for one unit, for example `section` (shown
   as "Section"). `language` is the titles' language (default `en`).
   (The division's own name, such as the scholar's, has no column yet:
   decide where when the first one is added.)
2. Add `data/overrides/divisions/<id>.csv` with the columns
   `first_ayah, title`: one row per unit, the `s:a` of its first ayah, in
   order, starting at `1:1`. `title` is optional (a heading, stored in
   `division_unit_name`). A unit runs
   to the ayah before the next unit's first.
3. Run `11_divisions.py`, then `app_bundle.py`. The script refuses a
   division that does not start at `1:1`, goes backwards or names an ayah
   that does not exist, and then writes nothing.

Once a second division exists, Settings shows "Divide the Quran by". The
Contextual view then reads by the chosen one (`Settings.divisionId`).

## For other screens: `openContextual`

```dart
openContextual(context, content, 'ruku:35', ayah: '2:255', translations: ['ur.maududi'], bar: (context, unit) => MyBar(unit));
```

(`code/app/lib/src/contextual/contextual_screen.dart`)

- It opens the view at the unit `<division id>:<seq>`, optionally with an
  ayah marked, and with an optional widget (`bar`) at the end of the top bar.
- `bar` is built for the unit on screen, as `MushafScreen`'s is for the
  page. A button in the bar at the foot: `OffersBarButton`
  (`bar_button.dart`).
- `translations` overrides the app's Settings for this view only. A study
  plan keeps its own copy of the reading settings, made when the plan is
  created:
  - `null` uses the app's Settings;
  - `const []` shows the Arabic alone;
  - a list of ids shows those translations, in that order.

  The ids are `edition.edition_id` (kind `translation`) in content.sqlite: `en.pickthall`,
  `en.sahih` (the default), `en.wahiduddin`, `en.yusufali`,
  `ur.jalandhry` and `ur.maududi`. The list with names is
  `ContextSource.of(content).translations()`. The override is never
  written to Settings, and a change in Settings does not reach a view
  opened with one. Text sizes and the theme stay global.
- A ruku's key is `ruku:<ruku number>`: the study layout's `QuranAyah.ruku`
  gives it directly.
- `DivisionUnit.first` / `.last` are ayah indices (0..6235), the same as
  `AyahIndex` and the study layout use.

## Files

- `code/app/lib/src/contextual/`:
  - `divisions.dart`: `Division`, `DivisionUnit`, and `ContextSource`,
    which reads the database;
  - `contextual_screen.dart`: the view and `openContextual`;
  - `unit_band.dart`: the verse view's band;
  - `contextual_settings.dart`: the Settings rows;
  - `quran_open.dart`: opening the Quran in the chosen view.
- **Shared files, small hooks only:**
  - `verse.dart`: `VerseScreen` takes an optional `band` and `onAyah`;
  - `settings.dart`: three settings, and the page in sections;
  - `surah_list.dart`: opens through `openQuran`;
  - `home.dart`: passes `content` to Settings.

## The Settings page

`SettingsScreen` is a list of `SettingsSection(title, children)`:
Reading, Translations, Appearance. To add a setting:

1. Write its control in your feature's own file, as
   `contextual_settings.dart` does.
2. Add one line for it to the section where it belongs. The mushaf choice
   (Madinah or IndoPak) belongs in Reading.

`SettingsScreen(content: ...)` gets the content database for the rows that
list what it holds. Without it, those rows are left out.
