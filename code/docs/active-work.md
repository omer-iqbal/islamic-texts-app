# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | QUL tafsirs (Tazkirul Quran English and Urdu, Maariful Quran English): committed (d192bac, a6883e7); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-22 | Tafsir: al-Bahr al-Muhit, al-Qurtubi and al-Baghawi imported and committed (fcdb5ba, 924dce6, 35ca48f); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-22 | Print scans: OCR test of archive.org candidates for all 13 prints (reports only) | new `code/pipeline/scan_align.py` + test, `output/scans/`, `code/docs/print-scans-plan.md` |
| 2026-12-22 | P3: Lane, Salmone and the hadith word links (step 1: hadith function words) | `05_lane_import.py`, `06_salmone_import.py`, `07_lane_links.py`, `09_salmone_word_links.py`, `h02_hadith_lane.py`, `review/hadith_lane_reuse.py`, `lane_docs.py`, `data/overrides/hadith_word_list.csv` and the Lane/Salmone override files, their tests, `lane_html.dart`; new `data/text/dictionaries/` folders for Lane and Salmone (not Lisan's) |
| 2026-12-22 | P2 Hadith collections (audit H1, H4, H10, M5, M19, M20, L15): key map, h01 text proof, Muslim numbers, English placement, chapter page | `code/pipeline/h01_hadith_import.py`, `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, new hadith key map in `data/text/hadith/`, their tests; `code/app/lib/src/hadith_index.dart`, `hadith.dart`, new hadith chapter page; `code/docs/hadith-sources.md` |
