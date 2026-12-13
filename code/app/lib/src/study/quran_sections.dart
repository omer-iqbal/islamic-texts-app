/// Cutting a Quran study plan into daily sections, and re-cutting it for
/// detours (design: code/docs/study-module-ideas.md, "Daily sections and
/// ruku alignment" and "Where to start, and detours").
///
/// Sizes are measured in mushaf lines: an ayah's position is the line on
/// which it ends, counted over the whole mushaf ((page - 1) * 15 + line).
library;

/// One ayah of the layout: where it ends and which ruku it belongs to.
class QuranAyah {
  const QuranAyah(this.surah, this.ayah, this.endLine, this.ruku, {this.juz = 0});
  final int surah, ayah;

  /// Juz number (1..30); 0 when not known (made-up test layouts).
  final int juz;

  /// (page - 1) * 15 + line of the ayah's last word.
  final int endLine;

  /// Ruku number, running over the whole Quran (1..556).
  final int ruku;

  String get key => '$surah:$ayah';
}

/// How a plan's sections are cut.
enum Division {
  /// As even as the mushaf allows: every section ends at a page end.
  strict,

  /// Even, but bent to the text: a section prefers to end with a surah,
  /// then with a ruku, over a plain ayah end (stored as 'ruku' by plans
  /// made before 2026-12-13).
  flexible;

  /// Reads a stored name, including the old 'ruku'.
  static Division parse(String name) => name == 'strict' ? strict : flexible;
}

/// A run of ayahs read together: indices into the layout (Quran order),
/// [first] <= [last]. A section never runs past the end of the Quran.
class QuranSection {
  const QuranSection(this.first, this.last, this.lines);
  final int first, last;

  /// Mushaf lines the section covers (its share of the plan's total).
  final int lines;

  bool contains(int index) => first <= index && index <= last;

  @override
  bool operator ==(Object other) =>
      other is QuranSection && other.first == first && other.last == last && other.lines == lines;

  @override
  int get hashCode => Object.hash(first, last, lines);

  @override
  String toString() => 'QuranSection($first..$last, $lines lines)';
}

/// The lines each ayah adds, in Quran order: how far its end is past the
/// previous ayah's end. Ayahs that end on the same line add 0.
List<int> ayahLines(List<QuranAyah> ayahs) => [
  for (var i = 0; i < ayahs.length; i++) ayahs[i].endLine - (i == 0 ? 0 : ayahs[i - 1].endLine),
];

/// Whether the ayah at [i] ends its ruku (the last ayah of the Quran does).
bool isRukuEnd(List<QuranAyah> ayahs, int i) => i == ayahs.length - 1 || ayahs[i + 1].ruku != ayahs[i].ruku;

/// The indices of the ruku that holds ayah [i].
(int, int) rukuRange(List<QuranAyah> ayahs, int i) {
  var a = i, b = i;
  while (a > 0 && ayahs[a - 1].ruku == ayahs[i].ruku) {
    a--;
  }
  while (b < ayahs.length - 1 && ayahs[b + 1].ruku == ayahs[i].ruku) {
    b++;
  }
  return (a, b);
}

/// Days a plan of [pagesPerDay] pages takes over [totalLines] lines.
int daysForPages(int totalLines, double pagesPerDay) => (totalLines / (pagesPerDay * 15)).ceil().clamp(1, totalLines);

/// Whether the ayah at [i] ends its surah (the last ayah of the Quran does).
bool isSurahEnd(List<QuranAyah> ayahs, int i) => i == ayahs.length - 1 || ayahs[i + 1].surah != ayahs[i].surah;

/// Whether the ayah at [i] ends its mushaf page. No ayah of the Madinah
/// mushaf runs over a page end, so an ayah ends a page when the next one
/// ends on a later page.
bool isPageEnd(List<QuranAyah> ayahs, int i) =>
    i == ayahs.length - 1 || (ayahs[i].endLine - 1) ~/ 15 != (ayahs[i + 1].endLine - 1) ~/ 15;

/// What [cutSections] weighs, in units of one day's target: a section
/// [evenness] * (its lines off the target / target)², plus [drift] * (its
/// end off the schedule / target)², plus the cost of where it ends.
class CutWeights {
  const CutWeights({
    this.evenness = 1,
    this.drift = 0.1,
    this.rukuEnd = 0.15,
    this.ayahEnd = 0.5,
    this.shortSurah = 1.5,
    this.shortSurahSplit = 1.0,
    this.minDay = 0.5,
    this.maxDay = 1.5,
  });

  final double evenness, drift;

  /// Ending inside a short surah: dearer than a plain ayah end, so that a
  /// surah that fits in a day is read on one day.
  final double shortSurahSplit;

  /// A day's lines stay within [minDay]..[maxDay] times the target, where
  /// the text allows (the limits widen only if no cut fits them).
  final double minDay, maxDay;

  /// Ending on a ruku end, or on a plain ayah end; a surah end costs nothing.
  final double rukuEnd, ayahEnd;

  /// A surah of at most this many days' target is short: ending inside it
  /// costs as much as a plain ayah end, so that it is read on one day.
  final double shortSurah;

  static const standard = CutWeights();
}

/// Cuts [count] ayahs (all of them by default) starting at ayah index
/// [start], wrapping round to al-Fatiha, into exactly [days] sections
/// (fewer only if there are fewer ayahs than days).
///
/// The cut is the best over the whole plan by [weights]: days near the
/// target length, ends near the schedule (section i ends near line
/// i * total / days, so the plan ends on its last day), and, with
/// [Division.flexible], ends on surah ends first, then on ruku ends, and a
/// short surah kept whole. With [Division.strict], every section ends at a
/// page end. The wrap point (after the last ayah of the Quran) is always a
/// section end.
List<QuranSection> cutSections(
  List<QuranAyah> ayahs, {
  required int days,
  int start = 0,
  int? count,
  Division division = Division.flexible,
  CutWeights weights = CutWeights.standard,
}) {
  final n = ayahs.length;
  final m = (count ?? n).clamp(0, n);
  if (m == 0) return const [];
  final size = ayahLines(ayahs);
  final order = [for (var k = 0; k < m; k++) (start + k) % n];
  final cum = <int>[]; // lines up to and including plan position k
  var sum = 0;
  for (final i in order) {
    sum += size[i];
    cum.add(sum);
  }
  final total = sum;
  final d = days.clamp(1, m);
  final target = total / d;
  final wrap = start == 0 ? -1 : n - 1 - start; // plan position of the Quran's last ayah
  double at(int k) => k < 0 ? 0 : cum[k].toDouble();

  // What ending at plan position k costs, and whether it may end there at all.
  final surahLines = <int, int>{};
  for (var i = 0; i < n; i++) {
    surahLines[ayahs[i].surah] = (surahLines[ayahs[i].surah] ?? 0) + size[i];
  }
  final endCost = List<double>.filled(m, 0);
  final allowed = List<bool>.filled(m, true);
  for (var k = 0; k < m; k++) {
    final i = order[k];
    final forced = k == m - 1 || k == wrap;
    if (division == Division.strict) {
      allowed[k] = forced || isPageEnd(ayahs, i);
    } else if (!forced && !isSurahEnd(ayahs, i)) {
      final short = surahLines[ayahs[i].surah]! <= weights.shortSurah * target;
      endCost[k] = short
          ? weights.shortSurahSplit
          : isRukuEnd(ayahs, i)
          ? weights.rukuEnd
          : weights.ayahEnd;
    }
  }

  // Section s may end only near its place in the schedule; widen the window if no cut fits.
  for (var widen = 1.0; widen < 200; widen *= 3) {
    final cut = _bestCut(
      cum,
      at,
      d,
      target,
      wrap,
      endCost,
      allowed,
      weights,
      window: 1.5 * widen * target + 4,
      minLen: widen > 1 ? 0 : weights.minDay * target,
      maxLen: widen > 1 ? double.infinity : weights.maxDay * target,
    );
    if (cut != null) {
      var prev = -1;
      return [
        for (final end in cut)
          () {
            final s = QuranSection(order[prev + 1], order[end], (at(end) - at(prev)).round());
            prev = end;
            return s;
          }(),
      ];
    }
  }
  throw StateError('no cut of $m ayahs into $d days');
}

/// The cheapest section ends (plan positions, the last is the scope's
/// end), or null if none fits in windows of ± [window] lines around the
/// schedule with days of [minLen]..[maxLen] lines.
List<int>? _bestCut(
  List<int> cum,
  double Function(int) at,
  int d,
  double target,
  int wrap,
  List<double> endCost,
  List<bool> allowed,
  CutWeights w, {
  required double window,
  required double minLen,
  required double maxLen,
}) {
  final m = cum.length;
  var prevEnds = <int>[-1];
  var prevCost = <double>[0];
  final back = <List<int>>[]; // for each day: the chosen previous end of each candidate end
  final ends = <List<int>>[];
  for (var s = 1; s <= d; s++) {
    final ideal = s * target;
    final lo = s - 1, hi = m - 1 - (d - s);
    final cand = <int>[];
    if (s == d) {
      cand.add(m - 1);
    } else {
      // The first plan position past ideal - window, by binary search.
      var a = lo, b = hi + 1;
      while (a < b) {
        final mid = (a + b) >> 1;
        if (cum[mid] < ideal - window) {
          a = mid + 1;
        } else {
          b = mid;
        }
      }
      for (var k = a; k <= hi && cum[k] <= ideal + window; k++) {
        if (allowed[k]) cand.add(k);
      }
    }
    final cost = <double>[];
    final from = <int>[];
    for (final k in cand) {
      var best = double.infinity, bj = -2;
      for (var x = 0; x < prevEnds.length; x++) {
        final j = prevEnds[x];
        if (j >= k || prevCost[x] == double.infinity) continue;
        if (j < wrap && wrap < k) continue; // a section never crosses the wrap point
        final len = at(k) - at(j);
        // Day-length limits, except for a day that is one ayah, or ends at the wrap point or the scope's end.
        if ((len < minLen || len > maxLen) && k != j + 1 && k != wrap && k != m - 1) continue;
        final c =
            prevCost[x] +
            w.evenness * ((len - target) / target) * ((len - target) / target) +
            w.drift * ((at(k) - ideal) / target) * ((at(k) - ideal) / target) +
            endCost[k];
        if (c < best) {
          best = c;
          bj = j;
        }
      }
      cost.add(best);
      from.add(bj);
    }
    if (!cost.any((c) => c < double.infinity)) return null;
    ends.add(cand);
    back.add(from);
    prevEnds = cand;
    prevCost = cost;
  }
  // Walk back from the scope's end.
  final out = List<int>.filled(d, 0);
  var k = m - 1;
  for (var s = d; s >= 1; s--) {
    out[s - 1] = k;
    k = back[s - 1][ends[s - 1].indexOf(k)];
  }
  return out;
}

/// One section a juz, from juz [from] to the last (the fixed Ramadan plan:
/// a juz a day). Needs a layout with [QuranAyah.juz].
List<QuranSection> juzSections(List<QuranAyah> ayahs, {int from = 1}) {
  final size = ayahLines(ayahs);
  final out = <QuranSection>[];
  var first = -1, lines = 0;
  for (var i = 0; i < ayahs.length; i++) {
    if (ayahs[i].juz < from) continue;
    if (first < 0) first = i;
    lines += size[i];
    if (i == ayahs.length - 1 || ayahs[i + 1].juz != ayahs[i].juz) {
      out.add(QuranSection(first, i, lines));
      first = -1;
      lines = 0;
    }
  }
  return out;
}

/// Splits the sections so that one starts at ayah index [at]: a section
/// holding [at] (not as its first ayah) becomes two, its lines shared by
/// [size] (from [ayahLines]). Sections in [keep] (read ones) are never split.
List<QuranSection> splitAt(List<QuranSection> sections, int at, List<int> size, {Set<QuranSection> keep = const {}}) {
  final out = <QuranSection>[];
  for (final s in sections) {
    if (s.first < at && at <= s.last && !keep.contains(s)) {
      var a = 0;
      for (var i = s.first; i < at; i++) {
        a += size[i];
      }
      out
        ..add(QuranSection(s.first, at - 1, a))
        ..add(QuranSection(at, s.last, s.lines - a));
    } else {
      out.add(s);
    }
  }
  return out;
}

/// Re-cuts [sections] at a detour's first and last ayah ([first]..[last],
/// Quran order), so that the detour is a run of whole sections.
List<QuranSection> cutForDetour(
  List<QuranSection> sections,
  int first,
  int last,
  List<int> size, {
  Set<QuranSection> keep = const {},
}) => splitAt(splitAt(sections, first, size, keep: keep), last + 1, size, keep: keep);

/// Re-cuts a plan's unread part into [days] days. [sections] are the plan's
/// sections in plan order, [read] those already read (left as they are).
/// Each run of unread sections that follow one another in the text gets
/// days in proportion to its lines (at least one each) and is cut like a
/// plan of its own. Returns the new unread sections, in plan order.
List<QuranSection> recutUnread(
  List<QuranAyah> ayahs,
  List<QuranSection> sections,
  Set<QuranSection> read, {
  required int days,
  Division division = Division.flexible,
  CutWeights weights = CutWeights.standard,
}) {
  final n = ayahs.length;
  final runs = <List<QuranSection>>[];
  for (final s in sections) {
    if (read.contains(s)) continue;
    if (runs.isNotEmpty && (runs.last.last.last + 1) % n == s.first) {
      runs.last.add(s);
    } else {
      runs.add([s]);
    }
  }
  if (runs.isEmpty) return const [];
  final lines = [for (final r in runs) r.fold<int>(0, (a, s) => a + s.lines)];
  final total = lines.fold<int>(0, (a, b) => a + b);
  final d = days < runs.length ? runs.length : days;
  // Largest remainder, at least one day a run.
  final share = [for (final l in lines) total == 0 ? 1.0 : l * d / total];
  final got = [for (final x in share) x.floor().clamp(1, 1 << 30)];
  var left = d - got.fold<int>(0, (a, b) => a + b);
  final order = [for (var i = 0; i < runs.length; i++) i]
    ..sort((a, b) => (share[b] - share[b].floor()).compareTo(share[a] - share[a].floor()));
  for (var k = 0; left > 0; k = (k + 1) % order.length, left--) {
    got[order[k]]++;
  }
  for (var k = order.length - 1; left < 0; k = (k - 1 + order.length) % order.length) {
    final i = order[k];
    if (got[i] > 1) {
      got[i]--;
      left++;
    }
  }
  return [
    for (var i = 0; i < runs.length; i++)
      ...cutSections(
        ayahs,
        days: got[i],
        start: runs[i].first.first,
        count: (runs[i].last.last - runs[i].first.first + n) % n + 1,
        division: division,
        weights: weights,
      ),
  ];
}
