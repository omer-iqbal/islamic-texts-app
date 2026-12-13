import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/study/quran_sections.dart';

/// A made-up layout: [n] ayahs of [linesEach] lines, a ruku every [perRuku] ayahs.
List<QuranAyah> layout(int n, {int linesEach = 3, int perRuku = 5}) => [
  for (var i = 0; i < n; i++) QuranAyah(1 + i ~/ 50, 1 + i % 50, (i + 1) * linesEach, 1 + i ~/ perRuku),
];

void main() {
  test('ayah lines and ruku ends', () {
    final a = [const QuranAyah(1, 1, 2, 1), const QuranAyah(1, 2, 2, 1), const QuranAyah(1, 3, 5, 2)];
    expect(ayahLines(a), [2, 0, 3]);
    expect([for (var i = 0; i < 3; i++) isRukuEnd(a, i)], [false, true, true]);
    expect(rukuRange(layout(20), 7), (5, 9));
    expect(rukuRange(layout(20), 0), (0, 4));
  });

  test('pages a day to days', () {
    expect(daysForPages(9060, 2), 302);
    expect(daysForPages(30, 2), 1);
  });

  test('strict: exactly the number of days, every ayah once, lines add up', () {
    final a = layout(100); // 300 lines
    final s = cutSections(a, days: 10, division: Division.strict);
    expect(s, hasLength(10));
    expect(s.first.first, 0);
    expect(s.last.last, 99);
    for (var i = 1; i < s.length; i++) {
      expect(s[i].first, s[i - 1].last + 1);
    }
    expect(s.fold<int>(0, (t, x) => t + x.lines), 300);
    expect(s.every((x) => x.lines == 30), isTrue);
  });

  test('flexible: ends on ruku ends and keeps to the schedule', () {
    // Rukus of 5 ayahs = 15 lines; a 32-line day is not a multiple of 15.
    final a = layout(160); // 480 lines, 15 days of 32 lines
    final s = cutSections(a, days: 15);
    expect(s, hasLength(15));
    expect(s.every((x) => isRukuEnd(a, x.last)), isTrue);
    expect(s.fold<int>(0, (t, x) => t + x.lines), 480);
    // Each end stays within half a day of its share of the schedule.
    var cum = 0;
    for (var i = 0; i < s.length; i++) {
      cum += s[i].lines;
      expect((cum - (i + 1) * 32).abs(), lessThanOrEqualTo(16));
    }
  });

  test('flexible: a surah end wins over a ruku end, a ruku end over a plain ayah end', () {
    // Surahs of 50 ayahs (150 lines); rukus of 5 ayahs. Days of 141 lines:
    // the surah end at 150 beats the ruku end at 135, which is nearer.
    expect(cutSections(layout(94), days: 2).first.lines, 150);
    // With no ruku end near (rukus of 150 lines), days are exactly even.
    expect(cutSections(layout(100, perRuku: 50), days: 10).map((x) => x.lines).toSet(), {30});
  });

  test('start anywhere: wraps round to the beginning, never across the end', () {
    final a = layout(100);
    final s = cutSections(a, days: 10, start: 60, division: Division.strict);
    expect(s, hasLength(10));
    expect(s.first.first, 60);
    expect(s.last.last, 59);
    expect(s.every((x) => x.first <= x.last), isTrue, reason: 'no section crosses the wrap point');
    expect(s.any((x) => x.last == 99), isTrue);
    expect(s.fold<int>(0, (t, x) => t + x.lines), 300);
  });

  test('more days than ayahs: one ayah a section', () {
    final s = cutSections(layout(5), days: 9);
    expect(s, hasLength(5));
  });

  test('re-plan: only the unread part is cut again, each run in proportion, into the days asked', () {
    final a = layout(100); // 300 lines
    final s = cutSections(a, days: 10, division: Division.strict); // ten sections of 30 lines
    final read = {s[0], s[3]};
    final fresh = recutUnread(a, s, read, days: 4, division: Division.strict);
    expect(fresh, hasLength(4));
    // Runs: s1-s2 (60 lines, one day) and s4-s9 (180 lines, three days).
    expect(fresh.map((x) => (x.first, x.last, x.lines)), [(10, 29, 60), (40, 59, 60), (60, 79, 60), (80, 99, 60)]);
    // Fewer days than runs: one day a run.
    expect(recutUnread(a, s, read, days: 1), hasLength(2));
    expect(recutUnread(a, s, s.toSet(), days: 3), isEmpty);
  });

  test('detours re-cut at their edges and leave read sections whole', () {
    final a = layout(30); // 90 lines
    final size = ayahLines(a);
    final s = cutSections(a, days: 3, division: Division.strict); // 0-9, 10-19, 20-29
    final cut = cutForDetour(s, 5, 14, size);
    expect(cut.map((x) => (x.first, x.last)).toList(), [(0, 4), (5, 9), (10, 14), (15, 19), (20, 29)]);
    expect(cut.fold<int>(0, (t, x) => t + x.lines), 90);
    final kept = cutForDetour(s, 5, 14, size, keep: {s.first});
    expect(kept.map((x) => (x.first, x.last)).toList(), [(0, 9), (10, 14), (15, 19), (20, 29)]);
    // A detour already on section edges changes nothing.
    expect(cutForDetour(s, 10, 19, size), s);
  });
}
