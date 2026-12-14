import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/study/ids.dart';
import 'package:mushaf_study/src/study/intervals.dart';
import 'package:mushaf_study/src/study/plan_day.dart';
import 'package:mushaf_study/src/study/quran_sections.dart';

/// Ten sections of 30 lines over ayahs 0..99 (10 ayahs each).
List<PlanSection> sections({Map<int, String> read = const {}}) => [
  for (var i = 0; i < 10; i++) PlanSection('s$i', QuranSection(i * 10, i * 10 + 9, 30), readOn: read[i]),
];

void main() {
  group('intervals', () {
    const iv = Intervals(hard: [3, 7], easy: [30, 90]);
    test('each rating moves one step along its own list, then repeats the last', () {
      var s = ReviewState.fresh;
      final days = <int>[];
      for (final r in [Rating.hard, Rating.hard, Rating.hard]) {
        s = iv.next(s, r);
        days.add(s.days);
      }
      expect(days, [3, 7, 7]);
      s = iv.next(s, Rating.easy);
      expect((s.days, s.hardStep, s.easyStep), (30, 0, 1));
      s = iv.next(s, Rating.easy);
      expect(s.days, 90);
      s = iv.next(s, Rating.hard);
      expect((s.days, s.easyStep), (3, 0), reason: 'Hard starts the Easy list over');
    });
    test('Done ends it', () {
      final s = iv.next(ReviewState.fresh, Rating.done);
      expect((s.done, s.days), (true, 0));
    });
    test('stored as JSON; bad or empty lists fall back to the standard ones', () {
      expect(Intervals.fromJson(iv.toJson()).hard, [3, 7]);
      expect(Intervals.fromJson('{"hard": [], "easy": [0, 10]}').hard, Intervals.standard.hard);
      expect(Intervals.fromJson('{"hard": [], "easy": [0, 10]}').easy, [10]);
    });
  });

  group('reading order and today', () {
    test('without detours: unread sections in plan order', () {
      final order = readingOrder(sections(read: {0: '2026-12-01', 2: '2026-12-02'}), const []);
      expect(order.map((s) => s.id), ['s1', 's3', 's4', 's5', 's6', 's7', 's8', 's9']);
    });

    test('several detours: lowest ord first, then the main plan; a shared section comes once', () {
      const hajj = Detour('d1', 60, 79, 1); // sections 6, 7
      const kahf = Detour('d2', 70, 89, 0); // sections 7, 8 (newer, first)
      final order = readingOrder(sections(read: {0: '2026-12-01'}), [hajj, kahf]);
      expect(order.map((s) => s.id), ['s7', 's8', 's6', 's1', 's2', 's3', 's4', 's5', 's9']);
    });

    test('today: one section a day; nothing more once it is read', () {
      final s = sections();
      expect(todaysReading(s, const [], target: 30, today: '2026-12-12').map((x) => x.id), ['s0']);
      final after = sections(read: {0: '2026-12-12'});
      expect(todaysReading(after, const [], target: 30, today: '2026-12-12'), isEmpty);
    });

    test('today: small pieces (from detour cuts) are joined up to the day', () {
      final s = [
        const PlanSection('a', QuranSection(0, 4, 12)),
        const PlanSection('b', QuranSection(5, 9, 12)),
        const PlanSection('c', QuranSection(10, 14, 12)),
        const PlanSection('d', QuranSection(15, 19, 30)),
      ];
      expect(todaysReading(s, const [], target: 30, today: '2026-12-12').map((x) => x.id), ['a', 'b', 'c']);
    });

    test('today: stopped early, then re-planned into a longer day: the next passage is still today', () {
      // Found on the phone: Stop here after 7 lines, then a re-plan joined the rest into a 72-line day.
      final s = [
        const PlanSection('read', QuranSection(0, 6, 7), readOn: '2026-12-15'),
        const PlanSection('next', QuranSection(7, 35, 72)),
        const PlanSection('after', QuranSection(36, 60, 60)),
      ];
      expect(todaysReading(s, const [], target: 60, today: '2026-12-15').map((x) => x.id), ['next']);
      // A day read in full is still done.
      final full = [
        const PlanSection('read', QuranSection(0, 20, 58), readOn: '2026-12-15'),
        const PlanSection('next', QuranSection(21, 40, 60)),
      ];
      expect(todaysReading(full, const [], target: 60, today: '2026-12-15'), isEmpty);
    });

    test('today: a detour comes first', () {
      final s = sections();
      final t = todaysReading(s, const [Detour('d', 50, 59, 0)], target: 30, today: '2026-12-12');
      expect(t.map((x) => x.id), ['s5']);
    });

    test('the whole plan by day: read days as read, the rest at the pace from today', () {
      String row(ScheduledSection r) => '${r.section.id}@${dayKey(r.day)}';
      final today = DateTime(2026, 12, 12);
      final s = sections(read: {0: '2026-12-10'});
      final rows = planSchedule(s, const [], target: 30, today: today);
      expect(rows.map(row).take(3), ['s0@2026-12-10', 's1@2026-12-12', 's2@2026-12-13']);
      expect(rows.length, 10);
      expect(row(rows.last), 's9@2026-12-20');
      // A detour comes first; today's reading done moves the rest to tomorrow.
      final d = planSchedule(s, const [Detour('d', 50, 59, 0)], target: 30, today: today);
      expect(d.map(row).take(3), ['s0@2026-12-10', 's5@2026-12-12', 's1@2026-12-13']);
      final done = planSchedule(sections(read: {0: '2026-12-12'}), const [], target: 30, today: today);
      expect(done.map(row).take(2), ['s0@2026-12-12', 's1@2026-12-13']);
      expect(planSchedule(sections(), const [], target: 60, today: today).map(row).take(3), [
        's0@2026-12-12',
        's1@2026-12-12',
        's2@2026-12-13',
      ]);
    });

    test('read on: the next unread section after today, detours first', () {
      final s = sections(read: {0: '2026-12-12'});
      expect(todaysReading(s, const [], target: 30, today: '2026-12-12'), isEmpty);
      expect(nextReading(s, const [], const [])?.id, 's1');
      expect(nextReading(s, const [Detour('d', 50, 59, 0)], const [])?.id, 's5');
      final today = todaysReading(sections(), const [], target: 30, today: '2026-12-12');
      expect(nextReading(sections(), const [], today)?.id, 's1', reason: "not today's own section");
      final all = sections(read: {for (var i = 0; i < 10; i++) i: '2026-12-12'});
      expect(nextReading(all, const [], const []), isNull);
    });
  });

  group('progress', () {
    final start = DateTime(2026, 12, 1);
    test('on schedule, ahead and behind', () {
      final p = planProgress(
        sections(read: {0: 'x', 1: 'x', 2: 'x'}),
        start: start,
        days: 10,
        today: DateTime(2026, 12, 3),
      );
      expect((p.readLines, p.totalLines, p.daysAhead), (90, 300, 0));
      expect(p.endDate, DateTime(2026, 12, 10));
      final ahead = planProgress(
        sections(read: {0: 'x', 1: 'x', 2: 'x'}),
        start: start,
        days: 10,
        today: start,
      );
      expect(ahead.daysAhead, 2);
      expect(ahead.endDate, DateTime(2026, 12, 8));
      final behind = planProgress(
        sections(read: {0: 'x'}),
        start: start,
        days: 10,
        today: DateTime(2026, 12, 3),
      );
      expect(behind.daysAhead, -1, reason: "yesterday's share is unread; today's is still to come");
      expect(behind.endDate, DateTime(2026, 12, 11), reason: 'nine sections left, today included');
    });
    test('a plan that starts later: nothing is due, and it ends its days after its start', () {
      final p = planProgress(sections(), start: DateTime(2026, 12, 20), days: 10, today: DateTime(2026, 12, 13));
      expect(p.notStarted, isTrue);
      expect(p.daysAhead, 0);
      expect(p.endDate, DateTime(2026, 12, 29));
      final rows = planSchedule(sections(), const [], target: 30, today: DateTime(2026, 12, 13), start: p.start);
      expect(dayKey(rows.first.day), '2026-12-20');
      expect(dayKey(rows.last.day), '2026-12-29');
    });
    test('after a re-plan the pace counts from the re-plan day', () {
      final rebase = Rebase(DateTime(2026, 12, 10), 90, 14); // 210 lines left in 14 days: 15 a day
      final s = sections(read: {0: 'x', 1: 'x', 2: 'x'});
      final p = planProgress(s, start: start, days: 10, today: DateTime(2026, 12, 10), rebase: rebase);
      expect((p.target, p.expectedLines, p.daysAhead), (15, 105, 0));
      expect(p.scheduledEnd, DateTime(2026, 12, 23));
      expect(planProgress(s, start: start, days: 10, today: DateTime(2026, 12, 12), rebase: rebase).daysAhead, -2);
      expect(Rebase.fromJson(rebase.toJson())!.days, 14);
    });
    test('paused days do not count against the plan', () {
      final p = planProgress(
        sections(read: {0: 'x'}),
        start: start,
        days: 10,
        today: DateTime(2026, 12, 6),
        pausedDays: 5,
      );
      expect(p.daysAhead, 0);
    });
    test('calendar days, not 24-hour days', () {
      expect(daysBetween(DateTime(2026, 3, 28), DateTime(2026, 3, 30)), 2);
      expect(addDays(DateTime(2026, 3, 28), 2), DateTime(2026, 3, 30));
      expect(dayKey(DateTime(2026, 1, 5)), '2026-01-05');
      expect(parseDay('2026-01-05'), DateTime(2026, 1, 5));
    });
  });

  test('UUID v7: version, variant, and later ids sort later', () {
    final a = uuidV7(DateTime.utc(2026, 12, 12)), b = uuidV7(DateTime.utc(2026, 12, 13));
    expect(a, matches(RegExp(r'^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')));
    expect(a.compareTo(b), lessThan(0));
  });
}
