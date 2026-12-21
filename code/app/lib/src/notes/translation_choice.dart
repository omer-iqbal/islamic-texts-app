import 'package:material_ui/material_ui.dart';

import '../content.dart';
import '../settings.dart';
import 'editions.dart';

/// A list of every translation with a check box each: none, one or several
/// may be chosen. Used for the Verse screen's and the Contextual view's
/// translations, which are two separate choices. The chosen ones come first,
/// in the reader's order: a new one goes last, and the handle drags one up or
/// down. The screens show them in that order.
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

  /// Rows have the key '[keyPrefix]_(translation id)'; drag handles '[keyPrefix]_drag_(translation id)'.
  final String keyPrefix;

  @override
  Widget build(BuildContext context) {
    final byId = {for (final t in translations) t.id: t};
    final order = [
      for (final id in chosen)
        if (byId.containsKey(id)) id,
    ];
    final rest = [
      for (final t in translations)
        if (!chosen.contains(t.id)) t,
    ];
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (order.length > 1)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text(
              'Shown in this order; drag a handle to move one.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ),
        ReorderableListView(
          key: ValueKey('${keyPrefix}_order'),
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          buildDefaultDragHandles: false,
          onReorderItem: (from, to) {
            final next = List.of(order);
            next.insert(to, next.removeAt(from));
            onChanged(next);
          },
          children: [
            for (final (i, id) in order.indexed)
              _row(
                byId[id]!,
                true,
                byId.keys.toSet(),
                handle: ReorderableDragStartListener(
                  key: ValueKey('${keyPrefix}_drag_$id'),
                  index: i,
                  child: const Padding(padding: EdgeInsets.all(8), child: Icon(Icons.drag_handle)),
                ),
              ),
          ],
        ),
        for (final t in rest) _row(t, false, byId.keys.toSet()),
      ],
    );
  }

  Widget _row(TranslationInfo t, bool on, Set<String> known, {Widget? handle}) => CheckboxListTile(
    key: ValueKey('${keyPrefix}_${t.id}'),
    contentPadding: EdgeInsets.zero,
    dense: true,
    controlAffinity: ListTileControlAffinity.leading,
    value: on,
    title: Text(t.translator),
    subtitle: Text('${_language(t.language)}${t.hasNotes ? ' \u00B7 with notes' : ''}'),
    secondary: handle,
    // A translation this build does not have is dropped, as before.
    onChanged: (v) => onChanged([
      for (final id in chosen)
        if (id != t.id && known.contains(id)) id,
      if (v ?? false) t.id,
    ]),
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
