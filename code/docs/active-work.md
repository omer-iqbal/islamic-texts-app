# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | QUL tafsirs (Tazkirul Quran English and Urdu, Maariful Quran English): committed (d192bac, a6883e7); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-23 | Tafsir: the two matching rules (the user's yes): repeated ayahs and spelling differences in the printed-ayah finder, al-Baghawi and Ibn Kathir re-cut; then the phone check of the surah page and the three new works | `code/pipeline/tafsir_places.py`, `t01_tafsir_import.py`, their tests, `data/text/tafsir/` (al-Baghawi and Ibn Kathir files, every `edition.json`), `code/docs/tafsir-sources.md`; "phone" once it is connected |
| 2026-12-22 | P3: Lane, Salmone and the hadith word links (step 1 committed in 3c0e383; now Lane and Salmone into data/text with their corrections lists) |
| 2026-12-23 | For P4 (Lisan): h02 changed hadith_morph in 3c0e383 (function words, 6 roots). Rerun d03, d05 and d04 after it. If d04 or app_bundle stops because Lisan's files no longer match, ask the user before rerunning d03 or d05: they need --replace (the user's yes) | no files: a note for P4, which removes it | `05_lane_import.py`, `06_salmone_import.py`, `07_lane_links.py`, `09_salmone_word_links.py`, `h02_hadith_lane.py`, `review/hadith_lane_reuse.py`, `lane_docs.py`, `data/overrides/hadith_word_list.csv` and the Lane/Salmone override files, their tests, `lane_html.dart`, `dictionary.dart`, `salmone.dart`, new `open_at.dart`; `content.dart`, `word.dart` and `settings.dart` for a few minutes (2026-12-23: Lane sense links, narrator note, dictionary order); new `data/text/dictionaries/` folders for Lane and Salmone (not Lisan's) |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page (app part committed in 1890943; phone check to come) | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith-print/` (the hadith print text), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md` |
| 2026-12-23 | Print scans step 2: write scans.csv for the matched prints (the user's yes) | new `code/pipeline/scan_map.py` + test; new `scans.csv` in `data/text/hadith-commentary/<book>/<edition>/` and `data/text/scans/hadith/<collection>/`; `code/docs/print-scans-plan.md` |
