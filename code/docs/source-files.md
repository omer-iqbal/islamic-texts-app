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
| Tanzil text | `data/raw/tanzil/quran-uthmani.xml` | Independent text used to cross-check the KFGQPC text | 01, 02 |
| Tanzil metadata | `data/raw/tanzil/quran-data.xml` | Surahs and their names, pages, juz, quarters, rukus, sajdas | 01 |
| QAC | `data/raw/quranic-corpus-morphology-0.4.txt` | Quranic Arabic Corpus: roots, lemmas and grammar for every word, in Buckwalter transliteration | 02, 03 |
| QAC documentation | `data/raw/corpus.quran.com/*.html` | QAC's Buckwalter, part-of-speech and feature pages (saved 2026-12-10); `qac_docs.py` parses them into `data/reference/qac_documented.json`, the only source of those tables | 02, 03 |
| Translations | `data/raw/tanzil/en.*.xml`, `data/raw/tanzil/ur.*.xml` | Tanzil translation files | 08 |
| Lane | `data/raw/Perseus/Lane/*.xml` | Lane's *Arabic-English Lexicon*, TEI XML, one file per letter, Arabic in Perseus's Buckwalter. `Perseus_text_2002.02.0050.xml` is a copy of 18 letter-Y roots and is not imported | 05 |
| Lane parser | `data/raw/laneslexicon/lane.pl` | Lane's Lexicon project parser (commit fc51a9e); `lane_docs.py` reads its conversion code into `data/reference/lane_transliteration.json`, the only source of the Lane transliteration table | 05 |
| Salmone | `data/raw/Perseus/Salmone/salmone.xml` | Salmone's Arabic-English dictionary, TEI XML (not in the plan yet) | none yet |
| *(unused layouts)* | `data/raw/tarteel/qpc-v2-15-lines.db`, `qpc-v4-tajweed-15-lines.db`, `digital-khatt-15-lines.db` | Other page layouts (1421H print and later); same word numbering as the V1 layout | none |

## Decisions and mappings (`data/overrides/`, tracked in Git)

| File | What it records | Read by |
| --- | --- | --- |
| `text_review.csv` | Your decisions on differences between the KFGQPC text and the Tanzil text | 01 |
| `translations.csv` | Licence and its status for each translation file; a translation without a row is not imported | 08 |
| `qac_word_map.csv` | Where QAC numbers a word differently from the KFGQPC text: which QAC segment belongs to which of our words | 02, 03 |
