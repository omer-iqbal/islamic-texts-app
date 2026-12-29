import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/study/daily_progress.dart';
import 'package:mushaf_study/src/study/intervals.dart';
import 'package:mushaf_study/src/study/layout.dart';
import 'package:mushaf_study/src/study/plan_day.dart';
import 'package:mushaf_study/src/study/quran_sections.dart';
import 'package:mushaf_study/src/study/plan_settings.dart';
import 'package:mushaf_study/src/study/store.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

/// 100 ayahs in two surahs of 50, 3 lines each (300 lines), a ruku every 5 ayahs.
final layout = QuranLayout([for (var i = 0; i < 100; i++) QuranAyah(1 + i ~/ 50, 1 + i % 50, (i + 1) * 3, 1 + i ~/ 5)]);

void main() {
  sqfliteFfiInit();
  late Directory dir;
  late StudyStore store;
  final day1 = DateTime(2026, 12, 12);

  setUp(() async {
    dir = await Directory.systemTemp.createTemp('study_store_test');
    store = await StudyStore.open(p.join(dir.path, 'study.sqlite'), factory: databaseFactoryFfi);
  });
  tearDown(() async {
    await store.close();
    await dir.delete(recursive: true);
  });

  group('daily progress', () {
    RatedPassage rated(String day, String first, String last, Rating r) =>
        (first: first, last: last, rating: r, day: DateTime.parse(day));
    List<(int, int, int, int, int)> numbers(List<DayProgress> days) => [
      for (final d in days) (d.day.day, d.total, d.done, d.easy, d.hard),
    ];

    test('an ayah counts once, under its latest rating', () {
      final days = dailyProgress([
        rated('2026-12-01', '1:1', '1:10', Rating.easy),
        rated('2026-12-01', '1:11', '1:15', Rating.hard),
        rated('2026-12-03', '1:1', '1:5', Rating.done), // part of the first passage
        rated('2026-12-03', '1:11', '1:15', Rating.hard),
        rated('2026-12-05', '1:6', '1:15', Rating.done),
      ], layout);
      expect(numbers(days), [(1, 30, 0, 20, 10), (3, 30, 10, 10, 10), (5, 30, 30, 0, 0)]);
      expect(numbers(everyDay(days, DateTime(2026, 12, 6))), [
        (1, 30, 0, 20, 10),
        (2, 30, 0, 20, 10),
        (3, 30, 10, 10, 10),
        (4, 30, 10, 10, 10),
        (5, 30, 30, 0, 0),
        (6, 30, 30, 0, 0),
      ]);
      expect(numbers(everyDay(days.take(1).toList(), DateTime(2026, 11, 1))), [(1, 30, 0, 20, 10)]);
    });

    test('the parts always add up to the total', () {
      for (var a = 0; a < 32; a++) {
        for (var b = 0; b < 32; b++) {
          for (var c = 0; c < 32; c += 3) {
            final t = pageTenths([a, b, c]);
            expect(t.fold(0, (x, y) => x + y), ((a + b + c) * 10 / 15).round());
            for (final (i, lines) in [a, b, c].indexed) {
              expect((t[i] - lines * 10 / 15).abs(), lessThan(1), reason: '$a $b $c');
            }
          }
        }
      }
    });

    test('the log follows a corrected rating and a reading taken back', () async {
      final pl = await store.createQuranPlan(layout, name: 'Quran', days: 20, startDate: day1);
      Future<List<PlanSection>> sections() async => (await store.snapshot(pl.id, layout, day1))!.sections;
      await store.rateSection(pl.id, (await sections())[0], Rating.easy, layout, day1);
      await store.rateSection(pl.id, (await sections())[1], Rating.hard, layout, day1);
      Future<List<(int, int, int)>> now() async => [
        for (final d in dailyProgress(await store.ratingLog(pl.id), layout)) (d.done, d.easy, d.hard),
      ];
      expect(await now(), [(0, 10, 10)]);
      await store.correctRating(pl.id, (await sections())[0], Rating.done, layout);
      expect(await now(), [(10, 0, 10)]);
      await store.markUnread(pl.id, (await sections())[1], layout);
      expect(await now(), [(10, 0, 0)]);
      final n = DateTime.now();
      expect((await store.ratingLog(pl.id)).single.day, DateTime(n.year, n.month, n.day));
    });
  });

  group('migrations', () {
    test('a new file gets every table and the latest version', () async {
      final tables = {
        for (final r in await store.db.rawQuery("SELECT name FROM sqlite_master WHERE type = 'table'"))
          r['name'] as String,
      };
      expect(tables, containsAll(['meta', 'plan', 'section', 'item', 'review_log', 'detour', 'mark', 'read_log']));
      expect(await store.db.getVersion(), migrations.length);
      expect(store.deviceId, isNotEmpty);
    });

    test('reopening keeps the data and the device id', () async {
      final pl = await store.createQuranPlan(layout, name: 'Quran', days: 10, startDate: day1);
      final device = store.deviceId;
      await store.close();
      store = await StudyStore.open(p.join(dir.path, 'study.sqlite'), factory: databaseFactoryFfi);
      expect(store.deviceId, device);
      expect((await store.plans()).single.id, pl.id);
    });

    test('v1 to v2: an existing plan becomes a scheduled plan with default settings', () async {
      final path = p.join(dir.path, 'v1.sqlite');
      final db = await databaseFactoryFfi.openDatabase(path);
      for (final sql in migrations[0]) {
        await db.execute(sql);
      }
      await db.insert('plan', {
        'id': 'p1',
        'name': 'Old',
        'kind': 'quran',
        'scope': '{"start": "6:1"}',
        'days': 300,
        'pace': '{"days": 300}',
        'division': 'ruku',
        'tolerance': 8,
        'rule': Intervals.standard.toJson(),
        'start_date': '2026-12-12',
        'status': 'active',
        'created_at': 'x',
        'updated_at': 'x',
        'device_id': 'd',
      });
      await db.setVersion(1);
      await db.close();
      final old = await StudyStore.open(path, factory: databaseFactoryFfi);
      expect(await old.db.getVersion(), 2);
      final pl = (await old.plans()).single;
      expect((pl.mode, pl.isLog, pl.startKey, pl.division), ('schedule', false, '6:1', Division.flexible));
      expect(pl.settings, const PlanSettings());
      await old.close();
    });

    test('a file from a newer app is refused, not changed', () async {
      final path = p.join(dir.path, 'newer.sqlite');
      final db = await databaseFactoryFfi.openDatabase(path);
      await db.setVersion(migrations.length + 1);
      await db.close();
      expect(StudyStore.open(path, factory: databaseFactoryFfi), throwsA(isA<StudyStoreTooNew>()));
    });
  });

  group('plans', () {
    test('a plan is cut into its days and starts where asked', () async {
      final pl = await store.createQuranPlan(
        layout,
        name: 'From surah 2',
        startKey: '2:1',
        days: 10,
        division: Division.strict,
        startDate: day1,
      );
      expect((pl.days, pl.startKey, pl.status), (10, '2:1', 'active'));
      final s = (await store.snapshot(pl.id, layout, day1))!;
      expect(s.sections, hasLength(10));
      expect(layout.keyAt(s.sections.first.range.first), '2:1', reason: 'plan order starts at the start point');
      expect(s.today.single.id, s.sections.first.id);
      expect(s.progress.totalLines, 300);
    });

    test('pages a day', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', pagesPerDay: 1, startDate: day1);
      expect(pl.days, 20); // 300 lines / 15
      expect(pl.pace, {'pages': 1.0});
    });

    test('pause moves the end date; resume adds the days paused', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', days: 10, startDate: day1);
      await store.pause(pl.id, day1);
      final paused = (await store.snapshot(pl.id, layout, DateTime(2026, 12, 15)))!;
      expect(paused.today, isEmpty);
      expect(paused.progress.daysAhead, 0, reason: 'paused days do not count');
      await store.resume(pl.id, DateTime(2026, 12, 15));
      expect((await store.plan(pl.id))!.pausedDays, 3);
    });
  });

  group('ratings', () {
    test('Done reads a section and schedules nothing; Easy and Hard come back on the plan intervals', () async {
      final pl = await store.createQuranPlan(
        layout,
        name: 'Q',
        days: 10,
        intervals: const Intervals(hard: [2, 5], easy: [20]),
        startDate: day1,
      );
      var s = (await store.snapshot(pl.id, layout, day1))!;
      await store.rateSection(pl.id, s.sections[0], Rating.done, layout, day1);
      await store.rateSection(pl.id, s.sections[1], Rating.hard, layout, day1);
      await store.rateSection(pl.id, s.sections[2], Rating.easy, layout, day1);
      s = (await store.snapshot(pl.id, layout, day1))!;
      expect(s.sections.where((x) => x.isRead), hasLength(3));
      expect(s.today, isEmpty, reason: 'today is read');
      expect(s.due, isEmpty);
      final day3 = (await store.snapshot(pl.id, layout, DateTime(2026, 12, 14)))!;
      expect(day3.due.single.targetKey, '1:11-1:20');
      await store.rateItem(pl.id, day3.due.single, Rating.hard, DateTime(2026, 12, 14));
      expect(await store.dueItems(pl.id, DateTime(2026, 12, 18)), isEmpty);
      expect((await store.dueItems(pl.id, DateTime(2026, 12, 19))).single.targetKey, '1:11-1:20');
      final log = await store.db.query('review_log', orderBy: 'rowid');
      expect(log.map((r) => r['rating']), ['done', 'hard', 'easy', 'hard']);
    });

    test('a rating can be changed, or the reading taken back, until it comes back as a review', () async {
      final pl = await store.createQuranPlan(
        layout,
        name: 'Q',
        days: 10,
        intervals: const Intervals(hard: [2, 5], easy: [20]),
        startDate: day1,
      );
      var s = (await store.snapshot(pl.id, layout, day1))!;
      await store.rateSection(pl.id, s.sections[0], Rating.easy, layout, day1);
      await store.rateSection(pl.id, s.sections[1], Rating.done, layout, day1);
      s = (await store.snapshot(pl.id, layout, day1))!;
      // Easy meant for one page only: it was Hard, due 2 days after it was read.
      await store.correctRating(pl.id, s.sections[0], Rating.hard, layout);
      expect((await store.dueItems(pl.id, DateTime(2026, 12, 14))).single.targetKey, '1:1-1:10');
      expect((await store.ratings(pl.id))['1:1-1:10'], (Rating.hard, 1));
      // Done becomes Easy (due in 20 days); then Hard back to Done (nothing due).
      await store.correctRating(pl.id, s.sections[1], Rating.easy, layout);
      expect((await store.dueItems(pl.id, DateTime(2027, 1, 1))).map((d) => d.targetKey), contains('1:11-1:20'));
      await store.correctRating(pl.id, s.sections[0], Rating.done, layout);
      expect((await store.dueItems(pl.id, DateTime(2026, 12, 14))), isEmpty);
      // Taken back: unread, first in today again, no rating.
      await store.markUnread(pl.id, s.sections[0], layout);
      s = (await store.snapshot(pl.id, layout, DateTime(2026, 12, 13)))!;
      expect(s.sections[0].isRead, isFalse);
      expect(s.today.first.range.first, 0);
      expect((await store.ratings(pl.id)).containsKey('1:1-1:10'), isFalse);
      // Once reviewed again, the first rating stands.
      final due = (await store.dueItems(pl.id, DateTime(2027, 1, 1))).single;
      await store.rateItem(pl.id, due, Rating.easy, DateTime(2027, 1, 1));
      s = (await store.snapshot(pl.id, layout, DateTime(2027, 1, 1)))!;
      expect(await store.canCorrect(pl.id, s.sections[1], layout), isFalse);
      expect(store.correctRating(pl.id, s.sections[1], Rating.hard, layout), throwsStateError);
    });

    test('a plan that starts later has nothing to read before its first day', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', days: 10, startDate: DateTime(2026, 12, 20));
      var s = (await store.snapshot(pl.id, layout, day1))!;
      expect(s.today, isEmpty);
      expect(s.next, isNull);
      expect(s.progress.notStarted, isTrue);
      s = (await store.snapshot(pl.id, layout, DateTime(2026, 12, 20)))!;
      expect(layout.keyAt(s.today.single.range.first), '1:1');
    });

    test('Hard items come before Easy ones', () async {
      final pl = await store.createQuranPlan(
        layout,
        name: 'Q',
        days: 10,
        intervals: const Intervals(hard: [5], easy: [5]),
        startDate: day1,
      );
      final s = (await store.snapshot(pl.id, layout, day1))!;
      await store.rateSection(pl.id, s.sections[0], Rating.easy, layout, day1);
      await store.rateSection(pl.id, s.sections[1], Rating.hard, layout, day1);
      final due = await store.dueItems(pl.id, DateTime(2026, 12, 17));
      expect(due.map((d) => d.lastRating), ['hard', 'easy']);
    });
  });

  group('re-plan', () {
    test('missed days: the unread part is cut into the days asked; read days stay', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', days: 10, division: Division.strict, startDate: day1);
      var s = (await store.snapshot(pl.id, layout, day1))!;
      await store.rateSection(pl.id, s.sections[0], Rating.done, layout, day1);
      await store.rateSection(pl.id, s.sections[1], Rating.done, layout, DateTime(2026, 12, 13));
      final later = DateTime(2026, 12, 17);
      s = (await store.snapshot(pl.id, layout, later))!;
      expect(s.progress.daysAhead, -3);
      await store.addDetour(pl.id, '2:16', '2:20', layout);
      await store.replan(pl.id, layout, days: 4, today: later);
      s = (await store.snapshot(pl.id, layout, later))!;
      expect(s.sections.where((x) => x.isRead).map((x) => x.readOn), ['2026-12-12', '2026-12-13']);
      expect(s.progress.daysAhead, 0);
      expect(s.progress.endDate, DateTime(2026, 12, 20));
      expect(s.progress.scheduledEnd, DateTime(2026, 12, 20));
      expect(s.sections.fold<int>(0, (a, x) => a + x.lines), 300);
      // The open detour still starts and ends on section edges, and comes first.
      expect(s.sections.any((x) => layout.keyAt(x.range.first) == '2:16'), isTrue);
      expect(s.sections.any((x) => layout.keyAt(x.range.last) == '2:20'), isTrue);
      expect(layout.keyAt(s.today.first.range.first), '2:16');
    });
  });

  group('plan settings', () {
    test('each plan keeps its own settings; changing one leaves the others', () async {
      const ramadan = PlanSettings(view: 'page', unit: StudyUnit.page);
      const urdu = PlanSettings(view: 'contextual', translations: ['ur.maududi'], unit: StudyUnit.ruku);
      final a = await store.createQuranPlan(layout, name: 'Ramadan', days: 10, settings: ramadan, startDate: day1);
      final b = await store.createQuranPlan(layout, name: 'Urdu', days: 10, settings: urdu, startDate: day1);
      expect((await store.plan(a.id))!.settings, ramadan);
      expect((await store.plan(b.id))!.settings, urdu);
      await store.setSettings(b.id, urdu.copyWith(translations: ['ur.maududi', 'ur.jalandhry']));
      expect((await store.plan(a.id))!.settings, ramadan);
      expect((await store.plan(b.id))!.settings.translations, ['ur.maududi', 'ur.jalandhry']);
      expect(PlanSettings.fromJson('{}'), const PlanSettings(), reason: 'old plans read with the defaults');
      expect(PlanSettings.fromJson('{"translations": ["ur.maududi", "en.yusufali"]}').translations, [
        'ur.maududi',
        'en.yusuf-ali-commentary-1938',
      ], reason: 'a hidden copy reads as the edition kept in its place');
    });
  });

  group('free-form log', () {
    test('logs units any number of times, newest first, with how often and when last', () async {
      final pl = await store.createLogPlan(name: 'Log', startDate: day1);
      expect((pl.isLog, pl.settings.unit), (true, StudyUnit.page));
      await store.logRead(pl.id, 'page', 'page:3', day1);
      await store.logRead(pl.id, 'page', 'page:7', DateTime(2026, 12, 13));
      await store.logRead(pl.id, 'page', 'page:3', DateTime(2026, 12, 14));
      final log = await store.readLog(pl.id);
      expect(log.map((e) => (e.unitKey, e.readOn)), [
        ('page:3', '2026-12-14'),
        ('page:7', '2026-12-13'),
        ('page:3', '2026-12-12'),
      ]);
      expect(logHistory(log), {'page:3': (2, '2026-12-14'), 'page:7': (1, '2026-12-13')});
      await store.unlog(log.first.id);
      expect(logHistory(await store.readLog(pl.id))['page:3'], (1, '2026-12-12'));
      final s = (await store.snapshot(pl.id, layout, day1))!;
      expect(s.log, hasLength(2));
      expect(s.sections, isEmpty);
      expect(s.today, isEmpty);
    });
  });

  group('detours', () {
    test('several detours: newest first, re-cut at their edges, skipped later, closed when read', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', days: 10, division: Division.strict, startDate: day1);
      // Sections are ayahs 0-9, 10-19, ... A detour over 1:15..1:24 (indices 14..23) splits two sections.
      final a = await store.addDetour(pl.id, '1:15', '1:24', layout, label: 'with a friend');
      final b = await store.addDetour(pl.id, '2:1', '2:10', layout, label: 'Friday');
      var s = (await store.snapshot(pl.id, layout, day1))!;
      expect(s.sections, hasLength(12));
      expect(s.progress.totalLines, 300, reason: 're-cutting keeps the total');
      expect(s.detours.map((d) => d.id), [b.id, a.id], reason: 'the newest detour comes first');
      expect(s.today.map((x) => layout.keyAt(x.range.first)), ['2:1']);
      // Read the Friday detour: it closes, and the older one comes next.
      await store.rateSection(pl.id, s.today.single, Rating.done, layout, day1);
      s = (await store.snapshot(pl.id, layout, DateTime(2026, 12, 13)))!;
      expect(s.detours.map((d) => d.id), [a.id]);
      expect(s.today.map((x) => layout.keyAt(x.range.first)), ['1:15', '1:21']);
      for (final x in s.today) {
        await store.rateSection(pl.id, x, Rating.done, layout, DateTime(2026, 12, 13));
      }
      s = (await store.snapshot(pl.id, layout, DateTime(2026, 12, 14)))!;
      expect(s.detours, isEmpty);
      // Back to the main plan, which skips what the detours read.
      expect(layout.keyAt(s.today.first.range.first), '1:1');
      final order = s.sections.where((x) => !x.isRead).map((x) => layout.keyAt(x.range.first)).toList();
      expect(order, ['1:1', '1:11', '1:25', '1:31', '1:41', '2:11', '2:21', '2:31', '2:41']);
    });

    test('a passage read outside the plan: its sections are read, the passage is rated', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', days: 10, division: Division.strict, startDate: day1);
      await store.ratePassage(pl.id, '1:15', '1:24', Rating.hard, layout, day1);
      var s = (await store.snapshot(pl.id, layout, day1))!;
      expect(s.sections, hasLength(12), reason: 're-cut at the passage edges');
      expect(s.sections.where((x) => x.isRead).map((x) => layout.keyAt(x.range.first)), ['1:15', '1:21']);
      expect(layout.keyAt(s.today.first.range.first), '1:1', reason: "a passage read elsewhere leaves today's share");
      s = (await store.snapshot(pl.id, layout, DateTime(2026, 12, 13)))!;
      expect(layout.keyAt(s.today.first.range.first), '1:1');
      final due = (await store.dueItems(pl.id, DateTime(2026, 12, 15))).single;
      expect((due.targetKey, due.kind), ('1:15-1:24', 'passage'));
    });

    test('ending a detour early leaves its sections to the main plan', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', days: 10, division: Division.strict, startDate: day1);
      final d = await store.addDetour(pl.id, '2:1', '2:20', layout);
      await store.endDetour(d.id);
      final s = (await store.snapshot(pl.id, layout, day1))!;
      expect(s.detours, isEmpty);
      expect(layout.keyAt(s.today.single.range.first), '1:1');
    });

    test('read sections are never split by a later detour', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', days: 10, division: Division.strict, startDate: day1);
      final s = (await store.snapshot(pl.id, layout, day1))!;
      await store.rateSection(pl.id, s.sections[0], Rating.done, layout, day1);
      await store.addDetour(pl.id, '1:5', '1:15', layout);
      final after = (await store.snapshot(pl.id, layout, day1))!;
      expect(after.sections.first.range, s.sections[0].range);
      expect(after.sections, hasLength(11));
    });
  });

  test('marks: unfamiliar words, set and cleared', () async {
    await store.setMark('2:255:3', 'unfamiliar', true);
    await store.setMark('bukhari:1#4', 'unfamiliar', true);
    expect(await store.marked('unfamiliar'), ['2:255:3', 'bukhari:1#4']);
    await store.setMark('2:255:3', 'unfamiliar', false);
    expect(await store.hasMark('2:255:3', 'unfamiliar'), isFalse);
    await store.setMark('2:255:3', 'unfamiliar', true);
    expect(await store.marked('unfamiliar'), hasLength(2));
  });

  test('backup: the export opens as a store with the same plans', () async {
    await store.createQuranPlan(layout, name: 'Backed up', days: 10, startDate: day1);
    final out = await store.exportTo(dir.path, day1);
    expect(p.basename(out), 'study-2026-12-12.sqlite');
    final copy = await StudyStore.open(out, factory: databaseFactoryFfi);
    expect((await copy.plans()).single.name, 'Backed up');
    await copy.close();
    // A second backup that day never replaces the first.
    expect(p.basename(await store.exportTo(dir.path, day1)), 'study-2026-12-12-2.sqlite');
    expect(p.basename(await store.exportTo(dir.path, day1)), 'study-2026-12-12-3.sqlite');
  });

  test('layout from content.sqlite: end lines, rukus and first pages', () async {
    final db = await databaseFactoryFfi.openDatabase(inMemoryDatabasePath);
    await db.execute('CREATE TABLE ayah (surah_no INTEGER, ayah_no INTEGER)');
    await db.execute('CREATE TABLE division (division_id TEXT, name TEXT, mushaf_id TEXT)');
    await db.execute(
      'CREATE TABLE division_unit (division_id TEXT, seq INTEGER, first_surah_no INTEGER, first_ayah_no INTEGER)',
    );
    // ruku 2 starts at 2:1; the Madinah mushaf has one juz here, mushaf 'other' a second from 1:2.
    for (final (d, name, m) in [
      ('ruku', 'ruku', null),
      ('madinah_juz', 'juz', 'madinah'),
      ('other_juz', 'juz', 'other'),
    ]) {
      await db.insert('division', {'division_id': d, 'name': name, 'mushaf_id': m});
    }
    for (final (d, seq, s, a) in [
      ('ruku', 1, 1, 1),
      ('ruku', 2, 2, 1),
      ('madinah_juz', 1, 1, 1),
      ('other_juz', 1, 1, 1),
      ('other_juz', 2, 1, 2),
    ]) {
      await db.insert('division_unit', {'division_id': d, 'seq': seq, 'first_surah_no': s, 'first_ayah_no': a});
    }
    await db.execute('CREATE TABLE word (word_id INTEGER PRIMARY KEY, surah_no INTEGER, ayah_no INTEGER)');
    await db.execute('CREATE TABLE mushaf_word (mushaf_id TEXT, word_id INTEGER, page INTEGER, line INTEGER)');
    // 1:1 on page 1 lines 1-15; 1:2 starts on that same line 15, ends on page 2 line 3.
    for (final (s, a) in [(1, 1), (1, 2), (2, 1)]) {
      await db.insert('ayah', {'surah_no': s, 'ayah_no': a});
    }
    var id = 0;
    for (final (s, a, pg, l) in [(1, 1, 1, 1), (1, 1, 1, 15), (1, 2, 1, 15), (1, 2, 2, 3), (2, 1, 2, 4)]) {
      await db.insert('word', {'word_id': ++id, 'surah_no': s, 'ayah_no': a});
      await db.insert('mushaf_word', {'mushaf_id': 'madinah', 'word_id': id, 'page': pg, 'line': l});
      await db.insert('mushaf_word', {'mushaf_id': 'other', 'word_id': id, 'page': 9, 'line': 9});
    }
    final l = await QuranLayout.load(db);
    final other = await QuranLayout.load(db, mushaf: 'other');
    await db.close();
    expect(l.ayahs.map((a) => (a.key, a.endLine, a.ruku, a.juz)), [
      ('1:1', 15, 1, 1),
      ('1:2', 18, 1, 1),
      ('2:1', 19, 2, 1),
    ]);
    expect(other.ayahs.map((a) => (a.ruku, a.juz)), [(1, 1), (1, 2), (2, 2)]);
    expect([for (var i = 0; i < 3; i++) (l.startPage(i), l.endPage(i))], [(1, 1), (1, 2), (2, 2)]);
  });

  group('restore', () {
    test('a backup replaces the store; the plans it replaced are saved first', () async {
      await store.createQuranPlan(layout, name: 'In the backup', days: 10, startDate: day1);
      final backup = await store.exportTo(dir.path, day1);
      await store.archive((await store.plans()).single.id);
      await store.createQuranPlan(layout, name: 'Made since', days: 10, startDate: day1);
      final device = store.deviceId;
      final saved = <String>[];
      final safety = p.join(dir.path, 'safety');
      Directory(safety).createSync();
      store = await StudyStore.restoreInto(store, backup, safety, day1, factory: databaseFactoryFfi, saved: saved);
      expect((await store.plans()).map((x) => x.name), ['In the backup']);
      expect(store.deviceId, device, reason: 'the same phone made the backup');
      final copy = await StudyStore.open(saved.single, factory: databaseFactoryFfi);
      expect((await copy.plans()).map((x) => x.name), ['Made since']);
      await copy.close();
    });

    test('a file that is not a study backup changes nothing', () async {
      await store.createQuranPlan(layout, name: 'Kept', days: 10, startDate: day1);
      final junk = File(p.join(dir.path, 'junk.sqlite'))..writeAsStringSync('not a database');
      await expectLater(
        StudyStore.restoreInto(store, junk.path, dir.path, day1, factory: databaseFactoryFfi),
        throwsA(anything),
      );
      expect((await store.plans()).single.name, 'Kept');
    });

    test('a backup from a newer app is refused', () async {
      final newer = p.join(dir.path, 'newer.sqlite');
      final db = await databaseFactoryFfi.openDatabase(newer);
      await db.setVersion(migrations.length + 1);
      await db.close();
      await expectLater(
        StudyStore.restoreInto(store, newer, dir.path, day1, factory: databaseFactoryFfi),
        throwsA(isA<StudyStoreTooNew>()),
      );
      expect(await store.plans(), isEmpty);
    });
  });

  test('layout helpers', () {
    expect(layout.surahRange(2), (50, 99));
    expect((layout.startPage(0), layout.endPage(4), layout.startPage(5)), (1, 1, 2));
    expect(layout.totalLines, 300);
    final given = QuranLayout(layout.ayahs, startPages: [for (var i = 0; i < 100; i++) 7]);
    expect(given.startPage(5), 7, reason: 'the first word\'s page, when content.sqlite gives it');
  });
}
