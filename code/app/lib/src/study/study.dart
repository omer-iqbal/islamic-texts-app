import 'package:flutter/widgets.dart';

import '../content.dart';
import 'layout.dart';
import 'store.dart';

/// Opens a mushaf page, optionally with an ayah highlighted and a bar at
/// the bottom (the plan's reading bar). Set by [Study.of]; tests pass their own.
typedef OpenPage = Future<void> Function(BuildContext context, {required int page, String? ayah, StudyBar? bar});

/// Builds the bar under the mushaf for the page on screen.
typedef StudyBar = Widget Function(BuildContext context, int page);

/// Opens the contextual view (a ruku at a time) at ayah index [at], with
/// [translations] (null: the app's; empty: Arabic only) and [bar] under
/// each unit, given its first and last ayah index.
typedef OpenUnit = Future<void> Function(
  BuildContext context, {
  required int at,
  List<String>? translations,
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
    DateTime Function()? clock,
  }) : _clock = clock ?? DateTime.now;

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
    );
  }();
}
