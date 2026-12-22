# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | QUL tafsirs (Tazkirul Quran English and Urdu, Maariful Quran English): committed (d192bac, a6883e7); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-23 | Tafsir: Razi headings, the approximate-matching check and the surah page committed (2497d19, f6164b3, d4c6f83, 0c9fe3f, 0eddc90). Left: two matching rules waiting for the user's yes (al-Baghawi's refrains, spelling differences; tafsir-sources.md), and the phone check of the surah page and the three new works | on a yes: `code/pipeline/tafsir_places.py`, `t01_tafsir_import.py`, `data/text/tafsir/baghawi-tayba-1417/`, `ibnkathir-tayba-1420/`; "phone" once it is connected |
| 2026-12-22 | Print scans: OCR test of archive.org candidates for all 13 prints (reports only) | new `code/pipeline/scan_align.py` + test, `output/scans/`, `code/docs/print-scans-plan.md` |
| 2026-12-22 | P3: Lane, Salmone and the hadith word links (step 1 committed in 3c0e383; now Lane and Salmone into data/text with their corrections lists) |
| 2026-12-23 | For P4 (Lisan): h02 changed hadith_morph in 3c0e383 (function words, 6 roots). Rerun d03, d05 and d04 after it. If d04 or app_bundle stops because Lisan's files no longer match, ask the user before rerunning d03 or d05: they need --replace (the user's yes) | no files: a note for P4, which removes it | `05_lane_import.py`, `06_salmone_import.py`, `07_lane_links.py`, `09_salmone_word_links.py`, `h02_hadith_lane.py`, `review/hadith_lane_reuse.py`, `lane_docs.py`, `data/overrides/hadith_word_list.csv` and the Lane/Salmone override files, their tests, `lane_html.dart`; new `data/text/dictionaries/` folders for Lane and Salmone (not Lisan's) |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page | `code/pipeline/h01_hadith_import.py`, new `hadith_proof.py`, `data/text/hadith-print/` (the hadith print text), `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `data/text/hadith-keys.csv` (the key map, **committed**: P6 can make hc_db check it with `hadith_keys.check_db`), their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md`; **`code/app/lib/src/content.dart` for a few minutes (2026-12-23, the hadith header's number)** |
