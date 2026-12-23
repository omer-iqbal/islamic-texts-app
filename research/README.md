# Research

Research projects, kept in git so that their results and the user's judgments are versioned (the
user, 2026-12-23). No pipeline script reads or writes this folder: a script that draws a sample
writes it elsewhere, and the sample is copied here by hand.

## precision-2026-12-23: how right are the dictionary links?

Fresh precision samples of the dictionary links (audit L5), drawn on 2026-12-23 from the full data
after commit fd4d49c, for the user to judge. How they were drawn is in
`code/docs/lane-salmone-text.md` (step 6).

| file | links | what | how to judge |
|---|---:|---|---|
| `salmone_09.tsv` | 282 | Salmone's word links (`09_salmone_word_links.py`): up to 40 first-ranked links per rule | fill `judgment` and `note` |
| `lane_07_part_A.txt` | 307 | Lane's Quran word links (`07_lane_links.py`), per rule | a judgments file (below) |
| `lane_07_part_B.txt` | 210 | the same, 30 per word group (DET, PART, PCPL, PL, PN, V2-12, VN) | a judgments file |
| `lane_07_part_C.txt` | 150 | 90 more `headword` and 60 more `verb_form` links | a judgments file |
| `h02_analyses.tsv` | 754 | the hadith words' analyses and Lane links (`h02_hadith_lane.py`), 40 per source and rule, machine-analysed words only | fill `judgment` and `note` |

Judgments:

- **R**: the right passage.
- **A**: acceptable (the verb's passage for a participle or verbal noun, or a phrase passage that
  uses the word).
- **P**: partly right (the right passage after a wrong one, or with an unrelated one).
- **W**: wrong.

For the Lane parts, a judgments file has one line per link: `id <TAB> R|A|P|W <TAB> note`, with the
ids as printed (`A12`, `B3`, ...). Precision with Wilson 95% intervals:

    .venv\Scripts\python.exe -I code\pipeline\review\lane_link_sample.py --judgments FILE --seed 20261223
    .venv\Scripts\python.exe -I code\pipeline\review\salmone_link_sample.py --judgments research\precision-2026-12-23\salmone_09.tsv

Words are in Buckwalter; English is at most 40 characters from the passage.

## word-linking-2026-12-23: does a word reach the right dictionary place?

Research by session P4 (2026-12-22 and 23): how often a word of the texts is read right, and whether a
right word opens the right place in Lane, Salmone and Lisan; then general fixes, tried in scripts and
judged on samples read in context.

| path | what |
|---|---|
| `results.md` | the results, round by round: the reading test, the second-link check, fixes 1-6 |
| `scripts/round1` .. `round5` | the scripts of each round (`scripts/README.md` says how to run them) |
| `scripts/round4/r4fix2_judged.json`, `round5/*_judged*.json` | the verdicts (better, worse, same, name), keyed by Buckwalter lemma and root, or by hadith key; no text |

Two fixes went into the pipeline (the user's yes, 2026-12-23):
- fix 2, w/y twin roots: `code/pipeline/twin_roots.py`, h02 1.13;
- fixes 4-5, Lisan word places: d05 1.1.

The Quran's words keep their links. The excerpt files and pickles the scripts wrote are not kept: they
hold source text, and the scripts rebuild them.
