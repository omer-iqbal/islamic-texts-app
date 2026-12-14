import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../settings.dart';
import 'plan_day.dart';
import 'plan_settings.dart';
import 'quran_sections.dart';
import 'store.dart';
import 'study.dart';

/// A free-form plan's unit key for page [page].
String pageKey(int page) => 'page:$page';

/// "p. 128", or a ruku as its range label.
String unitLabel(StudyEnv env, String unitKey) {
  if (unitKey.startsWith('page:')) return 'p. ${unitKey.substring(5)}';
  final (a, b) = env.parseRange(unitKey);
  return env.rangeLabel(a, b);
}

/// "read 2 times, last 2026-12-01" or "not read yet".
String historyLine((int, String)? h) =>
    h == null ? 'not read yet' : 'read ${h.$1 == 1 ? 'once' : '${h.$1} times'}, last ${h.$2}';

/// The rukus with any ayah on page [page], as range keys (6:1-6:10).
List<String> rukusOnPage(StudyEnv env, int page) {
  final l = env.layout;
  final out = <String>[];
  for (var i = 0; i < l.length; i++) {
    if (l.startPage(i) > page) break;
    if (l.endPage(i) < page) continue;
    final (a, b) = rukuRange(l.ayahs, i);
    final key = '${l.keyAt(a)}-${l.keyAt(b)}';
    if (!out.contains(key)) out.add(key);
  }
  return out;
}

/// A free-form plan: what was read on which day, how much of the mushaf
/// that covers, and a way to read a page and log it.
class LogPlanScreen extends StatefulWidget {
  const LogPlanScreen({super.key, required this.env, required this.planId});
  final StudyEnv env;
  final String planId;

  @override
  State<LogPlanScreen> createState() => _LogPlanScreenState();
}

class _LogPlanScreenState extends State<LogPlanScreen> {
  late Future<PlanSnapshot?> _snap = _load();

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
    super.dispose();
  }

  int get _pages => env.layout.endPage(env.layout.length - 1);

  /// Asks for a page; opens it (true) or logs it without opening (false).
  Future<void> _page(PlanSnapshot s, {required bool open}) async {
    final page = await showDialog<int>(
      context: context,
      builder: (_) => _PageDialog(pages: _pages, open: open),
    );
    if (page == null || !mounted) return;
    if (open) {
      await env.openPage(
        context,
        page: page,
        bar: (context, shown) => LogBar(env: env, plan: s.plan, page: shown),
      );
    } else if (s.plan.settings.unit == StudyUnit.ruku) {
      await _logRukus(context, env, s.plan, page);
    } else {
      await env.store.logRead(s.plan.id, 'page', pageKey(page), env.today);
      env.changed();
    }
  }

  Future<void> _archive(PlanSnapshot s) async {
    await env.store.archive(s.plan.id);
    env.changed();
    if (mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<PlanSnapshot?>(
    future: _snap,
    builder: (context, snap) {
      final s = snap.data;
      return Scaffold(
        appBar: AppBar(
          automaticallyImplyLeading: false,
          title: Text(s?.plan.name ?? '', textDirection: TextDirection.ltr),
          actions: [
            if (s != null)
              PopupMenuButton<String>(
                key: const ValueKey('plan_menu'),
                onSelected: (_) => _archive(s),
                itemBuilder: (_) => const [
                  PopupMenuItem(
                    value: 'archive',
                    child: Text('Archive', textDirection: TextDirection.ltr),
                  ),
                ],
              ),
            ...closeAction(context),
          ],
        ),
        body: s == null ? const SizedBox.shrink() : Directionality(textDirection: TextDirection.ltr, child: _body(s)),
      );
    },
  );

  Widget _body(PlanSnapshot s) {
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    final ruku = s.plan.settings.unit == StudyUnit.ruku;
    final history = logHistory(s.log);
    final total = ruku ? env.layout.ayahs.last.ruku : _pages;
    final days = <String, List<LogEntry>>{};
    for (final e in s.log) {
      (days[e.readOn] ??= []).add(e);
    }
    Widget header(String text) => Padding(
      padding: const EdgeInsets.fromLTRB(16, 18, 16, 4),
      child: Text(text, style: theme.titleSmall?.copyWith(color: pal.accent)),
    );
    return ListView(
      key: const ValueKey('log_body'),
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
          child: LinearProgressIndicator(value: total == 0 ? 0 : history.length / total, minHeight: 6),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
          child: Text(
            '${history.length} of $total ${ruku ? 'rukus' : 'pages'} read · '
            '${s.log.length} reading${s.log.length == 1 ? '' : 's'} logged',
            key: const ValueKey('log_coverage'),
            style: theme.bodySmall,
          ),
        ),
        ListTile(
          key: const ValueKey('log_open'),
          leading: Icon(Icons.menu_book_outlined, color: pal.accent),
          title: const Text('Read a page'),
          subtitle: Text('Opens the mushaf; log ${ruku ? 'a ruku' : 'each page'} as you finish it.'),
          onTap: () => _page(s, open: true),
        ),
        ListTile(
          key: const ValueKey('log_elsewhere'),
          leading: Icon(Icons.check, color: pal.accent),
          title: Text('Log ${ruku ? 'a ruku' : 'a page'} you read'),
          subtitle: const Text('Read elsewhere: it is logged for today.'),
          onTap: () => _page(s, open: false),
        ),
        header('Read so far'),
        if (s.log.isEmpty) const ListTile(title: Text('Nothing logged yet.')),
        for (final day in days.keys) ...[
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
            child: Text(day == dayKey(env.today) ? 'Today, $day' : day, style: theme.labelLarge),
          ),
          for (final e in days[day]!)
            ListTile(
              key: ValueKey('log_${e.id}'),
              dense: true,
              title: Text(unitLabel(env, e.unitKey)),
              subtitle: Text(historyLine(history[e.unitKey])),
              trailing: IconButton(
                key: ValueKey('unlog_${e.unitKey}_$day'),
                tooltip: 'Take this back (logged by mistake)',
                icon: const Icon(Icons.undo),
                onPressed: () async {
                  await env.store.unlog(e.id);
                  env.changed();
                },
              ),
            ),
        ],
        const SizedBox(height: 24),
      ],
    );
  }
}

/// Logs one of the rukus on [page], picked from a sheet that shows each
/// one's history. Rukus can be logged again.
Future<void> _logRukus(BuildContext context, StudyEnv env, StudyPlan plan, int page) async {
  final history = logHistory(await env.store.readLog(plan.id));
  if (!context.mounted) return;
  final rukus = rukusOnPage(env, page);
  final picked = await showModalBottomSheet<String>(
    context: context,
    builder: (context) => Directionality(
      textDirection: TextDirection.ltr,
      child: SafeArea(
        child: ListView(
          key: const ValueKey('log_ruku_list'),
          shrinkWrap: true,
          children: [
            ListTile(title: Text('Which ruku on p. $page did you read?')),
            for (final k in rukus)
              ListTile(
                key: ValueKey('log_ruku_$k'),
                title: Text(unitLabel(env, k)),
                subtitle: Text(historyLine(history[k])),
                onTap: () => Navigator.of(context).pop(k),
              ),
          ],
        ),
      ),
    ),
  );
  if (picked == null) return;
  await env.store.logRead(plan.id, 'ruku', picked, env.today);
  env.changed();
}

/// The bar under the mushaf in a free-form plan: the page's history and a
/// button to log it (or a ruku on it) as read. It can be logged again.
class LogBar extends StatefulWidget {
  const LogBar({super.key, required this.env, required this.plan, required this.page});
  final StudyEnv env;
  final StudyPlan plan;
  final int page;

  @override
  State<LogBar> createState() => _LogBarState();
}

class _LogBarState extends State<LogBar> {
  late Future<List<LogEntry>> _log = widget.env.store.readLog(widget.plan.id);

  void _refresh() => setState(() {
    _log = widget.env.store.readLog(widget.plan.id);
  });

  Future<void> _logIt() async {
    final env = widget.env;
    if (widget.plan.settings.unit == StudyUnit.ruku) {
      await _logRukus(context, env, widget.plan, widget.page);
    } else {
      await env.store.logRead(widget.plan.id, 'page', pageKey(widget.page), env.today);
      env.changed();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('p. ${widget.page} logged as read today')));
      }
    }
    if (mounted) _refresh();
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final ruku = widget.plan.settings.unit == StudyUnit.ruku;
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Material(
        color: pal.accent.withValues(alpha: 0.08),
        child: SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 6, 10, 6),
            child: Row(
              children: [
                Expanded(
                  child: FutureBuilder<List<LogEntry>>(
                    future: _log,
                    builder: (context, snap) {
                      final h = logHistory(snap.data ?? const []);
                      return Text(
                        ruku
                            ? '${widget.plan.name}: rukus on p. ${widget.page}'
                            : 'p. ${widget.page}: ${historyLine(h[pageKey(widget.page)])}',
                        key: const ValueKey('log_history'),
                        style: Theme.of(context).textTheme.bodySmall,
                        overflow: TextOverflow.ellipsis,
                        maxLines: 2,
                      );
                    },
                  ),
                ),
                FilledButton.tonal(
                  key: const ValueKey('log_page'),
                  onPressed: _logIt,
                  child: Text(ruku ? 'Log a ruku…' : 'Log as read'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Asks for a page number (1..[pages]).
class _PageDialog extends StatefulWidget {
  const _PageDialog({required this.pages, required this.open});
  final int pages;
  final bool open;

  @override
  State<_PageDialog> createState() => _PageDialogState();
}

class _PageDialogState extends State<_PageDialog> {
  final _page = TextEditingController();

  @override
  void dispose() {
    _page.dispose();
    super.dispose();
  }

  int? get _value {
    final v = int.tryParse(_page.text.trim());
    return v != null && v >= 1 && v <= widget.pages ? v : null;
  }

  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: AlertDialog(
      title: Text(widget.open ? 'Read a page' : 'Which page did you read?'),
      content: TextField(
        key: const ValueKey('log_page_number'),
        controller: _page,
        autofocus: true,
        keyboardType: TextInputType.number,
        decoration: InputDecoration(labelText: 'Page (1-${widget.pages})'),
        onChanged: (_) => setState(() {}),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
        TextButton(
          key: const ValueKey('log_page_ok'),
          onPressed: _value == null ? null : () => Navigator.of(context).pop(_value),
          child: Text(widget.open ? 'Open' : 'Next'),
        ),
      ],
    ),
  );
}

/// Makes a free-form plan: a name and what it logs (pages or rukus).
/// Pops with the new plan's id.
class NewLogPlanScreen extends StatefulWidget {
  const NewLogPlanScreen({super.key, required this.env});
  final StudyEnv env;

  @override
  State<NewLogPlanScreen> createState() => _NewLogPlanScreenState();
}

class _NewLogPlanScreenState extends State<NewLogPlanScreen> {
  final _name = TextEditingController(text: 'Reading log');
  StudyUnit _unit = StudyUnit.page;
  late final String _mushaf =
      context.getInheritedWidgetOfExactType<SettingsScope>()?.notifier?.mushaf.name ?? 'madinah';

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _create() async {
    final env = widget.env;
    if (_name.text.trim().isEmpty) return;
    final plan = await env.store.createLogPlan(
      name: _name.text.trim(),
      // Pages of the mushaf chosen in Settings, kept by the log whatever Settings chooses later.
      settings: PlanSettings(unit: _unit, mushaf: _mushaf),
      startDate: env.today,
    );
    env.changed();
    if (mounted) Navigator.of(context).pop(plan.id);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      automaticallyImplyLeading: false,
      title: const Text('New reading log', textDirection: TextDirection.ltr),
      actions: closeAction(context),
    ),
    body: Directionality(
      textDirection: TextDirection.ltr,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(
            key: const ValueKey('log_name'),
            controller: _name,
            decoration: const InputDecoration(labelText: 'Name'),
          ),
          const SizedBox(height: 16),
          const Text('Log what you read by'),
          const SizedBox(height: 8),
          SegmentedButton<StudyUnit>(
            key: const ValueKey('log_unit'),
            segments: const [
              ButtonSegment(value: StudyUnit.page, label: Text('Page')),
              ButtonSegment(value: StudyUnit.ruku, label: Text('Ruku')),
            ],
            selected: {_unit},
            onSelectionChanged: (v) => setState(() => _unit = v.first),
          ),
          const SizedBox(height: 8),
          Text(
            'No schedule: read any page or ruku, in any order, and log it. The log keeps what you read on '
            'which day, shows what you have read before, and lets you read it again.',
            style: Theme.of(context).textTheme.bodySmall,
          ),
          const SizedBox(height: 24),
          FilledButton(key: const ValueKey('log_create'), onPressed: _create, child: const Text('Start the log')),
        ],
      ),
    ),
  );
}
