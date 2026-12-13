import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../settings.dart';
import 'intervals.dart';
import 'plan_day.dart';
import 'plan_settings.dart';
import 'quran_sections.dart';
import 'reading_settings.dart';
import 'study.dart';

/// Parses "3, 7, 14, 30" into days; null if any entry is not a positive whole number.
List<int>? parseDays(String text) {
  final parts = text.split(RegExp(r'[,\s]+')).where((s) => s.isNotEmpty).toList();
  if (parts.isEmpty) return null;
  final out = <int>[];
  for (final s in parts) {
    final n = int.tryParse(s);
    if (n == null || n <= 0) return null;
    out.add(n);
  }
  return out;
}

/// A new Quran plan: where it starts, how fast it goes, whether days follow
/// with the text (surahs, rukus) or strictly by pages, and the intervals Easy and Hard bring a passage back on.
/// Pops with the new plan's id.
class NewPlanScreen extends StatefulWidget {
  const NewPlanScreen({super.key, required this.env});
  final StudyEnv env;

  @override
  State<NewPlanScreen> createState() => _NewPlanScreenState();
}

class _NewPlanScreenState extends State<NewPlanScreen> {
  final _name = TextEditingController(text: 'Quran');
  final _amount = TextEditingController(text: '2');
  final _hard = TextEditingController(text: Intervals.standard.hard.join(', '));
  final _easy = TextEditingController(text: Intervals.standard.easy.join(', '));
  int _surah = 1;
  late DateTime _start = env.today;
  bool _byPages = true;
  bool _ruku = true;
  bool _saving = false;

  /// The plan's own reading settings; translations copied from the app's settings once.
  PlanSettings _settings = const PlanSettings();
  bool _copied = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_copied) return;
    _copied = true;
    final app = context.dependOnInheritedWidgetOfExactType<SettingsScope>()?.notifier;
    if (app != null) {
      _setSettings(_settings.copyWith(translations: List.of(app.contextTranslations), mushaf: app.mushaf.name));
    }
  }

  /// The env of the plan's mushaf: its pages size the days and cut them.
  late StudyEnv _penv = env;

  Future<void> _setSettings(PlanSettings v) async {
    if (mounted) setState(() => _settings = v);
    final penv = await env.forMushaf(v.mushaf);
    if (mounted && _settings.mushaf == v.mushaf) setState(() => _penv = penv);
  }

  StudyEnv get env => widget.env;

  @override
  void initState() {
    super.initState();
    for (final c in [_amount, _hard, _easy, _name]) {
      c.addListener(() => setState(() {}));
    }
  }

  @override
  void dispose() {
    for (final c in [_name, _amount, _hard, _easy]) {
      c.dispose();
    }
    super.dispose();
  }

  double? get _amountValue {
    final v = double.tryParse(_amount.text.trim());
    if (v == null || v <= 0) return null;
    if (!_byPages && v != v.roundToDouble()) return null;
    return v;
  }

  int? get _days {
    final v = _amountValue;
    if (v == null) return null;
    return _byPages ? daysForPages(_penv.layout.totalLines, v) : v.round();
  }

  String? get _problem {
    if (_name.text.trim().isEmpty) return 'Give the plan a name.';
    if (_amountValue == null) return _byPages ? 'Pages a day: a number above 0.' : 'Days: a whole number above 0.';
    if (_days! > _penv.layout.length) return 'At most ${_penv.layout.length} days (one ayah a day).';
    if (parseDays(_hard.text) == null) return 'Hard intervals: days, like 3, 7, 14, 30.';
    if (parseDays(_easy.text) == null) return 'Easy intervals: days, like 30, 90, 365.';
    return null;
  }

  Future<void> _create() async {
    if (_problem != null || _saving) return;
    setState(() => _saving = true);
    final plan = await env.store.createQuranPlan(
      _penv.layout,
      name: _name.text.trim(),
      startKey: '$_surah:1',
      days: _byPages ? null : _days,
      pagesPerDay: _byPages ? _amountValue : null,
      division: _ruku ? Division.flexible : Division.strict,
      intervals: Intervals(hard: parseDays(_hard.text)!, easy: parseDays(_easy.text)!),
      settings: _settings.view == 'contextual' ? _settings : _settings.copyWith(translations: const []),
      startDate: _start,
    );
    env.changed();
    if (mounted) Navigator.of(context).pop(plan.id);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    final days = _days;
    final problem = _problem;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: const Text('New Quran plan', textDirection: TextDirection.ltr),
        actions: closeAction(context),
      ),
      body: Directionality(
        textDirection: TextDirection.ltr,
        child: ListView(
          key: const ValueKey('new_plan'),
          padding: const EdgeInsets.all(16),
          children: [
            TextField(
              key: const ValueKey('plan_name'),
              controller: _name,
              decoration: const InputDecoration(labelText: 'Name'),
            ),
            const SizedBox(height: 16),
            DropdownButtonFormField<int>(
              key: const ValueKey('plan_start'),
              initialValue: _surah,
              isExpanded: true,
              decoration: const InputDecoration(labelText: 'Start at surah'),
              items: [
                for (final s in env.surahs) DropdownMenuItem(value: s.id, child: Text('${s.id}. ${s.nameLatin}')),
              ],
              onChanged: (v) => setState(() => _surah = v ?? 1),
            ),
            const SizedBox(height: 4),
            Text('The plan reads on to the end and then from al-Fatihah up to here.', style: theme.bodySmall),
            ListTile(
              key: const ValueKey('plan_start_date'),
              contentPadding: EdgeInsets.zero,
              title: const Text('First day'),
              subtitle: Text(_start == env.today ? 'Today, ${dayKey(_start)}' : dayKey(_start)),
              trailing: const Icon(Icons.edit_calendar_outlined),
              onTap: () async {
                final d = await showDatePicker(
                  context: context,
                  initialDate: _start,
                  firstDate: env.today,
                  lastDate: addDays(env.today, 5 * 366),
                );
                if (d != null) setState(() => _start = DateTime(d.year, d.month, d.day));
              },
            ),
            const SizedBox(height: 8),
            SegmentedButton<bool>(
              key: const ValueKey('plan_pace_kind'),
              segments: const [
                ButtonSegment(value: true, label: Text('Pages a day')),
                ButtonSegment(value: false, label: Text('Finish in days')),
              ],
              selected: {_byPages},
              onSelectionChanged: (s) => setState(() {
                _byPages = s.first;
                _amount.text = _byPages ? '2' : '365';
              }),
            ),
            const SizedBox(height: 8),
            TextField(
              key: const ValueKey('plan_amount'),
              controller: _amount,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(labelText: _byPages ? 'Pages a day' : 'Days'),
            ),
            const SizedBox(height: 8),
            SwitchListTile(
              key: const ValueKey('plan_ruku'),
              contentPadding: EdgeInsets.zero,
              title: const Text('Follow the text'),
              subtitle: const Text(
                'Days end with a surah or a ruku where they can, and a short surah is read on one day. '
                'Off: strictly even, every day ending at a page end.',
              ),
              value: _ruku,
              onChanged: (v) => setState(() => _ruku = v),
            ),
            const SizedBox(height: 8),
            Text('How you read', style: theme.titleSmall),
            const SizedBox(height: 6),
            ReadingSettingsControl(env: env, value: _settings, onChanged: _setSettings, chooseMushaf: true),
            const SizedBox(height: 8),
            Text('Intervals (days)', style: theme.titleSmall),
            TextField(
              key: const ValueKey('plan_hard'),
              controller: _hard,
              decoration: const InputDecoration(labelText: 'Hard: comes back after'),
            ),
            TextField(
              key: const ValueKey('plan_easy'),
              controller: _easy,
              decoration: const InputDecoration(labelText: 'Easy: comes back after'),
            ),
            const SizedBox(height: 8),
            Text('Done never comes back in this plan.', style: theme.bodySmall),
            const SizedBox(height: 16),
            Text(
              problem ??
                  '$days days, finishing ${dayKey(addDays(_start, days! - 1))} '
                      '(about ${(_penv.layout.totalLines / days / 15).toStringAsFixed(1)} pages a day).',
              key: const ValueKey('plan_preview'),
              style: theme.bodyMedium?.copyWith(color: problem == null ? null : Theme.of(context).colorScheme.error),
            ),
            const SizedBox(height: 16),
            FilledButton(
              key: const ValueKey('plan_create'),
              onPressed: problem == null && !_saving ? _create : null,
              child: const Text('Create plan'),
            ),
          ],
        ),
      ),
    );
  }
}
