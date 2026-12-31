/// The pages of a print that a passage stands on: '890', or '890-891' when it goes on to a later page; with a volume
/// '3:5', '3:5-7'. One form in the app's data, in the reader's corrections and in what they send: page_spans.py has the
/// same rules.
class PageSpan {
  const PageSpan(this.first, this.last, [this.volume = '']);
  final int first, last;

  /// '' for a print in one volume; an introduction's is a word.
  final String volume;

  static final _form = RegExp(r'^(?:([^:\s]+):)?([1-9]\d*)(?:-([1-9]\d*))?$');

  /// The pages that [text] says; null: it says none.
  static PageSpan? parse(String? text) {
    final m = _form.firstMatch(text ?? '');
    if (m == null) return null;
    final first = int.parse(m[2]!), last = int.parse(m[3] ?? m[2]!);
    return last < first ? null : PageSpan(first, last, m[1] ?? '');
  }

  /// The pages from [first] ('3:5') to [last] ('3:7') as one; only the first when it ends in another volume, or that is
  /// not known. Null: [first] is not.
  static String? between(String? first, String? last) {
    final a = parse(first), b = parse(last);
    if (a == null || b == null || a.volume != b.volume || b.last < a.first) return first;
    return '${PageSpan(a.first, b.last, a.volume)}';
  }

  /// The first page alone, with its volume; the last one.
  String get start => '${PageSpan(first, first, volume)}';
  String get end => '${PageSpan(last, last, volume)}';

  @override
  String toString() => '${volume.isEmpty ? '' : '$volume:'}$first${last == first ? '' : '-$last'}';

  /// 'p. 890', 'pp. 890–891', 'vol. 3, pp. 5–7': as a citation has it.
  static String label(String text) {
    final s = parse(text);
    if (s == null) return 'p. $text';
    final volume = s.volume.isEmpty
        ? ''
        : int.tryParse(s.volume) == null
        ? 'introduction, '
        : 'vol. ${s.volume}, ';
    return '$volume${s.last == s.first ? 'p. ${s.first}' : 'pp. ${s.first}\u2013${s.last}'}';
  }

  /// What the pages [now] become when a reader corrects [base] to [text]; null: the correction started from others.
  ///
  /// The app knew only the first page until 2026-12-31. Such a correction says nothing of the last one: that stays.
  static String? corrected(String now, String base, String text) {
    if (now == base || now == text) return text;
    final a = parse(now), b = parse(base), c = parse(text);
    if (a == null || c == null || a.first == a.last || c.first != c.last) return null;
    if (c.start == a.start) return now;
    if (b == null || '$b' != a.start) return null;
    return '${PageSpan(c.first, c.volume == a.volume && a.last > c.first ? a.last : c.first, c.volume)}';
  }

  /// Whether the app, which has [now], has that correction.
  static bool arrived(String? now, String base, String text) => now != null && corrected(now, base, text) == now;
}
