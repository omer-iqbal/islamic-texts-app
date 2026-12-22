# Source files: what each name means

Short names used in reports, scripts and conversation, and the file each one
refers to. All raw files live in `data/raw/` and are never edited; their
checksums are in `data/raw/SOURCES.md`.

"KFGQPC" (King Fahd Glorious Quran Printing Complex) is who made a text or
layout; "QUL" (Quranic Universal Library, by Tarteel) is the website the
`tarteel/` files were downloaded from. They are not two different sources.

| Short name | File | What it is | Used by |
| --- | --- | --- | --- |
| KFGQPC text, "our words" | `data/raw/tarteel/qpc-hafs-word-by-word.db` | The text the app displays, one row per word. Our word keys (`2:181:3` = surah:ayah:word) come from here | 01 |
| V1 layout | `data/raw/tarteel/qpc-v1-15-lines.db` | Which words go on which line of which page; KFGQPC V1, 1405H print, matching the printed mushaf in use | 02, 10 |
| V1 glyph codes | `data/raw/tarteel/qpc-v1-glyph-codes-wbw.db` | For each word, the characters that draw it in its page's V1 font; same word ids and keys as ours | 10 |
| V1 page fonts | `data/raw/fonts/QPC V1 Font.ttf` | Despite the name, a zip of 604 fonts `p1.ttf`..`p604.ttf`, one per page; the app draws page N with `pN.ttf` and the V1 glyph codes | app_bundle |
| Hafs font | `data/raw/fonts/UthmanicHafs_V22.ttf` | KFGQPC Uthmanic Hafs Unicode font, for "our words" outside the page view (Verse and Word screens) | app_bundle |
| IndoPak layout | `data/raw/tarteel/qudratullah-indopak-15-lines.db` | Which words go on which line of the 610-page IndoPak mushaf as printed by Qudratullah Company (Lahore), surah headers and basmalas included; fixes, if a download ever needs them, in `indopak_layout_fixes.csv` (none now) | 12 |
| IndoPak text | `data/raw/tarteel/indopak-nastaleeq-word-by-word.db` | The IndoPak text of every word (Quran.com's Indopak Nastaleeq text), drawn on IndoPak pages and in the ruku view; same word ids and keys as "our words" | 12 |
| IndoPak font | `data/raw/fonts/Indopak Nastaleeq font.ttf` | Indopak Nastaleeq, the font Quran.com uses for its IndoPak text; draws ayah numbers from its own glyphs | 12, app_bundle |
| Tanzil text | `data/raw/tanzil/quran-uthmani.xml` | Independent text used to cross-check the KFGQPC text | 01, 02 |
| Tanzil metadata | `data/raw/tanzil/quran-data.xml` | Surahs and their names, pages, juz, quarters, rukus, sajdas | 01 |
| QAC | `data/raw/quranic-corpus-morphology-0.4.txt` | Quranic Arabic Corpus: roots, lemmas and grammar for every word, in Buckwalter transliteration | 02, 03 |
| QAC documentation | `data/raw/corpus.quran.com/*.html` | QAC's Buckwalter, part-of-speech and feature pages (saved 2026-12-10); `qac_docs.py` parses them into `data/reference/qac_documented.json`, the only source of those tables | 02, 03 |
| Translations | `data/raw/tanzil/en.*.xml`, `data/raw/tanzil/ur.*.xml` | Tanzil translation files | 08 |
| Corpus translations | `data/raw/corpus/Verses/*` (15 files) | English translations from the user's repository omer-iqbal/islamitexts-corpus: key lines `\|surah\|ayah\|`, the translation with `[^N]` markers, then its notes. Notes in Yusuf Ali 1938, Asad 2003 and Maududi's *Towards Understanding the Qur'an* (and two in Pickthall 1930). See `translation-editions.md` | 13 |
| Lane | `data/raw/Perseus/Lane/*.xml` | Lane's *Arabic-English Lexicon*, TEI XML, one file per letter, Arabic in Perseus's Buckwalter. `Perseus_text_2002.02.0050.xml` is a copy of 18 letter-Y roots and is not imported | 05 |
| Lane parser | `data/raw/laneslexicon/lane.pl` | Lane's Lexicon project parser (commit fc51a9e); `lane_docs.py` reads its conversion code into `data/reference/lane_transliteration.json`, the only source of the Lane transliteration table | 05 |
| Salmone | `data/raw/Perseus/Salmone/salmone.xml` | Salmone's *An Advanced Learner's Arabic-English Dictionary* (1889), TEI XML, Arabic in Perseus's Buckwalter like Lane's. Linked by root (06) and word by word (09): see `salmone.md` | 06, 09 |
| Surah-name fonts | `data/raw/fonts/surah-name-v1.ttf`, `surah-name-v2.ttf` | QUL surah-name calligraphy; the text `surah001`..`surah114` draws each name (a ligature). v1: the name alone (surah list); v2: "surah" + name (Mushaf page headers). No licence text in the files: check QUL's terms before release | app_bundle |
| fawaz Arabic | `data/raw/hadith/fawazahmed0/ara-bukhari.json`, `ara-muslim.json` | Main hadith text for Bukhari and Muslim: vowelled Arabic, sunnah.com numbers (`bukhari:1`), books | hadith_sources_check |
| fawaz English | `data/raw/hadith/fawazahmed0/eng-bukhari.json`, `eng-muslim.json` | Muhsin Khan / Siddiqui, same numbers as fawaz Arabic. Publisher's copyright: private build only | hadith_sources_check, h01 |
| fawaz, the Sunan and the Muwatta | `data/raw/hadith/fawazahmed0/{ara,eng}-{abudawud,tirmidhi,nasai,ibnmajah,malik}.json` | Vowelled Arabic and English (Ahmad Hasan; Abu Khaliyl; al-Khattab for Nasa'i and Ibn Majah; Bewley for Malik) with sunnah.com numbers, = the print's for the four Sunan; `metadata.section_details` gives sunnah.com's book ranges (start numbers; the ends overlap). English: private build only | h01 |
| Abu Dawud print | `data/raw/hadith/openiti/0275AbuDawudSijistani.Sunan.Shamela0001726-ara1` | Muhyi al-Din Abd al-Hamid's edition (al-Maktaba al-'Asriyya, Shamela 1726), letters only: the authority for Abu Dawud's letters, numbers, kitab headings and volume/page | h01 |
| Tirmidhi print | `data/raw/hadith/openiti/0279Tirmidhi.Sunan.Shamela0001435-ara1` | Shakir / Abd al-Baqi / 'Awad edition (al-Halabi 1975, Shamela 1435), letters only: Tirmidhi's letters, numbers, divisions and volume/page | h01 |
| Nasa'i print | `data/raw/hadith/openiti/0303Nasai.SunanSughra.Shamela0000829-ara1` | Abu Ghudda's edition (Aleppo 1986, Shamela 829), letters only: al-Mujtaba's letters, numbers, kitab headings and volume/page | h01 |
| Ibn Majah print | `data/raw/hadith/openiti/0273IbnMaja.Sunan.Shamela0001198-ara1` | Abd al-Baqi's edition (al-Halabi, Shamela 1198), letters only: Ibn Majah's letters, numbers, divisions and volume/page | h01 |
| Muwatta print | `data/raw/hadith/openiti/0179MalikIbnAnas.Muwatta.Shamela0001699-ara1.completed` | Yahya al-Laythi's recension, ed. Abd al-Baqi (Dar Ihya' al-Turath al-'Arabi, Shamela 1699), letters only: the Muwatta's letters, in-kitab numbers, kitab headings and volume/page | h01 |
| Sanadset | `data/raw/hadith/sanadset/sanadset.csv` | Second Arabic source (926 books) with the isnad/matn split and narrator names tagged inline; cross-checks fawaz Arabic and is the source for the other collections. Numbers differ from sunnah.com: align by content | hadith_sources_check, h01 |
| Bukhari print | `data/raw/hadith/openiti/0256Bukhari.Sahih.Shamela0001681-ara1` | The Sultaniyya / Tawq al-Najat edition (Shamela 1681), letters only: the authority for Bukhari's letters, numbers and volume/page | hadith_print_check, h01 |
| Muslim print | `data/raw/hadith/openiti/0261Muslim.Sahih.Shamela0001727-ara1.mARkdown` | Abd al-Baqi's edition (Shamela 1727), letters only: the authority for Muslim's letters, Abd al-Baqi numbers and volume/page | hadith_print_check, h01 |
| farahidi | Python package `farahidi` 0.4.0 (PyPI; github.com/forzagreen/farahidi), installed by you, not in `data/raw` | Morphological analyser, a port of AlKhalil Morpho Sys 2 with its lexicon. GPL-3.0: only its output (hadith_morph) is stored and shipped, marked machine analysed in the app | h02 |
| CAMeL Tools | Python package `camel-tools` 1.6.0 (PyPI), installed in the project `.venv` without its neural-model dependencies (torch, transformers, editdistance); database `data/raw/camel_tools/data/morphology_db/calima-msa-r13/morphology.db` (CAMeL Lab, via `camel_data -i morphology-db-msa-r13`, 2026-12-11; set `CAMELTOOLS_DATA` to `data/raw/camel_tools`) | Morphological analyser for Modern Standard Arabic: lemma, root (weak or hamza radicals written `#`), part of speech. Code MIT, database GPL v2: only output stored | analyser comparison (2026-12-11) |
| Qalsadi | Python package `qalsadi` 0.5.1 (PyPI) with its arramooz dictionary, in the project `.venv` | Morphological analyser: lemma, root, type; type `unknown` marks a guess. Only output stored | analyser comparison (2026-12-11) |
| Bukhari, JK copy | `data/raw/hadith/openiti/0256Bukhari.Sahih.JK000110-ara1.completed` | Al-Jami' al-Kabir's digitisation: its kitab and abwab headings give Bukhari's Arabic book names (the print copy has none) | h01 |
| *(other OpenITI copies)* | `data/raw/hadith/openiti/*JK000109*`, `*ShamAY*`, and the copies of each Sunan not named above | Other digitisations, kept for spot checks | none yet |
| Hadith commentaries | `data/raw/hadith/commentaries/shamela4/<book_id>/`, `openiti/<repo>/data/...`, `manifest.json` | Every copy of 76 classical commentaries (authors d. 1353 AH or earlier): 78 Shamela 4 books (pages with Shamela's vowels, the print card in `book_metadata.json`) and 81 OpenITI versions with their `.yml`. Listed in `data/overrides/hadith_commentary_copies.csv`; revisions pinned in the manifest. Not imported: see `hadith-commentaries.md` | hc_download, hc_check |
| Arabic dictionaries | `data/raw/dictionaries/<work>/shamela4/<book_id>/`, `data/raw/dictionaries/<work>/openiti/`, `data/raw/dictionaries/manifest.json` | Classical Arabic dictionaries, every copy of 14 works: Lisan al-'Arab (`lisan`), Taj al-'Arus (`taj`), Kitab al-'Ayn (`ayn`), al-Sihah (`sihah`), Maqayis al-Lugha (`maqayis`), al-Mufradat (`mufradat`), al-Qamus al-Muhit (`qamus`), al-Misbah al-Munir (`misbah`), al-Nihaya (`nihaya`), Tahdhib al-Lugha (`tahdhib`), al-Muhkam (`muhkam`), Asas al-Balagha (`asas`), Mukhtar al-Sihah (`mukhtar-sihah`), 'Umdat al-Huffaz (`umdat-huffaz`). Shamela 4 copies (vowelled, one row per printed page, print card in `book_metadata.json`) and every OpenITI version (no vowels; `.yml` with the print). Lisan's base: `lisan/shamela4/1462` (Dar Sadir, 3rd printing 1414, 15 vols). Not imported: see `arabic-dictionary-sources.md` | none yet |
| Tafsir | `data/raw/tafsir/shamela4/<book_id>/`, `shamela4/_meta/`, `openiti/<repo>/data/...`, `quranpedia/`, `manifest.json` | Every copy of five classical Quran commentaries (al-Tabari, al-Zamakhshari, Ibn Kathir, al-Razi, Ibn 'Ashur): 9 Shamela 4 books (pages with Shamela's vowels, the print's pages, editors' footnotes apart, the print card), Shamela's Quran text and ayah links, 27 OpenITI versions and 6 Quranpedia dumps. Copy list `data/overrides/tafsir_copies.csv`; see `tafsir-sources.md` | none yet |
| QUL tafsirs | `data/raw/tafsir/tarteel/tazkirul-quran-en.db`, `tazkiru-quran-ur.db`, `en-tafsir-maarif-ul-quran.db` | Three tafsirs as QUL gives them (one row per ayah, each group's HTML on its first row): Tazkirul Quran (Wahiduddin Khan) in English and Urdu, Maariful Quran (Mufti Muhammad Shafi) in English. Downloaded by the user 2026-12-22; see `tafsir-sources.md` | t04 |
| *(unused fonts)* | `data/raw/fonts/QPC V2 Font.ttf`, `surah-name-v4.ttf`, `header-surah-name.ttf`, `surah_names.ttf` | V2 page fonts (1421H print); v4 (close to v1); QUL header text font (CC BY 4.0, no Al-Fatiha); KFGQPC colour surah banners (SVG colour, which Flutter cannot draw; all rights reserved) | none |
| *(unused layouts)* | `data/raw/tarteel/qpc-v2-15-lines.db`, `qpc-v4-tajweed-15-lines.db`, `digital-khatt-15-lines.db` | Other page layouts (1421H print and later); same word numbering as the V1 layout | none |

## Decisions and mappings (`data/overrides/`, tracked in Git)

| File | What it records | Read by |
| --- | --- | --- |
| `text_review.csv` | Your decisions on differences between the KFGQPC text and the Tanzil text | 01 |
| `translations.csv` | For each translation file: its source, licence and status, its name and author (corpus editions), the edition its note markers point to, and the edition it is a copy of; a file without a row stops the import | 08, 13 |
| `qac_word_map.csv` | Where QAC numbers a word differently from the KFGQPC text: which QAC segment belongs to which of our words | 02, 03 |
| `lane_entry_roots.csv` | Lane entries the Perseus source files under another root's key, or that hold two articles: the right root or roots for each, checked against the source key | 07 |
| `lane_word_overrides.csv` | Quran lemmas (QAC lemma and part of speech) whose Lane passages were decided by hand: the passages in order, or none for the whole entry; checked against the lemma's root | 07 |
| `salmone_entry_roots.csv` | Salmone articles the digital text files under a misprinted or wrong root: the right root, or the passages another root owns; checked against the source key | 06 |
| `salmone_word_links.csv` | Words whose Salmone entry has another headword or a misprinted one (women under niswa): the passages, checked against their headwords | 09 |
| `indopak_layout_fixes.csv` | Lines of the QUL IndoPak layout that are wrong: the fix, and the raw value it replaces. Empty since the switch to the Qudratullah layout (2026-12-14) | 12 |
