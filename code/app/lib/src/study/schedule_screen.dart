import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../settings.dart';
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
  final _scroll = ScrollController();
  bool _scrolled = false;

  StudyEnv get env => widget.env;

  Future<PlanSnapshot?> _load() => env.store.snapshot(widget.planId, env.layout, env.today);

  void _reload() {
    if (!mounted) return;
    setState(() {
      _snap = _load();
    });
  }

  @override
  void initState() {
    super.initState();
    env.addListener(_reload);
  }

  @override
  void dispose() {
    env.removeListener(_reload);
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
          appBar: AppBar(
            automaticallyImplyLeading: false,
            title: Text(s == null ? '' : '${s.plan.name}: day by day', textDirection: TextDirection.ltr),
            actions: closeAction(context),
          ),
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
    final rows = planSchedule(s.sections, s.detours, target: s.progress.target, today: today);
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
            'Read days show when you read them. Days ahead are at the plan\'s pace from today'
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
              final day = daysBetween(s.plan.startDate, r.day) + 1;
              final newDay = i == 0 || rows[i - 1].day != r.day;
              return ListTile(
                key: ValueKey('sched_${env.layout.keyAt(x.range.first)}'),
                leading: SizedBox(
                  width: 64,
                  child: newDay
                      ? FittedBox(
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
                        )
                      : null,
                ),
                title: Text(env.rangeLabel(x.range.first, x.range.last)),
                subtitle: Text(
                  '${env.pageLabel(x.range.first, x.range.last)} · ${(x.lines / 15).toStringAsFixed(1)} pages'
                  '${isToday ? ' · today' : ''}',
                ),
                trailing: x.isRead ? Icon(Icons.check, color: pal.accent, semanticLabel: 'read') : null,
                onTap: () => openReading(context, env, SectionReading(s.plan.id, x, ahead: !inToday.contains(x.id))),
              );
            },
          ),
        ),
      ],
    );
  }
}
