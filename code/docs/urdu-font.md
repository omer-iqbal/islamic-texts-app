# Urdu font: Noto Nastaliq Urdu

Decided 2026-12-13: the user chose Noto Nastaliq Urdu (SIL Open Font License)
for Urdu text. If it does not look right, other fonts can be tried later: the
whole change is one family name and one line height in `urdu.dart`.

## Where the app shows Urdu

One place: the two Urdu translations on the Verse screen (`verse.dart`):
`ur.jalandhry` (Fateh Muhammad Jalandhry) and `ur.maududi` (Maududi). Before
this change they used the device's default font (no `fontFamily`), size 18,
line height 1.5. Hadith translations, surah names and Lane are English or
Arabic only; the Study module shows no Urdu. If a screen ever shows Urdu
again, use `UrduText` or `urduStyle` from `lib/src/urdu.dart`.

## The font

- File: `code/app/fonts/NotoNastaliqUrdu.ttf`, the variable font (weight axis),
  licence `code/app/fonts/OFL-NotoNastaliqUrdu.txt`.
- Source: github.com/google/fonts, `ofl/notonastaliqurdu/`
  (copyright 2022 The Noto Project Authors), downloaded 2026-12-13.
- SHA-256 of the TTF:
  `98a4787f34eb6fde57fb9a1121a8f216301196ab0da98ea110cad581be8abbcd`.
- It lives in `code/app/fonts/`, which is tracked. The other fonts are in
  `code/app/assets/fonts/`, which `app_bundle.py` regenerates and Git ignores,
  so this one could not go there.
- Declared in `pubspec.yaml` as family `NotoNastaliqUrdu`.

## Style

- `urdu.dart`: `urduStyle(scale:)`. Nastaliq: size 20, line height 2.1
  (Naskh was 18 at 1.5). Nastaliq letters rise and fall diagonally and its marks
  reach far above and below the line; at 1.5 they overlap the lines around.
- Text is right to left. The size follows the English text-size slider.

## The word Allah

Spelled plainly (alif, lam, lam, heh) the font draws the letters one by one and
the word looks broken. With shadda and dagger alif between the second lam and
the heh it draws its calligraphic Allah ligature. `urduDisplay` in `urdu.dart`
adds the two marks at display time to every lam-lam-heh (Urdu heh or the Arabic
heh that Jalandhry uses; Alhamdulillah has no alif before it). The stored text
is not changed. Checked on every Urdu word ending in lam-lam-heh in the two
translations: all 14 spellings are Allah or a compound of it.

## No font setting

There is no "Urdu font" option. The app offers no font choice for any script,
so Urdu gets none either (the user's decision, 2026-12-13; an option was built
and removed the same day). To try another font, change `nastaliqFamily` and the
`pubspec.yaml` entry.

## Tests

`test/urdu_font_test.dart`: Urdu text gets Noto Nastaliq Urdu, right-to-left
direction and the Nastaliq line height; the size slider scales it; Allah gets
its marks and other words are left alone.

## Phone check (2026-12-14, Galaxy A16)

2:282 (a long verse): both Urdu translations read cleanly at size 20, line
height 2.1; no clipping, and marks do not touch the lines around. Allah shows
as the ligature. Release APK +361,726 bytes (about 353 KiB).
