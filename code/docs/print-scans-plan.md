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

## The user's answers (2026-12-22)

- **Question 2:** open the scan in the browser.
- **Question 3:** a reprint may be used when every checked page matches, labelled "reprint".
- **Question 4:** any order; first search all thirteen prints for candidates, then choose the best
  way forward.
- **Question 1:** explained again; open.

## Questions for the user

1. Is a separate folder (`data/text/scans/hadith/`) for the hadith prints' scan files acceptable,
   given that the hadith texts are left alone?
2. Open the scan in the browser, or show the page image inside the app (both need the network)?
3. When only a reprint is found, may it be used if every checked page matches, saying "reprint"
   in the app?
4. Which print first? Proposed: Nasa'i (Aleppo 1406), since one set of scans links the Sunan and
   both glosses.
