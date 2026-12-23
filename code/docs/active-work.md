# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | QUL tafsirs (Tazkirul Quran English and Urdu, Maariful Quran English): committed (d192bac, a6883e7); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (committed: 1890943 app, 27f1647 h01 1.13; links rebuilt by P3 in 2848a91; the phone check of the chapter page and Muslim's number waits for the phone, not held: no device) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith/` (the hadith print text, tagged: 70f8587), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md`; `code/pipeline/hadith_text.py` and its test. Next, when the user says: the vowels stored apart, the app showing the print by default |
| 2026-12-23 | Word matching: one colour per matched phrase, "Grammar rule" replaces "Added in English" (tag `<grammar>`), matching several translations at once | `code/app/lib/src/words/` (`word_tags.dart`, `match_screen.dart`), `notes/note_text.dart`, `verse.dart`, `edits/label.dart`; `code/pipeline/word_tags.py`, `14_text.py` (word_match kind only), their tests; `code/docs/word-matching.md`; committed bd3e682; only the phone look is left, waiting for the phone (not held: no device) |
| 2026-12-23 | Rijal books (narrator biographies): research, then the import the user chooses | new `code/docs/rijal-sources.md`, `rijal-isnad-link-plan.md`; new `code/pipeline/r*_rijal_*.py` and their tests; `data/raw/rijal/`, `data/overrides/rijal_copies.csv`; later `data/text/rijal/` and a new app folder `code/app/lib/src/rijal/` |
| 2026-12-23 | Surah page and surah list (the user): a heading-only opening also shows the next paragraph; Meccan/Medinan, ayah counts and start pages removed everywhere; notes for the next phone check | `code/app/lib/src/surah_intro.dart`, `surah_list.dart`, `test/surah_intro_test.dart`, `code/docs/ui-list.md` |
