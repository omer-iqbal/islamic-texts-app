import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../edits/label.dart';
import '../mushaf_choice/edition.dart';
import '../notes/note_text.dart';
import '../settings.dart';
import '../urdu.dart';
import 'divisions.dart';

/// The Arabic of the Contextual view in [edition]'s script and font.
TextStyle arabicStyle(MushafEdition edition, Settings s, Palette pal) => edition == MushafEdition.indopak
    // No letter spacing: it turns off the IndoPak font's circles around ayah numbers.
    ? TextStyle(
        fontFamily: 'IndoPak',
        fontSize: s.arabicSize * indoPakScale,
        height: indoPakLineHeight,
        color: pal.ink,
        letterSpacing: 0,
      )
    : TextStyle(fontFamily: 'Hafs', fontSize: s.arabicSize, height: 1.8, color: pal.ink);

/// The translations [shown] (id, text) under [ayah], each with its
/// translator's name when there are several, and with the menu of its passage
/// when given; English ones start with [number] when given.
/// [named]: with the name of even an only one.
List<Widget> translationTexts(
  BuildContext context,
  DatabaseExecutor db,
  ContextAyah ayah,
  List<(String, String)> shown,
  Map<String, TranslationInfo> translations, {
  int? number,
  Map<String, Passage>? passages,
  required String Function(String id) keyOf,
  TextAlign? align,
  bool named = false,
}) {
  final pal = Palette.of(context);
  final s = Settings.of(context);
  final names = named || shown.length > 1;
  Widget name(String id) => translatorName(context, translations[id]?.translator ?? id, align: align);
  return [
    for (final (id, text) in shown) ...[
      const SizedBox(height: 6),
      if (passages?[id] case final passage?)
        PassageHeader(
          passage: passage,
          others: [
            for (final p in passages!.values)
              if (p != passage) p,
          ],
          label: names ? name(id) : null,
        )
      else if (names)
        name(id),
      if (translations[id]?.language == 'ur')
        UrduText(text, key: ValueKey(keyOf(id)))
      else
        TranslationText(
          text,
          key: ValueKey(keyOf(id)),
          db: db,
          editionId: id,
          surah: ayah.surah,
          ayah: ayah.ayah,
          prefix: (translations[id]?.rtl ?? false) || number == null ? '' : '$number. ',
          rtl: translations[id]?.rtl ?? false,
          align: align,
          style: TextStyle(fontSize: 16 * s.englishScale, height: 1.5, color: pal.ink),
        ),
    ],
  ];
}

/// A translator's name over their translation.
Widget translatorName(BuildContext context, String name, {TextAlign? align}) => Text(
  name,
  textDirection: TextDirection.ltr,
  textAlign: align,
  style: Theme.of(context).textTheme.labelSmall?.copyWith(color: Palette.of(context).accent),
);
