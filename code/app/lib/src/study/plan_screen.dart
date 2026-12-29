import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../page_bar.dart';
import '../settings.dart';
import 'intervals.dart';
import 'plan_day.dart';
import 'quran_sections.dart';
import 'reading_bar.dart';
import 'reading_settings.dart';
import 'report_screen.dart';
import 'schedule_screen.dart';
import 'store.dart';
import 'study.dart';

/// One line of a plan's state: "12 of 302 days read · 2 days ahead · ends 2027-10-08".
/// Days count as a queue: each passage read is the next day read.
String progressLine(PlanSnapshot s) {
  final p = s.progress;
  if (p.finished) return 'Finished';
  final total = s.sections.length;
  if (p.notStarted) return 'Starts ${dayKey(p.start)} · $total days · ends ${dayKey(p.endDate)}';
  final read = s.sections.where((x) => x.isRead).length;
  final ahead = p.daysAhead;
  final pace = ahead == 0
      ? 'on schedule'
      : ahead > 0
      ? '$ahead day${ahead == 1 ? '' : 's'} ahead'
      : '${-ahead} day${ahead == -1 ? '' : 's'} behind';
  return '${s.plan.paused ? 'Paused · ' : ''}$read of $total days read · $pace · ends ${dayKey(p.endDate)}';
}

/// A plan's day: today's reading (open detours first), the reviews due,
/// the detours, and the plan's settings.
class PlanScreen extends StatefulWidget {
  const PlanScreen({super.key, required this.env, required this.planId});
  final StudyEnv env;
  final String planId;

  @override
  State<PlanScreen> createState() => _PlanScreenState();
}

class _PlanScreenState extends State<PlanScreen> {
  late Future<PlanSnapshot?> _snap = _load();

  /// The env of the plan's mushaf, which the reader can change.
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

  Future<void> _addDetour(PlanSnapshot s) async {
    final r = await showDialog<_DetourChoice>(
      context: context,
      builder: (_) => _DetourDialog(env: env),
    );
    if (r == null) return;
    await env.store.addDetour(s.plan.id, r.firstKey, r.lastKey, env.layout, label: r.label);
    env.changed();
  }

  Future<void> _ratePassage(PlanSnapshot s) async {
    final r = await showDialog<_DetourChoice>(
      context: context,
      builder: (_) => _DetourDialog(env: env, rate: true),
    );
    if (r == null || r.rating == null) return;
    await env.store.ratePassage(s.plan.id, r.firstKey, r.lastKey, r.rating!, env.layout, env.today);
    env.changed();
  }

  /// Reads on past today's share, one section after another: rating one
  /// opens the next, and going back without rating stops.
  Future<void> _readOn() async {
    var s = await _load();
    while (s != null && s.today.isEmpty && s.next != null) {
      final x = s.next!;
      if (!mounted) return;
      await openReading(context, env, SectionReading(s.plan.id, x, ahead: true));
      s = await _load();
      final rated = s?.sections.any((y) => y.id == x.id && y.isRead) ?? false;
      if (!rated) return;
    }
  }

  /// Re-plans what is left: keep the end date, keep the pace, a new end
  /// date or a new pace. What was read stays as it is.
  Future<void> _replan(PlanSnapshot s) async {
    final days = await showDialog<int>(
      context: context,
      builder: (_) => _ReplanDialog(env: env, progress: s.progress),
    );
    if (days == null) return;
    await env.store.replan(s.plan.id, env.layout, days: days, today: env.today);
    env.changed();
  }

  /// Changes how the plan reads. A plan cut strictly by pages, now in another mushaf, is asked whether to cut what is
  /// left on that one's pages; without, each day keeps its verses.
  Future<void> _howYouRead(PlanSnapshot s) async {
    if (!await changeReadingSettings(context, env, s.plan.id)) return;
    final now = await _load();
    if (now == null || !mounted) return;
    final other = now.plan.settings.mushaf != s.plan.settings.mushaf;
    if (other && s.plan.division == Division.strict && !now.progress.finished) await _replan(now);
  }

  Future<void> _moveUp(List<StoredDetour> open, int i) async {
    final ids = [for (final d in open) d.id];
    ids.insert(i - 1, ids.removeAt(i));
    await env.store.reorderDetours(ids);
    env.changed();
  }

  Future<void> _menu(PlanSnapshot s, String action) async {
    final id = s.plan.id;
    switch (action) {
      case 'pause':
        await env.store.pause(id, env.today);
      case 'resume':
        await env.store.resume(id, env.today);
      case 'reading':
        await _howYouRead(s);
        return;
      case 'replan':
        await _replan(s);
        return;
      case 'archive':
        final ok = await showDialog<bool>(
          context: context,
          builder: (context) => Directionality(
            textDirection: TextDirection.ltr,
            child: AlertDialog(
              title: const Text('Archive this plan?'),
              content: const Text('It leaves the list. Its ratings stay in the study file and in backups.'),
              actions: [
                TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Cancel')),
                TextButton(
                  key: const ValueKey('archive_yes'),
                  onPressed: () => Navigator.of(context).pop(true),
                  child: const Text('Archive'),
                ),
              ],
            ),
          ),
        );
        if (ok != true) return;
        await env.store.archive(id);
        env.changed();
        if (mounted) Navigator.of(context).pop();
        return;
    }
    env.changed();
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<PlanSnapshot?>(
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
                  onSelected: (a) => _menu(s, a),
                  itemBuilder: (_) => [
                    if (s.plan.paused)
                      const PopupMenuItem(
                        value: 'resume',
                        child: Text('Resume', textDirection: TextDirection.ltr),
                      )
                    else
                      const PopupMenuItem(
                        value: 'pause',
                        child: Text('Pause', textDirection: TextDirection.ltr),
                      ),
                    const PopupMenuItem(
                      value: 'reading',
                      child: Text('How you read…', textDirection: TextDirection.ltr),
                    ),
                    if (!s.progress.finished)
                      const PopupMenuItem(
                        value: 'replan',
                        child: Text('Re-plan…', textDirection: TextDirection.ltr),
                      ),
                    const PopupMenuItem(
                      value: 'archive',
                      child: Text('Archive', textDirection: TextDirection.ltr),
                    ),
                  ],
                ),
            ],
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
    final theme = Theme.of(context).textTheme;
    final inDetour = {
      for (final x in s.today)
        for (final d in s.detours)
          if (d.holds(x.range)) x.id: d,
    };
    Widget header(String text) => Padding(
      padding: const EdgeInsets.fromLTRB(16, 18, 16, 4),
      child: Text(text, style: theme.titleSmall?.copyWith(color: pal.accent)),
    );
    return ListView(
      key: const ValueKey('plan_body'),
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
          child: LinearProgressIndicator(value: s.progress.fraction, minHeight: 6),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
          child: Text(progressLine(s), key: const ValueKey('plan_progress'), style: theme.bodySmall),
        ),
        ListTile(
          key: const ValueKey('plan_schedule'),
          leading: Icon(Icons.calendar_view_day_outlined, color: pal.accent),
          title: const Text('The whole plan, day by day'),
          subtitle: const Text('Check each day\'s pages and ayahs, or read any day now.'),
          onTap: () =>
              Navigator.of(context).push(SlideFromRight((_) => ScheduleScreen(env: env, planId: widget.planId))),
        ),
        ListTile(
          key: const ValueKey('plan_report'),
          leading: Icon(Icons.bar_chart, color: pal.accent),
          title: const Text('Daily progress'),
          subtitle: const Text('The pages reviewed by each day: done, easy and difficult.'),
          onTap: () => Navigator.of(context).push(SlideFromRight((_) => ReportScreen(env: env, planId: widget.planId))),
        ),
        ListTile(
          key: const ValueKey('plan_reading'),
          leading: Icon(Icons.chrome_reader_mode_outlined, color: pal.accent),
          title: const Text('How you read'),
          subtitle: Text(readingLine(s.plan.settings)),
          onTap: () => _howYouRead(s),
        ),
        if (!s.plan.paused && s.progress.daysAhead < 0)
          ListTile(
            key: const ValueKey('behind'),
            leading: Icon(Icons.update, color: pal.accent),
            title: Text('${-s.progress.daysAhead} day${s.progress.daysAhead == -1 ? '' : 's'} behind'),
            subtitle: const Text('Catch up with Read on, or re-plan what is left.'),
            trailing: TextButton(
              key: const ValueKey('replan_open'),
              onPressed: () => _replan(s),
              child: const Text('Re-plan…'),
            ),
          ),
        header('Today'),
        if (s.plan.paused)
          const ListTile(title: Text('Paused. Resume from the menu to read on.'))
        else if (s.progress.notStarted)
          ListTile(
            key: const ValueKey('not_started'),
            title: Text('The plan starts on ${dayKey(s.progress.start)}.'),
            subtitle: const Text('Its days are listed in "The whole plan, day by day".'),
          )
        else if (s.today.isEmpty)
          ListTile(
            key: const ValueKey('today_done'),
            title: Text(s.progress.finished ? 'The whole plan is read.' : "Today's reading is done."),
          ),
        if (!s.plan.paused && s.today.isEmpty && s.next != null)
          ListTile(
            key: const ValueKey('read_on'),
            leading: Icon(Icons.fast_forward_outlined, color: pal.accent),
            title: const Text('Read on'),
            subtitle: Text(
              'Next: ${env.rangeLabel(s.next!.range.first, s.next!.range.last)} · '
              '${env.pageLabel(s.next!.range.first, s.next!.range.last)}. '
              'Each one you rate opens the next; go back to stop.',
            ),
            onTap: _readOn,
          ),
        for (final x in s.today)
          ListTile(
            key: ValueKey('today_${env.layout.keyAt(x.range.first)}'),
            leading: Icon(inDetour[x.id] == null ? Icons.menu_book_outlined : Icons.alt_route, color: pal.accent),
            title: Text(env.rangeLabel(x.range.first, x.range.last)),
            subtitle: Text(
              '${env.pageLabel(x.range.first, x.range.last)} · ${(x.lines / 15).toStringAsFixed(1)} pages'
              '${inDetour[x.id] == null ? '' : ' · detour${inDetour[x.id]!.label.isEmpty ? '' : ': ${inDetour[x.id]!.label}'}'}',
            ),
            onTap: () => openReading(context, env, SectionReading(s.plan.id, x)),
          ),
        if (s.due.isNotEmpty) header('To review (${s.due.length})'),
        for (final d in s.due) _dueTile(context, s, d),
        header('Detours'),
        for (final (i, d) in s.detours.indexed)
          ListTile(
            key: ValueKey('detour_${d.firstKey}'),
            leading: Icon(Icons.alt_route, color: pal.accent),
            title: Text(env.rangeLabel(d.first, d.last)),
            subtitle: d.label.isEmpty ? null : Text(d.label),
            trailing: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (i > 0)
                  IconButton(
                    key: ValueKey('detour_up_${d.firstKey}'),
                    tooltip: 'Read this first',
                    icon: const Icon(Icons.arrow_upward),
                    onPressed: () => _moveUp(s.detours, i),
                  ),
                IconButton(
                  key: ValueKey('detour_end_${d.firstKey}'),
                  tooltip: 'End this detour (its unread part waits for the plan)',
                  icon: const Icon(Icons.close),
                  onPressed: () async {
                    await env.store.endDetour(d.id);
                    env.changed();
                  },
                ),
              ],
            ),
          ),
        ListTile(
          key: const ValueKey('add_detour'),
          leading: const Icon(Icons.add),
          title: const Text('Study a passage now'),
          subtitle: const Text('A detour: read it first, then the plan goes on. What you read is skipped later.'),
          onTap: () => _addDetour(s),
        ),
        ListTile(
          key: const ValueKey('rate_passage'),
          leading: const Icon(Icons.check),
          title: const Text('Rate a passage you read'),
          subtitle: const Text('Read outside the plan, in a class or with a friend: it counts as read.'),
          onTap: () => _ratePassage(s),
        ),
        const SizedBox(height: 24),
      ],
    );
  }

  Widget _dueTile(BuildContext context, PlanSnapshot s, DueItem d) {
    final (a, b) = env.parseRange(d.targetKey);
    final focus = [
      for (final k in d.focus)
        () {
          final i = env.layout.indexOf(k);
          final note = s.notes[k];
          return '${env.layout.ayahs[i].ayah}${note == null ? '' : ' ($note)'}';
        }(),
    ];
    return ListTile(
      key: ValueKey('due_${d.targetKey}'),
      leading: Icon(d.lastRating == 'hard' ? Icons.priority_high : Icons.replay, color: Palette.of(context).accent),
      title: Text(env.rangeLabel(a, b)),
      subtitle: Text(
        '${env.pageLabel(a, b)} · ${d.kind == 'ruku' ? 'ruku' : 'reading'} rated ${d.lastRating ?? ''}'
        '${focus.isEmpty ? '' : ' · hard: ${focus.join(', ')}'}',
      ),
      onTap: () => openReading(context, env, ReviewReading(s.plan.id, d, a, b)),
    );
  }
}

class _DetourChoice {
  const _DetourChoice(this.firstKey, this.lastKey, this.label, {this.rating});
  final String firstKey, lastKey, label;
  final Rating? rating;
}

/// Picks a passage: a surah and an ayah range in it (the whole surah by default).
/// With [rate], it asks how the passage went instead of for a note.
class _DetourDialog extends StatefulWidget {
  const _DetourDialog({required this.env, this.rate = false});
  final StudyEnv env;
  final bool rate;

  @override
  State<_DetourDialog> createState() => _DetourDialogState();
}

class _DetourDialogState extends State<_DetourDialog> {
  int _surah = 1;
  final _from = TextEditingController(text: '1');
  late final _to = TextEditingController(text: '${_count(1)}');
  final _label = TextEditingController();

  int _count(int surah) => widget.env.surahs[surah - 1].ayahCount;

  @override
  void dispose() {
    _from.dispose();
    _to.dispose();
    _label.dispose();
    super.dispose();
  }

  (int, int)? get _range {
    final a = int.tryParse(_from.text.trim()), b = int.tryParse(_to.text.trim());
    if (a == null || b == null || a < 1 || b < a || b > _count(_surah)) return null;
    return (a, b);
  }

  @override
  Widget build(BuildContext context) {
    final r = _range;
    return Directionality(
      textDirection: TextDirection.ltr,
      child: AlertDialog(
        title: Text(widget.rate ? 'Rate a passage you read' : 'Study a passage now'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<int>(
                key: const ValueKey('detour_surah'),
                initialValue: _surah,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Surah'),
                items: [
                  for (final s in widget.env.surahs)
                    DropdownMenuItem(value: s.id, child: Text('${s.id}. ${s.nameLatin}')),
                ],
                onChanged: (v) => setState(() {
                  _surah = v ?? 1;
                  _from.text = '1';
                  _to.text = '${_count(_surah)}';
                }),
              ),
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      key: const ValueKey('detour_from'),
                      controller: _from,
                      keyboardType: TextInputType.number,
                      decoration: const InputDecoration(labelText: 'From ayah'),
                      onChanged: (_) => setState(() {}),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: TextField(
                      key: const ValueKey('detour_to'),
                      controller: _to,
                      keyboardType: TextInputType.number,
                      decoration: InputDecoration(labelText: 'To ayah (of ${_count(_surah)})'),
                      onChanged: (_) => setState(() {}),
                    ),
                  ),
                ],
              ),
              if (!widget.rate)
                TextField(
                  key: const ValueKey('detour_label'),
                  controller: _label,
                  decoration: const InputDecoration(labelText: 'Note (optional), e.g. with a friend'),
                )
              else ...[
                const SizedBox(height: 20),
                Row(
                  children: [
                    for (final rating in Rating.values)
                      Expanded(
                        child: Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 3),
                          child: FilledButton.tonal(
                            key: ValueKey('passage_${rating.name}'),
                            style: FilledButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 4)),
                            onPressed: r == null
                                ? null
                                : () =>
                                      Navigator.of(context)
                                          .pop(_DetourChoice('$_surah:${r.$1}', '$_surah:${r.$2}', '', rating: rating)),
                            child: Text('${rating.name[0].toUpperCase()}${rating.name.substring(1)}'),
                          ),
                        ),
                      ),
                  ],
                ),
              ],
            ],
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
          if (!widget.rate)
            TextButton(
              key: const ValueKey('detour_ok'),
              onPressed: r == null
                  ? null
                  : () =>
                        Navigator.of(context)
                            .pop(_DetourChoice('$_surah:${r.$1}', '$_surah:${r.$2}', _label.text.trim())),
              child: const Text('Study now'),
            ),
        ],
      ),
    );
  }
}

/// How to re-plan what is left; pops with the number of days for it.
class _ReplanDialog extends StatefulWidget {
  const _ReplanDialog({required this.env, required this.progress});
  final StudyEnv env;
  final PlanProgress progress;

  @override
  State<_ReplanDialog> createState() => _ReplanDialogState();
}

enum _Replan { keepEnd, keepPace, endDate, pages }

class _ReplanDialogState extends State<_ReplanDialog> {
  _Replan _how = _Replan.keepEnd;
  late DateTime _end = addDays(widget.env.today, 30);
  final _pages = TextEditingController(text: '2');

  @override
  void dispose() {
    _pages.dispose();
    super.dispose();
  }

  DateTime get _today => widget.env.today;
  int get _unread => widget.progress.unreadLines;

  /// Days for the unread part under each choice (null: not possible).
  int? _days(_Replan how) {
    final p = widget.progress;
    switch (how) {
      case _Replan.keepEnd:
        final d = daysBetween(_today, p.scheduledEnd) + 1;
        return d >= 1 ? d : null;
      case _Replan.keepPace:
        return p.target <= 0 ? null : (_unread / p.target).ceil().clamp(1, 1 << 30);
      case _Replan.endDate:
        final d = daysBetween(_today, _end) + 1;
        return d >= 1 ? d : null;
      case _Replan.pages:
        final v = double.tryParse(_pages.text.trim());
        return v == null || v <= 0 ? null : daysForPages(_unread, v);
    }
  }

  /// "2.3 pages a day, ends 2027-10-07".
  String _line(_Replan how) {
    final d = _days(how);
    if (d == null) return how == _Replan.keepEnd ? 'The end date has passed.' : 'Not possible.';
    return '${(_unread / d / 15).toStringAsFixed(1)} pages a day, ends ${dayKey(addDays(_today, d - 1))}';
  }

  @override
  Widget build(BuildContext context) {
    Widget option(_Replan how, String title, {Widget? extra}) => RadioListTile<_Replan>(
      key: ValueKey('replan_${how.name}'),
      contentPadding: EdgeInsets.zero,
      value: how,
      // ignore: deprecated_member_use
      groupValue: _how,
      // ignore: deprecated_member_use
      onChanged: (v) => setState(() => _how = v!),
      title: Text(title),
      subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(_line(how)), ?extra]),
    );
    return Directionality(
      textDirection: TextDirection.ltr,
      child: AlertDialog(
        title: const Text('Re-plan what is left'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                'What you have read stays as it is. The rest, ${(_unread / 15).toStringAsFixed(1)} pages, '
                'is cut again from today.',
                style: Theme.of(context).textTheme.bodySmall,
              ),
              option(_Replan.keepEnd, 'Keep the end date (${dayKey(widget.progress.scheduledEnd)})'),
              option(_Replan.keepPace, 'Keep the daily amount'),
              option(
                _Replan.endDate,
                'A new end date',
                extra: TextButton(
                  key: const ValueKey('replan_pick_end'),
                  onPressed: () async {
                    final d = await showDatePicker(
                      context: context,
                      initialDate: _end,
                      firstDate: _today,
                      lastDate: addDays(_today, 10 * 366),
                    );
                    if (d != null) setState(() => _end = d);
                  },
                  child: Text('Choose: ${dayKey(_end)}'),
                ),
              ),
              option(
                _Replan.pages,
                'A new daily amount',
                extra: TextField(
                  key: const ValueKey('replan_pages'),
                  controller: _pages,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: const InputDecoration(labelText: 'Pages a day'),
                  onChanged: (_) => setState(() {}),
                ),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
          TextButton(
            key: const ValueKey('replan_ok'),
            onPressed: _days(_how) == null ? null : () => Navigator.of(context).pop(_days(_how)),
            child: const Text('Re-plan'),
          ),
        ],
      ),
    );
  }
}
