import 'package:material_ui/material_ui.dart';

import '../settings.dart';
import 'intervals.dart';
import 'plan_day.dart';
import 'store.dart';
import 'study.dart';

/// What is being read under the mushaf: a plan section, or a review item.
sealed class Reading {
  const Reading(this.planId, this.first, this.last);
  final String planId;
  final int first, last; // ayah indices
}

class SectionReading extends Reading {
  SectionReading(String planId, this.section, {this.ahead = false})
    : super(planId, section.range.first, section.range.last);
  final PlanSection section;

  /// Read on past today's share ("Read on" on the plan screen).
  final bool ahead;
}

class ReviewReading extends Reading {
  const ReviewReading(super.planId, this.item, super.first, super.last);
  final DueItem item;
}

/// Opens the mushaf at the first page of [r], with the rating bar under it.
/// A review opens with its first hard ayah highlighted.
Future<void> openReading(BuildContext context, StudyEnv env, Reading r) {
  final ayah = r is ReviewReading && r.item.focus.isNotEmpty ? r.item.focus.first : env.layout.keyAt(r.first);
  final page = r is ReviewReading && r.item.focus.isNotEmpty
      ? env.layout.startPage(env.layout.indexOf(r.item.focus.first))
      : env.layout.startPage(r.first);
  return env.openPage(
    context,
    page: page,
    ayah: r is ReviewReading && r.item.focus.isNotEmpty ? ayah : null,
    bar: (context, shown) => ReadingBar(env: env, reading: r, page: shown),
  );
}

/// The bar under the mushaf while reading for a plan: where the passage
/// runs, Done / Easy / Hard for the whole passage, and Hard for one ayah.
class ReadingBar extends StatelessWidget {
  const ReadingBar({super.key, required this.env, required this.reading, required this.page});
  final StudyEnv env;
  final Reading reading;
  final int page;

  Future<void> _rate(BuildContext context, Rating rating) async {
    final r = reading;
    switch (r) {
      case SectionReading(:final section):
        await env.store.rateSection(r.planId, section, rating, env.layout, env.today);
      case ReviewReading(:final item):
        await env.store.rateItem(r.planId, item, rating, env.today);
    }
    env.changed();
    if (context.mounted) Navigator.of(context).pop();
  }

  /// The passage's ayahs on [page], to pick the hard one.
  List<int> _ayahsOnPage() => [
    for (var i = reading.first; i <= reading.last; i++)
      if (env.layout.startPage(i) <= page && page <= env.layout.endPage(i)) i,
  ];

  Future<void> _hardAyah(BuildContext context) async {
    final options = _ayahsOnPage();
    final picked = await showModalBottomSheet<int>(
      context: context,
      builder: (context) => Directionality(
        textDirection: TextDirection.ltr,
        child: SafeArea(
          child: ListView(
            key: const ValueKey('hard_ayah_list'),
            shrinkWrap: true,
            children: [
              const ListTile(
                title: Text('Which ayah is hard?'),
                subtitle: Text('Its ruku comes back, with it highlighted.'),
              ),
              if (options.isEmpty) const ListTile(title: Text('No ayah of this passage is on this page.')),
              for (final i in options)
                ListTile(
                  key: ValueKey('hard_${env.layout.keyAt(i)}'),
                  title: Text('${env.surahName(env.layout.ayahs[i].surah)} ${env.layout.ayahs[i].ayah}'),
                  onTap: () => Navigator.of(context).pop(i),
                ),
            ],
          ),
        ),
      ),
    );
    if (picked == null || !context.mounted) return;
    final key = env.layout.keyAt(picked);
    final note = await showDialog<String>(context: context, builder: (_) => const _HardNoteDialog());
    if (note == null) return;
    await env.store.markAyahHard(reading.planId, key, env.layout, env.today, note: note);
    env.changed();
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            '${env.surahName(env.layout.ayahs[picked].surah)} ${env.layout.ayahs[picked].ayah}: its ruku will come back',
          ),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final r = reading;
    final last = env.layout.endPage(r.last);
    final where = page < last ? 'to p. $last' : 'ends on this page';
    Widget rate(String key, String label, Rating rating) => Expanded(
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 3),
        child: FilledButton.tonal(key: ValueKey(key), onPressed: () => _rate(context, rating), child: Text(label)),
      ),
    );
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Material(
        color: pal.accent.withValues(alpha: 0.08),
        child: SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(10, 6, 10, 6),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        '${r is ReviewReading
                            ? 'Review: '
                            : r is SectionReading && r.section.isRead
                            ? 'Again: '
                            : r is SectionReading && r.ahead
                            ? 'Ahead: '
                            : ''}${env.rangeLabel(r.first, r.last)} · $where',
                        key: const ValueKey('reading_where'),
                        style: Theme.of(context).textTheme.bodySmall,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    TextButton(
                      key: const ValueKey('hard_ayah'),
                      onPressed: () => _hardAyah(context),
                      child: const Text('Hard ayah…'),
                    ),
                  ],
                ),
                // Rating is for the whole passage, so it waits for its last page.
                if (page < last)
                  SizedBox(
                    height: 40,
                    child: Center(
                      child: Text(
                        'Keep reading: rate it on p. $last',
                        key: const ValueKey('rate_later'),
                        style: Theme.of(context).textTheme.bodyMedium?.copyWith(color: pal.accent),
                      ),
                    ),
                  )
                else
                  Row(
                    children: [
                      rate('rate_done', 'Done', Rating.done),
                      rate('rate_easy', 'Easy', Rating.easy),
                      rate('rate_hard', 'Hard', Rating.hard),
                    ],
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Asks why an ayah is hard (optional); pops with the note, or null to cancel.
class _HardNoteDialog extends StatefulWidget {
  const _HardNoteDialog();

  @override
  State<_HardNoteDialog> createState() => _HardNoteDialogState();
}

class _HardNoteDialogState extends State<_HardNoteDialog> {
  final _note = TextEditingController();

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: AlertDialog(
      title: const Text('Mark hard'),
      content: TextField(
        key: const ValueKey('hard_note'),
        controller: _note,
        autofocus: true,
        decoration: const InputDecoration(labelText: 'Why? (optional)', hintText: 'a word, the grammar, the meaning'),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
        TextButton(
          key: const ValueKey('hard_note_ok'),
          onPressed: () => Navigator.of(context).pop(_note.text.trim()),
          child: const Text('Mark hard'),
        ),
      ],
    ),
  );
}
