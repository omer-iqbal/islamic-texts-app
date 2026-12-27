import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../content.dart';
import '../mushaf.dart';
import '../mushaf_choice/edition.dart';
import '../settings.dart';
import 'contextual_screen.dart';
import 'divisions.dart';

/// Opens the Quran in the view chosen in Settings: the mushaf at [page], or
/// the Contextual view at the unit that holds [surah]:[ayah] (or, given only
/// a page, the page's first ayah). [ayah] given: that ayah is marked.
/// The view changes with Settings while it is open ([QuranReader]).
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
        (_) => QuranReader(
          content: content,
          start: PagePlace(page, ayah: mark && surah != null ? '$surah:$ayah' : null),
        ),
      ),
    );
    return;
  }
  final source = ContextSource.of(content);
  final divisions = await source.divisions();
  final at = surah != null ? source.index.of(surah, ayah ?? 1) : await source.firstAyahOfPage(page, content.edition);
  if (!context.mounted || divisions.isEmpty || at == null) return;
  final division = _chosen(divisions, settings);
  await Navigator.of(context).push(
    SlideFromRight(
      (_) => QuranReader(
        content: content,
        start: UnitPlace(division, division.unitAt(at), ayah: mark ? at : null),
      ),
    ),
  );
}

Division _chosen(List<Division> divisions, Settings settings) =>
    divisions.firstWhere((d) => d.id == settings.divisionId, orElse: () => divisions.first);

/// Where the open Quran stands: a mushaf page, or a unit of the Contextual view.
sealed class QuranPlace {
  const QuranPlace();
}

class PagePlace extends QuranPlace {
  const PagePlace(this.page, {this.ayah});
  final int page;
  final String? ayah; // marked, 's:a'
}

class UnitPlace extends QuranPlace {
  const UnitPlace(this.division, this.unit, {this.ayah, this.shown});
  final Division division;
  final DivisionUnit unit;
  final int? ayah, shown; // indices: marked; brought into view
}

/// The open Quran: the mushaf's pages or the Contextual view, as Settings says. When the reader changes the view, the
/// mushaf or the division in Settings, this one changes at once and at the same place, so that it is right when they
/// come back from Settings (the user, 2026-12-27). Study plans keep their own and do not come through here.
class QuranReader extends StatefulWidget {
  const QuranReader({super.key, required this.content, required this.start});
  final Content content;
  final QuranPlace start;

  @override
  State<QuranReader> createState() => _QuranReaderState();
}

class _QuranReaderState extends State<QuranReader> {
  /// What the view on screen was made for.
  (ReadingView, MushafEdition, String)? _for;
  late Widget _view;
  int _made = 0;

  /// The ayah the reader is at (an index), kept while they do not turn the page, so that changing the view and back
  /// leaves them where they were; null: the first of [_page].
  int? _at;
  int _page = 1;
  MushafEdition _pageOf = MushafEdition.madinah;

  Content get content => widget.content;
  ContextSource get source => ContextSource.of(content);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final s = Settings.of(context);
    final now = (s.readingView, s.mushaf, s.divisionId);
    final before = _for;
    if (now == before) return;
    _for = now;
    if (before == null) {
      _show(widget.start, s.mushaf);
    } else if (before.$1 != now.$1 || (now.$1 == ReadingView.page ? before.$2 != now.$2 : before.$3 != now.$3)) {
      // The Contextual view takes another mushaf's script by itself.
      _change(s);
    }
  }

  Future<void> _change(Settings s) async {
    final wanted = _for;
    final (view, edition, _) = wanted!;
    final at = _at ?? await _firstOn(_page, _pageOf);
    final QuranPlace place;
    if (view == ReadingView.page) {
      final (surah, ayah) = source.index.at(at);
      place = PagePlace(await content.pageOfAyah(surah, ayah, edition));
    } else {
      final divisions = await source.divisions();
      if (divisions.isEmpty) return;
      final unit = _chosen(divisions, s).unitAt(at);
      place = UnitPlace(unit.division, unit, shown: at == unit.first ? null : at);
    }
    if (!mounted || _for != wanted) return; // changed again meanwhile
    setState(() {
      _at = at;
      _show(place, edition);
    });
  }

  /// The first ayah that starts on [page]; on a page inside one long ayah, that ayah.
  Future<int> _firstOn(int page, MushafEdition edition) async {
    final first = await source.firstAyahOfPage(page, edition) ?? 0;
    final (s, a) = source.index.at(first);
    if (await content.pageOfAyah(s, a, edition) == page || first + 1 >= source.index.count) return first;
    final (s2, a2) = source.index.at(first + 1);
    return await content.pageOfAyah(s2, a2, edition) == page ? first + 1 : first;
  }

  void _show(QuranPlace place, MushafEdition edition) {
    final key = ValueKey('quran_${_made++}');
    switch (place) {
      case PagePlace(:final page, :final ayah):
        _page = page;
        _pageOf = edition;
        if (ayah?.split(':') case [final s, final a]) _at ??= source.index.of(int.parse(s), int.parse(a));
        _view = MushafScreen(
          key: key,
          content: content,
          page: page,
          ayah: ayah,
          edition: edition,
          onPage: (p) {
            _page = p;
            _at = null;
          },
        );
      case UnitPlace(:final division, :final unit, :final ayah, :final shown):
        _at ??= ayah ?? unit.first;
        _view = contextualScreen(
          content,
          division,
          unit,
          key: key,
          ayah: ayah,
          shown: shown,
          onUnit: (u) {
            final at = _at;
            if (at == null || at < u.first || at > u.last) _at = u.first;
          },
        );
    }
  }

  @override
  Widget build(BuildContext context) => _view;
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
  ContinueUnit(:final key) => _openUnit(context, content, key),
  ContinuePage(:final page) => openQuran(context, content, page: page),
};

/// The Contextual view at the unit [key] ('ruku:12'), or at the first unit when there is none such.
Future<void> _openUnit(BuildContext context, Content content, String key) async {
  final divisions = await ContextSource.of(content).divisions();
  if (!context.mounted || divisions.isEmpty) return;
  final (division, unit) = unitOf(divisions, key);
  await Navigator.of(context)
      .push(SlideFromRight((_) => QuranReader(content: content, start: UnitPlace(division, unit))));
}
