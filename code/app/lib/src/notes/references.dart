import 'package:material_ui/material_ui.dart';

import '../settings.dart';
import '../words/word_tags.dart';

/// A reference in a note to a verse that the print numbers otherwise than the app: `[v. 85](quran:5:82)`, the print's
/// words and then the verse (code/docs/reviewed-edits.md, "The markup"). 1: the words, 2: the verse or verses.
final verseReference = RegExp(r'\[([^\[\]\n]+)\]\(quran:(\d{1,3}:\d{1,3}(?:-\d{1,3})?)\)');

/// Said once under a note that has such a reference.
const referenceNote =
    'In [square brackets]: the verse\u2019s number in this app, where the print numbers it otherwise.';

/// A note's paragraph with its *emphasised* words in italics and its `__underlined__` letters underlined, and after each reference that has one the verse's
/// number in the app.
List<InlineSpan> noteSpans(BuildContext context, String text) {
  final spans = <InlineSpan>[];
  final number = TextStyle(color: Palette.of(context).accent);
  var at = 0;
  for (final m in verseReference.allMatches(text)) {
    spans
      ..addAll(_emphasis(text.substring(at, m.start)))
      ..addAll(_underlined(m[1]!))
      ..add(TextSpan(text: ' [${m[2]!.replaceFirst('-', '\u2013')}]', style: number));
    at = m.end;
  }
  return spans..addAll(_emphasis(text.substring(at)));
}

final _starred = RegExp(r'\*(\S[^*]*)\*');

List<InlineSpan> _emphasis(String text) {
  final spans = <InlineSpan>[];
  var at = 0;
  for (final m in _starred.allMatches(text)) {
    spans
      ..addAll(_underlined(text.substring(at, m.start)))
      ..addAll(_underlined(m[1]!, const TextStyle(fontStyle: FontStyle.italic)));
    at = m.end;
  }
  return spans..addAll(_underlined(text.substring(at)));
}

List<InlineSpan> _underlined(String text, [TextStyle? style]) {
  final t = TaggedText(text, const []).shown;
  return t.looks(0, t.plain.length, style: style);
}
