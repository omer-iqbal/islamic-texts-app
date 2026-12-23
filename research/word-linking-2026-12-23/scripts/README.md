# Word-to-dictionary linking research scripts (2026-12-22, round 2 on 2026-12-23)

The research scripts, by round. Research only: no pipeline script or the app reads them (fixes 2 and 4-5 were
later written into the pipeline: `twin_roots.py` with h02 1.13, and d05 1.1). Run from the repo root with the
project venv: `.venv\Scripts\python.exe -I <script> ...`. They import `code/pipeline` modules (`word_forms`,
`analyser_vote`, `d05_lisan_words`, ...) and each other: put the round's scripts in one folder with those of the
rounds before it (a later round's file replaces an earlier one of the same name). Round 1's files are in `round1/`:

- `eval_lookup.py`: the app's lookup today (A), loaders for the bundled DBs.
- `local1.py`: the first local method (80-word test): lexicon, name forms.
- `l2core.py`: shared code of the second method (C): mark-order fix, vowel compatibility,
  candidate readings from the hadith word index + farahidi + CAMeL + Qalsadi, registry of words, scoring.
- `l2build.py`: corpus statistics (sampled tokens, readings per form, EM prior, name stats) -> pickle.
- `l2test.py`: picks passages, writes judge files (excerpts, size-limited) and the key file.
- `l2judge_instructions.txt`: judging rules (OK / ROOT / WRONG).
- `l2score.py`, `l2cats.py`: scores A vs C from judge files; buckets C's errors by cause.
- `speed.py`, `order.py`, `ambiguity.py`, `score.py`, `pilot.py`: earlier checks (counts only).

`round1/`: the scripts as they were for round 1. `round2/`: the round-2 versions (they replace the files above
of the same name), plus:
- `r2rules.py`: the small-word table, letter names, names (narrator counts + corpus + cues), the word before.
- `r2analyse.py`: reads a passage (four passes); the Lisan entry fallback; how C is shown.
- `r2names.py`: narrator name counts from the hadith tags -> pickle.
- `r2dev.py`, `r2devcats.py`, `r2devreg.py`, `r2look.py`, `r2why.py`, `r2raw.py`, `r2selftest.py`: dev checks
  on the round-1 passages, traces, small-word self-test (all print Buckwalter only).
- `r2cmp.py`, `r2rejudge.py`: compare two runs of the same passages and carry the verdicts over to the words
  that did not change.
- `l2judge_instructions_r2.txt`: the round-2 judging rules.

Round 2 run: `l2build.py OUT.pkl 400000 10` (2-4 minutes on 10 workers), `r2names.py`, then
`l2test.py STATS.pkl NAMES.pkl OUTDIR 20261224`. The frozen test set is seed 777001.

Outputs (pickles, judge files) are not copied: they hold text-derived data and rebuild in minutes.

`round3/` (2026-12-23, the second-link check; replaces the files above of the same name):
- `l2test.py`: with an extra `--links` argument, also writes l2links.jsonl: per word, C's reading and the hadith
  analyses that give it (as the app would reach the dictionaries).
- `eval_lookup.py`: `LOOKUP_ASSETS` may point at a frozen copy of the app's databases.
- `r3link.py LINKS KEY JUDGE OUTDIR`: for the right words, the place each dictionary opens (Lane, Salmone,
  Lisan); headword comparisons by letters and by vowels; the word inside the Lane paragraph. Counts only, plus a
  Buckwalter table.
- `r3lisan_excerpts.py`, `r3dict_excerpts.py`, `r3lane_excerpts.py`: the three excerpt files (size-limited).

`round4/` (2026-12-23, second-link fixes 1-3 tried in research). They read a frozen copy of the app's databases
plus `dict_pipeline.sqlite`, a row-by-row copy of the dictionary tables of `output/content/content.sqlite`
(dict_segment with headword_bw, dict_entry, salmone_*, lane_root_link, hadith_lane_root_link, lisan_record,
lisan_root_link, root, dict_entry_root):
- `r4feat.py`: verb form, participle and verbal-noun features from a lemma's pattern (for C's lemmas, which have
  none); `check(db)` compares them with QAC.
- `r4fix1.py ROWS LINKS DICT OUTDIR`: fix 1, words with no hadith analysis linked with 07, 09 and d05's rules.
  Its `Dicts` class (the dictionaries, linking a word under a root) is used by the later scripts.
- `r4fix1_excerpts.py`: the two excerpt files for fix 1.
- `r4fix2.py ROWS FIX1ROWS DICT OUTDIR`: fix 2, w/y twin roots, on the sample; `Decider` holds the rule.
- `r4fix2_all.py HADITH LANE DICT OUTDIR [JUDGED]`: fix 2 over every hadith analysis, per written form, relinked
  with 07 under the twin; tallies the moves judged in `r4fix2_judged.json` (Buckwalter keys, my verdicts).
- `r4fix2_excerpts.py`: the excerpt file of the corpus-wide moves.
- `r4fix3.py ROWS FIX1ROWS KEY DICT OUTDIR [N SEED SKIPFILE OUTNAME]`: fix 3, the word's places inside the Lane
  paragraph and two context scores; counts, then a seeded sample of long paragraphs (seeds 777301, 777302).
- `r4fix2_hollow.py HADITH DICT`: see `round5/` (the hollow-verb refinement of fix 2).

`round5/` (2026-12-23, fix 2's refinement, Lisan fixes 4-5 and fix 6, all research). Copy `r2rules.py` from
`round2/` next to them first; they import it. Arabic stays out of the console: they print Buckwalter.
- `r4fix2_hollow.py HADITH DICT`: a Form I hollow verb filed under both w and y roots; the imperfect, the
  imperative and the first-person perfect decide (3 or more forms on one side, none on the other).
- `r5lisan.py CONTENT OUTDIR SWITCH... [--each | --final] [--rows ROWS FIX1ROWS]`: d05's Lisan places with
  switches (across, dagger, phrase, nounverb, name, vn, name2, rootlabel, verbcase, verbcase2; see its
  docstring), counted against d05 1.0. `--each` runs each switch alone and writes `r5lisan_changes_<switch>.jsonl`; without it the switches
  add up in the order given and `r5lisan_changes.jsonl` holds the last step's changes. A full `--each` run of 6
  switches takes about 18 minutes; `--final` computes only the full set (about 6 minutes).
- `r5rows.py CONTENT ROWS FIX1ROWS OUT SWITCH...`: the same for the test sample's right words only (round 3 rows of
  `l3run2`, plus fix 1's rows), in seconds; writes the words whose place changes.
- `r5dagger.py CONTENT OUTDIR`: the dagger alif alone (alif reading first, the dropped reading when that has no
  reliable place); `r5lisan.py`'s dagger switch now does the same.
- `r5lisan_excerpts.py CONTENT CHANGES OUT N SEED [KINDS]`: a weighted sample of changes (moved, lost, gained,
  renamed) as old and new excerpts, within the CLAUDE.md limits.
- `r5lisan_judged.json`: my verdicts on the samples, keyed by switch and Buckwalter lemma.
- `r6sense.py`, `r6sense2.py HADITH LANE OUTDIR N_HADITH SEED [N_EXCERPTS JUDGED k=v...]`: fix 6, the Lane sense
  from the hadith's English translation and its Arabic; the second try is the one to keep. Settings used:
  `verbs=1 strict=1 claim=2`. `r6sense_judged.json` holds the 80 moves used to tune, `r6sense2_judged_6003.json`
  the 40 fresh ones.
