# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (committed: 1890943 app, 27f1647 h01 1.13; links rebuilt by P3 in 2848a91; the phone check of the chapter page and Muslim's number waits for the phone, not held: no device) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith/` (the hadith print text, tagged: 70f8587), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md`; `code/pipeline/hadith_text.py`, new `hadith_db.py` (the tables copied from data/text alone) and their tests. Done (the user's steps 1-4 of 2026-12-23: 42d840f data/text and hadith_db.py, 6d8e036 app); the phone check of the hadith screens and the ui-list items done 2026-12-23 (header fix 1c2fee0; ui-list updated). The 0:0 refs hidden (87ec1a6), seen on the phone; phone released. **Now (the user's yes, 2026-12-23): Musnad Ahmad and Sunan al-Darimi,** prints, names and keys decided (5262e02); the base is Shamela 4's copy of each, the editor's notes kept apart (the user's yes). Now the print text in `data/text/hadith/musnad-ahmad-ibn-hanbal/` and `sunan-al-darimi/` (new `code/pipeline/hadith_copy.py` and its test), then their import (h01, hadith_text, hadith_db); also `data/raw/hadith/openiti/`, `data/raw/hadith/shamela4/` and `data/raw/hadith/manifest-musnad-ahmad-sunan-darimi.json` (new downloads, done) |
| 2026-12-23 | Rijal books, round 3 (the user's yes): Tahdhib al-Tahdhib in data/text and the app (db4b552, 2f2ebc1); the phone check of rounds 2 and 3 done 2026-12-24; its fixes committed (3727a27 five unnumbered entries and names, 863de47 app). Waiting: the user's answer on TT 12:297 (1498), 12:343 (2172) and 12:25; app_bundle.py and a phone look once tafsir print scans frees the bundle and the phone. Mizan al-I'tidal, Lisan al-Mizan, al-Jarh wa-l-Ta'dil downloaded, not imported | code/pipeline/r00_rijal_download.py, r03_rijal_db.py, r11+ scripts and their tests, data/overrides/rijal_copies.csv, data/raw/rijal/, data/text/rijal/; code/app/lib/src/rijal/ and code/app/test/rijal_test.dart |
| 2026-12-24 | Tafsir print scans: the phone check of the tafsir page links (be5ffe2); the app bundle must not change until it ends | **phone** |
