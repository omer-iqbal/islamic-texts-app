# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-23 | Tazkirul Quran: the English is now from the print's PDF (committed: 8d6cc5f). Next, the Urdu: 36 of QUL's texts are on the wrong surah; waits for the user's choice between the Urdu print's PDF and QUL corrected (`tafsir-sources.md`). The phone check of the tafsir screens waits for the phone | `code/pipeline/t05_*.py`, `pdf_text.py`, `t04_qul_tafsir_import.py`, briefly `t02_tafsir_db.py`, their tests; `data/text/tafsir/tazkirulquran-*`, `data/text/tafsir/editions.csv`; `code/app/lib/src/qul_text.dart`, `tafsir.dart` and their tests; `code/docs/tafsir-sources.md`; `data/raw/tafsir/cpsglobal/`; "phone" once it is connected (not held now) |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (committed: 1890943 app, 27f1647 h01 1.13; links rebuilt by P3 in 2848a91; the phone check of the chapter page and Muslim's number waits for the phone, not held: no device) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith/` (the hadith print text, tagged: 70f8587), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md`; `code/pipeline/hadith_text.py`, new `hadith_db.py` (the tables copied from data/text alone) and their tests. Done (the user's steps 1-4 of 2026-12-23: 42d840f data/text and hadith_db.py, 6d8e036 app); the phone check of the hadith screens and the ui-list items done 2026-12-23 (header fix 1c2fee0; ui-list updated). The 0:0 refs hidden (87ec1a6), seen on the phone; phone released. Next P2 items wait for the user |
| 2026-12-23 | Rijal books, round 2 (the user's yes): Taqrib and al-Kashif done (al-Kashif pages fixed from the print's scan, 72e5bf1); now Tahdhib al-Kamal (Shamela 1716, keys tahdhib-al-kamal:al-risala-1400:<no.>); phone check waits (no device) | code/pipeline/r09_kamal_import.py + tests, data/text/rijal/tahdhib-al-kamal/; briefly r03_rijal_db.py, code/app/lib/src/rijal/ |
| 2026-12-23 | Print scans: the four held hadith prints and the "Open the print" link: committed (8a691ca pipeline, 05fbb6d app); only the phone check is left, waiting for the phone (no device) | no files; "phone" once it is connected (not held now) |
