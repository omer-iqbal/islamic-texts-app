/// The text of the English and Urdu tafsirs: QUL's Maariful Quran in English
/// (code/pipeline/t04_qul_tafsir_import.py) and Tazkirul Quran from the PDFs of its prints
/// (t05_tazkir_print_import.py, t06_tazkir_urdu_print_import.py). It is drawn from the stored HTML: each `<p>` a paragraph, `<br>` a line
/// break, `<i>` italics, a `<quran ref="/s/a-b">` quotation in the accent colour with a label of its
/// ayahs that opens them. Every other tag is hidden, several spaces are shown as one, and the common
/// HTML entities as their characters; the stored text keeps them all (CLAUDE.md: clean up only when
/// showing it).
library;

import 'package:material_ui/material_ui.dart';

/// A run of a paragraph: plain text, or a Quran quotation of ayahs [surah]:[ayah]-[toAyah].
class QulRun {
  const QulRun(this.text, {this.surah, this.ayah, this.toAyah, this.last = true, this.italic = false});
  final String text;
  final bool italic;
  final int? surah, ayah, toAyah;

  /// False for a part of a quotation that goes on in the next run (after a `<br>`): the label comes
  /// after the last part.
  final bool last;
  bool get isQuote => surah != null;

  /// '2:255', '2:255\u2013257'.
  String get label => ayah == toAyah ? '$surah:$ayah' : '$surah:$ayah\u2013$toAyah';

  @override
  bool operator ==(Object other) =>
      other is QulRun &&
      other.text == text &&
      other.surah == surah &&
      other.ayah == ayah &&
      other.toAyah == toAyah &&
      other.last == last &&
      other.italic == italic;

  @override
  int get hashCode => Object.hash(text, surah, ayah, toAyah, last, italic);

  @override
  String toString() => 'QulRun($text${isQuote ? ', $label' : ''}${italic ? ', italic' : ''})';
}

final _paragraph = RegExp(r'<p\b[^>]*>(.*?)</p>', dotAll: true);
final _token = RegExp(r'<quran\s+ref="/(\d+)/(\d+)(?:-(\d+))?"\s*>|</quran>|</?i>|<br\s*/?>|<[^>]*>');
const _entities = {'&amp;': '&', '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'", '&nbsp;': '\u00A0'};
final _entity = RegExp(_entities.keys.join('|'));

final _spaces = RegExp(' {2,}');

String _decode(String s) => s.replaceAll(_spaces, ' ').replaceAllMapped(_entity, (m) => _entities[m[0]]!);

/// The paragraphs of a passage, each as its runs. Text outside any `<p>` is a paragraph of its own.
List<List<QulRun>> qulParagraphs(String html) {
  final out = <List<QulRun>>[];
  var at = 0;
  void add(String s) {
    final runs = _runs(s);
    if (runs.any((r) => r.text.trim().isNotEmpty)) out.add(runs);
  }

  for (final m in _paragraph.allMatches(html)) {
    if (m.start > at) add(html.substring(at, m.start));
    add(m[1]!);
    at = m.end;
  }
  if (at < html.length) add(html.substring(at));
  return out;
}

List<QulRun> _runs(String s) {
  final runs = <QulRun>[];
  var at = 0;
  (int, int, int)? quote;
  var inQuote = false; // the last run added is a part of the open quotation
  var italic = false;
  void text(String t) {
    if (t.isEmpty) return;
    final d = _decode(t);
    final q = quote;
    if (q != null && inQuote && runs.isNotEmpty) {
      final p = runs.removeLast();
      runs.add(QulRun(p.text, surah: p.surah, ayah: p.ayah, toAyah: p.toAyah, last: false, italic: p.italic));
    }
    runs.add(QulRun(d, surah: q?.$1, ayah: q?.$2, toAyah: q?.$3, italic: italic));
    inQuote = q != null;
  }

  for (final m in _token.allMatches(s)) {
    text(s.substring(at, m.start));
    at = m.end;
    final t = m[0]!;
    if (m[1] != null) {
      final a = int.parse(m[2]!);
      quote = (int.parse(m[1]!), a, m[3] == null ? a : int.parse(m[3]!));
      inQuote = false;
    } else if (t == '</quran>') {
      quote = null;
      inQuote = false;
    } else if (t == '<i>' || t == '</i>') {
      italic = t == '<i>';
    } else if (t.startsWith('<br')) {
      text('\n');
    }
  }
  text(s.substring(at));
  return runs;
}

/// A passage as lazy paragraphs: English left to right, Urdu right to left (the [style] and
/// [direction] say which). A tap on a quotation's label gives its first ayah to [onQuote].
class QulParagraphs extends StatelessWidget {
  QulParagraphs({
    super.key,
    required String text,
    required this.style,
    required this.accent,
    required this.direction,
    this.onQuote,
  }) : paragraphs = qulParagraphs(text);
  final List<List<QulRun>> paragraphs;
  final TextStyle style;
  final Color accent;
  final TextDirection direction;
  final void Function(int surah, int ayah)? onQuote;

  @override
  Widget build(BuildContext context) => SliverPadding(
    padding: const EdgeInsets.symmetric(horizontal: 16),
    sliver: SliverList.builder(
      itemCount: paragraphs.length,
      itemBuilder: (context, i) => Padding(
        padding: const EdgeInsets.only(bottom: 10),
        child: SelectableText.rich(
          TextSpan(style: style, children: [for (final r in paragraphs[i]) ..._spans(r, i)]),
          textDirection: direction,
          textAlign: TextAlign.start,
        ),
      ),
    ),
  );

  List<InlineSpan> _spans(QulRun r, int paragraph) {
    final slant = r.italic ? FontStyle.italic : null;
    if (!r.isQuote) {
      return [
        TextSpan(
          text: r.text,
          style: slant == null ? null : TextStyle(fontStyle: slant),
        ),
      ];
    }
    final small = TextStyle(fontSize: (style.fontSize ?? 18) * 0.6, height: 1.3, color: accent);
    final box = Container(
      padding: const EdgeInsets.symmetric(horizontal: 5),
      decoration: BoxDecoration(color: accent.withValues(alpha: 0.14), borderRadius: BorderRadius.circular(6)),
      child: Text(r.label, textDirection: TextDirection.ltr, style: small),
    );
    final open = onQuote;
    return [
      TextSpan(
        text: r.text,
        style: TextStyle(color: accent, fontStyle: slant),
      ),
      if (r.last)
        WidgetSpan(
          alignment: PlaceholderAlignment.middle,
          child: open == null
              ? box
              // A finger-sized target around the small label.
              : InkWell(
                  key: ValueKey('qul_quote_${paragraph}_${r.surah}_${r.ayah}'),
                  borderRadius: BorderRadius.circular(8),
                  onTap: () => open(r.surah!, r.ayah!),
                  child: Padding(padding: const EdgeInsets.all(4), child: box),
                ),
        ),
    ];
  }
}
