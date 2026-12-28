# Arabic Quran commentaries (tafsir): sources and plan (2026-12-19)

Research for importing the classical Arabic tafsir, done the way `hadith-commentaries.md` did the hadith commentaries. The user's copy for comments is the Claude Doc https://claude.ai/artifact/D38eJyUiqXrRgm59aZ526B ; this file is the same text (as of 2026-12-19) plus the method and measurements at the end. **Imported 2026-12-20:** four works, as they are; see "Imported" below. **2026-12-22:** al-Baghawi, al-Qurtubi and Abu Hayyan's *al-Bahr al-Muhit* too. Linking to the ayahs and the schema are decided with the user.


## Imported (2026-12-20)

**The user's decisions (2026-12-20):**

- **Four works, one edition each:**
  - al-Tabari, al-Turki's edition (Hajr 2001), Shamela 7798;
  - Ibn Kathir, Salama's edition (Tayba 1999), Shamela 8473;
  - the Kashshaf (Dar al-Kitab al-'Arabi 1407), Shamela 23627;
  - al-Razi (Dar Ihya' 1420), Shamela 23635.
- **Ibn 'Ashur is not imported** (died 1973; not public domain everywhere).
- **Only public-domain text:** the authors' text, and the notes of authors who are public domain. The editors' introductions and footnotes are left out (their own writing, under copyright).
- **An import is always unmodified.** Every later change is a Git commit of its own. Line ends: the first commit (`5e00ac7`) kept Shamela's CR as it is; the second writes LF and nothing else.
- **Quran quotations are linked (2026-12-22, the user's yes):** `quotes.csv` beside the text, found once by `t03_tafsir_quotes.py` (below). **Hadith in the text are not looked for yet.**

**What `code/pipeline/t01_tafsir_import.py` writes** to `data/text/tafsir/<edition>/`:

- `NNN.md`: one per surah (`000.md`: the work's opening). One record per passage, headed by its key, holding the copy's text from where the passage starts to where the next starts. A new page starts with `<page n="V:P"/>`, then its text exactly as Shamela gives it. Keys:
  - `2:5`: the passage on one ayah;
  - `2:1-5`: one passage on several ayahs;
  - `2:intro`: a surah's opening (its title up to the first passage). The user's rule (2026-12-21): a surah's opening is `S:intro`, not `S:0`. A closing section after a surah's last ayah, if a work has one, is `S:ending`. Ayah numbers start at 1; the build stops on any other key;
  - `intro`: the work's opening;
  - `24:62#2`: a key the copy gives twice.
- `vol-NN-margin.md`: the Kashshaf's margins, `## margin:V:P` per page.
- `excluded.csv`: the margin notes left out, by volume, page and number; no text.
- `data/text/tafsir/editions.csv`: each edition's print, source copy, the checksum of its `pages.jsonl`, how its ayahs are found, and what is left out.

The script proves, reading its files back, that they give every kept page's text and the kept notes character for character. Run it after `01` (it reads our ayahs from `content.sqlite`), then `t02_tafsir_db.py`, then `app_bundle.py`. `14_text.py` does not read these files.

| Edition | Pages kept | Left out | File MB |
| --- | ---: | --- | ---: |
| `tabari-hajr-1422` | 16,518 | the editor's introduction (182 pages); all footnotes (4.6 M chars) | 35.1 |
| `ibnkathir-tayba-1420` | 4,533 | the editor's introduction (55 pages); all footnotes (1.3 M chars) | 17.0 |
| `kashshaf-kitabarabi-1407` | 2,890 | 133 of 5,729 margin notes | 12.1 |
| `razi-ihya-1420` | 6,230 | all footnotes (349 pages, 44 K chars) | 48.7 |

### Passages and ayah links (2026-12-21)

The user asked for the next step on 2026-12-20: the passages in the database, linked from the ayahs. `tafsir_places.py` reads where each passage starts as the copy marks it; nothing is guessed where the copy has a mark.

| Edition | How the ayahs are found | Passages on ayahs | On one ayah | Surah openings | Ayahs in no passage's range | In two |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `tabari-hajr-1422` | Shamela's anchor at each ayah; anchors with nothing between them start one passage | 6,215 | 6,195 | 90 | 0 | 0 |
| `ibnkathir-tayba-1420` | no marks: each ayah found where the copy prints it in full | 2,186 | 726 | 110 | 115 | 0 |
| `kashshaf-kitabarabi-1407` | the copy's headings "[Sura (n): ayahs a to b]" | 2,982 | 1,574 | 114 | 10 | 25 |
| `razi-ihya-1420` | the same headings | 3,408 | 2,176 | 114 | 6 | 0 |

- **Ibn Kathir (Salama) has no marks.** Ibn Kathir prints each group of ayahs in full, in ﴿ ﴾, before commenting on it, so `find_ayahs` looks for every ayah's words. Its search key: letters only, with alif, waw, ya and hamza dropped, so the Uthmani and ordinary spellings agree.
  - **Which printing counts.** It keeps the longest chain of printings in the Quran's order. A printing that opens a bracket or follows an ayah number counts first; a quote fills in only where no printing does.
  - **Results.** 6,002 of the 6,029 ayahs of 3 words or more are found. 2,159 of the 2,186 passages open with the bracket. Ayahs printed one after another make one passage.
  - **Checked against another edition.** 1,837 of the 1,900 groups in the 'Ilmiyya edition's headings start a passage here too. Of Salama's 349 other starts, 302 have 21 words or more of comment between the two ayahs, so that edition prints them apart.
- **Al-Tabari from surah 34 on** has the surah's title on the same line as its first ayah's anchor, so the title opens that ayah's passage; there is no `S:intro` record for those surahs.
- **The Kashshaf's headings, as printed:**
  - **Overlaps.** 12 headings overlap the next one (14:11-12 then 14:12-14). They are kept as the copy has them, and the ayah is linked to both passages.
  - **A key printed twice.** 24:62 is printed twice and becomes `24:62#2`.
- **In the app (2026-12-21):**
  - **Bundling:** `app_bundle.py` copies the four tables into `tafsir.sqlite`, a file of its own
    (128.8 MB).
  - **The Verse screen's Tafsir section** (`code/app/lib/src/tafsir.dart`): a row for each work's
    passages on the ayah, the oldest author first, with the passage's ayahs and pages. A
    `nearby` link says "the nearest passage".
  - **The passage's screen:**
    - the text, drawn by `shamela_text.dart`: page markers as small labels, titles as headings,
      Shamela's anchors left out;
    - Arabic-Indic digits in the system font, because Hafs draws them as ayah-end ornaments;
    - the editors' footnote markers are not drawn: their notes were not imported, so the markers
      would lead nowhere. They stay in the stored text;
    - the Kashshaf's margin notes on the passage's pages, under the names of the margin works;
    - buttons for the passage before and after;
    - "About this text": the edition's `about` paragraphs;
    - pinch to change the text size.
  - **Tests:** `test/tafsir_test.dart`.
- **The database** (`t02_tafsir_db.py`, in `content.sqlite`):
  - `tafsir_edition`.
  - `tafsir_passage`: key, order, surah, first and last ayah, first and last page of the print, and the text as in the file.
  - `tafsir_ayah`: each ayah's passages, copied from `links.csv`.
  - `tafsir_margin`.
  - **Every ayah is linked in all four works.** An ayah in no passage's range (Ibn Kathir 115, the Kashshaf 10, al-Razi 6, 0 since 2026-12-23) is linked to the passage before it in its surah, or after it at a surah's start, marked `nearby`.
- **The links are in `data/text`, not decided by the database (2026-12-21).** The user's rule (CLAUDE.md): the database is rebuilt from `data/text/` alone and never matches or links. So `t01_tafsir_import.py` writes `data/text/tafsir/<edition>/links.csv` (`surah, ayah, place, how`): every ayah with each passage that explains it, `passage` or `nearby`, all listed rather than left for the database to read from the keys. `t02_tafsir_db.py` only copies it and checks it: every place is a passage of the edition, every ayah of the Quran has a link, each `passage` link is inside its key's range and every ayah of every range is listed, and `nearby` only where no range has the ayah. It stops on any failure. Rows: al-Tabari 6,236; Ibn Kathir 6,236 (115 nearby); the Kashshaf 6,261 (10 nearby, 25 ayahs in two passages); al-Razi 6,236 (6 nearby; 0 since 2026-12-23, below).
- **Decided once.** A run of `t01` that would change or remove a text or links file already in `data/text/tafsir/` stops; `--replace` overrides it, and only with the user's yes. A link can be corrected by hand in `links.csv` (Git shows it), and `t02` checks the correction. `edition.json` is a description and is rewritten on every run.

### What the app tells readers: `edition.json` (2026-12-21)

The user asked (2026-12-21) for a record of each edition, its sources and how its text was checked, so the app can explain to readers how the text was sourced and verified. `t01_tafsir_import.py` writes `data/text/tafsir/<edition>/edition.json` on every import (wording and fixed facts in `tafsir_editions.py`). `t02_tafsir_db.py` copies it into `tafsir_edition.about`.

| Field | What it holds | Measured |
| --- | --- | --- |
| `work`, `print` | title, author, author's death, the printed edition | fixed |
| `public_domain` | why the text may be used: the authors' deaths | fixed |
| `source` | Shamela 4 (Hugging Face `AuthenticIlm/Shamela4_Full_DB`), its revision and date, the book, and every file with its SHA-256 and whether it still matches the checksum the publisher gave at download | every import; the import stops if `pages.jsonl` does not match |
| `left_out` | what was not imported and why | fixed; counts every import |
| `import` | unchanged text, what was added (page markers, passage headings), the line breaks, the proof's result | every import (the import stops if the proof fails) |
| `ayah_links` | how passages are found, the number of passages, ayahs in no passage's range (shown with the nearest), ayahs in two | every import |
| `vowel_marks` | marks per letter, and that they may be Shamela's | every import |
| `other_copies` | each other digital copy compared, where it comes from, the share of phrases in common both ways, and whether it is the same typing (90% or more both ways) | once, 2026-12-19 |
| `checked_by_a_person` | empty: no one has compared the text with the print yet | when the user verifies |
| `about` | the same in plain English, one paragraph each, for the app's "About this text" | every import |

**What "verified" means here.** These checks prove that the text is Shamela's copy unchanged, and show how far other digital copies agree with it. They do not prove that it matches the printed book; that is the user's verification against the print (`verified.csv`), which this record leaves empty until it is done.

**The Kashshaf's margins.** Shamela's print card lists four works in them, all by authors in the public domain:

- *al-Intisaf*, Ibn al-Munayyir (d. 683): notes that quote "qala Mahmud" (al-Zamakhshari), then "qala Ahmad" (himself); about 1,100 notes.
- *al-Kafi al-Shaf*, Ibn Hajar (d. 852): the sources of the hadith; about 1,500.
- al-Marzuqi's notes (Muhammad 'Ilyan al-Marzuqi, d. 1355 AH / 1936), which end with "(E)": about 1,900.
- al-Marzuqi's *Mashahid al-Insaf*, on the verses of poetry, unmarked.

**What is left out of the Kashshaf margins.** 133 notes are signed "the corrector" ("ah musahhihuhu"):

- most are cross-references to earlier pages;
- 13 are long notes where the signature closes a longer note, 7 of them with Intisaf text.

The 1947 print's corrector, Mustafa Husayn Ahmad, has no known death date, so these notes are left out whole and listed in `excluded.csv`.

**Al-Razi's footnotes** are signed "the corrector" too (an unnamed corrector of the print the Dar Ihya' edition reproduces): left out.

**Kept as body text:** al-Razi's two-page printer's colophon at the end ("khatimat al-tab'", 32:379-380). It names the years 1302 and 1328 AH, so it is the old print's.

**Each copy's own markup is kept as it is:**

- Shamela's `<span>` title tags and ayah anchors;
- the footnote markers in the text, also where their footnotes are left out;
- Shamela's "[.....]".

### al-Baghawi, al-Qurtubi and Abu Hayyan (imported 2026-12-22)

The user's word (2026-12-22): "Skip jalalayn. Import al Bahr al Muhit, Qurtubi and baghawi." Each one is imported as it is, from the same Shamela 4 export, with the same proof, passages, links and quotations as the four above. Their prints, from each copy's print card (`book_metadata.json`, read in Buckwalter):

- **al-Baghawi (d. 516), *Ma'alim al-Tanzil*:** `baghawi-tayba-1417`, Shamela 41 (export 36). Edited, with its hadith traced, by al-Nimr, Damiriyya and al-Harsh; Dar Tayba, Riyadh, 4th printing 1417/1997, 8 vols. The card gives his death as 510; Shamela's author record and most sources give 516, which the app shows.
- **al-Qurtubi (d. 671), *al-Jami' li-Ahkam al-Qur'an*:** `qurtubi-misriyya-1384`, Shamela 20855 (export 5614). Edited by al-Barduni and Atfayyish; Dar al-Kutub al-Misriyya, Cairo, 2nd printing 1384/1964, 20 parts in 10 vols.
- **Abu Hayyan (d. 745), *al-Bahr al-Muhit*:** `bahr-fikr-1420`, Shamela 23591 (export 6083). Prepared by Sidqi Jamil al-'Attar (vols. 1 and 10), Zuhayr Ju'ayd (2-7) and 'Irfan Hassuna (8-10); Dar al-Fikr, Beirut, 1420/2000. The card notes that the printing was set from the Cairo printing of Maktabat al-Sa'ada, not from manuscripts (the publisher, 1:6), and that the cover's death date, 754, should be 745.

| Edition | Pages kept | Left out | File MB |
| --- | ---: | --- | ---: |
| `baghawi-tayba-1417` | 3,526 | the editors' introduction (vol. 1, pp. 5-32: 27 pages); all footnotes (1.05 M chars) | 14.2 |
| `qurtubi-misriyya-1384` | 7,447 | the editors' introduction to the second printing and their life of al-Qurtubi (6 pages, Shamela's introduction part); all footnotes (0.85 M chars) | 33.1 |
| `bahr-fikr-1420` | 6,205 | the publisher's introduction (vol. 1, pp. 3-8: 5 pages); all footnotes (0.17 M chars) | 34.8 |

The pages left out at the start are new in `t01` 0.7: an edition's `start` ("V:P") is its first page kept, and the proof checks that nothing before it comes back.

**Passages.**

| Edition | How the ayahs are found | Passages on ayahs | On one ayah | Surah openings | Ayahs in no passage's range | In two |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `baghawi-tayba-1417` | no marks: each ayah found where the copy prints it (as Ibn Kathir) | 2,266 | 810 | 108 | 51 | 0 |
| `qurtubi-misriyya-1384` | the copy's headings "[Sura (n): ayah a]" | 3,259 | 2,099 | 113 | 6 | 2 |
| `bahr-fikr-1420` | the same headings, over long groups of ayahs | 342 | 21 | 114 | 0 | 0 |

- **Headings with vowel marks.** A few headings are voweled ("ayatan"): 23 in al-Qurtubi, 8 in al-Bahr. `tafsir_places.heading_cuts(marks_aside=True)` reads them with the marks set aside (the edition option `heading_marks`). Without it, 24 of al-Qurtubi's ayahs and all 88 of al-Bahr's "nearby" ayahs had no passage of their own.
- **Al-Baghawi's surah titles** are plain lines, often a page's first line, not title tags: `sura_line_cuts` takes the last line opening with "sura" before a surah's first passage, a page marker counting as a line start (`sura_by: "line"`).
- **Al-Baghawi's short openings.** In 9 surahs (37, 55, 74, 77, 79, 83, 89, 100, 106) the opening ayahs are too short to be found by their words ("al-Rahman (1) 'allama al-Qur'an (2)"), so they fell into the last passage of the surah before. `printed_openings` cuts at the bracket that prints them with their numbers "(1) ... (k)", when its words before "(1)" are ayah 1's.
- **Al-Qurtubi's surah titles** are title tags, but in surahs 51 and 78 a plain line (`sura_by: "title+line"`). In al-Fatiha, Shamela's heading for 1:1 stands at the basmala, before "tafsir surat al-Fatiha", so the surah's opening is inside the passage `1:1`; there is no `1:intro`.
- **Kept as the copy has them (al-Qurtubi):** 2:196 is headed twice (`2:196#2`), and 19:54-56 overlaps 19:56-57.
- **Al-Bahr's passages are long:** Abu Hayyan explains a group of ayahs word by word (its rare words first), then ayah by ayah. The median passage has 3,219 words; the longest has 25,616 (4:11-14); the widest covers 123 ayahs (33:1-73). A finer cut, at the ayah each part explains, would need marks the copy does not have.
- **Check of the cuts** (as above: an ayah's opening, 3 words, letters only, in the passage its link gives): al-Baghawi 6,098 of 6,132; al-Qurtubi 6,153 of 6,177; al-Bahr 6,154 of 6,181 (Ibn Kathir 6,152 of 6,173). The control, the same test on the passage after, finds 3-5%.
- **Not yet compared with other digital copies** (OpenITI, Quranpedia): `edition.json` says so.

**Quran quotations** (`t03` 0.3):

| Edition | How the copy marks them | Quotations linked | Ayahs quoted | Outside the passage's own ayahs |
| --- | --- | ---: | ---: | ---: |
| `baghawi-tayba-1417` | ﴿ ﴾ | 23,547 | 5,990 | 771 |
| `qurtubi-misriyya-1384` | voweled ( ), and unmarked | 29,304 | 6,007 | 3,926 |
| `bahr-fikr-1420` | no marks | 18,665 | 5,654 | 2,212 |

- **Checked by reading** a sample of 60 (CLAUDE.md's excerpt limits). Three faults became rules:
  - al-Baghawi's round brackets hold his references, "(Al 'Imran - 28)", so only his ﴿ ﴾ are read;
  - Abu Hayyan's hold "(qultu)" ("I say"), so only his unmarked runs are read;
  - a round bracket that holds only a surah's name names the surah. al-Qurtubi's "(Al 'Imran)" is not 3:33: it is linked only by the passage's own ayahs or a reference. This removed 29 links, and none in the four works before.
- **Known limits (al-Qurtubi):**
  - A two-word phrase in round brackets that is not Quran can still match the one ayah that has it: a hadith's "(tasaddaq bihi)" was linked to 5:45. There are 82 such two-word links.
  - He sets many quotations in " ", and a reference after the closing mark is not read. So "wa in ta'uddu ni'mata Allahi la tuhsuha" [Ibrahim: 34] is linked to 16:18, the ayah whose spelling it has; the words are the same.
- **Size:** `tafsir.sqlite` 167.9 MB to 264.9 MB.

### Al-Razi's voweled headings, and a check by approximate matching (2026-12-23)

- **Al-Razi's six voweled headings** ("ayatan" with its marks: 6:1, 9:64, 24:1, 29:25, 34:1, 35:1)
  are read since 2026-12-23 (the user's yes; `heading_marks`, t01 0.8; commits 2497d19, f6164b3,
  d4c6f83). In surahs 6, 24, 34 and 35 the unread heading had been taken as the surah's title, so
  `S:intro` held the comment on ayah 1 and the real title sat at the end of the surah before. Now
  3,529 records (3,523) and no ayah linked `nearby` (6). The joined text is the same; only cuts moved.
- **The check** (a scratch script; report `output/reports/tafsir_approx_check.md`, keys and
  Buckwalter only): for every link, is the ayah's opening (3 words, letters only) in its passage,
  exactly or with a spelling difference (difflib ratio 0.8 or more)? If not, is it in a passage
  nearby? For the heading works, does a title tag, or a bracketed line outside one, read loosely as an
  ayah heading ("sura ... : aya n", marks and alif forms set aside) without the import reading it?
  For the text works, where is each ayah the import did not find (best match between its neighbours)?

| Edition | Opening in its passage: exact | with a spelling difference | Not in it |
| --- | ---: | ---: | ---: |
| `tabari-hajr-1422` | 5,776 | 143 | 110 |
| `ibnkathir-tayba-1420` | 5,991 | 36 | 2 |
| `kashshaf-kitabarabi-1407` | 5,982 | 40 | 7 |
| `razi-ihya-1420` | 5,990 | 39 | 0 |
| `baghawi-tayba-1417` | 5,969 | 50 | 10 |
| `qurtubi-misriyya-1384` | 5,989 | 39 | 1 |
| `bahr-fikr-1420` | 5,988 | 41 | 0 |

(207 ayahs of one or two words are not tested.)

- **No heading is missed** in the Kashshaf, al-Razi, al-Qurtubi or al-Bahr: every heading-like title
  tag is read. The one heading-like line outside a title tag is a cross-reference in al-Razi's text.
  Their ayahs "not in" their passage (Kashshaf 7, al-Qurtubi 1) are `nearby` ayahs the work has no
  heading for, and they are not printed in the passages around either.
- **al-Tabari:** 104 are his lemma headings (the ayah's words come in the passage before; known).
  26:110 and 26:179 repeat 26:108 and are not explained again; 26:28, 73:3 and 96:6 open in the next
  passage, and 70:11 nowhere near (Shamela's anchors).
- **Ibn Kathir:** 2:125 is printed split by his comments, in the passage of 2:124; 38:49 in part in
  38:45-48.
- **al-Baghawi, refrains:** all 10 sit next to an ayah whose words repeat a few ayahs away:
  surah 55's refrain (55:22, 35, 37, 58, 60, 62), 77:27 and 77:33, 54:38, and 18:91 (18:89 = 18:92).
  `find_ayahs` gave a repeated ayah the copy printed for its twin, so a cut landed on the wrong side.
  **Applied 2026-12-23 (the user's yes; `tafsir_places.find_ayahs`, t01 0.9):** an ayah with the
  same words as another of its surah within 10 ayahs (64 ayahs, in surahs 2, 18, 26, 37, 54, 55, 77,
  84, 109; `repeated_nearby`) does not anchor the chain of printings; it is placed afterwards between
  its neighbours. 8 of the 10 are fixed: surah 55 regrouped as the print groups it, 18:91-94,
  77:26-32 (and 109:4-6); 54:38 and 77:33 stay. With any repeat, however far, 37:124-128 and
  56:11-16 also changed in a dry run, though they were right: hence the 10.
- **Spelling differences** between a copy's spelling and the mushaf's: "al-layl" with three lams,
  "haythuma" and "ba'dama" written as one word, an open ta written as ta marbuta, "ha huna" as two
  words. The finder missed an ayah printed so, though most fall inside a run of found ayahs (of the
  ayahs not found, a match scoring 0.9 or more: Ibn Kathir 19 of 27, al-Baghawi 25 of 42).
  **Applied 2026-12-23 (the user's yes, t01 0.9):** an ayah still not found takes a printed spot
  between its neighbours where its words are, with exactly these differences set aside
  (`tafsir_places.loose`: words joined, a word's last ta read as ha, three lams as two). Different
  readings (37:130 "Al Yasin") are not matched.
- **The result of both** (the text unchanged: t01's proof passed):

| Edition | Passages | Ayahs found in the text | Ayahs on the nearest passage | Keys changed |
| --- | ---: | ---: | ---: | --- |
| `ibnkathir-tayba-1420` | 2,186 to 2,188 | 6,002 to 6,022 | 10 to 7 | new 2:144, 2:148; 37:133-137 to 37:133-138 |
| `baghawi-tayba-1417` | 2,266 to 2,261 | 5,987 to 6,016 | 51 to 36 | surah 55, 18:91-94, 44:38-43, 77:26-32, 109:4-6; new 2:144, 2:150, 2:181, 4:91 |

  Opening not in its passage after: Ibn Kathir 2:125 and 38:49, al-Baghawi 54:38 and 77:33.
  Quotations (t03, placed per passage): al-Baghawi 23,547 to 23,558; Ibn Kathir 27,847, 17 moved with
  their passages. The first dry run, shown to the user before the yes, tested only words written as
  one or two: its letter rules compared Latin letters with Arabic keys. The full rule adds 37:138
  ("wa bi-l-layl") and 44:43 ("shajarat") to a range.

**The surah page** (app, 2026-12-23, `surah_intro.dart`): a tap on a surah's name opens it, from the
page view's title and the band where a surah starts, and from the ruku view's title and the name over
a surah's first ayah. It gives the surah's number, names, Meccan or Medinan, ayahs and first page,
then each work's `S:intro` passage: whole when short (al-Bahr's and al-Tabari's are only the title
line), else its opening paragraphs (about 600 characters) and "Read on". A tap opens the passage
screen, whose next passage is the comment on ayah 1. The QUL works have no surah introductions.

## English and Urdu tafsirs from QUL (imported 2026-12-22)

The user's request (2026-12-22): Wahiduddin Khan's tafsir in English and Urdu from QUL, and Maariful
Quran too. The user downloaded the three SQLite files to `data/raw/tafsir/tarteel/` (QUL's
downloads need an account).

| Edition | Work | QUL resource, version | Passages (groups) | On one ayah | Largest | Ayahs continued |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `tazkirulquran-en-qul` (replaced 2026-12-23 by the print's text, below) | Tazkirul Quran, Maulana Wahiduddin Khan (d. 2021), English | tazkirul-quran-maulana-wahiduddin-khan-english, 1697223362 | 1,952 | 475 | 33 | 113 |
| `tazkirulquran-ur-qul` (replaced 2026-12-24 by the print's text, below) | the same, Urdu | tazkirul-quran-maulana-wahiduddin-khan-urdu, 1697223906 | 1,558 | 206 | 214 | 258 |
| `maarifulquran-en-qul` | Maariful Quran, Mufti Muhammad Shafi (d. 1396 AH), English | maarif-ul-quran, 1697223421 | 3,037 | 1,892 | 26 | 40 |

- **QUL's format.** One table `tafsir`, one row per ayah (6,236 in each file). A group's text and its
  ayahs (`ayah_keys`, `from_ayah`, `to_ayah`) are on its first row; the group's other rows are empty and
  point to it (`group_ayah_key`). `t04_qul_tafsir_import.py` reads this strictly and stops on any row
  out of place.
- **The text is QUL's, unchanged:** HTML included. Tags: `<p>` (with a `lang` attribute QUL seems to
  have guessed: Urdu paragraphs say `ur`, but also `sd`, `fa`, `ps`; English ones say `en`, a few `ca`,
  `mt`), `<br>` (Maariful Quran, 246), and `<quran ref="/s/a-b">` around a Quran quotation (Tazkirul Quran:
  37 English, 187 Urdu). Also stored as they are: Maariful Quran's 1,931 tabs and 6,602 zero-width
  non-joiners, and the Urdu's 483 no-break spaces. There is no line break in any text, so each passage
  is one line of its file.
- **Files** (as t01 writes, so t02 reads both alike): `data/text/tafsir/<edition>/NNN.md`, one record per
  group, headed by its key; `links.csv`; `edition.json` with `language` (`en`, `ur`), which the app reads.
  `editions.csv` has a row for each (`ayahs_by` = `qul_groups`, `shamela_id` empty). t01 now keeps rows
  it did not write.
- **The proof:** the files give back every group's text character for character, and every ayah its
  QUL group. Read back from disk too.
- **Groups that run on past a surah's end.** QUL puts a few groups across a surah boundary. A key cannot
  cross a surah, so the key is the group's range in the surah where it starts, and the next surah's
  ayahs are linked to it as `continued` (a new `how` in `links.csv`; t02 checks that such a link starts
  at the surah's first ayah, runs on without a gap, and points to a passage of an earlier surah).
  - English Tazkirul Quran, 15: 57:29, 64:15-18, 71:27-28, 78:36-40, 81:20-29, 82:13-19, 84:25, 86:4-17,
    87:4-19, 88:22-26, 89:28-30, 90:11-20, 92:17-21, 95:7-8, 109:2-6.
  - Urdu Tazkirul Quran, 7: 34:51-54, 62:9-11, 63:9-11, 82:1-19, 84:1-25, 96:1-19, 100:1-11.
    **These texts are on the wrong ayahs** (see the prints below), in both languages, and 29 more in the Urdu.
  - Maariful Quran, 23, most of them one or two ayahs at a surah's start: 8:75, 14:48-52, 23:118, 25:77,
    26:224-227, 27:91-93, 28:88, 29:69, 30:55-60, 31:34, 33:73, 38:86-88, 39:74-75, 40:85, 42:52-53, 43:89,
    44:56-59, 45:28-37, 63:10-11, 70:33-44, 81:19-29, 87:18-19, 91:14-15.
- **Database and bundle:** t02 v0.5, the four Shamela works unchanged; `tafsir.sqlite` 144.9 to 167.9 MB.
- **In the app:** the three works are rows in the Verse screen's Tafsir section, after the classical
  four (ordered by the author's death). The passage screen draws QUL's HTML with `qul_text.dart`: a
  paragraph per `<p>`, a line per `<br>`, every other tag hidden, the HTML entities shown as their
  characters; a `<quran>` quotation in the accent colour with a label of its ayahs that opens the
  ayah. English left to right at the English text size; Urdu right to left in Noto Nastaliq Urdu. An
  ayah linked `continued` says "with the end of the surah before". Tests: `test/qul_text_test.dart`,
  `tests/test_t04_qul_tafsir_import.py`.
- **Not done:** the font of Arabic without markup in Maariful Quran, and comparing it with a print: issue 44
  in the tracker.

### The English Tazkirul Quran from the print's PDF (imported 2026-12-23)

The user's decision (2026-12-23): the print is the source, with its edition named; QUL's copy is the
cross-check. `tazkirulquran-en-goodword-2016` replaced `tazkirulquran-en-qul` (its last version is in commit
d192bac; QUL's file stays in `data/raw`).

- **The print:** *The Quran: English Translation, Commentary and Parallel Arabic Text*, translation and commentary
  by Maulana Wahiduddin Khan, ed. Farida Khanam, Goodword Books, first published 2011, reprinted 2016, ISBN
  978-81-7898-746-0. The publisher's PDF has 1,795 pages and a real text layer. A printed page number is the
  PDF's page less 21: use printed numbers when talking about a page.
- **How it is read:** `pdf_text.py` (standard library only) gives every character with its font, size and
  place; `t05_tazkir_print_import.py` tells the translation, the ayah numbers, the notes' letters and the notes
  apart by size. Its first lines describe the page and the stored format.
- **What is stored:** the 1,963 notes in 4,277 paragraphs, with the printed page, the note's letter, the italics,
  and the 47 line-end hyphens that only split a word (`<hyphen/>`) as tags the app hides or draws. Left out: the
  introduction and chronological table before the Quran, the translation and Arabic, the index after it.
- **The proof:** the files give back every paragraph of every note exactly; the 6,235 printed ayah numbers are the
  Quran's, in order (1:1 has none); every page's printed number fits. As a one-off check, another reader
  (`pdftotext`) found 47,114 of 47,136 strings of up to eight words on the same page; 21 of the other 22 are on
  printed page 221 (below).
- **A note's ayahs** run from the last note's letter to its own. A note of 20 words or fewer whose letter is inside
  an ayah explains a word there, and does not end the group. 20 notes whose letter is missing in the translation,
  4 letters without a note and 2 wrong letters were settled one by one, from reading them (`PLACED`,
  `NOT_NOTES`, `READ_AS` in t05). `markers.csv` has every letter's place in the translation.
- **85 ayahs have no note after them,** at the ends of 14 surahs: 57:29, 64:15-18, 71:27-28, 78:36-40, 81:20-29,
  82:13-19, 84:25, 86:4-17, 87:4-19, 88:22-26, 89:28-30, 90:11-20, 92:17-21, 95:7-8. They open the surah's last
  note, `nearby`. QUL had put the next surah's first note there: 15 texts on the wrong ayahs (109:2-6 too, which
  the print's one note on surah 109 covers).
- **Printed page 221 (4:58-60) was changed by the publisher in the PDF:** white boxes cover the old text, and the
  page is set again on top. One sentence differs: the old text, and QUL's, say what Muslims *must* do if they can
  form a government; the text on top says what they *could* do. **The old text is stored** since t05 1.1: the user's
  printed copy, the 2024 reprint, has it word for word (2026-12-25).
- **Against QUL's 1,952 texts:** 1,886 are word for word the same (case and punctuation not compared). 24 notes are
  not in QUL, most of them second notes on an ayah. QUL has 6 short texts the print lacks ("See note to 2:191" at
  3:195, 4:74, 8:12, 8:63-65, 9:123; a gloss at 2:34). About 18 are worded differently. QUL's group ends on another
  ayah than the print's letter in about 40 places. Every difference:
  `output/reports/t05_tazkir_vs_qul.csv`.
- **In the app:** `qul_text.dart` draws the italics and shows several spaces as one; the page is "p. 221", with no
  volume.
- **Maariful Quran does not have this fault** (checked 2026-12-24 by the references in its texts): the 23 groups that run
  past a surah's end hold the comment on the surah where they start, and the next surah's first ayahs have none of their
  own; no key looks like one that lost a digit.

### The Urdu Tazkirul Quran from the print's PDF (imported 2026-12-24)

The user's decision (2026-12-23): the print is the source for the Urdu too, QUL's copy is the cross-check.
`tazkirulquran-ur-goodword-2023` replaced `tazkirulquran-ur-qul` (its last version is in commit d192bac; QUL's file
stays in `data/raw`).

- **The print:** Goodword Books, first published 1985, reprinted 2023, ISBN 978-93-91969-29-5. The publisher's PDF
  (https://cpsglobal.org/sites/default/files/2026-05/Urdu%20Tazkeer-ul-Quran.pdf, in `data/raw/tafsir/cpsglobal/`) has
  1,493 pages, 489 of them stored sideways. The number printed on a page is the PDF's page less 1
  (the user found it, 2026-12-28; until then the app gave the PDF's page). All 1,475 pages of the Quran and its comments
  were read, from the figures drawn in their running heads: no exception. The tables in `data/overrides/` and the
  reports of `t06` and `15` name the PDF's page, everything in `data/text/` the printed one.
- **The PDF has shapes, not letters.** The Urdu is in InPage's Nastaliq: each character is a whole joined piece of a
  word. Arabic quotations, English words and most numbers are only outlines, and 13 pages are outlines altogether.
- **How the letters were read:** once, shape by shape, into three tables in `data/overrides/tazkirulquran-ur/`:
  `letters.csv` (4,063 shapes: 2,494 by lining the print up with QUL, 1,569 by looking at the shape), `placed.csv` (words
  pieced together from strokes, and outlined words, by their place) and `outlined_pages.csv`. A shape whose reading QUL
  never confirms was checked by the words it makes. `t06_tazkir_urdu_print_import.py` and `urdu_print.py` do the rest;
  their first lines describe the tables, the page and the stored format.
- **What is stored:** 1,600 comments in 4,364 paragraphs, with the printed page. The last paragraph is the author's date
  line (page 1491). Left out: the introduction, the translation and Arabic, the ornament at the end.
- **The proof:** every one of the 768,295 shapes and every row of the tables is used once, in the print's order; the
  files give that text back exactly; the 6,236 ayah numbers are read in order. Every ayah has its comment.
- **The spaces between words are ours.** The PDF does not store them. Of the places between two pieces of a word or two
  words, 358,889 are settled by the letters (a joining letter that ends a shape ends a word, and so does a tanween),
  378,272 are as in QUL's copy, 1,511 as in QUL's though the count of words says otherwise, 1,862 not as QUL has them
  (slips of its typing: words run together, a word cut in two), and 33,633, where QUL has no such text, are by the count
  of words. The 469 closest
  calls are in `output/reports/t06_tazkir_urdu_spaces.csv`. On texts left out of the count, about 2% came out
  unlike QUL's copy; most of these are phrases QUL itself writes both ways. Rare names are the likeliest to be wrong.
  29 words that came out cut in two, at 36 places, are now listed in `one_word.csv` and kept whole (t06 1.2, the user's
  yes, 2026-12-25). They were found by looking at every word that stands beside a single letter, and at every pair of
  words that makes a known word.
- **Against QUL's 1,558 texts:** all are in the print; 1,318 comments are letter for letter the same, 237 differ, and 45
  are not in QUL. The print has about 79,000 letters more: the reprint adds whole passages, many of them references and
  hadith texts, most in the late surahs. Five passages are only in QUL (3:59-63, 5:27-29, 6:40-41, 40:26-27,
  surah 114). Every difference: `output/reports/t06_tazkir_urdu_vs_qul.csv`.
- **QUL's Urdu was on the wrong ayahs in 36 places,** all right now:
  - 29 texts (57 ayahs) whose key lost a digit, so that a comment on 22:10 is at 2:10, 23:11 at 2:11, 71:20 at
    7:20, 100:11 at 10:11. They are at 2:8-10, 2:11, 2:104, 3:10, 3:11, 3:14-16, 3:100-101 (this one matched by half
    only), 4:11, 4:12, 4:15-16, 5:7-10, 5:18, 6:7-10, 6:12, 7:1-7, 7:10-14, 7:16, 7:17, 7:19, 7:20, 8:17, 8:20-22, 8:26,
    9:20, 9:21, 10:11, 21:71, 24:43-44, 26:83-86.
  - the 7 groups across a surah's end. From reading the start of each, the text belongs to the last surah the
    group reaches: 34:51-54 is on 35:1-2, 62:9-11 on 63:1-3, 63:9-11 on 64:1-4, 82:1-19 on surah 83, 84:1-25 on
    surah 94, 96:1-19 on 97, 100:1-11 on 102.
- **58 words were misread at first and repaired on 2026-12-24** (t06 1.1, the user's yes; before-and-after with the
  print's picture: `output/reports/t06_tazkir_urdu_repairs.html`). The check against QUL could not see them: they stood in
  passages QUL lacks, or were vowel marks, which it does not compare. Three Quran quotations had lost a letter (9:113 on
  p. 514, 17:65 on p. 757, 56:25 on p. 1381), seven Urdu words had a wrong letter or two letters in the wrong order (p. 253,
  435, 714, 928, 1419, 1442, 1487), and the rest were marks, the dots of a final ye, spaces and a comma.
- **Two more of the import's own mistakes, repaired on 2026-12-25** (t06 1.2): a line of the comment on 34:48-50 (p. 1100)
  had been taken for translation and left out, and one word of the comment on 27:70-75 (p. 995) had its pieces in the
  wrong order. No other line was lost, and no other word has its pieces in an order that QUL's copy contradicts.
- **What was looked at again then:** all 228 vowelled passages against enlarged pictures of the print, all 262 shapes and
  131 pieced words that QUL never confirms, and every marked letter against QUL. The import now stops if a pieced word has
  other vowel marks than the shapes drawn for it, or if a text has its marks in an order Arabic never has. **Not checked by
  a person against the paper copy.** A plain (unvowelled) word that QUL has in the same letters counts as confirmed.
- **Printed on top of a letter, left out:** a second small alif over the alif of a word on p. 1136.
- **Likely misprints, stored as printed** (issue 31 in the tracker): "cony" (p. 360), "Desius" (p. 775), "commonsense" (p. 1044), "membrance"
  (p. 1158). In the Urdu, the reference (8:29) on p. 1488: the words quoted before it are 8:39 (the enlarged print shows a
  2). Of the 16 references that follow a vowelled quotation of three words or more, it is the only one that does not fit.
  Also in the Urdu, found on 2026-12-25: a letter too many before a word at 11:64-68 (p. 587), and the h of "hai"
  missing at 11:87 (p. 593) and 25:20 (p. 945).
- **No link to the PDFs' pages** (the user, 2026-12-25): the English PDF is the 2016 reprint, and it differs from the
  later book on p. 221.
- **Gone with QUL's copy:** its 187 marked Quran quotations (the coloured ones with a label that opens the ayah). The
  print's own references, such as (15:9), are in the text.

## In short

- **Import first:** al-Tabari’s *Jami’ al-Bayan* from al-Turki’s edition (Dar Hajr 2001), then Ibn Kathir, al-Zamakhshari, al-Razi and Ibn ‘Ashur.
- **Source:** Shamela 4, as for the hadith commentaries. It has every print that matters, keeps the print’s pages, and keeps the editors’ footnotes apart from the author’s text. OpenITI and Quranpedia are the same typed texts and serve as checks.
- **Matching works.** Six Shamela copies mark which ayahs each passage explains, for every ayah. In four (Kashshaf, Razi, Ibn ‘Ashur, one Ibn Kathir) the ayah’s opening words are in its passage 99.5% of the time; after al-Turki’s Tabari anchors, 93%. The same test on an unrelated ayah passes 1–2% of the time.
- **Downloaded, not imported:** 42 copies of the five works, 0.94 GB, in `data/raw/tafsir/`, every file checked against its published checksum.
- **For you to decide:** the questions at the end, chiefly which Ibn Kathir edition and how a passage on several ayahs is keyed.

## What was downloaded

Every copy of the five works from three sources is in `data/raw/tafsir/`: 42 copies, 0.94 GB, each file checked against the checksum its server publishes. Nothing is imported.

| Source | Folder | What | Pinned to |
| --- | --- | --- | --- |
| Shamela 4 (the Hugging Face export of the full Shamela database) | `shamela4/<book>/` | 9 books: every edition Shamela has of the five (Tabari 2, Kashshaf 1, Ibn Kathir 4, Razi 1, Ibn ‘Ashur 1). Pages with Shamela’s vowel marks, the print’s volume and page, the editors’ footnotes in a field of their own, the table of contents, and the print card | Dataset revision `07554bee` (2026-05-19) |
| Shamela 4, shared files | `shamela4/_meta/` | Shamela’s numbering of the 6,236 ayahs, and its links from tafsir pages to ayahs | the same |
| OpenITI | `openiti/<repo>/...` | 27 versions of the five works (every version OpenITI has), each with its description files. No vowel marks | each repository’s commit on 2026-12-19 |
| Quranpedia | `quranpedia/` | 6 per-ayah dumps (Tabari, Kashshaf, Ibn Kathir twice, Razi, Ibn ‘Ashur), with the dumps’ manifest and licence | dumps version 2026-12-16 |

- **The list** is `data/overrides/tafsir_copies.csv`; `code/pipeline/tafsir_download.py` fetches it again and stops on any checksum mismatch. `data/raw/tafsir/manifest.json` lists every file with its SHA-256, and `data/raw/SOURCES.md` has the checksums.
- **Not downloaded:** print scans (archive.org, Wikisource; 0.3 to 6 GB a work, one PDF per volume), QUL (needs an account), altafsir.com and tafsir.app (no bulk download). They are described under Digital sources.

## The five works and their prints

Every digital copy follows a named modern print, and Shamela keeps that print’s volumes and pages. “Shared” is the share of one copy’s 5-word sequences found in the other (letters only, a 1-in-16 sample): above 0.95 means the same typed text.

### al-Tabari (d. 310), *Jami’ al-Bayan*

Prints: al-Maymaniyya 1321 AH and Bulaq 1323–1330 AH (30 parts each); al-Halabi 1373/1954; **Mahmud Shakir**, with hadith notes by Ahmad Shakir (Dar al-Ma’arif 1374–1388/1954–1969, 16 vols), which numbers every report but stops at Ibrahim 14:27; **‘Abd Allah al-Turki** with Dar Hajr (1422/2001, 26 vols), the edition scholars prefer for the whole text.

| Copy | Print it follows | Notes |
| --- | --- | --- |
| Shamela 7798 | al-Turki, Dar Hajr 2001 | Newly typed from al-Turki (the card says so). Shamela’s ayah anchors for all 6,236 ayahs; al-Tabari’s own lemma headings. 0.31 vowel marks per letter |
| Shamela 43 | Dar al-Tarbiya wa al-Turath, Mecca, 24 vols, undated | Vols 1–16 are a photo of Shakir (to 14:27), vols 17–24 the Halabi text retyped without credit. Often mislabelled “Mu’assasat al-Risala 2000, ed. Ahmad Shakir”. 0.10 marks per letter |
| Quranpedia 4 | Labelled “Mu’assasat al-Risala 2000, ed. Ahmad Shakir” | The Shamela 43 text (0.97 shared), tagged ayah by ayah |
| OpenITI (5 versions) | Shamela 43 (0.98 shared); an older typing of al-Turki (0.78 with Shamela 7798); three more (JK, Shia, altafsir.com) close to each other | No vowels |

### al-Zamakhshari (d. 538), *al-Kashshaf*

Prints: Calcutta 1856–59 (Nassau Lees); Bulaq; **Dar al-Kitab al-‘Arabi, Beirut, 3rd printing 1407/1987, 4 vols** (ed. Mustafa Husayn Ahmad), a reprint of an older setting with four works in its margins; al-‘Ubaykan 1418/1998, 6 vols. No edition yet collates the manuscripts properly.

| Copy | Print it follows | Notes |
| --- | --- | --- |
| Shamela 23627 | Dar al-Kitab al-‘Arabi 1407 | The margins are in the footnote field (31% of the words): Ibn al-Munayyir’s *al-Intisaf*, Ibn Hajar’s *al-Kafi al-Shaf* (sources of the hadith), al-Marzuqi’s gloss and his *Mashahid al-Insaf* (sources of the verses). The editor’s ayah headings, each with the ayah’s full text |
| Quranpedia 346 | The same | 0.97 shared with Shamela |
| OpenITI (5) | Shamela 23627 (0.98); JK and ShamAY are one other text (0.99) | No vowels |

### Ibn Kathir (d. 774), *Tafsir al-Qur’an al-‘Azim*

Shamela has the four prints that matter; they differ in 7–14% of their sequences.

| Copy | Print it follows | Notes |
| --- | --- | --- |
| Shamela 8473 | **Sami al-Salama, Dar Tayba, 2nd printing 1420/1999, 8 vols** | The preferred text; the 2nd printing corrects the 1st. Quranpedia 136 (0.95) and OpenITI Shamela0008473 (0.94, checked by OpenITI against the printed PDF) are this text |
| Shamela 1503 | Dar Ibn al-Jawzi 1431, 7 vols (Abu Ishaq al-Huwayni to 2:141, then Hikmat Bashir Yasin) | Shamela’s ayah anchors for all 6,236 ayahs |
| Shamela 23604 | Dar al-Kutub al-‘Ilmiyya 1419/1998, 9 vols (notes by Muhammad Husayn Shams al-Din) | The editor’s ayah headings. Quranpedia 331 (0.94) and OpenITI Shamela0023604 are this text |
| Shamela 1509 | Qurtuba and Awlad al-Shaykh 1421/2000, 15 vols (collated with the Azhar manuscript) |  |

### Fakhr al-Din al-Razi (d. 606), *Mafatih al-Ghayb*

Prints: Cairo 1278 AH; al-Matba’a al-Bahiyya al-Misriyya 1357/1938, 32 parts; **Dar Ihya’ al-Turath al-‘Arabi, 3rd printing 1420, 32 vols**; Dar al-Fikr 1401/1981. No critical edition. Shamela 23635, Quranpedia 352 and all six OpenITI versions are one text (0.91–1.00 shared); Shamela’s follows Dar Ihya’ 1420 and is fully vowelled (0.80 marks per letter).

**Not all of it is al-Razi’s.** He died before finishing. Al-Mu’allimi’s study gives him the start to the end of al-Qasas, al-Saffat to al-Ahqaf, al-Hadid, al-Mujadila, al-Hashr, and al-Mulk to the end; the rest he gives to al-Khuwayyi (d. 637). Others name al-Qamuli (d. 727). The print presents it all as al-Razi’s.

### Ibn ‘Ashur (d. 1393/1973), *al-Tahrir wa al-Tanwir*

It came out in parts from 1376 AH (1956–57) and complete as **al-Dar al-Tunisiyya li-l-Nashr, Tunis, 1404/1984, 30 parts**, the print readers prefer. Dar Sahnun (1997) and a Beirut printing (2000) are retyped; Dar Sahnun is said to have changed the Quran text from Qalun’s reading to Hafs (not confirmed). Shamela 9776 follows Tunis 1984 and is fully vowelled (0.81); Quranpedia 184 and the four OpenITI versions are the same text (0.90–0.99).

Sources: Shamela’s print cards (in each book’s `book_metadata.json`); [shamela.ws/book/43](https://shamela.ws/book/43), [/7798](https://shamela.ws/book/7798), [/23627](https://shamela.ws/book/23627), [/8473](https://shamela.ws/book/8473), [/9776](https://shamela.ws/book/9776); [al-Mu’allimi on al-Razi’s tafsir](https://ar.wikisource.org/wiki/%D8%A8%D8%AD%D8%AB_%D8%AD%D9%88%D9%84_%D8%AA%D9%81%D8%B3%D9%8A%D8%B1_%D8%A7%D9%84%D9%81%D8%AE%D8%B1_%D8%A7%D9%84%D8%B1%D8%A7%D8%B2%D9%8A); scholars’ views on editions from the [mtafsir.net](https://mtafsir.net) forum.

## Digital sources

Shamela 4 is the text to use, as for the hadith commentaries: the same typed texts as everyone else, plus vowels, the print’s pages and the editors’ footnotes kept apart. Quranpedia is Shamela’s pages tagged with ayahs, and it is the one ready-made ayah map for the Shakir/Halabi Tabari.

| Source | Has the five | Unit | Vowels | Print named | Bulk download | Terms (facts only) | Use |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Shamela 4 via [Hugging Face](https://huggingface.co/datasets/AuthenticIlm/Shamela4_Full_DB) | All, every edition (273 books on the tafsir shelf) | Print page; ayah headings or anchors in some books | Yes, Shamela’s | Yes, a card per book | Yes, pinned revision | “Research and personal use”; respect editors’ rights | **Text** |
| [OpenITI](https://github.com/OpenITI) | All, 4–7 versions each | Print page (page markers) | None | In some `.yml` files | Yes (git) | Markup CC BY-NC-SA | Check |
| [Quranpedia dumps](https://quranpedia.net/dumps?lang=en) | All (Ibn Kathir twice) | Shamela’s pages, each tagged with the ayahs it explains; print volume and page kept | As Shamela | Publisher and year | Yes, checksummed | Free in apps; republishing the data needs credit and the dump version | **Ayah map** for Tabari (Shamela 43) |
| [QUL](https://qul.tarteel.ai/resources/tafsir) | All | One ayah or a group | Not stated | No | JSON and SQLite, free account | “Licence: not yet confirmed” | Not downloaded: needs your account |
| Quran.com API | Tabari, Ibn Kathir (not the other three) | Ayah | Not stated | No | API keys only | No redistribution of raw data | No |
| GitHub: [spa5k/tafsir\_api](https://github.com/spa5k/tafsir_api), [qortoba/tafsirs](https://github.com/qortoba/tafsirs) | All | Ayah or range | Not stated | No | Yes | MIT for the code; data from QUL, or unsourced | No |
| altafsir.com, tafsir.app, quran-tafsir.net, quran.ksu.edu.sa | All (KSU: Tabari, Ibn Kathir) | Ayah pages | Not measured | quran-tafsir.net only | No | None found | No. OpenITI’s “Tafsir0NNNN” versions are altafsir.com’s text (OpenITI’s notes) |
| Print scans: [archive.org](https://archive.org), Arabic Wikisource | Shakir Tabari (1.5 GB), al-Turki (0.4 GB), Bulaq Tabari, Kashshaf, Salama’s Ibn Kathir, Razi (Bahiyya, Dar al-Fikr; 4–6 GB), Tunis 1984 Ibn ‘Ashur | Page images | Print | Yes | Yes | Varies | **Checking** against the print; not downloaded |

- **Shamela’s ayah links** (`tafsir_xrefs`) exist for only 14 tafsir books. Among the five: al-Turki’s Tabari and the Ibn al-Jawzi Ibn Kathir, all 6,236 ayahs each, matching the anchors in their text 6,236 of 6,236.
- **Quranpedia’s text is Shamela’s:** its units equal Shamela’s pages in number (Razi 6,230 and 6,230; Ibn ‘Ashur 11,044 and 11,044) and share 0.95–0.99 of the text. Its Tabari ayah tags agree with the ayahs that page quotes: 29,800 of 36,387 quotes fall in the page’s tagged ayahs (82%), against 27 when the tags are shifted 37 ayahs. Its Salama Ibn Kathir is tagged for only 2,094 ayahs and is not usable as a map.
- **Waqfeya** could not be searched (its search needs a browser); nothing there is confirmed.

## How each copy marks the ayahs, and how well that matches our keys

Six of the nine Shamela copies say which ayahs each passage explains, for every ayah of the Quran; in four of them the mark is right 99.5% of the time. Two more can be placed from their Quran quotes. Shamela’s ayah numbers 1–6,236 are ours: its Uthmani text of each equals ours, letter for letter, for all 6,236.

The test: for each ayah, are its first four words in the passage the copy assigns it to? The control asks the same of the ayah 37 places later, so it shows how often the test passes by chance.

| Copy | How the ayahs are marked | Ayahs covered | Opening found in its passage | Control |
| --- | --- | --: | --: | --: |
| Kashshaf (Shamela 23627) | The editor’s heading “\[Sura (n): ayahs a–b\]”, then the full ayahs; 2,982 groups | 6,226 | 6,013 of 6,044 (99.5%) | 62 |
| Razi (Shamela 23635) | The same kind of heading, in the table of contents; 3,414 groups | 6,236 | 5,996 of 6,029 (99.5%) | 97 |
| Ibn ‘Ashur (Shamela 9776) | The same; 3,844 groups | 6,235 | 5,997 of 6,028 (99.5%) | 90 |
| Ibn Kathir, ‘Ilmiyya (Shamela 23604) | The same; 1,901 groups | 6,223 | 5,983 of 6,018 (99.4%) | 79 |
| Tabari, al-Turki (Shamela 7798) | Shamela’s anchor at each ayah (6,236, in order), and al-Tabari’s own lemma headings “the saying on the interpretation of His words ﴿…﴾” (5,091) | 6,236 | 5,614 of 6,029 (93%), in the 400 characters after the anchor | 35 |
| Ibn Kathir, Ibn al-Jawzi (Shamela 1503) | Shamela’s anchor at each ayah (6,236, in order) | 6,236 | 4,240 of 6,029 (70%) after the anchor; many ayahs are printed as a group before it | 24 |
| Tabari, Shakir and Halabi (Shamela 43) | No marks in the text; the table of contents gives the ayah number that starts each lemma (3,727 titles). Quranpedia tags each page with its ayahs | 3,638 from the contents; 6,232 from Quranpedia | 3,018 of 3,564 (85%) on that page or the next | 34 |
| Ibn Kathir, Salama (Shamela 8473) and Awlad al-Shaykh (1509) | None | — | Only from quotes (below) |  |

- **Groups.** Most passages explain several ayahs at once: in Razi 3,414 passages for 6,236 ayahs, in the Kashshaf 2,982. A passage’s key would be its range (`2:1-5`), and each ayah in it points to it.
- **The 0.5% not found** are not yet looked at; some may be prints that number ayahs differently or spell them otherwise.
- **Quran quotes** are a second test, independent of the marks. The Shakir Tabari quotes the Quran in parentheses: 32,278 of its 33,619 quotes of 3 words or more are found in the Quran. Al-Turki’s uses ﴿…﴾: 50,336 of 52,183, and 42,117 of them lie in the passage the anchors give, against 26 by chance. Razi and Ibn ‘Ashur write the Quran without brackets, so only their headings place them.
- **Without marks,** a copy’s quotes still follow the Quran’s order: in Salama’s Ibn Kathir, 12,786 of 22,587 quotes lie within 30 ayahs after the previous one. That places about 4,300 ayahs, too few to rely on: use a marked copy of the same text instead.

## What is inside: isnads, readings, poetry, grammar, questions, introductions, footnotes

The five are five different kinds of book, and the counts show it: al-Tabari is reports with chains, al-Zamakhshari questions and grammar, al-Razi numbered questions, Ibn Kathir reports and hadith, Ibn ‘Ashur language and long surah introductions. None of these is marked up in the text; each is found by its formula words.

| Count in the author’s text | Tabari (al-Turki) | Kashshaf | Ibn Kathir (Salama) | Razi | Ibn ‘Ashur |
| --- | --: | --: | --: | --: | --: |
| Words | 2.83 M | 0.76 M | 1.52 M | 2.92 M | 2.87 M |
| Chain words (*haddathana*, *akhbarana*, *thana*) | 96,721 | 30 | 15,615 | 76 | 26 |
| Numbered reports (paragraph opens “N –”) | none | none | none | none | none |
| Reading words (*qara’a*, *qira’a*, *al-qurra’*) | 6,824 | 1,742 | 1,241 | 3,287 | 3,133 |
| Verse lines in two halves | 1,795 | 604 | 2,234 | 789 | 2,639 |
| Grammar terms (*mubtada’*, *khabar*, *marfu’*, *i’rab* …) | 1,346 | 1,220 | 276 | 1,789 | 3,051 |
| “If you say … I say” (*fa-in qulta*) | 7 | 2,490 | 1 | 71 | 63 |
| “If it is said … we say” (*fa-in qila*, *qulna*) | 3,352 | 41 | 191 | 4,424 | 157 |
| Numbered questions (*al-mas’ala al-ula*, *al-thaniya* …) | 3 | 0 | 0 | 8,082 | 8 |
| Editors’ footnotes, share of all words | 21% | 31% | 12% | 0.2% | 0.6% |

- **Isnads (al-Tabari).** About 97,000 chain words in 2.8 million: nearly every report has its chain. **Shakir numbers the reports** (20,189 numbered paragraphs, rising by one 19,673 times) but only in vols 1–16 of Shamela 43; **al-Turki does not number them**. A report number is therefore not a stable key across the two; a report would be keyed by its ayah and its order in the passage.
- **Readings (qira’at)** are discussed in running prose everywhere; no copy marks them.
- **Poetry** is set as a line of two halves separated by “…” in all copies (Shamela’s layout), so verse lines can be found and marked as quotes; who is quoted is not marked.
- **Questions and answers.** Al-Zamakhshari’s “if you say … I say” appears 2,490 times. Al-Razi numbers his questions under each passage (8,082 for the first four numbers alone) and answers objections with “if it is said … we say”. Both could become sub-passages later; they need no special key now.
- **Surah introductions.** Ibn ‘Ashur opens 113 surahs with an introduction (median 2 printed pages, 232 pages in all), after ten introductory essays at the start of the book. The others open a surah with a few lines (Kashshaf, Razi) or nothing. An introduction is a passage keyed to the surah, not to an ayah.
- **The editors’ footnotes are a separate field** in every Shamela copy, never mixed into the author’s text. What they hold differs:
  - al-Turki’s Tabari: a critical apparatus (“in manuscript M …”, “dropped from …”, 16,000 and 6,600 notes) and the sources of each report;
  - Shakir’s Tabari: Shakir’s notes on the chains and on the earlier print (“in the printed text …”, 4,095);
  - the Kashshaf: the four marginal works of the print, which are commentaries in their own right (Ibn al-Munayyir’s rebuttals, Ibn Hajar’s sources of the hadith, al-Marzuqi’s notes on the verses);
  - Ibn Kathir: sources of the hadith and variant readings of the manuscripts;
  - Razi and Ibn ‘Ashur: a few hundred notes each. Under our design each gets an edition id of its own. The Kashshaf’s margins are better treated as three more works by their own authors, keyed to the same passages.

## Ranking and order of import

Bring in al-Tabari first, from al-Turki’s edition: it is the foundation the other four draw on, al-Turki’s is the edition scholars prefer for the whole text, and Shamela’s copy of it is the best marked of all (an anchor at every ayah plus al-Tabari’s own lemma headings). The order below is by standing and is yours to change.

| Rank | Work | Copy to import | Edition id | Why this copy |
| --: | --- | --- | --- | --- |
| 1 | al-Tabari, *Jami’ al-Bayan* | Shamela 7798 | `tabari-hajr-1422` | The preferred print; anchors at all 6,236 ayahs; Shamela’s ayah links agree with them 6,236 of 6,236 |
| 2 | Ibn Kathir, *Tafsir al-Qur’an al-‘Azim* | Shamela 8473 (Salama) for the text; the ayah map taken from Shamela 1503 or 23604 | `ibnkathir-tayba-1420` | The preferred text, but unmarked. The alternative is to import the Ibn al-Jawzi edition (Shamela 1503, `ibnkathir-ibnaljawzi-1431`), marked at every ayah. A question below |
| 3 | al-Zamakhshari, *al-Kashshaf* | Shamela 23627 | `kashshaf-kitabarabi-1407` | The only copy with the print’s pages and the four marginal works; headings place 99.5% of ayahs |
| 4 | al-Razi, *Mafatih al-Ghayb* | Shamela 23635 | `razi-ihya-1420` | One text everywhere; fully vowelled; headings place 99.5%. Parts are al-Khuwayyi’s, not al-Razi’s |
| 5 | Ibn ‘Ashur, *al-Tahrir wa al-Tanwir* | Shamela 9776 | `ibnashur-tunisiyya-1404` | The Tunis 1984 print readers prefer; fully vowelled; headings place 99.5% |

- **Why this order:** al-Tabari and Ibn Kathir are the two most used commentaries built on reports from the Prophet, the Companions and their successors; al-Zamakhshari is the classic of language and rhetoric; al-Razi the classic of theology and reasoning; Ibn ‘Ashur the leading modern commentary on language and purpose. Ibn ‘Ashur died in 1973 and his complete text was first printed in 1984; the other four died between 310 and 774 AH.
- **The vowels are Shamela’s** (fully vowelled only in Razi and Ibn ‘Ashur; 0.13–0.31 marks per letter elsewhere). As with the hadith commentaries, they are probably added by Shamela and not the print’s. They stay in the stored text and can be hidden in the app.
- **Size:** Tabari 2.8 million words with 0.7 million of footnotes; Razi and Ibn ‘Ashur 2.9 million each; Ibn Kathir 1.5; the Kashshaf 0.76 with 0.34 of margins. All five together are about 11 million words, against 3.5 million for *Fath al-Bari*.

### Check of the cuts (2026-12-22)

The user asked for a spot check of where the passages are cut. For each ayah of 3 words or more, is its opening (4 words, letters only) in the passage its key gives?

| Edition | In its own passage | Not there | Where it is instead |
| --- | ---: | ---: | --- |
| `tabari-hajr-1422` | 5,604 | 425 | previous passage 271, elsewhere in the surah 98, next 6, not found 50 |
| `ibnkathir-tayba-1420` | 5,968 | 43 | not found 43 (spelling) |
| `kashshaf-kitabarabi-1407` | 5,993 | 51 | not found 51 (spelling) |
| `razi-ihya-1420` | 5,971 | 52 | not found 52 (spelling) |

- **Kashshaf and Razi:** the cuts are right. The openings not found are spelled otherwise; 80% or more of their first six words are in the passage's first 400.
- **Tabari:** the cuts are Shamela's anchors, which sit where al-Tabari starts explaining each ayah. His lemma heading often quotes two or three ayahs together, then explains them one by one, so 271 ayahs are quoted in the heading of the passage before their own. Not changed; the quotation links (below) now lead from that heading to the ayah. 26 passages end with "dhikr man qala dhalik" ("those who said so") whose reports open the next passage: left as Shamela's anchors have it.
- **Ibn Kathir: fixed (the user's yes, 2026-12-22).** A passage that opens by printing short ayahs (Ya Sin, Ta Ha, al-'Adiyat 1-3) left them out of its key, because an ayah of one or two words is not looked for by its words: `36:3-7` for a passage printing 36:1-7. `tafsir_places.widen_to_printed` now gives a passage the ayahs whose numbers "(N)" are printed in its opening bracket when no passage has them. 60 keys changed (t01 v0.5, `--replace`), no text; ayahs linked "nearby" 115 to 10.

### Quran quotations (2026-12-22)

`t03_tafsir_quotes.py` finds every Quran quotation in the passages once and writes `quotes.csv` beside them: `place, start, end, mark, surah, ayah, word, to_surah, to_ayah, to_word, how`, with offsets in the passage's stored text. The text is not changed. `t02` copies the file into `tafsir_quote` and checks it; the app colours each quotation and puts a small label of its ayah after it, which opens that ayah's Verse screen.

| Edition | How the copy marks them | Quotations linked | Ayahs quoted | Outside the passage's own ayahs |
| --- | --- | ---: | ---: | ---: |
| `tabari-hajr-1422` | ﴿ ﴾ | 69,895 | 6,161 | 8,776 |
| `ibnkathir-tayba-1420` | ﴿ ﴾, and voweled ( ) | 27,847 | 5,793 | 6,764 |
| `kashshaf-kitabarabi-1407` | no marks; its Quran is voweled | 11,678 | 5,623 | 1,382 |
| `razi-ihya-1420` | no marks | 36,388 | 5,763 | 13,408 |

- **Finding:** words compared by letters only (`tafsir_places.key`). A bracket's words must be a run of Quran words, else its longest opening run of 3 or more (`how` ends `+start`). An unmarked run needs 4 words. The Kashshaf's and Razi's « » hold hadith and sayings, not Quran, and are not used.
- **Placing, in order:** a reference after the quotation ("[al-Baqara: 43]", read past a footnote marker; the surah by its name, which keeps its long vowels so that al-Nisa' and al-Nas stay apart); the passage's own ayahs; the nearest place in its surah; the only place in the Quran. One bracketed word only by the first two; an unmarked run of fewer than 6 words only by the first two.
- **Not linked:** about 2,700 (words not Quran, or more than one place). Counts per edition and rule: `output/reports/t03_tafsir_quotes.md`.
- **Checked by reading:** two samples (53 and 41 quotations, CLAUDE.md's excerpt limits). The faults found became rules: the footnote marker before a reference, the Kashshaf's vowels, 6 words for an unmarked run, a full stop ends a run. No third sample was read after the last rules.
- **Known limits:** a Quran word with no letters left in the key ("aw", "ya") cannot be compared, so a quotation that opens or ends with one is linked from the word beside it. A reading that differs from Hafs in letters (Ibn 'Abbas's "fa-amti'uhu ... thumma idtarruhu") is linked when its letters still match.
- **Size:** `tafsir.sqlite` 128.8 MB to 144.9 MB, with an index by ayah for a later "passages that quote this ayah".

## Other commentaries for later

All of these are on Shamela’s tafsir shelf with a print card and the print’s pages, and most are in OpenITI and Quranpedia too; any of them can be downloaded the same way. None is downloaded yet. Ayah links from Shamela exist only where noted.

| Work | Author (d. AH) | Shamela copy: print | Note |
| --- | --- | --- | --- |
| *al-Jami’ li-Ahkam al-Qur’an* | al-Qurtubi (671) | 20855: Dar al-Kutub al-Misriyya, 2nd 1384/1964, ed. al-Barduni and Atfayyish, 20 parts | The commentary on law. **Imported 2026-12-22** (`qurtubi-misriyya-1384`) |
| *Anwar al-Tanzil* | al-Baydawi (685) | 23588: Dar Ihya’ al-Turath 1418, ed. al-Mar’ashli | The school textbook, largely an abridged Kashshaf; glosses by al-Shihab (1535) and al-Suyuti on the shelf |
| *Ma’alim al-Tanzil* | al-Baghawi (516) | 41: Dar Tayba, 4th 1417/1997, ed. al-Nimr and others, 8 vols; also 12217 (Ihya’ 1420) | Reports, short. **Imported 2026-12-22** (`baghawi-tayba-1417`) |
| *al-Bahr al-Muhit* | Abu Hayyan (745) | 23591: Dar al-Fikr 1420/2000, 11 vols | The card says it was reset from the old al-Sa’ada print, not from manuscripts; grammar. **Imported 2026-12-22** (`bahr-fikr-1420`) |
| *Ruh al-Ma’ani* | al-Alusi (1270) | 22835: Dar al-Kutub al-‘Ilmiyya 1415/1994, 16 vols | The last great classical commentary |
| *al-Muharrar al-Wajiz* | Ibn ‘Atiyya (542) | 23632: ‘Ilmiyya 1422, ed. ‘Abd al-Salam ‘Abd al-Shafi | Andalusian; much used by al-Qurtubi and Abu Hayyan |
| *Tafsir Ibn Abi Hatim* | Ibn Abi Hatim (327) | 8658: Nizar al-Baz, 3rd 1419 | Reports with chains. The card warns that only al-Fatiha–al-Ra’d and al-Mu’minun–al-‘Ankabut survive; the editor filled the rest from Ibn Kathir and al-Durr al-Manthur |
| *al-Durr al-Manthur* | al-Suyuti (911) | 12884: Dar al-Fikr, 8 vols | Reports without chains, with their sources |
| *Zad al-Masir* | Ibn al-Jawzi (597) | 23619: Dar al-Kitab al-‘Arabi 1422, ed. al-Mahdi | Shamela ayah links for 6,091 ayahs |
| *al-Tashil* | Ibn Juzayy (741) | 30186: Dar Tayba al-Khadra’ 1439/2018, 4 vols; also 23626 | Shamela ayah links for 5,093 ayahs; short |
| *Fath al-Qadir* | al-Shawkani (1250) | 23623: Dar Ibn Kathir 1414 | Joins reports and reasoning |
| *Irshad al-‘Aql al-Salim* | Abu al-Su’ud (982) | 1429: Dar Ihya’ al-Turath | Ottoman classic on rhetoric |
| *Madarik al-Tanzil* | al-Nasafi (710) | 1394: Dar al-Kalim al-Tayyib 1419, 3 vols | Short; Hanafi |
| *Tafsir al-Jalalayn* | al-Mahalli (864) and al-Suyuti (911) | 12876: Dar al-Hadith | One volume; ayah by ayah |
| *Nazm al-Durar* | al-Biqa’i (885) | 9098: Hyderabad 1389–1404, 22 vols | On how ayahs and surahs connect |
| *al-Durr al-Masun* | al-Samin al-Halabi (756) | 9057: Dar al-Qalam, ed. al-Kharrat, 11 vols | Grammar of every ayah |
| *al-Basit*; *al-Kashf wa al-Bayan* | al-Wahidi (468); al-Tha’labi (427) | 13231: Imam University 1430, 25 vols; 18686: Dar al-Tafsir 1436, 33 vols | Large modern university editions |
| *Futuh al-Ghayb* | al-Tibi (743) | 20891: Dubai International Holy Quran Award 1434/2013, 17 vols | The great gloss on the Kashshaf |
| *Tafsir al-Manar* | Rashid Rida (1354) | 12304: Egyptian General Book Organisation 1990, 12 parts | Modern; unfinished (to Yusuf) |

Also on the shelf: the early works (Mujahid, Muqatil, ‘Abd al-Razzaq, Sufyan al-Thawri, Yahya b. Sallam), al-Maturidi, al-Mawardi, al-Sam’ani, al-Samarqandi, al-Khazin, al-Qasimi and Ibn ‘Ajiba. Large modern collections (*Mawsu’at al-Tafsir al-Ma’thur*, al-Zuhayli) carry Shamela ayah links too, but are modern works.

## Questions asked before the import

1. **First work.** Al-Tabari from al-Turki’s edition, as ranked? Or the Kashshaf first as a smaller trial (0.76 million words, already in clean ayah groups)?
2. **Ibn Kathir’s edition.** Salama’s text (preferred by scholars, no ayah marks: we would take the ayah map from a marked edition by aligning the two), or the Ibn al-Jawzi edition, marked at every ayah and ready as it is?
3. **Shakir’s Tabari as well?** Shamela 43 carries Shakir’s report numbers (vols 1–16, to Ibrahim 14:27) and his notes on the chains. Import it as a second edition, or keep al-Turki alone?
4. **The key for a passage on several ayahs.** `quran:2:1-5:tabari-hajr-1422` (the range in the key), or the first ayah `quran:2:1:…` with the range stored beside it? Surah introductions would be `quran:2:intro:…` or similar.
5. **The Kashshaf’s margins.** Three works by their own authors (Ibn al-Munayyir, Ibn Hajar, al-Marzuqi) keyed to the same passages, or the print’s footnotes under one edition id?
6. **Al-Razi’s completer.** Mark the surahs al-Mu’allimi gives to al-Khuwayyi, or show the work as the print does?
7. **QUL’s tafsir files.** They need your free QUL account. Download them for a further comparison, or leave them?

## Method and measurements (for the next session)

Everything here was counted by scripts that print only counts, keys and Buckwalter. The scripts (not project code) are in the session notes folder `tafsir-sources-scripts/`, with a README; the key ones are `measure.py`, `tocsec.py`, `toc38.py`, `cmp.py`, `qpunits.py`, `lines.py`. All counts are for the downloaded files in `data/raw/tafsir/`.

### The Shamela 4 files

- Folder `03__` of the Hugging Face export is the tafsir shelf (273 books). Each book: `pages.jsonl` (one row per printed page: `page_id` in reading order, `shamela_page_id`, `part`, `page_num`, `body`, `footnotes`), `toc.jsonl` (`title_id`, `title_text`, `page_id`, parent), `book_metadata.json` (`betaka_text` is the print card) and `manifest.json`.
- Line ends are `\r`, not `\n`. Footnote markers in the body look like `(¬N)`. Honorifics are single code points (U+FDFA and others), as in the hadith commentaries.
- Quran quotes are in U+FD3F … U+FD3E in some books (al-Turki's Tabari, the Kashshaf, Ibn Kathir) and in parentheses in others (Shamela 43).
- `_meta/quran_verses.jsonl`: `id` 1..6236, `body`, `majma`, `amiri`. `majma` equals the text of our ayahs (QPC) letter for letter for all 6,236 (letters only, marks dropped).
- `_meta/tafsir_xrefs.jsonl`: `id`, `key_id` (ayah 1..6236), `book_id`, `page_id`. Here `book_id` is the **Shamela website id** (not the export's folder id) and `page_id` is the book's **`shamela_page_id`**, not the export's `page_id`. 84,430 links for 14 books.
- Inline anchors `<span id="aya-N">` (N = 1..6236, in order) are in two of the five: al-Turki's Tabari (export 2839 = Shamela 7798) and Ibn Kathir, Ibn al-Jawzi (1344 = Shamela 1503). Their pages agree with the xrefs 6,236 of 6,236.

Export folder id and Shamela id of the nine books: Tabari 38 = 43, 2839 = 7798; Kashshaf 6111 = 23627; Ibn Kathir 1344 = 1503, 1346 = 1509, 2994 = 8473, 6094 = 23604; Razi 6118 = 23635; Ibn 'Ashur 3514 = 9776.

| Export id | Pages | Parts | Body words | Footnote words | Vowel marks per letter |
| --- | ---: | ---: | ---: | ---: | --- |
| 38 | 14,577 | 24 | 2,778,767 | 735,457 | 0.10 |
| 2839 | 16,700 | 25 | 2,827,598 | 731,226 | 0.31 |
| 6111 | 2,890 | 5 | 761,893 | 342,707 | 0.145 |
| 1344 | 4,710 | 7 | 1,526,072 | 465,490 | 0.16 |
| 1346 | | | 1,521,442 | 591,648 | 0.16 |
| 2994 | | | 1,521,270 | 206,349 | 0.17 |
| 6094 | | | 1,482,110 | 56,677 | 0.13 |
| 6118 | 6,230 | 32 | 2,915,689 | 7,220 | 0.80 |
| 3514 | 11,044 | 31 | 2,873,844 | 16,147 | 0.81 |

### Matching to our ayahs

- Letters only: marks, tatweel and Quranic annotation signs dropped; long vowels and hamza seats dropped in the key, so the Uthmani spelling of our text and the ordinary spelling of the commentaries agree. Index: every 3-word key of our QPC words, plus Shamela's `body` and `amiri` spellings.
- Headings `[sura NAME (n) : ayahs a to b]` (regex `HEAD` in `measure.py`) are in the body in the Kashshaf and the 'Ilmiyya Ibn Kathir, and only in `toc.jsonl` in Razi and Ibn 'Ashur (`tocsec.py` cuts sections by toc page). Shamela 43 has a toc of surahs with ayah numbers as children (`toc38.py`; sort by `page_id`, the file is not in order).
- The test: is the ayah's first 4 words (letters-only key) inside the section the copy gives it? Control: the same for the ayah 37 places later. Results are in the "How each copy marks the ayahs" table above.
- Unexplained: Ibn Kathir 1344 finds the opening *before* the anchor 2,611 times (ayahs printed as a group, anchors after). Al-Turki's Tabari: 415 openings not within 400 characters after the anchor; not yet looked at.

### Which copies are the same text

`cmp.py`: letters-only 5-word sequences, a 1-in-16 sample by hash; the share of one copy's sample found in the other.

- Tabari: Shamela 38 = OpenITI Shamela0000043 (0.97/0.98) = Quranpedia 4 (0.97). Al-Turki 2839 vs 38: 0.83. OpenITI Shamela0007798 (older typing of al-Turki) vs 2839: 0.78. JK, Shia and Tafsir01001 are close to each other (0.93–0.97).
- Kashshaf: Quranpedia 346 and OpenITI Shamela0023627 = 6111 (0.97–0.98). JK and ShamAY are one other text (0.99).
- Ibn Kathir: Quranpedia 136 = Salama 2994 (0.95); OpenITI Shamela0008473 = Salama (0.94); Quranpedia 331 and OpenITI Shamela0023604 = 'Ilmiyya 6094 (0.94). The four editions share 0.86–0.93 with each other.
- Razi: every copy 0.91–1.00. Ibn 'Ashur: 0.90–0.99.

### Quranpedia dumps

- `tafsir-book-{id}.json.gz`: a list of `{surah, ayah, content: [{text, part, page, ayahs}]}`. **`ayahs` is a comma list of global ayah numbers 1..6236**, not ayah numbers in the surah. A unit is a Shamela page, repeated under each ayah it is tagged with.
- Distinct units and ayahs covered: Tabari 4: 14,581 units, 6,232 ayahs; Kashshaf 346: 2,908 units, 6,215; Ibn Kathir 136: 2,094 ayahs only (tagging broken); Ibn Kathir 331: 6,228; Razi 352: 6,230 units = Shamela's pages, 6,236 ayahs; Ibn 'Ashur 184: 11,044 units = pages, 6,235.
- Tabari 4: of 36,387 Quran quotes (3+ words) placed in the Quran, 29,800 fall in the unit's tagged ayahs; shifted 37 ayahs, 27.

### Features (formula words, letters-only keys)

Counts per export id (rows as in the table above under "What is inside"; Ibn Kathir there is Salama 2994):

| Export id | Chain words | Reading words | *fa-in qulta* | *fa-in qila* | *qulna* | *al-mas'ala al-ula*..*al-rabi'a* | *makki*/*madani* |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 38 | 99,573 | 6,290 | 6 | 11 | 3,325 | 3 | 14 |
| 2839 | 96,721 | 6,824 | 7 | 8 | 3,344 | 3 | 14 |
| 6111 | 30 | 1,742 | 2,490 | 0 | 41 | 0 | 133 |
| 1344 | 15,686 | 1,264 | | 19 | 175 | | 189 |
| 6118 | 76 | 3,287 | 71 | 1,776 | 2,648 | 8,082 | 195 |
| 3514 | 26 | 3,133 | 63 | 5 | 152 | 8 | 407 |

- Numbered paragraphs (`lines.py`, split on `[\r\n]+`): 38 has 20,189, rising by one 19,673 times (Shakir's report numbers, vols 1–16); 2839 has 148 (no numbering).
- Verse lines (two halves separated by dots): 38: 2,279 (and 12,914 lines that are only `* * *`); 2839: 1,795; 6111: 604; 1344: 1,019; 2994: 728, plus 1,506 with a star separator; 6094: 706; 6118: 789; 3514: 2,639.
- Footnote openings: 38: "in the printed text" 4,095, "the reports" 2,861, "see the tafsir of" 1,701, "in the manuscript" 829. 2839: manuscript sigla "in M" 8,523, "in S" 7,618, "dropped from" 6,598, "transmitted by Ibn" 6,213. 6111: "his words" 2,110, "he said" 959 (al-Intisaf), "transmitted by" 925. 1344: "transmitted by al-Tabari" 4,964. 2994: "added from" 4,689. 6118: 447 notes; 3514: 718 notes.
- Surah titles in the toc: Kashshaf 113, Ibn Kathir 1344 106, Razi 114, Ibn 'Ashur 114 (plus 11 introduction titles). Pages between a surah title and its first ayah heading: Ibn 'Ashur median 2, 232 in all; Kashshaf 1 in all; Razi 4.

### OpenITI

- Versions are named by where they came from: `Shamela` (old Shamela), `ShamAY`, `JK` (al-Jami' al-Kabir), `Shia`, `Masaha`, `Rafed`; `Tafsir0NNNN` versions were scraped from altafsir.com and have no page markers.
- mARkdown with `PageVxxPyyy` and `ms` markers; no vowels. Each repository is pinned by commit (`git ls-remote`), recorded in `data/raw/tafsir/manifest.json`.
- Ayah headers: the altafsir versions mark `[s.a]` for some ayahs only (Tabari 2,793, Kashshaf 1,546, Razi 2,148, Ibn Kathir 470, Ibn 'Ashur 2,583). The Shamela-derived versions keep bracket headings (Kashshaf 3,197, Razi ShamAY 6,233, Ibn 'Ashur 2,573).

### Downloading again

    .venv\Scripts\python.exe -I code/pipeline/tafsir_download.py --list
    .venv\Scripts\python.exe -I code/pipeline/tafsir_download.py

The copy list is `data/overrides/tafsir_copies.csv` (42 rows: copy id, work, author's death year, source, ref, note). The script fetches what is missing, checks every file against the checksum its server publishes (Hugging Face LFS SHA-256 or git blob id; GitHub git blob id; Quranpedia's `manifest.json` SHA-256), and writes `data/raw/tafsir/manifest.json`. Pins: HF revision `07554bee488a12955dd5231d08487ae7ce767d1e`; OpenITI 0325AH `515c4814…`, 0550AH `f9d419f2…`, 0625AH `b342ddef…`, 0775AH `6abbc68e…`, 1400AH `f3f054e9…`; Quranpedia dumps version 2026-12-16.
