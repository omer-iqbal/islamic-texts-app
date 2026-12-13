import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/study/intervals.dart';
import 'package:mushaf_study/src/study/layout.dart';
import 'package:mushaf_study/src/study/quran_sections.dart';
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

  group('migrations', () {
    test('a new file gets every table and the latest version', () async {
      final tables = {
        for (final r in await store.db.rawQuery("SELECT name FROM sqlite_master WHERE type = 'table'"))
          r['name'] as String,
      };
      expect(tables, containsAll(['meta', 'plan', 'section', 'item', 'review_log', 'detour', 'mark']));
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

    test('a hard ayah brings back its ruku with the ayah highlighted', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', days: 10, startDate: day1);
      await store.markAyahHard(pl.id, '1:7', layout, day1, note: 'which antecedent?');
      await store.markAyahHard(pl.id, '1:8', layout, day1);
      final due = (await store.dueItems(pl.id, DateTime(2026, 12, 15))).single;
      expect((due.targetKey, due.kind), ('1:6-1:10', 'ruku'));
      expect(due.focus, ['1:7', '1:8']);
      expect(await store.hasMark('1:7', 'hard'), isTrue);
      final snap = (await store.snapshot(pl.id, layout, DateTime(2026, 12, 15)))!;
      expect(snap.notes, {'1:7': 'which antecedent?'});
    });

    test('reading a section that is exactly a ruku keeps the hard ayah review', () async {
      final pl = await store.createQuranPlan(layout, name: 'Q', pagesPerDay: 1, startDate: day1);
      final s = (await store.snapshot(pl.id, layout, day1))!;
      expect(layout.keyAt(s.today.single.range.last), '1:5', reason: 'the first day is the first ruku');
      await store.markAyahHard(pl.id, '1:3', layout, day1);
      await store.rateSection(pl.id, s.today.single, Rating.done, layout, day1);
      final due = (await store.dueItems(pl.id, DateTime(2026, 12, 15))).single;
      expect((due.targetKey, due.kind), ('1:1-1:5', 'ruku'));
      expect(due.focus, ['1:3']);
      final log = await store.db.query('review_log', orderBy: 'rowid');
      expect(log.map((r) => (r['rating'], r['interval_days'])), [('hard', 3), ('done', 3)]);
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
    await db.execute('CREATE TABLE ayah (surah INTEGER, ayah INTEGER, ruku INTEGER, juz INTEGER)');
    await db.execute('CREATE TABLE word (surah INTEGER, ayah INTEGER, page INTEGER, line INTEGER)');
    // 1:1 on page 1 lines 1-15; 1:2 starts on that same line 15, ends on page 2 line 3.
    for (final (s, a, r) in [(1, 1, 1), (1, 2, 1), (2, 1, 2)]) {
      await db.insert('ayah', {'surah': s, 'ayah': a, 'ruku': r, 'juz': 1});
    }
    for (final (s, a, pg, l) in [(1, 1, 1, 1), (1, 1, 1, 15), (1, 2, 1, 15), (1, 2, 2, 3), (2, 1, 2, 4)]) {
      await db.insert('word', {'surah': s, 'ayah': a, 'page': pg, 'line': l});
    }
    final l = await QuranLayout.load(db);
    await db.close();
    expect(l.ayahs.map((a) => (a.key, a.endLine, a.ruku)), [('1:1', 15, 1), ('1:2', 18, 1), ('2:1', 19, 2)]);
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
