# The Arabic tafsirs' pages linked to their scans on archive.org

The user, 2026-12-24: "find these specific prints online and add links to the pages like we did for
Hadith". The method is `print-scans-method.md`; the script is `t07_tafsir_scans.py` (find, align, map),
which reuses `scan_find.py`, `scan_align.py` and `scan_map.py`. Every passage's page comes from the
`<page n="V:P"/>` markers in `data/text/tafsir/<edition>/`.

## Built (2026-12-24, the user's yes to the six scans, their labels and the 13 page labels)

- `data/text/tafsir/<edition>/scans.csv` for the six (74 rows, one per volume); `scan_db.py` 0.5 copies
  them into `print_scan` (kind `tafsir`), and `app_bundle.py` ships the table in `tafsir.sqlite` too.
- The app shows "Open the print · vol. V, p. P" under a passage's citation (`tafsir.dart`): the page the
  passage starts on. All 17,901 passages of the six have it but one: the Kashshaf's preface (key `intro`),
  whose pages the print numbers apart.
- Phone check (2026-12-24): passed. On 5:1, the link of each of the six works opened its own page.
- Order after a change: t01, t07 map, t02, `scan_db.py`, `app_bundle.py`.

## What was found

| Edition | Item | Which printing the scan is | Pages agreeing on their own | Gap |
|---|---|---|---:|---|
| `tabari-hajr-1422` | `TafsirTabariTurki` | **ours**: imprint page, 1st printing, Cairo 1422/2001 | 15,470 / 16,473 | -1 in all 24 volumes |
| `ibnkathir-tayba-1420` | `tafsir-ibn-kathir-tayba` | **ours**: imprint page, 2nd printing 1420/1999 | 4,515 / 4,522 | -1 in all 8 |
| `kashshaf-kitabarabi-1407` | `2_20210301_20210301_0738` | earlier: our publisher, no year; a library's copy catalogued as 1947 (ours: 3rd, 1407/1987) | 2,877 / 2,881 | +5, +3, +3, +3 |
| `baghawi-tayba-1417` | `quran-tafsir-baghawi-pdf` | earlier: imprint page 1409 AH (ours: 4th, 1417/1997) | 2,929 / 3,025 | -1 in all 8 |
| `qurtubi-misriyya-1384` | `156609` | later reprint: 3rd printing, General Egyptian Book Organization, 1987, "photographed from the 2nd" (ours) | 7,416 / 7,433 | -1 in all 20 |
| `bahr-fikr-1420` | `20260628_20260628_1047` (one PDF) | later reprint: the same edition (Sidqi Muhammad Jamil, Dar al-Fikr), 1431-1432 / 2010 | 6,100 / 6,197 | one per volume, 0 to +5800 |
| `razi-ihya-1420` | none | every scan tested is another printing (below) | | |

Every volume of the six keeps one gap from its first page to its last.

- **Al-Razi: no scan of our printing found.** Ours (Dar Ihya' al-Turath al-Arabi, 3rd, 1420) numbers its
  pages through every three parts, so it should be bound in 11 volumes. 459 items were found by title,
  author and description, and 679 by 28 four-word phrases inside archive.org's scanned text. Most are copies
  of a few scans (7,945, about 8,270 and 8,521 scan pages, none in 11 volumes). 20 were tested, at least one
  of each such scan. One has no readable text; the rest drift: about a third of the pages agree at the gap, against 94% to 99.9%
  for the six. `scan_align.py`'s verdict "our printing" on some of them is wrong: look at "own best at the
  gap". `quran-tafsir-razi-pdf` names 1420 in its record, but its 16 scanned volumes are another
  printing. Not testable, without OCR: a two-file copy (`1_20230831_20230831_2343` and three more items)
  and a few of the items found by title.
- **Al-Qurtubi.** `20230628_20230628_1537` is Dar al-Kutub al-Misriyya's own 2nd printing (vol. 1 dated
  1353/1935) in one PDF, but its vol. 2 is out of order, so the clean reprint was preferred.
  `20191231_20191231_1313` and `elshandawily14804` have the same pages but are another editor's edition
  (al-Bukhari, Alam al-Kutub 1423/2003).
- **Al-Baghawi.** Eight more items are the same scan of 3,430 pages; no scan of the 1417 printing was found.
- **Checked by eye:** al-Baghawi 55:22 (vol. 7, p. 445), al-Qurtubi vol. 17 p. 151 (surah 55 begins),
  al-Bahr vol. 9 p. 5 (surah 35 begins), al-Kashshaf vol. 4 p. 824 (surah 114; in the other copy).

## 13 page labels of al-Baghawi with the wrong volume: corrected

Shamela's copy puts the first pages of three volumes, and one last page, under the neighbouring volume.
The scan confirms the right one:

| Text | Labelled | In the print |
|---|---|---|
| surah 5, start | 2:5 to 2:10 | 3:5 to 3:10 |
| surah 16, start | 4:7 to 4:9 | 5:7 to 5:9 |
| surah 35, end | 7:427 | 6:427 |
| surah 56, start | 7:7 to 7:9 | 8:7 to 8:9 |

11 passages start on one of these pages, so the app cited the wrong volume for them. Corrected on the
user's yes (2026-12-24): `data/overrides/tafsir_page_labels.csv` lists the 13 pages, and
`t01_tafsir_import.py` 0.10 writes their markers with the print's volume. Only the 13 markers changed: with
the markers set aside, the four files (005, 016, 035, 056) are the same as before, character for character.
