import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../page_bar.dart';
import '../settings.dart';
import 'daily_progress.dart';
import 'intervals.dart';
import 'plan_day.dart';
import 'study.dart';

const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/// What each rating is called here, in the order of the columns.
const _names = {Rating.done: 'Done', Rating.easy: 'Easy', Rating.hard: 'Difficult'};

/// Blue, aqua and orange: told apart with every kind of colour vision, on light and on dark paper.
Color _color(BuildContext context, Rating r) => Color(
  Theme.of(context).brightness == Brightness.dark
      ? const {Rating.done: 0xFF338CED, Rating.easy: 0xFF00A888, Rating.hard: 0xFFE76624}[r]!
      : const {Rating.done: 0xFF257DE0, Rating.easy: 0xFF00B894, Rating.hard: 0xFFF47230}[r]!,
);

/// A plan's daily progress: a chart of the pages reviewed by each day, and under it the numbers.
class ReportScreen extends StatefulWidget {
  const ReportScreen({super.key, required this.env, required this.planId});
  final StudyEnv env;
  final String planId;

  @override
  State<ReportScreen> createState() => _ReportScreenState();
}

class _ReportScreenState extends State<ReportScreen> {
  late final Future<(String, List<DayProgress>)> _report = _load();

  /// The day whose numbers stand over the chart; null: the last one.
  DayProgress? _shown;

  Future<(String, List<DayProgress>)> _load() async {
    final env = await envOf(widget.env, widget.planId);
    final name = (await env.store.plan(widget.planId))?.name ?? '';
    return (name, dailyProgress(await env.store.ratingLog(widget.planId), env.layout));
  }

  @override
  Widget build(BuildContext context) => FutureBuilder(
    future: _report,
    builder: (context, snap) => Scaffold(
      appBar: PageBar(
        title: Text(snap.data == null ? '' : '${snap.data!.$1}: daily progress', textDirection: TextDirection.ltr),
      ),
      body: Directionality(
        textDirection: TextDirection.ltr,
        child: switch (snap.data?.$2) {
          null => const SizedBox.shrink(),
          [] => const Padding(
            padding: EdgeInsets.all(16),
            child: Text('Nothing is rated yet. Each day on which you rate a passage is listed here.'),
          ),
          final days => _body(context, days),
        },
      ),
    ),
  );

  Widget _body(BuildContext context, List<DayProgress> days) {
    final theme = Theme.of(context).textTheme;
    final shown = _shown ?? days.last;
    return ListView.builder(
      key: const ValueKey('report'),
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      itemCount: days.length + 2,
      itemBuilder: (context, i) {
        if (i == 0) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '${dayKey(shown.day)}: ${pagesText(shown.total)} pages reviewed',
                key: const ValueKey('report_shown'),
                style: theme.titleSmall,
              ),
              const SizedBox(height: 6),
              // The chart's legend, with the numbers of the day tapped.
              Wrap(
                spacing: 16,
                runSpacing: 4,
                children: [
                  for (final MapEntry(key: r, value: name) in _names.entries)
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: 12,
                          height: 12,
                          decoration: BoxDecoration(color: _color(context, r), borderRadius: BorderRadius.circular(3)),
                        ),
                        const SizedBox(width: 6),
                        Text('$name ${pagesText(shown.of(r))}', key: ValueKey('report_shown_${r.name}')),
                      ],
                    ),
                ],
              ),
              const SizedBox(height: 12),
              _Chart(
                days: everyDay(days, widget.env.today),
                shown: shown.day,
                onTap: (d) => setState(() => _shown = d),
              ),
              const SizedBox(height: 16),
            ],
          );
        }
        if (i == 1) {
          return _row(const [
            'Date',
            'Total pages reviewed',
            'Pages done',
            'Pages easy',
            'Pages difficult',
          ], theme.labelMedium?.copyWith(color: Palette.of(context).accent));
        }
        final d = days[days.length + 1 - i]; // the newest first
        return _row(key: ValueKey('report_${dayKey(d.day)}'), [
          dayKey(d.day),
          pagesText(d.total),
          for (final r in _names.keys) pagesText(d.of(r)),
        ], theme.bodyMedium?.copyWith(fontFeatures: const [FontFeature.tabularFigures()]));
      },
    );
  }

  Widget _row(List<String> cells, TextStyle? style, {Key? key}) => Container(
    key: key,
    padding: const EdgeInsets.symmetric(vertical: 10),
    decoration: BoxDecoration(
      border: Border(bottom: BorderSide(color: Palette.of(context).ink.withValues(alpha: 0.12))),
    ),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        for (final (i, c) in cells.indexed)
          Expanded(
            flex: i == 0 ? 5 : 4,
            child: Padding(
              padding: EdgeInsets.only(left: i == 0 ? 0 : 10), // headings side by side stay apart
              child: Text(c, style: style, textAlign: i == 0 ? TextAlign.left : TextAlign.right),
            ),
          ),
      ],
    ),
  );
}

/// One bar for each day, the newest at the right: the pages done, easy and difficult on top of each other. Tapping a
/// day shows its numbers; older days are scrolled to.
class _Chart extends StatelessWidget {
  const _Chart({required this.days, required this.shown, required this.onTap});
  final List<DayProgress> days;
  final DateTime shown;
  final void Function(DayProgress) onTap;

  static const _height = 180.0, _slot = 28.0, _bar = 18.0, _foot = 36.0, _head = 8.0;

  /// The pages between two lines of the scale: 1, 2 or 5, or ten times that.
  static int step(double pages) {
    for (var s = 1; ; s *= 10) {
      for (final x in [s, 2 * s, 5 * s]) {
        if (pages / x <= 4) return x;
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final ink = Palette.of(context).ink;
    final small = Theme.of(context).textTheme.labelSmall?.copyWith(color: ink.withValues(alpha: 0.7));
    final most = days.map((d) => d.total).reduce(math.max) / 10;
    final by = step(most), lines = math.max(1, (most / by).ceil());
    final perPage = _height / (lines * by);
    return SizedBox(
      height: _head + _height + _foot,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 30,
            height: _head + _height + 8,
            child: Stack(
              clipBehavior: Clip.none,
              children: [
                for (var n = 0; n <= lines; n++)
                  Positioned(
                    right: 6,
                    bottom: n * by * perPage,
                    child: Text('${n * by}', style: small),
                  ),
              ],
            ),
          ),
          Expanded(
            child: Stack(
              children: [
                for (var n = 0; n <= lines; n++)
                  Positioned(
                    left: 0,
                    right: 0,
                    top: _head + _height - n * by * perPage,
                    child: Container(height: 1, color: ink.withValues(alpha: n == 0 ? 0.35 : 0.1)),
                  ),
                ListView.builder(
                  key: const ValueKey('report_chart'),
                  scrollDirection: Axis.horizontal,
                  reverse: true,
                  itemExtent: _slot,
                  itemCount: days.length,
                  itemBuilder: (context, i) => _day(context, days.length - 1 - i, perPage, small),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _day(BuildContext context, int i, double perPage, TextStyle? small) {
    final d = days[i];
    final parts = [
      for (final r in _names.keys.toList().reversed)
        if (d.of(r) > 0) r,
    ];
    final month = i == 0 || d.day.day == 1;
    return Semantics(
      button: true,
      label:
          '${dayKey(d.day)}: ${pagesText(d.total)} pages, '
          '${[for (final r in _names.keys) '${_names[r]} ${pagesText(d.of(r))}'].join(', ')}',
      excludeSemantics: true,
      child: GestureDetector(
        key: ValueKey('report_bar_${dayKey(d.day)}'),
        behavior: HitTestBehavior.opaque,
        onTap: () => onTap(d),
        child: Container(
          color: d.day == shown ? Palette.of(context).ink.withValues(alpha: 0.08) : null,
          child: Column(
            children: [
              const SizedBox(height: _head),
              SizedBox(
                height: _height,
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.end,
                  children: [
                    for (final (n, r) in parts.indexed)
                      Container(
                        key: ValueKey('report_part_${dayKey(d.day)}_${r.name}'),
                        width: _bar,
                        // The gap of 2 between the parts is taken from the part above it.
                        margin: EdgeInsets.only(bottom: n == parts.length - 1 ? 0 : 2),
                        height: math.max(1, d.of(r) / 10 * perPage - (n == parts.length - 1 ? 0 : 2)),
                        decoration: BoxDecoration(
                          color: _color(context, r),
                          borderRadius: n == 0 ? const BorderRadius.vertical(top: Radius.circular(4)) : null,
                        ),
                      ),
                  ],
                ),
              ),
              // Smaller where the phone's own text size would not fit under a bar.
              SizedBox(
                height: _foot,
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  alignment: Alignment.topCenter,
                  child: Column(
                    children: [
                      const SizedBox(height: 4),
                      Text('${d.day.day}', style: small),
                      if (month) Text(_months[d.day.month - 1], style: small),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
