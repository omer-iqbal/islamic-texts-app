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

/// The mushaf whose pages the study layout counts (layout.dart reads the
/// Madinah `word` table). Plans open this one whatever Settings chooses,
/// until a plan can have an IndoPak layout of its own.
const studyEdition = MushafEdition.madinah;

/// The mushaf screen for the study screens: [page] of [studyEdition], with their bar under it.
MushafScreen studyMushafScreen(Content content, {required int page, String? ayah, StudyBar? bar}) =>
    MushafScreen(content: content, page: page, ayah: ayah, bar: bar, edition: studyEdition);

/// Opens the mushaf for the study screens, with their bar under the page.
OpenPage mushafOpener(Content content) =>
    (context, {required page, ayah, bar}) =>
        Navigator.of(context).push(SlideFromRight((_) => studyMushafScreen(content, page: page, ayah: ayah, bar: bar)));

/// Opens the contextual view for plans that read ruku by ruku: the ruku
/// holding ayah index `at`, with the plan's bar under each ruku.
OpenUnit contextualOpener(Content content) => (context, {required at, translations, required bar}) async {
  final divisions = await ContextSource.of(content).divisions();
  if (!context.mounted || divisions.isEmpty) return;
  final ruku = divisions.firstWhere((d) => d.id == 'ruku', orElse: () => divisions.first);
  // The plan's own translations wait for openContextual's per-call setting (contextual session).
  await openContextual(context, content, ruku.unitAt(at).key, bar: (c, unit) => bar(c, unit.first, unit.last));
};

Future<StudyEnv> _studyEnv(Content content) => Study.env(
  content,
  mushafOpener(content),
  openUnit: contextualOpener(content),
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
