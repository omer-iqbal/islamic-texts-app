import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/study/layout.dart';
import 'package:mushaf_study/src/study/quran_sections.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

/// Plans a reader would make, cut on the real Madinah layout (written to
/// assets/ by app_bundle.py; skipped if it is not built yet).
const _content = 'assets/content.sqlite';

void main() {
  late QuranLayout l;
  late List<QuranAyah> a;
  late Map<int, int> surahLines;
  final skip = File(_content).existsSync() ? null : 'run app_bundle.py first: $_content is missing';

  setUpAll(() async {
    if (skip != null) return;
    final db = await databaseFactoryFfi.openDatabase(
      File(_content).absolute.path,
      options: OpenDatabaseOptions(readOnly: true),
    );
    l = await QuranLayout.load(db);
    await db.close();
    a = l.ayahs;
    surahLines = {};
    for (var i = 0; i < a.length; i++) {
      surahLines[a[i].surah] = (surahLines[a[i].surah] ?? 0) + l.lines[i];
    }
  });

  /// Sections in plan order: contiguous (wrapping once), every ayah once.
  void expectWhole(List<QuranSection> c, {int? first, int? last}) {
    expect(c.first.first, first ?? 0);
    expect(c.last.last, last ?? a.length - 1);
    for (var i = 1; i < c.length; i++) {
      expect(c[i].first, (c[i - 1].last + 1) % a.length);
    }
  }

  /// Surahs of at most [days] days' [target] whose text is split across days.
  List<int> splitShortSurahs(List<QuranSection> c, double target, {double days = 1}) => [
    for (final s in c)
      if (!isSurahEnd(a, s.last) && surahLines[a[s.last].surah]! <= days * target) a[s.last].surah,
  ];

  double atContext(List<QuranSection> c) =>
      c.where((s) => isSurahEnd(a, s.last) || isRukuEnd(a, s.last)).length / c.length;

  void expectLengths(List<QuranSection> c, double target, double lo, double hi) {
    for (final s in c) {
      expect(s.lines, inInclusiveRange(lo * target, hi * target), reason: '${l.keyAt(s.first)}-${l.keyAt(s.last)}');
    }
  }

  test('all of the Quran, 2 pages a day: short surahs whole, days end with a surah or ruku', () {
    final days = daysForPages(l.totalLines, 2);
    final c = cutSections(a, days: days);
    final t = l.totalLines / days;
    expect(c, hasLength(302));
    expectWhole(c);
    expect(splitShortSurahs(c, t), isEmpty);
    expect(splitShortSurahs(c, t, days: 1.5).length, lessThanOrEqualTo(2));
    expect(atContext(c), greaterThanOrEqualTo(0.95));
    expectLengths(c, t, 0.4, 1.6);
  }, skip: skip);

  test('your plan: 300 days from al-An\'am, al-Mulk and the other short surahs on one day each', () {
    final c = cutSections(a, days: 300, start: l.indexOf('6:1'));
    final t = l.totalLines / 300;
    expectWhole(c, first: l.indexOf('6:1'), last: l.indexOf('5:120'));
    final mulk = l.surahRange(67);
    expect(c.where((s) => s.first <= mulk.$1 && mulk.$2 <= s.last), hasLength(1));
    expect(splitShortSurahs(c, t), isEmpty);
    expect(atContext(c), greaterThanOrEqualTo(0.95));
  }, skip: skip);

  test('Ramadan from the 1st: a juz a day; from the 5th: the whole Quran in the 26 days left', () {
    final juz = juzSections(a);
    expect(juz, hasLength(30));
    expectWhole(juz);
    expect(l.keyAt(juz[1].first), '2:142');
    expect(l.keyAt(juz[29].first), '78:1');
    expect(juzSections(a, from: 5), hasLength(26));
    final late = cutSections(a, days: 26);
    expectWhole(late);
    expectLengths(late, l.totalLines / 26, 0.5, 1.6);
    expect(atContext(late), greaterThanOrEqualTo(0.9));
  }, skip: skip);

  test('al-Baqarah in 3 days: three even days, each ending with a ruku', () {
    final (b1, b2) = l.surahRange(2);
    final c = cutSections(a, days: 3, start: b1, count: b2 - b1 + 1);
    expect(c, hasLength(3));
    expectWhole(c, first: b1, last: b2);
    expect(c.every((s) => isRukuEnd(a, s.last)), isTrue);
    expectLengths(c, surahLines[2]! / 3, 0.85, 1.15);
  }, skip: skip);

  test('one year and two years: short days that still keep whole ayahs and short surahs', () {
    for (final (days, context) in [(365, 0.9), (730, 0.4)]) {
      final c = cutSections(a, days: days);
      final t = l.totalLines / days;
      expect(c, hasLength(days));
      expectWhole(c);
      expect(splitShortSurahs(c, t), isEmpty, reason: '$days days');
      expect(atContext(c), greaterThanOrEqualTo(context), reason: '$days days');
      expectLengths(c, t, 0.4, 1.8);
    }
  }, skip: skip);

  test('strict, 2 pages a day: every day is exactly two mushaf pages', () {
    final c = cutSections(a, days: 302, division: Division.strict);
    expectWhole(c);
    for (final s in c) {
      expect(isPageEnd(a, s.last), isTrue);
      expect(l.endPage(s.last) - l.startPage(s.first) + 1, 2, reason: '${l.keyAt(s.first)}-${l.keyAt(s.last)}');
    }
  }, skip: skip);

  test('cutting a plan is quick enough to do on the phone', () {
    final sw = Stopwatch()..start();
    for (final days in [30, 302, 365, 730]) {
      cutSections(a, days: days);
    }
    expect(sw.elapsedMilliseconds, lessThan(2000));
  }, skip: skip);

  group('IndoPak (610 pages, its own paras)', () {
    late QuranLayout ip;
    setUpAll(() async {
      if (skip != null) return;
      final db = await databaseFactoryFfi.openDatabase(
        File(_content).absolute.path,
        options: OpenDatabaseOptions(readOnly: true),
      );
      ip = await QuranLayout.load(db, mushaf: 'indopak');
      await db.close();
    });

    test('the same ayahs on 610 pages', () {
      expect(ip.length, a.length);
      expect(ip.endPage(ip.length - 1), 610);
      expect(ip.startPage(0), 1);
    }, skip: skip);

    test('Ramadan: a para a day, seven starting where the IndoPak paras do', () {
      final paras = juzSections(ip.ayahs);
      expect(paras, hasLength(30));
      expect(paras.first.first, 0);
      expect(paras.last.last, ip.length - 1);
      final starts = {for (final (i, p) in paras.indexed) i + 1: ip.keyAt(p.first)};
      expect(
        [
          for (final j in [4, 7, 11, 14, 20, 21, 23]) starts[j],
        ],
        ['3:92', '5:83', '9:94', '15:2', '27:60', '29:45', '36:22'],
      );
      expect(starts[2], '2:142');
    }, skip: skip);

    test('strict, 2 pages a day: 305 days of exactly two IndoPak pages', () {
      final c = cutSections(ip.ayahs, days: 305, division: Division.strict);
      expect(c, hasLength(305));
      for (final s in c) {
        expect(isPageEnd(ip.ayahs, s.last), isTrue);
        expect(ip.endPage(s.last) - ip.startPage(s.first) + 1, 2, reason: '${ip.keyAt(s.first)}-${ip.keyAt(s.last)}');
      }
    }, skip: skip);
  });
}
