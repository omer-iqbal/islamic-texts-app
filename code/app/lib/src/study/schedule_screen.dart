import 'package:material_ui/material_ui.dart';

import '../page_bar.dart';
import '../settings.dart';
import 'intervals.dart';
import 'plan_day.dart';
import 'reading_bar.dart';
import 'store.dart';
import 'study.dart';

const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/// The whole plan, day by day: what was read on each day, and what each
/// day ahead holds at the plan's pace. Tapping a row reads that section;
/// rating it counts as that section, whichever day it is.
class ScheduleScreen extends StatefulWidget {
  const ScheduleScreen({super.key, required this.env, required this.planId});
  final StudyEnv env;
  final String planId;

  @override
  State<ScheduleScreen> createState() => _ScheduleScreenState();
}

class _ScheduleScreenState extends State<ScheduleScreen> {
  late Future<PlanSnapshot?> _snap = _load();
  Map<String, (Rating, int)> _ratings = const {};
  final _scroll = ScrollController();
  bool _scrolled = false;

  /// The env of the plan's mushaf, which the reader can change while reading.
  late StudyEnv env = widget.env;

  Future<PlanSnapshot?> _load() async {
    env = await envOf(widget.env, widget.planId);
    final snap = await env.store.snapshot(widget.planId, env.layout, env.today);
    _ratings = await env.store.ratings(widget.planId);
    return snap;
  }

  /// Changes a read day's rating, or takes the reading back.
  Future<void> _correct(PlanSnapshot s, PlanSection x, String choice) async {
    if (choice == 'unread') {
      await env.store.markUnread(s.plan.id, x, env.layout);
    } else {
      await env.store.correctRating(s.plan.id, x, Rating.values.byName(choice), env.layout);
    }
    env.changed();
  }

  void _reload() {
    if (!mounted) return;
    setState(() {
      _snap = _load();
    });
  }

  @override
  void initState() {
    super.initState();
    widget.env.addListener(_reload);
  }

  @override
  void dispose() {
    widget.env.removeListener(_reload);
    _scroll.dispose();
    super.dispose();
  }

  static const _rowHeight = 64.0;

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<PlanSnapshot?>(
      future: _snap,
      builder: (context, snap) {
        final s = snap.data;
        return Scaffold(
          appBar: PageBar(title: Text(s == null ? '' : '${s.plan.name}: day by day', textDirection: TextDirection.ltr)),
          body: s == null
              ? const SizedBox.shrink()
              : Directionality(textDirection: TextDirection.ltr, child: _body(context, s)),
        );
      },
    );
  }

  Widget _body(BuildContext context, PlanSnapshot s) {
    final pal = Palette.of(context);
    final today = env.today;
    final rows = planSchedule(s.sections, s.detours, target: s.progress.target, today: today, start: s.plan.startDate);
    final inToday = {for (final x in s.today) x.id};
    // Open on today (or the first day still to read), once.
    final first = rows.indexWhere((r) => !r.section.isRead || !r.day.isBefore(today));
    if (!_scrolled && first > 0) {
      _scrolled = true;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_scroll.hasClients) {
          _scroll.jumpTo((first * _rowHeight).clamp(0, _scroll.position.maxScrollExtent));
        }
      });
    }
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 6),
          child: Text(
            'Days are numbered in the order you read them, with the date you read each. Days ahead are '
            'at the plan\'s pace from ${s.progress.notStarted ? 'its start' : 'today'}'
            '${s.plan.paused ? ' (the plan is paused)' : ''}. Tap one to read it now; '
            'rating it counts as that day\'s reading.',
            style: Theme.of(context).textTheme.bodySmall,
          ),
        ),
        Expanded(
          child: ListView.builder(
            key: const ValueKey('schedule_list'),
            controller: _scroll,
            itemExtent: _rowHeight,
            itemCount: rows.length,
            itemBuilder: (context, i) {
              final r = rows[i];
              final x = r.section;
              final isToday = !x.isRead && inToday.contains(x.id);
              final key = '${env.layout.keyAt(x.range.first)}-${env.layout.keyAt(x.range.last)}';
              final rated = x.isRead ? _ratings[key] : null;
              // Day i + 1 of the queue: read days in the order read, then the days ahead.
              final day = i + 1;
              return ListTile(
                key: ValueKey('sched_${env.layout.keyAt(x.range.first)}'),
                leading: SizedBox(
                  width: 64,
                  child: FittedBox(
                    fit: BoxFit.scaleDown,
                    alignment: Alignment.centerLeft,
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Day $day',
                          style: TextStyle(color: pal.accent, fontWeight: FontWeight.w600),
                        ),
                        Text('${r.day.day} ${_months[r.day.month - 1]}', style: const TextStyle(fontSize: 12)),
                      ],
                    ),
                  ),
                ),
                title: Text(env.rangeLabel(x.range.first, x.range.last)),
                subtitle: Text(
                  '${env.pageLabel(x.range.first, x.range.last)} · ${(x.lines / 15).toStringAsFixed(1)} pages'
                  '${isToday ? ' · today' : ''}'
                  '${rated == null ? '' : ' · ${_ratingNames[rated.$1]}'}',
                ),
                trailing: x.isRead ? _readMenu(s, x, rated, pal) : null,
                onTap: () => openReading(context, env, SectionReading(s.plan.id, x, ahead: !inToday.contains(x.id))),
              );
            },
          ),
        ),
      ],
    );
  }

  static const _ratingNames = {Rating.done: 'Done', Rating.easy: 'Easy', Rating.hard: 'Hard'};

  /// A read day's menu: change its rating or take the reading back, until
  /// it has come back as a review.
  Widget _readMenu(PlanSnapshot s, PlanSection x, (Rating, int)? rated, Palette pal) {
    final key = env.layout.keyAt(x.range.first);
    final icon = Icon(Icons.check, color: pal.accent, semanticLabel: 'read');
    if (rated != null && rated.$2 > 1) {
      return Tooltip(message: 'Reviewed since: rate it when it comes back', child: icon);
    }
    return PopupMenuButton<String>(
      key: ValueKey('sched_menu_$key'),
      tooltip: 'Change the rating',
      icon: icon,
      onSelected: (c) => _correct(s, x, c),
      itemBuilder: (_) => [
        for (final r in Rating.values)
          if (r != rated?.$1)
            PopupMenuItem(
              value: r.name,
              key: ValueKey('rerate_${r.name}'),
              child: Text('Rated ${_ratingNames[r]}', textDirection: TextDirection.ltr),
            ),
        const PopupMenuItem(
          value: 'unread',
          key: ValueKey('rerate_unread'),
          child: Text('Not read yet', textDirection: TextDirection.ltr),
        ),
      ],
    );
  }
}
