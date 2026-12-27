/// Long passages are cut into pieces for editing only (design: code/docs/reviewed-edits.md,
/// "Editor"): at paragraph ends, then at sentence ends, then at a space. The pieces joined
/// are the text, character for character, and no cut falls inside a note marker or a reference.
library;

/// Sentence ends: . ? ! and the Urdu full stop, then a space or a newline.
final RegExp _sentenceEnd = RegExp('[.?!۔]\\s');
final RegExp _marker = RegExp(r'\[\^[^\]\s]+\]|\[[^\[\]\n]+\]\(quran:[\d:-]+\)');

/// [text] cut into pieces of at most [max] characters where it can be.
/// A paragraph's newline stays at the end of its piece.
List<String> pieces(String text, {int max = 2000}) {
  if (text.length <= max) return [text];
  final out = <String>[];
  var buf = StringBuffer();
  void add(String part) {
    if (buf.isNotEmpty && buf.length + part.length > max) {
      out.add(buf.toString());
      buf = StringBuffer();
    }
    buf.write(part);
  }

  for (final para in _cutAfter(
    text,
    (s) => [
      for (var i = 0; i < s.length; i++)
        if (s[i] == '\n') i + 1,
    ],
  )) {
    if (para.length <= max) {
      add(para);
      continue;
    }
    for (final sentence in _cutAfter(para, (s) => [for (final m in _sentenceEnd.allMatches(s)) m.end])) {
      if (sentence.length <= max) {
        add(sentence);
      } else {
        for (final chunk in _hardCut(sentence, max)) {
          add(chunk);
        }
      }
    }
  }
  if (buf.isNotEmpty) out.add(buf.toString());
  return out;
}

/// [s] cut after each position [ends] gives (positions inside a marker are skipped).
List<String> _cutAfter(String s, List<int> Function(String) ends) {
  final inside = _insideMarkers(s);
  final out = <String>[];
  var start = 0;
  for (final e in ends(s)) {
    if (e > start && e < s.length && !inside(e)) {
      out.add(s.substring(start, e));
      start = e;
    }
  }
  out.add(s.substring(start));
  return out;
}

/// A sentence longer than [max]: cut after the last space that fits, or at [max].
List<String> _hardCut(String s, int max) {
  final inside = _insideMarkers(s);
  final out = <String>[];
  var start = 0;
  while (s.length - start > max) {
    var cut = s.lastIndexOf(' ', start + max - 1) + 1;
    if (cut <= start) cut = start + max;
    while (cut > start + 1 && inside(cut)) {
      cut--;
    }
    out.add(s.substring(start, cut));
    start = cut;
  }
  out.add(s.substring(start));
  return out;
}

/// Whether a cut at a position would fall inside a marker.
bool Function(int) _insideMarkers(String s) {
  final spans = [for (final m in _marker.allMatches(s)) (m.start, m.end)];
  return (i) => spans.any((m) => i > m.$1 && i < m.$2);
}
