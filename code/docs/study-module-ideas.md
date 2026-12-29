# Study module: ideas and the study-plan design

Design of record, copied on 2026-12-12 from the Claude Doc where it was
discussed: https://claude.ai/artifact/C6ev3seqaTDkBiz6xTkyfd (comments and
their answers are there). Step 1, the Quran plan, is built; see "Built".

## Study plans (decided 2026-12-12)

A study plan is the app's equivalent of an Anki deck. You can have several at once, each with its own content, pace, review queue and progress.

### Handover (2026-12-15): where study plans stand

Built and checked on the phone (Galaxy A16, 2026-12-15): these plan options, each plan's own mushaf, view and translations, ruku-by-ruku reading, Stop here, re-plan, rating changes from the day-by-day list, reading logs, and Home tiles. The details are in "Revisions decided 2026-12-13" and "Daily sections" below, and in the code under `code/app/lib/src/study/`.

Open, for a later session:
- **Ayah as a study unit** (the user's list; not built). Today a scheduled plan rates its day's passage, and a log works by page or ruku.
- **Short IndoPak pages:** layout line numbers count 15 a page, so the first day after IndoPak pages 1, 2 or 610 is measured a little long (p. 2-5 shows "4.5 pages"). Fix: count lines from `indopak_line` (real lines a page) when building the layout.
- **The schema redesign** (`schema-redesign.md`) replaces the tables `study/layout.dart` reads: `word.page/line`, `indopak_word`, `indopak_juz`, `ayah.ruku/juz`. It must keep `test/study_cut_scenarios_test.dart` passing on the real database. That test covers 604 and 610 pages, the Ramadan juz and paras (7 IndoPak paras start at a different ayah), and strict 2-page days.
- **On the phone (2026-12-15):** the plan "Quran 2027" (from al-An'am, seen on 2026-12-12) was no longer listed. Archived plans are hidden, and the user had made a new "Quran" plan and a reading log on 2026-12-13. Nothing was found that would delete a plan; ask the user before assuming a bug.

### What a plan holds

| Part | Now | Later |
| --- | --- | --- |
| **Content (scope)** | All of the Quran from any start point; a whole hadith collection (e.g. all of Bukhari) | Chosen surahs; chosen books (kitab) of a collection; other texts (duas, poetry) |
| **Unit** | Quran: a daily section of about N pages. Hadith: one hadith. |  |
| **Pace** | Quran: finish in N days, or N pages a day. Hadith: N a day. |  |
| **Division** (Quran) | Strict pages, or aligned to ruku | Divisions by scholars (Yusuf Ali, Islahi): **needs new sources** |
| **Division** (hadith) | Strict count, or aligned to chapter (bab) ends |  |
| **Review rules** | Done / Easy / Hard (below) |  |

Scope is stored as a list of ranges (pages, or hadith keys in order), so chosen surahs and books later are only a new picker on the same data.

### Revisions decided 2026-12-13

From the user's review after a day of use. These replace the matching parts of the sections below.

- **Two kinds of plan:**
  - **Scheduled:** a scope cut into days, read in order (as built).
  - **Free-form log:** no schedule. You read any page or ruku and mark it read; the plan logs what was read on which day. A unit read before says so ("read 2 times, last 2026-12-01"), and can be logged again. The plan shows its coverage: which pages or rukus have been read, and how often.
- **Each plan keeps its own reading settings,** copied from the app's settings when it is created and changed only in the plan:
  - the mushaf (Madinah or IndoPak);
  - the view (page, or the contextual ruku view);
  - the text (Arabic only, or with chosen translations);
  - the study and rating unit (page, ruku or ayah);
  - for scheduled plans, how days are cut (follow the text, or strictly even by pages).

  Changing the app's settings, or another plan's, never changes a plan. For example: a Ramadan plan for qiraat practice, Arabic only, strict page by page, in 30 days; and a year-long plan in the ruku view with chosen Urdu translations. The contextual-view and IndoPak sessions provide entry points that take these settings as arguments.
- **The study unit:** page, ruku or ayah, chosen when the plan is created. Page and ruku are recommended for larger daily reading, ayah for very small daily reading (less than a page or a ruku a day). With the ruku unit, reading uses the contextual ruku view.
- **Days are a queue.** Day N is the Nth passage read. Reading day 10's passage on day 2 makes it day 2, and the rest move up. Read days show the date they were read; days ahead are projected from today.
- **A future start date** is allowed. Nothing is due before it.
- **Missed days:** the plan asks what to do:
  - catch up;
  - keep the end date and raise the daily amount;
  - keep the daily amount and move the end date;
  - give a new end date or daily amount.

  Only the unread part is re-cut; what was read never changes.
- **Strict plans and the mushaf:** a strictly even plan is cut by one mushaf's pages. If the plan's mushaf changes, the app asks whether to re-cut the unread part by the new mushaf's pages.
- **Ratings:**
  - "Hard ayah" and its note are removed. Notes on ayahs become their own feature, for any ayah, in or out of a plan (later; not part of plans).
  - The rating buttons stay on the passage's last page.
  - "Stop here" counts what was read so far; the rest stays for the next sitting.
  - A rating can be changed later from the day-by-day list.
- **Home:**
  - One tile at the top for each plan with reading today ("Al-An'am 21-35", later "Bukhari 102-121").
  - A "+" on the Study plans heading starts a new plan.

**Built so far (2026-12-13):** the new cut (below); days as a queue; a future start date; Hard ayah removed; study.sqlite v2 with each plan's `mode` (schedule or log) and `settings` (JSON: mushaf, view, translations, unit; `plan_settings.dart`), and a `read_log` table; free-form log plans (`log_screen.dart`: read a page and log it from the bar under it, or log a page or ruku read elsewhere; coverage; history by day; take an entry back). Re-plan (`replan` in store.dart, `recutUnread` in quran_sections.dart): when behind, the plan screen offers it, and the menu always does. The choices are to keep the end date, keep the daily amount, set a new end date or set a new daily amount. Each stretch of unread text gets days in proportion to its length and is cut again by the plan's rules. Open detours keep their edges. The plan's pace JSON gets `rebase` (date, lines read by then, days), and progress is measured from that day. Changing a rating: in the day-by-day list, a read day shows its rating, and its menu changes the rating or marks it "Not read yet". Only the first rating can be corrected; once the passage has come back as a review and been rated again, it can't (`canCorrect`). A correction recomputes the review from the day the passage was read and replaces the first entry in the log. "Not read yet" puts the passage back in the queue and removes its rating. Home (`home_section.dart`): the Study plans heading comes first on Home. It opens the plans and has a "+" for a new plan. Under it, each plan with reading or reviews today gets a tile that opens the plan. Stop here (`stopAt`): on any page of an unread passage before its last, the bar offers "Stop here". The part read, up to the last ayah ending on that page, becomes a read section rated now. The rest becomes an unread section of its own: it stays in today's reading and comes first tomorrow, and the plan has one more day. For a plan's mushaf (IndoPak, from code/docs/indopak-mushaf.md): the plan needs a QuranLayout built from `indopak_line`/`indopak_word` instead of the Madinah tables. No IndoPak page ends inside an ayah, so strict plans work unchanged. Pages 1-2 have 7 lines and p. 610 has 10. Ramadan plans must use `indopak_juz`: seven paras start at a different ayah (3:92, 5:83, 9:94, 15:2, 27:60, 29:45, 36:22). Pages passed to MushafScreen are pages of the edition in use. For the contextual view, `openContextual(..., translations:)` takes a list: null means the app's setting, [] means Arabic only. Translation ids are `translation.id`, listed by `ContextSource.of(content).translations()`. How a plan reads (`reading_settings.dart`): set in the new-plan form, and changed later only from that plan's menu ("How you read…"). The choices are mushaf pages, Arabic only, or ruku by ruku in the contextual view, with the plan's own translations (none chosen means Arabic only); new plans copy the app's translations. A ruku-by-ruku plan opens its passage at its first ruku (`StudyEnv.openUnit`, `contextualOpener` in entry.dart). The rating bar sits under each ruku, rating waits for the ruku with the passage's last ayah, and Stop here splits after the ruku on screen. `contextualOpener` passes the plan's translations to `openContextual(translations:)` (238481c). Each plan has its own mushaf, Madinah or IndoPak, chosen when it is made; the default is the app's choice. It can't be changed later, because the plan's days are cut on that mushaf's pages. `QuranLayout.load(mushaf:)` reads IndoPak pages from `indopak_word` (joined on `qul_id`) and its paras from `indopak_juz`. `StudyEnv.forMushaf` gives a plan's screens an env with that layout and a mushaf opener for that edition; changes and listeners stay shared. Known approximation: IndoPak pages 1, 2 and 610 are short, but line numbers still count 15 a page, so the first ayah after a short page looks a few lines longer when days are sized. The item "re-cut a strict plan if the mushaf changes" no longer applies, since a plan's mushaf never changes.

### Daily sections: following the text (revised 2026-12-13)

When you create a Quran plan, the app cuts its scope into daily sections once and stores them. Two ways to cut:

- **Follow the text** (the default): the cut is the best over the whole plan, not day by day. It weighs each day's length against the target, how far the plan drifts from its schedule, and where each day ends: a surah end costs nothing, a ruku end a little, a plain ayah end more, and ending inside a surah shorter than 1.5 days' reading costs the most, so that it is read on one day. Days stay within half to one and a half times the target where the text allows. Code: `cutSections` in `code/app/lib/src/study/quran_sections.dart`, weights in `CutWeights`.
- **Strictly even**: every day ends at a page end (no Madinah page ends inside an ayah), as near the schedule as the pages allow.
- **Ramadan from the 1st:** a fixed plan of a juz a day (`juzSections`). Started later, the whole Quran is cut into the days left.

The scenarios in `code/app/test/study_cut_scenarios_test.dart`, on the real Madinah layout (556 rukus):

| Plan | Days | End with a surah | With a ruku | Plain ayah end | Short surahs split | Day length (target) |
| --- | --- | --- | --- | --- | --- | --- |
| 2 pages a day | 302 | 78 | 224 | 0 | 0 | 15-45 lines (30) |
| 300 days from al-An'am | 300 | 78 | 221 | 1 | 0 | 16-45 lines (30) |
| Ramadan, started on the 5th | 26 | 25 | 1 | 0 | 0 | 202-464 lines (348) |
| al-Baqarah in 3 days | 3 | 1 | 2 | 0 | 0 | 237-247 lines (242) |
| 1 year | 365 | 84 | 281 | 0 | 0 | 13-37 lines (25) |
| 2 years | 730 | 102 | 414 | 214 | 0 | 7-18 lines (12) |
| Strictly even, 2 pages a day | 302 | 27 | 38 | 237 | 14 | 23-37 lines (30) |

The old rule (the nearest ruku end within 8 lines) split 11 short surahs in the 300-day plan from al-An'am, among them al-Mulk, and ended 37 days on a plain ayah. In the 2-year plan a day (12 lines) is shorter than most rukus, so many days end on a plain ayah; every day still ends on an ayah end. Cutting a plan takes about 30 ms on the PC.

Hadith plans can follow the text the same way, with book and chapter ends in place of surah and ruku ends: chapters hold 2-4.5 hadith on average.

Changing the pace later re-cuts only the sections you have not read yet.

### Where to start, and detours

A detour happens inside the main plan, never as a second plan. It works like opening a card in Anki and grading it: what you study out of order becomes part of the plan.

- **Start anywhere:** a new plan asks where to start (a surah, page or ayah). For example "all of the Quran from al-An'am": the sections run from al-An'am to the end, then wrap round to al-Fatiha. The days count from that start.
- **Study now:** a friend says "let's study al-Hajj together". In the plan you choose "Study now" and pick al-Hajj (or a page range). The plan re-cuts its sections at al-Hajj's first and last ayah, which are always ruku edges.
- **Many detours:** a plan can hold any number of detours at once (al-Hajj with a friend, al-Kahf on Fridays, a surah for a talk). Today shows the newest open detour first, then the older ones, then the main plan, all within your daily pace. The plan screen lists the open detours; you can reorder them, or end one early, and its unread sections simply wait for the main plan to reach them.
- **Coming back:** when a detour is read, it closes, and Today moves on to the next open detour or back to where the main plan was.
- **Nothing is read twice:** detour sections are rated like any others and count as read. When the main plan (or another detour) reaches them, it skips them. Overlapping detours share the sections they have in common.
- **Pace and end date:** detours read sections of the same plan, so the number left falls as usual and the end date does not move.
- **Rate from anywhere:** reading a page outside the plan (from the surah list or a search), the page menu can still rate it Done, Easy or Hard. It then counts in the plan exactly as a detour does.
- **Pause:** a whole plan can still be paused (travel, illness): nothing is due, and the end date moves out by the days paused.

### Rating: Done, Easy, Hard

After reading a section or a hadith, you rate it:

- **Done:** it never comes back in this plan. Another plan that includes it shows it again.
- **Easy:** it comes back after a long interval.
- **Hard:** it comes back soon. Each further Hard keeps it close; each Easy pushes it further out.

**Hard on one ayah.** While reading, a long press on an ayah marks it Hard, with an optional note on why. The ayah never comes back alone: its whole ruku returns, with the hard ayah highlighted, so you meet it in context again. A section rated Hard as a whole returns whole.

**Intervals are set per plan, like Anki options.** Each plan has its own list of intervals for Hard and for Easy (for example Hard 3, 7, 14 days, then monthly; Easy 1 month, 3 months, 1 year). Each further rating moves one step along its list. The review log keeps every rating, so changing a plan's intervals later re-dates its items without losing history. FSRS stays possible later as another rule.

### A plan's day

Each plan's Today shows:

1. **New:** today's section or today's hadith.
2. **Reviews:** Easy and Hard items now due, Hard first.
3. **Progress:** read so far, days ahead or behind, the end date this pace gives.

Home lists the active plans with their counts. A plan can be paused; a paused plan neither shows nor falls behind.

### Reading without vowels

From your comment on i'rab: a switch on the Verse, Word and Hadith screens hides the vowel marks, for reading practice; a tap on a word shows them again. The Mushaf pages cannot do this, because each page's font draws the vowels into the glyphs.

## Your translations

**Newer plan (2026-12-16, waiting for the user's review):** `reviewed-edits.md` takes this section further and
replaces the CSV: the corrected text is kept in `data/text/`, and is the only text the app ships.

Your translations are content for the app, not private study data. They travel back through the pipeline and ship in the app like any other source. The English hadith translations in the app now are "private build only", so in a public build yours are the only English that can ship.

### On the Hadith screen

- **Both shown:** your translation first, marked as yours, then the published author's.
- **Written as you study:** an editor under the hadith, also reachable from review mode.
- **Status of each translation:** draft, complete, or needs review ("not satisfied"). Filters list the hadith in each status, so unfinished ones are easy to find and study again.
- **Corrections** to a published translation use the same path, as overlays that never change the original (plan 3.5).

### Back into the app

1. **On the phone,** translations are saved in their own file, `edits.sqlite`, apart from `study.sqlite`, so the two can be exported and backed up separately.
2. **Export:** a button writes them to the phone's Downloads folder. A small PC script pulls the file with adb and writes `data/overrides/hadith_translation_omer.csv`, which Git tracks.
3. **Pipeline:** a new step imports that CSV as a translation of its own (for example `en.omer`, licence: your own work) into `hadith_translation_text`, and `app_bundle.py` ships it.
4. **In the app,** the bundled copy is shown. A newer local edit still wins until the next export, so nothing you type is hidden by an older build.

Verse translations and corrections can use the same path later; hadith comes first.

## Vocabulary plan (later; capture now)

The vocabulary plan waits until it is designed well. One cheap piece starts now: an **"Unfamiliar" mark** on the Word screen, set while you read. Words collect from step 1 onward, so the vocabulary plan has real material when it comes.

Requirements from your comments:

- **A word is learned through its uses,** never as a bare word and meaning.
- **Order of contexts:**
  1. exactly the same word form;
  2. the same lemma;
  3. the same root with a similar meaning;
  4. the same root with other meanings.
- **"Similar meaning" from Lane:** occurrences linked to the same Lane passage count as similar; other passages of the root count as other meanings. The links exist for Quran words (`lane_word_link`) and hadith words (`hadith_analysis_link`).
- **How many:** 10 at first (5 Quran, 5 hadith), "Show all" for more, capped at about 50 if the phone or the pipeline needs it.
- **Other texts later** (duas, poetry): the index is built over any text with word keys, not only the Quran and hadith.
- **Filters** by text (Quran, Bukhari, Muslim, Duas...) can wait for v2.
- **Known-word tracking:** a status per lemma (new, learning, known), set on the Word screen while you read, as you asked. The "Unfamiliar" mark is its first step.

Cancelled: frequency-first word lists (too basic; perhaps for a public release, your decision then).

## Getting started

Five steps. Each ends in something you use on the phone the same day. Step 1 carries the foundation every later step uses; steps 4 and 5 can come at any time.

| Step | What you get | Builds | Effort | Needs first |
| --- | --- | --- | --- | --- |
| 1. Quran plan | A 300-day (or N pages a day) Quran plan with ruku-aligned sections, Today on Home, Done/Easy/Hard with reviews, progress, backup export, the "Unfamiliar" word mark | `study.sqlite` with migrations; section cutter and scheduler (pure Dart, unit-tested); plan, Today and review screens; a rating bar on the Mushaf | M-L | Decided (2026-12-12) |
| 2. Hadith plan | A Bukhari (or any collection) plan, N a day, aligned to chapter ends if you like, hadith review mode | A hadith scope and cutter on step 1's engine; review mode on the Hadith screen | M | Step 1 |
| 3. Your translations | Your translation beside the author's, with status filters, flowing back into the app on each build | `edits.sqlite`; editor and status on the Hadith screen; export; PC script to `data/overrides/`; a pipeline import step; `app_bundle.py` | M, plus S-M pipeline | Open question 5; best after step 2 |
| 4. Reading without vowels | The switch on the Verse, Word and Hadith screens | Strip vowel marks at display time | S | Nothing |
| 5. Vocabulary plan | Words learned from their uses | A design pass first, then a context index in the pipeline | L | Words marked "Unfamiliar" from step 1 |

### Step 1 in detail

1. **Store:** `study/store.dart` opens `study.sqlite` and runs numbered migrations; a test per migration.
2. **Section cutter:** reads each ayah's last page and line from `content.sqlite` (no pipeline change), cuts the scope into daily sections (strict or ruku-aligned), and is unit-tested against the counts above (300 sections, 88% on a ruku end).
3. **Scheduler:** Done/Easy/Hard to the next date, by the plan's own intervals for Easy and Hard; pure Dart, unit-tested.
4. **Screens:** a new-plan form (scope, where to start, pace, division, intervals); pause and resume; "Study now" for a detour; rating a page read outside the plan; the plan screen (today, reviews, progress); a Today card on Home with each active plan.
5. **Reading:** today's section opens the Mushaf at its first page; the header shows where it ends ("to 2:219"); after its last page a bar offers Done, Easy and Hard. A long press on an ayah marks it Hard, with a note; its ruku comes back with that ayah highlighted.
6. **Word screen:** the "Unfamiliar" mark.
7. **Backup:** export `study.sqlite` to Downloads, and import it back.
8. **Checks:** the quality gate, widget tests for the new screens, and the phone check.

Shared files touched briefly, each claimed on the work board: `app.dart` (open the store), `home.dart` (Today card), `mushaf.dart` (header and rating bar), `word.dart` (mark), and `pubspec.yaml` only if you allow the `fsrs` package.

#### Built (2026-12-12)

Step 1 is built: code in `code/app/lib/src/study/`, tests in `code/app/test/study_*_test.dart`, and checked on the phone.

- Built as planned:
  - the store and its migrations (v1), the cutter and the scheduler;
  - the new-plan form and the plan screen; pause, resume and archive;
  - several detours at once (newest first, move one up, end one);
  - rating a passage read outside the plan;
  - the Unfamiliar flag;
  - backup to Downloads, and restore through the system file picker.
- Changed from the plan:
  - Home has a "Study plans" tile, and the list there shows each plan's day. There is no Today card on Home yet.
  - The rating bar sat under the mushaf from the first page and said where the reading ends. It took a tenth of the page's height, so since 2026-12-27 nothing stands under the page (`reading_bar.dart`, `bar_button.dart`):
    - the top bar ends with where the reading ends ("to 130"), which opens a menu: the passage, Stop here, How you read…;
    - on the passage's last page the bar at the foot of the app has a **Done** button; a long press lists Easy, Hard and Done (the user's choice). Home, Search and Settings keep their places under the finger;
    - a reading log has a **Log** button there on every page, and its history in the top bar.
  - How a plan reads (page or ruku, Madinah or IndoPak, translations) can be changed at any time (2026-12-27): from "How you read" on the plan's page, or from the menu while reading, which opens the same place anew. A new mushaf keeps each day's verses; a plan cut strictly by pages is asked whether to cut what is left on the new pages. A log that has pages in it keeps its mushaf, since page 128 is another page in the other one.
  - Hard on one ayah is "Hard ayah..." in that bar, instead of a long press. It lists the passage's ayahs on the page and asks for an optional note.
- Rules added:
  - When a day's section is exactly one ruku, rating it on the first read keeps a ruku review that a hard ayah has already scheduled.
  - A backup never replaces a file. It takes the next free name (`study-<date>-2.sqlite`).
  - Restore saves the current data to Downloads first, and refuses a file from a newer app.
  - Read on (added at the user's request, as Anki's "study more"): once today's reading is done, the plan screen offers the next section. Rating it opens the one after, until you go back without rating. Reading ahead makes the plan days ahead and ends it sooner; tomorrow's share is not made smaller.
  - Daily progress (added at the user's request, 2026-12-30; `daily_progress.dart`, `report_screen.dart`), from the plan's screen: a chart and a table of the pages reviewed by the end of each day, split into done, easy and difficult. Each ayah counts once, under its latest rating by that day, so pages easy or difficult can go down when they are rated done, and the three always add up to the total. Pages are lines of the plan's mushaf, 15 to a page. The table has the days with a rating, the chart every day. It is worked out from the review log, so it goes back to the plan's first rating. A free-form log has no ratings and no report.
  - The whole plan, day by day (added at the user's request, to check a plan): every section with its day, date, ayahs and pages. Read sections show the day they were read; the rest are laid out at the plan's pace from today, detours first. Tapping any row reads that section, and rating it marks that section read.
  - Today's share is fixed at the start of the day: reading another day's section early, or rating a passage read elsewhere, leaves today's share to read. (Before, any reading of a day's worth of lines ended the day.)
  - The rating buttons appear only on the passage's last page. Before, they showed from the first page and rated the whole passage, so rating after one page of a 2⅓-page day ended the day (the user's first day, al-An'am 1–20, p. 128–130).
- Page labels use each ayah's real first page from `content.sqlite`.
- Phone checks no longer erase your data: `check.ps1` runs the on-phone tests with `--no-uninstall`. Before this, every phone check wiped `study.sqlite`.
- The system file picker (`MainActivity.kt`, channel `mushaf_study/files`) is plain Android code, not a package. The only package added is `sqflite_common_ffi`, for tests only, approved by the user.

## Data model

Two files of yours on the phone, both apart from the generated databases, which a rebuild replaces:

| File | Holds | Leaves the phone as |
| --- | --- | --- |
| `study.sqlite` | Plans, daily sections, review items and log, marks, notes | A backup file (later: sync, plan Phase 4) |
| `edits.sqlite` | Your translations and corrections | A CSV in `data/overrides/`, imported by the pipeline into the app |

Both files are versioned: `PRAGMA user_version` plus numbered migrations run at open, each tested from the previous schema with data in it. An older app on a newer file refuses to open it and offers the backup. Rows carry a UUID `id`, `updated_at`, a `deleted` flag and `device_id`, ready for sync. Targets are stable text keys (`2:255`, `page:51`, `2:203-2:219`, `bukhari:52`), never row numbers of the generated databases.

### study.sqlite

```sql
meta(key TEXT PRIMARY KEY, value TEXT)            -- device_id, created_at

plan(id TEXT PRIMARY KEY, name TEXT,
     kind TEXT,                                   -- quran | hadith
     scope TEXT,                                  -- JSON list of ranges and the start point
     pace_kind TEXT, pace_value REAL,             -- days | per_day
     division TEXT, tolerance INTEGER,            -- strict | ruku | chapter; lines or hadith
     -- detours: in the detour table below
     rule TEXT,                                   -- JSON: interval lists for Easy and Hard, per plan
     start_date TEXT, status TEXT,                -- active | paused | archived; pauses move the end date
     created_at, updated_at, deleted, device_id)

section(id TEXT PRIMARY KEY, plan_id TEXT, seq INTEGER,
        first_key TEXT, last_key TEXT,            -- 2:203 .. 2:219, or bukhari:50 .. bukhari:53
        first_page INTEGER, last_page INTEGER, size INTEGER,   -- lines, or hadith
        planned_on TEXT, read_on TEXT,            -- local dates
        updated_at, deleted, device_id,
        UNIQUE (plan_id, seq))

item(id TEXT PRIMARY KEY, plan_id TEXT,
     target_key TEXT,                             -- a section, a ruku, a hadith; focus = hard ayahs
     state TEXT,                                  -- new | review | done
     due TEXT, interval_days REAL, stability REAL, difficulty REAL,
     reps INTEGER, last_rating TEXT, focus TEXT,
     created_at, updated_at, deleted, device_id,
     UNIQUE (plan_id, target_key))

review_log(id TEXT PRIMARY KEY, item_id TEXT, plan_id TEXT,
           reviewed_at TEXT, rating TEXT,         -- done | easy | hard
           interval_days REAL, duration_ms INTEGER, device_id)

mark(id TEXT PRIMARY KEY, target_key TEXT,
     mark TEXT,                                   -- unfamiliar | bookmark | tag:<name>
     created_at, updated_at, deleted, device_id, UNIQUE (target_key, mark))

note(id TEXT PRIMARY KEY, target_key TEXT, quote TEXT, body TEXT,   -- Markdown
     tags TEXT, created_at, updated_at, deleted, device_id)

detour(id TEXT PRIMARY KEY, plan_id TEXT,
       first_key TEXT, last_key TEXT,             -- 22:1 .. 22:78
       label TEXT,                                -- "al-Hajj with a friend"
       ord INTEGER,                               -- order in Today; newest first by default
       status TEXT,                               -- open | read | ended
       created_at, updated_at, deleted, device_id)
```

Items belong to a plan, so Done in one plan does not hide the same hadith in another. The review log is append-only, so a card's schedule can be recomputed after a change of rule.

### edits.sqlite

```sql
user_translation(id TEXT PRIMARY KEY,
                 target_key TEXT,                 -- bukhari:52 (later 2:255)
                 language TEXT, body TEXT,
                 status TEXT,                     -- draft | complete | needs_review
                 exported_at TEXT,                -- last export that carried this text
                 created_at, updated_at, deleted, device_id)
```

Corrections to published translations get a table of the same shape when they are built.

## Open questions

Decided 2026-12-12:

| Question | Decision |
| --- | --- |
| Review rule | Intervals for Easy and Hard set per plan, like Anki options |
| Done on a first read | Yes: a section that reads well can be Done at once |
| What you rate in a Quran plan | The day's section; a hard ayah brings back its whole ruku with the ayah highlighted |
| Your first plan | Chosen when you create it: any start point |
| Detours | Inside the main plan ("Study now"), never a second plan; many can be open at once; read sections are skipped later |
| Google Sheet history | Not imported: start fresh |

Still open: issue 45 in the tracker (`code/docs/issue-tracker.md`).

## Recommendation

The first recommendation (2026-12-11), kept for reference; the study-plan design above replaces it. It started with three pieces that replace your Anki and Google Sheet routine:

1. A reading plan with a page log and a "difficult" flag.
2. One review queue for hadith, with your own translation shown as the standard.
3. A "this word elsewhere" concordance, with word cards that show a different context at each review.

All your data lives in a new `study.sqlite`, apart from the generated databases. Counts below come from `output/content/content.sqlite` and `code/app/assets/bundle.json` as of 2026-12-11.

## What the app already has

The data already supports every idea below. The one gap that needs pipeline work is a reverse index from a word to the hadith that use it.

| Area | Data | Count | Shown today on |
| --- | --- | --- | --- |
| Quran text | ayahs, words with page and line | 6,236 ayahs; 77,432 words on 604 pages | Mushaf, Verse |
| Morphology (QAC) | segments with POS, lemma, root, features | 128,219 segments; 4,832 lemmas; 1,642 roots | Word |
| Lemma frequency | stem occurrences per lemma | 1,994 lemmas occur once; 1,407 occur 2-4 times; 924 occur 5-19 times; 507 occur 20+ times | (not shown) |
| Root families | lemmas per root | 2.8 on average, 22 at most | (not shown) |
| Lane | entries, passages, "see ..." references | 5,315 entries; 48,100 passages; 26,997 references | Word, Dictionary |
| Word to Lane | stem to its own passage | 49,420 links (91.6% of stems reach their own passage) | Word |
| Translations | Quran | 6 (Pickthall, Sahih Intl, Wahiduddin, Yusuf Ali; 2 Urdu) | Verse |
| Hadith | 7 collections | 34,870 hadith: Bukhari 7,380, Muslim 6,355, Nasa'i 5,757, Abu Dawud 5,274, Ibn Majah 4,341, Tirmidhi 3,937, Muwatta 1,826 | Collection, Hadith |
| Isnad and matn | words marked isnad or matn | 92% of hadith split; 1.47M matn words, 0.78M isnad words | Hadith (isnad lighter) |
| Hadith words | analysis per word, Lane links | 98% of 2.39M stems have a lemma; 1.70M words reach a Lane passage | Word |
| Hadith English | one translation per collection | 7, all "private build only" by licence | Hadith |
| Narrators | name mentions in the isnad | 201,583 mentions, 14,686 spellings; not shipped to the app, no biographies | (not shown) |
| Numbering | reference schemes | sunnah.com, in-book, print volume/page, print number, Abd al-Baqi | Hadith |

What is missing for study:

- **No reverse index.** The app goes from a hadith word to its analysis, but it cannot list the hadith that use a lemma. A lemma-to-hadith index has about 1.46M (lemma, hadith) pairs, or 1.05M without isnad words. It is a pipeline addition and needs no new source.
- **The lemma keys differ.** 96.5% of hadith stems analysed from Quran forms use QAC lemma keys; only 31% of stems analysed by farahidi do (1.19M stems come from each route). Matching on the Arabic lemma, 3,015 of the Quran's 4,817 lemmas occur in hadith, with a median of 13 hadith each. Cross-text links must join on a normalised Arabic lemma plus root.
- **Almost no user state.** The app stores only the last page, the theme and the two text sizes. Notes are designed (plan 3.4, 3.5) but not built.

## Use cases

### Your routine today, and what the app should do instead

| You do today | What is clunky | In the app |
| --- | --- | --- |
| **Reading goal.** 2 Quran pages a day, to finish in a year. You study the translation and unfamiliar words, note difficult pages, and log progress in a Google Sheet. | Logging is manual and separate from reading. Difficult pages live in a separate note. Nothing tells you whether you are ahead or behind. | A **reading plan**: you set "2 pages a day" or "finish by a date" and the app works out today's pages. A tick on the page logs it. A flag marks it difficult, and flagged pages come back for revision on a schedule. The Sheet becomes a progress screen plus a CSV export. |
| **Hadith in Anki.** You rate Hard, Good or Easy; your rules bring a card back in days, months, years or never. You add your own translation and notes and tag those cards. Weekly counts go in the Sheet. | Cards are copies of the text, cut off from the words, Lane and the numbering schemes. Your translation stays in Anki. Counts are typed by hand. | A **hadith review queue** whose card *is* the hadith screen: Arabic first, English and your notes on reveal, every word tappable. Rating buttons follow your rules, plus "Retire". **Your translation** is saved on the hadith, shown first, credited to you, and filterable. Weekly counts come from the review log. |
| **Difficult words as Anki cards.** | A bare word, or one sentence, is too little context. | **Words are learned through their uses.** "Elsewhere" on the Word screen lists every Quran verse and hadith with the same lemma or root. "Learn" makes a card keyed on the lemma; each review shows it in a *different* verse or hadith, preferring ones you have read. |
| **Hifz** with Anki and Tarteel; you study the translation and words of the surahs you memorise, out of order. | Testing in Tarteel is fine. Pre-study of a surah's vocabulary is manual. | A **surah vocabulary pack**: the lemmas of a surah or page range that you have not learned yet, in order of first use, added to your word cards in one tap. Memorisation testing stays in Tarteel. |

### How others study, and which fit you

You already read grammar and Lane fluently, so the useful methods are about vocabulary in context, reading volume and retention, not drills.

| Who studies how | Method | Fits a serious learner on a phone? |
| --- | --- | --- |
| Anki users | Spaced repetition. Anki's FSRS scheduler predicts recall and aims at a retention you choose, such as 90%. | **Yes.** The engine for hadith, words and difficult pages. |
| Quranic Arabic courses | **Vocabulary by root**: learn a root, then its family of forms. | **Yes.** Lane is ordered by root; 2.8 lemmas per root on average. |
| Frequency courses ("80% of Quran words") | Learn the most frequent words first. | **Partly.** Useful as a view of how much of a page you know. |
| LingQ and reading apps | **Known-word tracking**: each word is new, learning or known; every text shows its share of unknown words. | **Yes.** Per lemma: which words on today's pages are new to you. |
| Sentence-mining learners (Refold, Clozemaster) | Cards made from real sentences met while reading, often as cloze cards. | **Yes.** Every verse and hadith is a ready sentence with word analysis. |
| Hifz schools | **Sabaq / sabqi / manzil**: the new lesson, recent revision, old revision in a cycle. | **Yes,** as a pattern for revising what you read. |
| Readers using Readwise | **Resurfacing** highlights and notes from past reading. | **Yes.** "Last week" and "random notes" views. |
| Students of a shaykh | Reading a hadith with its grammar (i'rab) and a commentary. | **Partly.** The Word screen gives the analysis; commentaries need new sources (parked). |
| Teachers and khatibs | **Preparing a lesson**: collect verses, hadith and dictionary passages on a theme, then export. | **Partly.** Useful if you teach. |
| Students of rijal | Studying narrators and chains. | **Needs a new source** (narrator biographies). |
| Matn memorisers (Forty Nawawi, Umdat al-Ahkam) | Memorise a fixed list of hadith. | **Needs a list** (small; you could build it as a collection). |

Sources: [FSRS for Dart (pub.dev)](https://pub.dev/packages/fsrs), [LingQ statuses](https://lingq-support.groovehq.com/help/can-you-explain-a-lingqs-status), [sabaq, sabqi and manzil](https://www.quransheikh.com/quran-hifz-revision-schedule/). The other rows are well-known practice and were not looked up.

## Ideas

Effort: **S** is up to one working session, **M** is 2-4 sessions, **L** is more, or needs pipeline work and a phone check of several screens. Value is to you, judged from your routine above.

| # | Idea | Effort | Value | New source? |
| --- | --- | --- | --- | --- |
| 1 | Study store: notes, marks, backup | M | High (all others need it) | No |
| 2 | Reading plan and daily log | S-M | High | No |
| 3 | One review engine (FSRS) | M | High | No |
| 4 | Hadith review deck | M | High | No |
| 5 | Your translation as the standard | M | High | No |
| 6 | "Elsewhere": lemma and root concordance | M-L | Very high | No (pipeline index) |
| 7 | Word cards with rotating context | M | Very high | No |
| 8 | Root family view | S-M | Medium-high | No |
| 9 | Known words and page coverage | M | Medium-high | No |
| 10 | Surah or page vocabulary pack | S (after 9) | Medium | No |
| 11 | Self-tests: cloze and meaning | M | Medium | No |
| 12 | Progress views and CSV export | S-M | Medium-high | No |
| 13 | "Last week" revision and resurfacing | S | Medium | No |
| 14 | Quran quotations in hadith, both ways | M-L | Medium-high | No (pipeline script) |
| 15 | Collections for lesson preparation | M | Medium | No |
| - | Narrator study, commentaries, Arabic lexicons | L | - | **Yes** (parked or later) |

### Idea 1. Study store: notes, marks and backup

- **Does:** keeps all your data in `study.sqlite`: notes on a verse, word, page, hadith or Lane passage (Markdown, any language, plan 3.4); marks ("difficult", "bookmark", free tags); a backup that exports the file to the phone's share sheet and imports it back.
- **Builds on:** the stable keys the app already uses (`2:255`, `2:255:3`, page numbers, `bukhari:1`) and the notes design in plan 3.4 and 3.5.
- **New state:** `note`, `mark`, `meta`.
- **Effort:** M. **Value:** everything else stands on it.
- **Risks:** key stability across rebuilds (store the sunnah.com number as a fallback; Lane passages need a source key, not `dict_segment.id`). Until sync (Phase 4) the phone holds the only copy, hence the backup.

### Idea 2. Reading plan and daily log

- **Does:** you set a goal ("Quran, 2 pages a day from page 1", "finish by 2027-12-11", "Bukhari, 50 hadith a week"); the app shows today's target and whether you are ahead or behind. A tick in the Mushaf header logs the page; a flag marks it difficult, with an optional note. Hadith are logged the same way.
- **Builds on:** Mushaf and Hadith screens, `ayah.page`, hadith order (`seq`, `book_no`), the existing `last_page`.
- **New state:** `plan`, `read_log`; marks from idea 1.
- **Effort:** S-M. **Value:** high; it replaces the Sheet for reading.
- **Risks:** an automatic "read" would log pages you only passed through, so an explicit tick is safer. Plans that run behind should show the new finish date, not a lost streak.

### Idea 3. One review engine (FSRS)

- **Does:** one scheduler for every kind of card (hadith, lemma, difficult page, verse). Ratings Again, Hard, Good, Easy, plus **Retire** (never again). You choose a target retention, or your own fixed rules. A Today screen shows what is due per kind.
- **Builds on:** nothing on screen; a pure-Dart scheduler with unit tests.
- **New state:** `card`, `review_log`.
- **Effort:** M. **Value:** high; the core of ideas 4 and 7 and of revising difficult pages.
- **Risks:** the `fsrs` package is a new dependency that needs your OK (writing our own is about 200 lines plus tests). A backlog after a break needs a daily cap and "spread over N days".

### Idea 4. Hadith review deck

- **Does:** you add a hadith, a chapter or a book to the deck. The review card is the Hadith screen in review mode: matn first, isnad folded, English and your note hidden until "Show". You rate it and swipe to the next due card. Optionally, your Anki deck's history is imported.
- **Builds on:** Hadith screen, `hadith_ref` (to match Anki cards by sunnah.com number), isnad/matn marks, Word screen.
- **New state:** `card` of kind `hadith`, `review_log`, a one-off Anki import map.
- **Effort:** M, plus S for the Anki import. **Value:** high; your main daily routine.
- **Risks:** the import needs your export and a reliable number on each card. 8% of hadith have no isnad/matn split. Long hadith need scrolling during review.

### Idea 5. Your translation becomes the standard

- **Does:** "My translation" and "My note" editors on the Hadith (and Verse) screen. Your translation is shown first, marked as yours, with the published one a tap away. A mark makes "all hadith with my translation" one filter, and a review list of its own.
- **Builds on:** plan 3.5, the `user_translation` overlay; source text is never overwritten.
- **New state:** `user_text`. Later exported to `data/overrides/` so a rebuild and a fresh install carry it.
- **Effort:** M. **Value:** high. Every English hadith translation is licensed "private build only"; your own is the one a public release could ship without asking anyone.
- **Risks:** long typing on a phone is slow (the Windows build is better for it). Exporting to Git puts your translations in the repository.

### Idea 6. "Elsewhere": lemma and root concordance

- **Does:** "Elsewhere (N)" on the Word screen lists every occurrence of the word's lemma: first in the Quran (verse key, the verse with the word highlighted), then in hadith grouped by collection, Bukhari and Muslim first. A switch widens it to the whole root. Filters: matn only, a collection, "hadith I have read", "in my deck". A line opens the verse or hadith at that word.
- **Builds on:** `morph.lemma_bw` and `word_root` (Quran), `hadith_morph` (hadith), the Word, Verse and Hadith screens.
- **New state:** none of yours. A **pipeline** table in `hadith.sqlite` maps a lemma (normalised Arabic + root) to hadith keys and word positions: about 1.0-1.5M pairs, an estimated 5-10 MB. Plus an index on `morph(lemma_bw)`.
- **Effort:** M-L (pipeline, `app_bundle.py`, one screen). **Value:** very high; exactly your words use case, and the first link between the Quran and hadith.
- **Risks:** hadith analyses are machine-made, so some lines will be wrong (show each analysis's source). The lemma keys differ between analysers, so join on the normalised Arabic lemma and measure the match. Very frequent lemmas ("qala") have tens of thousands of lines, so the list must page and filter. The APK grows.

### Idea 7. Word cards with rotating context

- **Does:** "Learn" makes a card for the **lemma**, not the word form. The front shows one verse or hadith with the word highlighted, a different one each review, preferring texts you have read or have in a deck. The back shows the Lane passage linked to that occurrence, the root's other passages, and your own gloss. You can pin a context you like.
- **Builds on:** idea 6's index, `lane_word_link` and `hadith_analysis_link`, Lane "see ..." references, the Word screen.
- **New state:** `card` of kind `lemma`; `review_log.context_key`; `note` for your gloss.
- **Effort:** M (after 3 and 6). **Value:** very high; it fixes the "not enough context" problem.
- **Risks:** one lemma can have several senses (your gloss can name the sense; a card per sense later). A context from a wrong machine analysis: prefer Quran and Quran-form hadith analyses.

### Idea 8. Root family view

- **Does:** a Root screen, from the Word and Dictionary screens: every lemma of the root in the Quran with counts and verb forms, then lemmas found only in hadith. Each carries its Lane headword passage and your status. A lemma opens "Elsewhere".
- **Builds on:** `morph`, `lemma`, `root`, `dict_entry`, `dict_segment` headwords, `lane_word_link`.
- **New state:** none, or lemma status from idea 9.
- **Effort:** S-M. **Value:** medium-high; the classical way to learn, and Lane is ordered by root.
- **Risks:** disputed roots (show both, labelled); hadith-only lemmas are machine-analysed.

### Idea 9. Known words and page coverage

- **Does:** each lemma is new, learning, known or ignored (names, particles). The Verse and Hadith screens tint lemmas you have not learned; the Mushaf header shows "known: 94% of this page". A bulk start: "mark every lemma that occurs 20+ times as known", or "every lemma of surahs 1 and 78-114".
- **Builds on:** `morph` with `word.page`, `hadith_morph`, lemma frequency.
- **New state:** `lemma_status`.
- **Effort:** M. **Value:** medium-high; it tells you what to pre-study and shows real progress.
- **Risks:** setting up 4,832 lemmas is tedious without the bulk start. Tinting the Mushaf page touches the glyph spans and page-turn performance, so tint only the Verse and Hadith screens.

### Idea 10. Surah or page vocabulary pack

- **Does:** for a surah, a page range or today's plan pages, lists the lemmas you have not learned, in order of first use, with their Quran counts. "Add all to cards" is one tap: the pre-study for hifz and for the reading plan.
- **Builds on:** ideas 7 and 9, `morph`, `word.page`.
- **New state:** none beyond idea 9.
- **Effort:** S once 9 exists. **Value:** medium; it covers your hifz use case without touching Tarteel.
- **Risks:** few.

### Idea 11. Self-tests: cloze and meaning

- **Does:** test modes on your cards. **Cloze:** a verse or hadith with one of your learning words hidden; recall it, then reveal. **Meaning:** the word in context; recall the gloss. **Root:** which root and which verb form.
- **Builds on:** ideas 3 and 7, QAC `features` (verb forms).
- **New state:** card variants, or `review_log.mode`.
- **Effort:** M. **Value:** medium; recognition in context (idea 7) does most of the work, cloze adds active recall.
- **Risks:** it can feel like drill. Keep it optional.

### Idea 12. Progress views and CSV export

- **Does:** week by week: pages read, hadith read, hadith reviewed, new cards, words learning and known. The share of Quran words you know, weighted by frequency. A calendar strip of study days. CSV export if you still want the Sheet.
- **Builds on:** `read_log`, `review_log`, `lemma_status`.
- **New state:** none (computed).
- **Effort:** S-M. **Value:** medium-high; it replaces the Sheet.
- **Risks:** charts need a package or hand-drawn painting; simple bars in `CustomPaint` are enough.

### Idea 13. "Last week" revision and resurfacing

- **Does:** the last 7 days' pages and hadith, flagged and noted items first; re-read them or rate them for review. Each day also brings back one random old note or translation of yours.
- **Builds on:** `read_log`, `mark`, `note`.
- **New state:** none.
- **Effort:** S. **Value:** medium; the sabqi step for reading.
- **Risks:** overlaps the review queue; it could be a filter on the Today screen instead.

### Idea 14. Quran quotations in hadith, both ways

- **Does:** the Verse screen shows "Quoted in 12 hadith" and lists them; the Hadith screen highlights quoted verses and links to them.
- **Builds on:** Quran and hadith words; plan 9.2 step 7 (planned, not built).
- **New state:** none of yours. A pipeline script finds quotations by matching word sequences; the table goes to `hadith.sqlite`.
- **Effort:** M-L. **Value:** medium-high.
- **Risks:** short quotations (2-3 words) match by chance, so it needs a minimum length and a review list. Variant readings in hadith.

### Idea 15. Collections for lesson preparation

- **Does:** named, ordered lists of verses, hadith, Lane passages and notes ("Patience", "Friday khutbah"), exported as Markdown with the Arabic, the translation and your notes.
- **Builds on:** idea 1, all content screens.
- **New state:** `collection`, `collection_item`.
- **Effort:** M. **Value:** medium; high if you teach, and how you would build a "Forty hadith" list yourself.
- **Risks:** export of licensed translations; keep exports personal.

### Ideas that need new sources (not in any slice now)

- **Narrator study:** the names are extracted (201,583 mentions) but not shipped; biographies and grading need a rijal source.
- **Commentaries and Arabic lexicons:** parked, as in the plan.
- **Hadith grading** (sahih, hasan, da'if) per hadith: none of the current sources is checked for this.
