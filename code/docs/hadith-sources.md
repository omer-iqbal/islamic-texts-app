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
