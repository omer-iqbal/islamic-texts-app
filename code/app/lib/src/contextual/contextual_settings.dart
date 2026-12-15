import 'package:material_ui/material_ui.dart';

import '../notes/translation_choice.dart';
import '../settings.dart';
import 'divisions.dart';

/// The Settings rows of the Contextual reading view: which view the Quran
/// opens in, the division (shown once there is more than one), and the
/// translations shown under the ayahs.

/// "Open the Quran in": page view (the mushaf) or the Contextual reading view.
class ReadingViewControl extends StatelessWidget {
  const ReadingViewControl({super.key});

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Open the Quran in', style: Theme.of(context).textTheme.titleSmall),
        const SizedBox(height: 8),
        SegmentedButton<ReadingView>(
          key: const ValueKey('reading_view'),
          segments: const [
            ButtonSegment(value: ReadingView.page, label: Text('Page view'), icon: Icon(Icons.menu_book_outlined)),
            ButtonSegment(value: ReadingView.contextual, label: Text('Contextual'), icon: Icon(Icons.notes)),
          ],
          selected: {s.readingView},
          onSelectionChanged: (v) => s.readingView = v.first,
        ),
        const SizedBox(height: 6),
        Text(
          s.readingView == ReadingView.page
              ? 'The mushaf, page by page.'
              : 'One ruku at a time, each ayah with its translation.',
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }
}

/// The division the Contextual view reads by. Hidden while ruku is the only one.
class DivisionControl extends StatelessWidget {
  const DivisionControl({super.key, required this.source});
  final ContextSource source;

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    return FutureBuilder<List<Division>>(
      future: source.divisions(),
      builder: (context, snap) {
        final ds = snap.data ?? const [];
        if (ds.length < 2) return const SizedBox.shrink();
        return Padding(
          padding: const EdgeInsets.only(top: 20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Divide the Quran by', style: Theme.of(context).textTheme.titleSmall),
              RadioGroup<String>(
                groupValue: ds.any((d) => d.id == s.divisionId) ? s.divisionId : ds.first.id,
                onChanged: (v) => s.divisionId = v ?? ds.first.id,
                child: Column(
                  children: [
                    for (final d in ds)
                      RadioListTile<String>(
                        key: ValueKey('division_${d.id}'),
                        contentPadding: EdgeInsets.zero,
                        value: d.id,
                        title: Text(d.name),
                        subtitle: Text('${d.units.length} ${d.unitName.toLowerCase()}s'),
                      ),
                  ],
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}

/// The translations under each ayah in the Contextual view: none, one or several.
class ContextTranslationsControl extends StatelessWidget {
  const ContextTranslationsControl({super.key, required this.source});
  final ContextSource source;

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    return TranslationsRow(
      title: 'Translations in the Contextual view',
      translations: source.translations(),
      chosen: s.contextTranslations,
      onChanged: (ids) => s.contextTranslations = ids,
      keyPrefix: 'context_tr',
    );
  }
}
