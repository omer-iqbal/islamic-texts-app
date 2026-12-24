# Markup samples (2026-12-18)

> **2026-12-19:** `<page>`, `<section>` and includes wait for page views, and a book is no
> longer one text rendered whole (`word-matching.md`). Each heading below is a complete record;
> sample 2's sections would be markup inside its one record for hadith 1, not separate rows. The
> hadith commentary records are described in `hadith-commentaries.md` ("Storage").

Two samples of how a book is written in `data/text/`, following the decisions in
`reviewed-edits.md` ("The markup" and "Keys, editions and pages"). They show the structure only:
every `«...»` stands for the printed words, which are left out. Page numbers and the references
inside notes are made up for the example.

## 1. Yusuf Ali, 1938: Al-Fatiha 1:1 to 1:4 with notes 19 and 20

File `data/text/quran/yusufali-1938/001.md`. The folder gives the book (`quran`) and the edition
(`yusufali-1938`); each heading gives the place.

```markdown
## 1:0

### «Introduction to the surah, as he heads it»

<page n="13"/>
«His introduction to the surah, as printed.»

## 1:1 intro

### «The section's name, as printed»

«His text introducing the section.»

## 1:1

<page n="14"/>
«His translation of 1:1.»[^19]

[^19]: «Note 19, first paragraph.» He quotes <q ref="quran:27:30">«a verse, as he quotes it»</q>.

    «Note 19, second paragraph.» <page n="15"/> «The rest of it, on the next page.»

## 1:2

«His translation of 1:2, up to the word he annotates»[^20] «and the rest of the ayah.»

[^20]: «Note 20, first paragraph.» As in [n. 19](note:19), «...»

    «Note 20, second paragraph.»

## 1:3

«His translation of 1:3.»

## 1:4

«His translation of 1:4.»
```

**The keys this file gives:**

| Heading or line | Key |
|---|---|
| `## 1:0` | `quran:1:0:yusufali-1938` |
| `## 1:1 intro` | `quran:1:1:yusufali-1938:intro` |
| `## 1:1` | `quran:1:1:yusufali-1938` |
| `[^19]:` under `## 1:1` | `quran:1:1:yusufali-1938:19` |
| `## 1:2` | `quran:1:2:yusufali-1938` |
| `[^20]:` under `## 1:2` | `quran:1:2:yusufali-1938:20` |

**What it shows:**

- **The Arabic is not in the file.** The page view takes it from the word table, by ayah.
- **The columns are not marked up.** The 1938 page view puts the Arabic on the right and his
  translation on the left, ayah by ayah, then the page's notes after the columns.
- **A page** is everything between two `<page>` markers, in the translation and in the notes. Note
  19 runs onto page 15, so its marker sits inside the note.
- **A section's name and introduction** are their own passage (`intro`), keyed at the ayah where
  the section starts. They come from his text, not from the standard rukus.
- **A quote keeps his words** and points to the verse with `<q ref>`. `[n. 19](note:19)` links to
  his note 19.
- **Our copy has notes 19 to 24 for Al-Fatiha** (19 on 1:1, 20 on 1:2, 21 on 1:5, 22 on 1:6, 23 and
  24 on 1:7). Its first note is 19 and it has no introduction, so notes 1 to 18 and any
  introduction are in the print only. Where they sit is checked against the print.
- **Verification** is per ayah, with its notes (the user, 2026-12-25); the intro has its own mark.

## 2. An English commentary on Sahih al-Bukhari: Book 1, hadith 1

An invented edition, `examplecommentary-2020`, to show the shape. File
`data/text/hadith/examplecommentary-2020/001.md`, one file per kitab, in the book's own order.

```markdown
## kitab1

<page n="1:3"/>

### «Book 1: the book's title, as he prints it»

«His introduction to the book.»

## bab1

### «The chapter's heading, as he prints it»

<q ref="bukhari:bab1">«Al-Bukhari's chapter heading, in his translation»</q>

«Why al-Bukhari opens with this chapter.» The verse al-Bukhari cites under the heading is
<q ref="quran:4:163">«the verse, as he translates it»</q>.[^1]

[^1]: «His footnote.»

## 1

<q ref="bukhari:1">«The hadith with its chain, as he prints it.»</q>

<section id="isnad">
«His comment on the chain of narrators.»
</section>

<section id="intention">
«His comment on the phrase» <q ref="bukhari:1">«the phrase he explains»</q>«, and what it
means.»[^2] <page n="1:4"/> «The rest, on the next page.» Compare
[his comment on hadith 54](bukhari:54:examplecommentary-2020).
</section>

[^2]: «His footnote.»
```

**The keys this file gives:**

| Heading or line | Key |
|---|---|
| `## kitab1` | `bukhari:kitab1:examplecommentary-2020` |
| `## bab1` | `bukhari:bab1:examplecommentary-2020` |
| `[^1]:` under `## bab1` | `bukhari:bab1:examplecommentary-2020:1` |
| `## 1` | `bukhari:1:examplecommentary-2020` |
| `<section id="intention">` | `bukhari:1:examplecommentary-2020#intention` |
| `[^2]:` under `## 1` | `bukhari:1:examplecommentary-2020:2` |

**What it shows:**

- **The commentary follows its own order:** the book, the chapter heading, then each hadith, as
  printed. Reading the passages in order gives the whole book back.
- **The Arabic hadith is not in the file.** `bukhari:1` is its address; the app takes it from the
  word table. A Muhsin Khan translation of it would be `bukhari:1:muhsinkhan-...`, in its own folder.
- **Where the commentator prints the hadith,** his printed words stay and are marked as a quote. They
  are not replaced by an include.
- **Sections** let an article include part of a passage: `bukhari:1:examplecommentary-2020#isnad`.
- **Chapter keys** (`kitab1`, `bab1`) use a numbering settled in the hadith phase.
- **A modern editor's footnotes** (in an Arabic print, for example) would be their own edition,
  `...-editor`, decided when the first such book is imported.
