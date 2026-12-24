# Plan: every hadith and commentary page linked to its scan on archive.org

The user, 2026-12-22: "link every hadith and commentary page to a PDF hosted at archive.org on that
specific page." This is a plan only. Nothing is built yet, and each step waits for the user's yes.

## What we link from

Every record we show already knows its printed volume and page:

- **Hadith:** `hadith.vol` and `hadith.page` (where the hadith starts in our reference print), for
  all but three hadith (Bukhari 1, Muslim 2).
- **Commentary records:** `hadith_commentary.first_page` and `last_page` (`"V:P"`), from the page
  markers of the print the copy follows.

So the task is to find, for each print, a scan of the same printing, and to turn "volume V, page
P" into "this archive.org item, this file, this scan page".

## The prints: 13 sets of scans for 14 texts

| Text | Print | Volumes | Printed pages we cite |
|---|---|---:|---:|
| Bukhari (hadith) | al-Sultaniyya, reprint Dar Tawq al-Najat 1422 | 9 | 1,400 |
| Muslim (hadith) | Abd al-Baqi, Dar Ihya' al-Turath al-Arabi 1374 | 4 | 1,242 |
| Abu Dawud (hadith) | Muhyi al-Din Abd al-Hamid, al-Maktaba al-Asriyya | 4 | 1,299 |
| Tirmidhi (hadith) | Shakir and others, Mustafa al-Babi al-Halabi 1395 | 5 | 2,554 |
| Nasa'i (hadith), al-Sindi's and al-Suyuti's glosses | Abu Ghudda, Maktab al-Matbu'at al-Islamiyya, Aleppo 1406: **one set of scans for all three** | 8 | 1,623 and more |
| Ibn Majah (hadith) | Abd al-Baqi, Dar Ihya' al-Kutub al-Arabiyya (al-Halabi) | 2 | 1,097 |
| Malik (hadith) | Abd al-Baqi, Dar Ihya' al-Turath al-Arabi | 2 | 736 |
| *Fath al-Bari* | al-Salafiyya, Cairo 1380 | 13 | every page |
| *al-Minhaj* | Dar Ihya' al-Turath al-Arabi 1392 | 18 parts | every page |
| Ibn Raslan | Dar al-Falah 1437 | 19 (20) | every page |
| *Kifayat al-Hajah* | Dar al-Jil, undated | 2 | every page |
| al-Zurqani | Maktabat al-Thaqafa al-Diniyya 1424 | 4 | every page |
| *Tuhfat al-Ahwadhi* | Dar al-Kutub al-Ilmiyya, undated | 10 | every page |

## What archive.org gives (probed 2026-12-22)

- **Many candidates, uneven:** a title search finds 379 items for *Fath al-Bari*, 159 for al-Nawawi
  on Muslim, 331 for al-Nasa'i, 22 for *Tuhfat al-Ahwadhi*. Many are mirrors of waqfeya.net. Their
  titles and descriptions are in Arabic and rarely name the printing. Some items are emptied
  (`Tuhfatul-Ahwadhi_Bi_Sharh_Jami-At-Tirmid` has no files left), some hold archives (RAR) rather
  than PDFs, some hold one PDF per volume, some a whole set in one PDF (`SASEH-Moslem`).
- **Page numbers:** archive.org writes `<item>_page_numbers.json` (scan page to printed page) for
  items it has read with its newer OCR. None of the three we probed has one (old OCR, or added
  too recently). So we cannot count on it, and must work out page to scan page ourselves.
- **Opening a page:** `https://archive.org/details/<item>/page/n<scan page>` opens the book viewer
  on that scan page (counted from 0), on the phone or a computer. For an item with several PDFs,
  each PDF is its own book in the viewer (the exact address form is checked in step 1). A
  `#page=N` link to the PDF itself would download the whole volume first, so we use the viewer.
- **Showing the page in the app** is also possible: archive.org's image service (IIIF) serves a
  single scan page as an image, so the app could show the page next to our text instead of
  leaving for the browser. The user chooses (question 2).

## Steps

1. **Find the scans (one print at a time; the user picks).** A script `scan_find.py` searches
   archive.org by the Arabic title and lists the candidates with what can be checked by counting:
   - publisher and year words in the metadata (matched as Arabic written with `chr()`, never
     printed);
   - number of volumes and scan pages per volume against our highest page per volume;
   - whether the files are PDFs, and whether page data or OCR text exist.

   Report: `output/reports/scan-candidates-<edition>.md`, identifiers and counts only. The user
   looks at the best two or three and says which is the same printing. Their choice is written to
   `scans-decided.csv` (signed `omer-Iqbal`).

2. **Turn printed pages into scan pages.** For each volume, a table of ranges: printed pages A to B
   are scan pages A + k to B + k. A new range starts wherever the scan skips or adds pages
   (plates, a missing leaf, a blank). It is worked out in this order:
   - from `_page_numbers.json` when the item has one;
   - otherwise by matching OCR text to our text. Our text of each printed page is known (between
     its page markers), and archive.org's OCR of each scan page can be fetched as text. A script
     compares the two by shared words, counts only, never printing either, and aligns the pages
     in order. Arabic OCR is poor, but it only has to pick the right page among neighbours, not be
     correct;
   - otherwise from anchors the user reads off the scan: "vol. 3, p. 1 is scan page 9", two or
     three per volume, with the ranges checked between them.

   Written to `scans.csv`: `volume, item, file, first_page, last_page, scan_offset, how` (page data,
   OCR, or anchors). Like `chapters.csv`, a link-deciding script writes it once into `data/text/`
   and never overwrites a different file without the user's yes.

3. **Into the database.** A small table `print_scan` (`edition_id, vol, first_page, last_page,
   item, file, scan_offset, how`), copied from the `scans.csv` files by the database scripts with
   no other work, so the database can still be rebuilt from `data/text/` alone. The app makes the
   address from it; no address per record is stored. `app_bundle.py` adds the table, a few
   thousand rows at most.

4. **Checking.** For each print, the report lists pages to check at random and at every range edge.
   The user opens them in the app; a wrong one goes into `scans-decided.csv` as a correction.
   Checked pages go into a verification file, signed as the user's other decisions.

5. **The app** (with the screens, across sessions): an "Open the print" button on a hadith and on
   each commentary record, naming the print and the page ("vol. 3, p. 214"), or the page image
   itself if the user prefers.

## Where the files go (question 1)

- **Commentaries:** beside their text, `data/text/hadith-commentary/<book>/<edition>/scans.csv`.
- **Hadith prints:** the user said to leave the Quran and hadith texts alone (2026-12-21). These
  files add no text, only where the scans are; proposed: a folder of their own,
  `data/text/scans/hadith/<collection>/scans.csv`, which touches nothing of the hadith's. The
  Nasa'i print's file serves the two glosses too.

## Risks

- **No scan of the same printing** for some prints (the 1437 Ibn Raslan and the 1424 al-Zurqani
  are recent). A reprint with the same pages would do, but only if checked page by page; one with
  different pages is no use. Those prints get no link.
- **Items disappear** (one already has). The app shows the link only when the item still answers,
  and a yearly check can list the dead ones.
- **The phone needs the network** to open a scan; the text never does.

## Order and effort

Start with one print where the candidates look good, to settle the method end to end, then the
other twelve. Step 1 is mostly searching and asking the user; step 2 is the real work, chiefly the
OCR alignment. **The model at high effort is enough.** No step needs extra or max effort: the hard
part is checking scans one print at a time, which more effort does not speed up.

## Step 1 results: the search (2026-12-22)

`python code/pipeline/scan_find.py` searched archive.org for all 13 prints by their Arabic titles,
scored each item by the publisher, editor and year words in its record, and read the files of the
best twelve per print. Report: `output/reports/scan-candidates.md` (identifiers, links, counts).

| Print | Items | Name the publisher | Notable candidates |
|---|---:|---:|---|
| Bukhari | 342 | 33 | `sa71mir_gmail_P03` (11 PDFs), `hadith-bukhari-pdf` (11 PDFs) |
| Muslim | 242 | 11 | `20210123_202101`, `saheeh_moslem_Abdulbaqy` (3 PDFs each) |
| Abu Dawud | 216 | 2 | `04-8461-2` (6 PDFs), `20260122_20260122_2040` (4 PDFs) |
| Tirmidhi | 312 | 6 | `SunanTirmithiHalabi`, `...ii`, `...iii` |
| Nasa'i and glosses | 225 | 0 | `SunanNissa3AbuGuda` (11 PDFs, no OCR) |
| Ibn Majah | 161 | 2 | `SunanIbnMajaHalabi` (3 PDFs) |
| Malik | 381 | 3 | `16241406`, `elshandawily9495` |
| *Fath al-Bari* | 244 | 9 | none clearly al-Salafiyya |
| *al-Minhaj* | 189 | 4 | `1392_20210120`, `01_20220913_20220913` (18 PDFs) |
| Ibn Raslan | 104 | 17 | `rain_bow2020_yahoo_13` (20 PDFs, no OCR), and one item per volume |
| *Kifayat al-Hajah* | 24 | 0 | `SunanIbnMajahSindi` (7 PDFs) |
| al-Zurqani | 19 | 0 | `1_20230831_20230831_0947` (5 PDFs) |
| *Tuhfat al-Ahwadhi* | 24 | 1 | `Tuhfatul-Ahwadhi_Bi_Sharh_Jami-At-Tirmidhi` (57 PDFs) |

What the search taught:

- **Catalogue records rarely name the printing,** so they only narrow the field.
- **archive.org's page-number data is empty for these Arabic scans** (confidence 0, no number read):
  it cannot be used.
- **archive.org's Arabic OCR can find our pages.** Test on the Muslim candidate
  `20210123_202101` (its main PDF has 2,324 scan pages; our print numbers its pages 11 to 2,323
  through all four volumes): for 300 of our hadith, the scan page sharing the most rare words with
  the hadith's text was found; in every stretch of 200 pages the most common gap is scan page =
  printed page - 2. Single hadith scatter by a page or two (a hadith runs on to the next page;
  chains repeat), so the gap is taken as the most common one over a stretch, never from one hadith.
  So that item is our printing, with one constant gap.
- **Some good candidates have no OCR** (the Nasa'i Abu Ghudda set, the Ibn Raslan set). For those
  the gap comes from page numbers the user reads off the scan (two or three per volume).

## OCR test results: which scans are our printing (2026-12-23)

`python code/pipeline/scan_align.py` (reports `output/reports/scan-align.md` and
`scan-align-deeper.md`) tested the best candidates with archive.org OCR text: 6 per print, then
up to 20 for the prints not yet found. Each sample of our text (a whole commentary page; for a
hadith print, the text surely on a page) goes to the scan page sharing the most rare words;
neighbouring pages are pooled to read the gap (scan page, counted from 0, minus printed page).
Our printing keeps one gap through a volume; another printing drifts every few pages.

| Print | Our printing | Gap (scan page minus printed page) |
|---|---|---|
| *Fath al-Bari* | `08-2029_202601`, one PDF per volume | -1 in all 13 volumes |
| Ibn Raslan | `sirsad20`, one PDF per volume | -1 in all 19 volumes |
| *al-Minhaj* | `01_20220913_20220913`, one PDF per part | -1 in all 18 parts; part 15 -3 from p. 178 |
| Abu Dawud | `04-8461-2`, one PDF per volume | -1 in all 4 volumes |
| Muslim | `20210123_202101`, one PDF (also `elshandawily9522`, `saheeh_moslem_Abdulbaqy`, `alfirdwsiy2018_gmail_2778`) | -2 throughout |
| Bukhari | `20201128_20201128_1851`, one PDF for 9 volumes | a gap per volume; vols 3-6 and 9 shift by one page within |
| Malik | `16241406`, one PDF (and four more items) | +31 (vol. 1), +30 (vol. 2) |
| Ibn Majah | `SunanIbnMajaHalabi`, one PDF per volume | vol. 1: 0 (+1 to p. 38); vol. 2: -721, -720 from p. 1231 |
| Tirmidhi | `SunanTirmithiHalabi`, one PDF | vols 2, 4, 5 clear; vol. 1 one gap but weakly; vol. 3 wavers |
| *Tuhfat al-Ahwadhi* | `Tuhfatul-Ahwadhi_Bi_Sharh_Jami-At-Tirmidhi` | -1 in vols 2, 4, 6, 7, 9, 10; vols 1, 3, 5, 8 not found |
| Nasa'i and both glosses | none of 26 tested | all hold the text but drift: other printings |
| al-Zurqani | none of 20 tested | other printings |
| *Kifayat al-Hajah* | the one item with OCR drifts | other printing |

- **Gap -1** means the PDF's own page n is printed page n: those scans were made to match the
  print page for page.
- **One-page wobbles in the hadith prints** fall on the same pages in every scan of a print
  (Muslim: three scans with different gaps), so they come from our side: where our hadith data
  says a hadith starts, or a hadith that starts at a page's foot. A real missing or added scan
  page keeps the new gap from there on.
- **Still open:** Nasa'i (the Abu Ghudda set `SunanNissa3AbuGuda` has no OCR, so only the user
  can check it by eye), al-Zurqani, *Kifayat al-Hajah*, four volumes of *Tuhfat al-Ahwadhi*,
  Tirmidhi vol. 3.

## Step 2 done: scans.csv written (2026-12-23, the user's yes)

`python code/pipeline/scan_map.py` matched every printed page we have (not a sample) to the chosen
item and wrote, once (a different file needs `--replace` and the user's yes):

| File | Item | Volumes | Pages agreeing on their own |
|---|---|---|---:|
| `data/text/hadith-commentary/fath-al-bari/salafiyya-1380/scans.csv` | `08-2029_202601` | 13, gap -1 | 7,442 / 7,508 |
| `data/text/hadith-commentary/ibn-raslan/dar-al-falah-1437/scans.csv` | `sirsad20` | 19, gap -1 | 12,175 / 12,985 |
| `data/text/hadith-commentary/minhaj/dar-ihya-1392/scans.csv` | `01_20220913_20220913` | 18, gap -1; part 15 -3 from p. 173 | 4,038 / 4,080 |
| `data/text/hadith-commentary/tuhfat-al-ahwadhi/dar-al-kutub-al-ilmiyya/scans.csv` | `Tuhfatul-Ahwadhi_Bi_Sharh_Jami-At-Tirmidhi` | all 10, gap -1 | 4,863 / 4,872 |
| `data/text/scans/hadith/abudawud/scans.csv` | `04-8461-2` | 4, gap -1 | 1,227 / 1,299 |
| `data/text/scans/hadith/malik/scans.csv` | `16241406` (one PDF) | 2, gaps +31, +30 | 484 / 733 |

Columns: `vol, first_page, last_page, item, file, gap, evidence_first, evidence_last,
pages_tested, pages_agreeing, how, chosen_by, chosen_on`. Printed page P is scan page P + gap.

- **The link:** `https://archive.org/details/<item>/<file>/page/n<P + gap>`, file and item
  URL-quoted; `file` is the PDF's name without `.pdf` (with it the viewer finds nothing). When
  `file` is empty (an item with one PDF) the link is `https://archive.org/details/<item>/page/n<P +
  gap>`: with the file name such an item opens at its first page.
- **Checked by eye:** *Fath al-Bari* vol. 1 n99 is printed p. 100; *al-Minhaj* part 15 n177 is
  p. 180 (the viewer labels it so); Malik n631 opens book 30, which our data puts on p. 601.
- **Held, not written:** Bukhari, Muslim, Tirmidhi and Ibn Majah. Their scans are our printing
  (the samples showed one gap), but with every page tested our hadith page data is too uneven:
  where it says a hadith starts is a page or two off in places (Malik book 29 hadith 108-109:
  p. 598 in our data, p. 600 in the print). Page-exact stretches cannot be told from data errors.
  They wait for the hadith page data (the user's hadith work) or two or three anchors per volume
  read off the scan by the user. Done since by `scan_hadith.py` (below).
- **Next:** step 4 (the user checks pages: `output/reports/manual-checks.md`), and the prints not
  found (Nasa'i, its glosses and Kifayat al-Hajah: found since, below; al-Zurqani is open). Step 3 and
  the app link are done (below).

## Step 3 done: the print_scan table (2026-12-23, the user's yes)

`python code/pipeline/scan_db.py` (after h01 and `hc_db.py`) copies every `scans.csv` file as it is
into the table `print_scan` of `content.sqlite`: `print_id` (a commentary's edition_id, or a hadith
collection), `kind` (`commentary` or `hadith`), then the file's columns. It decides nothing. It stops,
writing nothing, if a file's columns are not scan_map's, a row's pages run backwards or overlap
another row of its volume, its evidence or counts lie outside it, `how` is unknown, or the folder is
no edition of `editions.csv` or collection of ours; the table is read back and must equal the files.
`app_bundle.py` shipped it in `content.sqlite` (67 rows); since the held prints were added it ships
it in `hadith.sqlite` and `commentary.sqlite` instead, the files the screens open (below).

`file` may hold folders (the PDF's path in the item, without `.pdf`): *Fath al-Bari*, Ibn Raslan and
Abu Dawud keep their PDFs in folders, and *Fath al-Bari*'s link was among those checked by eye.

| Print | Rows | On a page with a scan |
|---|---:|---:|
| *Fath al-Bari* | 13 | 11,423 of 11,423 records |
| Ibn Raslan | 19 | 7,272 of 7,272 records |
| *al-Minhaj* | 19 | 3,250 of 3,251 records (vol. 1's opening record starts on p. 1; its row starts at p. 2) |
| *Tuhfat al-Ahwadhi* | 10 | 4,168 of 4,168 records |
| Abu Dawud | 4 | 5,274 of 5,274 hadith |
| Malik | 2 | 1,826 of 1,826 hadith |

## The four held prints, and the link in the app (2026-12-23, the user's request)

The method, for other texts too, is `print-scans-method.md`.

Bukhari, Muslim, Tirmidhi and Ibn Majah were held because our hadith page data is only a bound where
the copies lack page markers (missing marker pages: Malik 321, Muslim 1,028, Ibn Majah 316,
Tirmidhi 74; Bukhari's markers are not print pages). `scan_hadith.py` reads each hadith's page off
the scan where the scan pins it, keeps ours otherwise, and writes `pages.csv` for all six hadith
prints and `scans.csv` for the four (Malik's and Abu Dawud's were kept; their gaps agree).

| Print | Gaps | Pinned by the scan (ocr) | Our page kept (order) | No page |
|---|---|---:|---:|---:|
| Malik | +30, +31 | 448 | 1,377 | 1 |
| Abu Dawud | -1 | 2,927 | 2,347 | 0 |
| Bukhari | +6, +183, +369, +571, +782, +964, +1165, +1338, +1517 | 171 | 7,182 | 26 |
| Muslim | -2 (one PDF) | 649 | 5,704 | 0 |
| Tirmidhi | +103, +578, +1114, +1802, +2558 | 233 | 3,704 | 0 |
| Ibn Majah | 0, -720 | 347 | 3,994 | 0 |

"No page": our page is out of the book's order (26 Bukhari hadith say p. 974 to 1,892 in volumes of
about 200 pages; malik:1584) and the scan did not pin them; they get no link.

`scan_db.py` 0.2 copies `pages.csv` into `print_scan_page` (29,083 rows) and checks each key, volume
and page against the hadith and the rows. `app_bundle.py` ships `print_scan` (87 rows) in
`hadith.sqlite` and `commentary.sqlite` and `print_scan_page` in `hadith.sqlite`. The app shows
"Open the print · vol. V, p. P" above a hadith's commentary list and under each commentary record's
citation (`lib/src/print_scan.dart`); it opens the browser through MainActivity's `mushaf_study/open`
channel (archive.org addresses only). The user's checks: `output/reports/manual-checks.md`.

## Kifayat al-Hajah and Nasa'i with its glosses (2026-12-24, the user's yes)

The first search missed both, because it tried only two spellings of each title. A wider one (more
spellings, the author's names, "gloss" and "commentary" titles, descriptions, whole-library items) found:

| Print | Item | Gap | Pages agreeing on their own |
|---|---|---|---:|
| *Kifayat al-Hajah* | `01121201` (title page: Dar al-Jil, Beirut) | -1 in both volumes | 1,239 / 1,245 |
| Al-Sindi's and al-Suyuti's glosses on al-Nasa'i | `IslamSpirit-Mawsoaat-Hadith-PDF-01`, files `01_106636` to `08_106639` | -1 in all 8 volumes | 1,844 / 2,078 |
| Sunan al-Nasa'i | the same | -1 in all 8 volumes | 685 / 1,763 (hadith page data: a bound only) |

- **A reprint.** The Nasa'i scan's imprint page says 4th printing, 1414 AH / 1994, photographed from
  the same pages as ours (2nd, 1406 / 1986). Its `scans.csv` files have one more column, `reprint`;
  `print_scan` has it for every print ('' for our own printing), and the app shows "(reprint)" on the
  link with the printing named under it. The `SunanNissa3AbuGuda` files (no OCR) are byte for byte
  the same PDFs, so the user's look at them is not needed.
- **The two glosses share pages,** so `scan_map.py` matches them together (each gloss alone has too
  little text on some pages: al-Suyuti's gave a false gap of 0 in vol. 7) and gives both the same file.
- **Every record has a scan:** 5,836 of *Kifayat al-Hajah*, 2,221 of al-Sindi, 956 of al-Suyuti; and
  5,756 of 5,757 Nasa'i hadith (896 pinned by the scan; `nasai:4533` is out of the book's order
  and gets no link).
- **A record can open a page off:** our page is where the copy's page marker puts the record. Where the
  scan pins a record's opening words, the page is the next one for 40 and the one before for 80 of 1,042
  *Kifayat al-Hajah* records, 71 and 16 of 1,036 of al-Sindi's, 65 and 5 of 468 of al-Suyuti's (rough:
  a repeated phrase can mislead it; most records are not pinned). Ibn Majah 933 is one, seen by eye.
- `scan_align.py` 0.2 names each cached OCR file by its PDF, not by its place in the item's list: an item
  read with fewer of its files got another PDF's text.

- **Phone check (2026-12-24):** passed. Nasa'i 325 and al-Sindi's note on it show "vol. 1, p. 173
  (reprint)" and the printing; the hadith's link opened printed p. 173, where 325 starts.

### al-Zurqani: no scan of our print found (2026-12-24)

Three searches for the 1424 print (Maktabat al-Thaqafa al-Diniyya): 307 items by title, author and
description; 1,103 by general words inside archive.org's scanned text; 731 by 24 four-word phrases from
our text (one phrase failed at archive.org), looking inside the collections with two or more phrases.
Every scan of the book with text drifts, so is another printing: the 14 tested before, the four
`AAlexandrina-19424x`, `20260327_20260327_0522` and the one in `mausooah-shurooh_202210`. The PDF without
text (`mausooahshurooh`) is al-Khayriyya's old print by its title page. The phrase search is the best of
the three: it put the known scans of the book first. An upload without text, under a title that does not
name the book, would still be missed. al-Zurqani's records keep no link.

### Which printing each linked scan is (title pages read by eye, 2026-12-24)

| Print | What the scan's opening pages say | Same printing as ours? |
|---|---|---|
| *al-Minhaj* | 1st printing, al-Matba'a al-Misriyya bi-l-Azhar, 1347 AH / 1929 (parts 1-10) and 1349 / 1930 (parts 11-18) | **No: an earlier printing with the same pages** (4,038 of 4,080 agree). Labelled "(earlier printing)" in the app (the user's yes, 2026-12-24): its `scans.csv` has the column `earlier_printing` |
| Bukhari | no title page; al-Sultaniyya's own preface; vol. 2 p. 40 shows only its old margin | probably the old al-Sultaniyya itself, not the 1422 reprint; not certain |
| Malik | Dar Ihya' al-Turath al-Arabi, Beirut, 1406 / 1985 | yes |
| Ibn Majah | Dar Ihya' al-Kutub al-Arabiyya, Faysal Isa al-Babi al-Halabi, no year | yes, as far as it says |
| Tirmidhi | Mustafa al-Babi al-Halabi; no year read | publisher yes, year not seen |
| Abu Dawud | al-Maktaba al-Asriyya, Sidon and Beirut, no year (the title page is its own PDF, `...p`) | yes, as far as it says |
| *Tuhfat al-Ahwadhi* | Dar al-Kutub al-Ilmiyya, Beirut, 1st printing 1410 / 1990 | yes (ours gives no year) |
| Ibn Raslan | Dar al-Falah | yes |
| *Fath al-Bari* | al-Maktaba al-Salafiyya, no year | yes, as far as it says |
| *Kifayat al-Hajah* | Dar al-Jil, Beirut, no year | yes |
| Muslim | starts inside the editor's introduction; no title page | not known |

**Phone check of al-Minhaj's label (2026-12-24):** passed (`check.ps1 -Phone` at e05c22a). Its records on
Muslim 223 show "(earlier printing)" and the printing's years; the link to vol. 3, p. 99 opens the
printed p. 99.

**A black page in the viewer is not a wrong link.** archive.org's viewer stayed black on p. 100 on the
phone and the computer; minutes later the same address opened on the computer. Firefox on the phone
goes back to the failed tab when the link is tapped again, without loading it anew: reload the page
or close that tab.

## The user's answers (2026-12-22)

- **Question 2:** open the scan in the browser.
- **Question 3:** a reprint may be used when every checked page matches, labelled "reprint".
- **Question 4:** any order; first search all thirteen prints for candidates, then choose the best
  way forward.
- **Question 1:** (a), a folder of their own: `data/text/scans/hadith/<collection>/scans.csv` for
  the seven hadith prints. No hadith file is touched; the Nasa'i print's file serves the two
  glosses too. The commentaries' files go beside their text.

## Questions for the user

1. Is a separate folder (`data/text/scans/hadith/`) for the hadith prints' scan files acceptable,
   given that the hadith texts are left alone?
2. Open the scan in the browser, or show the page image inside the app (both need the network)?
3. When only a reprint is found, may it be used if every checked page matches, saying "reprint"
   in the app?
4. Which print first? Proposed: Nasa'i (Aleppo 1406), since one set of scans links the Sunan and
   both glosses.
