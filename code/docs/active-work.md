# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | QUL tafsirs (Tazkirul Quran English and Urdu, Maariful Quran English): committed (d192bac, a6883e7); only the phone check is left, waiting for the phone | no files; "phone" once it is connected (not held now) |
| 2026-12-22 | Tafsir: import al-Bahr al-Muhit (Abu Hayyan), al-Qurtubi and al-Baghawi from Shamela (the user's word) | `data/overrides/tafsir_copies.csv`, new folders in `data/raw/tafsir/shamela4/`, `code/pipeline/t01_tafsir_import.py`, `tafsir_places.py`, `tafsir_editions.py`, `t02`/`t03_tafsir_*.py` + tests, `data/text/tafsir/` (new edition folders, `editions.csv`), `code/docs/tafsir-sources.md`; maybe `tafsir.dart`, `shamela_text.dart`; later phone |
| 2026-12-22 | Print scans: OCR test of archive.org candidates for all 13 prints (reports only) | new `code/pipeline/scan_align.py` + test, `output/scans/`, `code/docs/print-scans-plan.md` |
