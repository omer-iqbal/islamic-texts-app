# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | Phone check of the backup font, word lookup and Lisan word places (57d50d5, 60016da, 1c825ff, 7f6f892): waiting for the phone | `lisan.dart`, `lookup.dart` (fixes found on the phone); phone |
| 2026-12-22 | Audit of the project so far: report only, written as a Claude Doc; changes no code, data or docs | this board line only |
| 2026-12-22 | Tafsir: spot check of the passage cuts; Quran quotations in the four tafsirs found and linked | new `code/pipeline/t03_tafsir_quotes.py` + test, `code/pipeline/tafsir_places.py`, `t01`/`t02_tafsir_*.py` + tests, `data/text/tafsir/` (new quotes files; any cut fix only with the user's yes), `code/docs/tafsir-sources.md`; now `tafsir.dart`, `shamela_text.dart`, `verse.dart` (one line: pass the ayah opener), `test/tafsir_test.dart`, briefly `app_bundle.py`; phone after the Lisan check |
| 2026-12-22 | Hadith commentaries: import al-Zurqani on the Muwatta (`zurqani-muwatta:thaqafa-diniyya-1424`) | `data/text/hadith-commentary/`, `data/overrides/hadith_commentary_shortlist.csv`, `code/pipeline/hc_*.py` + tests, `code/docs/hadith-commentary-import-log.md`, `code/docs/hadith-commentaries.md`; `app_bundle.py` run only (no edit) |
| 2026-12-22 | Word matching and verification: a "Words" badge on the Verse screen, a Progress screen per translation | new `code/app/lib/src/words/progress.dart` + `test/words_progress_test.dart`; `edits/label.dart`, `edits/overlay.dart`; `settings.dart` (shared, one line); later phone (after the line above) |
