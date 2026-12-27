import 'package:material_ui/material_ui.dart';

import '../settings.dart';
import 'plan_settings.dart';
import 'study.dart';

/// How a plan reads: mushaf pages (Arabic only), or ruku by ruku with the
/// translations chosen here (none: Arabic only). Used when a plan is made
/// and from its menu; the plan keeps its own copy.
class ReadingSettingsControl extends StatefulWidget {
  const ReadingSettingsControl({
    super.key,
    required this.env,
    required this.value,
    required this.onChanged,
    this.chooseMushaf = true,
    this.made = false,
  });
  final StudyEnv env;

  /// Offer the mushaf too: not for a log that has pages of one in it.
  final bool chooseMushaf;

  /// The plan is made, and its days are cut.
  final bool made;
  final PlanSettings value;
  final ValueChanged<PlanSettings> onChanged;

  @override
  State<ReadingSettingsControl> createState() => _ReadingSettingsControlState();
}

class _ReadingSettingsControlState extends State<ReadingSettingsControl> {
  late final Future<List<(String, String)>> _choices = widget.env.translations?.call() ?? Future.value(const []);

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    final v = widget.value;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (widget.chooseMushaf && widget.env.loadMushaf != null) ...[
          SegmentedButton<String>(
            key: const ValueKey('plan_mushaf'),
            segments: const [
              ButtonSegment(value: 'madinah', label: Text('Madinah, 604 pages')),
              ButtonSegment(value: 'indopak', label: Text('IndoPak, 610 pages')),
            ],
            selected: {v.mushaf},
            onSelectionChanged: (s) => widget.onChanged(v.copyWith(mushaf: s.first)),
          ),
          if (widget.made) ...[
            const SizedBox(height: 4),
            Text(
              'Each day keeps its verses. To cut what is left on the other mushaf\'s pages, use Re-plan… after.',
              style: theme.bodySmall,
            ),
          ],
          const SizedBox(height: 8),
        ],
        SegmentedButton<String>(
          key: const ValueKey('plan_view'),
          segments: [
            const ButtonSegment(value: 'page', label: Text('Mushaf pages')),
            if (widget.env.openUnit != null) const ButtonSegment(value: 'contextual', label: Text('Ruku by ruku')),
          ],
          selected: {v.view},
          onSelectionChanged: (s) => widget.onChanged(v.copyWith(view: s.first)),
        ),
        const SizedBox(height: 4),
        Text(
          v.view == 'page'
              ? 'The mushaf, Arabic only, page by page.'
              : 'A ruku at a time, each ayah with the translations chosen here; none chosen: Arabic only.',
          style: theme.bodySmall,
        ),
        if (v.view == 'contextual')
          FutureBuilder<List<(String, String)>>(
            future: _choices,
            builder: (context, snap) => Wrap(
              spacing: 6,
              children: [
                for (final (id, name) in snap.data ?? const <(String, String)>[])
                  FilterChip(
                    key: ValueKey('plan_tr_$id'),
                    label: Text(name),
                    selected: v.translations.contains(id),
                    onSelected: (on) => widget.onChanged(
                      v.copyWith(
                        translations: on ? [...v.translations, id] : [...v.translations.where((t) => t != id)],
                      ),
                    ),
                  ),
              ],
            ),
          ),
        Text(
          'These are this plan\'s own: changing the app\'s settings, or another plan\'s, does not change them.',
          style: theme.bodySmall,
        ),
      ],
    );
  }
}

/// Asks for a plan's new reading settings; pops with them, or null.
/// A plan that begins to read ruku by ruku begins with the translations
/// ticked in the app's settings.
Future<PlanSettings?> askReadingSettings(
  BuildContext context,
  StudyEnv env,
  PlanSettings current, {
  bool chooseMushaf = true,
  bool log = false,
}) {
  final app = context.getInheritedWidgetOfExactType<SettingsScope>()?.notifier;
  return showDialog<PlanSettings>(
    context: context,
    builder: (context) {
      var value = current;
      PlanSettings filled(PlanSettings v) => v.view == 'contextual' && value.view != 'contextual' && app != null
          ? v.copyWith(translations: List.of(app.contextTranslations))
          : v;
      return Directionality(
        textDirection: TextDirection.ltr,
        child: StatefulBuilder(
          builder: (context, setState) => AlertDialog(
            title: const Text('How this plan reads'),
            content: SingleChildScrollView(
              child: ReadingSettingsControl(
                env: env,
                value: value,
                chooseMushaf: chooseMushaf,
                made: !log,
                onChanged: (v) => setState(() => value = filled(v)),
              ),
            ),
            actions: [
              TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
              TextButton(
                key: const ValueKey('reading_settings_ok'),
                onPressed: () => Navigator.of(context).pop(value),
                child: const Text('Save'),
              ),
            ],
          ),
        ),
      );
    },
  );
}

/// Asks how plan [planId] reads, and keeps the answer in the plan; true if it changed. A log's pages are of one
/// mushaf, so once it has any, the log keeps that one.
Future<bool> changeReadingSettings(BuildContext context, StudyEnv env, String planId) async {
  final plan = await env.store.plan(planId);
  if (plan == null) return false;
  final hasPages = plan.isLog && (await env.store.readLog(planId)).any((e) => e.unitKey.startsWith('page:'));
  if (!context.mounted) return false;
  final v = await askReadingSettings(context, env, plan.settings, chooseMushaf: !hasPages, log: plan.isLog);
  if (v == null || v == plan.settings) return false;
  await env.store.setSettings(planId, v.view == 'contextual' ? v : v.copyWith(translations: const []));
  env.changed();
  return true;
}

/// How a plan reads, in a line: "Mushaf pages, Madinah".
String readingLine(PlanSettings s) =>
    '${s.view == 'contextual' ? 'Ruku by ruku' : 'Mushaf pages'}, ${s.mushaf == 'indopak' ? 'IndoPak' : 'Madinah'}';
