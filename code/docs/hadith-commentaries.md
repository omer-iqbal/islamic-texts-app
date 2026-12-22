# Arabic hadith commentaries (shuruh): sources and plan (2026-12-16)

**Status:** phase 1 proposed (Claude Doc below); every copy downloaded and validated
2026-12-18, see "Downloaded and validated"; every quoted phrase placed and the copies to import
shortlisted 2026-12-19, see "Every quoted phrase placed" and "Shortlist"; every record of the
shortlisted copies linked to our hadith 2026-12-19, see "Each record linked". The schema is settled
(2026-12-19): one complete record per hadith, see "Storage". Nothing imported. Phase 1 was sent for review in the Claude Doc
https://claude.ai/artifact/15FeAevRNsPX8kMHcPEsE8. Nothing is imported or built. The Doc has the plan in the user's
terms and the questions; this file adds the measurements and the technical
design. If the two differ, the Doc and the user's comments win.

All figures were counted on 2026-12-16 with count-only scripts, on copies in a
temporary folder. Since 2026-12-18 every copy is in `data/raw/` and validated:
see the next section. Still nothing is imported.

## Downloaded and validated (2026-12-18)

The user asked (2026-12-18) for every commentary to be downloaded into `data/raw`,
every copy of each, without importing, and for each to be checked: does it have
a comment for every hadith, do its numbers and its hadith text match ours, and
what exactly is the print edition behind the text.

### What is in `data/raw/hadith/commentaries/`

- **159 copies of 76 works** whose authors died in 1353 AH or earlier, 1.63 GB:
  - 78 Shamela 4 books: every classical commentary on our seven collections on the
    hadith-commentary shelf, with every edition Shamela has (three of *Irshad al-Sari*,
    two of *Tamhid*, *Mughultay* and *al-Nafh al-Shadhi*);
  - 81 OpenITI versions: every version of every candidate work, with its `.yml` files.
- **The list** is `data/overrides/hadith_commentary_copies.csv` (copy, collection, work,
  author's death year, source, reference). `code/pipeline/hc_download.py` fetches it.
- **Pinned and checked:** Hugging Face revision `07554bee488a12955dd5231d08487ae7ce767d1e`;
  each OpenITI repository's commit. Every Shamela file matched the dataset's LFS SHA-256;
  each OpenITI file's git blob id is recorded. `manifest.json` lists every file with its
  SHA-256, and `data/raw/SOURCES.md` has the checksums.
- **The edition of every copy** is kept verbatim in `output/reports/hadith-commentary-editions.json`:
  Shamela's print card (`betaka_text`) and OpenITI's header and `.yml`. The leading copies are
  listed in English below.

### Shamela's vowels

**Shamela's vowel marks can be hidden in the app.** The stored text stays exactly as Shamela
has it, marks included, and a display setting strips them (CLAUDE.md: clean up only when
showing it). They are worth keeping: where both carry marks on the same letters, they agree
with our hadith's vowels on 97% of words in Fath al-Bari and 94–96% in Irshad al-Sari and
Zurqani. In other copies it ranges from 37% (*Umdat al-Qari*) to 90% (Tawdih).

### How each copy was checked

`code/pipeline/hc_check.py` (count-only; reports in `output/reports/hadith-commentaries-check.{md,json}`,
the hadith not reached in `hadith-commentaries-unreached.csv`):

- **Printed:** at least half of the hadith's 5-word sequences are in the copy (letters only;
  honorifics left out, since prints write them as ligature signs).
- **Numbering:** paragraph-opening numbers tried against each numbering we hold. A number is
  *confirmed* when the text after it quotes that hadith, or, in a commentary without the
  hadith text, shares at least 2 distinctive 3-word phrases with it. The *control* counts
  the same against the hadith 37 places later: it stays near zero, so confirmations are not chance.
- **Reached:** printed, or named by a confirmed number.
- **Text:** each printed hadith aligned word by word with ours.

### Results for the leading copies

| Work | Copy | Print edition (from the card) | Hadith reached | Numbering | Printed text vs ours |
|---|---|---|---:|---|---|
| *Fath al-Bari* | Shamela 1673 (HF 1455) | al-Maktaba al-Salafiyya, Cairo, first Salafiyya printing 1380–1390 AH, 13 vols + *Hady al-Sari*; Abd al-Baqi's numbers, checked by Muhibb al-Din al-Khatib; pages as the print | 7,371 of 7,380 | Ours (Abd al-Baqi): 7,170 of 7,186 confirmed | 4,497 identical, 1,703 differ by 1–2 words; 2.3% of words differ |
| *Umdat al-Qari* | 5756 (1946) | Idarat al-Tiba'a al-Muniriyya (photo reprints Dar Ihya' al-Turath, Dar al-Fikr), 25 parts | 7,213 | Ours where numbered (2,864) | 7.1% of words differ |
| *Irshad al-Sari* | 21715 (5830) | Bulaq, al-Matba'a al-Kubra al-Amiriyya, 6th printing 1304–1305 AH, 10 vols. **Shamela added the Sahih text (vowelled) and Abd al-Baqi's numbers; neither is in the print** | 7,379 | Ours: 7,233 confirmed | 2.5% differ (Shamela's added text) |
| *al-Tawdih* (Ibn al-Mulaqqin) | 13252 (4946) | Dar al-Nawadir, Damascus, 1429/2008, 36 vols | 7,364 | Ours: 7,072 | 2.1% differ |
| *al-Kawakib* (Kirmani) | 13605 (4982) | Dar Ihya' al-Turath al-Arabi, Beirut, 1356/1937 (2nd 1401/1981), 25 parts | 7,366 | None of ours | 10.4% differ |
| *al-Minhaj* (Nawawi) | 1711 (1473) | Dar Ihya' al-Turath al-Arabi, Beirut, 2nd printing 1392, 18 parts in 9 vols | 3,870 of 6,355 | Abd al-Baqi: 1,830 of 2,033 (control 12) | Hadith not printed |
| *Ikmal al-Mu'lim* | 122406 (8196) | Dar al-Wafa', Egypt, 1419/1998, ed. Yahya Isma'il, 8 vols | 6,343 | Partly ours (519 numbers) | 3,771 identical |
| *Awn al-Ma'bud* | 5760 (1948) | Dar al-Kutub al-Ilmiyya, Beirut, 2nd printing 1415, 14 parts, with Ibn al-Qayyim's *Hashiya* | 3,342 of 5,274 | Ours: 3,288 of 4,187 (control 8) | Hadith not printed |
| Ibn Raslan on Abu Dawud | 131521 (8254) | Dar al-Falah, Fayyum, 1437/2016, 20 vols | 5,274 of 5,274 | Ours: 4,795 | 0.9% differ |
| *Badhl al-Majhud* | 14601 (5173) | Markaz al-Shaykh Abi al-Hasan al-Nadwi, India, 1427/2006, 14 vols | 5,216 | Ours: 4,581 | 16.6% differ (Indian text of the Sunan) |
| *Tuhfat al-Ahwadhi* | 21662 (5801) | Dar al-Kutub al-Ilmiyya, Beirut, 10 vols (no date). **The bracketed hadith numbers are Shamela's, not the print's** | 2,191 of 3,937 | Ours: 2,151 of 2,289 | Hadith not printed |
| al-Sindi on Ibn Majah | 9810 (3538) | Dar al-Jil, Beirut, undated (same pages as Dar al-Fikr, 2nd printing) | 4,340 of 4,341 | Ours: 4,339 of 4,339 | 3.6% differ |
| al-Sindi on al-Nasa'i | 522 (503) | Maktab al-Matbu'at al-Islamiyya, Aleppo, 2nd printing 1406/1986, with the Sunan | 861 of 5,757 | Ours: 861 | Hadith not printed |
| al-Suyuti on al-Nasa'i | 360 (340) | Same Aleppo printing | 571 | Ours: 570 | Hadith not printed |
| al-Zurqani on the Muwatta | 551 (532) | Maktabat al-Thaqafa al-Diniyya, Cairo, 1424/2003, ed. Taha Abd al-Ra'uf Sa'd, 4 vols | 1,826 of 1,826 | Not ours (233 of 1,450) | 1,594 identical; 1.3% differ |
| *al-Muntaqa* (al-Baji) | 6684 (2350) | Matba'at al-Sa'ada, Cairo, 1332 AH (photo reprint Dar al-Kitab al-Islami); the Muwatta at the top of each page | 1,822 | None | 19.9% differ |
| *al-Istidhkar* | 1722 (1478) | Dar al-Kutub al-Ilmiyya, 1421/2000, ed. Salim Ata and Muhammad Mu'awwad, 9 vols | 1,682 | None | 15.7% differ |
| *al-Tamhid* | 1719 (1477) | Ministry of Awqaf, Morocco, 1387 AH, 24 vols (also Bashshar Awwad's edition, al-Furqan, London 2017) | 929 | None (ordered by Malik's teachers) | 13.4% differ |

Numbers in the Copy column: Shamela website id, then the dataset's book id.

**What this shows:**

- **A comment for every hadith:** the full commentaries that print the hadith reach 99–100% of
  ours: Fath, Irshad, Tawdih, Kawakib, *al-Kawthar al-Jari*, *Minhat al-Bari*, Ibn Raslan,
  *Fath al-Wadud*, al-Sindi on Ibn Majah, Zurqani, *Ikmal*. Fath misses 9 hadith (keys in the
  CSV), Irshad 1. Every copy misses `bukhari:3028`: worth a look in our own text.
- **Works that skip hadith,** by design or because they were never finished, reach what they
  cover: Ibn Battal 35%, Ibn Rajab 14% (stops at the book of funerals), *Ma'alim* 30%,
  *al-Manhal* 40% (stops at the hajj), *Tamhid* 51%.
- **Commentaries without the hadith text** (*Minhaj*, *Awn*, *Tuhfa*, al-Sindi and al-Suyuti on
  al-Nasa'i, *Dibaj*) were checked by phrases. They reach 15–63% of hadith by number. The rest
  are either commented under a neighbour's number or not commented at all. Telling the two
  apart needs the phrase-by-phrase placement of phase 1 (Fath 68%, Minhaj 52% of comments
  placed at one spot).
- **Numbering:** Abd al-Baqi's numbers for Bukhari (ours) in Fath, Irshad, Tawdih and most
  later works. Abd al-Baqi's numbers for Muslim in Minhaj and Dibaj. Our printed numbers in
  the Sunan commentaries. Kirmani, the Muwatta works and Ibn Battal follow no numbering we
  hold, and *Ikmal* only in places: those are matched by text.
- **Text:** where a commentary prints the hadith, its text is ours apart from 1–4% of words in
  the best copies. The common differences are spelling (*Ishaq* without its alef) and
  *qala* dropped in isnads (al-Sindi on Ibn Majah). Honorifics are written as ligature signs
  (U+FDFA and others: 29,028 in Fath).

**Copies of the same work:**

- OpenITI copies drawn from Shamela are the same text as Shamela 4, minus vowels. This holds
  for *Umdat* (99.3–100% of 5-grams shared), Tawdih (98–100%), Ibn Raslan (98–100%) and
  Irshad Bulaq (99.9%).
- Shamela's own Irshad copies: the Ilmiyya edition (21716) shares 100% of its 5-grams with the
  Bulaq copy (21715), so Shamela seems to carry one text under two cards. The Ata'at al-Ilm
  edition (21701) is a different text: 79–89% shared, and only 24% of hadith printed.
- **The Fath's OpenITI copies** (Shamela 1673 old, JK, Shia) carry no hadith text. They share
  83–92% of their 5-grams with the Shamela 4 copy.
- **The two *Tamhid* editions** share 86–88%.

**Edition notes from the cards that matter for an import:**

- Irshad (21715): the Sahih text, its vowels and Abd al-Baqi's numbers were added by Shamela;
  only the commentary is the Bulaq print's.
- Tuhfa (21662): Shamela added the bracketed numbers.
- al-Sindi on Tirmidhi (1337): Tirmidhi's text and chapters were inserted by the editor from
  the al-Halabi (Shakir) edition; they are not al-Sindi's.
- Mughultay: Shamela's card calls the Nizar al-Baz edition (8544) very poor and recommends
  Abu al-'Aynayn's (1158, Dar Ibn Abbas 2007).
- Al-Suyuti's *Misbah al-Zujaja* (791) is printed with two later glosses, by al-Mujaddidi
  and al-Gangohi, in one Karachi volume (Qadimi Kutub Khana).

**Not yet done:**

- ~~the phrase-by-phrase placement of every comment~~ and ~~choosing the copy to import~~:
  done 2026-12-19, see the next two sections;
- comparing the commentary text itself, as opposed to the hadith it prints, between copies
  beyond the 5-gram overlap above.

## Every quoted phrase placed (2026-12-19)

The user asked (2026-12-19) for the next step, the phrase-by-phrase placement, and for a
shortlist of what to import, with nothing imported: the markup and the schema are still being
settled. `code/pipeline/hc_place.py` (count-only, run after `hc_check.py`) does it for all 159
copies in about 10 minutes. It writes nothing that the app reads:

- `output/reports/hadith-commentaries-placement.{md,json}`: the counts for every copy;
- `output/reports/hadith-commentaries-uncommented.csv`: per copy, the hadith with nothing;
- `output/hadith_commentaries/placement/<copy>.csv`: one row per placed piece (Shamela's
  `page_id` or OpenITI's page, kind,
  context keys, key, first and last `hadith_word.position`, words matched, anchor). No text.
  The importer can start from these rows once the schema is settled.

### How

- **Which hadith is being explained** at each point of a copy (the *context*): the last hadith
  the copy printed (5-gram test) or named by a paragraph number. Numbers are followed in the
  numbering `hc_check.py` found for the copy, when it is trusted: half its in-order numbers
  confirmed, or at least 100 and 20 times its control (short glosses quote too little to
  confirm every number). A number shared by far-apart hadith (Malik's) is read as the group
  nearest the previous context.
- **Quoted phrases:** after every "qawluhu" (also *wa-qawluhu*, *qawluha*, *qawluhum*), and
  inside every bracket. (The CSV calls each one a "piece"; it is only a place in the text, not a
  record: see "Storage".)
- **Lookup:** the words after "qawluhu" (up to 15) or inside the bracket, in our text of the
  context hadith and the 5 hadith either side: the longest run of them from the first, letters
  only, honorifics left out, the first word allowed a leading *wa-*/*fa-*, *ibn* with or
  without its alef. A leading *bab*, *ta'ala* or the abbreviated honorific is skipped.
- **Anchors** (kept in the placement files; the pipeline's, not the app's):
  - *phrase*: 2 words or more at one place; *order*: at several places, the first after the
    last phrase placed;
  - *one word*: only the first word, found once in the context hadith;
  - *chapter*: in the title or opening text of the chapter (Bukhari's headings carry verses and
    reports); "qawluhu bab" with no words found is a comment on the heading itself;
  - *none*: not found. It stays on the hadith as a whole. Many are comments on a variant
    ("qawluhu fi riwayat ..."), on a verse, or on someone else's words.
    A bracket that is not found is not counted: brackets hold much else.
- **Control:** every "qawluhu" phrase is also looked up around the hadith 37 places later.
- **Hadith:** *own*, a phrase placed on it while it was being explained; *neighbour*, placed on
  it from the comment on a hadith next to it; *context only*, its number or text is in the copy
  but no phrase is placed on it; *nothing*.

### Results for the shortlisted copies

| Work (copy) | "qawluhu" | Placed (3+ words) | Control (3+) | One word | Chapter | Not found | Brackets placed | Isnad | Own | Neighbour | Context only | Nothing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| *Fath al-Bari* (1455) | 44,937 | 52% (34%) | 6% (2%) | 2,558 | 6,311 | 28% | 1,118 | 21% | 3,257 | 2,122 | 1,995 | 6 |
| *al-Minhaj* (1473) | 10,082 | 68% (54%) | 7% (3%) | 345 | 15 | 29% | 616 | 19% | 2,224 | 1,005 | 1,361 | 1,765 |
| *al-Istidhkar* (1478) | 2,633 | 32% (22%) | 3% (1%) | 60 | 7 | 66% | 1,227 | 3% | 549 | 176 | 956 | 145 |
| *Awn al-Ma'bud* (1948) | 2,700 | 34% (20%) | 2% (1%) | 160 | 5 | 60% | 18,941 | 14% | 4,051 | 581 | 142 | 500 |
| *Tuhfat al-Ahwadhi* (5801) | 14,596 | 71% (59%) | **37% (28%)** | 297 | 16 | 27% | 12,119 | 18% | 2,298 | 882 | 13 | 744 |
| al-Suyuti on al-Nasa'i (340) | 201 | 34% (15%) | 0% | 13 | 0 | 60% | 872 | 9% | 854 | 15 | 66 | 4,822 |
| al-Sindi on al-Nasa'i (503) | 3,660 | 64% (32%) | 2% (1%) | 48 | 16 | 35% | 254 | 5% | 474 | 1,771 | 244 | 3,268 |
| al-Sindi on Ibn Majah (3538) | 5,425 | 74% (41%) | 3% (1%) | 843 | 14 | 11% | 6,011 | 4% | 4,316 | 4 | 21 | 0 |
| *Umdat al-Qari* (1946) | 58,861 | 49% (23%) | 2% (1%) | 9,243 | 3,508 | 30% | 6,940 | 13% | 5,951 | 604 | 604 | 221 |
| *Irshad al-Sari* (5830) | 9,625 | 33% (20%) | 3% (1%) | 773 | 1,194 | 46% | 112,193 | 28% | 7,363 | 11 | 6 | 0 |
| *al-Tawdih* (4946) | 13,004 | 43% (30%) | 2% (1%) | 477 | 982 | 46% | 8,211 | 7% | 3,942 | 1,020 | 2,395 | 23 |
| *Ikmal al-Mu'lim* (8196) | 8,594 | 52% (38%) | 3% (1%) | 207 | 37 | 46% | 8,737 | 67% | 2,803 | 3,507 | 33 | 12 |
| *al-Mufhim* (8284) | 7,058 | 52% (41%) | 2% (0%) | 112 | 12 | 46% | 2,024 | 16% | 906 | 1,383 | 276 | 3,790 |
| al-Zurqani (532) | 1,340 | 29% (17%) | 3% (0%) | 79 | 2 | 65% | 17,236 | 19% | 1,788 | 36 | 1 | 1 |
| *al-Muntaqa* (2350) | 6,004 | 62% (50%) | 5% (2%) | 108 | 16 | 36% | 3,516 | 27% | 1,194 | 563 | 59 | 10 |
| *al-Tamhid* (1477) | 2,780 | 23% (14%) | 3% (1%) | 61 | 6 | 74% | 389 | 17% | 358 | 169 | 424 | 875 |
| Ibn Rajab (128) | 859 | 25% (19%) | 2% (0%) | 32 | 21 | 69% | 1,295 | 5% | 472 | 84 | 355 | 6,469 |
| Ibn Battal (3821) | 5,019 | 31% (22%) | 2% (1%) | 83 | 558 | 56% | 4,881 | 3% | 1,382 | 1,631 | 540 | 3,827 |
| *al-Kawakib* (4982) | 14,552 | 35% (17%) | 9% (3%) | 2,587 | 757 | 42% | 7,404 | 32% | 3,998 | 1,621 | 1,619 | 142 |
| Ibn Raslan (8254) | 2,784 | 27% (16%) | 1% (0%) | 152 | 5 | 68% | 52,644 | 37% | 4,535 | 461 | 277 | 1 |
| *Badhl al-Majhud* (5173) | 2,697 | 44% (29%) | 3% (1%) | 139 | 9 | 50% | 43,672 | 27% | 4,994 | 219 | 24 | 37 |
| *Ma'alim al-Sunan* (1286) | 1,432 | 50% (31%) | 1% (0%) | 124 | 2 | 41% | 19 | 6% | 458 | 118 | 841 | 3,857 |
| *Fath al-Wadud* (5591) | 3,231 | 66% (33%) | 2% (1%) | 453 | 12 | 19% | 6,471 | 4% | 4,601 | 63 | 610 | 0 |
| *al-Dibaj* (1474) | 165 | 40% (19%) | 3% (0%) | 8 | 0 | 55% | 1,328 | 18% | 1,244 | 107 | 2,542 | 2,462 |

Copy numbers are the dataset's book ids. Every copy is in `hadith-commentaries-placement.md`.

### What this shows

- **Placing works.** A quoted phrase is found in its hadith 4 to 30 times as often as around an
  unrelated hadith: in the Fath 52% against 6%, and for phrases of 3 words or more 34% against
  2%. Split by where the phrase lands:
  - **on the hadith being explained** it is reliable everywhere: the Fath 14,463 against a control
    of 394, *al-Minhaj* 4,871 against 175, *Tuhfat al-Ahwadhi* 6,730 against 1,483;
  - **on a neighbouring hadith** it is weaker: about a quarter could be chance in the Fath (8,975
    against 2,472) and *al-Minhaj* (1,956 against 521). In ***Tuhfat al-Ahwadhi*** they are chance
    (3,576 against 3,851): Tirmidhi's hadith are short and their chains repeat. Its 882 hadith
    reached only through a neighbour count as nothing until a stricter test (for example 4 words
    or more, or the matn only) does better than its control.
  The report has these per copy ("On a neighbour"). A phrase placed on a neighbour is a weaker
  claim than one on the hadith itself; how it is marked is decided with the markup samples.
- **Fath al-Bari explains every hadith** it prints. 5,379 hadith have a phrase placed on them,
  1,995 more are printed with no phrase of their own (Ibn Hajar explains a repeated hadith where
  it first occurs; whether these are the repeats is not yet checked), and 6 have nothing. 6,311 comments are on a chapter heading.
- ***al-Minhaj* passes over 1,765 of Muslim's 6,355 hadith.** 3,229 have a phrase placed on them
  and 1,361 are named by a number with no phrase. Of the 1,765 with nothing, 393 share an Abd
  al-Baqi number with a hadith that is explained (they are further chains of it), 569 have no Abd
  al-Baqi number in our data, and 803 are under numbers the Minhaj does not explain at all.
- ***Awn al-Ma'bud*** places phrases on 4,632 of Abu Dawud's 5,274 hadith; 500 have nothing.
  It quotes in brackets (18,941 placed) far more than after "qawluhu".
- ***Tuhfat al-Ahwadhi*** places phrases on 2,298 of Tirmidhi's 3,937 while explaining them; 744
  have nothing, and 882 more are reached only by neighbour placements that are no better than chance.
- **The Nasa'i glosses are selective,** as glosses are: al-Suyuti places phrases on 869 hadith and
  al-Sindi on 2,245 (most of them from the comment under a neighbour's number). Together they
  leave 3,047 of 5,757 with nothing.
- **Al-Sindi on Ibn Majah** places phrases on 4,320 of 4,341 and leaves none with nothing.
- **The Muwatta:** al-Zurqani weaves the whole text in brackets and places phrases on 1,824 of
  1,826. *Al-Istidhkar* places phrases on 725; for 956 more it prints the hadith and then
  discusses it by topic, without quoting; 145 have nothing. *Al-Tamhid* is by Malik's teachers
  and reaches half.
- **Isnad:** the Fath's placed words are 21% in the isnad. Qadi Iyad's *Ikmal* is 67%: it is
  largely about narrators and chains.

## Shortlist to import (2026-12-19)

`data/overrides/hadith_commentary_shortlist.csv` lists one copy per work, with its edition id
(`<work>-<publisher>-<first year AH>`) and its print as the card gives it. Tier 1 is one work
per collection (two for al-Nasa'i), most revered first, as in "Ranking and recommendation";
tier 2 the second voices. Nothing is imported until the user has settled the markup and the
schema.

| Rank | Work | Copy (Shamela) | Edition id | Why this copy |
|---:|---|---|---|---|
| 1 | *Fath al-Bari* | 1455 (1673) | `fathalbari-salafiyya-1380` | The only copy with the hadith text, vowels and the print's pages; the OpenITI copies lack the hadith |
| 2 | *al-Minhaj* | 1473 (1711) | `minhaj-ihya-1392` | Vowelled; the OpenITI copies are the same text without vowels |
| 3 | *al-Istidhkar* | 1478 (1722) | `istidhkar-ilmiyya-1421` | The only edition; see the note on al-Zurqani below |
| 4 | *Awn al-Ma'bud* | 1948 (5760) | `awnalmabud-ilmiyya-1415` | Vowelled; with Ibn al-Qayyim's *Hashiya* |
| 5 | *Tuhfat al-Ahwadhi* | 5801 (21662) | `tuhfa-ilmiyya` | Vowelled. The bracketed numbers are Shamela's; neighbour placements need a stricter test |
| 6 | al-Suyuti on al-Nasa'i | 340 (360) | `suyutinasai-matbuat-1406` | Our print of the Sunan |
| 7 | al-Sindi on al-Nasa'i | 503 (522) | `sindinasai-matbuat-1406` | Our print of the Sunan |
| 8 | al-Sindi on Ibn Majah | 3538 (9810) | `sindiibnmajah-jil` | Vowelled; reaches every hadith |
| 9-24 | Second voices | | | *Umdat al-Qari*, *Irshad al-Sari* (Bulaq), *al-Tawdih*, *Ikmal*, *al-Mufhim*, al-Zurqani, *al-Muntaqa*, *al-Tamhid* (Moroccan Awqaf), Ibn Rajab, Ibn Battal, *al-Kawakib*, Ibn Raslan, *Badhl al-Majhud*, *Ma'alim al-Sunan*, *Fath al-Wadud*, *al-Dibaj*: the CSV has each print and caution |

**Choices between editions:**

- *Irshad al-Sari*: the Bulaq copy (5830), the classical print. Its Ilmiyya copy (5831) is the
  same text under another card; the Ata'at al-Ilm edition (5822) is a different text that
  prints only a quarter of the hadith. In the Bulaq copy the Sahih's text and numbers are
  Shamela's, not the print's: store them as Shamela's.
- *al-Tamhid*: the Moroccan Awqaf edition (1477), vowelled. Bashshar Awwad's edition (al-Furqan,
  2017; copy 222) is the other choice.
- Shamela 4 rather than OpenITI throughout: the same digitisations, plus the vowels, the print's
  pages and the editors' footnotes kept apart.

**For the user to decide:**

- **The Muwatta's first work.** *Al-Istidhkar* is first by standing, but al-Zurqani fits our text
  far better: it places phrases on 1,824 of 1,826 hadith against 725, and its Muwatta text
  differs from ours in 1% of words against 16%. Swapping ranks 3 and 14 would put it first.
- **Not shortlisted:** works that cover a few hundred hadith or fewer (the Sahihayn works, al-Isbahani,
  Ibn Malik's *Shawahid*, the short Muwatta works, Mughultay, al-Busiri, *al-Nafh al-Shadhi*,
  *Qut al-Mughtadhi*), unfinished works other than Ibn Rajab (*al-Manhal*, al-Ayni on Abu Dawud),
  later glosses that repeat the leading works (*al-Lami' al-Sabih*, *al-Kawthar al-Jari*,
  *Minhat al-Bari*, al-Suyuti's *Tawshih*, al-Saharanpuri, al-Sindi on Tirmidhi), and *Fayd
  al-Bari* (al-Kashmiri's lectures, written up by a student who lived later). Any of them can be
  added: every copy is downloaded and placed.

## Each record linked to our hadith (2026-12-19)

The user's rule (2026-12-19): the commentary's text of a hadith may differ from ours, as long as
the numbering is consistent and there is assurance that the commentary is about the same hadith.
Both texts are shown, for now, so the user can verify them against the prints. Works with no
numbering of ours are linked by text, and numbers with nothing quoted between confirmed records are
linked too; the user verifies all of them.

`code/pipeline/hc_link.py` (count-only, after `hc_check.py`; about 3 minutes for the 24 shortlisted
copies) writes:

- `output/hadith_commentaries/links/<copy>.csv`: one row per record, with Shamela's `page_id`, the
  print's volume and page (for checking against the print), the number as printed, our keys, the
  outcome and its evidence (share of the hadith's 5-word sequences in the record, phrases found in
  it, and the best other hadith with its share and phrases). No text.
- `output/reports/hadith-commentaries-links.{md,json}`: the counts for each copy.

### How

- **Records start at the copy's numbers,** in the numbering `hc_check.py` confirmed for it (the
  longest in-order run). An Abd al-Baqi number for Muslim names the group of our hadith nearest
  the previous record.
- **The print's layout:** where the print sets a hadith's text just before its number, the record
  starts at the text (the Fath 161 times; Ibn Raslan, *Badhl* and *Fath al-Wadud* put most numbers
  after the text). A hadith printed in full that no number reaches starts a record of its own
  (linked *by text*). Text right after a number, before that number's own hadith, counts against
  the number.
- **Evidence in each record:** the share of the hadith's 5-word sequences found in it (0.5 or more:
  printed), and the quoted phrases found in it (`hc_place.py`'s lookup). The text *agrees* when the
  hadith is printed, or when at least 2 phrases are found in it, one of 3 words or more.
- **Outcomes:** *number and text*; *between confirmed* (the number alone, the records before and
  after it number and text); *number only*; *by text* (no number of ours); *conflict* (the number
  names one hadith, the record's text is another's); *weak* (a printed hadith whose record holds
  too little of it).
- **Control:** each record is tested against the hadith 37 places later. The printed-text test
  agrees by chance in 0.2% of records or fewer in every copy. The phrase test is weaker where the
  hadith are short and formulaic: *Tuhfat al-Ahwadhi* 10.1%, al-Zurqani 8.0%, *Irshad* 5.0%,
  *al-Muntaqa* 4.5%, Ibn Raslan 3.7%, *Badhl* 2.4%, all others 1.1% or less. Al-Zurqani and
  *Irshad* rest on the printed text (1,778 and 7,317 records); *Tuhfa* rests on phrases (2,126
  records), always together with its number.

### Results for the first tier, and al-Zurqani

| Work | Records | Number and text | Between confirmed | Number only | By text | Conflict | Weak | Hadith linked | Unlinked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| *Fath al-Bari* | 7,361 | 7,173 | 9 | 0 | 160 | 4 | 15 | 7,342 of 7,380 | 19 |
| *al-Minhaj* | 2,180 | 952 | 215 | 802 | 82 | 64 | 65 | 3,875 of 6,355 | 2,315 |
| *al-Istidhkar* | 1,648 | | | | 1,425 | 0 | 223 | 1,425 of 1,826 | 178 |
| *Awn al-Ma'bud* | 4,213 | 2,884 | 518 | 680 | 9 | 105 | 17 | 4,091 of 5,274 | 1,061 |
| *Tuhfat al-Ahwadhi* | 2,327 | 2,112 | 104 | 20 | 22 | 53 | 16 | 2,258 of 3,937 | 1,610 |
| al-Suyuti on al-Nasa'i | 922 | 50 | 3 | 867 | 0 | 2 | 0 | 920 of 5,757 | 4,835 |
| al-Sindi on al-Nasa'i | 2,168 | 92 | 1 | 2,054 | 0 | 21 | 0 | 2,147 of 5,757 | 3,589 |
| al-Sindi on Ibn Majah | 4,340 | 4,312 | 27 | 0 | 1 | 0 | 0 | 4,340 of 4,341 | 1 |
| al-Zurqani | 1,810 | | | | 1,801 | 0 | 9 | 1,801 of 1,826 | 16 |

Hadith counts give each hadith its best record; a record on an Abd al-Baqi number counts every
hadith of its group. Every shortlisted copy is in `hadith-commentaries-links.md`.

**What this shows:**

- **The Fath and al-Sindi on Ibn Majah link almost completely,** nearly all by number and printed
  text together. The Fath's 4 conflicts are real differences of order for the user to look at in
  the print: numbers 3633 and 3634 (vol. 6, p. 629) carry each other's text; 7558 (vol. 13, p. 528) holds
  all of 7557's text and a third of its own; 4291 (vol. 8, p. 18) holds a fifth of its own text
  and quotes phrases of 4290.
- **The glosses without the hadith text link mostly by number alone.** Al-Suyuti and al-Sindi on
  al-Nasa'i quote too little to confirm a record (867 and 2,054 *number only*). They are printed
  with the Sunan in our own print of it, so their numbers are the print's; the user's verification
  is the check.
- ***al-Minhaj*, *Awn* and *Tuhfa*** link 61%, 78% and 57% of the hadith. The rest are the hadith
  they pass over or explain under a neighbour's number, as the placement found. Their conflicts (64,
  105 and 53 records) are listed in their CSVs, to verify first.
- **The Muwatta:** al-Zurqani links 1,801 of 1,826 by its printed text; *al-Istidhkar* 1,425.
- **In the second tier,** *Badhl al-Majhud* has 500 conflicts, not yet looked at. To do before it
  is imported.

## In short

- **Import first:** Ibn Hajar's *Fath al-Bari* (Bukhari), then al-Nawawi's
  *al-Minhaj* (Muslim).
- **Source:** the current Shamela (version 4) text, with the older OpenITI copy
  of the same book as the check and as the source of some comment numbers.
- **Matching works.** 68% of the Fath's comments open with a phrase that is
  found at exactly one place in our text of that hadith. The same test against
  an unrelated hadith gives 3%.
- **Storage:** one complete record per hadith in `data/text/`, copied into a table
  `hadith_commentary`, in a database file of its own (see "Storage").

## Digital sources

| Source | What it has | Vowels | Use |
|---|---|---|---|
| Shamela 4 (shamela.ws) | 265 titles on its hadith commentary shelf, each with a card naming the print; page numbers follow the print | Most of the leading works, see below | **Text** |
| [AuthenticIlm/Shamela4_Full_DB](https://huggingface.co/datasets/AuthenticIlm/Shamela4_Full_DB) (Hugging Face) | Shamela 4 extracted on 2026-04-26: one JSON line per page, editors' footnotes in a separate field, table of contents | As Shamela | **The way to get it** |
| [OpenITI](https://github.com/OpenITI) | Every work on the candidate list except *Aridat al-Ahwadhi*; mostly older Shamela digitisations | None (0.000 marks per letter in all 38 copies) | **Check,** and comment numbers |
| OpenITI, al-Jami' al-Kabir copies (JK) | The Fath and others | None | Not used: the Fath's numbers there are not ours (0% agree) |
| Arabic Wikisource, ketabonline.com | Some of the works | Not measured | Not needed |

- **Hugging Face equals the site:** two pages of the Fath compared word for
  word, vowels included, were identical. Phase 2 compares a larger sample.
- **Page order:** `page_id` is the print order. `sequence_num` is not (the
  Fath's pages come out of order with it).
- **The same text as OpenITI.** The Fath's volumes 1-13 and its introduction:
  11 gaps of 20 words or more in 3.5 million words. Word counts of *al-Minhaj*,
  *Awn al-Ma'bud*, *Tuhfat al-Ahwadhi* and al-Sindi agree to 99.2-99.9%.
- **No copy of *Aridat al-Ahwadhi*** (Ibn al-Arabi on Tirmidhi) was found in
  OpenITI or on the Shamela shelf.

### The vowels are Shamela's, not the print's (likely)

The same digitisations had no vowels in OpenITI's older copies, and the Shamela
cards do not say where the new ones come from. They are probably added by
Shamela, perhaps by machine. A scan of the print would settle it.

They were compared with our own vowels on the phrases found in our text:

| Work | Words compared | Same, or one side only lacks a mark | Ending differs | Differs inside the word |
|---|---:|---:|---:|---:|
| Fath al-Bari | 49,901 | 96.5% | 2.3% | 1.2% |
| al-Minhaj | 24,669 | 96.8% | 1.8% | 1.4% |
| Awn al-Ma'bud | 2,068 | 95.5% | 2.2% | 2.3% |
| Tuhfat al-Ahwadhi | 30,657 | 97.9% | 1.6% | 0.5% |
| al-Sindi, Ibn Majah | 12,202 | 94.9% | 2.8% | 2.2% |

Our two hadith sources differ inside the word in 0.1-0.2%. So the vowels help
reading but are less careful. The commentators' own words could not be checked
this way and may be worse.

## The works

"Shamela" is the number on shamela.ws. "Marks" is vowel marks per letter in
Shamela 4 (a fully vowelled text has about 0.8). "Reach" is how many of our
hadith the copy can be tied to, by its own numbers or by content. "Agree" is the
share of comments whose number is right, among those whose text could be placed
by content (few for the short glosses: 48 for al-Sindi on al-Nasa'i).

### Sahih al-Bukhari (7,380 hadith)

| Work | Author (d. AH) | Print | Shamela | Marks | Numbers and reach |
|---|---|---|---:|---:|---|
| **Fath al-Bari** | Ibn Hajar (852) | al-Salafiyya, Cairo, 1380-90, 13 vols; Abd al-Baqi's numbers | 1673; introduction *Hady al-Sari* 1224 | 0.85 | Ours. 5,009 hadith have a comment of their own; 6,400 are in a chapter that has one |
| Irshad al-Sari | al-Qastallani (923) | Bulaq, 1304-05, 10 vols | 21715 | 0.14 | Ours (97% agree): 7,260. Shamela added the numbers and the Sahih's text |
| Umdat al-Qari | al-Ayni (855) | al-Muniriyya, 25 vols | 5756 | 0.42 | Its own from some point on (41% agree). By content: 6,862 of 7,039 sections |
| al-Tawdih | Ibn al-Mulaqqin (804) | Dar al-Nawadir, 2008, 36 vols | 13252 | 0.20 | Ours (96%): 7,071 |
| al-Kawakib al-Darari | al-Kirmani (786) | Dar Ihya' al-Turath, 1937, 25 vols | 13605 | 0.29 | Its own. By content: 5,779 of 6,967 sections |
| Sharh Ibn Battal | Ibn Battal (449) | al-Rushd, 2003, 10 vols | 10486 | 0.16 | Restart in each chapter. By content: 1,921 of 2,085 sections |
| Fath al-Bari | Ibn Rajab (795) | al-Ghuraba', 1996 | 137 | 0.03 | Ours (95%): 800. He did not finish it |
| A'lam al-Hadith | al-Khattabi (388) | Umm al-Qura, 1988, 4 vols | 16946 | 0.05 | Ours (97%): 1,214. The oldest; comments on selected hadith |

Also on the shelf: al-Birmawi's *al-Lami' al-Sabih* (831; 18103), al-Kurani's
*al-Kawthar al-Jari* (893; 16584). OpenITI has al-Sindi's glosses (1138).

### Sahih Muslim (6,355 hadith, 2,887 of Abd al-Baqi's numbers)

| Work | Author (d. AH) | Print | Shamela | Marks | Numbers and reach |
|---|---|---|---:|---:|---|
| **al-Minhaj** | al-Nawawi (676) | Dar Ihya' al-Turath, 1392, 18 vols | 1711 | 0.75 | Abd al-Baqi's (89% agree): 4,294 hadith; 5,650 in a chapter that has a comment |
| Ikmal al-Mu'lim | Qadi Iyad (544) | Dar al-Wafa', 1998, 8 vols | 122406 | 0.30 | Number within the book. By content: 5,045 of 5,206 sections |
| al-Mufhim | Abu al-Abbas al-Qurtubi (656) | Ibn Kathir, 1996, 7 vols | 132524 | 0.17 | Its own (he explains his abridgement). By content: 2,189 of 2,396 |
| al-Mu'lim | al-Maziri (536) | al-Dar al-Tunisiyya, 1988-91, 3 vols | 13253 | 0.08 | Not measured |
| al-Dibaj | al-Suyuti (911) | Ibn Affan, 1996, 6 vols | 1712 | 0.38 | Abd al-Baqi's (86%): 1,934 numbers; short glosses |

### Sunan Abi Dawud (5,274 hadith)

| Work | Author (d. AH) | Print | Shamela | Marks | Numbers and reach |
|---|---|---|---:|---:|---|
| **Awn al-Ma'bud,** with Ibn al-Qayyim's *Tahdhib* | al-Azimabadi (1329); Ibn al-Qayyim (751) | Dar al-Kutub al-Ilmiyya, 1415, 14 vols | 5760 | 0.77 | Ours (88%): 4,432 |
| Ma'alim al-Sunan | al-Khattabi (388) | al-Ilmiyya, Aleppo, 1932 | 1442 | 0.01 | No numbers; by chapter and content |
| Badhl al-Majhud | al-Saharanpuri (1346) | Nadwi Centre, India, 2006, 14 vols | 14601 | 0.16 | Ours (80%): 5,212 |
| Sharh Ibn Raslan | Ibn Raslan (844) | Dar al-Falah, 2016, 20 vols | 131521 | 0.15 | Ours (97%): 5,118 |
| Fath al-Wadud | al-Sindi (1138) | Lina, 2010, 4 vols | 20591 | 0.51 | Ours (98%): 5,262; short glosses |

Also al-Ayni's unfinished commentary (8540).

### Jami' al-Tirmidhi (3,937 hadith)

| Work | Author (d. AH) | Print | Shamela | Marks | Numbers and reach |
|---|---|---|---:|---:|---|
| **Tuhfat al-Ahwadhi** | al-Mubarakfuri (1353) | Dar al-Kutub al-Ilmiyya, 10 vols | 21662 | 0.78 | Ours (92%): 2,394. Shamela added the numbers in brackets |
| Aridat al-Ahwadhi | Ibn al-Arabi (543) | several prints | none | | No text found |
| al-Nafh al-Shadhi | Ibn Sayyid al-Nas (734) | al-Asima, 1409, 2 vols | 7488 | 0.03 | Unfinished; editor's notes are three times its length |
| Sindi's glosses; al-Suyuti's *Qut al-Mughtadhi* | 1138; 911 | 2021; thesis, 1424 | 1337; 7562 | 0.63; 0.08 | Short glosses |

### Sunan al-Nasa'i (5,757), Sunan Ibn Majah (4,341)

| Work | Author (d. AH) | Print | Shamela | Marks | Numbers and reach |
|---|---|---|---:|---:|---|
| **al-Sindi on al-Nasa'i** | al-Sindi (1138) | Aleppo, 1986, 8 vols (our print) | 522 | 0.40 | Ours (81%): 2,178; short glosses |
| **al-Suyuti on al-Nasa'i** | al-Suyuti (911) | the same volumes | 360 | 0.80 | Ours (94%): 939; short glosses |
| **al-Sindi on Ibn Majah** | al-Sindi (1138) | Dar al-Jil | 9810 | 0.85 | Ours (94%): 4,339 printed with their number |
| al-I'lam | Mughultay (762) | Ibn Abbas, 2007, 5 vols | 1158 | 0.01 | Unfinished; numbers restart in each volume |
| Misbah al-Zujaja and two others | al-Suyuti (911) and others | Karachi | 791 | 0.36 | Ours (70%): 2,056 |

### Muwatta Malik (1,826 hadith)

No copy's numbers are ours (Abd al-Baqi's start again in each kitab), so all of
these are matched by content.

| Work | Author (d. AH) | Print | Shamela | Marks | Hadith found, and in our order |
|---|---|---|---:|---:|---|
| **al-Istidhkar** | Ibn Abd al-Barr (463) | Dar al-Kutub al-Ilmiyya, 2000, 9 vols | 1722 | 0.80 | 1,738; 96% |
| al-Tamhid | Ibn Abd al-Barr (463) | Morocco, 1387, 24 vols; also al-Furqan, 2017 | 1719; 236 | 0.82; 0.28 | 1,076; 53%: arranged by Malik's teachers, not by chapter |
| al-Muntaqa | al-Baji (474) | al-Sa'ada, 1332, 7 vols | 6684 | 0.84 | 1,803; 96% |
| Sharh al-Zurqani | al-Zurqani (1122) | al-Thaqafa al-Diniyya, 2003, 4 vols | 551 | 0.84 | 1,815; 100% |
| al-Masalik; al-Qabas | Ibn al-Arabi (543) | al-Gharb, 2007; 1992 | 123665; 122401 | 0.22; 0.08 | 753, 88%; 225, 74% |
| Tanwir al-Hawalik | al-Suyuti (911) | al-Tijariyya, 1969 | 5757 | 0.39 | 424; 98% |

### Public domain

Every author above died in 1353 AH (about 1935) or earlier. Modern editors' footnotes
are a separate field in the Shamela 4 copy, and are not imported. Left out as modern
works: *Fayd al-Bari* (al-Kashmiri's lectures, 1353, written up by a student
who lived later), al-Shinqiti on al-Nasa'i (1405) and al-Harari on Ibn
Majah (1441).

## How the commentaries are laid out

| Work | How it quotes | Comments | Length (words) |
|---|---|---:|---|
| Fath al-Bari | "qawluhu" ("his words"), then the phrase, with no mark where it ends | 31,729 | median 35; 10% over 184; longest 3,527 |
| al-Minhaj | "qawluhu", the phrase often in brackets | 9,581 | median 42; longest 2,435 |
| Tuhfat al-Ahwadhi | "qawluhu" and brackets | 9,137 | median 50; longest 1,793 |
| al-Sindi on Ibn Majah | "qawluhu" and quotation marks | 9,733 | median 42; longest 1,176 |
| Awn al-Ma'bud | brackets: 25,373 phrases, 88% in the hadith | | |
| Irshad al-Sari | the whole hadith woven into the comment, in brackets: 132,985 phrases, 91% in the hadith | | |
| al-Istidhkar, al-Tamhid, al-Muntaqa | the hadith in full, then a discussion by topic | | |

The counts are for the comments under a numbered hadith, cut at each "qawluhu".

**Where the opening phrase is found in our text of the hadith** (letters only;
"control" is the same test on an unrelated hadith):

| Work | One place | Several places | Not found | No phrase | Control |
|---|---:|---:|---:|---:|---:|
| Fath al-Bari | 68% | 7% | 23% | 2% | 3% |
| al-Minhaj | 52% | 7% | 32% | 10% | 3% |
| Tuhfat al-Ahwadhi | 73% | 7% | 19% | 1% | 18% |
| al-Sindi on Ibn Majah | 48% | 2% | 5% | 45% | 1% |

- **Order:** the Fath's placed phrases follow the hadith's own order 96% of the
  time (*al-Minhaj* 86%), which helps choose among several places.
- **Isnad:** 22% of the Fath's placed phrases are in the isnad, 78% in the matn
  (*al-Minhaj* 19% and 80%). So both comment on narrators at the narrator's name.
- **Chapter headings (tarajim):** the Fath has 3,434 "bab" headings; 92% match our
  chapter titles. *Al-Minhaj*: 1,002, 80%. *Tuhfa*: 1,778, 91%. *Awn*: 1,836,
  87%. Al-Sindi on Ibn Majah: 1,535, 93%.
- **Outside the numbered hadith:** 32% of the Fath's words and 26% of *al-Minhaj*'s
  come under a chapter or book heading, before the first numbered comment.
- **Order in a chapter:** the Fath prints the heading, then the chapter's hadith,
  then its comment on the heading, then the phrases (3,486 of 3,915 chapters). Hadith with no number of their own in the comments are
  explained inside their neighbour's.
- **Digressions** carry no mark. They stay inside their record (57 of the Fath's comments are
  over 1,000 words); marking them would be markup, decided later.

## Ranking and recommendation

By standing, one work for each collection first. The choice of works agrees
with [IslamQA 153726](https://islamqa.info/ar/answers/153726), which lists
commentaries on the nine books (it ranks none, and names none for the Muwatta).
The order is my judgement and the user's to change.

1. ***Fath al-Bari*** (Bukhari). Widely held to be the definitive hadith commentary:
   asked to write his own on Bukhari, al-Shawkani said none was needed after it
   ([Wikipedia](https://en.wikipedia.org/wiki/Fath_al-Bari)).
2. ***Al-Minhaj*** (Muslim). The standard commentary on Muslim, and short.
3. *Al-Istidhkar* (Muwatta), then *al-Tamhid*. The same author; *al-Istidhkar*
   follows the Muwatta's own order.
4. *Awn al-Ma'bud* with Ibn al-Qayyim's *Tahdhib* (Abu Dawud), then *Ma'alim al-Sunan*.
5. *Tuhfat al-Ahwadhi* (Tirmidhi).
6. Al-Suyuti and al-Sindi (Nasa'i), al-Sindi (Ibn Majah).
7. Second voices: *Umdat al-Qari*, *Irshad al-Sari*, *Ikmal al-Mu'lim*, *al-Mufhim*,
   al-Zurqani, *al-Muntaqa*, Ibn Rajab.

**First two: *Fath al-Bari* and *al-Minhaj*.** They have the highest standing, cover
the two Sahihs, use our numbers, are vowelled, and quote in the same way, so
one parser serves both.

## Storage: one complete record per hadith (decided by the user 2026-12-19)

The user's decision (2026-12-19): **the record in `data/text/` is the complete record.** A
commentary is not cut into pieces kept as rows (`seq`, `parent_seq`, kinds such as question or
digression) and joined back together; what is inside a record (the hadith as printed, a quoted
phrase, a word explained) is marked up in its text. The proposal of 2026-12-16 here (pieces,
`parent_seq`, `anchor_by` per piece, a proof that joined pieces give each page back, the printed
hadith hidden) is withdrawn.

**A record** is everything the commentary says about one thing, in the print's words and order:

- one hadith: the hadith as the commentary prints it, then the comment on it;
- one chapter heading, one book (kitab), or the work's opening.

It runs from where the print starts on that thing to where it starts on the next. The linking
("Each record linked") finds those places. Where the print interleaves (the Fath often prints a
hadith, then its comment on the chapter heading, then the hadith's comment), the comment on the
heading is the chapter's record; how such a record is cut is shown to the user with samples first.

**Files** go in `data/text/hadith/<edition>/vol-NN.md`, one per printed volume (changed from one
per book in the Fath trial: the volume is in the source, a book is not), and `vol-NN-editor.md`
for the editor's footnotes, under git like the translations (each file about 5 MB). Headings are
the keys (the trial's, 2026-12-19):

| Heading | Record |
|---|---|
| `## 52` | the hadith record that starts at the copy's number 52 |
| `## 1541-1542` | consecutive numbers that start on one line of the print: one record |
| `## text:5` | a hadith the copy prints without a number of ours, found by its text |
| `## head:6:12` | one of the copy's own headings (its title tag) on vol. 6 p. 12, up to the next record; `-2`, `-3` when a page has several |
| `## vol:7` | a volume's opening, up to its first record |
| `## editor:6:12` | the editor's footnotes of vol. 6 p. 12 |

The links (our hadith, how linked, the print's volume and page) are in `links.csv` beside them.

- **The number the copy prints** stays in its text; the heading is our key, and the link says how
  the two were matched.
- **Only what the source holds** (the user, 2026-12-19: "If it's not in the source, we don't have
  it"). The Shamela copies mark only their headings, so there is no markup for the printed hadith,
  its isnad and matn, or quoted phrases; none is guessed. Added: a page marker `<page n="V:P"/>`
  where each page starts (the source gives volume and page), and the record headings. With them
  removed the records give back the copy's text character for character.
- **The editors' footnotes** are imported (the user, 2026-12-19), as `editor:` records: the page's
  footnotes as Shamela gives them; the body keeps its markers.
- **Vowels** are stored as Shamela has them; a display setting hides them.

### Tables

> **Built 2026-12-21** by `hc_db.py`, with the key the user chose (`fath-al-bari:salafiyya-1380:52`),
> each record's first and last printed page (for citations), a link table that puts a conflict under
> both hadith, and the editor's notes in a table of their own. The tables as built, and what the app
> needs to show them, are in `hadith-commentary-import-log.md`. The proposal below is kept as it was
> approved.
>
> **Also 2026-12-21:** each heading is linked to our book or chapter (`hc_chapters.py`, written to
> `chapters.csv` beside the text). The user's rule: links and markup live in `data/text/`, and the
> database can be dropped and rebuilt from it with no other processing.

```
hadith_commentary (
  edition_id      TEXT  -- 'fathalbari-salafiyya-1380' (an edition of kind commentary)
  collection      TEXT
  place           TEXT  -- the heading: '52', '120-123', 'bab:12', 'kitab:3', 'intro'
  hadith_key      TEXT  -- a hadith record: the hadith ('bukhari:52'), or the first of several
  last_hadith_key TEXT  -- the last, when one record is about several; else NULL
  number          TEXT  -- the number the copy prints, as printed; NULL if none
  linked_by       TEXT  -- number_text | number_neighbours | number | text ("Each record linked")
  text            TEXT  -- the whole record, with its markup
  PRIMARY KEY (edition_id, collection, place))
INDEX (hadith_key, edition_id)
```

One row per record; nothing is joined to make a record. `quran_commentary` is the same: its
`parent_seq` and `kind` were dropped on 2026-12-19 (the user's yes); its 17,696 rows are
translators' notes, one complete record each.

### Verification: `hadith_verification`

`verification` is keyed by surah, ayah and note, as the user asked. Hadith records are keyed by
collection and place, so one table for both would leave half its key empty on every row. The
user's answer (2026-12-19): a separate table if one would be overloaded. So the hadith side gets
its own, of the same shape:

```
hadith_verification (edition_id, collection, place, print, verifier, verified_at)
```

It serves the hadith commentaries and the hadith translations, which have no verification today.
`data/text/verified.csv` keeps one row per check, as now; `14_text.py` writes a hadith edition's
rows to this table. **Verifying a commentary record also checks its link:** the user compares the
record's number and printed hadith with the print, and our hadith shown beside it.

### Size

The Fath is 61.5 MB of text (17.2 MB compressed page by page), *al-Minhaj* 11.5
(3.8). Fourteen leading works together are about 294 MB (92). `hadith.sqlite` is 189 MB
today. So the commentaries get their own file, `commentary.sqlite`, with its own
hash: adding a work does not make the phone copy the other databases again.
Compression is decided on the phone's measurements in phase 2.

## In the app

- **Hadith screen:** under the translations, a Commentary section with one row for each work.
  Opening it shows, for now, both texts, so the user can check them against the prints (the
  user's comment in the Doc: the commentary's hadith folded, behind a setting):
  - our hadith, as on the screen now;
  - **"As printed in [edition]",** folded: the record's own text of the hadith, in full, with the words
    that differ from ours marked (computed on screen; the stored text is untouched). Where our
    copy does not print the hadith (*Minhaj*, *Awn*, *Tuhfa*, the Nasa'i glosses), the phrases
    the commentator quotes, at their places in our text. *Irshad al-Sari*'s text is labelled as
    Shamela's;
  - **the link:** "No. 52 in the print: number and text agree", "number; the records before and
    after agree", "number only", or "by text: the print has no number of ours";
  - the commentary, with the quoted phrases in bold (from the markup).
- **Word screen:** for a hadith word, the comments whose quoted phrase includes it.
- **No markers in the hadith.** In hadith with a Fath comment, 21% of the words are explained, too
  many for raised numbers like the Quran notes'.
- **Settings:** which commentaries to show, as for translations; "Turn on diacritics (provided by
  Shamela)"; "Show the hadith from the commentary as well" (the user's wording, 2026-12-19).

## Phase 2 (after the user's go-ahead to import)

1. (Done for the Fath, 2026-12-21, *al-Minhaj*, Ibn Raslan, al-Sindi on Ibn Majah, al-Zurqani, *Tuhfat al-Ahwadhi* and the two Nasa'i glosses, 2026-12-22: `data/text/hadith-commentary/<book>/<edition>/`.)
   Cut each shortlisted copy into records at the linked places; write
   `data/text/hadith/<edition>/`; prove that each record, its markup removed, equals the copy's text
   (pages in `page_id` order). Samples of the cuts to the user first.
2. ~~Markup of the printed hadith and the quoted phrases~~: none, the sources do not mark them
   (the user, 2026-12-19). The app can still find the quoted phrases on screen, as `hc_place.py` does.
3. ~~`14_text.py`~~ `hc_db.py` (done for the Fath, 2026-12-21, *al-Minhaj*, Ibn Raslan, al-Sindi on Ibn Majah, al-Zurqani, *Tuhfat al-Ahwadhi* and the two Nasa'i glosses, 2026-12-22): read the hadith files, write
   `hadith_commentary` and `hadith_verification`. `app_bundle.py`: the commentaries in their own
   database file (size decided on the phone), when the screens are built.
4. The Hadith screen and the Word screen, tests, the gate, the phone.

## Trial import: *Fath al-Bari* (2026-12-19)

> **Imported 2026-12-21** into `data/text/hadith-commentary/fath-al-bari/salafiyya-1380/` (byte for
> byte this trial) and the database. Every step since is in `hadith-commentary-import-log.md`.

`hc_import.py --copy shamela4-1455` writes `output/hadith_commentaries/text/fathalbari-salafiyya-1380/`
(not `data/text/` until the user's yes) and `output/reports/hc_import-fathalbari-salafiyya-1380.md`.

- **The source:** 7,996 pages; 488 are empty: the whole introduction volume (*Hady al-Sari*) has no
  text in this copy. 13 volumes with text; 4,137 heading tags; 505 pages of editor's footnotes
  (575 markers in the text); 2 pictures (embedded JPEG, kept); 2 literal `<ToRem>` (as HTML
  entities, kept: likely a Shamela left-over, listed for the user).
- **Added:** 7,508 page markers, the record headings; Shamela's CR written as LF (73,470).
- **Records:** 11,423: 7,355 hadith (number and text 7,167; number between confirmed 9; text only
  160; weak 15; conflict 4), 4,057 headings, 11 volume openings; 505 editor records.
- **Cuts are at line starts.** Two record starts on one line are one record: 80 heading tags wrap a
  hadith's number line (78) or share a line (2), and 6 pairs of consecutive numbers start on one
  line (`1541-1542` and five more).
- **Proof:** the records without the markers give back every page's text in order, character for
  character; the editor records give back every page's footnotes; each file reads and writes back
  to the same bytes.
- **The number as printed** is kept in `links.csv`: the Fath prints Arabic-Indic digits.
- **Conflicts:** 3633 and 3634 (6:629), 4291 (8:18), 7558 (13:528).

## Questions for the user

Answered 2026-12-19:

- **Go-ahead to import** (later the same day): `hadith_commentary` as above is approved. Show
  conflicting records in the app, labelled as conflicts, so the user can decide on them while
  studying.
- **Markup: only what the source holds** (the user's answer): "If it's not in the source, we don't
  have it." No isnad/matn or printed-hadith markup is guessed; the Shamela copies mark only
  headings. **Editors' notes are imported,** recorded as the editor's. **Page numbers** come in
  (the source has them). Start with a trial of the Fath, then discuss before the next phase.
- **The hadith printed inside a commentary:** stored, and shown beside ours for now (not hidden).
- **Records:** one complete record per hadith; markup inside it, no pieces, no `parent_seq`.
- **Works with no numbering of ours** (the Muwatta works): linked by their printed text; the user
  verifies.
- **A number with nothing quoted, between confirmed records:** linked; the user verifies.
- **Verification:** a separate table if one would be overloaded: `hadith_verification`.
- (2026-12-18) **Shamela's vowels:** stored, and a setting hides them.

Open:

1. The Muwatta's first work: *al-Istidhkar* (standing) or al-Zurqani (fit); see "Shortlist".
2. The go-ahead to import, starting with the cuts and markup samples of phase 2.
3. ~~`quran_commentary`'s unused `parent_seq` and `kind`~~: dropped 2026-12-19 (the user's yes).
