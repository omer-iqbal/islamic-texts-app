import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../content.dart';
import '../mushaf.dart';
import '../settings.dart';
import 'contextual_screen.dart';
import 'divisions.dart';

/// Opens the Quran in the view chosen in Settings: the mushaf at [page], or
/// the Contextual view at the unit that holds [surah]:[ayah] (or, given only
/// a page, the page's first ayah). [ayah] given: that ayah is marked.
Future<void> openQuran(
  BuildContext context,
  Content content, {
  required int page,
  int? surah,
  int? ayah,
  bool mark = false,
}) async {
  final settings = Settings.of(context);
  if (settings.readingView == ReadingView.page) {
    await Navigator.of(context).push(
      SlideFromRight(
        (_) => MushafScreen(content: content, page: page, ayah: mark && surah != null ? '$surah:$ayah' : null),
      ),
    );
    return;
  }
  final source = ContextSource.of(content);
  final divisions = await source.divisions();
  final at = surah != null ? source.index.of(surah, ayah ?? 1) : await source.firstAyahOfPage(page);
  if (!context.mounted || divisions.isEmpty || at == null) return;
  final division = divisions.firstWhere((d) => d.id == settings.divisionId, orElse: () => divisions.first);
  final (s, a) = source.index.at(at);
  await openContextual(context, content, division.unitAt(at).key, ayah: mark ? '$s:$a' : null);
}

/// "Continue reading" in the chosen view: the last unit read, or the last page.
/// Null when there is nothing to continue.
({String label, Future<void> Function(BuildContext) open})? continueReading(BuildContext context, Content content) {
  if (Settings.of(context).readingView == ReadingView.contextual) {
    final key = lastUnitKey(content), label = lastUnitLabel(content);
    if (key != null && label != null) {
      return (label: label, open: (context) => openContextual(context, content, key));
    }
  }
  final page = content.lastPage;
  if (page == null) return null;
  return (
    label: 'page $page',
    open: (context) => Navigator.of(context).push(SlideFromRight((_) => MushafScreen(content: content, page: page))),
  );
}
