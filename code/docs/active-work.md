# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | QUL tafsirs (Tazkirul Quran English and Urdu, Maariful Quran English): committed (d192bac, a6883e7); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (committed: 1890943 app, 27f1647 h01 1.13; links rebuilt by P3 in 2848a91; the phone check of the chapter page and Muslim's number waits for the phone, not held: no device) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith/` (the hadith print text, tagged: 70f8587), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md`; `code/pipeline/hadith_text.py`, new `hadith_db.py` (the tables copied from data/text alone) and their tests; for a short edit now: `code/app/lib/src/content.dart` (the hadith header's number, the English mark), `code/pipeline/app_bundle.py` (the hadith's print form, the English placement table). Now (the user, 2026-12-23): the vowels and h01's decisions stored in data/text, the English base copy and its placement, the app showing the print by default with a vowels switch; then the phone |
| 2026-12-23 | Rijal books (narrator biographies): research, then the import the user chooses | new `code/docs/rijal-sources.md`, `rijal-isnad-link-plan.md`; new `code/pipeline/r*_rijal_*.py` and their tests; `data/raw/rijal/`, `data/overrides/rijal_copies.csv`; later `data/text/rijal/` and a new app folder `code/app/lib/src/rijal/` |
| 2026-12-23 | P4 word linking (the user's yes): research into `research/`; Lisan's four place rules in d05 (Quran words keep their places); h02's w/y twin-root fix; reruns h02, 06, lane_salmone_db, 09, d03, d04, d05, app_bundle | new `research/word-linking-2026-12-23/`, `research/README.md`; `code/pipeline/d05_lisan_words.py`, `h02_hadith_lane.py`, new `twin_roots.py`, their tests; `data/text/dictionaries/` link files (lane hadith-*, salmone words.csv and roots.csv, lisan roots.csv and words.csv) |
