# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (committed: 1890943 app, 27f1647 h01 1.13; links rebuilt by P3 in 2848a91; the phone check of the chapter page and Muslim's number waits for the phone, not held: no device) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith/` (the hadith print text, tagged: 70f8587), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md`; `code/pipeline/hadith_text.py`, new `hadith_db.py` (the tables copied from data/text alone) and their tests. Done (the user's steps 1-4 of 2026-12-23: 42d840f data/text and hadith_db.py, 6d8e036 app); the phone check of the hadith screens and the ui-list items done 2026-12-23 (header fix 1c2fee0; ui-list updated). The 0:0 refs hidden (87ec1a6), seen on the phone; phone released. **Now (the user's yes, 2026-12-23): Musnad Ahmad and Sunan al-Darimi,** prints, names and keys decided (5262e02); the base is Shamela 4's copy of each, the editor's notes kept apart (the user's yes). Now the print text in `data/text/hadith/musnad-ahmad-ibn-hanbal/` and `sunan-al-darimi/` (new `code/pipeline/hadith_copy.py` and its test), then their import (h01, hadith_text, hadith_db); also `data/raw/hadith/openiti/`, `data/raw/hadith/shamela4/` and `data/raw/hadith/manifest-musnad-ahmad-sunan-darimi.json` (new downloads, done) |
| 2026-12-24 | Quran translations: Wahiduddin Khan's English and Urdu translation from the two Tazkirul Quran prints (the user, 2026-12-24) | new `code/pipeline/15_print_translations.py` and its tests, `14_text.py`, `t05_tazkir_print_import.py`, `data/overrides/tazkirulquran-ur/` (new tables), `data/overrides/translations.csv`, `data/text/quran/<the two new editions>/`, `data/text/books.csv`; `editions.dart`, `settings.dart` (briefly), their tests; `code/docs/translation-editions.md`; output/content/content.sqlite and app_bundle.py for the runs |
