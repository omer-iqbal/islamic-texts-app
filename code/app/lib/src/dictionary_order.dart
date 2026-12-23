import 'package:material_ui/material_ui.dart';

import 'settings.dart';

/// The order of the dictionaries on the Word screen, as a Settings row: a tap opens the list, and
/// the handle drags a dictionary up or down, as for the translations. All of them are always shown.
class DictionaryOrderControl extends StatelessWidget {
  const DictionaryOrderControl({super.key});

  static const names = {
    'salmone': ("Salmone's Dictionary", 'English, short: the word itself'),
    'lane': ("Lane's Lexicon", 'English, long: the passages that explain the word'),
    'lisan': ('Lis\u0101n al-\u02BFArab', 'Arabic: the place that explains the word, and the entries'),
    'mufradat': ('al-Mufrad\u0101t', 'Arabic, the Quran\u2019s words: al-R\u0101ghib\u2019s entry, at this verse'),
    'nihaya': ('al-Nih\u0101ya', 'Arabic, the hadith\u2019s words: Ibn al-Ath\u012Br\u2019s entry, at this hadith'),
  };

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    final theme = Theme.of(context).textTheme;
    final order = s.dictionaryOrder;
    return ExpansionTile(
      key: const ValueKey('dictionary_order_list'),
      tilePadding: EdgeInsets.zero,
      shape: const Border(),
      title: Text('Order on the Word screen', style: theme.titleSmall),
      subtitle: Text(order.map((d) => names[d]!.$1).join(', '), style: theme.bodySmall),
      children: [
        Text('Drag a handle to move one.', style: theme.bodySmall),
        ReorderableListView(
          key: const ValueKey('dictionary_order'),
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          buildDefaultDragHandles: false,
          onReorderItem: (from, to) {
            final next = List.of(order);
            next.insert(to, next.removeAt(from));
            s.dictionaryOrder = next;
          },
          children: [
            for (final (i, d) in order.indexed)
              ListTile(
                key: ValueKey('dictionary_order_$d'),
                contentPadding: EdgeInsets.zero,
                dense: true,
                title: Text(names[d]!.$1),
                subtitle: Text(names[d]!.$2),
                trailing: ReorderableDragStartListener(
                  key: ValueKey('dictionary_order_drag_$d'),
                  index: i,
                  child: const Padding(padding: EdgeInsets.all(8), child: Icon(Icons.drag_handle)),
                ),
              ),
          ],
        ),
      ],
    );
  }
}
