# Rijal books (narrator biographies): sources and the Taqrib import (2026-12-23)

**Status (2026-12-23):** five works downloaded, every copy; Ibn Hajar's *Taqrib al-Tahdhib* chosen
first and written to `data/text/rijal/taqrib-al-tahdhib/dar-al-rashid-1406/` (`r01_taqrib_import.py`).
Each entry's name forms and facts are in `names.csv` and `facts.csv` beside it
(`r02_taqrib_names.py`); `r03_rijal_db.py` copies it all into the database, and the app shows it (below). The plan for linking
the narrators of the isnads to the entries is `rijal-isnad-link-plan.md`.

All figures were counted with count-only scripts. Excerpts were read under the limits of
`CLAUDE.md`; none is copied here.

## Why these books

The user's approval (2026-12-22): "Start as many sessions needed to import the texts you said will
help", and "We will also link them in the existing text, eg a narrator name in hadith can link to
the books of ilm al rijal." This covers the new type of text. Each choice of an import (which book,
which copy and print, keys) is the user's.

The word-linking research found narrator and scholar names read as ordinary words to be the largest
group of errors that new texts can fix (about 80 of 337 in 2,145 judged words). Since 2026-12-23 a
narrator's name gets no dictionary link at all (`lane-linking-guide.md` 2.3d); narrators link to the
rijal books instead.

## The candidates and their copies

Every copy is in `data/raw/rijal/` (0.68 GB), downloaded by `code/pipeline/r00_rijal_download.py` from
the copy list `data/overrides/rijal_copies.csv`, each file checked against the server's hash and
pinned in `data/raw/rijal/manifest.json`: Shamela 4 from the Hugging Face dataset
`AuthenticIlm/Shamela4_Full_DB` at revision `07554bee488a12955dd5231d08487ae7ce767d1e` (the
biographies shelf, category 26); OpenITI from repositories `0750AH` and `0875AH`, each at the
commit master had on 2026-12-23.

| Work | Shamela 4 copies (book id: print) | OpenITI versions | Entries | Shape |
|---|---|---|---|---|
| Ibn Hajar (d. 852), *Taqrib al-Tahdhib* | **3076: ed. Muhammad 'Awwama, Dar al-Rashid, Aleppo, 1st ed. 1406, 765 pp.** | JK000121 (OpenITI's primary version, reviewed), Shamela0008609, ShamAY0034607, Shia003326Vols | 8,826 numbered | One paragraph per narrator: name, kunya and nisbas, grade, generation (*tabaqa* 1-12), death year, and symbols for the books that cite him |
| al-Dhahabi (d. 748), *al-Kashif* | 1616: ed. 'Awwama and al-Khatib, Dar al-Qibla, Jeddah, 1413, 2 vols | JK000111, Shamela0002171, Shia003276Vols | about 7,180 | Short entries with a few teachers and students; no vowel marks, no footnotes |
| al-Mizzi (d. 742), *Tahdhib al-Kamal* | 1716: ed. Bashshar 'Awwad Ma'ruf, al-Risala, Beirut, 1400-1413, 35 vols | JK000144, Shamela0003722, Shia003241Vols, Sham30K 0003722, 0036601, 0038926 | about 8,045 | Full biographies: every teacher and student, with book symbols; partly vowelled (24 marks per 100 letters); Bashshar's footnotes 5.3 M letters |
| Ibn Hajar, *Tahdhib al-Tahdhib* | 1689: Da'irat al-Ma'arif al-Nizamiyya, Hyderabad, 1st ed. 1325-1327, 12 vols; 1172: Dar al-Ma'rifa 1417; 1175: al-Risala 1435; 1163: Dar al-Birr, Dubai, 1443 | JK000134, ShamAY0034614, Shamela0003310, Shia003328Vols | about 12,000 headings | Ibn Hajar's abridgement of al-Mizzi, with additions; headings as tags |
| al-Dhahabi, *Siyar A'lam al-Nubala'* | 3974: al-Risala, 3rd ed. 1405, 25 vols; 5950: Dar al-Hadith, Cairo, 1427 | JK000151, Shamela0010906, Shamela0022669, Sham30K x5, Shia003283Vols | about 6,000 | Scholars of every field; fully vowelled (69); Shamela's card: the entry headings "are not from the print" |

Other rijal works on the same shelf, not downloaded: Ibn Abi Hatim's *al-Jarh wa-l-Ta'dil* (1615),
al-Dhahabi's *Mizan al-I'tidal* (1465), Ibn Hajar's *Lisan al-Mizan* (4459, 7289), Ibn Hibban's
*al-Thiqat* (1976), al-Bukhari's *al-Tarikh al-Kabir* (890, 108), Mughultay's *Ikmal* (84, 7361),
al-Khazraji's *Khulasa* (1997), al-Dhahabi's *Tadhhib* (8463), Ibn Hajar's *Ta'jil al-Manfa'a* (1521)
and *Tabsir al-Muntabih* (1745), al-Nawawi's *Tahdhib al-Asma' wa-l-Lughat* (3487), Muhammad Tahir's
*al-Mughni fi Dabt al-Asma'* (337, the vowelling of names), Ibn al-Athir's *al-Lubab* (1960, nisbas).

## The user's decisions (omer-Iqbal, 2026-12-23)

- **Taqrib al-Tahdhib first**, alone: imported fully (data/text, database, app view, phone check),
  then the next book is decided.
- **The base text is Shamela 4's copy as it is** (book 3076 = Shamela 8609). The other typings are
  kept as witnesses. Numbers printed twice are listed as likely misprints, not fixed.
- **Keys:** `taqrib-al-tahdhib:dar-al-rashid-1406:<place>`, book:edition:place as for Lisan. The
  place of an entry is 'Awwama's printed number (`...:622`). An entry 'Awwama does not number (a
  cross-reference) is `ref:<place of the numbered entry before it>:<k>`; a number printed a second
  time is `<n>-2` (`...:622-2`).
- **The readings of Abu al-Ashbal's edition** that the copy sets in square brackets stay in the
  stored text; the app shows them **as a variant**: smaller and grey, and a tap says they are the
  reading of Abu al-Ashbal's edition (Dar al-'Asima, 1416).

### Round 2 (omer-Iqbal, 2026-12-23)

- **Taqrib's gaps:** "Yes a commit of its own. As long as it's the same print, it can go in the
  same file. Basically the file represents the actual data our print would have." Pages 1-74: "If
  those are also available from OpenITI then add them too." Findings since: entries 1070 and 1301
  are in Shamela's copy after all (1070 runs on in 1069's line; 1301's number ends p. 164 and its
  text opens p. 165), so the import now cuts them (r01 0.2) and no other copy is needed for them.
  JK000121 is the same print (same pages for 8,818 of 8,819 shared entries, the same skipped pages
  and doubled numbers); it has pp. 73-74 and the start of p. 75, which Shamela's copy lacks (filled,
  a commit of its own). Pp. 1-72 ('Awwama's study) are in no OpenITI copy (the pre-clean JK file
  is the same size as the cleaned one).
- **The next books:** al-Kashif, then Tahdhib al-Kamal ("Ok. Let's do it").
- **al-Kashif** (*al-Kashif fi Ma'rifat man lahu Riwaya fi al-Kutub al-Sitta*, with Sibt Ibn
  al-'Ajami's *Hashiya*, ed. Muhammad 'Awwama and Ahmad Muhammad Nimr al-Khatib, Jeddah: Dar al-Qibla
  and Mu'assasat 'Ulum al-Qur'an, 1st ed. 1413 / 1992, 2 vols): first "Shamela 4 copy as is"; then,
  shown how each copy is typed, **"JK for the text, Shamela for the study"**: OpenITI's JK000111 as
  it is for al-Dhahabi's text (vol. 1 p. 189 to vol. 2 p. 531), and the editors' study (vol. 1
  pp. 1-188), which JK lacks, from Shamela 4's copy (book 1616 = Shamela 2171) as it is, in a commit
  of its own. Why: Shamela's typing of the text lacks entries 95, 233, 649 and 1137, runs 204, 292
  and 540 into the line before, mistypes 5 numbers, has p. 697 twice and three lines twice, repeats
  text inside 162 lines, has 34 "'azza wa-jall" and honorific ligatures stuck into names, runs about
  1,100 cross-references on inside other entries and runs words together; JK puts every checked
  entry on the same page, lacks only the numbers every copy lacks (6497, 6847-6849) and doubles only
  those every copy doubles (5248, 5363, 6567). **Keys:** `al-kashif-al-sitta:dar-al-qibla-1413:<no.>` (the user's own choice; unnumbered
  entries `ref:<no. before>:<k>`, a number printed twice `<no.>-2`, pages vol:page).
- **Isnad links:** "Books first then links. We discuss the design of the links with transparency in
  the app." The link script may be built and measured along the way; nothing is written to
  data/text until the design (and how the app shows why each link was made) is discussed.
- **al-Kashif, after the import** (shown the counts): the 9 page turns JK lacks, "Add from Shamela,
  own commit"; vol. 2's title pages (pp. 1, 3, 4), "Add them, moving the marker" (the marker that
  opens vol. 2 moves from the end of vol. 1's last entry to after them; its own commit). The page
  turns were then found not to be missing (below, "JK and Shamela's pages"): nothing was added for
  them, and the question went back to the user. Shown the 8 places the copies number differently:
  **"Check a scan of the print"**: JK's numbers stay; a scan of the 1413 print is looked for (the user
  asked before any download: file, source, size), the 8 places checked, and the print's numbers shown
  to the user before any marker changes. The OCR of archive.org's `Alkashif_fi_Marifat_Thahabi`
  (6 files, 1.66 MB, the user's yes) gave Shamela's numbers at all 8, and 9 pages of notes alone:
  **"Renumber, add the 9 empty pages"** (below).
- **Tahdhib al-Kamal** (*Tahdhib al-Kamal fi Asma' al-Rijal*, al-Mizzi, ed. Bashshar 'Awwad Ma'ruf,
  Beirut: Mu'assasat al-Risala, 1400-1413 AH / 1980-1992, 35 vols): **"Shamela as is, in the app"**,
  Shamela 4 book 1716 (= Shamela 3722) as it is, the print's vowel marks and Bashshar's footnotes
  kept, shipped in the APK (an estimated 60-80 MB more). OpenITI's JK000144 has no vowel marks and no
  footnote text. **Keys:** `tahdhib-al-kamal:al-risala-1400:<no.>` (the year of vol. 1).
- **Tahdhib al-Kamal's odd numbers** (each checked against a scan of the print first; table and links:
  "Tahdhib al-Kamal: the numbers checked against the print", below): the key is **"the number the
  sequence needs"**, the number between the entries before and after it, "but we need to show somewhere
  that it differs from the print and has been corrected. That's a principle to apply across all
  corrections." A number the print gives to a second entry is `<n>-2` ("are the actual entries under
  these different or are they also duplicates? If entries are different then use -2 for our keys. But
  either we show the actual number in the app or tell the user that the number has been modified"):
  each of the 606 pairs names two different narrators, so -2.

## Taqrib al-Tahdhib: the copy

- **The print** (from the copy's card): *Taqrib al-Tahdhib*, ed. Muhammad 'Awwama, Dar al-Rashid,
  Syria (Aleppo), 1st ed. 1406 AH / 1986, 765 pages, "the book's numbering matches the print". The
  card adds that the copy follows 'Awwama's text and sets the differences from Abu al-Ashbal
  al-Bakistani's edition (Dar al-'Asima, 1st ed. 1416) between square brackets, and that it came from
  al-Durar al-Saniyya (dorar.net).
- **Pages:** 688, the print's pages 75-765, read in Shamela's `page_id` order. The copy skips pages
  616, 741 and 742; the entry numbers run on across each gap, so these are probably blank pages
  (616 is just before the kunya chapter). Pages 1-74 ('Awwama's study and the start of Ibn Hajar's
  preface) are not in the copy: it starts inside p. 75. Pp. 73-74 and the start of p. 75 are filled
  from JK's typing (below); pp. 1-72 are in no copy downloaded.
- **No vowel marks** (205 marks in 804,475 letters), **no footnotes.** The Taqrib spells hard names
  out in words ("with fatha on the first letter"), and these are in the text.
- **Entries:** each starts a line with 'Awwama's number and a hyphen (once, 1070, the copy runs
  it on in the line of 1069; r01 0.2 cuts it there, note "inside a line"). 8,829 numbered entries
  carry 8,825 numbers from 1 to 8,826:
  - **printed again:** 622, 2518, 4391, 6508, each on two narrators. At 622 the second is most
    likely 623, which is missing; the other three are followed by their next number, so they may be
    in the print itself. JK's typing has the same four; the Shia typing numbers differently here.
  - **missing:** 623 (above). (1070 and 1301 were first counted here by mistake: 1070 is inside
    1069's line, and 1301's number ends p. 164 with its text at the top of p. 165. A number counts
    as "without text" only if its record has none.)
  - **in brackets:** 7117 is a whole entry in square brackets, so by the card it is Abu al-Ashbal's.
- **Cross-references:** 3,157 lines start with an empty `[]`: entries 'Awwama leaves unnumbered,
  mostly "Ibn X: he is Y" (3,212 `[]` in all; 55 stand inside a line, so their entry stays in the
  record of that line).
- **Readings of the other edition:** 1,725 square brackets with text inside.
- **Headings:** 243 heading tags (letters, the kunya and women's chapters); 154 start a line and are
  records of their own.

## Taqrib al-Tahdhib: data/text

`r01_taqrib_import.py` (count-only report `output/reports/r01_taqrib_import.md`) writes:

```
data/text/rijal/taqrib-al-tahdhib/
    corrections.csv                    the user's corrections (empty; apply_edits.py adds rows)
    dar-al-rashid-1406/
        vol-01.md                      the records: "## <place>", a blank line, the text
        entries.csv                    seq, key, place, kind, number, page, last_page, heads, note, file
        edition.json                   the edition, the copy (pinned), what was added, what the copy lacks
```

- **Records** (12,141), each cut at the start of a line (or, once, at an entry's number inside a
  line): 8,829 entries `<n>` (and `<n>-2`), 3,157
  cross-references `ref:<p>:<k>`, 154 headings `head:<page>` (`-2`, `-3` on one page), and `intro`
  (the end of the preface).
- **Added, and nothing else:** `<page n="P"/>` where each printed page starts (one volume, so the
  page alone), the record headings, and Shamela's line break (CR) as LF. The proof: the records with
  the markers removed give back the 688 pages character for character, and the source file is the
  one the manifest pinned.
- **`entries.csv`:** `kind` is entry, ref, head or intro; `number` is the printed number in ASCII
  digits; `page` and `last_page` the print's pages; `heads` the heading tags at the start of the
  entry's own line; `note` is "number printed again", "in brackets" or "inside a line" ("number
  without text" is defined but no entry has it now).
- **Corrections** (`text-corrections.md`): a record may differ from a fresh import only where
  `corrections.csv` names it. Any other difference stops the run unless `--replace` (the user's yes).
  A run that would write the same bytes changes nothing.

## Taqrib al-Tahdhib: the start of the preface, from JK (2026-12-23)

`r04_taqrib_fill.py` (count-only report `output/reports/r04_taqrib_fill.md`), a commit of its own
after r01 0.2, on the user's yes ("the file represents the actual data our print would have").

- **What was inserted:** 2,754 letters (3,973 characters) at the start of the record `intro`: JK's
  text from its first line (the basmala) to the end of the line before the paragraph Shamela's copy
  starts with ("the twelfth generation"), as JK has it: no vowel marks, OpenITI's markup kept
  (paragraphs `# `, wrapped lines `~~`, milestones `msN`, the typist's bars ` | `; the app hides it).
  Nothing of Shamela's text changed, and no other record.
- **Pages:** `<page n="73"/>` at the start, `<page n="74"/>` and `<page n="75"/>` where JK turns
  the page (JK turns at the same letter as Shamela on 169 of the 177 pages where both can be
  compared, within 12 letters on 5 more). Shamela's own p. 75 marker, at the start of its text, is
  taken out: the print turns to p. 75 inside JK's block, so the first 658 letters of p. 75 are JK's.
- **The check:** 96.7% of the block's 8-letter runs are in the Shia typing (another print), and the
  join (12 letters either side) reads on as one run in JK's text and in Shia's.
- **What data/text says:** `entries.csv` gives the intro p. 73 and the note "filled from
  openiti-JK000121: pp. 73-74 and the start of p. 75"; `edition.json` has `filled` (the copy pinned,
  the counts, the check, the user's decision). The app shows the note in words.
- **The proof:** with the block taken out, the intro is Shamela's record as before but for its p. 75
  marker; the block, our markers written back as JK's, is JK's text cut as one piece; every other
  record is unchanged. A second run changes nothing. Rerunning `r01` on the filled folder stops (the
  intro differs); with `--replace` (the user's yes) it writes Shamela's copy again, and r04 fills it
  again.

## Taqrib al-Tahdhib: name forms and facts (for linking)

`r02_taqrib_names.py` (count-only report `output/reports/r02_taqrib_names.md`) reads the records and
`entries.csv` and writes two lists beside them. They are what a script can find in Ibn Hajar's
wording, made by rules, not checked by a person: the text stays the authority. Like the corrections,
a list that already holds other bytes is not overwritten without `--replace` (the user's yes), since
it may have been checked by then.

```
data/text/rijal/taqrib-al-tahdhib/dar-al-rashid-1406/
    names.csv     place, n, part, kind, text, match     one row per name form
    facts.csv     place, grade, tabaqa, tabaqa_text, death, books, books_text     one row per entry
```

- **`place`** is the entry's place; `entries.csv` gives its key.
- **`part`:** `head`, the name the entry opens with; `ref`, the name a cross-reference opens with;
  `alt`, another form given after "and it is said", "his name is", "he is" or "its correct form is".
  A cross-reference's `alt` names the entry it points to (not resolved to a key yet).
- **`kind`:** `name`, the whole name part as printed, from the start to the grade, the generation or
  the death (spelling notes included); then each form found in it, in order: `ism`; `nasab`, each
  "ibn X" ("ibn akhi X" too, a name used for the nephew); `kunya`, "Abu X" or "Umm X", also after "he
  is called Abu"; `nisba`, al-...i, or ...i without al- ("Kufi") after the ism; `laqab`, another al-
  word after the ism, a word after "his laqab", "known as", "nicknamed", or a title such as al-Qadi;
  `nazil`, where he settled; `asl`, where his family came from; `mawla`, whose client he was ("mawla
  X"; "mawlahum" points at the nisba before it and adds no row); `halif`, whose ally.
- **Left out:** Ibn Hajar's spelling notes ("with fatha on the first letter, then ..."), the readings
  of Abu al-Ashbal's edition in brackets, page markers, punctuation, and names that belong to someone
  else ("brother of X", "on the pattern of X").
- **`text`** is the words as printed, joined by single spaces. **`match`** is the same with letters
  only and no spaces, the form of `hadith_narrator.name_match`, so the two can be compared directly.
- **`facts.csv`** for the 8,828 entries: `grade` is the words between the name and the generation;
  `tabaqa` the generation 1-12 ("of the third", "of the senior third" = 3, "of the twelfth" = 12) and
  `tabaqa_text` its phrase; `death` from "died" or "was killed" to the symbols; `books` the symbols in
  Buckwalter (x al-Bukhari, xt his ta'liq, bx al-Adab al-Mufrad, Ex Khalq Af'al al-'Ibad, r Juz'
  al-Qira'a, y Raf' al-Yadayn, m Muslim, mq his introduction, d Abu Dawud, md his Marasil, qd al-Qadar,
  xd al-Nasikh, f al-Tafarrud, Sd Fada'il al-Ansar, l al-Masa'il, kd Musnad Malik (these seven Abu
  Dawud's), t al-Tirmidhi, tm al-Shama'il, s al-Nasa'i, Es Musnad 'Ali, kn Musnad Malik, S Khasa'is
  'Ali, sy 'Amal al-Yawm wa-l-Layla (these four al-Nasa'i's), q Ibn Majah, fq his Tafsir, E the six, 4
  the four Sunan, tmyyz: in none of them, named to tell him apart; the usual reading of Ibn Hajar's
  symbols, to be checked against his preface in the print) and `books_text` as printed.
- **Counts (v0.1, after r01 0.2):** names.csv 69,005 rows for 11,986 records; of 8,829 entries, 8,270 have an ism (the
  others open with a kunya, "Ibn X" or "Umm X"), 7,857 a nasab, 3,796 a kunya, 7,555 a nisba, 1,614 a laqab, 921
  another form; 8,611 a grade, 7,704 a generation (1,125 have none, as printed: mostly Companions), 3,007 a
  death, 8,679 book symbols (576 tamyiz). All 3,157 cross-references have a `ref` row; 1,627 an `alt`.
- **Known limits:** a laqab that opens a cross-reference is told from an ism only by what follows
  ("al-Hasan ibn ..." is an ism, "al-A'raj" alone a laqab); a nisba without al- is any word of four
  letters or more ending in -i after the ism; two names joined by "or" are both listed. The rules were
  set from counts and one sample of 60 entries (2026-12-23).

## al-Kashif: data/text (2026-12-23)

- **`r05_kashif_import.py`** (v0.1) writes OpenITI's JK000111 as it is (the file the download manifest
  pinned) to `data/text/rijal/al-kashif-al-sitta/dar-al-qibla-1413/`: `vol-01.md` and `vol-02.md` (the
  records of each volume), `entries.csv` and `edition.json`, with `corrections.csv` beside the folder.
  JK's text runs from al-Dhahabi's preface (vol. 1 p. 187) to the end (vol. 2 p. 531).
- **Records** are cut at the start of a line: `intro` (the preface), `head:<v>:<p>` (88 headings, the
  letters), `<n>` (7,178 entries: JK's line `# <n> `; a number again `<n>-2`), `ref:<n>:<k>` (1,183 lines
  with letters and no number after the first entry: entries the print leaves unnumbered, mostly
  cross-references). Keys `al-kashif-al-sitta:dar-al-qibla-1413:<place>`.
- **Pages are volume:page**, `<page n="1:189"/>`. JK's markers (`PageV01P189`, the end of a page) are
  written as ours in the same place, each naming the page that begins there (JK's next marker);
  `<page n="1:187"/>` is added at the start; JK's last marker (the end of the book) is left out. A
  record's pages are those of its first and last letters, so a record that ends with a marker is not
  cited on the next page. The database keeps pages as text ("73", "1:189"); the app cites "1:189",
  "1:189-190", and "p. 73" for a book with no volumes.
- **The proof:** the records without our markers are JK's text without its markers, character for
  character, and our markers name JK's pages in JK's order. The rest of JK's markup (`# `, `~~`, `ms`,
  `|`) is kept and hidden by the app, as for the Taqrib's preface.
- **Counts:** 1,029 pages (507 + 522); 7,179 numbers; missing 6497 and 6847-6849 (as in every copy);
  printed twice 5248, 5363 and 6567 (as in every copy); no vowel marks.
- **JK and Shamela's pages:** the same first page for 7,127 of the 7,169 entries both have; for 3
  (2075, 2394, 2434) a page turns in another place. JK marks the two words after the preface (the
  book's title) as a page 1, between pp. 187 and 189: the record notes "page out of order", and the
  citation leaves it out.
- **Numbered differently** (`r08_kashif_pages.py --compare`, which places each of Shamela's text pages
  in JK's text by its first letters): 1,021 of Shamela's text pages begin at JK's marker of the same
  number (933 exactly there, the rest within a line or two). At 8 places the two copies give the same
  page different numbers (39 entries); JK lacks no page turn there. An earlier count read them as 9
  page turns JK lacks, and the user's yes to adding them was given on that reading.

  | JK | Shamela | JK's marker |
  |---|---|---|
  | 1:223 | 1:224, after a page 1:223 typed as ".." | 136 letters later |
  | 1:323 | 1:324; no page 1:323 | 213 letters later |
  | 1:354 | 1:355, after a page 1:354 typed as ".." | the same place |
  | 1:524 | 1:525; no page 1:524 | the same place |
  | 2:179 | 2:180; no page 2:179 | the same place |
  | 2:217 | 2:219, after pp. 2:217 and 2:218 typed as "blank page" | the same place |
  | 2:220 | 2:221, after a p. 2:220 typed as "blank page" | the same place |
  | 2:292 | 2:293, after a p. 2:292 typed as "blank page" | the same place |

- **The print's numbers** (2026-12-23): a scan of the print, archive.org item
  `Alkashif_fi_Marifat_Thahabi` (two PDFs, `kashif1` and `kashif2`), matched by archive.org's OCR
  (scan_align's rare-word score), has scan leaf = printed page - 1 for 643 of the 649 pages of vol. 1
  and 497 of the 505 of vol. 2 that matched one leaf clearly. At each of the 8 places the text JK
  numbers N is on the leaf of Shamela's number, and the leaf before it holds only notes under the rule
  (4-10% of its OCR words are in our text): 9 such pages, 1:223, 1:323, 1:354, 1:524, 2:179, 2:217,
  2:218, 2:220, 2:292. Seen on the scan: 1:223 (notes only), 1:224 (entries 198-200), 2:217 (notes
  only), 2:219 (entries 5150-5152); archive.org's OCR read the printed numbers 180 and 221 on the
  leaves of JK's 2:179 and 2:220; and JK's text itself notes "@ 324" and "@ 293" after its markers
  1:323 and 2:292, its only two such notes. **The notes under the rule** (Sibt Ibn al-'Ajami's
  *Hashiya* and the editors' notes, on most pages) are in neither copy.
- **Renumbered** by **`r08_kashif_pages.py --renumber`** (v0.2, the user's yes, a commit of its own):
  each of JK's 8 markers is replaced, where JK put it, by the markers of the notes-only page(s) and
  then the print's page (JK's 1:223 becomes `<page n="1:223"/><page n="1:224"/>`; 2:217 becomes 2:217,
  2:218, 2:219). No word changed. 40 records (39 entries and ref:5151:1) are now cited on the print's
  page; the record that ends before each place keeps JK's last page, as JK's markers stay where JK put
  them (at 1:224 and 1:324 Shamela's page begins 136 and 213 letters earlier). pages.csv has 1,221 rows,
  the 9 notes-only pages with no copy; edition.json "print_pages" holds the evidence. `--compare` now
  finds all 1,029 of Shamela's text pages at a marker of the same number.

## al-Kashif: the editors' study, from Shamela (2026-12-23)

- **`r06_kashif_study.py`** (v0.1) puts Shamela 4's pages of vol. 1 before p. 187 (book 1616, the same
  print; the file the download manifest pinned) before r05's first record, as they are: 180 pages
  (pp. 1-185; p. 1 twice, the title page and the study's first page; the print's blank pages are not
  in the copy), 240,788 letters, no footnotes, no vowel marks. Each page is written as r01 writes a
  Shamela page: `<page n="1:P"/>` where it starts, the line break (CR) as LF.
- **Records** `front:1:<p>`: the title page (`front:1:1`), then one per heading (18), up to the next;
  the note `from shamela4-1616: the editors' study`. The app lists them first as "Front matter", named
  by their heading, and its arrows step through the front matter and the preface.
- **The proof:** the new records without our markers are Shamela's pages in order, their markers
  name Shamela's pages, and r05's records follow unchanged. A second run changes nothing; r05 now
  stops on this folder, which holds more than JK's text.
- **`pages.csv`** lists every page marker of the edition in reading order with the copy it comes from:
  1,209 rows, 180 from `shamela4-1616` and 1,029 from `openiti-JK000111`.
- **Vol. 2's title pages** (pp. 1, 3, 4: the half-title, the title page, the copyright page), which
  JK lacks, were added by **`r08_kashif_pages.py`** (v0.1, the user's yes, a commit of its own) as
  one record `front:2:1` (361 letters) at the start of vol-02.md, each page as r06 writes one. The
  marker that opens vol. 2's text (`<page n="2:5"/>`) moved from the end of vol. 1's last record
  (3677), where JK ends vol. 1, to the end of the new record; the line break after it stayed. The proof:
  every record's text without markers is as before, the markers are as before with 2:1, 2:3, 2:4
  before 2:5, and every record keeps its pages. entries.csv has 8,470 rows; pages.csv has 1,212 (183
  from Shamela, 1,029 from JK, 2:5 among them).

## al-Kashif: name forms, teachers, students and facts (2026-12-23)

**`r07_kashif_names.py`** (v0.1) reads al-Dhahabi's entries in data/text and writes four lists beside
them, once (`--replace` only on the user's yes). They are machine-made readings, to be checked; the
text stays the authority.

- **The pattern:** name, "'an" and teachers, "wa-'anhu" and students ("'anha", "'anhuma" for a woman or
  two; a companion's "'anhu" without "wa"), a grade or a critic's words, often a death, and last the
  book symbols (above the name in the print, at the end in JK's typing).
- **`names.csv`** (r02's columns and rules): 39,075 rows; every entry's name part read (heads 7,151,
  other forms after "wa-qila" or "huwa" 418, kunya 1,837, nisba 6,152); for the 1,183 unnumbered
  entries their name, and for the 1,061 that end with a number the entry it points to (kind `see`).
- **`teachers.csv`, `students.csv`** (place, n, text, match): 10,465 teachers in 6,299 entries and
  14,159 students in 7,073 entries. A person begins at a list's first word and at each word that
  starts with "wa", except after ibn, Abu or 'Abd, and except names that themselves start with waw
  (Waki', Wahb, Wa'il ...). Words for "and others", "a group", "and another" are left out (2,144), as
  are the eulogies after a name and an aside inside a list ("wa-wa-waththaqahu", 24: the list goes on
  after it). A list ends at a remark, grade or death word, a word before "al-hadith", "in", "of",
  "not", "only", a number, or the symbols.
- **`facts.csv`** (r02's columns; no generation in al-Kashif): grade words in 4,780 entries, a death
  in 2,166, symbols in 7,136.
- **Known limits:** relations stay as printed ("his father", "his son Ahmad", "his paternal uncle
  'Abd Allah"); the link step reads them against the entry's own name. JK types "wa-bnu" for "wa-ibnu"
  in places, so a person may start with "bn" (Ibn Majah); the match treats them alike as the app's
  search does. 'Abd ibn Humayd is often just "'Abd". A name part ends at "sahib" (author of) or "la"
  (not to be confused with) and loses what follows. A spot check of 12 random entries read 10 right
  and found the two rules fixed since (a title, another form).
- r03 loads names.csv and facts.csv; teachers.csv and students.csv stay in data/text for the link
  step (the app shows neither yet).

## Tahdhib al-Kamal: data/text (2026-12-23)

`r09_kamal_import.py` (count-only report `output/reports/r09_kamal_import.md`) writes:

```
data/text/rijal/tahdhib-al-kamal/
    corrections.csv                    the user's corrections (empty; apply_edits.py adds rows)
    al-risala-1400/
        vol-01.md ... vol-35.md        the records of each volume: "## <place>", a blank line, the text
        vol-01-editor.md ...           Bashshar's footnotes, one record editor:<v>:<p> per page (17,777)
        entries.csv                    seq, key, place, kind, number, page, last_page, heads, note, file
        edition.json                   the edition, the copy (pinned), the keys, the print check, facts
```

- **The copy:** Shamela 4 book 1716, 19,002 pages in 35 volumes, none empty; the vowel marks (2.37 M
  in 9.81 M letters) and the footnotes of each page (5.26 M letters; the body cites them "(N)"). The
  copy skips pages only in vol. 1 (2-4, 8, 50, 72, 110-142, 144, 194) and at 4:308, 5:182, 24:244,
  24:292, 34:210.
- **Records** (11,875), each cut at the start of a line, or at an entry's number inside a line:
  8,650 entries `<n>` (`<n>-2`, `-3`), 2,550 cross-references `ref:<p>:<k>` (a line the copy starts
  with a bullet, mostly in vols. 33-35: kunyas, women and "X is Y"), 640 headings `head:<v>:<p>`, and 35
  volume openings `vol:<v>` (vol:1 is the start of Bashshar's introduction; the entries start at
  1:245). A bullet inside a heading tag opened on an earlier line starts nothing (twice), nor does a line
  of bullets alone (the copy's separator, 74 times; r09 0.2).
- **Added, and nothing else:** `<page n="V:P"/>` where each page starts, the record headings, and
  Shamela's line break (CR) as LF. The proof: the records without the markers give back the 19,002
  pages character for character, the editor files give back every page's footnotes, and the source file
  is the one the manifest pinned.
- **Numbers:** every number from 1 to 8,045 has its entry except 2084, which the print skips (vol. 9
  ends with 2083, vol. 10 starts with 2085). `note` in entries.csv says where our number or key
  differs from what is printed: "number corrected: the copy types X; the print has N" (19), "number
  corrected: the print has X, a misprint" (16), "second run of 3400-3999 in the print" (600), "number
  used again in the print" (6), and "inside a line" (15: 1125, 1659, 1665, 2101, 2717, 4132, 5477,
  5996, 6022, 6026, 6155, 6658, 6884, 7793, 7897; the print starts a new line there). The text keeps
  what the copy typed.

## Tahdhib al-Kamal: the numbers checked against the print (2026-12-23)

The scan: archive.org item `tkar01_202105` (the Risala print, 1983 upload, one PDF per volume, tkar01
.. tkar35); the viewer's leaf is the print's page minus 1
(`https://archive.org/details/tkar01_202105/tkar<vv>/page/n<p-1>/mode/1up`). Every page below was
looked at, by eye, in the browser; nothing was downloaded. `r09` pins the results (`PRINT_CHECK`,
`PRINT_AGAIN`, `SECOND_RUN`) and stops if the copy shows anything else; edition.json repeats them.

- **Typed differently in the copy (19); the print has the number the sequence needs:** 1:526 31 (131),
  6:287 1295 (1259), 6:465 1320 (1330), 7:194 456 (1456), 8:337 1782 (1728), 13:303 2032 (2932),
  13:309 2034 (2934), 13:311 2035 (2935), 16:27 3222 (3522), 21:313 4233 (4223), 23:585 4783 (4873),
  24:469 15060 (5060), 25:485 5448 (5348), 28:281 6069 (6096), 28:392 6410 (6140), 30:105 "652 5"
  (6525), 32:177 7051 (7015), 32:261 7016 (7061), 35:145 7807 (7808).
- **Misprinted in the print itself (16); the copy follows it:** 8:29 1956 (1596), 12:430 1721 (2721),
  12:602 2887 (2787), 16:120 4563 (3563), 16:257 3236 (3636), 16:539 6761 (3761), 17:316 3819 (3919),
  19:60 3746 (3646), 21:66 1406 (4106), 22:408 5431 (4531), 23:53 4469 (4669), 27:125 2730 (5730),
  30:320 6620 (6610), 31:415 6885 (6865), 31:524 9614 (6914), 35:245 8798 (7898).
- **The second run:** after 3999 (18:23) the print starts again at 3400 ("[tamyiz]", 18:25), runs to
  3999 again (20:239), and 4000 follows (20:240). Its 600 entries are keyed `3400-2` .. `3999-2`
  (`3487-3`, as 3487 is used twice in the first run).
- **Used again, marked so by the print:** 1767 (alif, 8:407), 3487 (mukarrar, 15:440), 5636 (ba,
  26:518), 6123 (ba and jim, 28:353); 2531 twice unmarked (11:454, 12:5).

## Round 3: Tahdhib al-Tahdhib (the user's decisions, omer-Iqbal, 2026-12-24)

- **The next books** (asked for 3-5 books that would benefit scholars): Tahdhib al-Tahdhib first, and
  "yes download the three": Mizan al-I'tidal (Shamela 4 1465), Lisan al-Mizan (4459, 7289) and al-Jarh
  wa-l-Ta'dil (1615), with every OpenITI version of each (the round 2 rule: "If those are also available
  from OpenITI then add them too"). Downloaded (295a0dc); r00 keeps the first download's revisions, so
  nothing already in data/raw changes.
- **The base print:** "Hyderabad 1325 (Recommended)": Shamela 4 book 1689 (Shamela 3310), Matba'at
  Da'irat al-Ma'arif al-Nizamiyya, Hyderabad, 1st ed. 1325-1327 AH, 12 vols; the print most cited; its
  card says the copy is complete, unlike many copies of this print, and its pages match the print. The
  other three prints (Dar al-Ma'rifa 1417, al-Risala 1435, Dar al-Birr 1443) stay copies to compare.
- **Keys:** first chosen by page, on my word that the print numbers no entry. That was wrong: the print
  numbers its entries in the margin, again from 1 in each volume (scan: archive.org AAlexandrina-153202,
  vol. 6), and Shamela's copy has the numbers at the start of its headings (12,258). Asked again, the
  user: "start using v for volume, p for page and just bare numbers for the entry", for new keys from now
  on (Taqrib, al-Kashif and Tahdhib al-Kamal keep theirs). Key: `tahdhib-al-tahdhib:hyderabad-1325:v6:13`
  = vol. 6, no. 13, as printed; a repeated number `v6:13-2`. The rule (the user): "We use volume and page
  no only if necessary. So if a work runs a unique number across all volumes then we just use the number. If
  it is unique across volume and restarts in every volume then we add the v in the key. And page is only
  added if the no restarts every page. That way we avoid confusion in cases like page drifts later." Odd numbers are checked against the scan and
  keyed by the number the sequence needs, as in Tahdhib al-Kamal, and the app shows each correction. On
  screen the key is never bare: "Vol. 6, no. 13", cited "6:8, no. 13" (scholars write 6/8 or 6:8 for
  volume and page, and the entry number as "raqm" or "no.").
- **Records with no number** (asked with the full keys): an entry the print leaves unnumbered is
  `tahdhib-al-tahdhib:hyderabad-1325:v10:127:after` (after no. 127; a second one `after-2`); a heading
  `v10:p5:head` (`-2` for a second on the page); a volume's opening `v10:front`. The user: "It's going
  from more general to more specific." The page's footnotes, by the same rule, are `v6:p8:editor`.

## Tahdhib al-Tahdhib: data/text (2026-12-24)

`r11_tt_import.py` (count-only report `output/reports/r11_tt_import.md`) writes:

```
data/text/rijal/tahdhib-al-tahdhib/
    corrections.csv                    the user's corrections (empty; apply_edits.py adds rows)
    hyderabad-1325/
        vol-01.md ... vol-12.md        the records of each volume: "## <place>", a blank line, the text
        vol-01-editor.md ...           the print's footnotes, one record vV:pP:editor per page (3,881)
        entries.csv                    seq, key, place, kind, number, page, last_page, heads, note, file
        edition.json                   the edition, the copy (pinned), the keys, the print check, facts
```

- **The copy:** Shamela 4 book 1689, 5,739 pages in 12 volumes (516, 453, 487, 463, 390, 462, 506, 469,
  545, 493, 452, 503), none empty or skipped; 4.92 M letters, almost no vowel marks (2,609); the
  footnotes of each page (0.31 M letters; the body cites them "(¬N)", 5,843 times). Every heading is
  one of the copy's tags (`<span data-type='title'>`); an entry's tag starts with its number "(n)".
- **Records** (13,597 since r11 0.3), each cut where a heading tag opens (at its line's start when only a
  footnote mark stands before it, 5:111), so at times inside a line (8:418; 10:300 has a heading and an
  entry on one line): 12,266 numbered entries `vV:n` (`-2`), 14 unnumbered entries `vV:n:after`, 1,305
  headings `vV:pP:head`, 12 volume openings `vV:front`. One entry has neither number nor tag: 12:25 (130;
  below). Five unnumbered entries have no tag either (pinned in `UNNUMBERED_UNTAGGED`: the line
  starts "(symbols-name)"; below). "(n -" and "(n (" (the bracket left open,
  2:56 and 9:219) count as a number only when n is the next number: "(4 - " (5:199) is the book symbol of
  the four Sunan, and that entry is unnumbered. The copy leaves 807's tag open (8:446); the text keeps it,
  and the app ends the heading after the number and the bracketed name, since the entry is all on one line (the only tag in the four books never closed; 173 close on a
  later line, headings over two lines, and stay as they are).
- **Added, and nothing else:** `<page n="V:P"/>` where each page starts, the record headings, and
  Shamela's line break (CR) as LF. The proof: the records without the markers give back the 5,739 pages
  character for character, the editor files every page's footnotes, and the source file is the one the
  manifest pinned.
- **Entries per volume** (numbered): 961, 792, 912, 812, 663, 853, 853, 835, 889, 885, 771, 3,042; the
  highest numbers 961, 790, 912, 801, 664, 951, 852, 835, 888, 887, 871, 3,043. Every volume's count
  agrees with its highest number once the skips, repeats and the second run below are counted.

## Tahdhib al-Tahdhib: the numbers checked against the print (2026-12-24)

The scan: archive.org `AAlexandrina-144997` .. `145002`, two volumes each; the viewer's leaf is the
print's page plus 3 for the odd volumes, plus 519, 491, 395, 511, 549, 459 for vols. 2, 4, 6, 8, 10, 12.
All 134 places where the copy's number is not the one before + 1 were read by eye in the browser;
nothing was downloaded. The list, with a link to each scan page, is `output/reports/r11_tt_print_check.md`
(written by hand, not by a script). `r11` pins the results and stops if the copy shows anything else;
edition.json repeats them.

- **The copy's slips (8); the print has the number the sequence needs:** 1:247 414 (464), 1:357 654
  (652), 2:219 454 (404), 7:401 450 (650), 9:184 267 (276), 11:374 274 (724), 12:174 831 (821), and
  10:200, where the copy's heading has no number and the print has 373. Unclear: 10:196, the copy 367
  where 368 is needed; the scan's last digit is blurred.
- **The print's misprints (44); the copy follows the print:** listed in `PRINT_CHECK` (e.g. 1:244 257 for
  457, 11:264 309 and 52 for 529 and 530, 12:295 1495 for 1465).
- **Used again (11), key `-2`:** 2:439 766, 2:452 786, 3:415 755, 3:487 908, 4:103 172, 4:246 420, 6:95
  197, 6:161 327, 7:143 290, 9:120 164, 10:23 35. **A second run:** after 370 (4:215) the print starts
  again at 361 (4:216) and counts on; 361-2 .. 370-2.
- **Kept as printed:** no entry has 3:122, 3:878, 4:366 (the second run has one), 5:466, 10:38, 10:607,
  12:404; vol. 6 jumps from 740 to 841 and vol. 11 from 417 to 518, and the counts go on from there.
- **Numbers set a line high (12:25; `HIGH`, r11 0.4, the user's yes, omer-Iqbal, 2026-12-24):** the print
  sets 129 and 130 one under the other beside the last line of 128 and the one line of Ibn Abi Sabra, and
  nothing beside the full entry after them, Abu Bakr ibn Sulayman ibn Abi Hathma. Read a line lower, each
  entry has its number: 129 Ibn Abi Sabra, 130 Ibn Abi Hathma. The copy followed the lines (129 typed in the
  end of 128, 130 for Ibn Abi Sabra, no number or tag for the other); its text stays, the three entries say
  so, and 129 and 130 are tagged "corrected".
- **Numbers beside an entry's last line (3; `MARGIN`, r11 0.3, the user's yes, omer-Iqbal, 2026-12-24):**
  519 (10:299, beside the end of 518), 1498 (12:297, the end of 1497) and 2172 (12:343, the end of 2171).
  No entry starts there, so no key has the number; the entry before has the note "number N printed beside
  the last line: no entry has it", which the app says in words. The copy types "(1498)" and "(2172)" in the
  line, and the text keeps them; it leaves 519 out. Until r11 0.2, 1498 and 2172 were records.
- **Numbers added where the sequence needs one:** 10:3 (Malik ibn Anas) and 10:883 have no number in
  the scan or the copy; 10:373 is in the print only. Note: "number added ...".
- **Unnumbered in the print, nothing missing (9):** 1:388, 3:72, 5:199, 5:306, 6:19, 9:143, 10:74,
  10:131, 10:405; note "the print gives no number".
- **Unnumbered in the print, run by the copy into the entry before, with no tag (5; found after the phone
  check, 2026-12-24, by a count of lines inside a record that start "(symbols-name)", each read on the
  scan; r11 0.2, the user's yes to own records):** after 8:170 (8:105, 'Amr ibn Mu'adh), after 8:509
  (8:279, al-Fadl ibn al-Sabbah), after 11:345 (11:206, Yahya ibn Rashid), after 12:1101 (12:242, the second
  Abu Ma'qil), after 12:2499 (12:365, Hajjaj ibn Furafisa): keys `v8:170:after` etc., the same note. The
  other lines the count found: the footnote mark "(1)" in 6:422, and 12:491, an appendix to a footnote
  written as one paragraph (one heading record, right as it is).

## The database and the app

- **`r03_rijal_db.py`** copies every edition folder of `data/text/rijal/` into
  `output/content/content.sqlite`, with nothing matched or linked: `rijal_edition` (edition.json),
  `rijal_entry` (one row per record, its text as stored, page markers included), `rijal_name`
  (names.csv) and `rijal_fact` (facts.csv). It stops, writing nothing, if entries.csv and the records
  differ, a key is not `<edition>:<place>` or repeats, a name or fact names no record, or the text read
  back is not the files' text. Report: `output/reports/r03_rijal_db.md` (counts only).
- **`app_bundle.py`** ships the four tables as `rijal.sqlite` (36 MB with al-Kashif), a file of its own, built when the
  database has them. The app copies it out of the APK the first time it opens it
  (`code/app/lib/src/rijal/rijal.dart`), not at start.
- **On screen** (`code/app/lib/src/rijal/rijal_screens.dart`): a home tile for each edition (the Arabic
  title, "Narrators"); the list of its records in reading order: each entry's name part as printed
  (`names.csv`), "No. 622 · p. 119", the cross-references, the headings as section titles. A search
  takes Arabic letters (matched as `match`: letters only, "bin" also found as the copy's "ibn") or an
  entry number. An entry shows its citation from `cite_as` ("p. 119, no. 622", "pp." over two pages),
  the note of a likely misprint or of text from another copy, then the text: page labels and headings
  as in the other Shamela texts (the markup of JK's text hidden, as in Lisan), and the square brackets kept where they are, drawn smaller and grey; a tap on them says
  "the reading of Abu al-Ashbal's edition (Dar al-'Asima, 1416 AH), not 'Awwama's", or, for the empty
  pair that opens a cross-reference, "an entry 'Awwama does not number". Arrows go to the entry or
  cross-reference before and after. The words are not linked to the dictionaries (narrator names get
  no dictionary link, `lane-linking-guide.md` 2.3d).
- **Tahdhib al-Tahdhib (2026-12-24):** `r12_tt_names.py` writes `names.csv` beside the entries (0.4:
  74,682 rows for 12,280 entries): the name from the heading, the number and symbols left out, to the first
  full stop, the copy's star "*" (one between the number and the symbols, 11:562, is passed over) or the
  first word that starts what follows the name ((wa-)rawa, 'an, (wa-)huwa, (wa-)kana, (wa-)adraka,
  (wa-)qala; "X huwa Y" names X), at most 25 words, then r02's forms. 0.2 (the user's yes, after the phone
  check): 536 names ran on past the star ("...thabit*rawa") and 103 into "qala ..."; none now. 0.4 (the user's yes): a name alone in brackets, "('Umar) ibn ...", was taken for book symbols and
  left out (213 entries), and symbols in a bracket with no hyphen, "(d Ishaq) ibn ...", were read as part of the
  name (81); the book symbols are now a list (`BOOKS`). Still in
  some cross-references' names: the pointer that ends them ("fi al-kuna", "fi tarjamat X", "taqaddama",
  "ya'ti"), not yet cut. `r03` 0.4 also reads the
  footnotes' places `vV:pP:editor`. In the app, a place that starts with the volume is said "Vol. 6, no.
  13" ("Vol. 4, no. 361-2"; "Vol. 10, after no. 127" for an entry the print does not number; "Vol. 2,
  opening"), cited "6:8, no. 13"; an added number the print does not have is not cited. The list tags
  "number added" and "unnumbered" beside "corrected", "second run" and "used again", and each note says
  what the print has. The footnotes are "the print's footnotes" (the print names no editor). For every
  book, a heading shows its heading words only, and a heading whose record goes on with text (21 in this
  book, 71 in Tahdhib al-Kamal) opens like an entry ("Heading, with text"), so that text can be read.

## Open, for the user

- The four numbers printed twice (622, 2518, 4391, 6508), to check against the print.
- 'Awwama's study (pp. 1-72) is in no copy downloaded.
- al-Kashif: JK's "@ 324" and "@ 293" (typists' notes of the page) are shown in the app as they are;
  to hide them, or not.
- Tahdhib al-Kamal's 35 volume openings (`vol:N`, kind vol) were a blank row in the list that did not
  open (seen on the phone, 2026-12-24); the app now reads them as front matter, "Vol. N, opening".
- Tahdhib al-Kamal is in the app (309c95e): the list tags a corrected or repeated number ("corrected",
  "second run", "used again"; a repeated number shows its key's place, 3400-2), the entry says what the
  print has, the citation gives the print's number, and Bashshar's footnotes of the entry's pages are under
  its text (r03 0.3's rijal_editor). names.csv by r10 0.1 (76,485 rows; 5 entries and 51 cross-references
  without a name). r09 0.2 (the user's yes to --replace): a line of bullets alone, the copy's separator (74
  in vols. 12-20), starts no cross-reference: 2,550 of them, 11,875 records.
- Next: the isnad links.
