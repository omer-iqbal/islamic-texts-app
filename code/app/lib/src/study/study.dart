import 'package:flutter/widgets.dart';

import '../content.dart';
import 'layout.dart';
import 'store.dart';

/// Opens a mushaf page, optionally with an ayah highlighted and what the
/// plan adds to the bars. Set by [Study.of]; tests pass their own.
typedef OpenPage = Future<void> Function(BuildContext context, {required int page, String? ayah, StudyBar? bar});

/// Builds what a plan adds at the end of the mushaf's top bar, for the page on screen (reading_bar.dart).
typedef StudyBar = Widget Function(BuildContext context, int page);

/// Opens the contextual view (a ruku at a time) at ayah index [at], with
/// [translations] (null: the app's; empty: Arabic only), the script of
/// [mushaf] ('madinah' or 'indopak'), and [bar] for each unit, given its
/// first and last ayah index.
typedef OpenUnit = Future<void> Function(
  BuildContext context, {
  required int at,
  List<String>? translations,
  String mushaf,
  required Widget Function(BuildContext context, int first, int last) bar,
});

/// What the study screens share: the store, the Quran layout, the surahs'
/// names and a way to open the mushaf. Screens listen to it and redraw
/// after a rating or any other change ([changed]).
class StudyEnv extends ChangeNotifier {
  StudyEnv({
    required this.store,
    required this.layout,
    required this.surahs,
    required this.openPage,
    this.openUnit,
    this.translations,
    this.mushaf = 'madinah',
    this.loadMushaf,
    DateTime Function()? clock,
  }) : _clock = clock ?? DateTime.now;

  /// The mushaf whose pages [layout] counts and [openPage] opens.
  final String mushaf;

  /// Loads another mushaf's layout, and its page opener; null where there
  /// is only one mushaf (tests).
  final Future<(QuranLayout, OpenPage)> Function(String mushaf)? loadMushaf;

  final _others = <String, Future<StudyEnv>>{};

  /// [plan]'s snapshot, on its own mushaf's layout.
  Future<PlanSnapshot?> planSnapshot(StudyPlan plan) async =>
      store.snapshot(plan.id, (await forMushaf(plan.settings.mushaf)).layout, today);

  /// This env for mushaf [m]: the same store, ratings and listeners, with
  /// [m]'s layout and pages. A plan's screens use its mushaf's env.
  Future<StudyEnv> forMushaf(String m) {
    if (m == mushaf || loadMushaf == null) return Future.value(this);
    return _others[m] ??= () async {
      final (layout, open) = await loadMushaf!(m);
      return _MushafEnv(this, m, layout, open);
    }();
  }

  final StudyStore store;
  final QuranLayout layout;
  final List<Surah> surahs;
  final OpenPage openPage;

  /// The contextual view, for plans that read ruku by ruku; null where
  /// there is none (those plans then open the mushaf).
  final OpenUnit? openUnit;

  /// The translations a plan can show: (id, name), like ('ur.maududi', 'Maududi (ur)').
  final Future<List<(String, String)>> Function()? translations;
  final DateTime Function() _clock;

  /// Today's local date (no time of day).
  DateTime get today {
    final n = _clock();
    return DateTime(n.year, n.month, n.day);
  }

  void changed() => notifyListeners();

  String surahName(int surah) => surahs[surah - 1].nameLatin;

  /// "al-Baqarah 203-219", or "al-Baqarah 280 - Al 'Imran 10" across surahs.
  String rangeLabel(int first, int last) {
    final a = layout.ayahs[first], b = layout.ayahs[last];
    return a.surah == b.surah
        ? '${surahName(a.surah)} ${a.ayah}–${b.ayah}'
        : '${surahName(a.surah)} ${a.ayah} – ${surahName(b.surah)} ${b.ayah}';
  }

  /// "p. 33-34" or "p. 33".
  String pageLabel(int first, int last) {
    final a = layout.startPage(first), b = layout.endPage(last);
    return a == b ? 'p. $a' : 'p. $a–$b';
  }

  /// A range key as the store writes it ('2:203-2:219') to its indices.
  (int, int) parseRange(String key) {
    final dash = key.indexOf('-');
    return (layout.indexOf(key.substring(0, dash)), layout.indexOf(key.substring(dash + 1)));
  }
}

/// The env of plan [planId]'s own mushaf.
Future<StudyEnv> envOf(StudyEnv env, String planId) async {
  final plan = await env.store.plan(planId);
  return plan == null ? env : env.forMushaf(plan.settings.mushaf);
}

/// The app's one store and [StudyEnv], opened on first use: study.sqlite
/// and the layout read from content.sqlite. [openPage] is given by the
/// caller that knows the mushaf screen, so this file does not depend on it.
class Study {
  static Future<StudyStore>? _store;
  static Future<StudyEnv>? _env;

  /// The store alone (the Word screen's "Unfamiliar" mark needs no layout).
  static Future<StudyStore> store() => _store ??= StudyStore.openDefault();

  /// Replaces study.sqlite with the backup at [source] (see [StudyStore.restoreInto]);
  /// screens holding the old [StudyEnv] must close, and the next [env] reads the new file.
  static Future<StudyStore> restore(String source, String safetyDir, DateTime today, {List<String>? saved}) async {
    try {
      final next = await StudyStore.restoreInto(await store(), source, safetyDir, today, saved: saved);
      _store = Future.value(next);
      return next;
    } catch (_) {
      _store = null; // reopened on next use, whatever state the failure left
      rethrow;
    } finally {
      _env = null;
    }
  }

  static Future<StudyEnv> env(
    Content content,
    OpenPage openPage, {
    OpenUnit? openUnit,
    Future<List<(String, String)>> Function()? translations,
    OpenPage Function(String mushaf)? openerFor,
  }) => _env ??= () async {
    final store = await Study.store();
    final layout = await QuranLayout.load(content.db);
    return StudyEnv(
      store: store,
      layout: layout,
      surahs: content.surahs,
      openPage: openPage,
      openUnit: openUnit,
      translations: translations,
      loadMushaf: openerFor == null ? null : (m) async => (await QuranLayout.load(content.db, mushaf: m), openerFor(m)),
    );
  }();
}

/// [StudyEnv] for another mushaf: changes and listeners go to the root.
class _MushafEnv extends StudyEnv {
  _MushafEnv(this.root, String mushaf, QuranLayout layout, OpenPage openPage)
    : super(
        store: root.store,
        layout: layout,
        surahs: root.surahs,
        openPage: openPage,
        openUnit: root.openUnit,
        translations: root.translations,
        mushaf: mushaf,
        loadMushaf: root.loadMushaf,
        clock: root._clock,
      );
  final StudyEnv root;

  @override
  Future<StudyEnv> forMushaf(String m) => root.forMushaf(m);

  @override
  void changed() => root.changed();

  @override
  void addListener(VoidCallback listener) => root.addListener(listener);

  @override
  void removeListener(VoidCallback listener) => root.removeListener(listener);
}
