/// A plan's progress by day: how many of its pages were done, easy or difficult at the end of each day.
library;

import 'intervals.dart';
import 'layout.dart';

/// One rating in a plan's log: the passage's first and last ayah ('6:1', '6:10') and the day it was given.
typedef RatedPassage = ({String first, String last, Rating rating, DateTime day});

/// The pages rated by the end of [day], each under its latest rating. A passage rated Easy that is Done a week later
/// moves from one to the other, so either can shrink; the total cannot.
class DayProgress {
  const DayProgress(this.day, this.done, this.easy, this.hard);

  /// From the lines of the ayahs under each rating, 15 to a page.
  factory DayProgress.ofLines(DateTime day, int done, int easy, int hard) {
    final [d, e, h] = pageTenths([done, easy, hard]);
    return DayProgress(day, d, e, h);
  }

  final DateTime day;

  /// In tenths of a page.
  final int done, easy, hard;
  int get total => done + easy + hard;

  int of(Rating r) => switch (r) {
    Rating.done => done,
    Rating.easy => easy,
    Rating.hard => hard,
  };
}

/// [lines] of 15 to a page as tenths of a page, rounded so that together they are the rounded total.
List<int> pageTenths(List<int> lines) {
  final out = [for (final n in lines) n * 10 ~/ 15];
  final order = [for (var i = 0; i < lines.length; i++) i]
    ..sort((a, b) {
      final x = lines[b] * 10 % 15 - lines[a] * 10 % 15;
      return x != 0 ? x : a - b;
    });
  final total = (lines.fold<int>(0, (a, b) => a + b) * 10 / 15).round();
  final left = total - out.fold<int>(0, (a, b) => a + b);
  for (final i in order.take(left)) {
    out[i]++;
  }
  return out;
}

/// "12.3": tenths of a page as pages.
String pagesText(int tenths) => (tenths / 10).toStringAsFixed(1);

/// The state at the end of each day on which something was rated, oldest first. [log]: in the order rated.
List<DayProgress> dailyProgress(List<RatedPassage> log, QuranLayout layout) {
  final rated = <int, Rating>{};
  final lines = {for (final r in Rating.values) r: 0};
  final out = <DayProgress>[];
  for (final (i, x) in log.indexed) {
    for (var a = layout.indexOf(x.first); a <= layout.indexOf(x.last); a++) {
      final before = rated[a];
      if (before != null) lines[before] = lines[before]! - layout.lines[a];
      rated[a] = x.rating;
      lines[x.rating] = lines[x.rating]! + layout.lines[a];
    }
    if (i + 1 < log.length && log[i + 1].day == x.day) continue;
    out.add(DayProgress.ofLines(x.day, lines[Rating.done]!, lines[Rating.easy]!, lines[Rating.hard]!));
  }
  return out;
}

/// [days] with every day between them and up to [until]: a day without a rating stands as the day before it.
List<DayProgress> everyDay(List<DayProgress> days, DateTime until) => [
  for (final (i, x) in days.indexed)
    for (
      var d = x.day;
      i + 1 < days.length ? d.isBefore(days[i + 1].day) : d == x.day || !d.isAfter(until);
      d = DateTime(d.year, d.month, d.day + 1)
    )
      DayProgress(d, x.done, x.easy, x.hard),
];
