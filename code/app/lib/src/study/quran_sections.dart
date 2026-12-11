/// Cutting a Quran study plan into daily sections, and re-cutting it for
/// detours (design: code/docs/study-module-ideas.md, "Daily sections and
/// ruku alignment" and "Where to start, and detours").
///
/// Sizes are measured in mushaf lines: an ayah's position is the line on
/// which it ends, counted over the whole mushaf ((page - 1) * 15 + line).
library;

/// One ayah of the layout: where it ends and which ruku it belongs to.
class QuranAyah {
  const QuranAyah(this.surah, this.ayah, this.endLine, this.ruku);
  final int surah, ayah;

  /// (page - 1) * 15 + line of the ayah's last word.
  final int endLine;

  /// Ruku number, running over the whole Quran (1..556).
  final int ruku;

  String get key => '$surah:$ayah';
}

/// How a plan's sections are cut.
enum Division {
  /// End each section at the ayah nearest the day's target.
  strict,

  /// Prefer a ruku end within [cutSections]' tolerance of the target.
  ruku,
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

/// Cuts the whole Quran, starting at ayah index [start] and wrapping round
/// to al-Fatiha, into exactly [days] sections (fewer only if there are
/// fewer ayahs than days).
///
/// Section i should end near line i * total / days of the plan, so a long
/// section is made up by a shorter one and the plan still ends on its last
/// day. With [Division.ruku], a section ends on the ruku end nearest that
/// target if one lies within [tolerance] lines; otherwise, and always with
/// [Division.strict], on the nearest ayah end. The wrap point (after the
/// last ayah of the Quran) is always a section end.
List<QuranSection> cutSections(
  List<QuranAyah> ayahs, {
  required int days,
  int start = 0,
  Division division = Division.ruku,
  int tolerance = 8,
}) {
  final n = ayahs.length;
  if (n == 0) return const [];
  final size = ayahLines(ayahs);
  // Plan order: start..n-1, then 0..start-1.
  final order = [for (var k = 0; k < n; k++) (start + k) % n];
  final cum = <int>[]; // lines up to and including plan position k
  var sum = 0;
  for (final i in order) {
    sum += size[i];
    cum.add(sum);
  }
  final total = sum;
  final count = days.clamp(1, n);
  final wrap = start == 0 ? -1 : n - 1 - start; // plan position of the Quran's last ayah
  final out = <QuranSection>[];
  var prev = -1; // plan position of the previous section's last ayah
  for (var s = 1; s <= count; s++) {
    int end;
    if (s == count) {
      end = n - 1;
    } else {
      final target = (s * total / count).round();
      // Leave at least one ayah for each section still to come, and never cross the wrap point.
      var hi = n - 1 - (count - s);
      if (wrap > prev && wrap < hi) hi = wrap;
      final lo = prev + 1;
      end = _nearest(lo, hi, cum, target, (k) => true);
      if (division == Division.ruku) {
        final r = _nearest(lo, hi, cum, target, (k) => isRukuEnd(ayahs, order[k]));
        if (r >= 0 && (cum[r] - target).abs() <= tolerance) end = r;
      }
    }
    final first = order[prev + 1], last = order[end];
    out.add(QuranSection(first, last, cum[end] - (prev < 0 ? 0 : cum[prev])));
    prev = end;
  }
  return out;
}

/// The plan position in [lo]..[hi] whose line count is nearest [target]
/// among those [ok] accepts (the earliest on a tie); -1 if none.
int _nearest(int lo, int hi, List<int> cum, int target, bool Function(int) ok) {
  var best = -1;
  for (var k = lo; k <= hi; k++) {
    if (!ok(k)) continue;
    if (best < 0 || (cum[k] - target).abs() < (cum[best] - target).abs()) best = k;
    if (cum[k] > target && best >= 0 && cum[k] - target > (cum[best] - target).abs()) break;
  }
  return best;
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
