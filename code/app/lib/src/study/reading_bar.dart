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
/// runs, and Done / Easy / Hard for the whole passage on its last page.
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

  /// Where "Stop here" on [page] splits the passage: the index of the
  /// first ayah not read, or null when it cannot stop on this page.
  int? _stopAt() {
    final r = reading;
    if (r is! SectionReading || r.section.isRead) return null;
    var at = r.first;
    while (at <= r.last && env.layout.endPage(at) <= page) {
      at++;
    }
    return at > r.first && at <= r.last ? at : null;
  }

  /// Stops on this page: the part read is rated, the rest stays for later.
  Future<void> _stop(BuildContext context, int at) async {
    final r = reading as SectionReading;
    final rating = await showDialog<Rating>(
      context: context,
      builder: (context) => Directionality(
        textDirection: TextDirection.ltr,
        child: AlertDialog(
          title: Text('Stop at the end of p. $page?'),
          content: Text(
            'You read ${env.rangeLabel(r.first, at - 1)}: rate it now. The rest, '
            '${env.rangeLabel(at, r.last)}, stays in today\'s reading and comes first tomorrow.',
          ),
          actions: [
            TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
            for (final (key, label, rating) in const [
              ('stop_done', 'Done', Rating.done),
              ('stop_easy', 'Easy', Rating.easy),
              ('stop_hard', 'Hard', Rating.hard),
            ])
              TextButton(key: ValueKey(key), onPressed: () => Navigator.of(context).pop(rating), child: Text(label)),
          ],
        ),
      ),
    );
    if (rating == null) return;
    await env.store.stopAt(r.planId, r.section, at, rating, env.layout, env.today);
    env.changed();
    if (context.mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final r = reading;
    final stopAt = _stopAt();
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
                  ],
                ),
                // Rating is for the whole passage, so it waits for its last page.
                if (page < last)
                  SizedBox(
                    height: 40,
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(
                            'Keep reading: rate it on p. $last',
                            key: const ValueKey('rate_later'),
                            textAlign: stopAt == null ? TextAlign.center : TextAlign.start,
                            style: Theme.of(context).textTheme.bodyMedium?.copyWith(color: pal.accent),
                          ),
                        ),
                        if (stopAt != null)
                          TextButton(
                            key: const ValueKey('stop_here'),
                            onPressed: () => _stop(context, stopAt),
                            child: const Text('Stop here'),
                          ),
                      ],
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
