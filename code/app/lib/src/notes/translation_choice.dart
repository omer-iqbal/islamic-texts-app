import 'package:material_ui/material_ui.dart';

import '../content.dart';
import '../settings.dart';
import 'editions.dart';

/// A list of every translation with a check box each: none, one or several
/// may be chosen. Used for the Verse screen's and the Contextual view's
/// translations, which are two separate choices.
class TranslationChecklist extends StatelessWidget {
  const TranslationChecklist({
    super.key,
    required this.translations,
    required this.chosen,
    required this.onChanged,
    required this.keyPrefix,
  });
  final List<TranslationInfo> translations;
  final List<String> chosen;
  final ValueChanged<List<String>> onChanged;

  /// Rows have the key '[keyPrefix]_(translation id)'.
  final String keyPrefix;

  @override
  Widget build(BuildContext context) => Column(
    mainAxisSize: MainAxisSize.min,
    children: [
      for (final t in translations)
        CheckboxListTile(
          key: ValueKey('${keyPrefix}_${t.id}'),
          contentPadding: EdgeInsets.zero,
          dense: true,
          value: chosen.contains(t.id),
          title: Text(t.translator),
          subtitle: Text('${_language(t.language)}${t.hasNotes ? ' · with notes' : ''}'),
          onChanged: (on) {
            final next = {...chosen.where((id) => id != t.id), if (on ?? false) t.id};
            // Kept in the order of the list, so the screens show them in that order.
            onChanged([
              for (final x in translations)
                if (next.contains(x.id)) x.id,
            ]);
          },
        ),
    ],
  );

  static String _language(String code) => switch (code) {
    'en' => 'English',
    'ur' => 'Urdu',
    _ => code,
  };
}

/// A Settings row for one of the two choices: its title and how many are
/// chosen; a tap opens the list under it.
class TranslationsRow extends StatelessWidget {
  const TranslationsRow({
    super.key,
    required this.title,
    required this.translations,
    required this.chosen,
    required this.onChanged,
    required this.keyPrefix,
  });
  final String title, keyPrefix;
  final Future<List<TranslationInfo>> translations;
  final List<String> chosen;
  final ValueChanged<List<String>> onChanged;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    return FutureBuilder<List<TranslationInfo>>(
      future: translations,
      builder: (context, snap) => ExpansionTile(
        key: ValueKey('${keyPrefix}_list'),
        tilePadding: EdgeInsets.zero,
        shape: const Border(),
        title: Text(title, style: theme.titleSmall),
        subtitle: Text(
          chosen.isEmpty ? 'None: the Arabic alone.' : '${chosen.length} shown under each ayah.',
          style: theme.bodySmall,
        ),
        children: [
          TranslationChecklist(
            translations: snap.data ?? const [],
            chosen: chosen,
            onChanged: onChanged,
            keyPrefix: keyPrefix,
          ),
        ],
      ),
    );
  }
}

/// The translations on the Verse screen, as a Settings row.
class VerseTranslationsControl extends StatelessWidget {
  const VerseTranslationsControl({super.key, required this.content});
  final Content content;

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    return TranslationsRow(
      title: 'Translations on the Verse screen',
      translations: content.translations(),
      chosen: s.verseTranslations,
      onChanged: (ids) => s.verseTranslations = ids,
      keyPrefix: 'verse_tr',
    );
  }
}

/// The app-bar button of the Verse screen that opens the same choice in a sheet.
Widget verseTranslationsAction(BuildContext context, Content content) => IconButton(
  key: const ValueKey('verse_translations'),
  icon: const Icon(Icons.translate),
  tooltip: 'Translations',
  onPressed: () => showModalBottomSheet<void>(
    context: context,
    showDragHandle: true,
    isScrollControlled: true,
    builder: (_) => DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.6,
      maxChildSize: 0.92,
      builder: (context, scroll) {
        final s = Settings.of(context);
        return Directionality(
          textDirection: TextDirection.ltr,
          child: FutureBuilder<List<TranslationInfo>>(
            future: content.translations(),
            builder: (context, snap) => ListView(
              key: const ValueKey('verse_tr_sheet'),
              controller: scroll,
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
              children: [
                Text('Translations on this screen', style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 8),
                TranslationChecklist(
                  translations: snap.data ?? const [],
                  chosen: s.verseTranslations,
                  onChanged: (ids) => s.verseTranslations = ids,
                  keyPrefix: 'verse_tr',
                ),
              ],
            ),
          ),
        );
      },
    ),
  ),
);
