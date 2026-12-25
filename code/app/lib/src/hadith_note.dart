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

/// The note for [collection], or null where its text is not Shamela's copy.
String? hadithTextNote(String collection) {
  if (!_fromShamela.contains(collection)) return null;
  const base =
      "Digital text: Shamela's copy of this print. Its vowel marks and spelling differ from the print in places";
  return _isnadWords.contains(collection) ? '$base, and so do some words of the isnad.' : '$base.';
}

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
