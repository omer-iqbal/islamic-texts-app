# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | P2 Hadith collections. **Now (the user, 2026-12-27): the hadith screens' fixes** (book and chapter lists of Muslim, Ibn Majah, Abu Dawud, al-Nasa'i and Bukhari; English matching for Ibn Majah, Abu Dawud and Tirmidhi 1524; Bukhari 7374; the isnad's colour; the metadata at the bottom of the hadith page), then the phone. P2 also holds the hadith commentary issues taken from the Quran commentaries session (84, 85; the user, 2026-12-27). **Then (the user, 2026-12-27): issues 78, 94, 101, 114, 115** (done: 41e7b7b, bd62dbb, f1d2a1c, 90a1596; phone-checked 2026-12-28), also in `data/text/scans/hadith/` (Tirmidhi's scan map) and `code/app/lib/src/hadith_index.dart` (chapters in the print's order). Open after that: Musnad Ahmad and Sunan al-Darimi (5262e02), pages.csv. **The Lane links on hadith words are stale until P3 reruns h02** (on hold until the user says). The key map `data/text/hadith-keys.csv` is committed: P6 can make hc_db check it with `hadith_keys.check_db` | `code/app/lib/src/hadith.dart`, `hadith_index.dart`, `hadith_chapter.dart`, `hadith_note.dart`, `hadith_shown.dart` and their tests; `code/pipeline/h01_hadith_import.py`, `hadith_*.py`, `scan_hadith.py` and their tests; `data/text/hadith/`, `data/text/hadith-keys.csv`, `data/text/scans/hadith/`; `code/docs/hadith-sources.md`; `data/raw/hadith/` (downloads) |
| 2026-12-25 | P3: hadith Lane and al-Nihaya links rerun on P2's new hadith words: **on hold until the user says the hadith work is finished** (the user, 2026-12-25). When resumed: add word-list rows for unvowelled HdvnA and wHdvnA (Form II, Had~ava): a trial run read 4,230 of them in Muslim's isnads as Form I. content.sqlite's hadith_morph and hadith_lane_* hold that trial run on the new words; data/text is unchanged | `data/text/dictionaries/lane/perseus/hadith-*.csv`, `data/text/dictionaries/nihaya/ilmiyya-1399/hadith.csv` and `roots.csv`, `data/overrides/hadith_word_list.csv` (on hold) |
| 2026-12-28 | Quran page and study: the Urdu Tazkirul Quran's page numbers are one too high (the user); correcting a page number in the app; then editing and verifying the hadith's Arabic (hadith files only after P2 agrees) | `code/pipeline/t06_tazkir_urdu_print_import.py`, `15_print_translations.py`, `translation_pages.py`, `t02_tafsir_db.py`, `14_text.py`, `apply_edits.py` and their tests; `data/text/tafsir/tazkirulquran-ur-goodword-2023/`, `data/text/quran-pages/`; `code/app/lib/src/edits/`, `notes/print_pages.dart`, `tafsir.dart` |
