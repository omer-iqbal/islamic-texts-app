import 'dart:convert';
import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import 'hadith.dart' show hafsSpan;
import 'lisan.dart' show forHafs;
import 'lookup.dart';

/// The text of a Shamela copy as stored in data/text (tafsir, hadith commentaries), for the screen.
/// The stored text is complete; only the drawing changes:
/// - a `page` tag (`n="V:P"`): a small page label, the print's page that starts there;
/// - a `span` of data-type `title`: its words as a heading, in the accent colour;
/// - an editor's footnote marker, U+00AC and a number in brackets: a small raised number in a
///   tinted box, a button where the notes are in the app (`onNote`), left out where they are not
///   (`markers: false`, the tafsir works, whose editors' footnotes were not imported);
/// - an `img` with a base64 data source: the picture;
/// - any other tag (Shamela's ayah anchors, empty spans): left out.
///
/// Alif madda is drawn as Hafs can draw it (forHafs). Arabic-Indic digits are drawn in the system
/// font: Hafs draws them as ayah-end ornaments, which would make a hadith or page number look like
/// an ayah's.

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

/// One paragraph drawn: page labels, headings, footnote markers and pictures as above. With
/// [onNote], a footnote marker is a button: it gives the marker's number and its page, the last
/// page marker before it ([page] where the paragraph starts).
TextSpan shamelaSpan(
  String paragraph,
  TextStyle style,
  Color accent, {
  String? page,
  void Function(String page, String number)? onNote,
  bool markers = true,
}) {
  final small = TextStyle(fontSize: (style.fontSize ?? 20) * 0.55, color: accent);
  final heading = style.copyWith(color: accent, fontWeight: FontWeight.w600);
  final spans = <InlineSpan>[];
  var inTitle = false;
  var at = 0;
  void text(String s) {
    final st = inTitle ? heading : style;
    for (final run in _digitRuns.allMatches(s)) {
      final r = run[0]!;
      spans.add(_digit.hasMatch(r) ? TextSpan(text: r, style: st) : hafsSpan(forHafs(r), st));
    }
  }

  for (final m in _token.allMatches(paragraph)) {
    text(paragraph.substring(at, m.start));
    at = m.end;
    final t = m[0]!;
    if (m[1] != null) {
      page = m[1];
      spans.add(TextSpan(text: ' \u2039${m[1]}\u203A ', style: small));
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
  text(paragraph.substring(at));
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
  }) : _pages = shamelaStartPages(paragraphs, firstPage);
  final List<String> paragraphs;
  final TextStyle style;
  final Color accent;
  final void Function(String page, String number)? onNote;
  final bool markers;
  final WordLookup? onWord;
  final List<String?> _pages;

  @override
  Widget build(BuildContext context) => SliverPadding(
    padding: const EdgeInsets.symmetric(horizontal: 16),
    sliver: SliverList.builder(
      itemCount: paragraphs.length,
      itemBuilder: (context, i) => Padding(
        padding: const EdgeInsets.only(bottom: 6),
        child: LookupText(
          shamelaSpan(paragraphs[i], style, accent, page: _pages[i], onNote: onNote, markers: markers),
          onWord: onWord,
          textAlign: TextAlign.justify,
        ),
      ),
    ),
  );
}
