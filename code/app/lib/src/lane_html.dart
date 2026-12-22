import 'package:material_ui/material_ui.dart';

/// Draws the small HTML subset that script 05 writes for Lane as styled text,
/// close to the printed page:
/// - Newlines and runs of spaces in the source are plain whitespace, as in
///   HTML (the source has hundreds of thousands of them).
/// - The headword block (`tei-form`: form number, headword, its other
///   spellings) runs on with ", aor. ..." in one line. Unvowelled extra
///   spellings are lookup keys and are not shown.
/// - Each sense (`span.sense`, "-b2-") starts a new line with a bold label. The U+2015 bar
///   before it (`span.bar`, hidden: stored by script 05 since v2.0) is not drawn: the new line
///   stands in for it.
/// - A word split by a page break ("com-" | "passion") is joined.
/// - Poetry (table rows) gets one line per row.
/// - Salmone's noun-measure numbers with their brackets, and the letter of an only
///   sense (marked by script 06), are in the stored text but are not shown.
/// - The arrow "see below" stays on the line of the word after it.
///
/// With [fromSense] (Lane's label, "A2", that script 07 stores with a reviewed link), the passage
/// is drawn from that sense on, after "… "; a passage without that sense is drawn whole.
TextSpan laneSpan(String html, TextStyle base, {Color? labelColor, String? fromSense}) {
  final out = _Runs();
  final want = fromSense == null ? null : RegExp(r'^([A-Za-z]*)(\d+)$').firstMatch(fromSense);
  var skipping = want != null && html.contains('class="sense" data-type="${want[1]}" data-n="${want[2]}"');
  out.muted = skipping;
  final arStyle = base.copyWith(fontSize: (base.fontSize ?? 15) * 1.15);
  final stack = <_Open>[_Open('', base, false)];
  var orthsInForm = -1; // orths seen in the current headword block, -1 outside one
  final token = RegExp(r'<(/?)([a-zA-Z0-9]+)([^>]*)>|([^<]+)');

  for (final m in token.allMatches(html)) {
    final top = stack.last;
    if (m[4] != null) {
      if (!top.hidden) out.text(_unescape(m[4]!), top.style);
      continue;
    }
    final closing = m[1] == '/', tag = m[2]!.toLowerCase(), attrs = m[3] ?? '';
    if (closing) {
      final i = stack.lastIndexWhere((e) => e.tag == tag);
      if (i <= 0) continue;
      final popped = stack[i];
      stack.removeRange(i, stack.length);
      if (popped.hidden) continue;
      if (tag == 'q') out.text('\u201D', popped.style);
      if (tag == 'tr' || tag == 'table') out.lineBreak();
      if (popped.cls == 'tei-form') orthsInForm = -1;
      continue;
    }
    if (tag == 'br') {
      out.lineBreak();
      continue;
    }
    final cls = RegExp(r'class="([^"]*)"').firstMatch(attrs)?[1] ?? '';
    var style = top.style;
    var hidden = top.hidden || attrs.contains('hidden') || _notShown.contains(cls);
    if (tag == 'i') style = style.copyWith(fontStyle: FontStyle.italic);
    if (attrs.contains('lang="ar"')) style = arStyle.copyWith(fontStyle: style.fontStyle, fontWeight: style.fontWeight);
    if (cls == 'num') style = style.copyWith(fontWeight: FontWeight.w600);
    if (cls == 'pb') {
      hidden = true;
      out.pageBreak();
    }
    if (cls == 'tei-form') orthsInForm = 0;
    if (cls == 'tei-itype' && !hidden) style = style.copyWith(fontWeight: FontWeight.w700);
    if (cls.contains('orth') && orthsInForm >= 0 && !hidden) {
      orthsInForm++;
      if (orthsInForm == 1) {
        style = style.copyWith(fontWeight: FontWeight.w700); // the headword
      } else if (!_vowelled(_textUntilClose(html, m.end))) {
        hidden = true; // an unvowelled lookup spelling
      }
    }
    if (cls == 'sense' && !hidden) {
      final type = RegExp(r'data-type="([^"]*)"').firstMatch(attrs)?[1] ?? '';
      final n = RegExp(r'data-n="([^"]*)"').firstMatch(attrs)?[1] ?? '';
      if (skipping && '$type$n' == fromSense) {
        skipping = out.muted = false;
        out.text('\u2026 ', base);
      } else {
        out.lineBreak();
      }
      out.text('$type$n ', base.copyWith(fontWeight: FontWeight.w700, color: labelColor));
      hidden = true; // the raw "-b2-"
    }
    if (tag == 'table' && !hidden) out.lineBreak();
    if (tag == 'td' && !hidden) out.gap(); // between the half-lines of a verse
    if (tag == 'q' && !hidden) out.text('\u201C', style);
    stack.add(_Open(tag, style, hidden, cls));
  }
  return TextSpan(children: out.spans(), style: base);
}

/// What script 06 marks in Salmone's text as not for reading.
const _notShown = {'measure', 'measure-ref', 'sense-only'};

bool _vowelled(String s) => RegExp('[\u064B-\u0652]').hasMatch(s);

/// The text right after an opening tag, up to the next tag.
String _textUntilClose(String html, int from) {
  final end = html.indexOf('<', from);
  return html.substring(from, end < 0 ? html.length : end);
}

class _Open {
  _Open(this.tag, this.style, this.hidden, [this.cls = '']);
  final String tag;
  final TextStyle style;
  final bool hidden;
  final String cls;
}

/// Text runs with HTML whitespace rules, explicit line breaks and page-break
/// hyphen joining.
class _Runs {
  final List<(String, TextStyle)> _runs = [];
  bool _pageBreak = false;
  bool muted = false; // before the sense a passage is drawn from: nothing is drawn

  static final _space = RegExp(r'\s+');
  static bool _endsWithSpace(String s) => s.endsWith(' ') || s.endsWith('\u00A0');

  bool get _atLineStart => _runs.isEmpty || _runs.last.$1.endsWith('\n');

  void _setLast(String text) {
    final (_, style) = _runs.removeLast();
    if (text.isNotEmpty) _runs.add((text, style));
  }

  void text(String raw, TextStyle style) {
    if (muted) return;
    var t = raw.replaceAll(_space, ' ').replaceAll('\u2193 ', '\u2193\u00A0');
    if (t.isEmpty || t == ' ' && (_atLineStart || _endsWithSpace(_runs.last.$1))) return;
    if (_pageBreak && _runs.isNotEmpty) {
      final prev = _runs.last.$1.trimRight();
      if (prev.endsWith('-') && !prev.endsWith(' -')) {
        _setLast(prev.substring(0, prev.length - 1));
        t = t.trimLeft();
      }
    }
    _pageBreak = false;
    if (_atLineStart) {
      t = t.trimLeft();
    } else if (_endsWithSpace(_runs.last.$1) && t.startsWith(' ')) {
      t = t.substring(1);
    }
    if (RegExp(r'^[,;:.)\]]').hasMatch(t) && _runs.isNotEmpty && _runs.last.$1.endsWith(' ')) {
      _setLast(_runs.last.$1.trimRight());
    }
    if (t.isNotEmpty) _runs.add((t, style));
  }

  void lineBreak() {
    if (muted || _runs.isEmpty || _atLineStart) return;
    final (last, style) = _runs.removeLast();
    _runs.add(('${last.trimRight()}\n', style));
  }

  void pageBreak() => _pageBreak = !muted;

  /// A wide gap (two em spaces), not collapsed like source whitespace.
  void gap() {
    if (muted || _atLineStart) return;
    final (last, style) = _runs.removeLast();
    _runs.add(('${last.trimRight()}\u2003\u2003', style));
  }

  List<InlineSpan> spans() {
    if (_runs.isNotEmpty) _setLast(_runs.last.$1.trimRight());
    return [for (final (t, s) in _runs) TextSpan(text: t, style: s)];
  }
}

String _unescape(String s) => s
    .replaceAll('&lt;', '<')
    .replaceAll('&gt;', '>')
    .replaceAll('&quot;', '"')
    .replaceAll('&#x27;', "'")
    .replaceAll('&#39;', "'")
    .replaceAll('&amp;', '&');
