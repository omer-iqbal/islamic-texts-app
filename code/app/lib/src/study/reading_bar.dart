import 'package:material_ui/material_ui.dart';

import '../bar_button.dart';
import '../settings.dart';
import 'intervals.dart';
import 'layout.dart';
import 'plan_day.dart';
import 'reading_settings.dart';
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

/// A reading opened for a plan, for as long as it goes on: [again] is the same reading opened anew after the reader
/// changed how the plan reads, over the old one.
class ReadingSession {
  Future<void>? again;

  /// Until the last of its screens closes.
  Future<void> until(Future<void> opened) async {
    await opened;
    while (again != null) {
      final next = again!;
      again = null;
      await next;
    }
  }
}

/// Opens [r] the way its plan reads: the mushaf at its first page, or,
/// for a plan that reads ruku by ruku, the contextual view at its first
/// ruku, with the plan's translations; where the reading ends in the top
/// bar, and Done in the bottom bar when it does.
/// A review opens with its first hard ayah highlighted.
Future<void> openReading(BuildContext context, StudyEnv env, Reading r) async {
  final session = ReadingSession();
  await session.until(_open(context, env, r, session));
}

/// [at]: the ayah (index) to go on from, after a change of how the plan reads.
Future<void> _open(BuildContext context, StudyEnv from, Reading r, ReadingSession session, {int? at}) async {
  final plan = await from.store.plan(r.planId);
  final env = plan == null ? from : await from.forMushaf(plan.settings.mushaf);
  if (!context.mounted) return;
  void changed(BuildContext context, int shown) =>
      session.again = replaceReading(context, (context) => _open(context, env, r, session, at: shown));
  final open = env.openUnit;
  if (open != null && plan != null && plan.settings.view == 'contextual') {
    return open(
      context,
      at: at ?? r.first,
      translations: plan.settings.translations,
      mushaf: plan.settings.mushaf,
      bar: (context, first, last) => ReadingBar(
        env: env,
        reading: r,
        page: env.layout.endPage(last),
        shownFirst: first,
        shownLast: last,
        onChanged: changed,
      ),
    );
  }
  final hard = r is ReviewReading ? r.item.focus.firstOrNull : null;
  return env.openPage(
    context,
    page: env.layout.startPage(at ?? (hard == null ? r.first : env.layout.indexOf(hard))),
    ayah: hard,
    bar: (context, shown) => ReadingBar(env: env, reading: r, page: shown, onChanged: changed),
  );
}

/// Opens a reading screen with [open] over the one that [context] is in, then takes the old one away under it.
Future<void> replaceReading(BuildContext context, Future<void> Function(BuildContext context) open) {
  final navigator = Navigator.of(context);
  final old = ModalRoute.of(context)!;
  var closed = false;
  final opened = open(navigator.context).whenComplete(() => closed = true);
  () async {
    // Until the new screen has slid over it.
    do {
      await Future<void>.delayed(const Duration(milliseconds: 250));
    } while (!closed && old.isCurrent);
    if (navigator.mounted && old.isActive) navigator.removeRoute(old);
  }();
  return opened;
}

/// The ayah (index) a reader of page [page] is at: the first that starts on it, or, inside a long ayah, that one; of
/// a passage that begins there, its first.
int ayahOnPage(QuranLayout layout, int page, {int? first}) {
  if (first != null && layout.startPage(first) <= page && layout.endPage(first) >= page) return first;
  var i = 0;
  while (i < layout.length - 1 && layout.startPage(i) < page) {
    i++;
  }
  return layout.startPage(i) > page && i > 0 ? i - 1 : i;
}

/// What a plan adds to the bars while reading, so that it takes no room from the page (the user, 2026-12-27): at the
/// end of the top bar, where the passage ends, with a menu (the passage, Stop here, how the plan reads); in the bar at
/// the foot, once the passage's end is on screen, Done for all of it, and Easy and Hard behind a long press.
class ReadingBar extends StatelessWidget {
  const ReadingBar({
    super.key,
    required this.env,
    required this.reading,
    required this.page,
    this.shownFirst,
    this.shownLast,
    this.onChanged,
  });
  final StudyEnv env;
  final Reading reading;
  final int page;

  /// In the contextual view: the first and last ayah (index) of the ruku on screen.
  final int? shownFirst, shownLast;

  /// The reader changed how the plan reads: open the reading anew at the ayah given (an index).
  final void Function(BuildContext context, int at)? onChanged;

  /// Whether the passage's end is on screen: rating waits for it.
  bool get _atEnd => shownLast != null ? shownLast! >= reading.last : page >= env.layout.endPage(reading.last);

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
    if (shownLast case final shown?) return shown >= r.first && shown < r.last ? shown + 1 : null;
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
          title: Text(shownLast == null ? 'Stop at the end of p. $page?' : 'Stop after this ruku?'),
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

  Future<void> _change(BuildContext context) async {
    final r = reading;
    // The ruku that the passage begins in may begin before it.
    final shown = shownFirst;
    final at = shown == null
        ? ayahOnPage(env.layout, page, first: r.first)
        : r.first >= shown && r.first <= shownLast!
        ? r.first
        : shown;
    if (await changeReadingSettings(context, env, r.planId) && context.mounted) onChanged?.call(context, at);
  }

  @override
  Widget build(BuildContext context) {
    final r = reading;
    final stopAt = _stopAt();
    final kind = switch (r) {
      ReviewReading() => 'Review: ',
      SectionReading(:final section) when section.isRead => 'Again: ',
      SectionReading(ahead: true) => 'Ahead: ',
      _ => '',
    };
    return OffersBarButton(
      // Rating is for the whole passage, so it waits for its last page.
      button: !_atEnd
          ? null
          : BarButton(
              id: 'rate_done',
              label: 'Done',
              icon: Icons.check,
              onTap: () => _rate(context, Rating.done),
              choices: [
                BarChoice('rate_easy', 'Easy', Icons.sentiment_satisfied_outlined, () => _rate(context, Rating.easy)),
                BarChoice('rate_hard', 'Hard', Icons.priority_high, () => _rate(context, Rating.hard)),
                BarChoice('rate_done_too', 'Done', Icons.check, () => _rate(context, Rating.done)),
              ],
            ),
      child: ReadingMenu(
        label: shownLast == null ? 'to ${env.layout.endPage(r.last)}' : 'to ${env.layout.keyAt(r.last)}',
        heading:
            '$kind${env.rangeLabel(r.first, r.last)}\n${env.pageLabel(r.first, r.last)}'
            '${_atEnd ? ' · ends ${shownLast == null ? 'on this page' : 'in this ruku'}' : ''}',
        actions: [
          if (stopAt != null) ('stop_here', 'Stop here', () => _stop(context, stopAt)),
          if (onChanged != null) ('how_you_read', 'How you read…', () => _change(context)),
        ],
      ),
    );
  }
}

/// The plan's menu at the end of a reading's top bar: [label] on the bar; in the menu, [heading], then [actions]
/// (key, name, what it does).
class ReadingMenu extends StatelessWidget {
  const ReadingMenu({super.key, required this.label, required this.heading, required this.actions});
  final String label, heading;
  final List<(String, String, VoidCallback)> actions;

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final style = Theme.of(context).appBarTheme.titleTextStyle ?? Theme.of(context).textTheme.titleMedium!;
    return PopupMenuButton<VoidCallback>(
      key: const ValueKey('reading_menu'),
      tooltip: 'This reading',
      onSelected: (go) => go(),
      itemBuilder: (_) => [
        PopupMenuItem(
          enabled: false,
          child: Text(
            heading,
            key: const ValueKey('reading_where'),
            textDirection: TextDirection.ltr,
            style: Theme.of(context).textTheme.bodySmall,
          ),
        ),
        for (final (key, name, go) in actions)
          PopupMenuItem(
            key: ValueKey(key),
            value: go,
            child: Text(name, textDirection: TextDirection.ltr),
          ),
      ],
      child: SizedBox(
        height: 44,
        child: Row(
          mainAxisSize: MainAxisSize.min,
          textDirection: TextDirection.ltr,
          children: [
            Text(
              label,
              key: const ValueKey('reading_to'),
              textDirection: TextDirection.ltr,
              style: style.copyWith(color: pal.accent),
            ),
            Icon(Icons.arrow_drop_down, color: pal.accent),
            const SizedBox(width: 4),
          ],
        ),
      ),
    );
  }
}
