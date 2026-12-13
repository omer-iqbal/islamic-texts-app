import 'package:material_ui/material_ui.dart';

import '../settings.dart';
import 'plans_screen.dart';
import 'store.dart';
import 'study.dart';

/// "Today: First 1–10 · 3 to review", or null when the plan has nothing today.
String? todayWork(StudyEnv env, PlanSnapshot s) {
  if (s.plan.isLog || s.plan.paused) return null;
  final parts = [
    if (s.today.isNotEmpty) env.rangeLabel(s.today.first.range.first, s.today.last.range.last),
    if (s.dueCount > 0) '${s.dueCount} to review',
  ];
  return parts.isEmpty ? null : parts.join(' · ');
}

/// Home's study section: a heading that opens the plans, with a "+" for a
/// new plan, and under it one tile for each plan with reading or reviews
/// today. Without a study file (widget tests without SQLite) only the
/// heading shows.
class StudyHomeSection extends StatefulWidget {
  const StudyHomeSection({super.key, required this.env, required this.openPlans});

  /// The study env, asked again after each return to Home (a restore replaces it).
  final Future<StudyEnv> Function() env;

  /// Opens the list of plans.
  final Future<void> Function(BuildContext context) openPlans;

  @override
  State<StudyHomeSection> createState() => _StudyHomeSectionState();
}

class _StudyHomeSectionState extends State<StudyHomeSection> {
  StudyEnv? _env;
  List<PlanSnapshot> _plans = const [];

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  @override
  void dispose() {
    _env?.removeListener(_refresh);
    super.dispose();
  }

  Future<void> _refresh() async {
    StudyEnv env;
    List<PlanSnapshot> plans;
    try {
      env = await widget.env();
      plans = [for (final p in await env.store.plans()) ?(await env.store.snapshot(p.id, env.layout, env.today))];
    } catch (_) {
      return; // no study file here: the heading alone
    }
    if (!mounted) return;
    if (!identical(env, _env)) {
      _env?.removeListener(_refresh);
      env.addListener(_refresh);
    }
    setState(() {
      _env = env;
      _plans = plans;
    });
  }

  /// Runs [go], then reads the plans again (the env may be a new one).
  Future<void> _then(Future<void> Function() go) async {
    await go();
    await _refresh();
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    final env = _env;
    final today = [
      if (env != null)
        for (final s in _plans)
          if (todayWork(env, s) case final work?) (s, work),
    ];
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Card(
        key: const ValueKey('home_study'),
        elevation: 0,
        color: pal.accent.withValues(alpha: 0.06),
        margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
        child: Column(
          children: [
            ListTile(
              contentPadding: const EdgeInsets.only(left: 20, right: 8),
              leading: Icon(Icons.event_note_outlined, color: pal.accent),
              title: const Text('Study plans'),
              subtitle: Text(
                env == null || _plans.isEmpty
                    ? "Today's reading and reviews"
                    : today.isEmpty
                    ? "Nothing more today"
                    : 'Today',
              ),
              trailing: env == null
                  ? null
                  : IconButton(
                      key: const ValueKey('home_new_plan'),
                      tooltip: 'New plan',
                      icon: Icon(Icons.add, color: pal.accent),
                      onPressed: () => _then(() => newPlan(context, env)),
                    ),
              onTap: () => _then(() => widget.openPlans(context)),
            ),
            for (final (s, work) in today)
              ListTile(
                key: ValueKey('home_today_${s.plan.name}'),
                contentPadding: const EdgeInsets.only(left: 72, right: 16),
                title: Text(s.plan.name, style: theme.titleSmall),
                subtitle: Text(work),
                trailing: Icon(Icons.chevron_right, color: pal.accent),
                onTap: () => _then(() => openPlan(context, env!, s.plan.id)),
              ),
          ],
        ),
      ),
    );
  }
}
