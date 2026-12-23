# Plan: linking the narrators of the isnads to the rijal books (2026-12-23)

**Status:** a plan only. Nothing here is built; each step waits for the user's yes (the user,
2026-12-22: "We will also link them in the existing text, eg a narrator name in hadith can link to
the books of ilm al rijal"). The rijal books and their files: `rijal-sources.md`.

## What is to be linked

- **The mentions:** `hadith_narrator` (h01, from Sanadset's narrator tags carried to our words): one
  row per run of words naming one narrator: `hadith_key`, `mention` (its order in the hadith),
  `chain` (1-7), `first_word`, `last_word`, `name` (the words as printed, vowelled), `name_match`
  (letters only, no spaces). 201,583 mentions in 31,818 hadith; 14,686 different `name_match`
  forms, of which the 2,021 that occur ten times or more carry 174,956 mentions (87%).
  `data/text/hadith/<collection>/<print>/isnad.csv` has the same runs with their part (isnad or matn)
  and Sanadset's chain and narrator order (a number in the hadith, not an id of the person).
- **The entries:** Taqrib al-Tahdhib, 8,828 entries and 3,157 cross-references, each with its name
  forms (`names.csv`: ism, nasab, kunya, nisba, laqab, where he settled, whose client) and its facts
  (`facts.csv`: grade, generation 1-12, death, the symbols of the books that cite him).
- **The link:** for a mention, the key of the entry it names
  (`taqrib-al-tahdhib:dar-al-rashid-1406:<place>`), how it was decided, and the other candidates
  when more than one is left.

## What a count shows already (2026-12-23, count-only script, not kept)

Each entry's forms were made into match keys: ism, kunya, nisba, laqab, "Ibn X", ism + father, ism +
father + grandfather, ism or kunya + nisba or laqab, ism + father + nisba, kunya + father; "Abu",
"Abi", "Aba" written one way, "ibn" between names as the chains write it ("bin"), entries cited in
none of the books (tamyiz) left out. A mention's words were made into the same form.

| | Mentions | Share |
|---|---:|---:|
| All | 201,583 | |
| No entry has this form | 25,315 | 12.6% |
| One or more entries have it | 176,268 | 87.4% |
| ... and after keeping entries cited by the hadith's collection: exactly one | 88,159 | 43.7% |
| ... two to nine | 59,249 | 29.4% |
| ... ten or more (a bare ism: Sufyan, Hammad, Hisham, 'Abd Allah) | 27,232 | 13.5% |
| ... none left | 1,628 | 0.8% |

Exactly one, by collection: Muslim 19,632 of 41,905, al-Bukhari 17,952 of 40,241, al-Tirmidhi 13,201
of 26,846, al-Nasa'i 12,752 of 34,392, Ibn Majah 12,144 of 26,473, Abu Dawud 11,399 of 27,706, the
Muwatta 1,079 of 4,020 (the Taqrib has no symbol for the Muwatta, so nothing filters there). The
mentions without a candidate are 6,706 forms; the 300 most frequent carry 13,655 of them.

So the name alone settles less than half. The rest needs the chain itself.

## How the rest can be decided

1. **The book filter** (above): an entry is a candidate only if its symbols include the collection
   (x or xt for al-Bukhari, m for Muslim, d, t, s, q; E the six; 4 the four Sunan). For al-Bukhari's
   ta'liq chains, xt.
2. **The generations along the chain.** A chain runs from the compiler's teacher back to the
   Companion. Ibn Hajar's generations run the other way: 1 the Companions, 2-3 the senior and middle
   Followers, and so on to 10-12, the compilers' teachers and their peers. A student is of the same
   or a later generation than his teacher, usually one to three later. Choosing one candidate per
   mention so that the whole chain fits (a Viterbi pass over the chain, with a cost for a step that
   goes the wrong way or jumps too far) removes many candidates at once. The first mention is the
   compiler's teacher (generations 9-12); the last is often a Companion (1).
3. **Teacher and student.** The strongest evidence is that the student is known to have heard from
   the teacher. The Taqrib does not list teachers and students. **al-Kashif** (al-Dhahabi) gives a few
   of each for every narrator of the six books, and **Tahdhib al-Kamal** (al-Mizzi) all of them; both
   are downloaded (`rijal-sources.md`). Importing al-Kashif next, with the same steps as the Taqrib
   (base copy, names, facts) and one more list, teachers.csv and students.csv per entry (names as
   printed, matched to Taqrib keys by the same rules), would let each pair of neighbours in a chain be
   checked. This is the next book the plan needs; the user chooses.
4. **The commentaries.** Fath al-Bari often names the narrator a chain leaves vague ("Sufyan: he is
   Ibn 'Uyayna"). Our commentaries are imported (`hadith-commentary-import-log.md`); a later step could
   read such identifications. Not part of the first build.
5. **Cross-references.** A mention in the form of a cross-reference ("Ibn Abi Awfa", "al-Kahili")
   finds the cross-reference's `alt` forms, which name the entry it points to; these are matched to
   the entries the same way and must leave one.

What is still ambiguous after these steps is **listed, not guessed**: the link file names all the
candidates left, and the app shows them as "one of" (or nothing) until the user or a checked rule
decides.

## Known hard cases

- **A bare ism** (muhmal): Sufyan (al-Thawri or Ibn 'Uyayna), Hammad (Ibn Zayd or Ibn Salama), Hisham
  (Ibn 'Urwa, al-Dastuwa'i, Ibn Hassan), 'Abd Allah in a Companion's place. Teacher and student decide
  most of them; the generation alone does not.
- **Namesakes in one generation** with the same symbols; the books themselves sometimes disagree.
- **Forms the Taqrib does not head with:** a laqab used alone in chains, a mother's name, "Ibn akhi
  X". `names.csv` lists what the entry gives; what it lacks stays unmatched.
- **The rules of names.csv** are machine-made (`rijal-sources.md`, known limits); a wrong form there
  becomes a wrong candidate here. The sample check below covers both.
- **Mentions Sanadset tagged wrongly** (a word of the matn inside a name, two narrators in one run):
  their form matches nothing and they are counted, not forced.

## Where the answer goes, and how it reaches the app

- **A script decides, once, and writes into data/text** (`CLAUDE.md`): for example
  `data/text/rijal/isnad-links/<collection>.csv` with `hadith_key`, `first_word`, `last_word`,
  `name_match` (to notice when h01 changes the words: a row whose letters no longer match stops the
  database step), `entry` (the key, or empty), `how` (name, name+books, chain, teacher, ...),
  `candidates` (the keys left, when more than one). It is not overwritten without the user's yes.
- **The database step copies it** (an addition to `r03_rijal_db.py`, or `hadith_db.py` with its
  owner), checking that every hadith key and entry key exists; it decides nothing.
- **In the app:** a tap on a narrator's name in a hadith's isnad opens a sheet with the entry's name,
  grade, generation, death and the books that cite him, and "Open the entry" (the Taqrib screen that
  exists now). With several candidates the sheet lists them, marked as not decided. Narrator names
  keep no dictionary link (`lane-linking-guide.md` 2.3d).

## Checking it

- A sample of mentions, drawn by frequency band and by how the link was decided, read by a session
  under the excerpt limits of `CLAUDE.md` (the chain and the entry side by side), with the share
  right reported per rule; or checked by the user in the app.
- Counts in the script's report: mentions linked, by rule, by collection; ambiguous with their
  candidate counts; unmatched forms by frequency.

## Steps (each on the user's yes)

1. Match keys and the book filter as a script, its counts in a report (no data/text yet).
2. The generation pass along the chains; counts again.
3. The sample check; the rules adjusted.
4. The link file written to data/text once; the database step; the sheet in the app, with widget
   tests and the phone check.
5. al-Kashif imported, then the teacher-student check (step 3 of "How the rest can be decided").
