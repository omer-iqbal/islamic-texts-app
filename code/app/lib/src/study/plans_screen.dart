import 'dart:io';

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../settings.dart';
import 'log_screen.dart';
import 'new_plan_screen.dart';
import 'plan_screen.dart';
import 'store.dart';
import 'study.dart';

/// Where backups go on the phone: the shared Downloads folder.
const backupDir = '/storage/emulated/0/Download';

/// Opens a plan: its schedule, or its reading log.
Future<void> openPlan(BuildContext context, StudyEnv env, String planId) async {
  final plan = await env.store.plan(planId);
  if (plan == null || !context.mounted) return;
  // The plan's screens count and open its own mushaf's pages.
  final penv = await env.forMushaf(plan.settings.mushaf);
  if (!context.mounted) return;
  await Navigator.of(context).push(
    SlideFromRight(
      (_) => plan.isLog ? LogPlanScreen(env: penv, planId: planId) : PlanScreen(env: penv, planId: planId),
    ),
  );
}

/// Asks which kind of plan (a schedule, or a free-form reading log), makes
/// it, and opens it.
Future<void> newPlan(BuildContext context, StudyEnv env) async {
  final log = await showModalBottomSheet<bool>(
    context: context,
    builder: (context) => Directionality(
      textDirection: TextDirection.ltr,
      child: SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              key: const ValueKey('new_scheduled'),
              leading: const Icon(Icons.calendar_month_outlined),
              title: const Text('A plan with a schedule'),
              subtitle: const Text('Read a part of the Quran, or all of it, a little each day.'),
              onTap: () => Navigator.of(context).pop(false),
            ),
            ListTile(
              key: const ValueKey('new_log'),
              leading: const Icon(Icons.edit_note),
              title: const Text('A free-form reading log'),
              subtitle: const Text('Read any page or ruku, in any order, and keep a log of it.'),
              onTap: () => Navigator.of(context).pop(true),
            ),
          ],
        ),
      ),
    ),
  );
  if (log == null || !context.mounted) return;
  final id = await Navigator.of(context)
      .push<String>(SlideFromRight((_) => log ? NewLogPlanScreen(env: env) : NewPlanScreen(env: env)));
  if (id != null && context.mounted) await openPlan(context, env, id);
}

/// The study plans, each with today's reading and reviews in one line.
class PlansScreen extends StatefulWidget {
  const PlansScreen({super.key, required this.env, this.backupTo = backupDir, this.pickFile, this.restore});
  final StudyEnv env;
  final String backupTo;

  /// Picks a backup file (the system picker on the phone); null hides Restore.
  final Future<String?> Function()? pickFile;

  /// Replaces the study data with the backup at the path given, adding the
  /// path of any safety copy it makes to the list.
  final Future<void> Function(String source, List<String> saved)? restore;

  @override
  State<PlansScreen> createState() => _PlansScreenState();
}

class _PlansScreenState extends State<PlansScreen> {
  late Future<List<PlanSnapshot>> _plans = _load();

  StudyEnv get env => widget.env;

  Future<List<PlanSnapshot>> _load() async => [for (final p in await env.store.plans()) (await env.planSnapshot(p))!];

  void _reload() {
    if (!mounted) return;
    setState(() {
      _plans = _load();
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
    super.dispose();
  }

  Future<void> _open(String planId) => openPlan(context, env, planId);

  Future<void> _new() => newPlan(context, env);

  Future<void> _backup() async {
    String message;
    try {
      Directory(widget.backupTo).createSync(recursive: true);
      final out = await env.store.exportTo(widget.backupTo, env.today);
      message = 'Saved $out';
    } catch (e) {
      message = 'Backup failed: $e';
    }
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _restore() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => Directionality(
        textDirection: TextDirection.ltr,
        child: AlertDialog(
          title: const Text('Restore from a backup?'),
          content: const Text(
            'Your plans and ratings on this phone are replaced by the backup\'s. '
            'What is here now is saved to Downloads first.',
          ),
          actions: [
            TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Cancel')),
            TextButton(
              key: const ValueKey('restore_yes'),
              onPressed: () => Navigator.of(context).pop(true),
              child: const Text('Choose a backup'),
            ),
          ],
        ),
      ),
    );
    if (ok != true || !mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    final nav = Navigator.of(context);
    String message;
    try {
      final source = await widget.pickFile!();
      if (source == null) return;
      final saved = <String>[];
      await widget.restore!(source, saved);
      message = 'Restored.${saved.isEmpty ? '' : ' What was here before is in ${saved.single}'}';
      // The screens open now hold the old file: back to Home, and Study plans reopens on the new one.
      nav.popUntil((r) => r.isFirst);
    } catch (e) {
      message = 'Not restored: $e';
    }
    messenger.showSnackBar(SnackBar(content: Text(message), duration: const Duration(seconds: 6)));
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: const Text('Study plans', textDirection: TextDirection.ltr),
        actions: [
          IconButton(
            key: const ValueKey('study_backup'),
            tooltip: 'Back up to Downloads',
            icon: const Icon(Icons.save_alt),
            onPressed: _backup,
          ),
          if (widget.pickFile != null && widget.restore != null)
            IconButton(
              key: const ValueKey('study_restore'),
              tooltip: 'Restore from a backup',
              icon: const Icon(Icons.settings_backup_restore),
              onPressed: _restore,
            ),
          ...closeAction(context),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        key: const ValueKey('new_plan_button'),
        onPressed: _new,
        icon: const Icon(Icons.add),
        label: const Text('New plan'),
      ),
      body: Directionality(
        textDirection: TextDirection.ltr,
        child: FutureBuilder<List<PlanSnapshot>>(
          future: _plans,
          builder: (context, snap) {
            final plans = snap.data;
            if (plans == null) return const SizedBox.shrink();
            if (plans.isEmpty) {
              return const Center(
                child: Padding(
                  padding: EdgeInsets.all(32),
                  child: Text(
                    'No plans yet. A plan reads the Quran from where you choose, a little each day, '
                    'and brings back what you rate Easy or Hard.',
                    key: ValueKey('no_plans'),
                    textAlign: TextAlign.center,
                  ),
                ),
              );
            }
            return ListView(
              key: const ValueKey('plans'),
              padding: const EdgeInsets.only(bottom: 88),
              children: [
                for (final s in plans)
                  Card(
                    key: ValueKey('plan_${s.plan.name}'),
                    elevation: 0,
                    color: pal.accent.withValues(alpha: 0.06),
                    margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(12),
                      onTap: () => _open(s.plan.id),
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(s.plan.name, style: theme.titleMedium),
                            const SizedBox(height: 4),
                            Text(_todayLine(s), style: theme.bodyMedium),
                            if (!s.plan.isLog) ...[
                              const SizedBox(height: 8),
                              LinearProgressIndicator(value: s.progress.fraction),
                              const SizedBox(height: 4),
                              Text(progressLine(s), style: theme.bodySmall),
                            ],
                          ],
                        ),
                      ),
                    ),
                  ),
              ],
            );
          },
        ),
      ),
    );
  }

  String _todayLine(PlanSnapshot s) {
    if (s.plan.isLog) {
      final n = s.log.length;
      return n == 0
          ? 'Reading log · nothing logged yet'
          : 'Reading log · $n reading${n == 1 ? '' : 's'}, last ${unitLabel(env, s.log.first.unitKey)} on ${s.log.first.readOn}';
    }
    if (s.plan.paused) return 'Paused';
    final parts = <String>[
      if (s.today.isNotEmpty)
        'Today: ${env.rangeLabel(s.today.first.range.first, s.today.last.range.last)}'
      else
        "Today's reading done",
      if (s.dueCount > 0) '${s.dueCount} to review',
    ];
    return parts.join(' · ');
  }
}
