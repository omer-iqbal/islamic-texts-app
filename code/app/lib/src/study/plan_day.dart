/// A plan's day: what to read today, in which order (detours first), and
/// how far along the plan is (design: code/docs/study-module-ideas.md,
/// "A plan's day" and "Where to start, and detours").
library;

import 'quran_sections.dart';

/// A local calendar date as stored: 'YYYY-MM-DD'.
String dayKey(DateTime d) =>
    '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

DateTime parseDay(String key) {
  final p = key.split('-').map(int.parse).toList();
  return DateTime(p[0], p[1], p[2]);
}

/// [d] moved by [n] calendar days.
DateTime addDays(DateTime d, int n) => DateTime(d.year, d.month, d.day + n);

/// Whole days from [a] to [b] (calendar days, so daylight saving does not count).
int daysBetween(DateTime a, DateTime b) =>
    DateTime.utc(b.year, b.month, b.day).difference(DateTime.utc(a.year, a.month, a.day)).inDays;

/// A section of a plan as the day sees it.
class PlanSection {
  const PlanSection(this.id, this.range, {this.readOn});
  final String id;
  final QuranSection range;

  /// The day it was first rated, or null while unread.
  final String? readOn;

  bool get isRead => readOn != null;
  int get lines => range.lines;
}

/// An open detour: ayahs [first]..[last] (Quran order), shown in Today by
/// [ord], lowest first (a new detour takes the lowest ord, so it comes first).
class Detour {
  const Detour(this.id, this.first, this.last, this.ord, {this.label = ''});
  final String id, label;
  final int first, last, ord;

  bool holds(QuranSection s) => first <= s.first && s.last <= last;
}

/// Unread sections in the order Today offers them: each open detour's in
/// turn, then the rest in plan order. [sections] are in plan order. A
/// section in two detours comes with the first of them.
List<PlanSection> readingOrder(List<PlanSection> sections, List<Detour> detours) {
  final unread = sections.where((s) => !s.isRead).toList();
  final seen = <String>{};
  final out = <PlanSection>[];
  for (final d in [...detours]..sort((a, b) => a.ord.compareTo(b.ord))) {
    for (final s in unread) {
      if (d.holds(s.range) && seen.add(s.id)) out.add(s);
    }
  }
  for (final s in unread) {
    if (seen.add(s.id)) out.add(s);
  }
  return out;
}

/// Today's new reading: the day's share as it stood at the start of
/// [today], less what of it is read. The share is the next sections in
/// [readingOrder] (counting those read today as unread) that make up the
/// day's [target] lines: the first always, more while the day stays within
/// a quarter over its target, or until something unread is in it when
/// what is read today is well short of the target. Reading another day's
/// section early (from the day-by-day list) leaves today's share as it was.
List<PlanSection> todaysReading(
  List<PlanSection> sections,
  List<Detour> detours, {
  required double target,
  required String today,
}) {
  final readToday = {
    for (final s in sections)
      if (s.readOn == today) s.id,
  };
  final morning = [for (final s in sections) readToday.contains(s.id) ? PlanSection(s.id, s.range) : s];
  final out = <PlanSection>[];
  var sum = 0, readSum = 0;
  for (final s in readingOrder(morning, detours)) {
    // Over the day by a quarter: stop, unless all that is in the share so far is read
    // today and well short of the day (stopped early, then re-planned into longer days).
    final short = out.every((x) => readToday.contains(x.id)) && readSum < target * 0.75;
    if (out.isNotEmpty && sum + s.lines > target * 1.25 && !short) break;
    out.add(s);
    sum += s.lines;
    if (readToday.contains(s.id)) readSum += s.lines;
  }
  return [
    for (final s in out)
      if (!readToday.contains(s.id)) s,
  ];
}

/// The section to read after [today]'s, for reading on past the day's share
/// (as Anki's "study more"): the first unread one in [readingOrder] that is
/// not already in [today]. Null when the plan is all read or in [today].
PlanSection? nextReading(List<PlanSection> sections, List<Detour> detours, List<PlanSection> today) {
  final inToday = {for (final s in today) s.id};
  for (final s in readingOrder(sections, detours)) {
    if (!inToday.contains(s.id)) return s;
  }
  return null;
}

/// One row of a plan laid out day by day.
class ScheduledSection {
  const ScheduledSection(this.day, this.section);

  /// The day it was read, or, while unread, the day it falls on at the
  /// plan's pace from [today] (see [planSchedule]).
  final DateTime day;
  final PlanSection section;
}

/// The whole plan, day by day: read sections on the day they were read,
/// then the unread ones on the days Today will offer them at [target]
/// lines a day, starting with what is left of [today] (or on [start], for
/// a plan that starts later). Detours count as
/// in Today. In day order; read sections first within a day.
List<ScheduledSection> planSchedule(
  List<PlanSection> sections,
  List<Detour> detours, {
  required double target,
  required DateTime today,
  DateTime? start,
}) {
  final read = [
    for (final s in sections)
      if (s.isRead) s,
  ]..sort((a, b) => a.readOn!.compareTo(b.readOn!));
  final out = [for (final s in read) ScheduledSection(parseDay(s.readOn!), s)];
  // Projected days run from today, or from the plan's start if it is later.
  final from = start != null && start.isAfter(today) ? start : today;
  final day0 = DateTime(from.year, from.month, from.day);
  // Each projected day marks its sections read on that day, as if done.
  final cur = [...sections];
  final at = {for (final (i, s) in cur.indexed) s.id: i};
  var left = cur.where((s) => !s.isRead).length;
  for (var n = 0; left > 0 && n <= sections.length + 1; n++) {
    final d = addDays(day0, n);
    final key = dayKey(d);
    for (final s in todaysReading(cur, detours, target: target, today: key)) {
      cur[at[s.id]!] = PlanSection(s.id, s.range, readOn: key);
      out.add(ScheduledSection(d, s));
      left--;
    }
  }
  return out;
}

/// How far along a plan is on [today].
class PlanProgress {
  const PlanProgress({
    required this.readLines,
    required this.totalLines,
    required this.expectedLines,
    required this.target,
    required this.today,
    DateTime? start,
    DateTime? scheduledEnd,
  }) : start = start ?? today,
       scheduledEnd = scheduledEnd ?? today;

  final int readLines, totalLines;

  /// Lines the schedule expects read by the end of today.
  final double expectedLines;

  /// Lines a day.
  final double target;
  final DateTime today;

  /// The plan's first day; it may be after [today].
  final DateTime start;

  /// The last day of the schedule as planned (paused days added): what
  /// "keep the end date" keeps.
  final DateTime scheduledEnd;

  /// Lines not read yet.
  int get unreadLines => totalLines - readLines;

  /// Whether the plan starts after today: nothing is due yet.
  bool get notStarted => today.isBefore(start);

  double get fraction => totalLines == 0 ? 1 : readLines / totalLines;

  /// Whole days ahead of the schedule, beyond today's share; negative: the
  /// days' shares before today still unread. Today's own share, unread,
  /// is neither.
  int get daysAhead {
    if (target <= 0) return 0;
    if (readLines >= expectedLines) return ((readLines - expectedLines) / target).floor();
    final throughYesterday = expectedLines - target;
    if (readLines >= throughYesterday) return 0;
    return -((throughYesterday - readLines) / target).ceil();
  }

  bool get finished => readLines >= totalLines;

  /// The day the plan ends at this pace. Today still counts while the
  /// schedule's share for today is unread; once it is read, reading resumes
  /// tomorrow.
  DateTime get endDate {
    final left = totalLines - readLines;
    if (left <= 0) return today;
    if (notStarted) return addDays(start, (left / target).ceil() - 1);
    final fromTomorrow = readLines >= expectedLines;
    return addDays(today, (left / target).ceil() - (fromTomorrow ? 0 : 1));
  }
}

/// A plan re-planned on [date] (after missed days, or a new pace): [read]
/// lines were read by then, and the rest was cut into [days] days from
/// that day. Stored in the plan's pace as {"rebase": {...}}.
class Rebase {
  const Rebase(this.date, this.read, this.days);
  final DateTime date;
  final int read, days;

  Map<String, Object> toJson() => {'date': dayKey(date), 'read': read, 'days': days};

  static Rebase? fromJson(Object? j) {
    if (j is! Map) return null;
    return Rebase(parseDay(j['date'] as String), j['read'] as int, j['days'] as int);
  }
}

/// Progress of a plan that started on [start] with [days] days, after
/// [pausedDays] days spent paused. A [rebase] measures the pace from the
/// day it was re-planned instead ([pausedDays] then counts from it).
PlanProgress planProgress(
  List<PlanSection> sections, {
  required DateTime start,
  required int days,
  required DateTime today,
  int pausedDays = 0,
  Rebase? rebase,
}) {
  final total = sections.fold<int>(0, (a, s) => a + s.lines);
  final read = sections.where((s) => s.isRead).fold<int>(0, (a, s) => a + s.lines);
  final from = rebase?.date ?? start;
  final span = rebase?.days ?? days;
  final base = rebase?.read ?? 0;
  final target = span <= 0 ? (total - base).toDouble() : (total - base) / span;
  final active = (daysBetween(from, today) + 1 - pausedDays).clamp(0, span);
  return PlanProgress(
    readLines: read,
    totalLines: total,
    expectedLines: (base + active * target).clamp(0, total.toDouble()),
    target: target,
    today: DateTime(today.year, today.month, today.day),
    start: DateTime(start.year, start.month, start.day),
    scheduledEnd: addDays(from, span - 1 + pausedDays),
  );
}
