import 'dart:convert';
import 'dart:math' show max, min;
import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import 'hadith.dart' show hafsSpan;
import 'lisan.dart' show forHafs;
import 'lookup.dart';

/// The text of a Shamela copy as stored in data/text (tafsir, hadith commentaries), for the screen.
/// The stored text is complete; only the drawing changes:
/// - a `page` tag (`n="V:P"`): a small page label, the print's page that starts there, a button where
///   the page is scanned (`pageTap`); no label for a page the print does not number (`1:None`);
/// - a `span` of data-type `title`: its words as a heading, in the accent colour;
/// - an editor's footnote marker, U+00AC and a number in brackets: a small raised number in a
///   tinted box, a button where the notes are in the app (`onNote`), left out where they are not
///   (`markers: false`, the tafsir works, whose editors' footnotes were not imported);
/// - an `img` with a base64 data source: the picture;
/// - any other tag (Shamela's ayah anchors, empty spans): left out;
/// - a Quran quotation (the tafsir's tafsir_quote, offsets in the stored text): its words in the
///   quotation colour, then a small label with the ayah it quotes, a button where the app can open
///   the ayah (`onQuote`).
///
/// Alif madda is drawn as Hafs can draw it (forHafs). Arabic-Indic digits are drawn in the system
/// font: Hafs draws them as ayah-end ornaments, which would make a hadith or page number look like
/// an ayah's.

/// A Quran quotation in a paragraph: [start] and [end] are offsets in the paragraph's text (UTF-16,
/// as stored), [id] its start in the whole passage. [last] is false for the part of a quotation
/// that goes on into the next paragraph: the label comes after the last part.
class ShamelaQuote {
  const ShamelaQuote(
    this.start,
    this.end,
    this.surah,
    this.ayah,
    this.toSurah,
    this.toAyah, {
    this.id = 0,
    this.last = true,
  });
  final int start, end, surah, ayah, toSurah, toAyah, id;
  final bool last;

  /// '2:255', '2:255\u2013257', '2:286\u20133:2'.
  String get label => surah != toSurah
      ? '$surah:$ayah\u2013$toSurah:$toAyah'
      : ayah == toAyah
      ? '$surah:$ayah'
      : '$surah:$ayah\u2013$toAyah';

  /// The part of this quotation between [from] and [to] of the passage, in offsets from [from].
  ShamelaQuote within(int from, int to) =>
      ShamelaQuote(max(start, from) - from, min(end, to) - from, surah, ayah, toSurah, toAyah, id: id, last: end <= to);
}

/// [quotes] (offsets in the passage [text]) for each paragraph of shamelaParagraphs(text), in the
/// paragraph's own offsets.
List<List<ShamelaQuote>> shamelaQuotesBy(String text, List<ShamelaQuote> quotes) {
  final out = <List<ShamelaQuote>>[];
  var at = 0;
  for (final line in text.split('\n')) {
    final lineStart = at;
    at += line.length + 1;
    final t = line.trim();
    if (t.isEmpty) continue;
    final from = lineStart + line.length - line.trimLeft().length, to = from + t.length;
    out.add([
      for (final q in quotes)
        if (q.start < to && q.end > from) q.within(from, to),
    ]);
  }
  return out;
}

/// The paragraphs of a passage: its lines, empty ones left out.
List<String> shamelaParagraphs(String text) => [
  for (final p in text.split('\n'))
    if (p.trim().isNotEmpty) p.trim(),
];

final _token = RegExp(
  '<page n=["\']([^"\'<>]*)["\']/>'
  '|<span data-type=["\']title["\'][^<>]*>'
  '|</span>'
  '|\\(\u00AC([0-9\u0660-\u0669]+)\\)'
  '|<img src=["\']data:image/[a-z]+;base64,([^"\']+)["\'][^<>]*>'
  '|<[^<>]*>',
);

/// The first words of a text for a list, from its first characters [head]: tags, footnote markers and
/// line breaks left out, and a tag that [head] cuts in the middle.
String shamelaOpening(String head) => head
    .replaceAll(RegExp('<[^<>]*(>|\$)'), ' ')
    .replaceAll(RegExp('\\(\u00AC[0-9\u0660-\u0669]*\\)?'), ' ')
    .replaceAll(RegExp(r'\s+'), ' ')
    .trim();

/// The words of the first heading in [head] (a title span), or '' when it has none.
String shamelaHeading(String head) {
  final m = RegExp('<span data-type=["\']title["\'][^<>]*>(.*?)(</span>|\$)', dotAll: true).firstMatch(head);
  return m == null ? '' : shamelaOpening(m[1]!);
}

/// The pages ('V:P') a passage is on: [first] (where it starts) and every page marker in it, in order.
List<String> shamelaPages(String text, String? first) {
  final out = <String>[?first];
  for (final m in RegExp('<page n=["\']([^"\'<>]*)["\']/>').allMatches(text)) {
    if (!out.contains(m[1])) out.add(m[1]!);
  }
  return out;
}

/// The page ('V:P') each paragraph starts on: [first] until a page marker says otherwise.
List<String?> shamelaStartPages(List<String> paragraphs, String? first) {
  final out = <String?>[];
  var page = first;
  for (final p in paragraphs) {
    out.add(page);
    for (final m in RegExp('<page n=["\']([^"\'<>]*)["\']/>').allMatches(p)) {
      page = m[1];
    }
  }
  return out;
}

/// One paragraph drawn: page labels, headings, footnote markers, pictures and Quran quotations as
/// above. With [onNote], a footnote marker is a button: it gives the marker's number and its page,
/// the last page marker before it ([page] where the paragraph starts). With [onQuote], a
/// quotation's label is a button. [pageTap] gives what a tap on a page's label does, or null for a page
/// that opens nothing.
TextSpan shamelaSpan(
  String paragraph,
  TextStyle style,
  Color accent, {
  String? page,
  void Function(String page, String number)? onNote,
  bool markers = true,
  List<ShamelaQuote> quotes = const [],
  void Function(ShamelaQuote quote)? onQuote,
  VoidCallback? Function(String page)? pageTap,
}) {
  final small = TextStyle(fontSize: (style.fontSize ?? 20) * 0.55, color: accent);
  final heading = style.copyWith(color: accent, fontWeight: FontWeight.w600);
  final spans = <InlineSpan>[];
  var inTitle = false;
  var at = 0;
  void runs(String s, TextStyle st) {
    for (final run in _digitRuns.allMatches(s)) {
      final r = run[0]!;
      spans.add(_digit.hasMatch(r) ? TextSpan(text: r, style: st) : hafsSpan(forHafs(r), st));
    }
  }

  void label(ShamelaQuote q) {
    final box = Container(
      padding: const EdgeInsets.symmetric(horizontal: 5),
      decoration: BoxDecoration(color: accent.withValues(alpha: 0.14), borderRadius: BorderRadius.circular(6)),
      child: Text(
        q.label,
        textDirection: TextDirection.ltr,
        style: small.copyWith(fontSize: (style.fontSize ?? 20) * 0.5, height: 1.3),
      ),
    );
    spans.add(
      WidgetSpan(
        alignment: PlaceholderAlignment.middle,
        child: onQuote == null
            ? box
            // A finger-sized target around the small label.
            : InkWell(
                key: ValueKey('quote_${q.id}'),
                borderRadius: BorderRadius.circular(8),
                onTap: () => onQuote(q),
                child: Padding(padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4), child: box),
              ),
      ),
    );
  }

  // The text from [from] to [to] of the paragraph: a quotation's words in the accent colour, its
  // label after its last word.
  void text(int from, int to) {
    var i = from;
    while (i < to) {
      final base = inTitle ? heading : style;
      ShamelaQuote? q;
      var j = to;
      for (final x in quotes) {
        if (x.start <= i && i < x.end) {
          q = x;
          j = min(to, x.end);
          break;
        }
        if (x.start > i && x.start < j) j = x.start;
      }
      runs(paragraph.substring(i, j), q == null ? base : base.copyWith(color: accent));
      if (q != null && j == q.end && q.last) label(q);
      i = j;
    }
  }

  for (final m in _token.allMatches(paragraph)) {
    text(at, m.start);
    at = m.end;
    final t = m[0]!;
    if (m[1] != null) {
      page = m[1];
      if (page!.endsWith(':None')) continue;
      final tap = pageTap?.call(page), mark = page;
      if (tap == null) {
        spans.add(TextSpan(text: ' \u2039$mark\u203A ', style: small));
        continue;
      }
      spans.add(
        WidgetSpan(
          alignment: PlaceholderAlignment.middle,
          // A finger-sized target around the small label; the arrow tells it from an ayah's label.
          child: InkWell(
            key: ValueKey('page_$mark'),
            borderRadius: BorderRadius.circular(8),
            onTap: tap,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 6),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                textDirection: TextDirection.ltr,
                children: [
                  Text('\u2039$mark\u203A', textDirection: TextDirection.ltr, style: small.copyWith(height: 1.3)),
                  Directionality(
                    textDirection: TextDirection.ltr,
                    child: Icon(Icons.open_in_new, size: (style.fontSize ?? 20) * 0.5, color: accent),
                  ),
                ],
              ),
            ),
          ),
        ),
      );
    } else if (t.startsWith('<span')) {
      inTitle = true;
    } else if (t == '</span>') {
      inTitle = false;
    } else if (m[2] != null) {
      if (!markers) continue;
      final number = m[2]!, at = page;
      final marker = Container(
        padding: const EdgeInsets.symmetric(horizontal: 6),
        decoration: BoxDecoration(color: accent.withValues(alpha: 0.18), borderRadius: BorderRadius.circular(6)),
        child: Text(number, style: small.copyWith(fontSize: (style.fontSize ?? 20) * 0.6, height: 1.3)),
      );
      spans.add(
        WidgetSpan(
          alignment: PlaceholderAlignment.top,
          child: onNote == null || at == null
              ? marker
              // A finger-sized target around the small box.
              : InkWell(
                  key: ValueKey('footnote_${at}_$number'),
                  borderRadius: BorderRadius.circular(8),
                  onTap: () => onNote(at, number),
                  child: Padding(padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4), child: marker),
                ),
        ),
      );
    } else if (m[3] != null) {
      final bytes = _image(m[3]!);
      if (bytes != null) spans.add(WidgetSpan(child: Image.memory(bytes)));
    }
  }
  text(at, paragraph.length);
  return TextSpan(style: style, children: spans);
}

final _digit = RegExp('[\u0660-\u0669\u06F0-\u06F9]');
final _digitRuns = RegExp('[\u0660-\u0669\u06F0-\u06F9]+|[^\u0660-\u0669\u06F0-\u06F9]+');

Uint8List? _image(String b64) {
  try {
    return base64Decode(b64);
  } on FormatException {
    return null;
  }
}

/// A long text as lazy paragraphs, right to left: only the paragraphs on screen are laid out. A tap
/// on a word gives it to [onWord].
class ShamelaParagraphs extends StatelessWidget {
  ShamelaParagraphs({
    super.key,
    required this.paragraphs,
    required this.style,
    required this.accent,
    String? firstPage,
    this.onNote,
    this.markers = true,
    this.onWord,
    this.quotes,
    this.onQuote,
    this.pageTap,
  }) : _pages = shamelaStartPages(paragraphs, firstPage);
  final List<String> paragraphs;
  final TextStyle style;
  final Color accent;
  final void Function(String page, String number)? onNote;
  final bool markers;
  final WordLookup? onWord;

  /// Each paragraph's Quran quotations (shamelaQuotesBy), and what a tap on one's label does.
  final List<List<ShamelaQuote>>? quotes;
  final void Function(ShamelaQuote quote)? onQuote;

  /// What a tap on a page's label does (shamelaSpan).
  final VoidCallback? Function(String page)? pageTap;
  final List<String?> _pages;

  @override
  Widget build(BuildContext context) => SliverPadding(
    padding: const EdgeInsets.symmetric(horizontal: 16),
    sliver: SliverList.builder(
      itemCount: paragraphs.length,
      itemBuilder: (context, i) => Padding(
        padding: const EdgeInsets.only(bottom: 6),
        child: LookupText(
          shamelaSpan(
            paragraphs[i],
            style,
            accent,
            page: _pages[i],
            onNote: onNote,
            markers: markers,
            quotes: quotes != null && i < quotes!.length ? quotes![i] : const [],
            onQuote: onQuote,
            pageTap: pageTap,
          ),
          onWord: onWord,
          textAlign: TextAlign.justify,
        ),
      ),
    ),
  );
}
