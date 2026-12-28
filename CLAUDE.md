# Quran & Hadith study app: rules for every session

Several Claude sessions work in this one folder, often at the same time, on
the `main` branch. These rules keep them from breaking each other's work.

## Layout

- `code/pipeline/`: Python build scripts (`01`..`10`, `h01`, `h02`,
  `app_bundle.py`), with tests in `code/pipeline/tests/`.
- `code/app/`: the Flutter app (`lib/src/`), with tests in `test/` and
  on-phone tests in `integration_test/`.
- `code/docs/`: decisions and source notes. `code/docs/active-work.md` is the
  shared work board.
- **Generated, not committed:** `output/` (databases, reports, APK) and
  `code/app/assets/` (written by `app_bundle.py`). Untouched downloads are
  in `data/raw/` (never committed); only `data/samples/`,
  `data/overrides/` and `data/text/` are tracked.
- **`data/text/` is the text** of the Quran translations and their notes:
  the database is copied from it by `14_text.py`. After running 08 or 13,
  run 14 before `app_bundle.py`. Never print or diff these files (excerpts:
  see below).
- **The plan** is a Claude Doc:
  https://claude.ai/artifact/SMfdZPEMfLQ9DvVSnbpQFj
- **The issue tracker** is a Claude Sheet that the user and the sessions add to:
  https://claude.ai/artifact/Nq7S2XiA62KcgYSceLu3xs. How to add or close an issue:
  `code/docs/issue-tracker.md`. It is the only place for open issues, app bugs and
  wanted features: other docs link to a row ("issue 12") and keep no list of their own.

## Source text and the console (always)

- Read `data/samples/`, code, and count-only reports freely. Start with
  counts: scripts that print counts, keys, Buckwalter and code points.
- **Excerpts of source text may be read** (the user, 2026-12-22), to judge a
  rule or check a result: fewer rounds of fixing cost less than the reading.
  The limits keep the token use small:
  - a script writes the excerpts to a UTF-8 file (scratchpad or
    `output/reports/`), and the file is read with the Read tool, never
    printed to the console;
  - at most 600 characters of source text per excerpt, 100 excerpts and
    30,000 characters per file, and 3 such files per task before reporting
    to the user;
  - never a whole file of `data/text/` or `data/raw/`, a whole work, entry or
    passage longer than these limits, unless the user asks for that one;
  - an excerpt is read, never copied into code, tests or docs (a test
    builds its own made-up text).
- Never print Arabic. The Windows console is cp1252. Write Arabic constants
  in code as `\u` escapes or `chr()`, never as literal Arabic.
- Run Python with the project venv, `.venv\Scripts\python.exe -I`. Install
  nothing without asking the user.

## Original texts: only the user changes them

The user's rule since 2026-12-16. It covers every source: Quran, hadith,
translations, notes, commentaries and dictionaries.

- **The words are never changed:** no word, letter, number or Arabic vowel mark
  is dropped, added, replaced or corrected in the copy we store. The one
  exception is the user's own correction, made to match the print.
- **Markup, HTML codes, punctuation and spacing: ask first.** They may change
  only after the user has seen what would change, with counts, and said yes.
  The changes approved so far are listed in `code/docs/reviewed-edits.md`.
- **`data/raw` never changes.**
- **Clean up only when showing it.** If something should not be seen, the app
  hides it. The stored text stays complete.
- **A likely misprint is listed for the user,** never fixed.
- **Corrections are made in the app,** for every text, as for the Quran
  translations (the user, 2026-12-23). No session corrects a text by hand.
  `apply_edits.py` lists each correction in its text's corrections list (the
  translations' list is `data/text/corrections.csv`). Any other difference from
  the import stops that text's check. The lists let corrections be sent back to
  the source projects: see `code/docs/text-corrections.md`.
- **Prove it:** an import script checks that its stored text equals the source's,
  apart from approved changes, and stops if it does not.

**Rebuilt from `data/text/` alone** (the user, 2026-12-21). This covers Quran commentaries (tafsir),
hadith commentaries and dictionaries, and since 2026-12-23 the hadith and their translations. It
does not cover the Quran's Arabic text or the Quran translations: the user deals with those
separately. For any new type of text, ask the user first.

- Links and markup are added in files in `data/text/`, version-controlled, never by changing the
  text.
- The database can be dropped and rebuilt from `data/text/` with no other processing: the
  database script only copies and checks, and it never matches or links.
- A script that decides links writes its answer into `data/text/` once. It never overwrites a
  different file without the user's yes.

## Before importing a book: five pages for the user

The user's rule since 2026-12-28, for every book: hadith collections, translations, commentaries and
dictionaries.

- **Before an import starts,** send the user links to 5 pages of the scan of the exact edition being
  imported: the print our copy is a typing of, with its publisher, year and editor. Import only after
  the user has looked at them and said yes.
- **Each link says what to check:** the volume and page, what is on it (a hadith number, a heading,
  the start or end of the text) and, where it matters, how the copy differs there.
- **Each link must open the page it names:** use pages whose place in the scan is known (the scan
  map's gap, checked against the scan's page labels, or a page read on the scan).

## Working alongside other sessions

1. **Claim before you edit.**
   - Read `code/docs/active-work.md`.
   - Add one line with your session's task, the files or area you will
     change, and the date.
   - Do not edit files that another active line claims. Ask the user, or
     the session that holds the claim, instead.
2. **Shared files** are touched by every feature:
   - `code/app/lib/src/app.dart`, `content.dart`, `settings.dart`;
   - `code/app/pubspec.yaml`;
   - `code/pipeline/app_bundle.py`, `common.py`, `arabic.py`;
   - `CLAUDE.md`.

   Claim them only for the few minutes of a small edit, run the check,
   commit at once, and release the claim.
3. **New features go in their own files,** for example
   `code/app/lib/src/study/`, so that they rarely collide with others.
4. **Git:**
   - Commit often, and only the files you changed: `git add <paths>`, never
     `git add -A` or `git add .`.
   - Never stash, reset, revert, check out or switch branches. Never
     rewrite or format another session's uncommitted file.
   - End commit messages with
     `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
   - **GitHub:** `main` is public at
     https://github.com/omer-iqbal/islamic-texts-app. Only `check.ps1 -Phone`
     pushes it, after every step passed and `push_guard.py` checked the
     commits. Never push by hand or force-push. Never change `user.email`:
     it is the user's GitHub private address, and the guard refuses any other.
5. **When you finish,** remove your line from `active-work.md`. Write
   decisions in `code/docs/` or the plan, so that the next session can find
   them without your conversation.

## Quality gate (definition of done)

Run this before every commit:

    powershell -NoProfile -ExecutionPolicy Bypass -File code\check.ps1

It runs the pipeline unit tests, the Dart format check (page width 120, set
in `analysis_options.yaml`), `flutter analyze` (must report no issues) and
the Flutter widget tests.

- **Docs-only commits skip the gate.** A commit that changes only
  `code/docs/` or other `.md` files needs no gate run: no step reads them.
- **Every step must pass.** The only exception is a failure that is entirely
  inside files claimed by another active session in `active-work.md`. Say
  so in your commit message, and do not touch those files.
- **New behaviour needs a test:** a unit test in `code/pipeline/tests/` or a
  widget test in `code/app/test/`. Fixing a bug means first adding a test
  that would have caught it.
- **Pipeline changes** must run the changed script(s) on the full data and
  then `app_bundle.py`. Compare the counts in the script's report with the
  previous run, and explain every change in the commit message.
- **App changes a reader can see** must also be checked on the phone:

      powershell -NoProfile -ExecutionPolicy Bypass -File code\check.ps1 -Phone

  This runs `integration_test/` on the phone, builds the release APK, copies
  it to `output/app/mushaf-study-prototype.apk` and installs it. Then look
  at the changed screens, using the phone rules below.
- **Never weaken a test or the gate** to make a change pass. If a test is
  wrong, say why in the commit message.

## The phone (Galaxy A16, adb serial RF8Y40N5P3X)

- **One session at a time.** Claim "phone" in `active-work.md` and release it
  when you are done.
- **Launching:** first press Home (`adb shell input keyevent 3`), then start
  the app with `am start -S -W -n
  com.omeriqbal.studyapp.mushaf_study/.MainActivity`.
- **Keep it awake:** the screen locks after 10 minutes without use. While you
  hold the phone, act on it at least every 5 minutes. If it locks, ask the
  user to unlock it.
- **Taps:**
  - Before any `adb` tap, check that the app is the foreground activity
    (`dumpsys activity activities`), that the screen is awake
    (`dumpsys power`: `mWakefulness=Awake`) and that it is not locked
    (`dumpsys window`: `isKeyguardShowing=false`). The
    `topResumedActivity` line disappears while the screen sleeps.
  - Never tap outside the app.
  - Never enter a PIN or password.
  - Don't take over the phone if the user may be using it.
- **If no device shows up,** ask the user to reconnect it. Don't retry in a
  loop.

## The user

- Ignore messages that are only a YubiKey one-time password (`cccccb...`).
- **Parked until the user raises them:**
  - the Lane review CSV;
  - the Yusuf Ali edition;
  - interface language;
  - page-turn smoothness;
  - licences and publisher permissions for every source. The user settles
    them before release: don't track them or remind the user.
- **The user installs tools,** Flutter and the Android SDK included.
