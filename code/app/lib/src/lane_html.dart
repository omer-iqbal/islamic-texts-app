import 'package:material_ui/material_ui.dart';

/// Draws the small HTML subset that script 05 writes for Lane (span with
/// class/lang/hidden, i, q, table/tr/td) as styled text. Anything else is
/// shown as its text.
TextSpan laneSpan(String html, TextStyle base) {
  final root = <InlineSpan>[];
  final stack = <(String tag, TextStyle style, bool hidden, List<InlineSpan> out)>[('', base, false, root)];
  final token = RegExp(r'<(/?)([a-zA-Z0-9]+)([^>]*)>|([^<]+)');
  for (final m in token.allMatches(html)) {
    final top = stack.last;
    if (m[4] != null) {
      if (!top.$3) top.$4.add(TextSpan(text: _unescape(m[4]!), style: top.$2));
      continue;
    }
    final closing = m[1] == '/', tag = m[2]!.toLowerCase(), attrs = m[3] ?? '';
    if (closing) {
      final i = stack.lastIndexWhere((e) => e.$1 == tag);
      if (i <= 0) continue;
      final popped = stack.removeLast();
      while (stack.length > i) {
        stack.removeLast();
      }
      if (tag == 'q' && !popped.$3) stack.last.$4.add(TextSpan(text: '”', style: popped.$2));
      if (tag == 'tr') stack.last.$4.add(const TextSpan(text: '\n'));
      continue;
    }
    var style = top.$2;
    var hidden = top.$3 || attrs.contains('hidden');
    if (tag == 'i') style = style.copyWith(fontStyle: FontStyle.italic);
    if (attrs.contains('lang="ar"')) style = style.copyWith(fontSize: (base.fontSize ?? 15) * 1.15);
    if (attrs.contains('class="num"')) style = style.copyWith(fontWeight: FontWeight.w600);
    if (attrs.contains('class="pb"')) hidden = true;
    if (tag == 'q' && !hidden) top.$4.add(TextSpan(text: '“', style: style));
    if (tag == 'td' && !hidden) top.$4.add(const TextSpan(text: '  '));
    if (tag == 'br') {
      top.$4.add(const TextSpan(text: '\n'));
      continue;
    }
    stack.add((tag, style, hidden, top.$4));
  }
  return TextSpan(children: root, style: base);
}

String _unescape(String s) => s
    .replaceAll('&lt;', '<')
    .replaceAll('&gt;', '>')
    .replaceAll('&quot;', '"')
    .replaceAll('&#x27;', "'")
    .replaceAll('&#39;', "'")
    .replaceAll('&amp;', '&');
