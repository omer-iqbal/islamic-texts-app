# IndoPak mushaf (610 pages): research and decisions

Status, 2026-12-13: **the user chose A (KFGQPC Nastaleeq) and approved the
region list.** The files are downloaded and measured (see "Measured"). The
pipeline (script 12) and the app (first-launch choice, Settings row,
IndoPak pages) are built; see "Phase 2". The Madinah mushaf (QUL qpc-hafs text,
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
7. For study plans (session E asked): how many pages end inside an ayah
   (none do in the Madinah mushaf; "strictly even" plans cut only at page
   ends), and how many lines pages 1 and 2 have (8 in the Madinah mushaf).

If (1)-(3) fail for some words, those words need a mapping file
(`data/overrides/indopak_word_map.csv`, like `qac_word_map.csv`). That would
be found and decided before building the app side.

## Measured (2026-12-13, files downloaded, counts only)

Files: `tarteel/qpc-nastaleeq-15-lines.db` (layout, "QPC Hafs Nastaleeq 15
lines", 610 pages × 15), `tarteel/qpc-nastaleeq.db` (words, the same schema as
`qpc-hafs-word-by-word.db`), `fonts/KFGQPCNastaleeq-Regular.ttf`.

**Words: they join our keys by QUL id with no mapping file.**
- 83,668 rows. Ids 1..83,668: none missing, none extra.
- `location` and surah/ayah/word equal our `key` for every id.
- No empty texts. No digits in any ordinary word, so the 6,236 ayah-end
  markers are on the same ids.
- **Pause signs.** This font draws the IndoPak pause (waqf) signs from code
  points U+FD30..U+FDFF, not the standard U+06D6..U+06DC (used only 6 times).
  5,209 words and 2,759 ayah-end markers carry one.
- **Spellings.** After dropping those signs, 75,677 words have the same
  letters as ours. 1,755 differ: 1,741 only by an alif (the IndoPak spelling
  writes a full alif) and 14 by another letter. The keys don't depend on this.
- **Inner spaces.** 7 words have one: `3:165:1`, `37:17:1`, `37:130:3`,
  `56:48:1`, `59:2:19` and `72:16:1` are written as two parts, and `2:10:9`
  has a pause sign set apart. Each is still one word and one tap.
  `6:1:1` holds 2 no-break spaces (U+00A0).
- **Font.** It has a glyph for every code point in the text except U+00A0
  (2 uses, at the edges of `6:1:1`). Script 12 drops them.

**Layout: complete, apart from gaps and two errors that script 12
(`code/pipeline/12_indopak_layout.py`) fills and fixes.**
- 610 pages, 8,903 lines. Lines are numbered 1..n on every page.
- **Every page ends at the end of an ayah:** 0 pages end inside an ayah,
  the same as in the Madinah mushaf. So "strictly even" study plans work
  unchanged.
- **Surah headers and basmalas are missing.** There is 1 `surah_name` row
  (page 1), no `basmallah` rows and 8,902 `ayah` rows. On 606 of the 610 pages, the missing lines are
  exactly 2 for each surah that starts there (header + basmala; 1 for
  surah 9). The other four:
  - page 1 has 7 lines: header + 6 ayah lines;
  - page 2 has 7 lines: header, basmala and 5 ayah lines;
  - page 610 (the last) has 10 lines: two surah starts and 6 ayah lines;
  - page 261: QUL's line 12 runs together the end of surah 14 and the start
    of surah 15 (67 letters, where other lines hold 37-44). Script 12
    splits it before `15:1:1`. With the header and basmala added, the page
    has 15 lines.

  Script 12 puts each header (and basmala) on the lines just before the
  surah's first word, on that page. That gives every page 15 lines except
  pages 1 and 2 (7 each) and 610 (10). 38 surahs start on line 1 of a page.
- **One overlap.** Page 304 line 3 starts at `18:98:8`, but line 2 already
  ends at `18:98:12`, so 5 words are listed twice. Letter counts settle it:
  with line 3 starting at `18:98:13`, lines 2 and 3 hold 35 and 40 letters
  (other lines on the page hold 39-45). The other cut would give 18 and 57.
  Fix: `data/overrides/indopak_layout_fixes.csv` sets page 304 line 3's first
  word to `18:98:13`, and splits page 261 line 12. Each fix names the raw
  value it replaces, so a new download that differs fails script 12.
- **For study plans (session E).**
  - Pages 1 and 2 have 7 lines each. Madinah's have 8.
  - No page ends inside an ayah.
  - Each juz (para) starts at the top of a page, but the IndoPak paras
    start at different ayahs in 7 places. The IndoPak para starts at the
    page-top ayah; the Madinah juz starts:

    | Juz | IndoPak | Madinah |
    |---|---|---|
    | 4 | 3:92 | 3:93 |
    | 7 | 5:83 | 5:82 |
    | 11 | 9:94 | 9:93 |
    | 14 | 15:2 | 15:1 |
    | 20 | 27:60 | 27:56 |
    | 21 | 29:45 | 29:46 |
    | 23 | 36:22 | 36:28 |

    These are the usual IndoPak para starts. Script 12 stores them as
    `indopak_juz` so that juz-based plans can follow the reader's mushaf.
- **11,425 words have a different page number** from their Madinah page.

## KFGQPC's own website

KFGQPC (qurancomplex.gov.sa) is the publisher. QUL (Tarteel) built the
word-by-word and layout databases from KFGQPC's material.

KFGQPC's site, checked 2026-12-13, is a trial launch (v0.4.0):
- It offers 22 fonts (Naskh, Kufic, Sindhi and others) as direct TTF
  downloads. None is the Nastaleeq font.
- It has no layout or word-by-word data. A developer platform with the text
  in CSV, JSON, SQL and other formats is marked "coming soon".
- It shows no font licence, only "all rights reserved".

So QUL is the practical source today. Permission for a public release would
come from KFGQPC (info@qurancomplex.gov.sa).

## Default by region (approved by the user, 2026-12-13)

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

## Phase 2

- **Since the schema redesign (2026-12-15)** the tables below are gone:
  IndoPak is mushaf `indopak` in `mushaf_word` / `mushaf_line`, and its
  paras are the division `indopak_juz`; the app reads both mushafs with the
  same queries. See `schema-redesign.md`.
- **Pipeline (built 2026-12-13).** Script `12_indopak_layout.py` runs after
  01 and runs the checks above. It writes:
  - `indopak_word(qul_id, page, line, text)`, so the `word` table and
    script 10 stay untouched;
  - `indopak_line`, the same shape as `mushaf_line`, headers included;
  - `indopak_juz`;
  - `output/reports/12_indopak_layout.md`.

  `app_bundle.py` copies the tables into the app's `content.sqlite` and the
  font to `assets/fonts/indopak.ttf`. The font still has to be declared in
  `pubspec.yaml`.
- **App (built 2026-12-13).**
  - **The choice.** `Settings.mushaf` keeps it in the `mushaf` preference,
    which is unset until the reader chooses. `Content.edition` reads the
    same preference, so page loading follows the setting without extra
    wiring.
  - **First launch.** `StartScreen` shows `MushafChoiceScreen`
    (`lib/src/mushaf_choice/chooser.dart`) while no choice is saved. It
    preselects `regionDefault(platformDispatcher.locales)`
    (`edition.dart`): the IndoPak regions from the primary locale's
    country, or an Urdu, Sindhi or Kashmiri phone language. Each option
    shows the basmala in its own script.
  - **Settings.** A "Mushaf" row (`MushafChoiceControl`) heads the Reading
    section.
  - **Content.** `page(p)` reads `indopak_line`/`indopak_word` for IndoPak.
    The juz comes from `indopak_juz`. Each mushaf has its own page cache and
    its own last page (`last_page_indopak`). `pageOfAyah` and
    `startPage(surah)` follow the edition.
  - **Mushaf screen.** `MushafScreen(edition: ...)` takes the mushaf to show.
    Without it, the screen shows the one chosen in Settings. A study plan
    passes its own (session E: a plan keeps the mushaf it was made with);
    nothing is written back to the setting. `page` is a page of that
    mushaf, and the page count comes from the edition. The `Content` page
    methods take the same optional edition. Stable ids for storing a
    choice: `MushafEdition.name`, `'madinah'` or `'indopak'`, read back
    with `MushafEdition.fromName`. IndoPak pages are drawn with the
    `IndoPak` font family (`assets/fonts/indopak.ttf`, in `pubspec.yaml`);
    no fonts load per page. Lines are justified the same way as V1 lines. The
    spacing counts every space, including the inner space of the 7
    two-part IndoPak words.
  - **Not yet edition-aware.** The Contextual view (session A's
    `contextual/`) finds a page's first ayah through `ayah.page`, so a
    "Continue reading" from an IndoPak page lands near, but not exactly
    on, the right ruku. Session A fixed this in 238481c.
- **Study plans:** `study/layout.dart` (session E) hard-codes 15 lines and
  reads `word.page`/`word.line`. The IndoPak layout also has 15 lines a
  page, on 610 pages, with different page breaks. It needs a source for
  each mushaf: `indopak_word.page`/`line` instead of `word.page`/`line`.
- **Checks:**
  - `test_12_indopak_layout.py`;
  - `test/mushaf_choice_test.dart`: the region default, the chooser, the
    Settings row, content per edition, and an IndoPak page's words and taps;
  - `integration_test/perf_test.dart`: an IndoPak flow (pages 1-3, a verse,
    page 610). It sets the mushaf for each test and restores the phone's
    own choice afterwards.

### Phone check (2026-12-13)

- **Pages past 604 did not open.** The surah list ignored any page above
  604, so surahs 110-114 (IndoPak pages 609-610) did nothing when tapped.
  The phone test caught it. The limit now follows the mushaf's page count.
- **Ayah numbers lost their circles, and a line ran off the page.** The
  KFGQPC Nastaleeq font draws the circle around an ayah number itself,
  through its contextual forms (`calt`). The ayah-end words are just the
  digits, followed on some verses by a pause sign. Any letter spacing turns
  those forms off. The app's theme gives text 0.25 letter spacing, and the
  page lines inherited it. It also made each line wider than measured: a
  Nastaleeq line is several hundred glyphs. Page text now sets
  `letterSpacing: 0`, for both mushafs.
  - Not a fix: U+06DD END OF AYAH before the digits draws an empty circle
    beside them. The Extended Arabic-Indic digits (U+06F0..) draw one circle
    per digit.
- **Page-number badge, pages 287 and up (follow-up, both mushafs):** the
  Hafs and Nastaleeq fonts have single-circle forms only for 1 to 286, the
  largest ayah number. The page badge and juz number (`arabicDigits` in the
  Hafs font, `mushaf.dart`) show page 610 as a circled 61 with a 0 beside
  it. Ayah markers are never affected.
- **Seen on the phone:** pages 2, 3 and 610 (lines within the margins,
  circled ayah numbers, centred short pages, both surah headers on page
  610), the Settings row, and the surah list's IndoPak page numbers.

### The Contextual (ruku) view in the IndoPak script (2026-12-13)

- The user saw the IndoPak font only on the page view: the ruku view always
  drew the Madinah (Hafs) text. It now follows the chosen mushaf.
  `SqlContextSource.ayahs(unit, ids, edition)` reads `indopak_word.text`,
  joined on `qul_id`, and the view draws it in the IndoPak font with no
  letter spacing.
- `openContextual(..., edition:)` and `ContextualScreen(edition:)` take a
  mushaf for one view only, as `MushafScreen(edition:)` does. Null means
  the Settings choice, and nothing is written back. A study plan can pass
  its own.
- Still in the Madinah script: the verse screen opened by tapping an ayah
  (`verse.dart`).

## Switch to the Indopak Nastaleeq font (decided 2026-12-14)

**Decision (user):** IndoPak readers cannot read the KFGQPC Nastaleeq font
(option A). It is thin and close to the Madinah style. Use the font Quran.com
uses for its IndoPak text, which looks like the common printed mushafs. The
user approved a sample render of page 3 and asked for the script a bit larger,
with less space between lines.

**Sources** (QUL, downloaded by the user 2026-12-14):
- `fonts/Indopak Nastaleeq font.ttf`: Indopak Nastaleeq. Quran.com's
  `text_indopak_nastaleeq` renders only with this font
  (`indopak-nastaleeq-waqf-lazim`).
- `tarteel/indopak-nastaleeq-word-by-word.db`: the matching text.
- `tarteel/qudratullah-indopak-15-lines.db`: "Indopak 15 lines - Qudratullah",
  610 pages, following the Qudratullah Company print (Lahore).
- Downloaded, not used:
  - layouts: Qudratullah 13 lines (849 pages), Taj Company 13 lines (847),
    Taj 16 lines (548). They have the same word ids and font, so other line
    counts would be cheap to add later;
  - Digital Khatt IndoPak text and font. That text uses newer Unicode pause
    marks (U+08D5..U+08E2, U+034F, U+089C, about 6,500 characters), which
    only its own font draws.

**Measured (counts only):**
- **Text:**
  - 83,668 words, every id and location equal to ours;
  - 416 distinct code points, all in the font;
  - 7,139 Private Use Area characters: the font's own glyphs.
- **Ayah ends:** each ayah-end marker holds its number as one font glyph:
  U+F4FF + the ayah number for 6,208 of 6,236 (after the fix below). The
  other 28 are special forms that draw the number with a sajdah or pause
  sign above it (checked by eye, 2026-12-14). The circle is part of that
  glyph, so no digits and no contextual forms are involved.
- **Al-Fatiha's numbers (fixed 2026-12-14, found by the user):**
  - **What was wrong:** the source numbers al-Fatiha by the count that
    leaves the basmala out. So 1:1 ended with an empty circle (U+F61E),
    and 1:2..1:6 showed the numbers 1..5.
  - **Why 1:7 was right anyway:** in that count, ayah 6 ends inside our
    1:7, at "an'amta 'alayhim". Our word table, like the Madinah mushaf,
    follows the Kufan count and has no ayah end there. So the source's
    last marker, "7", lands on 1:7, where it is correct.
  - **The fix:** script 12 gives each of the six markers its own number.
    Each fix first checks that the download still holds the wrong glyph.
    A new check fails the run if any marker's plain number is not its own
    ayah's. That check would have caught this; the old check only asked
    for some number glyph.
- **Two-part words:** 5,229 words are written in two parts (word, space,
  pause mark).
- **Layout:**
  - every word once, in order, with no fixes needed;
  - all 114 surah headers and 112 basmalas sit in the layout, just before
    their surahs;
  - pages 1-2 have 8 lines, page 610 has 10, every other page 15;
  - no page ends inside an ayah;
  - 9,131 lines.
- **Same pages as the KFGQPC layout:** every one of the 610 pages starts with
  the same word, and 8,849 of 8,905 ayah lines are identical. The 7 IndoPak
  para differences, page numbers and study plans already stored are unchanged.

**Pipeline:**
- Script 12 v2.0 reads these files. Headers in the layout are kept and only
  missing ones are put in; a header or basmala anywhere else is an error.
- `indopak_layout_fixes.csv` is empty; its two fixes were for the KFGQPC
  layout.
- `app_bundle.py` 1.4 copies the new font to `assets/fonts/indopak.ttf`
  (same family name `IndoPak`, so the app code is unchanged).
- Full run, compared with v1: indopak_line 9,131 (was 9,129); indopak_word
  83,668; indopak_juz 30, the same 7 differences; layout fixes 0 (was 2);
  centred lines 275 (was 227).

**App:**
- Page view: the lines already fill the screen width, so the letters cannot
  be larger without running off the page.
- Ruku (Contextual) view: IndoPak text is drawn 1.2 times the Settings
  Arabic size, with line height 1.6 (the Madinah text uses 1.8).

**Licence:** QUL says "not yet confirmed" for all three files.
- Quran Foundation lets apps bundle its fonts with the credit "Quran fonts
  provided by Quran Foundation" and an active developer account.
- The text's authors ask for credit and no sale.
- Settle both before a public release.

## Closer words, plain numbers, the verse screen (2026-12-14)

The user asked for three changes after the switch.

**Words closer together on the IndoPak page.** Printed IndoPak mushafs set
words much closer than the font's own space (0.30 of the font size).
- **Before:** the widest line of a page set the font size, and every other
  line was stretched. On the Galaxy A16 a typical page used a font size of
  19.8 dp, and the gaps on justified lines were half the font size.
- **Now:** an IndoPak line may shrink its gaps to a quarter of the font's
  space (`PageLayout.indoPakMinGap`), so the widest line no longer sets so
  small a size. The typical page's font size is 22.4 dp (about 13% larger),
  and the typical gap is a quarter of the font size.
- **Unchanged:** the Madinah pages, which their page fonts draw to fit.
- **Two pitfalls the tests now cover:**
  - Some spaces (inside the 5,229 words written in two parts, a word and
    its pause mark) do not take word spacing. The gaps are counted by
    measuring, not by counting spaces.
  - A line with negative word spacing, laid out with `softWrap: false`, is
    laid out at infinite width, where the text engine moves the last word
    to a hidden second line. Page 3 line 7 lost «marad-an» on the phone,
    and 57 of the lines in the test sample. A justified line is now laid out
    in a box half again as wide as the page, right-aligned to the page edge,
    with wrapping allowed. It never needs to wrap.
  - `test/indopak_page_test.dart` checks real data when `assets/` is built:
    every justified line fills the A16 width, and the page widget keeps
    every line on one line.

**Line spacing.** The 15 lines fill the page height, so on a phone the
distance between lines is set by the screen's height. The larger letters
fill more of each line. Moving the lines closer would leave a blank band
above and below the page.

**Page and para numbers.** Both mushafs draw them as plain digits in the
default font (`pageNumberStyle`). The Hafs font draws Arabic digits inside a
small ornamented circle, too small to read on a phone.

**Verse screen.** The verse screen opened from an IndoPak page or the
IndoPak ruku view shows the IndoPak script. It uses the ruku view's size and
line height (`indoPakScale`, `indoPakLineHeight` in `edition.dart`), and
gives the page number in that mushaf. `Content.verse` takes the mushaf.

## The IndoPak ruku view was slow (2026-12-14)

**What the reader saw.** The IndoPak ruku view took a noticeable moment to
show each ruku. The three other views (Madinah page and ruku view, IndoPak
page view) were fast.

**Cause.** Every IndoPak query joins `word` and `indopak_word` on the word id
`qul_id`. The pipeline database declares that column as a key in both tables.
`app_bundle.py` copies tables with `CREATE TABLE ... AS SELECT`, which drops
every declared key, and its own list of indexes had none on `qul_id`. So for
each query SQLite built a temporary index over all 83,668 words. On the
phone the ruku query took 0.5 to 1.7 s. The page view hid it, because its
join starts from the page's few words.

**Fix.** `app_bundle.py` (bundle version 1.5) adds a unique index on
`qul_id` in both tables. On the PC the ruku query went from 21 ms to 5 ms,
and the verse and page queries to under 1 ms. `test_app_bundle.py` checks
the query plans of the ruku, page and verse queries: they use these indexes,
with no temporary ("AUTOMATIC") index. The ruku view logs
`PERF ruku_query_<mushaf>` and `PERF ruku_shown_<mushaf>`.

**Lesson.** The app's copy keeps no keys from the pipeline database, so a
key that is not in `INDEXES` is lost without warning. The schema redesign
(`schema-redesign.md`) proposes copying the declared keys instead.
