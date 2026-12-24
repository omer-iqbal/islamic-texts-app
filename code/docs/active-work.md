# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-24 | Tazkirul Quran in Urdu: 58 words misread from the print, repaired in the reading tables (not committed yet); replacing the stored text waits for the user's yes | `code/pipeline/urdu_print.py`, `t06_*` and their tests, `data/overrides/tazkirulquran-ur/`, `data/text/tafsir/tazkirulquran-ur-goodword-2023/` |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (committed: 1890943 app, 27f1647 h01 1.13; links rebuilt by P3 in 2848a91; the phone check of the chapter page and Muslim's number waits for the phone, not held: no device) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith/` (the hadith print text, tagged: 70f8587), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md`; `code/pipeline/hadith_text.py`, new `hadith_db.py` (the tables copied from data/text alone) and their tests. Done (the user's steps 1-4 of 2026-12-23: 42d840f data/text and hadith_db.py, 6d8e036 app); the phone check of the hadith screens and the ui-list items done 2026-12-23 (header fix 1c2fee0; ui-list updated). The 0:0 refs hidden (87ec1a6), seen on the phone; phone released. **Now (the user's yes, 2026-12-23): Musnad Ahmad and Sunan al-Darimi,** first the choice of print, then the print text in `data/text/hadith/ahmad/` and `darimi/` and their import; also `data/raw/hadith/openiti/` and `data/raw/hadith/shamela4/` (new downloads) |
| 2026-12-23 | Rijal books, round 3 (the user's yes): Tahdhib al-Tahdhib next; downloading Mizan al-I'tidal, Lisan al-Mizan, al-Jarh wa-l-Ta'dil (Shamela 4). Round 2 (Taqrib, al-Kashif, Tahdhib al-Kamal, 309c95e): only the phone check is left, waiting for the phone (no device) | code/pipeline/r00_rijal_download.py, data/overrides/rijal_copies.csv, data/raw/rijal/, r11+ scripts and tests, data/text/rijal/tahdhib-al-tahdhib/; briefly code/app/lib/src/rijal/; "phone" once it is connected |
| 2026-12-24 | Print scans: links for Kifayat al-Hajah and Nasa'i with its two glosses, the "reprint" label, a wider search for al-Zurqani (the user's yes) | `code/pipeline/scan_map.py`, `scan_hadith.py`, `scan_db.py`, `scan_align.py`, their tests and `test_app_bundle.py`; new files only: `data/text/scans/hadith/nasai/`, `scans.csv` in `data/text/hadith-commentary/{kifayat-al-hajah,hashiyat-al-sindi-nasai,zahr-al-ruba,zurqani-muwatta}/`; app: `lib/src/print_scan.dart` and its test; `code/docs/print-scans-plan.md`, `print-scans-method.md`; **phone** |
