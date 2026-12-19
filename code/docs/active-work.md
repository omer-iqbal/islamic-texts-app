# Active work

The shared work board for sessions working in this folder (see `CLAUDE.md`).

**Before you edit,** add one line: the date, the session's task, and the
files or area it will change. Add "phone" as an area while you use the
phone. **When you have committed,** remove your line.

Do not edit files that another line claims. Ask instead.

| Since | Session / task | Files or area claimed |
|---|---|---|
| 2026-12-19 | Hadith commentaries: one record per hadith (docs drop the split into pieces), link each comment to our hadith (no import) | `code/docs/` hadith-commentaries.md, schema-redesign.md, word-matching.md, reviewed-edits.md, markup-samples.md; `code/pipeline/hc_link.py` (new) and its test |
| 2026-12-19 | Lane + Salmone: huzuw (31:6) and kufuw, Hafs waw for Lane's hamza (session "h01 + baab index") | `code/pipeline/07_lane_links.py`, `code/pipeline/09_salmone_word_links.py`, `code/pipeline/h02_hadith_lane.py`, their tests, `code/docs/lane-linking-review.md`, `code/docs/salmone.md`; runs 07, 09, h02, app_bundle |
