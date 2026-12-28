/// The note on a hadith collection's digital text (the user, 2026-12-25; code/docs/hadith-sources.md,
/// "Decision: Shamela's copies, backed by the print"): the text shown is Shamela's copy of the print we
/// link to, which differs from the print in its vowel marks and spelling in places, and in some
/// collections also in words of the isnad (haddathana for the print's thana, an added qala).
library;

import 'package:material_ui/material_ui.dart';

import 'settings.dart';

/// The collections shown from Shamela's copy of their print.
const _fromShamela = {
  'bukhari',
  'muslim',
  'abudawud',
  'tirmidhi',
  'nasai',
  'ibnmajah',
  'malik',
  'musnad-ahmad',
  'sunan-darimi',
};

/// Those whose copy also differs from the print in some words of the isnad.
const _isnadWords = {'abudawud', 'tirmidhi', 'ibnmajah', 'sunan-darimi'};

/// Those whose copy also has a grading the print does not (Tirmidhi: "hasan sahih" for the print's
/// "gharib", p. 5:693; the user, 2026-12-26).
const _gradings = {'tirmidhi'};

/// Those whose copy gives only the editor's grading of each hadith, not the print's footnotes (al-Darimi:
/// Husayn Asad's notes; issue 100). The grading is shown on the hadith page (hadith_editor_notes.dart).
const _gradingOnly = {'sunan-darimi'};

/// The note for [collection], or null where its text is not Shamela's copy. The wording as drafted, kept by
/// the user (2026-12-26); what each collection's copy was found to differ in: code/docs/hadith-sources.md,
/// "The note on the digital text (issue 95)".
String? hadithTextNote(String collection) {
  if (!_fromShamela.contains(collection)) return null;
  const base =
      "Digital text: Shamela's copy of this print. Its vowel marks and spelling differ from the print in places";
  final note = _isnadWords.contains(collection) ? '$base, and so do some words of the isnad.' : '$base.';
  final graded = _gradings.contains(collection) ? '$note A grading may also differ from the print.' : note;
  return _gradingOnly.contains(collection)
      ? "$graded Of the editor's footnotes, the copy gives only his grading of each hadith."
      : graded;
}

/// [s] without its vowel marks (U+064B to U+065F and the superscript alif): the reader's hide-vowels aid
/// (the user, 2026-12-25). The letters stay.
String withoutVowels(String s) => s.replaceAll(RegExp('[\u064B-\u065F\u0670]'), '');

/// The note as a small line, or nothing where the collection has none.
class HadithTextNote extends StatelessWidget {
  const HadithTextNote({super.key, required this.collection, this.padding = EdgeInsets.zero});
  final String collection;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) {
    final note = hadithTextNote(collection);
    if (note == null) return const SizedBox.shrink();
    return Padding(
      padding: padding,
      child: Text(
        note,
        key: const ValueKey('hadith_text_note'),
        textDirection: TextDirection.ltr,
        style: Theme.of(context).textTheme.bodySmall?.copyWith(color: Palette.of(context).accent),
      ),
    );
  }
}
