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
  final at = surah != null ? source.index.of(surah, ayah ?? 1) : await source.firstAyahOfPage(page, content.edition);
  if (!context.mounted || divisions.isEmpty || at == null) return;
  final division = divisions.firstWhere((d) => d.id == settings.divisionId, orElse: () => divisions.first);
  final (s, a) = source.index.at(at);
  await openContextual(context, content, division.unitAt(at).key, ayah: mark ? '$s:$a' : null);
}

/// Where "Continue reading" goes: a unit of the Contextual view, or a page
/// opened in the chosen view (in the Contextual view, the ruku of the
/// page's first ayah).
sealed class ContinueTarget {
  const ContinueTarget(this.label);
  final String label;
}

class ContinueUnit extends ContinueTarget {
  const ContinueUnit(this.key, super.label);
  final String key;
}

class ContinuePage extends ContinueTarget {
  ContinuePage(this.page) : super('page $page');
  final int page;
}

/// The last unit read in the Contextual view, else the last page; null when there is neither.
ContinueTarget? continueTarget(ReadingView view, {String? unitKey, String? unitLabel, int? page}) {
  if (view == ReadingView.contextual && unitKey != null && unitLabel != null) return ContinueUnit(unitKey, unitLabel);
  return page == null ? null : ContinuePage(page);
}

/// "Continue reading" for the surah list, in the view chosen in Settings.
ContinueTarget? continueReading(BuildContext context, Content content) => continueTarget(
  Settings.of(context).readingView,
  unitKey: lastUnitKey(content),
  unitLabel: lastUnitLabel(content),
  page: content.lastPage,
);

Future<void> openContinue(BuildContext context, Content content, ContinueTarget target) => switch (target) {
  ContinueUnit(:final key) => openContextual(context, content, key),
  ContinuePage(:final page) => openQuran(context, content, page: page),
};
