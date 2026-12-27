import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../content.dart';
import '../contextual/contextual_screen.dart';
import '../contextual/divisions.dart';
import '../mushaf.dart';
import '../mushaf_choice/edition.dart';
import 'home_section.dart';
import 'plans_screen.dart';
import 'store.dart';
import 'study.dart';

/// The mushaf screen for a plan: [page] of the plan's own [mushaf] (its
/// layout counts that mushaf's pages), whatever Settings chooses.
MushafScreen studyMushafScreen(
  Content content, {
  required int page,
  String? ayah,
  StudyBar? bar,
  String mushaf = 'madinah',
}) => MushafScreen(
  content: content,
  page: page,
  ayah: ayah,
  bar: bar,
  edition: MushafEdition.fromName(mushaf) ?? MushafEdition.madinah,
);

/// Opens mushaf [mushaf] for the study screens, with what they add to the bars.
OpenPage mushafOpener(Content content, [String mushaf = 'madinah']) =>
    (context, {required page, ayah, bar}) =>
        Navigator.of(context)
            .push(SlideFromRight((_) => studyMushafScreen(content, page: page, ayah: ayah, bar: bar, mushaf: mushaf)));

/// Opens the contextual view for plans that read ruku by ruku: the ruku
/// holding ayah index `at`, with what the plan adds to the bars.
OpenUnit contextualOpener(Content content) =>
    (context, {required at, translations, mushaf = 'madinah', required bar}) async {
      final divisions = await ContextSource.of(content).divisions();
      if (!context.mounted || divisions.isEmpty) return;
      final ruku = divisions.firstWhere((d) => d.id == 'ruku', orElse: () => divisions.first);
      // The plan's own translations: never written to Settings, and Settings changes don't reach them.
      await openContextual(
        context,
        content,
        ruku.unitAt(at).key,
        translations: translations,
        edition: MushafEdition.fromName(mushaf) ?? MushafEdition.madinah,
        bar: (c, unit) => bar(c, unit.first, unit.last),
      );
    };

Future<StudyEnv> _studyEnv(Content content) => Study.env(
  content,
  mushafOpener(content),
  openUnit: contextualOpener(content),
  openerFor: (m) => mushafOpener(content, m),
  translations: () async => [
    for (final t in await ContextSource.of(content).translations()) (t.id, '${t.translator} (${t.language})'),
  ],
);

/// Home's way in: opens study.sqlite on first use, then the plans.
Future<void> openStudy(BuildContext context, Content content) async {
  final StudyEnv env;
  try {
    env = await _studyEnv(content);
  } on StudyStoreTooNew catch (e) {
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
    }
    return;
  }
  if (context.mounted) {
    await Navigator.of(context).push(
      SlideFromRight(
        (_) => PlansScreen(
          env: env,
          pickFile: pickFile,
          restore: (source, saved) => Study.restore(source, backupDir, env.today, saved: saved),
        ),
      ),
    );
  }
}

/// Home's study section: today's reading for each plan, and a new plan.
Widget studyHome(Content content) =>
    StudyHomeSection(env: () => _studyEnv(content), openPlans: (c) => openStudy(c, content));

const _files = MethodChannel('mushaf_study/files');

/// The system file picker (MainActivity.kt): the path of a copy of the chosen file, or null.
Future<String?> pickFile() => _files.invokeMethod<String>('pickFile');

/// "Unfamiliar" on a word, for a vocabulary plan later. Hidden if the
/// study file cannot be opened (as in widget tests without SQLite).
class UnfamiliarButton extends StatefulWidget {
  const UnfamiliarButton({super.key, required this.wordKey, this.store});
  final String wordKey;
  final Future<StudyStore>? store;

  @override
  State<UnfamiliarButton> createState() => _UnfamiliarButtonState();
}

class _UnfamiliarButtonState extends State<UnfamiliarButton> {
  StudyStore? _store;
  bool? _on;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final store = await (widget.store ?? Study.store());
      final on = await store.hasMark(widget.wordKey, 'unfamiliar');
      if (mounted) {
        setState(() {
          _store = store;
          _on = on;
        });
      }
    } catch (_) {
      // no study file here: the button stays hidden
    }
  }

  Future<void> _toggle() async {
    final on = !(_on ?? false);
    await _store!.setMark(widget.wordKey, 'unfamiliar', on);
    if (!mounted) return;
    setState(() => _on = on);
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(content: Text(on ? 'Marked unfamiliar' : 'Unmarked'), duration: const Duration(seconds: 1)),
      );
  }

  @override
  Widget build(BuildContext context) {
    if (_store == null) return const SizedBox.shrink();
    return IconButton(
      key: const ValueKey('unfamiliar'),
      tooltip: _on! ? 'Unfamiliar (tap to unmark)' : 'Mark unfamiliar',
      icon: Icon(_on! ? Icons.flag : Icons.outlined_flag),
      onPressed: _toggle,
    );
  }
}
