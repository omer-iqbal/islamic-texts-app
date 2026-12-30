# Hadith sources and analysers: licence check (2026-12-10)

Step 1 of plan section 9.2. Nothing has been downloaded: only READMEs, licence files and
repository metadata were read. Claims marked *(not verified)* need a check after download.

## Text sources

| Source | Licence | Arabic: vowels | Numbering | Isnad / matn split | English (Bukhari / Muslim) | Notes |
|---|---|---|---|---|---|---|
| [fawazahmed0/hadith-api](https://github.com/fawazahmed0/hadith-api) | **Unlicense** (public domain dedication) for the repo. Editions give no per-edition source; References.md credits sunnah.com, al-maktaba.org, IIUM and others. | `ara-bukhari`, `ara-muslim` vowelled; `ara-bukhari1`, `ara-muslim1` are the same with "diacritics removed". *Completeness of the vowels not verified.* | `hadithnumber` + `arabicnumber` + `reference {book, hadith}`; quranlab says this is the Abdul-Baqi / sunnah.com numbering. Sections with first/last hadith numbers. | No | Muhsin Khan / Abdul Hamid Siddiqui. **Not covered by the Unlicense**: the translators' and publishers' copyright stays. | Also grades (for the Sunan). JSON over jsDelivr, one file per edition. |
| [AhmedBaset/hadith-json](https://github.com/AhmedBaset/hadith-json) | **None stated** (no LICENSE file, no `license` in package.json), so all rights reserved by default. | Scraped from sunnah.com; vowels as sunnah.com. | `id`, `bookId`, `chapterId`; no explicit sunnah.com number in the type. | English has a separate `narrator` field only; Arabic not split. | Scraped from sunnah.com (same translators). | 17 books, by book and by chapter. Unusable without a licence. |
| [mhashim6/Open-Hadith-Data](https://github.com/mhashim6/Open-Hadith-Data) | **ODbL 1.0** (database) + **DbCL 1.0** (contents). But it republishes the Islam Ware CSVs ([ceefour/hadith-islamware](https://github.com/ceefour/hadith-islamware): "Copyright (C) 2006-2014 Islam Ware"), so the ODbL grant is doubtful. | One CSV with tashkeel, one without. Narrator names wrapped in RTL marks. | Islam Ware numbering *(not verified against sunnah.com)*. | No; names are marked, which helps a splitter. | None | Nine books, plus "tafseel" (explanation) text. |
| [quranlab/hadith](https://huggingface.co/datasets/quranlab/hadith) (Hugging Face) | Licence "other", **per row and per config**. `bukhari-ar` / `muslim-ar`: "public domain (classical Arabic matn); compilation via fawazahmed0". `bukhari-en` / `muslim-en`: "**reference-only** (© rights holder; attribution; removal on request)". Project calls itself non-commercial. | Same as fawazahmed0 (it is a repackaging). | `hadith_number` (Abdul-Baqi / sunnah.com), `book_number`, `in_book_number`, `sunnah_url`. | No | Same as fawazahmed0, marked © Darussalam etc. | Parquet. Adds nothing for Bukhari and Muslim over fawazahmed0, but confirms its numbering and the English status. |
| [LK Hadith Corpus](https://github.com/ShathaTm/LK-Hadith-Corpus) (Altammami, Atwell & Alsalka, 2019/2020) | **None stated**: "kindly cite the paper". All rights reserved by default; ask the authors. | *Not verified.* | `Hadith_number` per book; chapter and section numbers and names. *Match with sunnah.com not verified.* | **Yes**: `Arabic_Isnad`, `Arabic_Matn`, `English_Isnad`, `English_Matn`. Bukhari split checked by hand ("gold standard"); the other five split by a tool (92% accuracy). | Yes (same published translations, so same copyright). | Six Books, 39,038 hadith. Most useful as a **check** for our own isnad/matn splitter, if the authors agree. |
| sunnah.com API ([sunnah-com/api](https://github.com/sunnah-com/api)) | Needs a key, requested by GitHub issue. The site allows quoting individual hadith for teaching; no general redistribution or offline bundling licence was found. English belongs to the translators. | Yes (sunnah.com Arabic). | The reference numbering itself. | *Not checked* (docs at sunnah.stoplight.io). | Same translators. | Best as the **numbering reference** and a link target ("view on sunnah.com"), not as the data source. |
| [OpenITI](https://github.com/OpenITI/0275AH/tree/master/data/0256Bukhari/0256Bukhari.Sahih) | Texts dated 1900 or earlier are public domain (OpenITI policy); OpenITI's own additions are CC BY-NC-SA 4.0. | Shamela / JK editions, usually **not fully vowelled** *(not verified)*. | No hadith numbering markup known. | No | None | Bukhari: JK000110, Shamela0001681, Shia001715. Muslim: JK000109, Shamela0001727, ShamAY0033938, Shia001723. Use only to **check** the Arabic text. |
| HadeethEnc.com (IslamHouse) | Open with attribution (per quranlab). | Yes | Its own ids | No | Its own English, open. | Only a **selection** (about 3,574 hadith in all), not the full Bukhari or Muslim. A fallback for English on some hadith. |

### Beyond the Six Books: Arabic-only sources for many collections

| Source | Licence | Coverage | Vowels | Numbering | Isnad / matn |
|---|---|---|---|---|---|
| [Sanadset 650K](https://data.mendeley.com/datasets/5xth87zwb5) (Mghari et al., *Data in Brief* 2022, v5) | **CC BY 4.0** (Mendeley API, checked) | 650,986 records from **926 hadith books** | *Not verified* | Book + hadith number from its source site *(source site not verified)* | **Yes**, separate Sanad and Matn columns, plus a narrator list |
| [OpenITI](https://github.com/OpenITI) | Texts before 1900 public domain; OpenITI additions CC BY-NC-SA | Hundreds of hadith works (Musnads, Sunans, Mustadrak, Musannafs ...) in its AH-period repositories | Mostly partial (Shamela editions) *(not verified)* | Hadith numbers usually inline in the text, not marked up | No |
| [canonical-islamic-corpus](https://huggingface.co/datasets/ArabicNLPWorld/canonical-islamic-corpus) (HF, gated) | CC BY-SA 4.0 (declared; built from other sources) | 315,913 unique matns from four collections | *Not verified* | *Not verified* | Matn only |

Sanadset is the strongest candidate for "all collections": an open licence, a very wide range of
books and a ready isnad/matn split. Its vowels and numbering must be checked on a sample after
download. Plan: fawazahmed0 for Bukhari and Muslim (vowelled, sunnah.com numbers), Sanadset for
the other books, and its Bukhari/Muslim split as a free check for our splitter.

### Which other collections can be imported (survey, 2026-12-23)

Which hadith collections beyond the seven are in the three sources we already use. Nothing was
downloaded or imported; this is a catalogue check only.

**How it was checked.**
- **OpenITI:** its metadata table (`OpenITI_Github_clone_metadata_light.csv` from
  `OpenITI/kitab-metadata-automation`, 13,367 versions), searched by author and book URI.
- **Shamela 4:** the Hugging Face export we download from (`AuthenticIlm/Shamela4_Full_DB`).
  Listed shelves: 06 books of the Sunna (1,241 books), 08 takhrij (129), 01 creed (807),
  23 manners and remembrance (625), 24 sira (187), 36 collections (136). Matched on folder titles.
- **Sanadset:** `data/raw/hadith/sanadset/sanadset.csv` (956 distinct `Book` names in our copy).

Matching was by title keywords, so "not found" means not under the names tried, or not on the
shelves listed. Shamela 4 ids are its export folders, written as in `hc_download.py`
(`shamela4-<id>`), not Shamela's own book numbers. Sanadset records are its rows, not the print's
hadith count.

**What each source gives.** OpenITI: plain text without vowels, in git (pinnable), the source of
the seven's print text. Shamela 4: page numbers, the print card, Shamela's vowels and the footnotes
apart, often two or three printed editions of one work (choose a print per collection, as for the
seven); no Shi'i books. Sanadset: the isnad/matn split and narrator tags that h01 matches with.

**Collections with chains: OpenITI book (versions), Shamela 4 copies, Sanadset records**

| Work | OpenITI | Shamela 4 | Sanadset |
|---|---|---|---|
| Musnad Ahmad | `0241IbnHanbal.Musnad` (8) | 6193 (al-Risala), 8129 (Shakir, Dar al-Hadith) | 26,927 |
| Musnad al-Tayalisi | `0204AbuDawudTayalisi.Musnad` (4) | 1298 | 2,854 |
| Musnad al-Humaydi | `0219IbnZubayrHumaydi.Musnad` (4) | 3002 | 1,235 |
| Musnad Ibn Abi Shayba | `0235IbnAbiShayba.Musnad` (2) | 4894 | 1,001 |
| Musnad Ishaq ibn Rahwayh | `0238IbnRahawayh.Musnad` (4) | 4897; 1267 (Musnad Ibn Abbas part) | 2,172 |
| al-Muntakhab, Abd ibn Humayd | `0249CabdIbnHamid.MuntakhabMinMusnad` (5) | 3874 (al-Adawi), 4908 (al-Samarra'i) | 1,603 |
| Musnad al-Bazzar | `0292AbuBakrBazzar.BahrZakhkhar` (2) | 4743 | 3,315 |
| Musnad Abi Ya'la | `0307AbuYaclaMawsili.Musnad` (3) | 172 (al-Sinari), 4593 (Husayn Asad) | 7,493 |
| Musnad al-Ruyani | `0307IbnHarunRuyani.Musnad` (2) | 4899 | 1,549 |
| Musnad al-Shashi | `0335IbnKulaybShashi.Musnad` (2) | 4817 | 1,460 |
| Musnad Ibn al-Ja'd | `0230CaliIbnJacd.Musnad` (4) | 1780 | 3,055 |
| Musnad al-Shafi'i | `0204Shafici.Musnad` (5) | 3347; 3448 (Sanjar's order); 5674 (al-Sindi's order) | 1,665 |
| Musnad Abi Hanifa | `0430AbuNucaymIsbahani.MusnadAbiHanifa` (3), `0150AbuHanifa.Musnad` (1) | 2362 (Abu Nu'aym), 6516 (al-Haskafi) | 354 |
| Musnad al-Shihab | `0454Qudaci.MusnadShihab` (3) | 4901 | 1,377 |
| Sunan al-Darimi | `0255CabdAllahDarimi.Sunan` (7) | 5869 (Husayn Asad), 7236 (al-Zahrani) | 3,402 |
| Sunan Sa'id ibn Mansur | `0227IbnMansurKhurasani.Sunan` (4) | 4865, 1143, 152 (parts) | 2,815 |
| al-Sunan al-Kubra, al-Nasa'i | `0303Nasai.SunanKubra` (5) | 2975 (al-Risala) | 11,299 |
| Sunan al-Daraqutni | `0385Daraqutni.Sunan` (4) | 3510 | 4,229 |
| al-Sunan al-Kubra, al-Bayhaqi | `0458Bayhaqi.SunanKubra` (6) | 2855 (al-Ilmiyya) | 19,916 |
| al-Sunan al-Saghir, al-Bayhaqi | `0458Bayhaqi.SunanSaghir` (2) | 4585 | 1,974 |
| Ma'rifat al-Sunan, al-Bayhaqi | `0458Bayhaqi.MacrifatSunanWaAthar` (4) | not checked | 5,253 |
| Shu'ab al-Iman, al-Bayhaqi | `0458Bayhaqi.ShucabIman` (3) | 3887 (al-Rushd), 719 (Zaghlul) | 10,453 |
| Musannaf Abd al-Razzaq | `0211CabdRazzaqSancani.Musannaf` (4) | 4912 (al-A'zami), 79 (al-Ta'sil, 2nd) | 18,733 |
| Musannaf Ibn Abi Shayba | `0235IbnAbiShayba.Musannaf` (6) | 315 (al-Shathri), 3612 (al-Hut) | 37,224 |
| al-Jami', Ma'mar ibn Rashid | `0151MacmarIbnRashid.Jamic` (2) | 1897 | 1,641 |
| al-Jami', Ibn Wahb | `0197IbnWahbQurashi.JamicFiHadith` (2) | 1231, 6426 | 692 |
| Sahih Ibn Khuzayma | `0311IbnKhuzaymaNaysaburi.Sahih` (6) | 1290, 8169 (3rd printing) | 2,851 |
| Sahih Ibn Hibban | `0739CalaDinIbnBalban.Ihsan` (2; Ibn Balban's order only) | 1482 (al-Ihsan), 518 (al-Taqasim wa-l-Anwa', the original order) | 7,635 |
| al-Mustadrak, al-Hakim | `0405HakimNaysaburi.Mustadrak` (5) | 1097 (al-Minhaj al-Qawim), 1268 (al-Risala), 1631 (al-Ilmiyya) | 8,231 |
| al-Muntaqa, Ibn al-Jarud | `0307IbnJarudNaysaburi.Muntaqa` (6) | 4822, 602; 263 (part) | none |
| al-Ahadith al-Mukhtara | `0643DiyaDinMaqdisi.AhadithMukhatara` (2) | 3817 | none |
| Mustakhraj Abi Awana | `0316AbuCawana.Mustakhraj` (4) | 5492, 5778 | 6,894 |
| Abu Nu'aym's Mustakhraj on Muslim | `0430AbuNucaymIsbahani.MusnadMustakhrajCalaSahihMuslim` (2) | 1891 | 3,226 |
| al-Mu'jam al-Kabir, al-Tabarani | `0360Tabarani.MucjamKabir` (7) | 1484; 1210, 1272 (parts) | 21,220 |
| al-Mu'jam al-Awsat, al-Tabarani | `0360Tabarani.MucjamAwsat` (3) | 522, 218 (parts seen) | 9,676 |
| al-Mu'jam al-Saghir, al-Tabarani | `0360Tabarani.MucjamSaghir` (3) | 4819 | 1,193 |
| Musnad al-Shamiyyin, al-Tabarani | `0360Tabarani.MusnadShamiyyin` (3) | 4900 | 3,572 |
| Sharh Ma'ani al-Athar, al-Tahawi | `0321Tahawi.SharhMacaniAthar` (3) | 1368, 5652 | 4,930 |
| Sharh Mushkil al-Athar, al-Tahawi | `0321Tahawi.SharhMushkilAthar` (2) | 5920 | 5,431 |
| Tahdhib al-Athar, al-Tabari | `0310Tabari.TahdhibAthar` (2) | not found | 2,951 |
| Mu'jam al-Sahaba, Ibn Qani' | `0351IbnQanic.MucjamSahaba` (2) | not found | 1,972 |
| Hilyat al-Awliya', Abu Nu'aym | `0430AbuNucaymIsbahani.HilyatAwliya` (2) | 3827 | 15,898 |

**Also in all three:**
- **One subject:** al-Adab al-Mufrad, al-Shama'il al-Muhammadiyya, the Zuhd books of Ibn al-Mubarak,
  Ahmad, Hannad and Abu Dawud, al-Kharaiti's Makarim al-Akhlaq, al-Amwal of Abu Ubayd and of Ibn
  Zanjawayh, Abu Dawud's al-Marasil, the Sahifa of Hammam ibn Munabbih, al-Tabarani's al-Du'a, Ibn
  al-Sunni's Amal al-Yawm wa-l-Layla, Ibn al-Muqri's Mu'jam, and the books of Ibn Abi al-Dunya
  (dozens in each source).
- **Creed:** al-Sunna of Ibn Abi Asim and of al-Khallal, al-Lalaka'i's Sharh Usul I'tiqad Ahl
  al-Sunna, al-Ajurri's al-Shari'a, Ibn Batta's al-Ibana al-Kubra, Ibn Khuzayma's al-Tawhid.
- **Later works with chains:** al-Baghawi's Sharh al-Sunna, Ibn Hajar's al-Matalib al-Aliya,
  al-Busiri's Ithaf al-Khiyara.

**OpenITI and Sanadset only (not on the Shamela shelves listed):** al-Sunna of Abdullah ibn Ahmad,
the Ibadi Musnad of al-Rabi' ibn Habib, the Zaydi Musnad Zayd ibn Ali (Sanadset: 686), and the two
above (Tahdhib al-Athar, Ibn Qani').

**OpenITI and Shamela, not Sanadset** (so we would split isnad from matn ourselves):
- with chains: Ibn al-Jarud's al-Muntaqa, al-Diya's al-Ahadith al-Mukhtara (in the table);
- later compilations, mostly without chains: Masabih al-Sunna, Mishkat al-Masabih, Jami' al-Usul,
  Majma' al-Zawa'id, Mawarid al-Zam'an, Misbah al-Zujaja, Jam' al-Jawami', Kanz al-Ummal, Umdat
  al-Ahkam, Bulugh al-Maram, al-Mundhiri's al-Targhib wa-l-Tarhib, Riyad al-Salihin, al-Daylami's
  al-Firdaws.

**Shamela only (with Sanadset where noted):** al-Ghaylaniyyat (shamela4-743; Sanadset 977),
al-Khila'iyyat (in parts), Ibn Hibban's original order (above), Ibn Hajar's Zahr al-Firdaws
(a selection from Musnad al-Firdaws).

**OpenITI only (Shi'i; Shamela 4 has none):** al-Kafi (`0329IbnYacqubKulayni.Kafi`, 3), Man La
Yahduruhu al-Faqih (`0381IbnBabawayhSaduq.ManLaYahduruhuFaqih`, 2), Tahdhib al-Ahkam
(`0460ShaykhTusi.TahdhibAhkam`, 2), al-Istibsar (`0460ShaykhTusi.Istibsar`, 1), Wasa'il al-Shi'a
(`1104IbnHasanHurrCamili.WasailShica`, 3), Bihar al-Anwar (`1111Majlisi.BiharAnwar`, 2),
Mustadrak al-Wasa'il (`1320NuriTabarsi.MustadrakWasail`, 1).

**Not found:** Fayd Kashani's al-Wafi; Shahrdar's Musnad al-Firdaws with its chains; Majd al-Din
Ibn Taymiyya's Muntaqa al-Akhbar as a book of its own (perhaps inside its commentary Nayl al-Awtar,
not checked). The lost musnads of Musaddad, Ahmad ibn Mani' and al-Harith ibn Abi Usama survive
inside al-Matalib al-Aliya, Ithaf al-Khiyara and al-Haythami's Bughyat al-Bahith
(`0807NurDinHaythami.BughyatBahith`, shamela4-4898), which are available.

**English:** our English source (fawazahmed0's copy of sunnah.com) has nothing beyond the seven
except Nawawi's Forty, the 40 Hadith Qudsi and Shah Waliullah's Forty. Other English sources were
not checked.

**Size:** OpenITI's token counts for the seven add up to about 2.8 million (Bukhari 611k, Muslim
513k). The large collections are each about as big as several of the seven together: al-Bayhaqi's
Sunan 2.6M, Musnad Ahmad 2.0M, Ibn Abi Shayba's Musannaf 1.4M, al-Tabarani's Kabir 1.6M.

### Evaluation after download (2026-12-10): fawazahmed0 vs Sanadset

`python code/pipeline/hadith_sources_check.py` → `output/reports/hadith_sources_check.md` (counts only).

| | fawaz Bukhari | Sanadset Bukhari | fawaz Muslim | Sanadset Muslim |
|---|---|---|---|---|
| Rows | 7,589 (1–7563 + 26 sub-numbers like 402.2) | 6,977 | 7,563 | 5,348 (book index 124) |
| Empty texts | 9 | 0 | 203 | 0 |
| Numbering | sunnah.com | its own (1–7031) | sunnah.com, + Abdul-Baqi `arabicnumber` on 7,219 | its own (2–5367) |
| Words with a vowel mark | 87.4% | 99.3% | 91.5% | 98.7% |
| Marks per letter | 0.77 | 0.87 | 0.80 | 0.86 |
| Isnad / matn | no | inline `<SANAD>` `<MATN>` tags + Matn column | no | same |
| Narrator names | no | tagged `<NAR>` (44,459) | no | tagged (55,906) |

- **Numbers do not match**: pairing by number fails (fewer than 0.5% similar). Pairing by
  content works: each Sanadset hadith is matched to fawaz by shared word 4-grams (letters only).
- **Bukhari**: 6,854 of 6,977 Sanadset hadith match a fawaz hadith with similarity at least 0.75
  (6,173 at least 0.95), in the same order for 6,835 of 6,853 steps. They cover 6,839 of the 7,580
  non-empty fawaz hadith.
- **Muslim**: 4,638 of 5,348 match at least 0.75 (3,597 at least 0.95), in order 4,625 of 4,637;
  they cover 4,634 of 7,360. Lower because sunnah.com gives each extra chain of a hadith its own
  record, which Sanadset often merges.
- **Vowels**: where both sources have the same letters and both mark the word, the marks agree on
  77–78% of words. Not yet broken down (case endings, partial marking, real differences).
- Other Sanadset books with "Sahih" and "Muslim" in the title: a *Mustakhraj* on Muslim (3,226
  rows, a different work) and two tiny ones. Not Sahih Muslim.

Conclusion: the two are independent witnesses of the same text, like KFGQPC and Tanzil for the
Quran. fawaz keeps the sunnah.com numbering and the English alignment; Sanadset is fuller in
vowels and is the only source of the isnad/matn split and the narrator tags, which can be carried
over to fawaz hadith through the content alignment. Sanadset alone covers the other collections.

### Authoritative base text (the hadith "KFGQPC")

Neither sunnah.com nor fawazahmed0 nor Sanadset names the printed edition its text follows.
For the Quran we follow an official print (KFGQPC); for hadith the equivalent is a recognised
printed edition, digitised with volume and page references:

| Collection | Reference edition | Why | Digital copy | Scan of the print |
|---|---|---|---|---|
| Bukhari | **al-Sultaniyya**, Bulaq 1311 AH (made for Sultan Abdulhamid II by al-Azhar scholars from al-Yunini's collated manuscript), photo-reprint Dar Tawq al-Najat 1422 AH (ed. Muhammad Zuhayr al-Nasir), Abd al-Baqi numbers in the margin | The usual benchmark text of Bukhari; fully vowelled print | [Shamela book 1681](https://shamela.ws/book/1681) = this edition (per its card); in OpenITI as `0256Bukhari.Sahih.Shamela0001681-ara1` | archive.org copies of the Sultaniyya |
| Muslim | **Muhammad Fu'ad Abd al-Baqi**, Dar Ihya' al-Turath al-'Arabi (1374 AH / 1955) | The standard numbering (1–3033) cited everywhere; fawaz's `arabicnumber` already uses it | Shamela book 1727; in OpenITI as `0261Muslim.Sahih.Shamela0001727-ara1`, collated against the printed PDF (OpenITI metadata) | [archive.org SASEH-Moslem](https://archive.org/details/SASEH-Moslem) (linked in OpenITI metadata) |

- **Shamela vs OpenITI**: the same digitisations. OpenITI is better for us: versioned in Git,
  metadata per text, editors' footnotes and introductions removed (the classical text is public
  domain; modern apparatus is not), volume/page markers kept so each hadith can cite "vol. 1,
  p. 6". *Vowelling not yet measured.*
- **archive.org PDFs**: page images of these same prints. Use them as the record for checking a
  difference by eye (as with a printed mushaf), not as data: OCR of vowelled Arabic is not
  reliable enough.
- **Other prints**: al-Maknaz (Jam'iyyat al-Maknaz al-Islami, al-Azhar-certified, fully vowelled)
  and Dar al-Ta'sil are well regarded. Dar al-Ta'sil's Bukhari is in Shamela 4 (book 1167), and so
  are other prints of each collection: see "Other prints in Shamela 4" (2026-12-25) below.

Proposed roles, as with KFGQPC and Tanzil: OpenITI/Shamela print = base text and citation
(volume, page, Abd al-Baqi number); Sanadset = second witness plus isnad/matn and narrator tags;
fawaz = sunnah.com numbers and the English alignment. Differences go to a report for your review.

### Print editions vs the digital sources (2026-12-11)

`python code/pipeline/hadith_print_check.py` → `output/reports/hadith_print_check.md` (counts only).
Each hadith of the print (OpenITI, Shamela digitisation) is matched by content to fawazahmed0 and
to Sanadset; letters only, because **the OpenITI texts carry no vowel marks at all**. (Corrected
2026-12-25: Shamela's own website text and its Shamela 4 copies of all seven prints are vowelled,
0.77-0.96 marks a letter; see "The seven against Shamela 4 and their scans".)

| | Bukhari (Sultaniyya / Tawq al-Najat) | Muslim (Abd al-Baqi) |
|---|---|---|
| Hadith units found in the print | 7,353 (numbers 3–7563, 208 gaps) | 6,463 (Abd al-Baqi numbers 100–3033; none before 100 in this copy) |
| Volume / page for each hadith | 7,352 (vols 1–9) | 6,461 (vols 1–4) |
| Numbers agree with fawazahmed0 (pairs ≥ 0.75) | 6,687 same, 64 different | 5,570 same, 69 different |
| Print words found in fawazahmed0 (letters) | 95.6% | 95.2% |
| Print words found in Sanadset (letters) | 96.1% | 99.2% |
| Closer to the print | Sanadset 3,525, fawaz 683, tie 2,615 | fawaz 2,166, Sanadset 1,030, tie 3,019 |
| One-word letter differences (print → fawaz / Sanadset) | 954 / 469 | 316 / 352 |

- The words missing from a witness are mostly **long runs** (5+ words), i.e. where a hadith
  starts or ends (chapter text, repeated chains), not variant readings. Real one-word differences
  are about 0.1–0.2% of words and formulaic: *bint* / *ibna*, *ibn* / *bin*, *haddathana* /
  *haddathani* / *'an*, a leading *wa-* / *fa-*, *'anhuma* / *'anhu*, *al-samawat* spelling.
- fawazahmed0 follows the print's numbering (Bukhari numbers, Muslim Abd al-Baqi numbers).
- **Vowels**: no digital copy of either print has them. The print's vowels exist only on the
  page (archive.org scans). So vowels must come from the two vowelled digital witnesses
  (fawazahmed0, Sanadset), checked against each other; where they disagree, the scan decides.
  (Corrected 2026-12-25: Shamela 4's copies of both prints are vowelled, close to the print but not
  mark for mark; see "The seven against Shamela 4 and their scans".)

### Disagreements broken down (2026-12-11)

**Vowels** (`hadith_vowel_check.py` → `output/reports/hadith_vowel_check.md`). Sanadset and
fawazahmed0 paired by content (similarity ≥ 0.9); words with the same letters, both vowelled,
compared letter by letter:

| | Bukhari | Muslim |
|---|---|---|
| Words compared | 430,282 | 242,007 |
| Identical marks | 94.8% | 94.0% |
| Only missing marks (style of vowelling) | 4.1% | 5.2% |
| Known convention | 0.8% | 0.5% |
| Case ending differs | 783 words (0.2%) | 403 (0.2%) |
| Different vowel inside the word | 503 words (0.1%), 368 distinct | 383 (0.2%), 265 distinct |
| One side unvowelled (not compared) | 53,282 words, almost all fawaz | 25,200 |

- **Style**: fawaz puts sukun on long-vowel letters; Sanadset marks case endings, the fatha
  before alif and the sukun on the article's lam. fawaz leaves 12.6% of Bukhari words bare,
  Sanadset 0.7%.
- **Conventions** (not reading differences): connecting vowel before alif wasla vs pausal sukun
  (*'an / 'ani*, *min / mina*, *qalat / qalati*): 2,505 / 1,120; *wa-huwa* vs *wahwa*,
  *wa-hiya* vs *wahya*: 863 / 48; *al-Musayyib* vs *al-Musayyab* (both accepted): 154 / 61.
- The same basic marks in both (U+064B–U+0652 only); fawaz has 31 / 32 U+FFFD (broken
  characters) and RTL marks.
- What is left (about 1,300 Bukhari and 800 Muslim words) is the review list: real
  differences in reading (active/passive, case, tanween on names), to settle against the scan.

**Numbering** (`hadith_print_check.py`, "Numbers to check" lists every number):

- Bukhari, pairing print hadith N with fawaz hadith N: 6,726 of 7,348 at similarity ≥ 0.75
  (5,495 ≥ 0.95). Lower pairs are mostly boundaries: the print attaches the next chapter's
  heading text (verses, unattributed reports) to the hadith before it.
- fawaz's hadith follow the print's order: 7,378 placed, 29 order breaks.
- 210 numbers are missing from the print text: 57 have the text in place but no number marker
  (parser or digitisation), 134 have fawaz's text only elsewhere in the print (the slot between
  N−1 and N+1 is empty in both Bukhari digitisations, Shamela and JK), 5 not found, 4 empty in
  fawaz too, 10 undecided. The 134 are the important ones: either sunnah.com numbering counts
  hadith that this print does not print at that place, or both digitisations dropped them.
  Check a few against the scan.
- Muslim, by Abd al-Baqi number: 2,837 numbers in both; 2,655 agree at ≥ 0.95 (all records
  of the number joined). fawaz has more records for 767 numbers (sunnah.com splits chains).
  92 numbers below 100 exist only in fawaz (the print copy has no numbers there), 34 more only
  in fawaz, 50 only in the print, 94 below 0.75 similarity: listed in the report.

### The hadith in `data/text` (decided by omer-Iqbal, 2026-12-23)

This replaces, for the hadith, the note of 2026-12-18 in `reviewed-edits.md` that the hadith
Arabic stays in the word table. It follows `text-corrections.md`.

- **The print's text, unchanged, is the first commit.** No vowel marks that the print copy does
  not have, no formatting change, no fixed digit inside a word. Approved changes (Nasa'i's 5,679
  trailing 0s) come in a commit of their own after it.
- **The sources' markup is theirs; ours is tags** (the user, 2026-12-23). The `###` heading marks
  (`### |`, `### ||`, `### |||`, `### $`), `#` (a new paragraph) and `~~` (the line goes on) are
  OpenITI's convention, and like the `PageV..P..` page markers, `ms` milestones and `#META#`
  header they are not printed in the book: OpenITI and Shamela added them. So are Shamela's
  `@QB@`/`@QE@`, `@MATN@`, stray `</span>` codes and `[sad: N]` page numbers. They stay in the file as
  the download has them, and the app hides them. The words after a heading mark (a chapter's
  title, a hadith's number) are the print's, as digitised. Anything we add is a tag, never a
  heading mark or other Markdown.
- **Tags, not headings,** mark the structure, so a hadith's end is as clear as its start. Built
  by `hadith_text.py` from h01's parse; every tag is a line of its own, so each line of the print
  stays as it was, and `hadith_text.strip` gives the file back byte for byte:
  - `<hadith n="12">` ... `</hadith>`: a hadith, from its number heading to its last paragraph.
    `n` is the place in its key (`bukhari:12`): the printed number, or for Muslim and Malik the
    order in the print. Where its number is printed again after a chapter heading and h01 reads
    the text that follows as the same hadith (Tirmidhi 1770, Malik 705 and 996), that stretch is
    `<hadith n="..." part="2">`.
  - `<chapter n="7">` ... `</chapter>` around a chapter's title (h01's `chapter_no`); the chapter's
    own text follows it, outside any hadith. A title that ends at a `</span>` of the print closes
    inside that line, before the `</span>` (Bukhari, 43).
  - `<book n="2" chapter="7">` ... `</book>` around a division's title, which also heads chapter 7;
    `n` is its order in the print.
  - The print's own markup stays as it is: OpenITI's `PageV..P..` page markers, `ms` milestones
    and heading marks, Shamela's `[sad: N]` page numbers and `@QB@`/`@QE@` Quran markers. (Page
    tags were planned, but where these markers stand means different things in different copies:
    turning them into tags would change the print's lines.)
  - h01 stops if the tags differ from its own parse of the print.
- **Each print has a permanent name;** the collection is the folder,
  `data/text/hadith/<collection>/<name>/<collection>.md` (sources in `data/text/hadith/sources.csv`):

  | Collection | Name | The print (from the copy's header) |
  |---|---|---|
  | bukhari | `tawq-al-najat-1422` | Dar Tawq al-Najat, 1st ed. 1422 AH, photo-reprint of al-Sultaniyya (Bulaq 1311), ed. Muhammad Zuhayr al-Nasir |
  | muslim | `dar-al-ihya-al-turath-al-arabi` | Dar Ihya' al-Turath al-Arabi, Beirut, ed. Muhammad Fu'ad Abd al-Baqi, no year |
  | abudawud | `al-maktaba-al-asriyya` | al-Maktaba al-Asriyya, Sidon and Beirut, ed. Muhyi al-Din Abd al-Hamid, no year |
  | tirmidhi | `mustafa-al-babi-al-halabi-1395` | Mustafa al-Babi al-Halabi, Cairo, 2nd ed. 1395 AH (the year from the scans notes; the header has none) |
  | nasai | `maktab-al-matbuat-al-islamiyya-1406` | Maktab al-Matbu'at al-Islamiyya, Aleppo, 2nd ed. 1406 AH, ed. Abd al-Fattah Abu Ghudda |
  | ibnmajah | `dar-al-ihya-al-kutub-al-arabiyya` | Dar Ihya' al-Kutub al-Arabiyya (Faysal Isa al-Babi al-Halabi), Cairo, ed. Abd al-Baqi, no year |
  | malik | `dar-al-ihya-al-turath-al-arabi-1406` | Dar Ihya' al-Turath al-Arabi, Beirut, 1406 AH |
  | musnad-ahmad | `al-risala-1421` | *Musnad al-Imam Ahmad ibn Hanbal*, Mu'assasat al-Risala, Beirut, 1st ed. 1416-1421 AH / 1995-2001 (the card: 1421 / 2001), ed. Shu'ayb al-Arna'ut, Adil Murshid and others, under Abd Allah ibn Abd al-Muhsin al-Turki, 50 vols (the last 5 indexes). Full name `musnad-ahmad-ibn-hanbal:al-risala-1421` |
  | sunan-darimi | `dar-al-mughni-1421` | *Musnad al-Darimi*, known as *Sunan al-Darimi*, Dar al-Mughni li-l-Nashr wa-l-Tawzi', Saudi Arabia, 1st ed., ed. Husayn Salim Asad al-Darani, 4 vols. The card says 1412 AH and 2000 CE, which disagree; 2000 CE is 1421, the year in the name. Full name `sunan-al-darimi:dar-al-mughni-1421` |

- **Musnad Ahmad and Sunan al-Darimi** (decided by omer-Iqbal, 2026-12-23): the prints above,
  chosen from the digitised editions in the survey (Ahmad: al-Risala, Mu'assasat Qurtuba, al-Maknaz,
  Alam al-Kutub; Shakir's Dar al-Hadith print is digitised in 8 of 18 volumes only. Al-Darimi: Dar
  al-Mughni, Dar al-Kitab al-Arabi 1407, al-Zahrani 1436, Dar al-Ta'sil 1436). Digital copies: OpenITI
  `0241IbnHanbal.Musnad.Shamela0025794-ara1` (OpenITI's primary version, the same print as the
  archive.org scan `musnadahmed` per its reviewer; Shamela 4 copy 6193 is the same digitisation with
  the print's pages) and `0255CabdAllahDarimi.Sunan.Shamela0021795-ara3` (Shamela 4 copy 5869).
- **Their keys are `musnad-ahmad:N` and `sunan-darimi:N`** (omer-Iqbal, 2026-12-23), not the
  short author names: Ahmad ibn Hanbal has other hadith books (al-Zuhd, Fada'il al-Sahaba, al-'Ilal)
  and "al-Darimi" is also Uthman ibn Sa'id al-Darimi (d. 280), whose books are built from hadith
  with chains. A key names the book. The seven keep their author keys (`bukhari:12`): renaming them
  would touch the word links, the commentaries and the edits made on the phone.
- **The place in the key is the printed number** (omer-Iqbal, 2026-12-24), as the print gives it:
  - `musnad-ahmad:2229` for a plain number;
  - `musnad-ahmad:2229m` for a number printed with mim after it ("2229 m -"; Ahmad 46, one of them,
    3666m, printed after 3702), a hadith of its own beside the plain number. Al-Darimi's 4 too:
    1224m and 1283m (mim), 402m and 2532m (the print writes out *mukarrar*, "repeated").
  - `musnad-ahmad:5562m1` for mim with a number (5562m1 to 5562m3);
  - `musnad-ahmad:8571/1` for al-Risala's numbered parts ("8571/ 1 -": 48 hadith under 22 numbers;
    three numbers, 9478, 10266 and 24009, also have a plain hadith before part 1). A lettered part
    keys as a, b, ... in abjad order: `musnad-ahmad:11073/a`. A "/" in a key was checked first: keys
    are only database values, CSV cells and tag attributes, split at ":" (the collection) and "#" (a
    word), never a file name or a link;
  - two numbers on one text ("9936 wa 9937 -", "19445 - 19446 -"): the key is the first number; the
    second is stored with it and finds the same hadith; the header shows both, as printed;
  - `N-2` for the second hadith under a number printed twice with no mark (Ahmad 1: 19048; al-Darimi
    5: 967, 1212, 1748, 2368, 2445; all seen on the scans), the rule of the rijal books; the app
    shows that the print repeats the number.
  - (The decisions on mim with a number, letters, two numbers and *mukarrar*: omer-Iqbal,
    2026-12-24.)

- **The app shows the hadith as printed** by default. The quotes stay as printed (the 2026-12-16
  change to guillemets is no longer applied).
- **The header shows only the print's own numbers** (for Muslim, Abd al-Baqi's where printed, else
  the number within its book); no sunnah.com number.
- **The vowels are stored separately,** from Sanadset or sunnah.com (fawazahmed0), word by word.
  The reader can choose to show them, and is told they do not come from the print.
- **Then the English** is placed against the hadith (audit H1), the English kept exactly as the
  source has it, under its own numbers, the final full stop added only when shown.

#### The files, and the database built from them alone (2026-12-23)

h01 reads the downloads and decides; what it decides is written into `data/text/hadith/` once,
and `hadith_db.py` copies the tables from those files alone (it never reads `data/raw`, never
matches or links). h01 runs `hadith_db` itself and stops if the copy differs from what it decided.
A file already there that h01 would now write differently stops the run: `--replace` only with
the user's yes. The columns are in `hadith_text.LINKS`.

- **Beside each print** (`data/text/hadith/<collection>/<print>/`):
  - `books.csv`, `chapters.csv`, `hadith.csv`: each hadith's and chapter's book (sunnah.com's for
    Bukhari and the Sunan), the books' names, and where each hadith's isnad split comes from;
  - `refs.csv`: the numbers other sources give (sunnah.com, Sanadset). The print's own numbers,
    volume and page are read from the print itself;
  - `vowels.csv`: a word's vowelled form and its source (`sanadset`, `fawaz` or `review`), by key
    and word position. A word not listed has the print's letters only. These vowels are not from
    the print;
  - `isnad.csv`: runs of words with their part (isnad or matn), Sanadset's chain and narrator.
- **The English** (`data/text/hadith/<collection>/<translation id>/`): `<collection>.md`, every
  fawazahmed0 record exactly as it is, between `<hadith n="..." arabic="..." book="..." in-book="...">`
  and `</hadith>` lines (`n` the record's own number); `placement.csv`: the hadith each record goes
  with. (The translation folder sits under its collection, beside the print.)
- **Splitting the text into words** is the same function in both scripts (`h01.tokens`), from the
  text alone, so the word positions the Lane links use do not move.
- **`data/text/hadith/corrections.csv`**, the corrections made in the app (`text-corrections.md`):
  `edition_id` is a print's name or a translation's id, `at` the hadith's `n` in that print or the
  English record's number. Empty for now. The print may differ from the download, and the English
  from fawazahmed0, only in the hadith and records it lists; any other difference stops h01.

#### The English placed by content (h01 1.15, 2026-12-23, audit H1)

Every fawazahmed0 English record with text is placed against a hadith by its Arabic record (the
same number); before, the 711 whose Arabic record was not placed were dropped.

- **Where the hadith's number is printed** (Bukhari and the Sunan, whose numbers are sunnah.com's),
  the record stays with that number.
- **Muslim and Malik** are placed by text: a record stays where its Arabic was placed if at least
  half is the same, else it goes to the hadith near it where most is.
- **A record not placed** (its number not printed: Bukhari 179, Tirmidhi 18, Nasa'i 1; its text
  not found: Muslim 458, Malik 51) goes to the hadith where most of it is: the one nearest by
  text, the hadith before the previous record's, or the three after it.
- **A record with no Arabic** (Tirmidhi 2, Ibn Majah 2) follows the record before it.
- **"The same"** is the words two texts share in order, as a share of the shorter: a hadith wholly
  inside a longer record is the same.
- **The mark.** Under half the same, or no Arabic to compare, the app shows the English with a
  mark: 87 and 4 (`hadith_translation_place.same`).
- **Counts.** English texts 35,264 to 35,975; hadith with none 415 to 391.

#### What the app shows (2026-12-23)

- **The hadith as printed:** each word as the print has it. A switch in the header shows the
  vowels of Sanadset and sunnah.com instead, with a line saying they are not from the print; the
  choice is kept.
- **The header** has the print's number only (Muslim: Abd al-Baqi's where printed, else "in book N").
  The book and chapter ranges use the print's numbers only. The list under the hadith still gives
  every number the sources have.
- **Hidden:** Shamela's @QB@/@QE@ in chapter titles and texts. The words already hide them, and
  the space before closing punctuation.

#### Musnad Ahmad and Sunan al-Darimi: Shamela 4's copies (2026-12-23)

The user chose Shamela 4's copy as the base of both prints, "if we can keep the editor notes
separate". Shamela 4 keeps what the OpenITI copies of the same typing drop: vowel marks (Ahmad
4.68 M, al-Darimi 0.54 M; Shamela's, not the print's, as the scans show below), every page's
volume and page (OpenITI gives about 1 page in 5 for Ahmad), and al-Arna'ut's footnotes (12.6 M
letters of takhrij and grading, not in OpenITI). `hadith_copy.py` writes each copy, as it is, to
`data/text/hadith/<folder>/<print>/` (`musnad-ahmad-ibn-hanbal/al-risala-1421/`,
`sunan-al-darimi/dar-al-mughni-1421/`; the keys stay `musnad-ahmad:N`, `sunan-darimi:N`):

- **`vol-VV.md`**: the volume's records in Shamela's page order (`shamela_page_id`; the download's
  line order is not the book's), each a line `<page n="V:P"/>` and then its text, Shamela's line
  break (CR) written as LF. Ahmad's copy has one record per printed page (23,339 in 45 volumes; vol.
  1 pp. 1-176 are al-Turki's and the editors' introduction, the Musnad starts at 1:177). Al-Darimi's
  has one record per hadith (4,840 in 4 volumes), with the page it starts on, so a page's marker can
  repeat; the print's page turns inside a record are Shamela's own `⦗N⦘` (1,019). Its first record,
  the print card, has no page: `<page n="1"/>`.
- **The editor's notes** in `vol-VV-editor.md`, each a block `<note ...>` .. `</note>`:
  - Ahmad: the footnotes of a page, as Shamela gives them, `<note page="V:P">` (23,136 pages; the
    text cites them "(N)", the numbers start again on each page; a footnote that runs on from the
    page before starts "="). The copy gives page 29:241 twice: the second's footnotes are
    `<note page="29:241-2">`.
  - Al-Darimi: Husayn Asad's grading, which Shamela gives as a line of its own after the hadith,
    starting with Shamela's title tag around "[ta'liq al-muhaqqiq]" (3,422). In the text the line is
    `<note n="K"/>`, K counting from 1; the editor file has `<note n="K">` and the line.
- **`toc.csv`** (hadith_copy 0.2): Shamela's table of contents as structure, in the text's order: `id`
  (the text's title tag `id=toc-N`), `parent`, `page`, and `title` only for an entry the text has no
  tag for (Ahmad 10 of 1,364, al-Darimi 2 of 1,398, as the toc gives it). Every tag is on the page
  the toc says. The books and chapters come from it: al-Darimi's 25 top entries (the introduction,
  the 23 kitab, one abwab) over 1,373 bab; Ahmad's 74 (the editors' introduction and the Musnad's
  groups) over 1,290 "hadith of ..." titles. The toc's wording differs from the titles as printed
  (no vowels): the app shows the printed title.
- **`copy.json`**: the copy (Shamela 4 book, the dataset's revision, the downloads' SHA-256), what was
  added, and counts. It holds no text: a run rewrites it when it finds otherwise.
- **Added, and nothing else:** the `<page>` lines, al-Darimi's `<note n="K"/>` lines, the editor
  files' `<note>` lines, and LF for CR. The proof: read back, the files give every record's text and
  footnotes character for character, in order, with its volume and page; the download is the one
  `data/raw/hadith/manifest-musnad-ahmad-sunan-darimi.json` pinned. Shamela's own markup stays (its
  `<span data-type="title">` titles); the app hides it.
- **Written once:** a run that would write anything different stops, unless `--replace` (the user's
  yes). The hadith tags h01 adds later (`<hadith>`, `<chapter>`, `<book>` lines) change no text, and
  a rerun accepts them.

#### The copies checked against the scans (2026-12-24)

`hadith_shamela.py` finds every hadith number in the copies (Ahmad 27,723 hadith, al-Darimi 3,545,
every key distinct). Each number out of sequence was looked up on the print's scan, one page at a
time (omer-Iqbal's yes: "only the pages needed"): 40 pages, 14 MB, in `data/raw/hadith/scans/`,
never committed. The scans: archive.org `musnadahmed` (`ahmd_01.pdf` .. `ahmd_50.pdf`, leaf =
printed page - 1 in every volume) and `SunanDarimiDarani` (`sdarmi.pdf`, all 4 volumes, leaf =
printed page - 1 throughout). Al-Darimi's title page confirms the print: Dar al-Mughni, Riyadh, 1st
ed. 1421 AH / 2000 CE, ed. Husayn Salim Asad.

- **Ahmad: the copy mistypes 7 numbers;** the key is the print's: 13549 (typed 13349, 21:178),
  16662 (16663, 27:222), 22670 (22669, 37:342), 22793 (22293, 37:454), 24009 (24003, 39:433), 25754
  (25194, 42:491), and 15414/2 (typed "15414/1" again, 24:139).
- **Ahmad: the print's own:** 19048 printed twice (31:394, the second with a solid circle) is
  19048-2; 3666m is printed after 3702 (6:234); 9126 is not printed (15:64), and the editors' note
  (*tanbih*) says the slip in numbering was kept on purpose.
- **Al-Darimi: the copy mistypes 1:** 699 (typed 672, 1:532). The print itself skips 10 numbers
  (589, 667, 688, 954 with an unnumbered paragraph in its place, 959, 1696, 1707, 1868, 2088, 2149)
  and repeats the 5 above.
- **The vowels and some marks are Shamela's, not the print's.** Ahmad's print vowels lightly (a few
  words); the copy vowels every word. The print quotes with guillemets, the copy with straight
  quotes; the print's solid circle is typed as a bullet. Al-Darimi's print vowels the matn and leaves
  the chain mostly bare; the copy vowels both. The words checked agree (the hadith numbers' pages;
  the pilot below found word differences on other lines).
- **Al-Darimi's copy lacks the print's apparatus:** none of its "[ra: N]" cross-references or
  "(ka: N)" manuscript page references (0 of each in the copy), no footnote marks in the text, and
  each of its 3,422 editor notes is one short grading line (56 to 86 characters on the hadith
  checked), where the print's footnotes also give the takhrij, the manuscripts' variants (sigla q,
  k, d: none in the copy) and glosses.

#### The base should match the print (omer-Iqbal, 2026-12-24)

- **The decision:** the base text mirrors exactly what the print has, its own vowels included;
  Shamela's vowels go in a separate file. A reader who wants vowels sees them; a reader who wants
  the print as printed turns them off. How to make that base is still open.
- **No digital copy matches either print** (searched 2026-12-24). Every text copy online is the one
  Shamela typing: Ahmad on shamela.ws 25794, ketabonline 3161 (the same vowelled text, 0.34 marks per
  letter, the same typo 13349), turath.io, islamarchive, a Rufoof e-book, OpenITI's Shamela0013157
  and Shamela0025794; al-Darimi on shamela.ws 21795, ketabonline 2802 (the same 4,840 records) and
  OpenITI's ShamAY0033928. Every OpenITI version of both books has no vowel marks at all.
  archive.org's machine reading of the al-Darimi scan has the footnotes but has lost almost every
  vowel (0.04 marks per letter) and 30-45% of common words ("akhbarana" 1,795 against the copy's
  2,554). So the print's own vowels exist only on the scans.
- **Where Shamela's vowels come from is not stated** (the cards say nothing; Ahmad's copy is
  Shamela's version 2.0). The older Shamela typing, as OpenITI keeps it, had the print's guillemets
  (Ahmad 33,058, al-Darimi 3,772) where Shamela 4 has straight quotes, so the full vowels and the
  quotes changed in a later Shamela update. Shamela's vowels agree with Sanadset's far more closely
  than independent vowellings do (aligned words, 1,500 Sanadset hadith each: Ahmad 91.5% the same,
  5.6% one side lacks a mark, 1.8% ending differs, 0.23% differs inside the word; al-Darimi 96.8%,
  0.4%, 2.6%, 0.14%; against 1.2-2.3% inside the word between the commentaries and our hadith). Both
  likely descend from one older fully vowelled digital text, not from these prints.
- **Al-Darimi's footnotes:** no fuller copy was found, so Shamela's copy is used, and the app says
  it gives only the editor's grading, not the print's footnotes (omer-Iqbal's fallback, 2026-12-24).

#### Pilot: al-Darimi read from the scans (2026-12-24)

To see whether the print-exact base can be made by reading the scans, 23 al-Darimi pages (the ones
already downloaded, 2,265 words) were each read twice by Claude, independently: once from the whole
page image, once from the page cut into strips enlarged 2x. Each reading was guided by Shamela's
page text for the words and wrote the print's marks and punctuation as seen. A third check read
39 random lines (319 words) blind, from crops enlarged 3x, and judged the words where the two
readings disagreed. Scripts and readings are in the session's scratchpad (not kept).

- **Letters and punctuation:** the two readings agree on 264 of 265 lines once marks are removed
  (the one exception is a Quran verse). Shamela's copy differs from the print on these 23 pages:
  17 word differences (names such as Umar/Amr and Sumayr/Shumayr, words added or missing,
  "haddathana" written out where the print has "thana", a verse cut short, a verse reference
  added; several match a variant the print gives in a footnote); 11 eulogies the print spells out
  where Shamela has a ligature character; 12 cross-references "(k: N)" and "[r: N]" in the text and
  82 footnote marks that Shamela leaves out; 70 small alifs (U+0670), none in Shamela; the print's
  own punctuation (colons 170 against Shamela's 117, full stops 88 against 10, guillemets 27 pairs
  against 59).
- **Vowel marks:** the print leaves 27.5% of words bare (most chains); Shamela 0.4%. The two
  readings agree on the marks of 96.7% of words. Of the 75 words where they disagree, 49 could be
  judged on the crops: the strips reading was right 32 times, the whole-page reading 12, neither 5;
  the right one usually had fewer marks (readers add marks the print lacks). Of the 319 words the
  blind check read where both readings agree, 311 match (97.5%); the 8 others were all doubtful to
  the checker too. The hard marks: a kasra before a long ya, a shadda with kasra on a final ya, a
  fatha on vocative ya, two fathas side by side. The scans used are archive.org's half-size images
  (about 1,950 pixels wide), where a mark is a few pixels.
- **Cost:** a reading took about 17,000 (whole page) to 20,000 (strips) tokens a page and about
  40 seconds a page per reader; the checks about 3,000 tokens a word. The prints have 1,879
  (al-Darimi) and 23,338 (Ahmad, 45 volumes) pages of text.

#### Copies of other prints (2026-12-24)

Asked whether any digital copy, even of another print, is backed by its print. Every copy found is
listed below with the print it names. None has been checked against a scan of its own print. The
al-Darimi copies were tested at the 14 places on the pilot pages where Shamela's words differ from
the Dar al-Mughni print: P = has the print's word, S = has Shamela's, o = something else, - = place
not found. Marks per letter count the vowel marks.

| Copy | Print it names | Marks per letter | P / S / o / - |
|---|---|---|---|
| shamela.ws 21795 (Shamela 4 5869) | Dar al-Mughni, ed. Husayn Salim Asad, 4 vols | 0.73 | 0 / 12 / 0 / 2 |
| OpenITI Shamela0021795 | the same (older Shamela typing) | 0 | 0 / 11 / 3 / 0 |
| shamela.ws 36114 (OpenITI Sham19Y0036114) | ed. Marzuq al-Zahrani, self-published 1436/2015, 2 vols; the card says he "fixed its texts" (dabt, which usually means vowelled them) and that the numbering matches the print | 0.66 on the page counted online; 0 in OpenITI | 2 / 7 / 3 / 2 |
| OpenITI ShamAY0038095 | Dar al-Ta'sil, Cairo, 1436/2015, 3 vols. Its own note: made from Dar al-Ta'sil, Dar al-Basha'ir (two prints) and Dar al-Mughni; Dar al-Ta'sil's text and numbering, except where its makers judged another print right | 0 | 2 / 6 / 5 / 1 |
| OpenITI JK000842; ShamAY0033928 (with Asad's grades) | ed. Fawwaz Zamarli and Khalid al-Sab' al-Alami, Dar al-Kitab al-Arabi, Beirut, 1407 | 0 | 7 / 3 / 3 / 1; 5 / 4 / 4 / 1 |
| OpenITI ShamAY0033961 (from yasoob.com); Shia001713Vols | ed. Muhammad Ahmad Dahman, Damascus, 1349 | 0 | 7 / 3 / 3 / 1 (both) |
| sunnah.com/darimi | none named; its own numbering (book 1 starts at 650) | 0.86 | not tested |
| amrayn.com/darimi | none named; 3,546 hadith and Asad's grades | not counted | not tested |

- **What the test shows:** the JK, Dahman and Shia copies agree at all 14 places, so they are one
  typing. The al-Zahrani and Dar al-Ta'sil copies agree with each other at 13 of 14; at 5 places
  both read as Shamela does, against the Dar al-Mughni print. So Shamela's copy there follows the
  newer editions' reading, not its own print (the print gives some of these in its footnotes). One
  place is Shamela's alone: the verse reference it adds. At one place every copy has Sumayr where
  both pilot readings have Shumayr: to check on the scan.
- **Musnad Ahmad copies:** al-Risala (shamela.ws 25794, OpenITI Shamela0025794 and 0013157);
  al-Maknaz, Jam'iyyat al-Maknaz al-Islami 1431/2010, 12 vols, a fully vowelled print (OpenITI
  ShamAY0033936, no marks, numbered by Shamela); Alam al-Kutub, Beirut 1419/1998, ed. al-Sayyid Abu
  al-Ma'ati al-Nuri, 6 vols (ShamAY0033963); Mu'assasat Qurtuba, Cairo, 6 vols, with al-Arna'ut's
  grades (ShamAY0033964, JK000145); Ahmad Shakir, Dar al-Hadith 1416/1995, his 8 vols
  (Shamela0098139); Shia001707Vols, 6 vols, print not named; sunnah.com/ahmad (print not named,
  fully vowelled, English and grades from Darussalam, says 28,199 hadith). None is tested: there
  are no test places for Ahmad.
- **shamela.ws now has only two al-Darimi texts** (21795 and 36114). The Dar al-Ta'sil, Zamarli
  and Dahman copies survive only in OpenITI, without vowel marks.
- Testing sunnah.com's al-Darimi needs its 24 book pages read by script; that was not done.

#### The seven against Shamela 4 and their scans (2026-12-25)

For issues 78-81 (the user's checks of 2026-12-24). The user's decision (omer-Iqbal, 2026-12-25):
download Shamela 4's copies of the seven and spot-check them on the scans; **keep the OpenITI-based
texts in `data/text/hadith/` as they are**, so that the app can later show both copies. A Shamela 4
copy, if used, is stored beside the OpenITI one, never in its place.

**The downloads.** `data/raw/hadith/shamela4/<id>/` (pages.jsonl, toc.jsonl, book_metadata.json),
pinned in `data/raw/hadith/manifest-seven-shamela4.json` (Hugging Face revision 07554bee48, the one
of the Ahmad and al-Darimi download; 54.6 MB, each file checked against its LFS SHA-256). Each is the
same Shamela book as our OpenITI source (its `shamela_id` is the OpenITI ShamelaNNNN number):
Bukhari 1458 (1681, al-Sultaniyya via Tawq al-Najat 1422), Muslim 1481 (1727), Abu Dawud 1480
(1726), Tirmidhi 1279 (1435), Nasa'i 797 (829, the Egyptian print, Abu Ghudda's numbers), Ibn Majah
1095 (1198), Malik 1468 (1699). Shamela 4 marks the print's page turns inside the text (U+2997 N
U+2998); on the scans they fall exactly at the print's page turns.

**Their letters against our stored text** (vowel marks removed; Shamela's ligature signs U+FDFA,
U+FD40-FD4F and U+FDFB-FDFF written out as the words they stand for; Shamela's footnotes, tags and
page marks left out; the alignment re-synchronises on runs of words that occur once):

| | Words in ours | Same | One-word changes | What else differs |
|---|---|---|---|---|
| Bukhari | 603,614 | 95.0% | 1,468 | ours has the sura names of verse references, 1,281 stray "s" (sad); spellings: ours al-samawat 68 / Shamela al-sama'awat 66, bint/ibna, "ba'da ma" / "ba'dama"; a few real ones (haddathana/'an, "Anas bin Malik"/"Anasan") |
| Muslim | 498,138 | 98.1% | 2,500 | bin/ibn 439, Yahya with a dotted final ya in Shamela 141, anna/inna 136, zakariyya/zakariyya' 42, "ha huna"/"hahuna"; Shamela fills in Abd al-Baqi's book numbers |
| Abu Dawud | 344,580 | 99.7% | 1 | only Shamela's inline numbers and 880 stray "s" in ours |
| Tirmidhi | 377,996 | 100% | 0 | none |
| Nasa'i | 354,603 | 98.4% | 647 | Ishaq: ours 512 without the long alif, 303 with; Shamela 814 with. Isma'il likewise (260/208; Shamela 468 with); akhbarana/anba'ana 15 |
| Ibn Majah | 260,065 | 99.98% | 0 | only Shamela's inline numbers |
| Malik | 146,475 | 99.7% | 2 | only Shamela's inline numbers and 447 stray "s" in ours |

So Shamela 4's vowels can be laid on our words wherever the letters agree: all of Tirmidhi and Ibn
Majah, nearly all of Abu Dawud and Malik, 95-98% of Bukhari, Muslim and Nasa'i. (The "radiya Allahu
anhu" that first looked missing in Shamela is there as a ligature sign.)

Of the words that differ, apart from numbers and the stray "s": in Abu Dawud, Ibn Majah and Malik
11-33 places each, all spelling only (alif, hamza, dotted ya, ta marbuta, words joined or split);
Nasa'i 1.21% of words spelling only (Ishaq, Isma'il) and 0.5% other; Muslim 0.61% spelling only and
1.7% other (chain segments in one copy only, Shamela's 558 "m" signs, blessings); Bukhari 0.17%
spelling only and 3.3% other (ours has the sura names of verse references, Bukhari's "qala Abu Abd
Allah" remarks and some "bab" words where Shamela has none), and 1.5% the alignment could not follow.

**What each copy says it is.** Each Shamela 4 card names the same printing as our scan (Nasa'i: the
Egyptian print of al-Maktaba al-Tijariyya, 1348, with Abu Ghudda's numbers, whose 1406 reprint is our
scan; Bukhari: al-Sultaniyya, Bulaq 1311, in Dar Tawq al-Najat's 1422 photographic reprint) and says
"the book's numbering agrees with the print", that is its pages. None says its words were typed letter
for letter from the print, and the samples show the typists' habits (abbreviations written out,
"qala" added, names' long alif).

**The scan check.** Ten printed pages per print (the issue hadith: Tirmidhi 1205 and 1322, Abu Dawud
1250; places where the two copies differ; random pages), each read against Shamela 4's vowelled text
there. 99 scan files, 52 MB, in `data/raw/hadith/scans/<item>/` (30 of them unusable: Bukhari's first
set too small to read, Muslim's first set one page early and Ibn Majah's one page late, see below).

| Print | How much the print vowels | Shamela 4's vowels against the print's | Words: Shamela's letters (and ours) against the print |
|---|---|---|---|
| Bukhari (Sultaniyya) | partly: Quran and short reports fully; common words, case endings, wa-/fa- and the al- bare | never against a mark of the print (1 exception in 271 words), but marks 130 of 271 words the print leaves bare | the print writes names without the long alif (Ibrahim, Harun, Ishaq, Khalid, Uthman, Isma'il, Sulayman); both copies have the alif. Ours has the print's al-samawat and "iswa"; Shamela has the print's joined "arba'ami'a". Variant sigla over words, not in either copy |
| Muslim (Abd al-Baqi) | fully, except the notes, bab titles and each entry's bold opening "haddathana" | of the words Shamela vowels, 90% are the same; 84 of 406 words have no marks in Shamela; Shamela lacks the small upright alif, adds a shadda on "Allah" | ours matched the print at 3 places, Shamela at 1; Shamela alone has "inna", "'asani", "bi-l-sabt" against the print; Shamela fills in book numbers where the print has "(...)" |
| Abu Dawud (Muhyi al-Din) | about 13% of words (chains bare; rare words, the Prophet's words) | never against a mark of the print (1 doubtful), but marks the other 87% | the print shortens every "haddathana" after a chain's first to "thana" (7 times in 5 samples); both copies write it out (11,414 "haddathana" in ours, 1 "thana"); Shamela has one "qala" the print lacks |
| Tirmidhi (al-Halabi) | vols 3-5 fully; vol 2 (Shakir) lightly | 88% with no visible difference; Shamela adds a shadda on "Allah" and similar, writes "'an" with a sukun where the print has "'ani", a fatha for the small upright alif | Shamela's letters, and so ours, add "qala:" between the links of a chain in every sample (the print has a full stop); hadith 1205 has "qala: haddathana Hammad" for the print's "anba'ana Hammad"; one grading reads "hasan sahih" where the print has "gharib" (p. 5:693); "tabaraka wa ta'ala" once not in the print; Ishaq and al-Harith with the alif |
| Nasa'i (Egyptian) | the Sunan's text fully | 154 of 184 words the same; Shamela drops the wasla sign and the shadda and small alif of "Allah", adds a kasra under the hamza; 2 real differences | the print writes Ishaq without the long alif (as ours mostly does; Shamela always with); Shamela lacks one blessing the print has (hadith 691) |
| Ibn Majah (Abd al-Baqi) | fully, chains included (396 of 398 words; the editor's notes and "fi al-zawa'id" bare) | 367 of 398 words the same (92%); 16 are the small upright alif as a fatha ("Allahi" 11 times, al-Rahman, al-Harith); 2 real case endings (Hassanin / Hassana, ghayri / ghayra); 8 marks only in Shamela | Shamela's letters, and so ours, put "qala:" before the next "haddathana" of a chain at all 15 such places in the samples, where the print has ". thana" (11), ". haddathani", "ana" or ". anba'ana"; one place reads differently (p. 390: "qala Salama ibn Nubayt. ana" in the print, "qala: haddathana Salama ibn Nubayt" in Shamela); the print writes "ibn" with an alif at the start of a line |
| Malik (Abd al-Baqi) | fully (each entry's bold opening "haddathana" has only its shadda) | 242 of 283 words the same (86%); nearly all the rest is Shamela's modernising (the small upright alif as a fatha, a shadda on "Allah", the bold verb vowelled); real differences: al-Musayyab / al-Musayyib (2), "'ani" / "'an" (1) | one: the print has "Hisham bin Hisham bin Utba" (p. 727) where both copies have "Hashim bin Hashim" (usually Hashim: perhaps a misprint, for the user's list); Shamela adds sura references; "tabaraka wa ta'ala" is in words in the print, as in ours |

- **Blessings:** Bukhari, Abu Dawud, Tirmidhi and Nasa'i write them in words. Muslim, Ibn Majah and
  Malik use a small ligature for the blessing on the Prophet and for "radiya Allahu anhu/anhuma" (words
  in bab titles; Malik's "tabaraka wa ta'ala" and Ibn Majah's "alayhi al-salam" in words). Our
  OpenITI copies write them all in words; Shamela uses ligature signs. The words are the same.
- **Line breaks:** no print breaks between a chain and its text. Bukhari runs everything on (a new
  hadith starts mid-line with a large "haddathana"); Muslim, Abu Dawud, Tirmidhi, Ibn Majah and Malik
  start a paragraph for each hadith (Muslim also for an added remark, "qala X:", Tirmidhi for "qala Abu
  Isa" in vol 3 and for the grading in vols 4-5, Ibn Majah for "qala Abu Abd Allah" and a narrator's
  remark, Malik for "qala Yahya:" and "qala Malik:"); Nasa'i runs hadith on until a chapter title.
  Shamela's line breaks are mostly its own. The print's paragraphs would have to be marked from the
  scans.
- **Numbers:** Tirmidhi prints the second 1322 as "1322 m" (a separate mim), with its own footnote
  "1322m" (issue 78). No other sampled page has a mim. Shamela 4 also types 1322 twice; it has the mim
  only at Nasa'i 512 and 3721.
- **Page maps and our pages:** for a page number from Shamela 4, Muslim's scan map
  (`data/text/scans/hadith/muslim/scans.csv`, gap -2) opens the page before, and Ibn Majah's (gaps 0
  and -720) the page after, on all 10 sampled pages (the viewer's leaf n47 of Ibn Majah vol 1 shows
  p. 48). But the maps were fitted to our own page numbers (scan_hadith.py), and those are one off in
  the other direction: h01 reads Ibn Majah's OpenITI page markers as page starts and Muslim's as page
  ends, and they behave the other way round (a word's Shamela page against the marker before and after
  it). Hadith pinned by the scan's OCR have our page one below Shamela's (Ibn Majah, 90-93%) or one
  above (Muslim, 91-94%); in the other five prints they agree with Shamela's (74-97%). So the links
  are mostly right and the page numbers shown are wrong; moving the maps alone would break the links.
  Measured against Shamela 4's page of each hadith's first words (2026-12-25), the link opens that page
  for: Bukhari 61.7%, Muslim 45.7%, Abu Dawud 93.5%, Tirmidhi 98.5%, Nasa'i 67.2%, Ibn Majah 55.9%,
  Malik 79.7% of hadith, nearly all the rest one page off. These are mostly hadith whose page the OCR
  could not pin: they keep the page of the nearest OpenITI marker, and the copies mark only some pages,
  while Shamela 4 marks every page (issue 93). In Tirmidhi
  vol 3 both copies' page numbers run one too high from somewhere between p. 282 and p. 502; the scan
  links still land on the right page, because the map was fitted to these numbers (issue 94).

**What follows.** No digital copy of the seven has its print's vowels mark for mark: in the partly
vowelled prints (Bukhari, Abu Dawud) Shamela 4 agrees with every mark the print has and adds many; in
the fully vowelled ones it agrees on about 85-90% of words, in a modernised style. Our "as printed"
view (letters only) is therefore not as printed for the vowelled prints. And neither copy's words
mirror the print: both differ in spelling habits and in some real places (issue 95). The largest is
in Tirmidhi and Ibn Majah, where both copies write "qala: haddathana" between the links of a chain and
the samples' prints have a full stop and "thana" or "haddathana": our texts have 4,984 (Tirmidhi) and
5,612 (Ibn Majah) "qala haddathana" pairs, and how many of them the prints lack is not counted yet.
Abu Dawud's print shortens to "thana" as well, without the "qala". Likely misprints of the prints
found on the way are listed for the user in issue 96; the next steps of issues 78-81 are in their rows.

#### Decision: Shamela's copies, backed by the print (omer-Iqbal, 2026-12-25)

This replaces "The base should match the print" (2026-12-24) for every hadith collection.

- **The shown text is Shamela 4's copy** of each print: the seven, Musnad Ahmad and al-Darimi. It is
  stored as it is, beside the OpenITI copy, which stays unchanged in `data/text/hadith/`, so that the
  app could show both later (not needed now).
- **A short note for each collection** tells the reader that the digital text differs from the print
  in its vowels and spelling. Where the typing writes out the print's abbreviations in the chains
  ("thana" as "haddathana") or adds words there ("qala"), the note also says that some words of the
  isnad differ from the print: so far Abu Dawud, Tirmidhi, Ibn Majah and al-Darimi (found on the
  sampled pages; another print may show it on a larger sample).
- **The principle for every import from now on:** a digital copy is imported when its print is
  scanned online and the copy follows that print's pages, so that every page can be opened on the
  scan, even if it differs from the print in vowels, spelling and some isnad words. A spot check of
  about 10 scan pages says which, and the collection's note says so.
- **The goal:** over time, every hadith collection available online that can be backed by a print in
  this way.

**The work (P2, from 2026-12-25):**

1. Done: `hadith_copy.py` 0.3 writes the seven's Shamela 4 copies, as they are, to
   `data/text/hadith/<collection>/<print>/shamela4/` (vol-VV.md, vol-VV-editor.md with the editors'
   footnotes, toc.csv, copy.json), proved character for character against the pinned download
   (`manifest-seven-shamela4.json`). One record per hadith, with the page it starts on: Bukhari
   11,208, Muslim 7,495, Abu Dawud 7,207, Tirmidhi 6,463, Nasa'i 8,314, Ibn Majah 5,910, Malik 2,643.
   Bukhari's and Nasa'i's introduction (a part named in words) is volume 0.
2. Done: `hadith_copy_tags.py` put the OpenITI copy's hadith, chapter and book tags in the Shamela
   copies, at the words they stand before (the words of the two line up: Abu Dawud, Tirmidhi, Ibn
   Majah and Malik 99.99-100%, Nasa'i 99.4, Muslim 98.6, Bukhari 95.9%), so the keys, the English, the
   references and the books stay as they are. `hadith_copy.strip_copy()` gives each copy back. Checked
   against the OpenITI copy: every hadith starts with the same printed number and every title has the
   same words in Abu Dawud, Tirmidhi, Ibn Majah and Malik. What differs is the copies, not the tags:
   - Bukhari: 9 hadith are not in Shamela's copy (a row of dots in their place: 173, 646 and 7 more),
     22 are numbered one apart (583, 873, 1543, 4017, ...), 64 chapter titles are not in the copy and
     61 are worded differently;
   - Muslim: 1 hadith is not in the copy (24, a chain without a number); in the first books the copy
     prints both numbers, "73 - (46)", where the OpenITI copy prints one; 66 titles worded differently;
   - Nasa'i: 3 hadith numbered one apart (3722, 3723), 2 titles worded differently.
3. Done for the seven (Musnad Ahmad and al-Darimi still to tag): `hadith_db.py` 1.1 reads the tagged
   Shamela copy (`hadith_copy_read.py`) as the shown text: its words with its own vowels (vowels.csv is
   not used for them), the number printed at each hadith (and Muslim's Abd al-Baqi number), each
   hadith's volume and page from the copy's page lines and page turns, chapter and book titles; the
   isnad runs carried to the copy's words (`hadith_copy_tags.py` 0.2 wrote `shamela4/isnad.csv`; runs
   on words the copy lacks, mostly a blessing it writes as one sign, are left out: Bukhari 4,051 of
   92,238, Muslim 850, Abu Dawud 225, Nasa'i 222, Tirmidhi 22, Ibn Majah 9, Malik 1). The 10 hadith
   the copy lacks (Bukhari 9, Muslim 1) are shown from the OpenITI copy. Words now 2,216,010 (were
   2,430,396: the copy writes the blessings as one sign, not a word); narrator mentions 201,259 (were
   201,583). The hadith's page in the hadith table now follows the copy: the same as before for
   Tirmidhi 99.6%, Abu Dawud 90, Malik 74, Nasa'i 64, Bukhari 62, Ibn Majah 33, Muslim 27%. The links to
   the scans still use pages.csv: rewriting it from these pages (scan_hadith.py --replace) and
   moving the gaps waits for the user's yes (issue 93). Done with the user's yes (2026-12-25):
   `scan_hadith.py` 0.3 `--replace` rewrote pages.csv for all seven from these pages, and scans.csv for
   Muslim (gap -1, was -2) and Ibn Majah (-1 and -721, were 0 and -720); every hadith has a scan page.
   A page line out of its volume's order in the copy is not used (`hadith_copy_read.py`): Shamela
   starts two Nasa'i parts and four Tirmidhi parts with the page of the part before ("2:463" then
   "2:5"; in Tirmidhi the page is wrong, in Nasa'i the volume), and labels one Muslim page 1 between 9
   and 10. The 6 hadith on them take the OpenITI copy's page; muslim:1 is on p. 9; the 10 hadith the
   copy lacks take the page where their tag stands. Chapter titles the copies lack (shown empty:
   Bukhari 64, Muslim 58, Nasa'i 3), and Shamela headings inside a hadith's text (mostly inside the
   OpenITI hadith already): issue 98. P3 agreed (2026-12-25): rebuild on the new text, no map of old to new positions
   needed. hadith_word must keep: text = one token, vowelled, Arabic letters and marks only (no
   Shamela markup, no inline hadith numbers); part = isnad, matn or other; narrator > 0 on the tokens
   of a narrator's name; positions unique integers within each key. P3 then reruns h02 and d22 (their
   position-keyed files in data/text are replaced with the user's yes), d13, lane_salmone_db and
   app_bundle. hc_place.py and hc_check.py (hadith commentaries) also read hadith_word: their owner
   is told.
4. Done, as drafted (the wording waits for the user's word): the collection's note in the app
   (`hadith_note.dart`), on the collection's page and just before each hadith's link to the print:
   "Digital text: Shamela's copy of this print. Its vowel marks and spelling differ from the print in
   places", for Abu Dawud, Tirmidhi, Ibn Majah and al-Darimi with ", and so do some words of the
   isnad". The vowels show by default; the vowels button hides them, a reading aid (the user,
   2026-12-25): the marks are taken off the words, chapter titles and introductions as shown.
5. The quality gate, the phone, and the issues (78-81, 93, 95) updated.

#### The note on the digital text (issue 95; omer-Iqbal, 2026-12-26)

Read this before changing the note. **The wording** (`hadith_note.dart`), on each collection's page and
before each hadith's link to the print:

- every collection shown from Shamela's copy (the seven; Musnad Ahmad and al-Darimi when they are in):
  "Digital text: Shamela's copy of this print. Its vowel marks and spelling differ from the print in
  places."
- Abu Dawud, Tirmidhi, Ibn Majah (and al-Darimi): the same, ending "..., and so do some words of the
  isnad."
- Tirmidhi also: "A grading may also differ from the print."

The user's decision (2026-12-26): keep the drafted wording for now, add the grading line for Tirmidhi.
"A few words" (for all seven) was offered and not taken; it may come back if more differences are found.

**What the copies were found to differ in**, Shamela's copy against the print on about 10 scan pages
per print ("The seven against Shamela 4 and their scans" above): a sample, not every difference.

| Collection | Vowels | Spelling | Isnad words | Other words |
|---|---|---|---|---|
| Bukhari (Sultaniyya) | the print vowels some words; Shamela never against them, adds marks to about half the bare words | names without the long alif in the print (Ibrahim, Ishaq, Uthman ...), with it in Shamela | none found | none found; the print's variant-reading signs are not in the copy |
| Muslim (Abd al-Baqi) | print full; 90% the same where Shamela vowels; some words bare in Shamela | small upright alif missing, shadda on Allah | none found | 3 words ("inna", "'asani", "bi-l-sabt"); numbers where the print has "(...)" (hidden by the issue 104 setting) |
| Abu Dawud (Muhyi al-Din) | print about 13% of words; Shamela all | | the print's "thana" written out "haddathana" (7 in 5 samples); one "qala" not in the print | none found |
| Tirmidhi (al-Halabi; vol 2 Shakir) | 88% with no visible difference; modernised marks | Ishaq, al-Harith with the alif | "qala:" between a chain's links in every sample; 1205 "haddathana" for the print's "anba'ana" | a grading "hasan sahih" for the print's "gharib" (p. 5:693); one "tabaraka wa ta'ala" not in the print |
| Nasa'i (Egyptian, 1348) | 154 of 184 words the same; small signs | Ishaq always with the alif in Shamela, without in the print | none found | one blessing missing (hadith 691) |
| Ibn Majah (Abd al-Baqi) | 92% the same; 2 case endings differ | the print's "ibn" with an alif at a line start | "qala: haddathana" for the print's ". thana" and similar (15 of 15); one place reads differently (p. 390) | none found |
| Malik (Abd al-Baqi) | 86% the same, modernised | al-Musayyab / al-Musayyib (2), "'an" / "'ani" (1) | none found | "Hashim" for the print's "Hisham" (p. 727, perhaps the print's misprint: issue 96); Shamela adds verse references |
| al-Darimi (Dar al-Mughni; not in the app yet) | the print bare in most chains; Shamela all | | "haddathana" for "thana" | 17 word differences on 23 pilot pages (names, words added or missing, a verse cut short); the footnotes and cross-references left out |
| Musnad Ahmad (al-Risala; not in the app yet) | the print light; Shamela every word | quotes and the solid circle typed differently | none found on the pages read | none found on the pages read (only the number pages were checked) |

So the note understates Muslim, Nasa'i and Malik (a few words outside the isnad), and Tirmidhi beyond
its grading line (one phrase).

#### Bukhari: headings, margin headings and the hadith printed on their own (issues 98, 99; 2026-12-26)

The user's yes (2026-12-26): "Re-tag the 26 headings, show margin ones as notes and fix issue 99".
Done by `hadith_copy_tags.py` 0.3 and `hadith_db.py` 1.3; the text is unchanged (`strip_copy()` gives
it back), only our tag lines moved.

- **Printed headings** (`shamela4/headings.csv`, 31 rows, each with its scan leaf): the chapters whose
  heading the print has in its main text, and Shamela's copy too, but our tags had left outside the
  chapter. The 26 of issue 98's count, plus 2001, 2004, 2005, 1810 and 1811, whose headings the print
  gives in another order than the OpenITI copy (blocks where the OpenITI copy lacks the hadith and
  stacks the chapters: 720 then 717-719, 1811 before 1810, 2004 and 2001 before 1998). Chapters with no
  title shown: 64 to 40 empty (31 of those now show a margin heading, below; the other 9 are 1, 153,
  2276 and the 6 the print does not have). Chapter 153 is not re-tagged: its
  heading stands inside chapter 221's text in Shamela's copy. Nasa'i 391 needed none: the OpenITI
  title is its editor's bracketed words, and the printed heading is chapter 392's, already tagged.
- **Margin headings** (`margins.csv` beside the print, 31 rows): a heading the print gives only in its
  margin, as the reading of another transmission. The app shows the OpenITI copy's title for it,
  muted, under "Heading the print gives only in its notes (the OpenITI copy's words)"
  (`hadith_chapter.margin_ar`). Not for chapter 1 (OpenITI's "bad' al-wahy" is not the margin's words)
  or 2276 (OpenITI's title runs on into the gloss).
- **Hadith start where the print's number stands.** The OpenITI copy joined 183 of Abd al-Baqi's
  numbers to a neighbour, and 172 of them are not in it at all; so for Bukhari the printed numbers
  in Shamela's copy decide where a hadith starts, and the OpenITI copy everything else (keys, order
  check, English, isnad runs). 57 numbers printed on their own got keys of their own
  (`<hadith n="2297" split="2298">`; 5257, printed with the "(m)" mark after "5256 - 5257 -", is one).
  Keys 7,380 to 7,437. Their English moves with them (placement.csv), and they take their share of
  the isnad runs (35 of them; the rest get none, isnad_split 0).
- **Numbers printed together** ("408 - 409 - " over one hadith): the second is a `print_number` ref,
  "printed with the number before it", and the app shows "408, 409". 130 such numbers on 124 hadith.
  Two OpenITI hadith have no words of their own in the print, only their number beside another's
  (1544 with 1543, 6907 with 6906): they stay as keys, with no text, a `printed_with` ref and the
  note "The print gives this number with 1543, and no text of its own."
- **Slips in the copy's numbers** (listed in output/reports/hadith_copy_tags.md, for the user: issue
  96): Shamela's copy prints 3934 for 4034 (5:89), 4515 for 4513 (6:26), 6592 for 6591 (8:121) and
  7126 for 7125 (9:59), each where the OpenITI copy starts that hadith and the copy prints its number
  nowhere else. The OpenITI copy's hadith stays.
- **Not done, and why:** chapters the print does not have (Bukhari 6, Muslim's 57 starred, Nasa'i 2)
  stay as they are. 143 Shamela headings with no OpenITI chapter (mostly Bukhari's "kitab" headings)
  stand at the end of the hadith before them, as before. Chapter 350's tag holds Shamela's toc-380
  where its OpenITI title matches toc-381. Fath al-Bari's records of the 57 new numbers are not linked
  to them yet (hc_link.py, the commentaries' session), and P3's Lane links wait for the hadith work.

#### Muslim: Abd al-Baqi's numbers checked against al-Minhaj (issue 97; 2026-12-26)

The user's yes (2026-12-26): "match the hadith text with the text in the commentary if it exists and
then fix the number. We can leave the print number in an additional field somewhere for search to
work in the future." Done by `hadith_copy_read.py` (further chains), `hadith_number_check.py` (new),
`hadith_db.py` 1.4 and the app. The text is unchanged.

- **How Shamela's copy writes further chains.** Where the print has "(...)" for a further chain of the
  hadith before it, Shamela's copy fills in a number: "67 - m - (2913)" (the in-book number before it
  repeated, a mim, and the Abd al-Baqi number of the hadith it goes on). Forms: "N - m - (M)" 354,
  "N m - (M)" 94, "N - m K - (M)" 57, "N - m- (M)" 33, "N - m-K - (M)" 16. Where the print numbers a
  further chain "71 - (...)", the copy types "71 - (2915)" with no mark, so it cannot be told from a
  printed number. Two numbers in one bracket, "(2914/ 2913)": 5 lines. Scan leaf n2234 (p. 4:2235)
  shows both kinds.
- **Read now, the text untouched** (isnad word positions count from it): the reader takes the
  in-book number and the Abd al-Baqi number(s) from these lines. Muslim hadith with no Abd al-Baqi
  number: 573 before, 24 now; `abd_al_baqi` refs 5,782 to 6,336; Muslim's `print_number` refs
  6,236 to 6,330. The notes say what they are: "the hadith this chain goes on (Shamela's copy; the
  print has (...))" on 540 refs, and "Shamela's copy repeats the number before it; the print has
  (...) and no number" on 539.
- **The OpenITI copy is not a second witness**: it is an older export of the same Shamela book
  (Shamela0001727). sunnah.com and al-Minhaj are independent.
- **The check** (`hadith_number_check.py`; report `output/reports/hadith-number-check.md` and `.csv`):
  the disputed hadith are those where Shamela's copy, the OpenITI copy and sunnah.com do not all give
  the same number. For each number in question, al-Minhaj's record of it (shamela4-1473: 2,260
  numbers at a paragraph start, 2,105 of them in order) "lands" on the hadith if 10% of the hadith's
  word triples are in it, or two of its quoted phrases are placed on that hadith, or one phrase and
  5%. The order: the nearest numbers both copies agree on before and after it, each following on from
  a neighbour within 5 (so a cross-reference such as 2907 = 154 is passed over), at most 3 apart.
  Verdicts: **minhaj** (its text lands on one number, and the order allows it), **order** (one
  number fits the order, and both the OpenITI copy and sunnah.com have it), **gap** (both fit; the
  copy has the other nowhere else), **group** (a chain of the hadith next to it, decided), **copy**
  (Shamela's copy is right), **doubtful**. Only hadith whose two copies disagree are corrected: where
  they agree, al-Minhaj's commentary may be quoting a parallel version, so the verdict is **check**.
- **Result** (2026-12-26): 55 corrections. Copies disagree ("changed", 54 hadith): 19 by al-Minhaj's
  text, 28 by the order, 2 by the gap; Shamela's copy right at 1 (576, 274); doubtful 4 (4209: 1992
  or 1993; 4580 and 4581: 2121, which sunnah.com has, or 2161, which the order gives; 6059: 2830 or
  2831). Shamela's copy has no number it can read ("lost", 6): al-Minhaj 4, order 2. Both copies
  agree but sunnah.com differs: copy 19, check 4, doubtful 28. Numbers only Shamela's copy has: 61,
  left as they are (6 copy, 1 check, 54 doubtful).
- **The print itself** (scans read for issue 97): it has 4575 for 2575 (p. 4:1993) and 722 for 822
  (p. 1:563), so there our number differs from the print and the app says so; it has 1427 (p. 2:1042)
  and 2620 (p. 4:2023), where Shamela's copy slipped (1437, 2602).
- **The scans settle the doubtful and check hadith** (the user's yes, 2026-12-26; 31 pages of
  archive.org item `20210123_202101`, 38.4 MB, read by eye; verdict **scan**, `READ` in the script).
  Of the 36, plus 2039, 2040 and 2043 (the same group as 2041), 16 are corrected and 23 confirm
  Shamela's copy:
  - **Shamela's copy slipped** (the print has the number, or "(...)" after it): 575 (274), 1085
    (563), 1086 (564), 2268 (1161), 4209 (1993), 4462 (2078), 6059 (2831).
  - **The print leaves a number out**: it has "(...)" for the first hadith of a number it never
    prints, and sunnah.com gives that number: 1815 (937), 2039 to 2043 (1065, the print's 149 to
    153), 2296 (1173), 2764 (1367). al-Minhaj follows the print and quotes them under the number
    before, so its text could not decide them.
  - **A misprint in the print**: 3614 has "(1689)" (p. 3:1311) between 1682 and 1684; 1689 is at
    its own place too (muslim:3625). Corrected to 1683, as sunnah.com has; the app says the print
    has 1689.
  - **A second number inside a hadith**: the print sometimes starts the next number in the middle of
    an entry, "(1993) qala ..." (4208, 4484, 5328, 5338, 5853, 6058). Our key keeps the entry's
    first number, and the next number goes on the hadith after it; sunnah.com counts these one off.
  - The cross-references 4245 (977), 4580 and 4581 (2121) and 4693 (287) are as printed.
- **Stored**: `data/text/hadith/muslim/dar-al-ihya-al-turath-al-arabi/numbers.csv` (71 rows: key,
  scheme, in_copy, number, by, copy_note, decided_on), written once by `hadith_number_check.py
  --write`, which refuses to overwrite a different file; `--write --add` adds rows only if every row
  already there stays as it is (55 rows on 2026-12-26, then 16 from the scans). `hadith_db.py` checks that each in_copy is
  what the reader read (or "none", or the raw form it cannot read), then gives the hadith the right
  number as its `abd_al_baqi` ref, note "corrected: <how>", and keeps the copy's as an
  `abd_al_baqi_copy` ref, its note saying where (and the print, where read).
- **The app** shows the right number in the header, and under the text "Number corrected to 2575: the
  numbers before and after it; the OpenITI copy and sunnah.com have 2575. Shamela's copy and the
  print (p. 4:1993): 4575." `hadithKeysByNumber` finds a hadith by either number (4575 finds the
  hadith now numbered 2575), every chain of it, in reading order; Arabic-Indic digits read as digits.
  No search screen uses it yet.
- **Left**: 55 numbers only Shamela's copy has stay as they are (54 doubtful, 1 check): the OpenITI
  copy has none there, and sunnah.com differs, often by a cross-reference. Abd
  al-Baqi's cross-references (2907 = 154, 2067 = 989, 4245 = 977, 4460 = 2078, 6270 = 169) are right
  as printed and stay. The "m - (N)" and "(N/M)" starts of the further chains are still shown as the
  copy has them.

#### The setting that hides the copy's marks (issue 104; 2026-12-26)

The user (2026-12-26): "add a setting in the app to hide extraneous metadata from the print. Turn it on
by default." Settings > Hadith > "Hide numbers and marks in the text" (`hidePrintMarks`, on unless the
reader turns it off; `hadith_shown.dart`). Only the hadith screen's text changes: the stored words, their
positions (which the isnad runs and word links count from) and the Word screen stay as they are.

- **Hidden:** the lone mim of a further chain with its numbers, "N - m - (M)" (Muslim 605 words; also
  Bukhari's "(m)" 58 and Nasa'i 2); hadith numbers inside the text, "(1333) -", "(2914/ 2913)", "202 -",
  Malik's "[428]", and the number just before a hidden mim; the copy's footnote marks "(\u00ACN)",
  whose notes the app does not show (Nasa'i, Bukhari); Tirmidhi's "[[mukarrar 3722]]". Counted on the
  bundle: 666 words hidden and numbers taken out of the punctuation at 1,407 places, in 1,855 hadith (Muslim 1,532, Nasa'i
  187, Bukhari 107, Tirmidhi 13, Abu Dawud 8, Malik 6, Ibn Majah 2).
- **Kept:** Quran verse references, "[al-Baqara: 219]" and Muslim's "[2 /al-Baqara/ 184]": they say
  which verse is quoted. About 45 numbers in forms the rules do not take ("(7889", "4_ (2279)") still
  show.

#### Book titles, the hadith page's order and the isnad's colour (the user, 2026-12-27)

- **The books' Arabic titles** (the user: the English did not match the Arabic in Ibn Majah, Abu Dawud and
  Tirmidhi 1524's book; Bukhari 95 was a baab). Since 4fb518d each book took the title of the copy's
  `<book n>` with its own number. But `n` is the print's division order, and in Bukhari and the Sunan our
  books are sunnah.com's, each named after the division at its start. So from where the two part, the
  titles ran late: all of Ibn Majah's (its divisions start at 1, its books at 0), Abu Dawud's from book 3,
  Tirmidhi's from 19 and al-Nasa'i's from 36. `hadith_book_titles.py` now writes
  `shamela4/books.csv` (book_no, tag, toc) once, and `hadith_db.py` copies from it:
  - **The Sunan, Muslim and Malik:** the tag of the division whose title is books.csv's.
  - **Bukhari** (its copy has no book headings in its text): the copy's contents entry (`toc.csv`, top
    level, headed kitab or abwab) at the book's start. This applies only where books.csv's title is a
    bab or abwab heading: 15 books, of which 10 changed (20, 21, 22, 27, 32, 50, 57, 58, 63, 95; 95 is
    now "Kitab akhbar al-ahad"). Books 12, 17, 18, 19 and 26 are headed "abwab" in the contents too. 28
    ("bab jaza' al-sayd") and 29 ("abwab fada'il al-madina") have no kitab entry there, so they stay.
  - Changed on the full data: 136 titles (Bukhari 10, Abu Dawud 41, Tirmidhi 31, al-Nasa'i 16, Ibn Majah
    38); Muslim and Malik are unchanged.
  - **The source's own error:** fawazahmed0's sections name al-Nasa'i's section 35 (3761-3856) "The Book of
    Agriculture". The print's heading there is the book of oaths and vows; its agriculture hadith
    (3857-3938) have no section. Listed in the tracker, not changed.
- **The lists** (book and chapter) show a title without the Bismillah the print sets over a book's
  heading, the book number printed before it ("3 - ", "[35]") and the brackets of a heading the editor
  bracketed whole: `listTitle`. The hadith page keeps them. Ibn Majah's preface (book 0) shows no number.
- **The hadith page** reads: the baab, the Arabic, the English, the reader's own translation, the print and
  the commentaries, then the note on the digital text, the vowels' source and a corrected number, then
  every number. The collection's list of books no longer shows the note.
- **The isnad's colour:** the text's colour at 65% on light paper and 78% on dark (it was 55%).
- **Bukhari 7374:** Sanadset's tags mark the first chain's matn as isnad (the run 22-62 of the OpenITI
  copy, carried to 22-54 of Shamela's). `shamela4/isnad.csv` now reads 22 isnad, 23-53 matn, 54 isnad of
  the second chain. The same pattern, a quotation opening inside words marked isnad, is in 815 hadith:
  the rule of issue 115 (below) now marks them all, and gives 7374 the same parts as the hand fix.

#### Numbers set apart, the gradings' lines, Tirmidhi's vol 3 pages, headings and quotations (issues 78, 94, 101, 114, 115; the user, 2026-12-27)

About 115 scan pages were read for these (archive.org, the user's yes, `data/raw/hadith/scans/`).

- **Keys for a number the print sets apart (issue 78; the user: "Yes, by this rule").** `Nm` only where
  the print sets a mim; `N-2` where the print repeats a number with no mark and the second is its own
  entry (the app says so under the header); a repeat that is not a separate entry stays merged. Each
  case was read on the scans. `shamela4/splits.csv` (key, split, file, line, col, note; the place in the
  plain copy, as headings.csv) cuts the hadith there; `hadith_copy_tags.py` 0.4 applies it.
  - **Tirmidhi:** 815m, 945m, 1114m, 1185m, 1322m (mims) and 3956 (its own entry, the last of the Jami'; the
    copy prints it inside 3955, the OpenITI copy has none). Not separate: 313 (merged), 2953 (printed
    once), 2392 and 3717 (each printed once; Shamela's second number is on an unnumbered chain or report
    after it), 3799 and 3900 (unnumbered paragraphs).
  - **al-Nasa'i:** 125m, 434m, 512m: the editor's additions from a manuscript, set in the footnotes and
    numbered with a mim in the margin; 318: the same kind, with its own heading, numbered with no mim;
    5564 is printed twice (5564-2). 2821 and 3533 are printed once (merged). 3721: Shamela types
    "3721 m", but pages 271-272 of vol 6 have no such entry: kept merged, listed for the user.
  - **Abu Dawud:** all 10 repeats are Shamela's own numbers, absent from the print: merged. **Ibn Majah
    3856:** an unnumbered paragraph: merged.
  - **Bukhari:** the 46 "(m)" of Shamela's copy come from Tawq al-Najat's numbering, and our scan is the
    unnumbered Sultaniyya reproduction: they cannot be read on it, so they stay as they are (listed for
    the user). Muslim's mims are its own scheme (Abd al-Baqi's further chains): not part of this.
- **The comments' lines (issue 78; "Yes, after a scan check").** In the Halabi print each comment of
  al-Tirmidhi's starts a new indented line: "wa fi al-bab 'an ...", the grading ("hadha hadith hasan",
  "hadith X hadith hasan sahih", "hadith X hasan sahih") and "wa fi al-hadith qissa", each with "qala Abu
  Isa:" (a star before it in vol 3) or "qala:" or nothing before it; a sentence that goes on with the same
  comment runs on ("wa Abu 'Ubayda lam yasma' min abihi", "la na'rifuhu illa min hadith Sharik"). Read on
  pages of vols 1, 3, 4 and 5 (2026-12-27 and 2026-12-28; vol 2's sampled pages do not reach a comment).
  **Shamela's copy has dropped the print's "qala Abu Isa"** nearly everywhere (3 left in the work), so a
  comment starts at its own first word. `hadith_paragraphs.py` 0.2 writes `shamela4/paragraphs.csv` (key,
  position, why): "wa fi al-bab 'an" (1,223), the grading (3,073: "hadha" with an indefinite "hadith", or a
  bare "hadith" that starts a sentence with a grade within seven words) and "wa fi al-hadith qissa" (25);
  4,321 marks in 3,437 hadith. Where the copy keeps "qala Abu Isa", or a "qala:" that starts a sentence,
  the mark moves back to it (not in "kama qala: hadha hadith"). 0.1 (2026-12-27) marked only "hadha
  hadith" (2,594, all kept); the phone check showed 1322, the hadith of the issue, still run on. Not
  marked, each seen once: "qala al-Shafi'i" (vol 1) and "qala: wa bi-hadha al-isnad" (3900) start a line;
  so do some sentences inside a hadith's own text (1322's "fa-ma arju ba'da dhalika?", 1061's "qala Abu
  Dharr"). `hadith_db.py` copies the marks into `hadith_paragraph`; the app starts a paragraph there. The
  text is unchanged. The other prints' paragraphs are not marked.
- **A split hadith's opening word:** its "haddathana" or "akhbarana" lay between two of Sanadset's runs (or
  at the end of the other hadith's matn run), so it was unmarked and showed brighter than the rest of the
  chain. It is now the isnad of chain 0, as a whole hadith's opening word (`opening_verb`): 11 words, each
  the first of its hadith (Bukhari 1660, 2975, 4835, 5491, 5587, 6618; Tirmidhi 945m, 1185m, 1322m;
  al-Nasa'i 512m, 5564-2); no other word changed. Not fixed by it: Tirmidhi 815m and 1114m, whose whole
  first chain Sanadset left unmarked, and al-Nasa'i 125m, 318, 434m and Tirmidhi 3956, whose first chain
  it marked matn (it took them as the words of the hadith they were joined to).
- **A split hadith's English:** the English record of a hadith split off went on showing under the hadith
  it was split from: Tirmidhi "815.2", "1114.2", "1185.2" and "3956" (under 3955); al-Nasa'i "318" (under
  319), "434.2" and "5564.2". Their Arabic shares (h01.arabic_share) against the split hadith's own words
  are 0.95-1.0, against the hadith they sat under 0.16-0.61. `place_split_english` now runs for every
  collection, not only Bukhari, and takes "N.2" as the record of the hadith split off N with a mark ("Nm",
  "N-2"); the records left behind are numbered again from 1. 945m, 1322m, 125m and 512m have no English
  record (neither have 945, 1322, 125 and 512 a second one).
- **A split hadith's numbers (issue 120):** `place_split_refs` moves refs.csv's rows of the hadith it was
  split from: the sunnah.com number of its English record with the sunnah_com_inbook row after it
  (Tirmidhi 815.2, 1114.2, 1185.2; al-Nasa'i 434.2, 5564.2), and a Sanadset number whose record is at
  least 0.9 the same against its words and more than against the other's (Tirmidhi 945m, 1185m, 1322m;
  al-Nasa'i 512m, 5564-2; 15 of Bukhari's split keys). Sanadset has a second record for 945, 1322, 512,
  5564 (0.98-1.0 against the split hadith, 0.12-0.61 against the source); 1185's only record is 1185m's
  (0.94 against 0.18). 30 rows moved; the other refs stay.
- **Tirmidhi 3716 is in neither copy (issue 118; read on the scan, leaf 3193, p. 5:635, 2026-12-28).**
  The print has bab 21, then 3716 (Sufyan ibn Waki' and a second chain, from al-Bara' ibn 'Azib: "anta
  minni wa ana minka"), then 3717 (Qutayba, from Abu Sa'id al-Khudri), then a further report it does not
  number (Wasil ibn Abd al-A'la, from Umm Salama). Shamela's and the OpenITI copy go from the heading to
  3717 and number the further report "3717" again, so tirmidhi:3717 (kept merged) is right and there is
  no tirmidhi:3716. Abu Khaliyl's English 3716 sits under 3719 (share 0.49); fawazahmed0 has its Arabic.
  How to show it is the user's decision.
- **Bukhari's 56 "(m)" read on a scan of Tawq al-Najat itself (issue 117; the user's yes, 2026-12-28).**
  Scan: archive.org `sa71mir_gmail_P03` ("Sahih al-Bukhari, al-Tab'a al-Sultaniyya", ed. Muhammad Zuhayr
  al-Nasir, Dar Tawq al-Najat), files P01-P09 = vols 1-9; the Sultaniyya page in a frame, with Abd
  al-Baqi's numbers in the margin (each over its Tuhfat al-Ashraf number) and the editor's "tarafuhu"
  notes at the foot. Leaf = printed page + -1, 3, 8, 3, 8, 3, 7, 3, 3 for vols 1-9 (steady across the
  samples). 110 leaves in `data/raw/hadith/scans/sa71mir_gmail_P03/`: the places' 56 pages, 4 next to
  them, a test leaf and the rest fetched first on a wrong offset; with the page-number files. Read 2026-12-28:
  - **41 "N/m" in the print**, in red in the margin (number, slash, mim) with a Tuhfa number of its own:
    99, 393, 511, 774, 1397, 1443, 1482, 1533, 1605, 1716, 1774, 2122, 2432, 2523, 2559, 2952, 3356, 3471,
    3519, 3609, 3963, 4230, 4403, 4817, 4931, 4952, 5257, 5463, 5592, 5705, 5925, 6006, 6261, 6278, 6773,
    6792, 6908, 7042, 7078, 7083, 7352. At 5592 and 7083 the print sets it one or two lines below where
    the copy starts its "(m)" (the copy starts at a ta'liq the print leaves to the report after it).
  - **11 with no number in the print** (the copy's "(m)" is its own): 3562, 3657, 3756, 3885, 4408, 5032,
    5864, 6267, 6412, 6896, 7425. At 6896 the print's 6896 is a report five lines lower.
  - **4 where the print's plain N stands at the copy's "N (m)"** (the print starts hadith N there, after
    what the copy numbers N): 3536, 4197, 4268, 5491.
  - Also seen: "1444/m" (vol 2 p. 115), beside a ta'liq; the editor's notes name a "/m" only at 1716 and
    6908. The copy's page line is one off at 511, 774 and 1482.
  Under issue 78's rule ("Nm" only where the print sets a mim) the 41 would get keys of their own; not done
  until the user says. This scan is the print of our Bukhari text, numbers and all; our print links still
  open the Sultaniyya scan (`20201128_20201128_1851`), which has no numbers.
- **Before changing a copy's text or keys (splits, re-tags):** the user's corrections of a hadith's Arabic
  (6f73980; `reviewed-edits.md`, "The hadith's Arabic") live in `reviewed.md`, `reviewed-words.csv` and
  `reviewed-pages.csv` beside each shamela4 copy, once the user has corrected something. They map to the
  copy's words by position; isnad.csv, paragraphs.csv and the dictionary links keep naming the copy's
  words. If the copy changes under a reviewed hadith, hadith_db.py stops until `hadith_reviewed.py
  --new-copy` is run, after the user's yes to the new copy.
- **Tirmidhi's vol 3 pages (issue 94; "Printed number, no note").** Shamela's copy has no page 365: its
  page lines go 364, 366, and from there every page is one above the print, to the volume's end. The
  scan repeats p. 365 (leaves 1479 and 1480), so its gap grows by one at the same place.
  `shamela4/printed-pages.csv` (vol, first_page, last_page, shift, decided_by, decided_on, note) moves
  pages 366-660 down one in `hadith_db.py`; the copy keeps its own numbers. The scan map's vol 3 is two
  rows (gap 1114 to p. 365, 1115 from p. 366) and pages.csv's vol 3 pages from 366 are one lower: the
  links land where they did, and the page shown is the print's. Two likely misprints of the print seen
  there: p. 300's entry "779" (for 979) and p. 343's takhrij "1024" (for 1034).
- **Headings inside a hadith (issue 101; "Do what is consistent with the print").** A Shamela title
  span inside a hadith becomes a chapter, numbered after the collection's others (their numbers are
  kept: commentaries and margins link by them) and placed in the print's order (`hadith_chapter.seq`;
  the app's lists sort by it). Its hadith is cut around it: a heading at a hadith's end ends it; one
  with words of its own after it makes them the chapter's text; one followed by a numbered hadith starts
  that hadith. Its book is its first hadith's (else the next or previous chapter's). Bukhari 138,
  Tirmidhi 91, al-Nasa'i 6; checked on the scans at Bukhari 2259, 4707, 5372 and Tirmidhi 604, 3297.
- **Issue 114:** al-Nasa'i's book 35 is "The Book of Oaths and Vows" (41e7b7b).
- **Quotations inside isnad-marked words (issue 115; "Yes, after a sample check").** Where a run of
  isnad words of one chain holds a quotation mark («) at least 8 words long, from its third word on,
  the quotation is matn; the words after it to the run's end are matn too, unless they name a narrator.
  If the next run is another chain's isnad and the rest names no one, the rest is that chain's. The
  sample read showed the quotation is the matn in nearly all cases. Re-marked: Bukhari 315 hadith, Tirmidhi
  114, al-Nasa'i 229, Abu Dawud 111, Ibn Majah 19, Malik 27, Muslim 0.
- **The scan maps' ends:** the pages.csv written from Shamela's pages on 2026-12-25 put 43 hadith of
  Bukhari and al-Nasa'i on pages just past their volume's last mapped page, and scan_db stopped on them.
  The scans hold those pages, so the rows run on to them (Bukhari vols 4, 5; al-Nasa'i 1, 3, 6, 7), and
  Tirmidhi's vol 5 to p. 735 (hadith 3956). The 11 new keys have pages.csv rows (their pages as read on
  the scans).

#### Musnad Ahmad and Sunan al-Darimi imported (issue 100; 2026-12-28)

The 8th and 9th collections, from the Shamela copies above, built from `data/text/` alone like the seven.
Scripts (`code/pipeline/`), in the order they ran:

- **`hadith_shamela_tags.py`** added the `<hadith n="KEY">`, `<chapter n="C">` and `<book n="B">` lines to
  the copies (bd579e4): only whole lines added, the copy's text unchanged (`hadith_copy.strip_copy` gives
  it back). The Musnad starts at 1:177 (Ahmad), the Sunan at 1:153 (al-Darimi); the title tags and toc rows
  make the books and chapters, and 34 plain lines of Ahmad's that the copy gives no tag are headings too
  (33 at first; the 34th, from 2026-12-29, below).
  A hadith ends at an istidrak (the editors' addendum, 3 in Ahmad), which stays outside every tag.
- **`hadith_shamela_read.py`** reads a tagged copy: each hadith's text with its printed number taken out
  into refs, its volume and page (the page its first word is on), the editors' notes it cites; text
  outside the tags (the front and back matter, 193,658 characters in Ahmad) and the copy's rows of dots
  (1,857 in Ahmad) are not shown.
- **`hadith_shamela_links.py`** decided once, into each copy's folder: `books.csv`, `chapters.csv`,
  `hadith.csv`, `refs.csv` (Sanadset) and `isnad.csv` (the isnad/matn split by h01's model, with the
  quoted-matn rule of issue 115). Sanadset's records were placed in order (its order is the print's
  number order): Ahmad 26,527 of 26,927, al-Darimi 3,374 of 3,402. Sanadset numbers the records its own
  way, so the `sanadset` ref is its number, not ours.
- **`hadith_shamela_db.py`**, called by `hadith_db.py`, copies and checks: each CSV must list the hadith,
  chapters and books the reader finds, or the build stops. Run `hadith_db.py` after h01: h01's own run
  writes the seven alone.
- **`hadith_shamela_scans.py`** wrote the scan maps (`data/text/scans/hadith/musnad-ahmad/`,
  `sunan-darimi/`), only on evidence. In both scans, scan page n (from 0) is printed page n + 1 (gap
  -1). Ahmad: the 9 volumes whose archive.org page labels are on disk (6, 15, 21, 24, 27, 31, 37, 39, 42;
  how `page_data`; the labels are machine-read and noisy, so a volume is accepted where gap -1 is the gap
  most labels give). Al-Darimi: vols 1-3 from the pages P2 read on the scan (how `anchors`); vol 4 has no
  read page. Since 2026-12-29 (below), 44 of Ahmad's 45 volumes.
  The copies mark every page, so there is no `pages.csv`: the app takes the hadith's own page (print_scan.dart).

**Counts against the print:** Musnad Ahmad 27,814 hadith = the print's 27,723 numbers + 91 parts of 24009,
which the print numbers 24009/2 .. 24009/92 with dots in place of 24009 (keyed from the dots; one scan page,
vol 39, would confirm it). 14 books (the musnads of the Companions' groups), 1,336 chapters (one Companion
each, mostly). Sunan al-Darimi 3,545 hadith = the print's 3,545; 25 books (the introduction, 23 kitab and
one abwab), 1,373 chapters. 99.8% of Ahmad's words have vowel marks (Shamela's).

**Refs:** `print_number` as the print has it, with a note for the forms of hadith_shamela.py (printed with
the number before it, a further chain's mim, printed again: `N-2`, the dots); where the copy mistypes a
number the scan shows (8 hadith), `print_number` is the scan's ("corrected: as the print's scan has it")
and `print_number_copy` the copy's, which the app shows as the corrected number's note and still finds by
number. `print_vol_page` every hadith; `sanadset` where a record was placed.

**The editors' notes** (table `hadith_editor_note`; hadith_editor_notes.dart shows them under the hadith):
- Ahmad: the footnotes each hadith cites, whole, with the page and mark (43,161). A footnote that runs on
  to the next page is joined and shown as one (the "=" signs stay stored). Not matched: 109 marks in the
  text with no footnote on their page; 506 footnotes no hadith or heading cites; 80 pages whose marks do not run 1, 2, 3 ... (a mark typed twice or skipped: likely
  misprints of the copy, listed in `output/reports/hadith_shamela_db.md`, which `hadith_db.py` writes).
- Al-Darimi: Husayn Asad's grading line (3,422 hadith). The app's note on the digital text says the copy
  gives only his grading, not the print's footnotes.

**The numberings Ahmad and al-Darimi are cited by (issue 124):** none added. Al-Risala's margin numbers of the
Maymaniyya print (volume/page) are not in Shamela's copy: they would need the scans' margins or another
copy that gives both. Shakir's numbers appear only inside the editors' footnotes, not as a numbering of the
hadith. Al-Darimi's copy gives no other numbering.

**Fixed on 2026-12-29** (the user's list of that day; 509090c, 04233cd, and a72f5f8: a short Arabic line in the
editors' notes starts at the right). Phone-checked 2026-12-30 (pushed a72f5f8): books 6, 12 and 14 in the list,
book 1's chapters, the raised marks and the headings' notes on hadith 1, 15300 and 21084, vol 35's heading, and
the new scan links (vol 1 p. 177, vol 35 p. 10). Left: Ahmad vol 8 and al-Darimi vol 4 have no scan link (issue
126).
- **Vol 35's heading (issue 125):** a plain line right after a title tag is a heading too (hadith_shamela_tags
  0.2): Ubayy ibn Ka'b's heading under the title of Musnad al-Ansar, followed by the editors' text, not a
  hadith. Book 11 no longer heads chapter 925; chapter 925's title is Ubayy's heading. Re-tagged with
  `--replace` (the user's yes); only vol-35.md's tag lines changed.
- **Scan links (issue 126):** every volume's page labels downloaded (the user's yes; 36 more files). A label
  that is a three-digit page without its first digit agrees too (two digits or more), so the evidence reaches
  past page 99. 44 volumes have a row; vol 8 has none (its 26 labels show no gap). 27,327 of 27,814 hadith
  have a scan page.
- **The headings' footnotes (issue 127):** the "(1)" after a book's or chapter's heading is the editors'
  footnote mark, printed raised with the note at the page's foot. Table `hadith_heading_note` (797: 3 book
  headings, 794 chapter headings; 2 marks with no footnote on their page get no row). The lists of books and
  chapters leave the marks out (listTitle's `marks`), so book 12, "[continuation of Musnad al-Ansar] (1)",
  lists with neither the mark nor the brackets; the hadith page draws a heading's marks small and raised in
  the system font, and the first hadith under the heading shows its notes in the editors' notes (a book's
  with the book's heading, which the hadith page does not otherwise show). The stored titles are unchanged.
- **Al-Darimi's chapter numbers:** the user asked for the abwab to be numbered like the books if the copy
  numbers them. It does not: all 1,373 chapter headings start with words (4 have a digit later in the
  heading, none at its start), while the book headings start "N - kitab". Nothing changed.

**Still open:** the commentary section where no commentary covers the collection (issue 128: won't fix, the
user's reason). Facts kept here: 11 Ahmad numbers have no text in the copy (2331,
3770, 4040, 4202, 6116, 7047, 13808, 16420, 18560, 19235, 26615), and the app says the print gives none;
hadith.sqlite grew from 195 MB to 348 MB (issue 27). Phone-checked 2026-12-28: the collection, book and chapter
lists, the editors' notes, the grading, the corrected numbers and the scan links.

#### Other prints in Shamela 4: are ours the right ones? (survey, 2026-12-25)

The user asked whether better-regarded prints are in Shamela, with a scan online. A web survey
(specialists' views: Ali al-Imran's interview, saaid.org/leqa/17.htm; Abd Allah al-Tayyar's fatwa,
draltayyar.com/fatwa/17356; the al-Risala Nasa'i editors' survey; Isma'il Qandil, midad.com
article/226743; no peer-reviewed comparison found). Ids: Shamela 4 / shamela.ws, matched by title,
editor and publisher. Scans marked "seen" were opened; others are archive.org titles only.

| Collection | Ours | Better regarded, in Shamela 4 | Scan of it |
|---|---|---|---|
| Bukhari | al-Sultaniyya, Bulaq 1311 (Tawq al-Najat reprint), 1458 / 1681: the benchmark | none better. Dar al-Ta'sil 1433 (1167 / 1284) keeps the Sultaniyya's main text and turns its margin into footnotes naming the transmitters, chapter headings included; Ata'at al-Ilm (1228 / 1376: al-Yunini's copy, Dar al-Kamal 1437; Shamela's pages follow the Bayt al-Sunna print); al-Bugha (706 / 735) drops bare "bab" headings: avoid | Ta'sil: archive.org hadith-bukhari-pdf (seen) |
| Muslim | Abd al-Baqi, Halabi 1374 (Dar Ihya' al-Turath), 1481 / 1727: good, taken from the Turkish print | the Turkish print, Dar al-Tiba'a al-Amira, Istanbul 1334, 8 vols (683 / 711): rated the best print (al-Tayyar); Shamela's copy carries Abd al-Baqi's numbers | archive.org shmslmtawq (Tawq al-Najat 1433 reprint, seen); Arabic Wikisource scans of the 1334 print |
| Abu Dawud | Muhyi al-Din Abd al-Hamid, al-Maktaba al-Asriyya, 1480 / 1726: the usual numbering | al-Arna'ut, al-Risala 2009 (8151 / 117359), from manuscripts; the best-rated (Awwama, al-Da'as) are not in Shamela | titles only |
| Tirmidhi | Shakir, Abd al-Baqi, Atwa Awad, Halabi 1395, 1279 / 1435 | Bashshar Awwad, Dar al-Gharb 1996 (2859 / 7895), cited most, but Shamela put back the ~30 hadith he moved to footnotes, so its copy is not the print there; al-Risala 2009 (1220 / 1363) | titles only |
| Nasa'i | al-Matba'a al-Misriyya 1348, Abu Ghudda's numbering, 797 / 829: the standard | al-Risala 2018 (1197 / 1339), recent, no outside view | titles only |
| Ibn Majah | Abd al-Baqi, Halabi, 1095 / 1198 | al-Arna'ut, al-Risala 2009 (8128 / 98138), from manuscripts; Isam Hadi, Dar al-Siddiq 1435 (1092 / 1194), 7 manuscripts incl. the Turkish one, 3 more hadith | titles only (Hadi: one scan, edition unconfirmed) |
| Muwatta | Abd al-Baqi, Dar Ihya' al-Turath 1406, 1468 / 1699: called error-prone | al-A'zami, Zayed Foundation 2004 (6494 / 28107), from Ibn Bashkuwal's copy and six manuscripts; Bashshar's and the Rabat edition are not in Shamela | one scan, volumes unconfirmed |

Open: a diff of Ta'sil's main text (1167) against ours (1458); whether the 1334 Muslim print has the
"bab" headings Shamela's 683 shows; which printing each archive.org item is.

### Import (h01, decided 2026-12-11)

`python code/pipeline/h01_hadith_import.py` builds the hadith tables in content.sqlite and the
review sheet. Rules (your decisions):

- **Our text is the print's text.** Letters always come from the print (OpenITI/Shamela).
  Vowels are copied word by word from Sanadset (first choice) or fawazahmed0, only onto a print
  word with the same letters. Nothing else in the digital witnesses changes our text.
- **Every numbering scheme is kept** in `hadith_ref`: `print_number` (Bukhari number; Muslim
  in-book number), `abd_al_baqi` (Muslim, as printed), `print_vol_page`, `sunnah_com`,
  `sunnah_com_inbook`, `abd_al_baqi_fawaz` (sunnah.com sub-numbers like 8.01), `sanadset`.
  Keys: `bukhari:<printed number>`, `muslim:<order of the hadith in the print>`.
- **Isnad, matn and narrators** come from Sanadset's tags, carried to our words through the
  alignment: `hadith_word.part`, `chain`, `narrator`; `hadith_narrator` has one row per
  narrator mention (words, vowelled name, letters-only form for linking to narrator pages later).
- **Review sheet**: `data/overrides/hadith_review.csv` (open in Excel). One row per open item;
  you fill `decision` (ok / sanadset / fawaz / print / custom), `your_text`, `comment`,
  `reviewed_on`. The script keeps your columns on every run, applies word decisions to the text,
  and never drops a row you have decided. Categories: vowels differ, letters differ, few vowels,
  number not printed, number: text differs, no sunnah.com match.
- Bukhari 1 (v1.1): the print numbers the opening chapter title 1 as well; a near-empty unit whose
  number repeats is now replaced by the hadith of that number.
- The other collections: see "The Sunan and the Muwatta" below.
- Not yet: vowels for chapter titles and introductions (no witness has them).
- Bukhari's books (v1.3, v1.4): the Shamela digitisation has no kitab headings at all; its 50
  other headings are 47 empty part breaks and 3 chapter titles written without "baab" (Bukhari 1's
  chapter among them). So the books are sunnah.com's 97, whose hadith numbers are the print's:
  each hadith goes to the book whose range holds its number (1-7, 8-58, ...). The app shows the
  English book name until an Arabic one is found.
- Bukhari's book names (v1.7): from the other OpenITI digitisation, JK000110 (al-Jami'
  al-Kabir), whose 99 divisions are headed "### | ( 2 kitab al-iman )" (kutub and abwab,
  Fath al-Bari's numbering). Each division's first hadith is found by its text in the print;
  a sunnah.com book takes the name of the division starting within 2 hadith of its first
  (90 of 97). The other 7 are only a baab in JK000110 (Laylat al-Qadr, al-Mukatab, Manaqib
  al-Ansar, khabar al-wahid, ...) or the opening chapter: they take the print's chapter title
  at their first hadith. Unvowelled, as the source has them.
- Isnad start (v1.6): Sanadset's isnad begins at the first narrator, so the opening
  transmission words (haddathana, up to 3) had no part; they join the isnad (11,930 hadith).
- Isnad and matn for every hadith (v1.9, 2026-12-12). The app dims isnad words only, so a
  hadith with no split showed in full ink and an opening with no part looked like matn.
  `hadith_isnad_split.IsnadModel` (a word-part and boundary-edge count model) is trained on
  the 27,842 hadith Sanadset splits cleanly (isnad then matn, every word tagged); held out
  (one fifth), it puts the boundary on the same word as Sanadset in 85.8% and gets 96.8% of
  words right (misses are mostly convention: "radiya Allahu 'anhu", a companion's story).
  It splits the 2,798 hadith Sanadset does not tag (`has_isnad_split` = 2; e.g. Bukhari 4;
  61 come out all matn, 10 all isnad),
  and untagged openings: before Sanadset's isnad, up to 12 words are all isnad (the
  Muwatta's "wa-haddathani Yahya 'an Malik": 1,278 hadith), longer ones (a hadith the print
  joined to this one) are split; before Sanadset's matn they are split. A narrator's
  honorific right after the isnad ("radiya Allahu 'anhu/'anha/'anhuma/'anhum", "umm
  al-mu'minin", "zawj al-nabi") joins it: Sanadset started the matn with "radiya Allahu"
  4,274 times and kept it in the isnad 223 times (4,570 hadith, 15,033 words; 2 left at a
  matn start). Words with no part 181,663 -> 18,636 (what is left is after the last tag: chapter notes, Tirmidhi's
  gradings). Sanadset's own split is kept as it is: Muwatta 1's story of 'Umar ibn 'Abd
  al-'Aziz and 'Urwa stays in the isnad up to "fa-qala".
- Quotes and full stops (v1.9; **replaced 2026-12-23**: the quotes show as printed, and the
  English is stored as its source has it, the app adding the final full stop when it shows it):
  6,314 hadith used straight double quotes where the others
  use guillemets; they become guillemets (`hadith_marks.quotes`: by their neighbours, counting
  guillemets already open, the text's last mark closing, or alternating where that leaves
  them unbalanced; no space just inside the marks; 1,481 hadith with an odd count keep one
  unpaired). fawazahmed0's English drops the final full stop: it is added unless the text
  ends in `.?!:;` or an ellipsis, optionally before a closing quote or bracket (31,711 of
  35,264 texts now end in "."). `text_print` keeps the print as digitised.
- Book ranges in the app are the first and last numbered hadith in reading order: the
  print's Abd al-Baqi numbers have strays inside books, so min/max gave overlapping ranges.
  Where Muslim's print has no number (8-99) sunnah.com's is used. The badge is the print's
  book number (Muslim's Iman is 1; the introduction has none).
- Muslim's starred baab (v1.10, 2026-12-12). Shamela 1727 heads 59 chapters `* baab ...` with
  no number. 56 sit between two consecutive numbers: headings the print leaves unnumbered
  inside a baab (sunnah.com folds their hadith into the baab before, e.g. Salat 11 =
  Abd al-Baqi 394-397). They keep no number; the star is removed and the app's index says
  "Unnumbered, after Baab N". 3 stand where a number is missing (Hajj 59, Virtue 36 and
  Fasting 40, the last of its book), as sunnah.com numbers them; they get that number.
  **The print has none of them (scans read 2026-12-25, issue 98):** at 57 such places Abd
  al-Baqi's print has only the `* * *` between two hadith, no heading and no footnote (53), or
  the next printed chapter's heading a hadith away (4). They are Shamela 1727's, not the print's.
  Shamela's copy of the print (1481) rightly lacks them. Per chapter:
  `output/reports/hadith_empty_chapter_titles_check.csv` (also Bukhari's and Nasa'i's empty
  titles: Bukhari's are main-text headings our tags missed, margin readings, or none).
- Deterministic (v1.2): ties in the witness alignment are broken in a fixed order, so two runs
  give the same text; chapter titles cut at a stray `</span>` are joined back (43).

### The Sunan and the Muwatta (h01 v1.8, 2026-12-11)

Five more collections, each imported like Bukhari: the print's letters, vowels from Sanadset
then fawazahmed0, Sanadset's isnad/matn split, English from fawazahmed0 `eng-*`. One collection
was taken end to end (h01, h02, app, phone) before the next. All OpenITI copies carry no vowel
marks (0.000 marks per letter in every copy, counted).

**Format "sunan"** (h01 `sunan_heading`): a Shamela copy whose hadith are headed
`### <level> N - ` with the number as printed, `baab` chapters, and kitab / abwab divisions.
Each collection's config gives the hadith level, the division levels and the page-marker
style ("heading": `PageVxxPyyy` follows a heading and gives its page, `[sad: N]` starts page N
inside the text; "end": the usual OpenITI end-of-page marker). A number printed twice in a row
is one hadith; a long heading title that Shamela wrapped onto the next line is joined back.
Hadith keys are `<collection>:<printed number>`; fawazahmed0 records are matched by number.

**Books**: sunnah.com's ranges (fawazahmed0 `section_details`), as for Bukhari, since the
print's numbers are sunnah.com's. Each book takes the Arabic title of the print division
whose first hadith is the book's first (nearest within 2; a kitab before its abwab); a book
with none takes the print's chapter title at its first hadith. Divisions that start no
sunnah.com book (abwab inside a kitab) keep their title as a chapter title. The badge is
sunnah.com's book number.

#### Sunan Abi Dawud

| | |
|---|---|
| Base print copy | `0275AbuDawudSijistani.Sunan.Shamela0001726-ara1`: ed. Muhammad Muhyi al-Din Abd al-Hamid, al-Maktaba al-'Asriyya, Sidon-Beirut, 4 vols (Shamela 1726) |
| Why | Numbered kitab headings (`### $ N - kitab`, 40), 1,867 `baab` chapters, every hadith headed with its printed number, volume/page. Shamela 117359 (al-Arna'ut, al-Risala 2009, 7 vols) is a copyrighted modern edition with apparatus; JK000142 and Shia001733 have no headings |
| Numbering | Muhyi al-Din's numbers = sunnah.com's: 5,274 printed (10 printed twice in a row), all 1-5,274 present, every fawazahmed0 number printed; print N vs fawazahmed0 N: 4,227 pairs at >= 0.99 similarity, 971 at >= 0.95, 9 below 0.5 |
| Books | sunnah.com's 43 (its Salat is split in six, as the print's tafri' abwab): 42 start at a print division (40 `$` headings and 2 `| abwab`), named from it; Divination and Omens (3904) takes the chapter title at its first hadith |
| Sanadset | book "Sunan Abi Dawud" (exact title), 4,569 rows: 4,559 placed, so 4,555 hadith have the isnad/matn split |
| English | fawazahmed0 `eng-abudawud`: Ahmad Hasan (sunnah.com's credit; fawazahmed0 says "Unknown"). 5,272 hadith (2 empty in fawazahmed0). Copyright as for Bukhari: private build only |

#### Jami' al-Tirmidhi

| | |
|---|---|
| Base print copy | `0279Tirmidhi.Sunan.Shamela0001435-ara1`: ed. Ahmad Shakir (vols 1-2), Muhammad Fu'ad Abd al-Baqi (3), Ibrahim 'Atwah 'Awad (4-5), Mustafa al-Babi al-Halabi, Cairo, 2nd ed. 1395/1975 (Shamela 1435) |
| Why | Levels `|` division (`N - abwab ...`, Arabic-Indic digits, 51), `||` baab (2,217), `|||` hadith numbered as printed; volume/page (end-of-page markers). JK000140 is the same edition (Dar Ihya' al-Turath reprint) without Shamela's page layout; Shia001735 (another edition) has no headings |
| Numbering | The edition's = sunnah.com's: 3,937 printed (1-3,955; 14 printed twice in a row; 18 sunnah.com numbers not printed, in the review sheet). Print N vs fawazahmed0 N: 2,706 at >= 0.95, 8 below 0.5 |
| Books | sunnah.com's 49, all starting at a print division and named from it; 2 divisions start no sunnah.com book and stay chapter titles. fawazahmed0's `section_details` last numbers overlap (book 32 "2133-2298"); a book now runs to the next one's first hadith (Bukhari and Abu Dawud unchanged by this) |
| Sanadset | "Jami' al-Tirmidhi": 3,752 rows placed, 62 not; 3,702 hadith with the split |
| English | fawazahmed0 `eng-tirmidhi`: Abu Khaliyl (sunnah.com's credit), 3,871 hadith |
| Note | Shamela 1435 marks the matn with `@MATN@`; the tag is removed (Sanadset's split is used) |

#### Sunan al-Nasa'i (al-Mujtaba, al-Sunan al-Sughra)

| | |
|---|---|
| Base print copy | `0303Nasai.SunanSughra.Shamela0000829-ara1`: ed. 'Abd al-Fattah Abu Ghudda, Maktab al-Matbu'at al-Islamiyya, Aleppo, 2nd ed. 1406/1986, 8 vols (Shamela 829) |
| Why | Levels `|` kitab (numbered), `||` chapter (1,872 of 2,530 written without "baab", as al-Nasa'i's tarajim are), `|||` hadith numbered as printed; volume/page. JK000130 is the same edition with fewer markers; ShamAY0033998 has no headings |
| Numbering | Abu Ghudda's = sunnah.com's: 5,757 printed (1-5,758; 11 twice in a row; 1 not printed). Print N vs fawazahmed0 N: 4,477 at >= 0.99, 1,106 at >= 0.95, 2 below 0.5 |
| Books | sunnah.com's 51, all named from the print's kitab headings |
| Sanadset | "Sunan al-Nasa'i al-Sughra": 5,648 placed, 20 not; 5,622 hadith with the split |
| English | fawazahmed0 `eng-nasai`: Nasiruddin al-Khattab (sunnah.com's credit), 5,671 hadith |
| Note | The copy ends 5,679 paragraphs with a "0" glued to the last word (a digitisation artefact, no other copy has it): removed |

#### Sunan Ibn Majah

| | |
|---|---|
| Base print copy | `0273IbnMaja.Sunan.Shamela0001198-ara1`: ed. Muhammad Fu'ad Abd al-Baqi, Dar Ihya' al-Kutub al-'Arabiyya (Faysal 'Isa al-Babi al-Halabi), 2 vols (Shamela 1198) |
| Why | The same layout as Abu Dawud (`| N -` hadith, `| baab`, `| kitab`); Abd al-Baqi's numbers are the standard. Shamela 98138 is al-Arna'ut's (al-Risala 2009, copyrighted apparatus); JK000141 (Dar al-Fikr) and Shia001731 have no headings |
| Numbering | Abd al-Baqi's = sunnah.com's: all 4,341. One number is printed a second time out of sequence (..., n, n+12, n+1, ...): that heading's text joins the hadith before it (hadith are keyed by number). Print N vs fawazahmed0 N: 3,316 at >= 0.95, 1 below 0.5 |
| Books | sunnah.com's 38, including its book 0 (1-266), which is the print's opening division *Iftitah al-kitab*; all named from the print's divisions |
| Sanadset | "Sunan Ibn Majah": 4,331 placed, 5 not; 4,324 hadith with the split |
| English | fawazahmed0 `eng-ibnmajah`: Nasiruddin al-Khattab (sunnah.com's credit), 4,336 hadith |

#### Muwatta Malik

| | |
|---|---|
| Recension | **Yahya ibn Yahya al-Laythi's**, in all three: the print copy chosen, fawazahmed0 (sunnah.com) and Sanadset ("Muwatta Malik, riwayat Yahya al-Laythi"). Checked by content: 1,776 of the 1,829 non-empty fawazahmed0 records place in the print (1,433 at >= 0.99), 1,753 of them in the kitab of the same number; sunnah.com's 61 books are the print's 61 kitab. The other OpenITI copies: Shamela 16050 is al-Shaybani's recension (not used); 28107 is al-A'zami's edition (Zayed Foundation 2004, copyrighted apparatus, its own numbering); 8140 is Bashshar 'Awwad's (al-Risala); JK000466 has no headings |
| Base print copy | `0179MalikIbnAnas.Muwatta.Shamela0001699-ara1.completed`: ed. Muhammad Fu'ad Abd al-Baqi, Dar Ihya' al-Turath al-'Arabi, Beirut (Shamela 1699) |
| Numbering | Abd al-Baqi numbers hadith **within each kitab** (`# N - ` paragraphs, not headings): 1,826 hadith (6 numbers printed twice in a row). sunnah.com numbers within books differently (only 749 of the placed records share the in-book number: it counts Malik's own statements apart, among others). So the keys are `malik:<order in the print>` (as Muslim's), `print_number` is Abd al-Baqi's in-book number, and fawazahmed0 is matched by content (`sunnah_com`, `sunnah_com_inbook` kept as refs). The app shows the in-book number; book ranges are per kitab (1-31 ...) |
| Books | The print's 61 kitab (it has headings), English names by the majority of their sunnah.com records |
| Sanadset | 1,766 placed, 54 not; 1,703 hadith with the split |
| English | fawazahmed0 `eng-malik`: Aisha Abdurrahman Bewley (sunnah.com's credit), 1,696 hadith |

#### Checked on the phone (2026-12-11), and known issues

All five open from the Library (listed in Arabic, by the compiler's death
year), with their book lists, hadith (isnad set apart, references, English)
and word pages with Lane. Left for review:

- Words before the isnad that were not marked as isnad (Muwatta 1's opening
  chain, "haddathani Yahya ibn Yahya al-Laythi 'an Malik"): fixed in h01 v1.9.
- Chapters (2026-12-12): each book's arrow lists its chapters (baab) under it;
  tapping one opens the book at the chapter's first hadith (`hadith_index.dart`).
  A chapter with no hadith of its own (Bukhari 96: a title, verses or a note) is
  listed greyed; Muslim's 56 untitled chapters show "baab" and their number.
- Nasa'i has "salla Allahumma 'alayhi" twice (7,260 "salla Allah"): a slip
  in the source text.

### Word analysis and Lane links (h02, 2026-12-11)

`python -I code/pipeline/h02_hadith_lane.py` (after h01 and 07) analyses every hadith token
and links its stem to Lane with 07's own `link` and `link_words`
(see `code/docs/lane-linking-guide.md`):

- **Quran form first**: 498,719 of 1,013,853 tokens (49%) have a vowelled form the Quran
  analyses one way; they take that word's QAC segments, so their links are the Quran's.
- **farahidi 0.4.0** (AlKhalil port, GPL-3.0, only its output stored) for the rest: each hadith
  goes through its in-context disambiguator; of the token's readings the one with the chosen
  lemma is kept (a root QAC or Lane knows first). When the Quran gives a lemma with the same
  letters one root and farahidi's differs only in a weak letter or hamza, or is missing, the
  Quran's root is used (kaana kyn -> kwn, ibn bnw -> bny, Allah: no root -> Alh): 58,542 tokens.
- **Result**: 69.9% of tokens link to a Lane passage; 20,616 tokens have no reading.
- **Check**: on 3,000 Quran-form tokens (fixed seed) the farahidi path gives the Quran path's
  first passage 98.1% of the time (Wilson 95% 97.6-98.6). These are words the Quran has, so the
  root repair helps them most; the farahidi-only words are not measured yet. A per-rule sample
  to judge by hand is `output/reports/h02_link_sample.tsv`.
- The app shows "Machine analysed" on every word farahidi analysed.
- Lemma spelling (v1.3): a farahidi lemma that differs from a Quran lemma only by ya for
  alif maqsura or the hamza seat takes the Quran's (waHoy -> waHoY): 856 tokens. Lane's waw
  section is abridged (posthumous), so some such words (waHoY) still have no passage, in the
  Quran too: a source gap.
- Clitics (v1.2): farahidi's proclitic labels map to QAC tags (wa- CONJ, al- DET, bi-/li- P,
  la- EMPH, li- of command IMPV, sa- FUT, a- INTG); a bundled clitic gets both (CONJ+DET).
- **v1.4 (2026-12-11)**, run with the project venv
  (`.venv\Scripts\python.exe -I code/pipeline/h02_hadith_lane.py`; farahidi, camel-tools 1.6.0,
  qalsadi 0.5.1). Report: `output/reports/h02_hadith_lane.md`. Tokens by source:

  | source | tokens | with a Lane passage |
  |---|---:|---:|
  | quran_form | 508,967 | 296,774 |
  | farahidi 0.4.0 | 483,246 | 410,962 |
  | lane_headword 1.0 | 2,063 | 2,063 |
  | camel 1.6.0 + qalsadi 0.5.1 | 1,901 | 1,227 |
  | quran_form_caseless | 184 | 149 |
  | unanalysed (12,483 of them names) | 17,492 | 0 |

  Tokens with a Lane passage: 711,175 (70.1%, was 69.9%). Counts as of v1.5 (below).
  - The reuse normaliser now maps KFGQPC's U+065E, U+0657 and U+0656 to plain dammatan, damma
    and kasra: 10,248 more tokens take a whole Quran form.
  - A token farahidi has no reading for tries the Quran form without the final case vowel or
    tanween (both sides; nouns, adjectives and verbs only; one analysis and one link set): 184.
    Tried before farahidi it would take 43,411 tokens, mostly names read as the Quran's words
    (Yazid as *yaziidu*), and on particles *awa* (a-wa) became *aw*: so it is a last resort.
  - farahidi's root is put to CAMeL and Qalsadi (`analyser_vote`): where both agree on another
    root the stem is replaced (1,026 tokens, 322 forms, all listed in the report for review);
    CAMeL alone disagrees on 4,068 more, kept.
  - Still unanalysed, names skipped (12,483): Lane headword fallback kept 2,063 (overruled 5),
    then CAMeL and Qalsadi agree 875 (one without a lemma, so no word link); 5,009 no match.
  - The app shows "Machine analysed" with the source for farahidi, the fallback and the vote,
    and "the same word, with another case ending, is in the Quran" for the caseless form.
- **v1.5: repeatable runs.** farahidi's Analyzer returns a token's raw readings partly in set
  order (candidate roots, clitic splits), which follows the hash seed, so each worker process
  saw its own order. h02 breaks ties by that order, and so does farahidi's disambiguator when
  it ranks lemmas. On 400 hadith, two seeds gave different analyses for 676 of 27,646 tokens
  (2.4%); the order of the hadith made no difference. h02 now sorts the raw readings by their
  twelve fields (`canonical_analyzer`, a subclass; farahidi itself is not changed). Two full
  runs on copies of the database now give identical tables, report and sample. The fixed
  order changes some ties: 711,175 tokens linked (was 710,807), the check's same first
  passage 98.3% (was 98.2%), farahidi root repairs 49,845 (was about 53,000).
  `--db` and `--reports` run h02 on a copy.
- **v1.7 (2026-12-11): word list, form reuse, names** (`hadith_gap_rules.py`, `form_reuse.py`;
  measured in `code/docs/lane-linking-guide.md` 2.3c-2.3d). On all seven collections (2,430,431
  tokens), steps 1-5 give the same tables as v1.6; of the 10,039 tokens they leave (names h01
  marks skipped), three new steps take 4,198:

  | step | source | tokens | with a Lane passage |
  |---|---|---:|---:|
  | 6 reviewed word list (`data/overrides/hadith_word_list.csv`, 23 forms) | hadith_word_list 1.0 | 790 | 619 |
  | 7 form reuse (1,482 by the question *a-*) | form_reuse 1.0 | 2,900 | 2,254 |
  | 8 names: after an introducer 320, a name seen after one 68, CAMeL proper noun 120 | name 1.0 | 508 | 0 |

  5,841 stay unanalysed (plus the 34,096 names). Tokens with a Lane passage: 1,705,095 (70.2%, was
  70.0%). A reused form copies the stem of one fixed token with that analysis (the Quran's first),
  so every token with one analysis keeps one link set; names are pos PN with no root and no link.
  The report's check line printed the share of the wrong total since v1.5 (0.8% for 2,941 of
  3,000; the per-collection table reused a variable): fixed, it is 98.0%.
  The app's word page shows the generic "Machine analysed (source); not checked by hand" for the
  three new sources until `content.dart` gets notes for them.

### The English problem

There is no openly licensed full English translation of Bukhari or Muslim. Every full one in
circulation is Muhsin Khan (Bukhari; Darussalam: "no part ... may be reproduced ... without written
permission of the publisher or the translator") or Abdul Hamid Siddiqui (Muslim; a 20th-century
translation, so still in copyright; publisher's terms not checked). fawazahmed0's Unlicense does not and cannot cover them. quranlab marks them
"reference-only, removal on request".

This is the same situation as the KFGQPC font and the Tanzil translations in the licence register
(plan 7.7): fine for a private, free build; written permission needed before any public release.

## Morphological analysers

| Analyser | Licence | Classical Arabic | Gives root? | Notes |
|---|---|---|---|---|
| [CAMeL Tools](https://github.com/CAMeL-Lab/camel_tools) | Code **MIT**. Morphology DBs (calima-msa-r13, calima-egy-r13) and disambiguators **GPL v2**. | **No classical DB**: only MSA and Egyptian. MSA covers much of hadith vocabulary, but not all. | Yes (MSA DB has `root`, `lex`). | Python 3.11 to 3.14, 64-bit; the docs say a Rust compiler is needed to install. Data in `%APPDATA%\camel_tools`. |
| Buckwalter BAMA 1.0 ([LDC2002L49](https://catalog.ldc.upenn.edu/LDC2002L49)) | **GPL v2**, free download on request from LDC; commercial use needs a QAMUS LLC licence. | MSA lexicon (38,600 lemmas). | **No** root field (lemmas only); root would come from our QAC/Lane tables. | Perl. Lemmas in Buckwalter spelling, like QAC. |
| BAMA 2.0 (LDC2004L02) / SAMA 3.1 (LDC2010L01) | LDC agreements, members only, fees. | MSA | No root | Not an option. |
| AlKhalil Morpho Sys 2 (Oujda NLP); Python port [forzagreen/farahidi](https://github.com/forzagreen/farahidi) | farahidi: **GPL-3.0**. Original AlKhalil 2: *licence not verified*. | Built from classical dictionaries; vowelled patterns; good on classical forms. | **Yes**, root and lemma, with vowelled forms. | Pure Python, offline. Best first candidate for hadith. |
| Qalsadi (linuxscout) | No licence in GitHub metadata; PyPI lists GPL *(not verified)*. | Partial | Yes | Second opinion only. |

GPL note: we run the analyser in the pipeline and ship only its output (lemma, root, part of
speech) in content.sqlite, not the analyser. GPL covers the program, not its output, so the app is
not affected. Mark the results "machine analysed" in the app, as the plan says.

## Recommendation

**Arabic: fawazahmed0/hadith-api, `ara-bukhari` and `ara-muslim`.** The only clearly licensed
source (Unlicense; the classical text itself is public domain), vowelled, with sunnah.com numbering
and book references. Check the vowels after download (share of words with no harakat), and
spot-check the text against OpenITI.

- Isnad / matn: no licensed source has the split. Write our own splitter (narration verbs, the
  marked narrator names, "that the Messenger of God said"), and **ask the LK corpus authors** for
  permission to use their hand-checked Bukhari split as the test set.

**English: fawazahmed0/hadith-api, `eng-bukhari` (Muhsin Khan) and `eng-muslim` (Siddiqui)**,
aligned by the same hadith number. Record both in the licence register as "© publisher; private
build only; written permission needed before public release" (same row type as KFGQPC). The
alternative is no English for now, or HadeethEnc English for the hadith it covers.

**Analyser: try AlKhalil (farahidi, GPL-3.0) first** for the words the Quran corpus does not cover,
then CAMeL Tools MSA as a second opinion. Both need a pip install by you.

Your decision: pick the Arabic and English source (and whether to accept the English copyright
status for a private build). Then step 2: download to `data/raw/hadith/`, record in
`code/docs/source-files.md`, make a sample.
