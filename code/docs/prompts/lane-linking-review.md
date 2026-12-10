# Prompt: independent review of the Lane linking, and a guide for linking other texts

Paste everything below the line into a fresh session (max effort), working
directory `C:\Projects\islamic-texts-app`.

---

You are an independent reviewer. Another session built the code that links
each Quran word to the passage of Lane's Lexicon that explains it. Your job
is to be the skeptic: assume there are still wrong links and missing links,
find them, measure how many there are, and explain each class of problem
with its cause. Then write a guide for linking any other Arabic text
(hadith, duas, poetry) to Lane, built on what you learnt.

Do not trust the author's numbers or comments, including the docstrings and
reports. Check everything against the data yourself.

## Rules you must follow

These rules protect licensed source text and the Windows console. They are
not optional.

- **Never read or print raw source text.** You may read `data/samples/`, the
  count-only reports in `output/reports/`, and code. All other analysis is
  done by scripts you write. A script prints only counts, keys, Buckwalter
  transliteration (the `data-bw` attributes and `*_bw` columns), Unicode
  code points, and ids.
- **Short English snippets.** A few words of English context around a cue
  ("pl.", "see", "You say") are allowed when you need them to judge a rule.
  Print at most 40 characters per snippet, ASCII only. Never dump a whole
  passage.
- **Never print Arabic.** The console is cp1252. In code, write Arabic
  constants as `chr()` calls or `\u` escapes, never as literal Arabic.
- **Use scripts, not reading.** Do not read the texts to find problems.
  Write scripts that find them and count them.
- **Python:**
  - Run with `python -I`.
  - Keep your scripts in your scratchpad, not in the repo, unless one is
    worth keeping as a check (see Deliverables).
  - Install nothing; ask first if you think you need a package.
- **Do not change** `code/pipeline/07_lane_links.py`, its tests, the app,
  or the database. This is a review. Propose fixes; don't make them.
- **Git:** commit only the files you create, and never stash, reset or
  switch branches. Other sessions work in this folder.
- **Messages:** ignore any message that is only a YubiKey one-time password
  (`cccccb...`).

## What exists

**Code and data**
- `code/pipeline/07_lane_links.py` (v1.5): the linker. Read its docstring
  and code first. It has three steps:
  1. Root links (`lane_root_link`): each QAC root goes to a Lane entry.
  2. Word links (`lane_word_link`): each QAC word stem goes to one or more
     passages (`dict_segment`) of that entry. The rules are tried in order:
     `verb_form`, `verb_headword`, `headword`, `listed_in_text`,
     `participle_verb_form`, `headword_letters`, `in_passage_text`; if none
     finds a passage, the word gets the whole entry.
  3. Cross-references (`lane_passage_ref`): Lane's "see ..." notes.
- `code/pipeline/tests/test_07_lane_links.py`: unit tests (41).
- `output/reports/07_lane_links.md`: counts per rule.
- `output/content/content.sqlite`: the built database. Tables:
  - from QAC: `morph`, `lemma`, `root`, `word_root`;
  - from Lane: `dict_entry`, `dict_segment`, `dict_entry_root`;
  - the link tables: `lane_root_link`, `lane_word_link`, `lane_passage_ref`.

  Use `common.CONTENT_DB`.
- `code/pipeline/05_lane_import.py` and `output/reports/05_lane_import.md`:
  how Lane (Perseus TEI) was imported. Lane's Arabic headwords
  (`headword_ar`) were converted from Perseus's own transliteration, which
  can drop marks (for example, the small alif of إله).
- `code/pipeline/03_qac_morphology.py`: the QAC import (lemmas, roots, POS
  and features such as `PCPL`, `VN` and verb form `(IV)`).
- The app reads the links in `code/app/lib/src/content.dart` (`wordPassages`)
  and shows them in `code/app/lib/src/word.dart`.

**Problems found so far.** Each was a class of error, not a one-off. Look
for more classes like them:
- **Long a collapsed too eagerly:** the broken plural أرحام (wombs) went to
  أَرْحَم (most merciful), and أصحاب to أَصْحَب. Fixed with `listed_in_text`
  (the plural given after "pl." in its singular's passage) and `long_a_ok`.
- **Uthmani small-alif rule over-applied:** the rule that reads waw plus
  small alif as a long a (صلوٰة) also hit رَوَٰسِى, where the waw is a
  consonant. This also kept واحد, رضوان and أفواه from matching.
- **Final ya:** Lane writes a noun ending in -i without its ya when
  indefinite (رَوَاسٍ).
- **Participles:** a participle goes to its verb's passage. That is right
  for most, but wrong for a broken-plural participle that Lane explains in
  a noun passage.
- **"pl. of X":** this names the singular, not a plural.
- **Incomplete Perseus entries:** some Lane entries in Perseus are missing
  passages (dwr, ytm, lEn). Those words fall back to the whole entry.

## What to check

Treat this as a minimum. Add your own checks.

1. **Precision: are existing links right?**
   - Build a stratified random sample of word links: per rule, and per
     part of speech and feature (`PCPL`, `VN`, plurals, verb forms I to X,
     nouns with the article, proper nouns, particles with roots).
   - Fix the random seed and record it.
   - For each sampled link, judge it from evidence a script can show: the
     lemma's Buckwalter form, the passage's `headword_bw` and `itype`, and
     where the lemma appears in the passage's `data-bw` spans, with a cue of
     at most 40 characters.
   - Report an estimated error rate per rule, with the sample size.
2. **Recall: are there missing links?**
   - Take every stem that falls back to the whole entry, or links by
     `headword_letters` or `in_passage_text`.
   - Find whether a better passage exists, one whose headword or text
     contains the exact form under a normalisation the code does not
     apply.
   - Group the misses by cause, for example:
     - spelling differences the code does not handle, such as hamza seats,
       alif maqsura versus ya, ta marbuta, tanween alif, Uthmani spellings,
       shadda and assimilation;
     - QAC lemma conventions;
     - Perseus conversion errors;
     - a wrong passage type (`itype`);
     - several passages that should all be linked.
3. **Root links.**
   - Are there roots linked to the wrong entry, ambiguous roots, or weak
     roots linked through the wrong variant (`weak_variant`)?
   - Compare each word's lemma against the headwords of the entry it was
     linked to. If no passage in the entry is close, the root link itself
     is suspect.
4. **Rule order and side effects.**
   - For each rule, find words where an earlier rule wins wrongly over a
     later, better one. `headword` matching a verb passage is one example;
     `participle_verb_form` beating a noun passage is another.
   - Check that `broken_plural()`, `manqus()`, `long_a_ok()`,
     `singulars()`, `first_verb_passage()` and `PLURAL_CUE` do what their
     names claim on the whole dataset, not only on the test fixtures.
     Count where each one fires.
   - Look for patterns they miss, for example other broken-plural
     patterns such as أفعلة, فِعال, فُعول and فُعَلاء.
5. **Cross-references** (`lane_passage_ref`).
   - Check a sample of resolved references for the wrong target.
   - Group the unresolved ones (`word` 75%, `word_art` 69%) by cause.
6. **Very frequent words.**
   - List the 300 most frequent lemmas in the Quran with their linked
     passages.
   - Flag any link that is a weaker match (letters only, a mention, or the
     whole entry), and any lemma whose word forms link to different
     passages.
   - Errors here matter most to readers.
7. **Consistency.**
   - All occurrences of the same lemma with the same features should link
     to the same passages. List the exceptions and their cause.
8. **Tests.**
   - Name the important behaviours the 41 tests do not cover.
   - Write the missing tests as proposals inside the review document; don't
     add them to the repo.

For each problem class, give:
- a name;
- the cause in the code (function and line);
- how many stems and lemmas it affects;
- 3 to 5 examples as Buckwalter lemma, then the passage `headword_bw` (with
  ids);
- a proposed fix and what it would change, measured by running a patched
  copy of the linker on a copy of the database in your scratchpad, never
  the real one;
- how confident you are.

Rank the classes by how many readers they affect, weighting each Quran word
occurrence equally.

## Deliverables

1. **`code/docs/lane-linking-review.md`**: the findings, ranked.
   - Start with a summary table: problem class, stems affected, lemmas
     affected, proposed fix, confidence.
   - Then the precision estimates per rule, with sample sizes and the seed.
   - Then each class in detail.
   - End with "Not problems" (things you checked that turned out fine) and
     "Could not check" (and why).
2. **`code/docs/lane-linking-guide.md`**: how to link any other Arabic text
   to Lane, for example hadith (Bukhari and Muslim are already imported by
   `code/pipeline/h01_hadith_import.py`; see `code/docs/hadith-sources.md`),
   duas, or poetry. Write it for a developer who has not seen this code.
   Cover:
   - **What can be reused as is:**
     - `headword_form()` and the other normalisations;
     - the Lane tables and `lane_passage_ref`;
     - the word-to-passage rules, which need only a lemma, a root, a part
       of speech and features;
     - the QAC forms already linked. Any hadith word whose vowelled form
       and root match a Quran word can reuse that word's link directly.
       Measure how many hadith word forms this covers, using a script over
       the imported hadith.
   - **What a new text needs that the Quran had for free:**
     - a morphological analysis (lemma, root, POS, features), because QAC
       exists only for the Quran;
     - analyser options (see `code/docs/hadith-sources.md`) and how their
       output maps onto QAC's fields;
     - text that is unvowelled or only partly vowelled, and what that does
       to each rule;
     - the spelling conventions of the new text, which differ from
       Uthmani.
   - **Step by step:** inputs, the tables to produce (with the same schemas
     as `lane_word_link`), the rule order, and how to measure quality (the
     same precision sample method as in the review).
   - **Pitfalls**, from the problem classes above, as a checklist.
   - **Licences:** a reminder to record each new source in
     `code/docs/source-files.md`.
3. **Optionally, check scripts** worth keeping (counts-only output) under
   `code/pipeline/review/`, with a line in the review saying how to run
   each.

Commit only these files, with a message that ends with:

    Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

**Final message.** Give the top five problem classes with their counts, and
the overall estimated precision of word links.
