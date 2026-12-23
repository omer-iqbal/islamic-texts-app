# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | QUL tafsirs (Tazkirul Quran English and Urdu, Maariful Quran English): committed (d192bac, a6883e7); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (committed: 1890943 app, 27f1647 h01 1.13; links rebuilt by P3 in 2848a91; the phone check of the chapter page and Muslim's number waits for the phone, not held: no device) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith/` (the hadith print text, tagged: 70f8587), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md`; `code/pipeline/hadith_text.py`, new `hadith_db.py` (the tables copied from data/text alone) and their tests. Done (the user's steps 1-4 of 2026-12-23: 42d840f data/text and hadith_db.py, 6d8e036 app); the phone check of the hadith screens and the ui-list items done 2026-12-23 (header fix 1c2fee0; ui-list updated). The 0:0 refs hidden (87ec1a6), seen on the phone; phone released. Next P2 items wait for the user |
| 2026-12-23 | Rijal books, round 2 (the user's yes): Taqrib's entries 1070/1301 and preface pp. 73-75 done; al-Kashif imported (text 9642db7, study 57ef12f, names 5d8b224); phone check waits (P2 holds the phone); next Tahdhib al-Kamal (the user's choices), then the isnad links | `code/pipeline/r0*_*.py` (new r04+, r01/r02 rerun), their tests; `data/text/rijal/`; `code/app/lib/src/rijal/`, `code/app/test/rijal_test.dart`; `code/docs/rijal-sources.md`, `rijal-isnad-link-plan.md`; shared files only briefly when needed; phone later |
| 2026-12-23 | Print scans: the four held hadith prints (each hadith's page read off the scan), the "Open the print" link in the app, the method written down (the user's yes) | new `code/pipeline/scan_hadith.py` and its test; `scan_db.py`, `scan_map.py`, their tests; `data/text/scans/hadith/` (new files only); `app_bundle.py` (one line, minutes only); app: new `lib/src/print_scan.dart` and its test, `commentary.dart`, `android/.../MainActivity.kt`; `code/docs/print-scans-plan.md`, new `code/docs/print-scans-method.md` |
| 2026-12-23 | Print scans: the four held hadith prints and the "Open the print" link: committed (8a691ca pipeline, 05fbb6d app); only the phone check is left, waiting for the phone (no device) | no files; "phone" once it is connected (not held now) |
