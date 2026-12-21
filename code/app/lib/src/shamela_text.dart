import 'dart:convert';
import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import 'hadith.dart' show hafsSpan;
import 'lisan.dart' show forHafs;

/// The text of a Shamela copy as stored in data/text (tafsir, hadith commentaries), for the screen.
/// The stored text is complete; only the drawing changes:
/// - a `page` tag (`n="V:P"`): a small page label, the print's page that starts there;
/// - a `span` of data-type `title`: its words as a heading, in the accent colour;
/// - an editor's footnote marker, U+00AC and a number in brackets: drawn small and raised;
/// - an `img` with a base64 data source: the picture;
/// - any other tag (Shamela's ayah anchors, empty spans): left out.
///
/// Alif madda is drawn as Hafs can draw it (forHafs).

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
}) {
  final small = TextStyle(fontSize: (style.fontSize ?? 20) * 0.55, color: accent);
  final heading = style.copyWith(color: accent, fontWeight: FontWeight.w600);
  final spans = <InlineSpan>[];
  var inTitle = false;
  var at = 0;
  void text(String s) {
    if (s.isNotEmpty) spans.add(hafsSpan(forHafs(s), inTitle ? heading : style));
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
      final number = m[2]!, at = page;
      final marker = Text(number, style: small);
      spans.add(
        WidgetSpan(
          alignment: PlaceholderAlignment.top,
          child: onNote == null || at == null
              ? marker
              : InkWell(
                  key: ValueKey('footnote_${at}_$number'),
                  onTap: () => onNote(at, number),
                  child: Padding(padding: const EdgeInsets.symmetric(horizontal: 3), child: marker),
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

Uint8List? _image(String b64) {
  try {
    return base64Decode(b64);
  } on FormatException {
    return null;
  }
}

/// A long text as lazy paragraphs, right to left: only the paragraphs on screen are laid out.
class ShamelaParagraphs extends StatelessWidget {
  ShamelaParagraphs({
    super.key,
    required this.paragraphs,
    required this.style,
    required this.accent,
    String? firstPage,
    this.onNote,
  }) : _pages = shamelaStartPages(paragraphs, firstPage);
  final List<String> paragraphs;
  final TextStyle style;
  final Color accent;
  final void Function(String page, String number)? onNote;
  final List<String?> _pages;

  @override
  Widget build(BuildContext context) => SliverPadding(
    padding: const EdgeInsets.symmetric(horizontal: 16),
    sliver: SliverList.builder(
      itemCount: paragraphs.length,
      itemBuilder: (context, i) => Padding(
        padding: const EdgeInsets.only(bottom: 6),
        child: Text.rich(
          shamelaSpan(paragraphs[i], style, accent, page: _pages[i], onNote: onNote),
          textDirection: TextDirection.rtl,
          textAlign: TextAlign.justify,
        ),
      ),
    ),
  );
}
