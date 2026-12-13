# IndoPak mushaf (610 pages): research and decisions

Status, 2026-12-13: **phase 1 (research) done; waiting for the user's choice
and downloads.** Nothing is built yet. The Madinah mushaf (QUL qpc-hafs text,
V1 layout, V1 page fonts) stays as it is; the IndoPak mushaf is added beside it.

## The user's request and decisions

- "Add indopak page Quran (610 pages) and font. It becomes the default on app
  install if the user is in indopak region otherwise we use uthmani."
- The region comes from the phone's language and region setting
  (`PlatformDispatcher.instance.locale`). The app never asks for location
  permission.
- On first launch the reader chooses the mushaf, with the region's choice
  preselected. The choice can be changed later on the Settings page.

## Sources found (QUL, checked 2026-12-13)

QUL lists two layouts with 610 pages of 15 lines, both in IndoPak script:

| | **A. KFGQPC Nastaleeq** (recommended) | B. Qudratullah |
|---|---|---|
| Layout | "KFGQPC Nastaleeq 15 lines layout": 610 pages × 15 lines; SQLite 94.8 KB | "Indopak 15 lines layout(Qudratullah)": 610 pages × 15 lines; SQLite 98.1 KB |
| Printed mushaf | KFGQPC's IndoPak Nastaleeq mushaf (the King Fahd Complex, who also made our current text and V1 layout) | Qudratullah Company, Lahore (commercial publisher) |
| Font | "KFGQPC Nastaleeq": one Unicode TTF, 112.9 KB | "Indopak Nastaleeq font": one Unicode TTF, 107 KB (maker not stated) |
| Word-by-word text | "QPC Nastaleeq script - Word by Word" (SQLite/JSON, 1.4 MB) | "Indopak Nastaleeq script - Word by Word" (SQLite/JSON, 1.4 MB) |
| QUL licence field | "Not yet confirmed" | "Not yet confirmed" |

Rejected: the 13-line (847/849 pages), 16-line (548) and 9-line (1890) IndoPak
layouts (not 610 pages), and the Digital Khatt IndoPak font. That font is
OFL-1.1 (free to bundle), but it follows a 13-line mushaf and QUL pairs it
with the 9-line layout, not a 610-page one.

### Why A

- **Same publisher as today's text.** Our Quran text and V1 layout are
  KFGQPC's, so the licence question is the one already open:
  KFGQPC permission before any public release (`data/raw/SOURCES.md`).
  With B there would be two more owners to ask: Qudratullah for the
  layout, and an unknown maker for the font.
- **Font made for the layout.** QUL lists the KFGQPC Nastaleeq font as
  "required" by layout A.

B follows the print many readers in Pakistan know. If the user prefers it,
the rest of this plan is the same; only the three files change.

### Licences

Both are fine for the private prototype, like every KFGQPC/QUL file we already
use. **Public release:** QUL marks every IndoPak file "Not yet confirmed". QUL's code is
MIT licensed, but no licence for its data is stated. Bundling needs written permission
from KFGQPC (A), or from Qudratullah and the font's maker (B). Record this
in `SOURCES.md` with the downloads.

## How IndoPak words map onto our keys

**Expected:** a direct join by QUL word id. QUL keeps one word table for
every script, so each script is another spelling of the same word ids.
Our `word` table holds QUL ids 1..83,668: 77,432 words and 6,236 ayah-end
markers. Every `location` (`s:a:w`) should equal our `key`. The V1 glyph-code
file already works this way (script 10, check "glyphs"). So a word tapped on an IndoPak page has the same
key as in the Madinah mushaf. The Word screen, the Verse screen, translations and
Lane links need no change: they keep showing the KFGQPC Hafs text, and
the IndoPak spelling is used only to draw the page.

**To measure** once the files are here, with counts only, as checks in the
new pipeline step (any failure stops the build):

1. Rows and ids: 83,668 rows, one per id 1..83,668, no repeats, no extras.
2. Keys: `location` = our `key` for every id; surah/ayah/word numbers equal.
3. Kinds: the ayah-end marker rows sit on the same 6,236 ids.
4. Empty or merged words: rows with empty text, and rows whose text
   holds more than one word (a space inside). The IndoPak print may join
   two words that the Hafs text keeps apart, or split one.
5. Spelling differences: words whose letter skeleton (letters only,
   marks removed, the alif and ya forms folded, as in `arabic.py`) differs
   from our `text_norm`. This is a count by kind, with keys and code points only, no text.
   It measures how far apart the spellings are. It does not change the key mapping.
6. Layout: every word id exactly once in reading order across the 610 pages;
   lines 1..15; the line types the layout uses (surah header, basmala, ayah);
   every surah's header before its first word.

If (1)-(3) fail for some words, those words need a mapping file
(`data/overrides/indopak_word_map.csv`, like `qac_word_map.csv`). That would
be found and decided before building the app side.

## Default by region (proposal)

IndoPak is preselected when the phone's region is one of:

- **Core:** Pakistan `PK`, India `IN`, Bangladesh `BD`.
- **Also proposed:** Afghanistan `AF`, Nepal `NP`, Sri Lanka `LK`,
  Maldives `MV`, Mauritius `MU`, South Africa `ZA` (IndoPak prints are common
  in these Muslim communities).
- **Or the phone's language** is Urdu `ur`, Sindhi `sd` or Kashmiri `ks`, in any
  region (for example an Urdu-language phone in the UK).

Everywhere else the Madinah (Uthmani) mushaf is preselected. The reader always
confirms on first launch, so a wrong guess costs one tap.

## Downloads for the user (QUL, free account needed)

Keep QUL's file names. For choice A:

| QUL page | File | Put it in |
|---|---|---|
| https://qul.tarteel.ai/resources/mushaf-layout/kfgqpc-nastaleeq-15-lines-layout | SQLite | `data/raw/tarteel/` |
| https://qul.tarteel.ai/resources/quran-script/qpc-nastaleeq-script-word-by-word | SQLite | `data/raw/tarteel/` |
| https://qul.tarteel.ai/resources/font/kfgqpc-nastaleeq | TTF | `data/raw/fonts/` |

For choice B, instead (or as well, to compare the counts):

| QUL page | File | Put it in |
|---|---|---|
| https://qul.tarteel.ai/resources/mushaf-layout/indopak-15-lines-layout-qudratullah | SQLite | `data/raw/tarteel/` |
| https://qul.tarteel.ai/resources/quran-script/indopak-nastaleeq-script-word-by-word | SQLite | `data/raw/tarteel/` |
| https://qul.tarteel.ai/resources/font/indopak-nastaleeq-font | TTF | `data/raw/fonts/` |

## Phase 2 plan (after the go-ahead)

- **Pipeline:** a new script `11_layout_indopak.py` runs after 10 and runs
  the checks above. It writes:
  - `indopak_word(qul_id, page, line, text)`, so the `word` table and
    script 10 stay untouched;
  - `indopak_line`, the same shape as `mushaf_line`;
  - `output/reports/11_layout_indopak.md`.

  `app_bundle.py` (a short claim) copies the font into `assets/fonts/`, and
  the font goes into `pubspec.yaml`. Size: about 113 KB of font, plus about
  1.5 MB more in the database.
- **App:** the page view draws IndoPak pages with the one Unicode font,
  justified with the per-line word spacing the V1 pages already use. The
  code goes in new files under `code/app/lib/src/mushaf_choice/`, with
  small claimed edits to `mushaf.dart` after session A's commits. Other
  changes:
  - a first-launch chooser, with the region's choice preselected;
  - a `mushaf` setting in `settings.dart`;
  - a row on session A's Settings page;
  - the reading position kept by ayah, so that switching mushaf opens the
    same place.
- **Study plans:** `study/layout.dart` (session E) hard-codes 15 lines and
  reads `word.page`/`word.line`. The IndoPak layout also has 15 lines a
  page, on 610 pages, with different page breaks. It needs a source for
  each mushaf: `indopak_word.page`/`line` instead of `word.page`/`line`.
- **Checks:** unit tests for script 11; widget tests for the chooser, the setting
  and an IndoPak page; the gate; a phone check of both mushafs.
