# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-22 | P2 Hadith collections: the seven from Shamela 4's copies are done and were seen on the phone (4fb518d, f7e6c0e, b222874; phone check 2026-12-26, phone released). Open: issues 78, 94 and 101, then Musnad Ahmad and Sunan al-Darimi (prints, names and keys decided in 5262e02; base: Shamela 4's copy, the editor's notes kept apart), and pages.csv. **The Lane links on hadith words are stale until P3 reruns h02** (on hold until the user says). The key map `data/text/hadith-keys.csv` is committed: P6 can make hc_db check it with `hadith_keys.check_db`. **The app files are released** (hadith.dart, hadith_index.dart, the chapter page, hadith_note.dart, hadith_shown.dart): P2 claims them again if Ahmad's and al-Darimi's step needs them | `code/pipeline/h01_hadith_import.py`, `hadith_proof.py`, `hadith_marks.py`, `hadith_sources_check.py`, `hadith_vowel_check.py`, `hadith_text.py`, `hadith_db.py`, `hadith_copy.py` and their tests; `data/text/hadith/`, `data/text/hadith-keys.csv`; `code/docs/hadith-sources.md`; `data/raw/hadith/` (downloads) |
| 2026-12-25 | P3: hadith Lane and al-Nihaya links rerun on P2's new hadith words: **on hold until the user says the hadith work is finished** (the user, 2026-12-25). When resumed: add word-list rows for unvowelled HdvnA and wHdvnA (Form II, Had~ava): a trial run read 4,230 of them in Muslim's isnads as Form I. content.sqlite's hadith_morph and hadith_lane_* hold that trial run on the new words; data/text is unchanged | `data/text/dictionaries/lane/perseus/hadith-*.csv`, `data/text/dictionaries/nihaya/ilmiyya-1399/hadith.csv` and `roots.csv`, `data/overrides/hadith_word_list.csv` (on hold) |
| 2026-12-27 | Quran page view: no page number under the page, and room under the top bar | phone; `code/app/lib/src/mushaf.dart`, `page_view` files and their tests |
| 2026-12-27 | Quran page and ruku views: the tapped verse's colour without gaps, and gone on the way back | phone; `code/app/lib/src/mushaf.dart`, `code/app/lib/src/contextual/` and their tests |
| 2026-12-27 | Quran page and ruku views: the colour of a verse opened from search goes at the first touch | phone; `code/app/lib/src/mushaf.dart`, `code/app/lib/src/contextual/contextual_screen.dart` and their tests |



