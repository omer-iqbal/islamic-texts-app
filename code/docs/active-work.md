# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | QUL tafsirs (Tazkirul Quran English and Urdu, Maariful Quran English): committed (d192bac, a6883e7); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (committed: 1890943 app, 27f1647 h01 1.13; links rebuilt by P3 in 2848a91; the phone check of the chapter page and Muslim's number waits for the phone, not held: no device) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith/` (the hadith print text, tagged: 70f8587), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md`; `code/pipeline/hadith_text.py`, new `hadith_db.py` (the tables copied from data/text alone) and their tests. Done (the user's steps 1-4 of 2026-12-23: 42d840f data/text and hadith_db.py, 6d8e036 app); now the phone check of the hadith screens and the ui-list items to look at. **phone: held by P2 (2026-12-23)** |
| 2026-12-23 | P3b: import al-Mufradat and al-Nihaya (the user's yes); data/text and scripts committed (8b15585); now the app tabs | `code/pipeline/d1*_mufradat_*.py`, `d2*_nihaya_*.py`, `shamela_dict.py`, `dict_links.py`, their tests; `data/text/dictionaries/mufradat/`, `nihaya/`; `code/docs/arabic-dictionary-sources.md` (new sections only); app: `dictionary.dart`, `lisan.dart`, `word.dart`, `dictionary_order.dart`, new `shamela_dict.dart`, their tests; shared, for minutes only: `settings.dart`, `app_bundle.py` |
| 2026-12-23 | Rijal books, round 2 (the user's yes): Taqrib's entries 1070/1301 cut and its preface pp. 73-75 filled from JK (each its own commit); al-Kashif import; then the isnad links | `code/pipeline/r0*_*.py` (new r04+, r01/r02 rerun), their tests; `data/text/rijal/`; `code/app/lib/src/rijal/`, `code/app/test/rijal_test.dart`; `code/docs/rijal-sources.md`, `rijal-isnad-link-plan.md`; shared files only briefly when needed; phone later |
