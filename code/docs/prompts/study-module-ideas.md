# Prompt: ideas for a study module

Paste everything below the line into a new session (high effort), with the
working directory set to `C:\Projects\islamic-texts-app`.

---

I'm building a personal app for studying the Quran and hadith in Arabic,
with Lane's Lexicon as the dictionary. I want ideas for a **study module**:
features that help me learn and retain what I read, not just look things
up. Give me ideas first. Make no code changes in this session.

## Read first

- `CLAUDE.md`, for the project rules (especially: never read raw source
  text, and never print Arabic).
- The plan: https://claude.ai/artifact/SMfdZPEMfLQ9DvVSnbpQFj.
- `code/docs/phase2-prototype-results.md`.
- `code/app/lib/src/`, to see the existing screens:
  - the Mushaf pages;
  - the verse screen;
  - the word screen, with Lane passages and cross-references;
  - the full Lane entry;
  - the hadith screens;
  - the settings.
- The data the app has, in `content.sqlite` and `lane.sqlite`. Learn their
  schemas from `code/pipeline/app_bundle.py` and the scripts, and count rows
  with scripts if you need numbers:
  - **Quran:** QAC morphology per word (root, lemma, part of speech,
    features);
  - Lane links from words to passages;
  - translations;
  - **Hadith (Bukhari and Muslim):** isnad and matn, narrators, and words
    linked to Lane;
  - page layout.

## What I want back

A document, `code/docs/study-module-ideas.md`, with:

1. **Use cases.** List who studies how, for example:
   - learning vocabulary by root;
   - memorising a surah;
   - reading a hadith with its grammar;
   - revising what was read last week;
   - preparing a lesson.

   Pick the ones that fit a single serious learner using this app on a
   phone.
2. **Ideas.** Aim for 10 to 15. For each idea give:
   - what it does;
   - which existing data and screens it builds on;
   - what new data or state it needs (for example, review history or
     notes);
   - effort, as S, M or L;
   - value to the learner;
   - the risks.

   Cover different kinds of idea:
   - spaced repetition built from words I tapped;
   - root families;
   - grammar drills taken from QAC features;
   - cross-text links (a Quran word in hadith, and the reverse);
   - notes and bookmarks;
   - reading plans;
   - progress views;
   - self-tests;
   - anything better you find.
3. **A recommended first slice:**
   - the 2 or 3 ideas that give the most value for the least work;
   - a sketch of their screens;
   - the data model, for example a separate `study.sqlite`, because
     `content.sqlite` is rebuilt by the pipeline;
   - how they fit the existing navigation.
4. **Open questions** for me to decide.

Keep it to what this data supports today. Mark any idea that needs new
sources. Then stop and wait for my choice.

## When I choose: implementation rules

These apply later, but design for them now.

- **New code goes in new files,** under `code/app/lib/src/study/`. Keep edits
  to shared files (`app.dart`, `content.dart`, `pubspec.yaml`) small, and
  claim them first in `code/docs/active-work.md`.
- **User data:**
  - Store it apart from the generated databases, so that a rebuild never
    erases it.
  - Version its schema.
  - Make it exportable.
- **Quality:** every change passes `code\check.ps1`, and visible changes
  pass `code\check.ps1 -Phone` (see `CLAUDE.md`). Every new feature comes
  with widget tests.
