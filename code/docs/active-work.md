# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | QUL tafsirs (Tazkirul Quran English and Urdu, Maariful Quran English): committed (d192bac, a6883e7); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-23 | Tafsir: matching rules committed (31f505f, 5b7bde4, 061757d, eb46d8f); only the phone check of the surah page and the three new works is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-22 | P3: Lane, Salmone and the hadith word links (all six steps committed: 3c0e383, f27ed11, 7eceda6, d784619, 5d357c1, fd4d49c, afd7b9d). Left: the phone check of 5d357c1, waiting for the phone |
| 2026-12-23 | For P4 (Lisan): h02 changed hadith_morph in 3c0e383 (function words, 6 roots) and fd4d49c (narrators' names). Rerun d03, d05 and d04 after it. If d04 or app_bundle stops because Lisan's files no longer match, ask the user before rerunning d03 or d05: they need --replace (the user's yes) | no files: a note for P4, which removes it | `05_lane_import.py`, `06_salmone_import.py`, `07_lane_links.py`, `09_salmone_word_links.py`, `h02_hadith_lane.py`, `review/hadith_lane_reuse.py`, `lane_docs.py`, `data/overrides/hadith_word_list.csv` and the Lane/Salmone override files, their tests, `lane_html.dart`, `dictionary.dart`, `salmone.dart`, new `open_at.dart`; new `data/text/dictionaries/` folders for Lane and Salmone (not Lisan's) |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (committed: 1890943 app, 27f1647 h01 1.13; links rebuilt by P3 in 2848a91; the phone check of the chapter page and Muslim's number waits for the phone, not held: no device) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith-print/` (the hadith print text), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md` |
| 2026-12-23 | Word matching: one colour per matched phrase, "Grammar rule" replaces "Added in English" (tag `<grammar>`), matching several translations at once | `code/app/lib/src/words/` (`word_tags.dart`, `match_screen.dart`), `notes/note_text.dart`, `verse.dart`, `edits/label.dart`; `code/pipeline/word_tags.py`, `14_text.py` (word_match kind only), their tests; `code/docs/word-matching.md`; committed bd3e682; only the phone look is left, waiting for the phone (not held: no device) |
