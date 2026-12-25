# Classical Arabic dictionaries: sources (2026-12-19)

**Status (2026-12-21):** Lisan step 1 done: Shamela's copy of the Dar Sadir text, cut into root
entries, is the text in `data/text/dictionaries/lisan-al-arab/dar-sadir-1414/`
(`d01_lisan_import.py`; see "Lisan import" at the end), and the 10 places it lacks text are filled
from JK's typing in a commit of their own (`d02_lisan_fill.py`). Its roots are linked to the Quran's
and hadith's (`d03_lisan_roots.py`, `roots.csv`), the database copies it (`d04_lisan_db.py`) and the
app shows it as a dictionary tab. The user's decisions of
2026-12-20 and 2026-12-21 are recorded there. Public-domain notes are research facts, not
advice. Sent for comments as the
Claude Doc https://claude.ai/artifact/9QwE1QSMJ3NF77pYez315L; if the two differ, the Doc and
the user's comments win.

All figures were counted on 2026-12-19 with count-only scripts (counts, keys, Buckwalter). No
source text was printed. The scripts are scratch tools, not pipeline code; what they measured is
recorded here.

## The user's principle: one print, other copies only to find the words (2026-12-25)

omer-Iqbal, 2026-12-25: "Our digitization in the app must correspond to a printed copy. If it
already does, we don't change that." Other copies and their markup (a colour scan, a typing that
marks the words explained) are used only to identify where each word's explanation is, to mark
the entry and to index and link to it, never to make another copy. They may differ from our print,
word for word, as long as they identify the place. The entries must still rest on a print made by
people, not on guesses (the user, the same day).

**Checked the same day: every dictionary in the app is a typing of a named print, with its volumes
and pages, so none changes.**

| Dictionary | Print | Typing |
|---|---|---|
| Lisan al-'Arab | Dar Sadir, Beirut, 3rd printing 1414 AH, 15 vols | Shamela 4; 10 places (about 17 pages) from JK's typing of the same edition |
| al-Mufradat | ed. Dawudi, Dar al-Qalam / al-Dar al-Shamiyya, 1st printing 1412 AH | Shamela 4 |
| al-Nihaya | ed. al-Zawi & al-Tanahi, al-Maktaba al-'Ilmiyya, Beirut 1399/1979, 5 vols | Shamela 4 |
| Lane | Williams and Norgate, London, 1863-1893 | Perseus |
| Salmone | 1889 (Librairie du Liban reprint) | Perseus |

None has yet been compared with scans of its print: Shamela's cards say the pages are the print's,
and Perseus keeps the print's page breaks.

**For the works to come** (issues 88-90, 92):
- al-Sihah: the text would be Shamela 4's typing of 'Attar's 4th printing (Dar al-'Ilm
  lil-Malayin, 1407/1987, 6 vols). lib.eshia.ir's typing of the same printing (book 86531) marks
  the words explained (86,492 marks), so its marks can place the words. They differ from the user's
  red print in about 1 word in 20, which this principle allows.
- Lisan keeps Dar Sadir. No copy found marks its explained words. The Dar Ihya' al-Turath scan
  (archive.org lis01804, 18 vols, 7,672 page images) was thought to set them in bold. A test on 5
  pages (2026-12-25) found bold only in Quran quotations: the explained words are as black as the
  rest. The scan is black and white, about 935 pixels wide (roughly 150 dpi), so a red print's colour
  would not survive in it. A stroke-thickness measure on archive.org's OCR word boxes does find real
  bold (6 of the 7 words of a bold Quran line, with 2 false hits), so it can be reused on a scan that
  has bold. archive.org's OCR boxes are rough: many span two lines (issue 92).

## Overview: the typed copies, their prints, standing and word marks (2026-12-25)

Every dictionary below exists as a typed copy of a named print. Only four copies mark the words an
entry explains, not just its roots: Lane and Salmone (Perseus), al-Nihaya (its hadith phrases)
and lib.eshia.ir's al-Sihah. "The print" and "Standing" are general knowledge, not counted; the
counts are this doc's (Shamela 4 unless named).

| Dictionary | Typed copy: the print | The print | Standing | Words marked, beyond roots |
|---|---|---|---|---|
| **Lisan al-'Arab** (in the app) | Dar Sadir, Beirut, 3rd printing 1414, 15 vols | Common reading edition, reset from Bulaq, with misprints. Bulaq (1300-07, 20 vols) is the edition scholars cite | The most cited classical dictionary, in both traditions | None: roots only (OpenITI tags 9,155). No copy found marks the explained words |
| **Lane** (in the app) | Perseus TEI of Williams and Norgate, London, 1863-93 | The only edition. Lane's own work ends with qaf; the rest is from his notes, thinner | The standard reference in Western scholarship | Yes: each passage's headword, the word explained (47,843 of 48,137 passages) |
| **Salmone** (in the app) | Perseus TEI of the 1889 print | A learner's dictionary; the typing has misprinted root keys | Little cited | Yes: every passage's forms (68,805) |
| **al-Mufradat** (in the app) | ed. Dawudi, Dar al-Qalam, 1st printing 1412 | The standard critical edition | The first book for a Quranic word in tafsir | Partly: 8,370 [surah/ayah] references after the Quran quotations |
| **al-Nihaya** (in the app) | ed. al-Zawi & al-Tanahi, al-Maktaba al-'Ilmiyya, Beirut 1399/1979, 5 vols | The standard critical edition | The first book for a rare word in a hadith | Yes, for hadith: 20,311 phrases in «», the words explained |
| **Taj al-'Arus** | Kuwait edition, 40 vols, 1385-1422/1965-2001 | The standard critical edition, by a team | The fullest authority; Lane's main source | Partly: al-Qamus's text inside it in ornate brackets (58,002 spans), not each word |
| **al-Sihah** | ed. 'Attar, Dar al-'Ilm lil-Malayin, 4th printing 1407/1987, 6 vols (Shamela 4 and lib.eshia.ir) | The standard edition | The older authority later works build on | Yes in lib.eshia.ir's typing: 86,492 marks, about 95% as the user's red print. Shamela: roots only |
| **al-Qamus al-Muhit** | Mu'assasat al-Risala, under al-'Irqsusi, 8th printing 1426/2005 | A good modern vowelled edition | For centuries the dictionary of the traditional world | Partly: each entry's first word (10,370), not the others |
| **Maqayis al-Lugha** | ed. Harun, al-Babi al-Halabi, 2nd printing 1389-92, 6 vols | Excellent; the standard | Much used for a root's core meaning | None |
| **Kitab al-'Ayn** | ed. al-Makhzumi & al-Samarra'i, Dar al-Hilal, 8 vols | The standard edition | Studied as the first dictionary; read through Lisan | None; even the roots need splitting |
| **Tahdhib al-Lugha** | ed. Mur'ib, Dar Ihya' al-Turath, 2001 | A reprint; the Cairo edition (Harun et al., 1964-67, 15 vols) is the standard | Read through Lisan | None; the roots need splitting |
| **al-Muhkam** | ed. Hindawi, Dar al-Kutub al-'Ilmiyya, 2000, 11 vols | Complete, but this publisher's editing is often criticised | Read through Lisan | None; the roots need splitting |
| **al-Misbah al-Munir** | al-Maktaba al-'Ilmiyya, no editor or year, 2 vols | A plain reprint | The standard for fiqh students | None |
| **Mukhtar al-Sihah** | ed. Yusuf al-Shaykh Muhammad, al-Maktaba al-'Asriyya, 5th printing 1420/1999 | A student edition, rearranged by first letter | The classic short dictionary for students | None |
| **'Umdat al-Huffaz** | ed. 'Uyun al-Sud, Dar al-Kutub al-'Ilmiyya, 1996, 4 vols | A commercial edition | A fuller companion to al-Mufradat | Partly: its Quran quotations, marked (7,512) and referenced (5,028) |
| **Asas al-Balagha** | ed. 'Uyun al-Sud, Dar al-Kutub al-'Ilmiyya, 1998, 2 vols | A commercial edition | For literal and figurative senses | None; unvowelled |

- **Also typed in Shamela 4, not downloaded:** Jamhara, Mujmal, al-'Ubab, al-Takmila, al-Fa'iq, Abu
  'Ubayd's Gharib al-Hadith, al-Gharibayn, Majma' Bihar al-Anwar, Basa'ir Dhawi al-Tamyiz (book ids
  above). Their word marks are not yet looked at.
- **Western dictionaries besides Lane and Salmone:** Hans Wehr and Badawi & Abdel Haleem's
  Dictionary of Qur'anic Usage are recent, with no open typed copy found. Dozy, Kazimirski, Hava and
  Penrice are old prints with scans; typed copies have not been searched for.

## al-Sihah and Taj: the copies, and how far roots and derived words can be found (2026-12-25)

The next two to import (the user, 2026-12-25). Counted on the downloaded Shamela 4 copies; the
print-quality remarks are general knowledge, not checked against scans.

| | al-Sihah | Taj al-'Arus |
|---|---|---|
| Text to use | Shamela 4 book 6061: ed. 'Attar, Dar al-'Ilm lil-Malayin, 4th printing 1407/1987, 6 vols | Shamela 4 book 2502: Kuwait edition, 40 vols, 1965-2001 |
| Pages | The print's page numbers, 1-2,563 in 6 parts; each print page is in about two Shamela pages | 21,562 pages in 40 parts of about 520-550; OpenITI JK007140 has the same pages |
| Vowels | 0.15 a letter: light | 0.57 a letter: well vowelled |
| Editors' footnotes | On 4,152 of 5,081 pages, kept apart | On 1 page: the Kuwait print's footnotes are not in this typing |
| Roots | 6,333 contents titles, each also in the text; Quran roots 97.3%, Quran words 98.15% | 12,719 contents titles, each also in the text; Quran roots 98.8%, Quran words 99.83% |
| Derived words in this copy | Not marked | The print's own brackets around al-Qamus's text: 57,060 spans. The first word of 70% carries the entry's root letters (a rough test) |
| Derived words elsewhere | lib.eshia.ir book 86531, the same printing and page numbers 1-2,563: 86,492 marks, about 95% as the user's red print. Not downloaded | None found. al-Zabidi's own additions ("mimma yustadrak 'alayh", 6,308 places) and his commentary are unmarked |

**How likely it is to work.**
- **Roots: high for both.** The contents titles already split them, and they are in the text.
- **Derived words in al-Sihah: high.** The marks come from the same printing, with the same page
  numbers, so each mark is looked for on its own page of our text.
  - What it needs: lib.eshia.ir's 2,563 pages, downloaded (not done).
  - What to expect: about 1 mark in 20 differs from the user's print. A few marks cover a whole verse
    or hadith.
- **Derived words in Taj: medium.**
  - The al-Qamus brackets are the print's own mark, so they are a human's choice, not ours.
  - But they mark al-Fayruzabadi's phrase, not the word explained. About 30% begin with some other
    word (a definition running on, "and it is", a verb).
  - Words that al-Zabidi adds himself are not marked at all.
  - A word Taj explains could also be found through the al-Sihah marks, where Taj quotes al-Jawhari
    word for word, as proposed for Lisan. Not measured.
- **The typing.** Shamela's Taj is the widely shared old typing; it is said to have typing slips,
  and it lacks the Kuwait editors' notes. Shamela's al-Sihah keeps 'Attar's notes. Neither is yet
  compared with a scan (archive.org has both prints).

## Summary

- **Lisan al-'Arab is downloaded:** Shamela 4's copy and all four OpenITI versions. The best copy
  is **Shamela 4 book 1462** (= Shamela 1687). It is the Dar Sadir edition, Beirut, 3rd printing,
  1414 AH, 15 volumes. It is fully vowelled, keeps the print's volume and page numbers, and keeps
  the editors' footnotes in a separate field.
- **Its entries can be split by root.** OpenITI's version of the same digitisation has every
  root tagged (9,155 entries). Shamela 4's text has the bare root and a colon at the start of
  each entry (about 8,900 found by a simple rule). Together they match:
  - Quran: **99.0% of our Quran roots (99.8% of words)**;
  - hadith: **96.8% of our hadith roots (99.8% of words)**.
- **Quotations are not marked in Lisan.** Quran, hadith and poetry are recognisable by their
  introductions and their layout, and the Quran by matching our Quran text. They can be marked,
  not replaced.
- **13 more works are downloaded** for later, each from Shamela 4 and every OpenITI version:
  Taj al-'Arus, Kitab al-'Ayn, al-Sihah, Maqayis al-Lugha, al-Mufradat, al-Qamus al-Muhit,
  al-Misbah al-Munir, al-Nihaya, Tahdhib al-Lugha, al-Muhkam, Asas al-Balagha, Mukhtar
  al-Sihah, 'Umdat al-Huffaz. In all: 70 copies, 645 MB.
- **After Lisan, bring in two small works, one for each text, then two large ones:**
  1. *al-Mufradat* (Quran vocabulary): every Quran quote carries its [surah/ayah] reference.
  2. *al-Nihaya* (hadith vocabulary): every hadith quote is marked.
  3. *Maqayis* (the root's core meanings).
  4. *Taj al-'Arus*: the largest, and Lane's main source.

  The ranking and reasons are below.

## Where the copies come from

**Shamela 4, via Hugging Face**
- Dataset `AuthenticIlm/Shamela4_Full_DB`, revision `07554bee488a12955dd5231d08487ae7ce767d1e`:
  the same export, and the same revision, as the hadith commentaries.
- Each book is a folder:
  - `pages.jsonl`: one row per printed page, with `part` (volume), `page_num`, `body` and
    `footnotes`;
  - `toc.jsonl`: Shamela's table of contents;
  - `book_metadata.json`: the print card (`betaka_text`: editor, publisher, printing,
    volumes) and "numbering matches the print";
  - `manifest.json`.
- Shelf 30 is "gharib and dictionaries" (135 books). *al-Mufradat* is on shelf 04 and
  *'Umdat al-Huffaz* on shelf 03.
- **The text keeps Shamela's vowel marks.** This is the copy to use for the text.

**OpenITI**
- The text comes from the same digital libraries: Shamela, JK (al-Jami' al-Kabir), Shia
  (shiaonlinelibrary), Masaha, ShamAY.
- **OpenITI strips every vowel mark** (vowel ratio 0.000 in all 46 versions).
- What it adds is review work:
  - the `.yml` files name the print and note the reviewer's checks;
  - some versions tag each entry (`### $`, `### |`).
- Each repository is pinned to its commit (`manifest.json`).

**Other datasets: nothing better** (searched 2026-12-19). No open dataset gives a classical
dictionary already split into entries, with vowels, from a known print. The candidates:

| Resource | What it is | Why not the base |
|---|---|---|
| Hugging Face `mysamai/m3ajim` | 40 dictionaries (Lisan, Qamus, Maqayis, Sihah, Jamhara and modern ones), one row per root; a word index for Lisan (9,343 roots) | Source not named (probably scraped from maajim.com), edition unknown, CC BY-NC. Useful as a **check list** of Lisan's roots |
| Hugging Face `MohamedRashad/arabic-roots` | 56,606 rows from 9 books, scraped from arabiclexicon.hawramani.com | Second-hand, partial |
| arabiclexicon.hawramani.com | 47 dictionaries by root, Taj and Nihaya included | No download or API; source edition not stated |
| ejtaal Mawrid Reader (GitHub `ejtaal/mr`) | Root-to-page indexes of print scans: Lisan, Maqayis, 'Ayn, Misbah, Mufradat, Asas, 'Umdat al-Huffaz | Gives print pages for each root, but which edition is not stated. A possible check of our page numbers |
| SourceForge "Arabic Roots and Derivatives" | Taj al-'Arus roots with their derived words, no definitions (CC BY-SA 3.0) | Word list only |
| St Andrews `lisan345` | Every 3-, 4- and 5-letter root of Lisan | Root list only; another check list |
| archive.org scans | Lisan (Bulaq 20 vols; Dar Sadir 15 vols, 2.4 GB), Taj (Kuwait 40 vols, 8.7 GB), Sihah ('Attar), Maqayis, Mufradat | Images, for checking against the print later |

No paper was found on splitting Lisan into entries, or on finding its Quran, hadith and poetry
quotations.

## Lisan al-'Arab (Ibn Manzur, d. 711)

### Print editions

| Edition | Facts | Standing |
|---|---|---|
| Bulaq (al-Matba'a al-Amiriyya), 1300–1307 AH, 20 vols | The first printing, in the author's order | The edition scholars cite. Its misprints were listed by Ahmad Taymur (*Tashih Lisan al-'Arab*) |
| **Dar Sadir, Beirut, 1955–56, 15 vols** (3rd printing 1414/1993–94) | Newly typeset from Bulaq, in the author's order; adds notes by al-Yaziji "and a group of linguists" | The common reading copy. **Our base: Shamela, OpenITI JK and Shia all follow it** |
| Dar al-Ma'arif, Cairo, 6 vols, ed. 'Abd Allah 'Ali al-Kabir et al. | **Rearranged by first radical** | Well regarded, but not the author's order |
| Dar Ihya' al-Turath, Beirut, 18 vols | Rearranged by first radical | Not needed |

### The copies downloaded (`data/raw/dictionaries/lisan/`)

| Copy | Edition | Pages | Vowels | Entries | Notes |
|---|---|---|---|---|---|
| **shamela4/1462** (Shamela 1687) | Dar Sadir, 3rd printing 1414, 15 vols | 8,101 rows, 8,097 with a page number, volume = `part` | **Yes** (65 marks per 100 letters) | Root + colon at the start of an entry; Shamela's table of contents has the 760 *bab* and *fasl* headings | The Yaziji footnotes are in `footnotes` (3,731 pages), with «N» as the mark in the text |
| openiti Shamela0001687 (mARkdown) | Same digitisation (OpenITI's primary version) | 8,095 page markers | No | **9,155 entries tagged `### $`**; 691 *fasl* (`### ||`) and 29 *bab* (`### |`) | Reviewed by OpenITI and collated with the 1st printing: "pagination is the same" |
| openiti JK000880 | Dar Sadir (JK typing) | 8,028 | No | Not tagged | Another witness |
| openiti Shia003936Vols | Dar Sadir (Shia typing) | 8,145 | No | Not tagged; keeps the *fasl* headings | Another witness |
| openiti ShamAY0034695 | **Dar al-Ma'arif**, 6 vols | 4,978 | No | Not tagged | The first-radical edition; another witness |

**Shamela 4 and OpenITI's Shamela version are the same text.**
- Compared page by page, letters only: 3,817 of 8,093 pages are identical.
- The rest are 99.5% the same (median). The differences are mostly where each copy puts the
  page break.
- The JK and Shia copies are separate typings of the same edition.

### Structure

**Order.**
- Rhyme order: the *bab* is the last radical and the *fasl* the first radical, then the
  middle radical.
- The last *bab* (weak final w/y) holds both w and y roots, written with a final alif or
  alif maqsura (`dEA`, `rmY`).
- So a final weak radical must be read from the entry's own forms. A first rule tries both
  (`dEA` → `dEw` or `dEy`).

**Root headings.**
- An entry opens on a new line with the bare root and a colon (`br>:`).
- The root keeps the hamza's seat (`br>`, `s>l`).
- A doubled root is written in full (`rbb`).
- Shamela 4 text: 8,972 such openings found.
  - About 80 are false (words like `qAl:` or `wqyl:` at the start of a line).
  - About 500 entries are missed by this simple rule.
- OpenITI tags 9,155. Using both: 9,155–9,200 roots, close to the usual count of about 9,273.

**Sub-entries.**
- Lisan has no marked sub-entries.
- Inside a root, each word is introduced in running text, often after "wa-" and a colon.
- So, as with Lane, a word's own passage must be found inside the root's article by its
  spelling. The vowels make this workable.

**Root matching with our roots**, by the Salmone rules:
- every hamza = `A`;
- a final alif or alif maqsura = `w` or `y`;
- `p` = `t`;
- a final w/y swap as a weaker rule.

| Text | Roots found | Words with a root found |
|---|---:|---:|
| Quran (QAC) | 1,620 + 5 weak swaps of 1,642 (**99.0%**) | 49,879 of 49,968 (**99.82%**) |
| Hadith (h02) | 3,309 + 19 of 3,438 (**96.8%**) | 1,766,949 of 1,770,166 (**99.82%**) |

Lane, for comparison: 97.6% and 96.3% of words with a passage of their own. That is a
different measure, words and not roots; see `salmone.md`.

**Not found:**
- **Reduplicated four-letter roots**: Quran `zlzl` 6, `wsws` 5, `SlSl` 4, and others with 1–3
  words. Lisan files them under the doubled root (`zll`); this is to be confirmed with a rule.
- `gDb` 24, `wSy` 32 and `nHr` 1 (hadith 574, 437, 512): the heading rule missed them. They
  will come with the full split.
- Hadith names and loan words: `mDmD`, `$yTn`, `hyvm`, `jndb`.

**Pages.**
- Volume and page are fields on every Shamela 4 page row.
- The first root entry (`>b>`) is on vol. 1 p. 23; vol. 15 ends at p. 494.

### Quotations inside entries

**Quran.** No mark in the print or in any copy.
- Introduced by:
  - "fi al-tanzil" (1,242);
  - "qawluhu ta'ala / 'azza wa-jalla" (2,374);
  - "qawluhu" with Shamela's ligature for 'azza wa-jalla (823).
- 4,227 places hold 4 or more consecutive words of the Quran (1,354 of 6 or more). Many quotes
  are shorter (2–3 words) and need the introduction to be found.
- Marking means: find the introduction, match the following words to our Quran text, and mark
  the span `<q ref="quran:2:54">`.

**Hadith.**
- 15,066 "fi al-hadith / fi hadith ..." introductions.
- 8,392 of them end a line with a colon. The hadith words then stand on their own line in
  Shamela's layout.
- 3,489 ﷺ ligatures.
- Matching them to our hadith is possible for the well-known ones. Many are phrases only.

**Poetry.**
- 31,534 lines are verses: two half-lines separated by " ... ", on their own line.
- 1,534 are introduced by "qala al-sha'ir" and 676 by "qala al-rajiz / anshada".
- They can be marked as verse without changing a word.

**Other marks.**
- «N» is a footnote reference (5,132).
- Square brackets (1,047) are mostly editors' short additions; 15 are Quran.

## The other works

Each was downloaded from Shamela 4 and every OpenITI version. "Card" is Shamela's print card.
Every Shamela card says "numbering matches the print". The exceptions are noted.

### Copies, editions and shape

| Work | Shamela 4 copy: edition (card) | Pages | Vowels* | OpenITI versions |
|---|---|---:|---:|---|
| **Taj al-'Arus**, al-Zabidi (d. 1205) | 2502 (Sh. 7030): Kuwait edition, Ministry of Information / National Council, 40 vols, 1385–1422 AH (1965–2001), "a group of editors"; the card says Dar al-Hidaya and Dar Ihya' al-Turath reproduced parts | 21,562, 40 parts | 0.57 | JK007140 (Dar al-Hidaya, same 21,562 pages); Shamela0007030; ShamAY0034693 (20 vols, 1414); Shia003965 (20 vols, 1414/1994, ed. 'Ali Shiri) |
| **Kitab al-'Ayn**, al-Khalil (d. 170) | 1459 (Sh. 1682): ed. Mahdi al-Makhzumi & Ibrahim al-Samarra'i, Dar wa-Maktabat al-Hilal, 8 vols | 3,216 | 0.22 | JK000930, Shamela0001682, ShamIbadiyya0000225, Shia003887 (2nd printing 1409) |
| **al-Sihah**, al-Jawhari (d. 393) | 6061 (Sh. 23235): ed. Ahmad 'Abd al-Ghafur 'Attar, Dar al-'Ilm lil-Malayin, 4th printing 1407/1987, 6 vols | 5,081 | 0.15 | Masaha000955, Shamela0023235, Shia003906 |
| **Maqayis al-Lugha**, Ibn Faris (d. 395) | 5826 (Sh. 21710): ed. 'Abd al-Salam Harun, al-Babi al-Halabi, 2nd printing 1389–1392/1969–72, 6 vols (reprinted by Dar al-Jil and Dar al-Fikr) | 2,694 | 0.23 | JK008008 (Dar al-Jil 1999), Masaha003703, Shamela0021710 (Dar al-Fikr 1979), Shia003913 |
| **al-Mufradat**, al-Raghib (d. c. 502) | 6119 (Sh. 23636): ed. Safwan 'Adnan Dawudi, Dar al-Qalam / al-Dar al-Shamiyya, 1st printing 1412, 1 vol, 901 pages | 881 | 0.25 | JK001150 and ShamAY0034092 (ed. Kilani, Dar al-Ma'rifa), Masaha003644 (Dawudi), Shamela0023636 (Dawudi), Shia002552 |
| **al-Qamus al-Muhit**, al-Fayruzabadi (d. 817) | 2558 (Sh. 7283): Mu'assasat al-Risala, ed. under al-'Irqsusi, 8th printing 1426/2005, 1,357 pages | 1,333 | 0.52 | JK001437 (al-Risala), Shamela0007283, Shia003957 |
| **al-Misbah al-Munir**, al-Fayyumi (d. c. 770) | 4518 (Sh. 12145): al-Maktaba al-'Ilmiyya, Beirut, 2 vols, numbered straight through; no editor, no year | 3,532 | **0.83** | JK001451, Masaha003514, ShamAY0034679, Shamela0012145 |
| **al-Nihaya fi Gharib al-Hadith**, Ibn al-Athir (d. 606) | 6151 (Sh. 23691): ed. al-Zawi & al-Tanahi, al-Maktaba al-'Ilmiyya, Beirut, 1399/1979, 5 vols | 2,157 | **0.65** | JK000124 (same), Masaha000969, Shamela0023691, Shia003923 |
| **Tahdhib al-Lugha**, al-Azhari (d. 370) | 2503 (Sh. 7031): ed. Muhammad 'Awad Mur'ib, Dar Ihya' al-Turath, 1st printing 2001; the card says 8 vols, the text has 15 parts | 4,693 | 0.45 | JK007040, Shamela0007031 |
| **al-Muhkam**, Ibn Sida (d. 458) | 3498 (Sh. 9757): ed. 'Abd al-Hamid Hindawi, Dar al-Kutub al-'Ilmiyya, 1421/2000, 11 vols (vol. 11 indexes) | 5,962 | 0.41 | JK006962, Shamela0009757 |
| **Asas al-Balagha**, al-Zamakhshari (d. 538) | 5737 (Sh. 21568): ed. Muhammad Basil 'Uyun al-Sud, Dar al-Kutub al-'Ilmiyya, 1419/1998, 2 vols | 1,089 | 0.02 | JK007032 and ShamAY0034676 (Dar al-Fikr 1979), Shamela0021568 |
| **Mukhtar al-Sihah**, al-Razi (d. 666) | 6059 (Sh. 23193): ed. Yusuf al-Shaykh Muhammad, al-Maktaba al-'Asriyya, 5th printing 1420/1999, 350 pages (rearranged by first radical) | 3,772 | **0.83** | none |
| **'Umdat al-Huffaz**, al-Samin al-Halabi (d. 756) | 5440 (Sh. 17829): ed. Muhammad Basil 'Uyun al-Sud, Dar al-Kutub al-'Ilmiyya, 1417/1996, 4 vols | 1,752 | 0.02 | Sham19Y0017829 (same) |

\* Vowel marks per letter in Shamela 4's text: Lisan 0.65 is fully vowelled; 0.02 is almost
none.

**Not downloaded, but in Shamela 4 (book ids for later):**
- *Jamharat al-Lugha* 2504;
- *Mujmal al-Lugha* 3304;
- al-Saghani's *al-'Ubab* 732 and *al-Takmila* 5506;
- *al-Fa'iq* 2498;
- Abu 'Ubayd's *Gharib al-Hadith* 1186 and 7156;
- *al-Gharibayn* 5232;
- *Majma' Bihar al-Anwar* 4992;
- *Basa'ir Dhawi al-Tamyiz* 3572 (shelf 04).

The modern works on the shelf (*al-Mu'jam al-Wasit*, *Mu'jam al-Lugha al-'Arabiyya
al-Mu'asira*, *Mu'jam Matn al-Lugha*) are not classical. They were left out.

### Order, headings and root matching

**Order.**
- Rhyme order (last radical, then first): Sihah, Lisan, Qamus, Taj.
- First-radical order: Maqayis (its own wrap-around order inside a letter), Mufradat, Misbah,
  Asas, Mukhtar al-Sihah (as printed now), 'Umdat al-Huffaz, Nihaya (by the letters of the word
  as written).
- Order of articulation, with all permutations of a root in one article: 'Ayn, Tahdhib,
  Muhkam.

**Coverage.** Measured, as for Lisan, from the root headings found so far.
- For most works these come from Shamela's table of contents only: one title per entry.
- They are therefore **lower bounds**. The full split will find more, as it did for Lisan.

| Work | How an entry is marked | Entries found | Quran roots | Hadith roots | Quran words | Hadith words |
|---|---|---:|---:|---:|---:|---:|
| Taj al-'Arus | A contents title per root (`bh>`, `q wm`) | 11,911 | 98.8% | 96.8% | 99.83% | 99.90% |
| al-Sihah | A contents title `[root]` | 5,661 | 97.3% | 92.5% | 98.15% | 99.21% |
| Maqayis | A contents title per root | 4,762 | 93.0% | 86.1% | 98.28% | 98.16% |
| al-Mufradat | A contents title per root | 1,621 | 92.1% | 46.4% | 97.84% | 92.72% |
| al-Nihaya | A contents title `(root)` | 4,320 | 92.4% | 86.8% | 96.85% | 96.75% |
| Asas al-Balagha | A contents title, spaced letters (`j E d`) | 3,722 | 94.2% | 84.1% | 97.41% | 97.14% |
| Mukhtar al-Sihah | A contents title, spaced letters | 3,475 | 94.4% | 80.7% | 98.02% | 97.49% |
| al-Misbah | A contents title, spaced letters in brackets | 2,938 | 88.7% | 74.3% | 95.79% | 95.56% |
| 'Umdat al-Huffaz | A line of spaced letters and a colon (`r d y:`) | 1,246 | 76.9% | 38.5% | 63.66% | 62.85% |
| al-Qamus | A bullet (•) before the entry's first word, which is not the bare root | 10,370 | 65.5% | 62.2% | 71.16% | 79.10% |
| Kitab al-'Ayn | Contents title per *bab* with its permutations in brackets | 4,150 | 77.0% | 72.3% | 64.75% | 67.09% |
| al-Muhkam | Same | 4,013 | 45.6% | 43.7% | 35.96% | 36.23% |
| Tahdhib al-Lugha | Contents by *bab*; 900 lines of spaced letters in the text | n/a | — | — | — | — |

**How to read this.**
- Taj, Sihah, Maqayis, Mufradat and Nihaya are ready to be split by root.
- The Mufradat and the Nihaya cover the words they set out to cover: the Quran's vocabulary
  and the hadith's.
- Qamus, 'Ayn, Muhkam and Tahdhib need their own entry split before they can be linked:
  - Qamus heads an entry with a word, not a root;
  - the three permutation works head each *bab* with all its roots together.

### Quotations

**What marks the Quran.**
- Ornate brackets ﴿ ﴾ in:
  - Sihah: 256 spans, 189 matched to the Quran;
  - Maqayis: 637 (451);
  - Qamus: 567 (376);
  - Misbah: 446 (318);
  - Tahdhib: 4,469 (2,875);
  - Muhkam: 909 (592);
  - Mukhtar al-Sihah: 844 (601);
  - 'Umdat al-Huffaz: 7,512 (3,709).
  The rest are spans too short to match safely.
- With a [surah: ayah] reference after them:
  - Misbah: 438;
  - Mukhtar al-Sihah: 828;
  - 'Umdat al-Huffaz: 5,028.
- **al-Mufradat** marks no Quran quotes, but follows each with a [Surah/ayah] reference:
  8,370 of them.
- **In Taj the ornate brackets mark al-Qamus's text, not the Quran.** There are 58,002 spans;
  only 2,198 match the Quran. Taj comments on the Qamus phrase by phrase, and the Kuwait print
  sets the Qamus text apart. The mark is useful: it separates al-Fayruzabadi's words from
  al-Zabidi's.

**What marks the hadith.**
- Guillemets «...» in:
  - **al-Nihaya**: 20,311 spans; the hadith words it explains;
  - Maqayis: 1,442;
  - Mukhtar al-Sihah: 806;
  - 'Umdat al-Huffaz: 1,212;
  - Misbah: 188.
- Only a handful of these match the Quran.

**«N» is a footnote reference** in Lisan, 'Ayn and Mufradat.

**Poetry.** Lines with " ... " between the half-lines:
- Lisan 31,534; Taj 15,974; Muhkam 11,862; Asas 5,112; 'Ayn 3,651; Maqayis 3,602.
- 'Umdat al-Huffaz numbers its verses ("583 - ...").

**Editors' footnotes** (a separate field in Shamela 4):
- 'Ayn, Sihah, Maqayis and Mufradat have them on nearly every page.
- Lisan has them on 3,731 pages.
- Taj, Qamus, Muhkam and Asas have almost none.

## Standing, and what to bring in after Lisan

**The works, ranked for this app.**
- They are judged by: usefulness to a reader of the Quran and hadith; how well the copy can be
  split and linked; and standing among scholars.
- What Lane used is from his preface. Lane's main source was the Taj. He used the Lisan, Muhkam,
  Sihah, Qamus, Tahdhib, Misbah, Mughrib and Asas heavily, and the 'Ayn, Jamhara and Mujmal
  less.

1. **Lisan al-'Arab.**
   - The best-known classical dictionary. It gathers five earlier works: al-Azhari's Tahdhib,
     Ibn Sida's Muhkam, al-Sihah, Ibn Barri's glosses on al-Sihah, and Ibn al-Athir's Nihaya.
   - Fully vowelled; pages as printed; split by root; 99% of Quran roots.
   - **First.**
2. **al-Mufradat** (al-Raghib).
   - The classic dictionary of the Quran's own vocabulary, with the Quranic sense of each root.
   - Small: 1,621 entries, 881 pages.
   - Its 8,370 [surah/ayah] references let each verse link to the entries that quote it.
   - **Next for the Quran.**
3. **al-Nihaya** (Ibn al-Athir).
   - The standard dictionary of hadith vocabulary.
   - Vowelled; 4,320 entries.
   - Every hadith phrase it explains is marked «...», so its entries can be linked to our hadith
     by matching that phrase.
   - Lisan already contains most of it, but spread through its articles. The Nihaya gives the
     hadith sense on its own.
   - **Next for the hadith.**
4. **Maqayis al-Lugha** (Ibn Faris).
   - The one dictionary built on each root's core meaning(s): it explains why a root's words
     belong together.
   - Harun's edition is excellent. 4,762 roots; 93% of Quran roots in the contents alone.
5. **Taj al-'Arus** (al-Zabidi).
   - The largest: 11,911 roots in the contents, 98.8% of Quran roots.
   - It contains the whole Qamus, already marked apart.
   - Lane's main source, so it lets a reader check Lane.
   - Large (58 MB) and lightly vowelled.
6. **al-Sihah** (al-Jawhari).
   - The model of the rhyme order; short and authoritative.
   - Mostly contained in Lisan.
7. **al-Misbah al-Munir.** Short and well vowelled. Strong on legal vocabulary (it explains
   al-Rafi'i's Shafi'i commentary).
8. **'Umdat al-Huffaz.** A fuller Quran dictionary than the Mufradat. Its quotations are
   well marked; its headings need their own rule.
9. **Kitab al-'Ayn, Tahdhib, Muhkam.** Historically first, but in permutation order and contained
   in Lisan. For scholars, not first readers.
10. **Asas al-Balagha.** Literal and figurative senses. Unvowelled.
11. **Mukhtar al-Sihah.** An abridged Sihah, vowelled. Useful as a short dictionary for
    learners.
12. **al-Qamus.** Very terse. Its text is inside Taj.

**The order to bring them in:** Lisan, then al-Mufradat and al-Nihaya, then Maqayis, then
Taj. This puts the general dictionary first, then one specialised dictionary for each text, then
the root-meaning dictionary, then the largest.

## For the import (to decide with the user)

**Keys.** `book:place`; a dictionary entry is keyed by its headword, with a spelling rule per
dictionary.
- Proposal for Lisan: `lisan:` and the root as printed, in an ASCII form (hamza seat kept).
  A repeated heading gets a number (the Shamela text repeats a few dozen headings; the
  count will come with the full split).
- The QAC-style root used for linking (`brA`) is a separate field, not the key. A misread root
  then never changes a key.

**Pages.** Each Shamela 4 row is one printed page with its volume. The `<page>` marker is
`<page n="1:23"/>` (volume:page), as for the hadith commentaries.

**Text rule.** As for every source, the stored text stays as Shamela has it, marks included.
Cleaning happens only at display. An import script proves its stored text equals the source's.
- Lisan's honorific ligatures (U+FDFA, U+FDFF, U+FD40–U+FD4F) are characters in the source.
  They stay, and the app needs a font that draws them.
- The «N» footnote marks stay too.

**Quotations.** Marked with `<q ref>`, never replaced:
- the Quran by matching our text after an introduction or a bracket;
- hadith by their introduction (Lisan) or their «» (Nihaya);
- verse by its line layout.

**Witnesses.** For Lisan:
- OpenITI's Shamela version gives a second split into entries;
- JK and Shia are separate typings of the same Dar Sadir edition;
- the Dar al-Ma'arif copy is a separate edition.

These help decide doubtful words, as the hadith commentaries' copies do.

## The files

- Every copy is under `data/raw/dictionaries/<work>/shamela4/<book_id>/` and
  `data/raw/dictionaries/<work>/openiti/`.
- `data/raw/dictionaries/manifest.json` records, for every file: its size and SHA-256 (and the
  git blob id for OpenITI), the Hugging Face revision, and each OpenITI repository's commit.
- Every file was checked against the server's own hash when downloaded (LFS SHA-256 or git blob
  SHA-1).
- `data/raw/SOURCES.md` and `source-files.md` list them.
- The download tool and the measuring scripts are scratch code, kept in the session notes
  folder (`arabic-dictionaries-scripts/`), for the import to borrow from.
- The largest single file is Taj's `pages.jsonl` (64 MB); 645 MB in all, so no download needed
  the user's yes.

## Lisan word places (d05)

Where Lisan takes up each word (`d05_lisan_words.py`; the app opens the entry there for the reliable
rules, head and verb, and marks every occurrence otherwise: the user, 2026-12-22).

**d05 1.1 (the user's yes, 2026-12-23):** four rules that take wrong places away (research fixes 4-5,
`research/word-linking-2026-12-23/`): a dagger alif read as an alif first; a head whose meaning names a
person, place or thing tried last; the vowelled root label is no place; a noun is not placed at a form that
looks like a perfect verb. Of 85 judged changes, 40 better, 3 worse, 42 the same. 1.1 kept the Quran's
words on 1.0's rules.

**d05 1.2 (the user's yes, 2026-12-23):** the four rules for the Quran's words too. The place inside the
entry is ours, made by rules and not reviewed word by word. The Quran's roots and lemmas (its verified
analysis) and the entry each word opens (d03, by root) do not change. The rules changed 74 Quran lemmas'
places (judged: 20 better, 1 worse, 11 the same).

## Lisan import

### The user's decisions (2026-12-20, 2026-12-21)

- **Edition: Dar Sadir** (Beirut, 3rd printing 1414 AH, 15 vols), from Shamela 4's copy (book
  1462). Book `lisan-al-arab`, edition `lisan-al-arab:dar-sadir-1414`: ids a human can read without
  knowing the project. Bulaq (1300-1308 AH) may come later as a second edition the reader can
  switch to (`lisan-al-arab:bulaq-1300`). Not now.
- **Pages are fields of the edition.** Each entry records its first and last volume and page in
  this edition, and `<page n="V:P"/>` markers sit where the print turns the page, so a scholar can
  cite "Lisan al-'Arab, 3rd printing (Beirut: Dar Sadir, 1414 AH), 1:23". A second edition gets its
  own pages.
- **Keys:** `lisan-al-arab:dar-sadir-1414:<root>`: for a dictionary, book:edition:place (the user,
  2026-12-21; the Quran and hadith keys put the place before the edition). The place is the root
  as printed, in **plain Buckwalter**, the transliteration the Quranic Arabic Corpus and other
  tools use; no third, project-made format. Editions share it, so switching editions keeps the
  reader's place. It becomes permanent when the entries go into the database.
- **One base copy, gaps filled from another typing of the same edition, each change in its own
  commit.** Shamela 4's copy is the base. Where it lacks text, the text comes from JK's typing
  (its editors' notes removed, so it is the author's text alone), with the Shia typing as the check.
  The page markers of the filled text go where the print turns the page, even where that moves
  lines Shamela counts on the page before onto the page the print has them on (option 1, the
  user, 2026-12-21). Step 1 commits Shamela's copy as it is; the filling is a later commit, so Git
  shows every change.
- **data/text/ holds everything.** The records, `entries.csv`, `pages.csv` (which copy each page
  comes from) and `edition.json` (the edition and every copy used: what it is, where it is pinned,
  what it is used for, its vowels, footnotes and review, and the places the base lacks text) are
  in `data/text/dictionaries/lisan-al-arab/dar-sadir-1414/`, so the database can be dropped and
  built again without the import, and the app can show where each page comes from. Markup changes
  also go there, as commits.
- **No reverse lookup from dictionaries.** "Where else is this word used" is a learning aid, not
  exhaustive, and comes from word matching on the Quran and hadith texts
  (`word-matching.md`), not from any dictionary.
- **Quotations become links.** A Quran or hadith quotation inside an entry is marked
  `<q ref="quran:2:54">` and shown as a link: the reader taps it, studies the verse or hadith,
  and closes it to come back to the entry. This is step 4; adding `<q>` is markup, so counts and
  samples go to the user first, kind by kind.

### Steps

1. **Split into root entries** (done 2026-12-20; written to data/text 2026-12-21,
   `code/pipeline/d01_lisan_import.py`). Then, as its own commit: **fill the 10 places** the copy
   lacks text, from JK (Shia as the check), page markers at the print's page turns (done
   2026-12-21, `code/pipeline/d02_lisan_fill.py`; results below).
2. **Link roots** to QAC and h02 roots, written to data/text as `roots.csv` (done 2026-12-21,
   `code/pipeline/d03_lisan_roots.py`; results below), and put the entries in the database
   (`d04_lisan_db.py`, copies data/text only); the dictionary screen gets a Lisan tab and the Word
   screen a Lisan line beside Lane and Salmone (2026-12-21, below).
3. **Link words** to their passage inside the root's article (as `07` for Lane).
4. **Mark quotations** as tap-through links (above).

### Step 1 results (count-only report: `output/reports/d01_lisan_import.md`)

- **Proof passed:** the records, page markers removed, give back all 8,101 pages character for
  character; 3,731 editor-footnote records give back the footnotes.
- **9,335 entries, 9,323 distinct roots** (the usual count is about 9,273). Where an entry starts:
  - 9,066 where both copies agree and the root keeps the book's order (chapter = last letter,
    section = first letter);
  - 262 only in Shamela, written bare and in order (loan words and quadriliterals OpenITI did not
    tag, and two headings after a stray full stop: `gDb` 1:648, `nHr` 5:195);
  - 7 more in the particles chapter and out of order, listed in the report.
  - Not cut: 11,130 vowelled one-copy openings (*qala*, *yuqalu*, speakers' names), 72 vowelled
    names OpenITI tags out of order (`Emr`, `Ely`, `xAld`), 98 bare one-copy openings out of order.
  - 47 cut entries break the order inside their section and are marked `order=breaks` for review
    (39 bare, mostly quadriliterals placed by Lisan beside their triliteral; 8 vowelled).
  - 12 headings repeat (`*br`, `Hlq`, `sHr` ...), keyed `-2`.
- **Coverage:** Quran roots 1,625 of 1,642 (99.0%, 99.82% of words); hadith 3,328 of 3,438
  (96.8%). Still missing: `wSy` (on a page the copy lacks, below; filled from JK since), reduplicated roots filed under
  the doubled root (`zlzl`, `wsws`), hadith names and loan words.
- **The copy lacks text on 17 printed pages.** Its page numbers skip in 11 places; JK's typing of
  the same edition has those pages. At 6:57 only the page marker is lost; at the other 10 places
  the copy holds about half of JK's letters, so the text of 10:218, 11:173-174, 11:380-381,
  11:699, 12:194, 12:255-256, 13:97-98, 15:162, 15:316-317 and 15:394-395 is missing. OpenITI's
  Shamela version lacks the same pages. The user's decision (2026-12-21): fill them from JK, in a
  commit of their own (above).
- **The loss starts inside the page before** (mapped 2026-12-21 against the Shia typing). In 9 of
  the 10 places Shamela's page before the skip holds the start of its own page and then the last
  lines of the last skipped page: e.g. its "10:217" is the first 162 letters of 217 and the last
  ~330 of 218, with ~2,400 letters lost between. At 11:380-381, 13:97-98 and 15:162 the loss starts
  at the end of Shamela's page. So whole pages from another copy would repeat text: the filling
  inserts only the lost block, at the jump.
- Four pages are unnumbered in the source (two front pages of vol. 1, the first of vol. 14, the one
  after 15:426); their markers are `n="V:"` and no number is guessed.

### The filled places (count-only report: `output/reports/d02_lisan_fill.md`)

`d02_lisan_fill.py`, 2026-12-21, a commit of its own after Shamela's copy.

- **What was inserted:** 24,256 letters in 10 blocks, each JK's text as JK has it: no vowel marks,
  no editors' notes, OpenITI's markup kept (paragraphs `# `, wrapped lines `~~`, milestones `msN`,
  the app hides it). Nothing of Shamela's text, records or page markers changed.
- **Where:** in the gap between two words. Shamela keeps its last word before the loss and what
  belongs to it on its line (punctuation, a note mark); the block is JK's from after that same word
  to the end of its last lost word. So no punctuation is doubled, no letter is lost where JK runs
  two words together (11:173, 13:98), and a note mark stays with its word (12:194). Every join
  reads on: Shamela's 12 letters and the block's 12, either side, are one run in JK's text; and in
  Shia's, except at two starts where Shia has an editors' note in the text (12:194, 15:394).
- **Shia as the check:** 96-99% of each block's 8-letter runs are in Shia's pages.
- **Page turns (option 1):** each skipped page's marker is where JK turns the page, if Shia turns
  it within 12 letters (14 of 16 pages, 12 at the same letter). At two JK's turn is wrong and
  Shia's is used: 13:98 (JK's page 97 has 469 letters, its 98 2,797; Shia's 1,668 and 1,618, as
  the print's pages here) and 15:394 (JK turns 256 letters before the join, Shia 21 after it).
  The lines of Shamela's page before the jump that the print has on the last skipped page now
  follow the block, so count on that page: 7 places, 3,842 letters; 3 editors' note marks are
  among them, and their notes stay in the editor records under the page Shamela gives.
- **New entries:** 9 roots headed in JK's block: `Sgbl`, `Sfl`, `SfSl`, `Sql`, `SqEl`, `Sll`
  (11:380-381), `hTl` (11:699), `flA` (15:162) and `wSy` (15:394), with `found_by=jk`. So `wSy`, a
  Quran root, now has its entry. 12 entries around the joins changed pages or copies.
- **What data/text says:** `pages.csv` has the 16 pages (`copy=jk` or `jk;shamela4`, and a note),
  `entries.csv` a `copies` column, and `edition.json` each place with its joins and turns.
- **The proof:** with the blocks taken out, the volumes are Shamela's text as before, character for
  character; each block, page markers out, is JK's text cut as one piece (but for the one space
  after JK's moved marker at 13:98); every page away from the fills counts as before. Running the
  script on the step-1 files gives the same bytes; a second run does nothing.
- **Rerunning `d01`** on the filled folder stops: the folder holds a different text. With
  `--replace` (only on the user's yes) it writes Shamela's copy again, and `d02` fills it again.

### The root links (count-only report: `output/reports/d03_lisan_roots.md`)

`d03_lisan_roots.py`, 2026-12-21. It reads only `entries.csv` and the roots the texts use (QAC's,
h02's), and writes `roots.csv` beside the text: `root_bw` (QAC's key), `rank`, `place`, `rule`.
The database only copies it. A different `roots.csv` stops the script unless `--replace` (the
user's yes).

- **An entry's keys.** Hamza seats are written `A` and a final alif maqsura `y` (`exact`). Lisan
  heads a root ending in w or y with one heading written with alif (`dEA` for `dEw`, `HyA` for
  `Hyy`), so a final bare alif gives both keys (`alif`), except in the hamza chapter, where it is
  a hamza written without its seat (`ftA`, `hamza_chapter`). Per key, the first of these rules
  that finds an entry links it: `Hmy` gets the entry `Hmy`, not `HmA` (whose key is `Hmw`).
- **Roots only the texts use:** the final w and y swapped (`weak_variant`, as Salmone), then a
  doubled four-letter root to the three-letter root Lisan files it in (`zlzl` to `zll`,
  `reduplicated`).
- **Every entry is linked under its own keys**, used by a text or not: 9,783 links, 9,769 keys,
  9,316 of the 9,344 entries. 28 entries have no key: a bare alif inside the root or at its
  start marks a word, not a root (`HAl`, `ASTbl`).
- **The Quran:** every root but `hAt` (4 words) is linked: 1,492 exact, 129 by the alif, 13
  doubled, 6 weak variants, 1 in the hamza chapter.
- **The hadith:** 54 of 3,438 roots are not linked, 1,143 of 1,770,166 words. Most are
  loanwords and words Lisan files under a shorter root (`$yTn`, `slTn`, `jwhr`); the report lists
  them for the user's review, none is linked by guess. Two have a heading in the text that the
  import did not cut: `jzr` (4:133) and `jndb`.

### The database and the app (2026-12-21)

- **`d04_lisan_db.py`** copies data/text into `content.sqlite` and decides nothing: `lisan_record`
  (each record with its `entries.csv` row), `lisan_note` (the editors' footnotes, `editor:V:P`),
  `lisan_page` (`pages.csv`), `lisan_root_link` (`roots.csv`), `lisan_edition` (`edition.json`).
  It stops if the files and `entries.csv` disagree or a link names no entry, and reads the text
  back. `app_bundle.py` copies records, notes and links to `lane.sqlite` (+53 MB).
- **The dictionary screen** has a third tab, Lisan: every entry linked to the root, in the book's
  order, its pages ("4:697-702"), its text right to left, and the editors' notes its note marks
  refer to (notes are numbered page by page, so a mark is matched with its page's note). An entry
  with text from JK says so: no vowel marks there.
- **What the app hides or draws differently, the stored text unchanged:** page markers become
  small page labels; JK's OpenITI markup goes (`~~` joins the line before, `# `, `msN`); note marks
  are drawn small. Hafs has no alif madda (U+0622, 11,963 times in Lisan), so it is drawn as alif
  and the madda mark (U+0627 U+0653), Unicode's decomposition of the same letter. Hafs also lacks
  the honorific ligatures (U+FDFA, U+FD40-U+FD4F, about 7,000 in all) and the guillemets: the
  phone's own font draws them.
- **The Word screen** lists each root's Lisan entries by page, with a button to the tab. A
  passage for the word itself is step 3.

### The copies compared (2026-12-21)

All typed, not scanned. Vowel marks per 100 letters: Shamela 4 65.0, every OpenITI copy 0 (OpenITI
removes them; its older "pre-clean" copies of JK and Shia have none either).

| Copy | Vowels | Gaps | Editors' footnotes | Checked |
|---|---|---|---|---|
| **Shamela 4** (base) | as printed | text missing in 10 places (above) | kept apart, page by page | no review stated |
| shamela.ws, Ketab Online, turath.io, usul.ai | the same copy | the same gaps (checked at 10:218, 11:380-381, 15:394-395) | | |
| OpenITI Shamela version | none | the same gaps | marks kept, notes not | reviewed by OpenITI (2020): pagination as the 1st printing |
| **OpenITI JK** (fills the gaps) | none | short of text in 27 places of its own (15:427-494, 1:3-22, text repeated at 5:70-73), none where Shamela lacks text | removed by OpenITI (2023) | not reviewed |
| **OpenITI Shia** (the check) | none | none found | **inside the running text** (on pages with notes a median 87 more letters than Shamela; matches the notes' length on 3,065 of 3,731 pages) | not reviewed |
| JK and Shia originals | unknown | | | not reachable online (shiaonlinelibrary.com and k-tb.com do not resolve) |
| arabiclexicon.hawramani.com | 20-33 (Shamela 64-69 on the same entries): most of the print's vowels gone | has `wSy`; no page numbers | | source not stated |
| archive.org `LissanaAlArab` scans | the print | volume 12 missing | | images; titled Dar Sadir, described as Bulaq |
| NYU Arabic Collections Online scans | the print | | | not reachable from here |

Every copy used is pinned in `data/raw/dictionaries/manifest.json` and checked by sha256 on each
run; `edition.json` repeats the pins.

## al-Mufradat and al-Nihaya (2026-12-23)

The user's yes (2026-12-23) to the next two of the ranking above, one for each text. Both are
Shamela 4's copies as they are, cut at the copies' own contents titles (`shamela_dict.py`), each
page proved against the source, the editors' footnotes apart, an empty `corrections.csv` each.

| | al-Mufradat | al-Nihaya |
|---|---|---|
| Edition | Dawudi, Dar al-Qalam / al-Dar al-Shamiyya, 1st printing 1412, 1 vol. | al-Zawi & al-Tanahi, al-Maktaba al-'Ilmiyya, Beirut 1399/1979, 5 vols. |
| Folder | `data/text/dictionaries/mufradat/dar-al-qalam-1412/` | `data/text/dictionaries/nihaya/ilmiyya-1399/` |
| Scripts | d11 import, d12 links | d21 import, d22 links |
| Pages | 881 | 2,157 |
| Entries | 1,624 (a title one level under a *kitab*, up to 6 letters) | 4,324 (a title in parentheses, up to 8 letters) |
| Title-only entries | 18 | 14 |
| Root links | 1,905, to 1,605 entries | 4,604, to 4,279 entries |
| Quran words with an entry | 98.0% | 96.4% |
| Hadith words with an entry | 94.3% | 97.5% |

- **Title-only entries.** The copy sometimes sets an entry's title just before the next entry's,
  so the first title's record holds no text (under 5 letters besides the title). `entries.csv`
  names the record its text is in (`text_in`); the links and the app use that record.
- **Root keys** (`dict_links.py`): Lisan's rules (d03), a final bare alif always a weak letter
  (these works are in first-letter order, not rhyme order), and three more for al-Raghib's way
  of heading: a two-letter heading is also the doubled root (`rd` = rdd), a bare alif in the
  middle a hollow root (`bAb` = bwb, byb), a heading with alif madda first has a hamza (`|dm` =
  Adm).
- **Keys** are `mufradat:dar-al-qalam-1412:<root as printed>` and
  `nihaya:ilmiyya-1399:<root as printed>`, as Lisan's.

### What they give the word links

The question (the user, 2026-12-23): do they hold data that can improve how words and lemmas are
mapped to dictionary entries? Yes, in four ways; the first two are in the app now.

1. **al-Mufradat's verse references** (d12, `quran.csv`). The editor follows every verse al-Raghib
   quotes with `[surah/ ayah]` (in Arabic-Indic digits): 8,465 inside entries. 6,902 point to a
   verse with a word of the entry's root: 7,765 Quran words are tied by al-Raghib himself to a
   place inside his entry. The Word screen says so, and the entry opens at that reference.
   1,554 do not (particles, which have no root; verses cited for another word; and words al-Raghib
   files under another root than QAC): listed in `output/reports/d12_mufradat_links.md` for
   review.
2. **al-Nihaya's hadith quotations** (d22, `hadith.csv`). Ibn al-Athir sets the hadith words he
   explains in guillemets: 20,236 in entries, 17,201 of two words or more. 1,900 are found whole
   in our seven collections and 1,504 in part (three words in a row, one with the entry's root);
   the rest come from hadith outside them or are worded differently. 8,649 hadith words are tied
   to the place where Ibn al-Athir explains them, and the entry opens there. 949 whole matches
   have no word our analysis files under the entry's root: a review list for h02's roots
   (`output/reports/d22_nihaya_links.md`).
3. **Lisan contains the Nihaya** (measured, not built). Of al-Nihaya's 17,248 quotations of two
   words or more, 11,348 stand whole and 2,966 in part (three words) in the Lisan entry of the
   same root: 83%. So for a hadith word al-Nihaya explains, the place in Lisan that quotes the same
   hadith can be found, a better place than d05's rules give.
4. **Lane cites both** (measured): Er-Raghib in 519 passages, IAth (Ibn al-Athir) in 792 and Nh in
   132. With these and the verses Lane quotes (1,928 passages with a "Kur" reference), a Lane
   passage can be aligned with al-Mufradat's place for the same root and verse.

Points 3 and 4 change existing links, so they wait for the user's yes: issue 57 in the tracker, with the
two review lists.

### In the app

- **Tabs** Mufradat and Nihaya on the dictionary screen, after Lisan; the entries as Lisan's are
  shown (`LisanView`), the copy's title tag drawn as the heading.
- **Word screen**: a section for each, in the reader's order (Settings: Dictionaries; an order
  saved earlier gets the two at its end). "al-Raghib quotes this verse in the entry on 1:835; the
  entry opens there", or the entries by page with the word marked where it occurs.
- **Database**: `d13_mufradat_nihaya_db.py` copies both into `shamela_dict_*` tables (a `book`
  column apart); `app_bundle.py` ships them in lane.sqlite.
