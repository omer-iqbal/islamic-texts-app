import 'package:material_ui/material_ui.dart';

import '../bar_button.dart';
import '../page_bar.dart';
import '../settings.dart';
import 'plan_day.dart';
import 'plan_settings.dart';
import 'quran_sections.dart';
import 'reading_bar.dart';
import 'reading_settings.dart';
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

  /// The env of the log's mushaf, which the reader can change.
  late StudyEnv env = widget.env;

  Future<PlanSnapshot?> _load() async {
    env = await envOf(widget.env, widget.planId);
    return env.store.snapshot(widget.planId, env.layout, env.today);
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
      await openLogReading(context, env, s.plan.id, ayahOnPage(env.layout, page), page: page);
    } else if (s.plan.settings.unit == StudyUnit.ruku) {
      await _logOne(context, env, s.plan, rukusOnPage(env, page), 'Which ruku on p. $page did you read?');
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
        appBar: PageBar(
          title: Text(s?.plan.name ?? '', textDirection: TextDirection.ltr),
          actions: [
            if (s != null)
              PopupMenuButton<String>(
                key: const ValueKey('plan_menu'),
                onSelected: (a) => a == 'reading' ? changeReadingSettings(context, env, s.plan.id) : _archive(s),
                itemBuilder: (_) => const [
                  PopupMenuItem(
                    value: 'reading',
                    child: Text('How you read…', textDirection: TextDirection.ltr),
                  ),
                  PopupMenuItem(
                    value: 'archive',
                    child: Text('Archive', textDirection: TextDirection.ltr),
                  ),
                ],
              ),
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
          subtitle: Text('Opens it for you to read; log ${ruku ? 'a ruku' : 'each page'} as you finish it.'),
          onTap: () => _page(s, open: true),
        ),
        ListTile(
          key: const ValueKey('log_elsewhere'),
          leading: Icon(Icons.check, color: pal.accent),
          title: Text('Log ${ruku ? 'a ruku' : 'a page'} you read'),
          subtitle: const Text('Read elsewhere: it is logged for today.'),
          onTap: () => _page(s, open: false),
        ),
        ListTile(
          key: const ValueKey('plan_reading'),
          leading: Icon(Icons.chrome_reader_mode_outlined, color: pal.accent),
          title: const Text('How you read'),
          subtitle: Text(readingLine(s.plan.settings)),
          onTap: () => changeReadingSettings(context, env, s.plan.id),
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

/// Logs one of [keys] (rukus, or pages), picked from a sheet that shows each
/// one's history. Each can be logged again.
Future<void> _logOne(BuildContext context, StudyEnv env, StudyPlan plan, List<String> keys, String question) async {
  final history = logHistory(await env.store.readLog(plan.id));
  if (!context.mounted) return;
  final picked = await showModalBottomSheet<String>(
    context: context,
    builder: (context) => Directionality(
      textDirection: TextDirection.ltr,
      child: SafeArea(
        child: ListView(
          key: const ValueKey('log_unit_list'),
          shrinkWrap: true,
          children: [
            ListTile(title: Text(question)),
            for (final k in keys)
              ListTile(
                key: ValueKey('log_unit_$k'),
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
  await env.store.logRead(plan.id, plan.settings.unit.name, picked, env.today);
  env.changed();
}

/// Opens the Quran for log [planId] the way it reads, at ayah [at] (an index), on [page] when given.
Future<void> openLogReading(BuildContext context, StudyEnv env, String planId, int at, {int? page}) async {
  final session = ReadingSession();
  await session.until(_open(context, env, planId, session, at, page));
}

Future<void> _open(
  BuildContext context,
  StudyEnv from,
  String planId,
  ReadingSession session,
  int at,
  int? page,
) async {
  final plan = (await from.store.plan(planId))!;
  final env = await from.forMushaf(plan.settings.mushaf);
  if (!context.mounted) return;
  void changed(BuildContext context, int shown) =>
      session.again = replaceReading(context, (context) => _open(context, env, planId, session, shown, null));
  final open = env.openUnit;
  if (open != null && plan.settings.view == 'contextual') {
    return open(
      context,
      at: at,
      translations: plan.settings.translations,
      mushaf: plan.settings.mushaf,
      bar: (context, first, last) =>
          LogBar(env: env, plan: plan, page: env.layout.startPage(first), ruku: (first, last), onChanged: changed),
    );
  }
  return env.openPage(
    context,
    page: page ?? env.layout.startPage(at),
    bar: (context, shown) => LogBar(env: env, plan: plan, page: shown, onChanged: changed),
  );
}

/// What a free-form plan adds to the bars while reading: at the end of the top
/// bar, how often what is on screen was read, with a menu; in the bar at the
/// foot, a button that logs it as read. It can be logged again.
class LogBar extends StatefulWidget {
  const LogBar({super.key, required this.env, required this.plan, required this.page, this.ruku, this.onChanged});
  final StudyEnv env;
  final StudyPlan plan;
  final int page;

  /// In the contextual view: the first and last ayah (index) of the ruku on screen.
  final (int, int)? ruku;

  /// The reader changed how the log reads: open it anew at the ayah given (an index).
  final void Function(BuildContext context, int at)? onChanged;

  @override
  State<LogBar> createState() => _LogBarState();
}

class _LogBarState extends State<LogBar> {
  StudyEnv get env => widget.env;
  bool get _rukus => widget.plan.settings.unit == StudyUnit.ruku;
  String get _name => _rukus ? 'ruku' : 'page';

  late Future<List<LogEntry>> _log = env.store.readLog(widget.plan.id);

  void _refresh() => setState(() {
    _log = env.store.readLog(widget.plan.id);
  });

  /// What the log can count on this screen, and whether the screen is just that one.
  (List<String>, bool) get _units => switch (widget.ruku) {
    null => _rukus ? (rukusOnPage(env, widget.page), false) : ([pageKey(widget.page)], true),
    (final a, final b) =>
      _rukus
          ? (['${env.layout.keyAt(a)}-${env.layout.keyAt(b)}'], true)
          : ([for (var p = env.layout.startPage(a); p <= env.layout.endPage(b); p++) pageKey(p)], false),
  };

  Future<void> _logIt() async {
    final (keys, whole) = _units;
    if (!whole) {
      await _logOne(context, env, widget.plan, keys, 'Which $_name here did you read?');
    } else {
      await env.store.logRead(widget.plan.id, _name, keys.single, env.today);
      env.changed();
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('${unitLabel(env, keys.single)} logged as read today')));
      }
    }
    if (mounted) _refresh();
  }

  Future<void> _change() async {
    final at = widget.ruku?.$1 ?? ayahOnPage(env.layout, widget.page);
    if (await changeReadingSettings(context, env, widget.plan.id) && mounted) widget.onChanged?.call(context, at);
  }

  @override
  Widget build(BuildContext context) {
    final (keys, whole) = _units;
    return OffersBarButton(
      button: BarButton(id: 'log_page', label: whole ? 'Log' : 'Log…', icon: Icons.check, onTap: _logIt),
      child: FutureBuilder<List<LogEntry>>(
        future: _log,
        builder: (context, snap) {
          final history = logHistory(snap.data ?? const []);
          final times = whole ? history[keys.single]?.$1 ?? 0 : 0;
          return ReadingMenu(
            label: !whole
                ? 'Log'
                : times == 0
                ? 'not read'
                : 'read $times\u00D7',
            heading: [for (final k in keys) '${unitLabel(env, k)}: ${historyLine(history[k])}'].join('\n'),
            actions: [if (widget.onChanged != null) ('how_you_read', 'How you read…', _change)],
          );
        },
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
    appBar: PageBar(title: const Text('New reading log', textDirection: TextDirection.ltr)),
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
