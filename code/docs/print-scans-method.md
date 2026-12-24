# Method: linking a text's pages to their scans on archive.org

How the hadith collections and their commentaries were linked, page by page, to scans of their
printings (2026-12-22 to 12-23; the record is `print-scans-plan.md`). Written so that another session
can do the same for Quran commentaries, dictionaries or any book whose copy gives printed pages.

## What you need first

- **The text's own page numbers.** Every entry (a record, a hadith, a dictionary entry) carries the
  volume and page of the print it was taken from, from the copy's page markers. No page data, no
  link: this method does not guess pages from the text alone.
- **The print named exactly:** publisher, place, year, editor, number of volumes. A scan of
  another printing does not match page for page.
- **The user's yes,** at each step below that writes into `data/text/`, and for any new type of text.

## The steps

| Step | Script | Writes | What it decides |
|---|---|---|---|
| 1. Candidates | `scan_find.py` | report only | archive.org items that may be the print (search by title, author, publisher) |
| 2. OCR test | `scan_align.py` | report only | which candidate is our printing: its OCR words page by page against our text |
| 3. Page map | `scan_map.py` | `scans.csv` (once) | printed page to scan page, per volume, where our page data is exact |
| 3b. Entry pages | `scan_hadith.py` | `scans.csv` and `pages.csv` (once) | the same where our page data is only a bound (sparse markers) |
| 4. Database | `scan_db.py` | `print_scan`, `print_scan_page` tables | nothing: copies and checks |
| 5. App | `lib/src/print_scan.dart` | | builds the address, opens the browser |

### 1. Candidates (`scan_find.py`)

Search archive.org (advancedsearch, a generic User-Agent, nothing about the user in the query) for
the title, the author and the publisher, in Arabic and in transliteration. List every item with its
PDFs, and whether archive.org made OCR for them (`_hocr_searchtext.txt.gz` and
`_hocr_pageindex.json.gz` beside each PDF). An item without OCR can only be checked by eye: list it
for the user.

**Search wide before saying there is no scan.** Two spellings of a title found 24 items for *Kifayat
al-Hajah* and none was ours; more searches found 301, and ours. Try every way the title is written
(with and without "gloss", "commentary", "on the Sunan of"; the author's name alone; transliterations),
descriptions as well as titles, items that hold many books under a general title (look at the names
of their files), and archive.org's search inside scanned text, with phrases of three or four rare words
from our text (`archive.org/services/search/beta/page_production/`, `service_backend=fts`; slow).

**Read the imprint page** of the chosen scan by eye (the back of the title page): it names the
printing, which the OCR test cannot tell from a photographic reprint with the same pages.

### 2. OCR test (`scan_align.py`)

Downloaded files are untrusted: keep them in their own folder under `data/raw/`, read them with
`python -I`, never run anything from there.

For each candidate PDF, take the OCR words of each scan page and the words of each printed page we
have. Weight each word by how rare it is (1/df; words on more than 5% of pages are ignored), and
score each of our pages against each scan page. If our printing is the scan, the best scan page of
page P is P + gap for most pages, with one gap (or a few) per volume. A different printing gives no
steady gap. Page numbers in the OCR are noise, and running heads can be jumbled: do not rely on them.

Report per volume: the gap, how many tested pages agree at it, and how many alone had their best
page there (chance is about 1 in 9). The user chooses the item. A reprint may be used if every
checked page matches, and it is labelled "reprint" (the user, 2026-12-22).

### 3. The page map (`scan_map.py`): `scans.csv`

Match every printed page (not a sample) and cut each volume into stretches of one gap. A volume is
written when nearly all its pages fall in a few stretches and enough pages back the gap alone
(`ACCEPT`). One row per stretch:

    vol, first_page, last_page, item, file, gap, evidence_first, evidence_last,
    pages_tested, pages_agreeing, how, chosen_by, chosen_on

`file` is the PDF's path in the item without `.pdf` (folders kept; empty when the item has one PDF).
- **A reprint** gets one more column, last: `reprint`, naming the printing ("4th printing, 1414 AH /
  1994"; `REPRINTS` in the script). A scan of an earlier printing that ours was photographed from gets
  `earlier_printing` instead (`EARLIER_PRINTINGS`). A scan of our own printing has neither column.
- **Texts printed on the same pages** (`SHARED`: the two glosses under the Sunan al-Nasa'i) are matched
  as one text and get the same file: alone, the shorter one can give a false gap.
- **A copy that splits a printed page** into several (`SPLIT`) has its pages joined first.
- **An item that holds other books** is read only for our print's files (`ONLY_FILES`).

`how` is `ocr`, `anchors` (pages the user read off the scan) or `page_data` (the item's own page
labels). `chosen_by` is the user's GitHub name, `omer-Iqbal`.

The file sits beside the text it serves (commentaries: `data/text/hadith-commentary/<book>/<edition>/`;
hadith prints: `data/text/scans/hadith/<collection>/`, the user's choice, since the hadith files
are left alone). A new kind of text needs its folder agreed with the user. The script writes a file
once and never overwrites a different one (the data/text rule).

### 3b. Entries whose page data is only a bound (`scan_hadith.py`): `pages.csv`

The hadith prints' copies lack many page markers, so our page for a hadith is "on or after" (a marker
heads the page) or "on or before" (a marker ends it). Step 3 then sees gaps wobble and cannot tell
them from real changes. Instead:

1. **Windows.** From our pages and the copy's style, give each entry the pages it can be on, a
   little wider (`SLACK`, `REACH`). Pages out of the book's order (not in the longest
   non-decreasing run, or more than `JUMP` pages after the one before) give no bound.
2. **Alignment.** Join the volume's text in order and cut it into scan pages by dynamic
   programming, each entry kept inside its window, maximising the rare-word agreement of each piece
   with its scan page's OCR. This gives every entry a scan page.
3. **Pinning.** An entry is moved to the page the alignment gives only if its own opening (its first
   8 rare words) is clearly on that page: a score of at least `SEEN` there and at least `PIN` times
   the neighbouring pages' (`how = ocr`). Otherwise our own page is kept (`how = order`). This is
   cautious: a missed move leaves our page, which is at most a page or two off. An entry whose page
   is out of order and not pinned gets no page, so no link (listed in the report).
4. **The gap per volume** is the one that puts the most entries exactly on our page; ties go to
   inside the windows, then nearest the rough gap from step 2.

`pages.csv` holds `key, vol, page, how`, one row per entry that has a page; `scans.csv` gets one row
per volume, from the lowest to the highest page given. Checked by eye: Abu Dawud 4555 and 5075,
Tirmidhi 3394, Muslim 1898 and 5651 were right; Abu Dawud 3683 kept our p. 327 though it starts on
p. 328 (a cautious miss).

For a dictionary or Quran commentary with exact page markers, step 3 is enough. Use 3b where
markers are sparse, with the entry as the unit (an entry, a verse's commentary).

### 4. The database (`scan_db.py`)

Copies every `scans.csv` into `print_scan` (`print_id`, `kind`, then the file's columns, and `reprint`
and `earlier_printing`, empty for our own printing) and every
`pages.csv` into `print_scan_page` (`print_id, key, vol, page, how`). It decides nothing and stops,
writing nothing, if a row runs backwards or overlaps another, its evidence lies outside it, an item
or `how` is wrong, a key is not an entry of the text or not in its volume, or a page falls in no
row. It reports how many entries fall on a page with a scan. To add a new kind of text: add its
folder to `sources()`, its entries to `our_pages()`, and a `kind`.

`app_bundle.py` ships `print_scan` in the files the screens open (hadith.sqlite and
commentary.sqlite, and tafsir.sqlite for the Arabic tafsirs: `tafsir-scans.md`; a dictionary would add its own file) and
`print_scan_page` in hadith.sqlite.

### 5. The link in the app (`lib/src/print_scan.dart`)

Printed page P of volume V: the row of `print_scan` whose volume is V and whose pages hold P. The
scan page (counted from 0) is P + gap. The address:

    https://archive.org/details/<item>/<file>/page/n<P + gap>/mode/1up

Each part is URL-quoted and the file keeps its folders. Leave the file out when the item has one PDF
(with it, such an item opens at its first page). An entry's page comes from `print_scan_page` when
that table exists, else from the text's own page data. `PrintScanLink` shows "Open the print ·
vol. V, p. P" (and "(reprint)" or "(earlier printing)", with the printing named under it) and opens the browser through MainActivity's `mushaf_study/open` channel, which accepts
only archive.org addresses. No link appears when there is no scan.

## Checks by eye (the user)

Before a print's links are trusted, the user opens a handful in the browser: random pages of each
volume, the first and last page of each row, each place where the gap changes, and for 3b some moved
(`ocr`) and some kept (`order`) entries. A wrong one is a correction to the page data or the file,
made with the user's yes, never a silent rewrite. The list of checks is made by a script from the
tables (see `output/reports/manual-checks.md` for the hadith one).

## What not to do

- Do not change a word of the text to make it match the OCR; the OCR is the noisy side.
- Do not store addresses: they are built from item, file and page.
- Do not overwrite a `scans.csv` or `pages.csv` that differs without the user's yes.
- Do not print OCR or source text to the console; excerpts go to a UTF-8 file within the limits in
  CLAUDE.md.
