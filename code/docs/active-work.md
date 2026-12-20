# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-21 | Lisan: key lisan-al-arab:dar-sadir-1414, the 17 missing pages from the Shia typing, a record of the copies for the app | `code/pipeline/d01_lisan_import.py`, its test, `code/docs/arabic-dictionary-sources.md`, the keys table in `code/docs/reviewed-edits.md` |
| 2026-12-21 | Hadith commentaries: Fath al-Bari into data/text and the database (key fath-al-bari:salafiyya-1380), import log | `code/pipeline/hc_import.py`, new `hc_db.py`, their tests, `data/text/hadith-commentary/`, `data/overrides/hadith_commentary_shortlist.csv`, `code/docs/hadith-commentaries.md`, new `code/docs/hadith-commentary-import-log.md` |
| 2026-12-21 | Tafsir: surah intro key S:intro; edition.json (sources, checks) for the app | `code/pipeline/t01_tafsir_import.py`, `t02_tafsir_db.py`, `tafsir_places.py`, their tests, `data/text/tafsir/`, `code/docs/tafsir-sources.md` |
