# Arabic hadith commentaries (shuruh): sources and plan (2026-12-16)

**Status:** phase 1, proposed, waiting for the user's review in the Claude Doc
https://claude.ai/artifact/15FeAevRNsPX8kMHcPEsE8. Nothing is imported or built. The Doc has the plan in the user's
terms and the questions; this file adds the measurements and the technical
design. If the two differ, the Doc and the user's comments win.

All figures were counted on 2026-12-16 with count-only scripts, on copies in a
temporary folder. Nothing was added to `data/raw/`.

## In short

- **Import first:** Ibn Hajar's *Fath al-Bari* (Bukhari), then al-Nawawi's
  *al-Minhaj* (Muslim).
- **Source:** the current Shamela (version 4) text, with the older OpenITI copy
  of the same book as the check and as the source of some comment numbers.
- **Matching works.** 68% of the Fath's comments open with a phrase that is
  found at exactly one place in our text of that hadith. The same test against
  an unrelated hadith gives 3%.
- **Storage:** a table `hadith_commentary` with the design of `commentary`,
  in a database file of its own.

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
- **Digressions** carry no mark. The long pieces (57 in the Fath over 1,000
  words) are where most of them will be. Marking them is later curation.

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

## Storage (proposal)

`edition` and `edition_name` already have the kind `commentary`; each work is one
edition. The comments go in a new table, with the columns of `commentary` where
they mean the same:

```
hadith_commentary (edition_id, seq, parent_seq, kind, note_no,
                   hadith_key, last_hadith_key, first_position, last_position,
                   collection, book_no, chapter_no,
                   anchor_by, phrase_end, text, vol, page)
                   PK (edition_id, seq)
                   INDEX (hadith_key, edition_id), (collection, chapter_no)
```

This is the table the reviewed-edits plan needs for the user's own hadith notes
(`reviewed-edits.md`, phase 4), with more columns. Whichever is built first
creates it; the other uses it.

| Column | Meaning |
|---|---|
| `seq`, `parent_seq` | As in `commentary`: the author's order, and nesting |
| `kind` | `commentary`'s kinds, plus `hadith_text`: the hadith as the commentary prints it |
| `hadith_key`, `last_hadith_key` | The hadith; `last_hadith_key` only for a range |
| `first_position`, `last_position` | The words (`hadith_word.position`); empty for the hadith as a whole |
| `collection`, `book_no`, `chapter_no` | Set for a comment on a book or chapter heading |
| `anchor_by` | How the place was found: `number`, `phrase`, `order` (several places, chosen by order), `content`, `hand` |
| `phrase_end` | How many characters at the start of `text` are "qawluhu" and the phrase, so the app can set them in bold without changing the text |
| `vol`, `page` | The print's page, for citing |

### What each piece is anchored to

| Piece | Anchor |
|---|---|
| Phrase found at one place | Those words |
| Phrase found at several places | The next one in reading order, `anchor_by = 'order'`; if none follows, the hadith |
| Phrase not found, or no phrase | The hadith as a whole |
| On a narrator, quoted by name | The name, in the isnad |
| On a chapter heading | The chapter |
| A book's introduction | The book |
| On several hadith together | The range of hadith |
| Digression, question, side point | None: it belongs to its parent |
| Introduction to the work (*Hady al-Sari*) | None, at the top level |

Example, a chapter of the Fath:

| seq | parent | Anchor | kind |
|---|---|---|---|
| 1 | none | hadith 8 | hadith_text (hidden) |
| 2 | none | chapter | explanation of the heading |
| 3 | none | hadith 8 | explanation |
| 4 | 3 | hadith 8, words 5-7 | explanation of a phrase in the isnad |
| 5 | 3 | hadith 8, words 14-16 | explanation of a phrase in the matn |
| 6 | 5 | none | digression |

### The text stays the source's

- **Proof:** for every page, the pieces joined in order must equal the source's
  text, character for character. The script stops if they do not.
- **Nothing is dropped.** The hadith text printed inside the Fath (7,163 paragraphs,
  415,480 words, 11% of the copy) is stored and hidden, because our own text is already
  on the screen. Numbers and text added by Shamela are stored too, and recorded
  as not the print's.
- **Not imported:** modern editors' footnotes (10,997 words in the Fath). They are not
  the author's text.
- **Hand corrections** of anchors go in
  `data/overrides/hadith_commentary_anchors.csv`. They never touch the text.

### Size

The Fath is 61.5 MB of text (17.2 MB compressed page by page), *al-Minhaj* 11.5
(3.8). Fourteen leading works together are about 294 MB (92). `hadith.sqlite` is 189 MB
today. So the commentaries get their own file, `commentary.sqlite`, with its own
hash: adding a work does not make the phone copy the other databases again.
Compression is decided on the phone's measurements in phase 2.

## In the app

- **Hadith screen:** under the translations, a Commentary section with one row
  for each work. It opens the comments in the author's order: the chapter's
  first, then the hadith's, each phrase in bold.
- **Word screen:** for a hadith word, the comments whose words include it, in
  full if short and folded if long.
- **No markers in the hadith.** In hadith with a Fath comment, 21% of the words are
  explained, too many for raised numbers like the Quran notes'.
- **Settings:** which commentaries to show, as for translations.

## Phase 2 (after the go-ahead)

1. Copy the two works from Shamela 4 into `data/raw/hadith/commentaries/`, with
   checksums. Compare a random sample of 50 pages with shamela.ws.
2. `h03_hadith_commentaries.py`: pages in `page_id` order, cut into pieces, anchor.
   The Fath's comment numbers come from OpenITI: 5,032 of its 5,045 comments were placed
   in the Shamela 4 text, 5,024 of them in one unbroken order.
3. Report (counts only): pieces by kind and `anchor_by`, hadith and chapters
   reached, and the joined-text proof. A fixed sample of keys and positions to
   check by hand.
4. `app_bundle.py`, the two screens, tests, gate, phone check.

## Questions for the user

1. Start with *Fath al-Bari* and *al-Minhaj*?
2. Show Shamela's vowels, or hide them?
3. Store the hadith text printed inside the commentary, but hide it?
4. Is the table right, shared with your own hadith notes?
5. Comments in a section under the hadith and on the Word screen, with no marks
   in the hadith itself?
6. Comments whose phrase is not found: show them on the whole hadith, without
   a review by hand first?
